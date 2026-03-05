"""感知与场景理解流水线：订阅 ROS 话题并输出 AgentState。"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np

try:  # 可选依赖：在非 ROS 环境下允许导入失败
    from rclpy.node import Node
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import Image, Imu, LaserScan, PointCloud2
    from sensor_msgs_py import point_cloud2
    from gazebo_msgs.msg import ModelStates
except ImportError:  # pragma: no cover
    Node = None
    LaserScan = Image = Imu = PointCloud2 = ModelStates = None  # type: ignore
    point_cloud2 = None  # type: ignore
try:
    from src.data_models import AgentState  # type: ignore[import]
except ImportError:  # pragma: no cover
    from nsn_social_navigation.data_models import AgentState  # type: ignore[import]

# cv_bridge 导入延迟到使用处，避免 NumPy 兼容性问题导致模块加载失败


@dataclass
class ROSPerceptionConfig:
    """配置 ROS 话题与缓冲参数。"""

    lidar_topic: str = "/g1/scan"
    camera_topic: str = "/g1/g1_rgbd_camera/image_raw"  # 使用实际发布的话题名称
    depth_topic: str = "/g1/g1_rgbd_camera/points"  # 深度相机点云
    imu_topic: str = "/g1/imu/data"
    velodyne_topic: str = "/g1_velodyne_points/out"  # 3D LiDAR 点云
    model_states_topic: str = "/gazebo/model_states"
    max_points: int = 64
    use_3d_lidar: bool = True  # 使用 3D LiDAR 来检测移动盒子
    use_depth_camera: bool = True  # 使用深度相机点云进行融合
    use_model_states: bool = False  # 备选：使用 Gazebo 模型状态
    use_yolo_detection: bool = True  # 使用 YOLO 进行视觉目标检测
    yolo_model_path: Optional[str] = None  # YOLO 模型路径，None 则使用预训练模型
    yolo_confidence_threshold: float = 0.25  # YOLO 检测置信度阈值
    publish_yolo_to_original_topic: bool = False  # 是否发布到原话题（覆盖原始图像）- 默认 False，发布到新话题便于在 RViz 中同时查看原始图像和检测结果
    invert_lidar_x: bool = True  # 如果点云 x 方向不对，取反 x 轴
    fusion_distance_threshold: float = 0.8  # 融合时认为同一目标的最大距离（米）


class PerceptionPipeline:
    """感知模块：可在 ROS 模式订阅真实传感器，也可在离线模式处理 numpy 输入。"""

    def __init__(
        self,
        sensor_names: Iterable[str] | None = None,
        *,
        ros_node: Optional[Node] = None,
        ros_config: Optional[ROSPerceptionConfig] = None,
    ) -> None:
        self.sensor_names = list(sensor_names or [])
        self.node = ros_node
        self.ros_config = ros_config or ROSPerceptionConfig()
        self.use_ros = self.node is not None
        self._latest_scan: Optional[LaserScan] = None
        self._latest_image: Optional[Image] = None
        self._latest_imu: Optional[Imu] = None
        self._latest_velodyne: Optional[PointCloud2] = None
        self._latest_depth: Optional[PointCloud2] = None  # 深度相机点云
        self._latest_model_states: Optional[ModelStates] = None
        self._cv_bridge: Optional[object] = None
        self._yolo_vis_image: Optional[np.ndarray] = None  # YOLO 可视化图像
        self._yolo_image_pub = None  # YOLO 可视化图像发布器
        self._last_yolo_publish_time = 0.0  # 上次发布 YOLO 图像的时间
        self._last_yolo_detection_time = 0.0  # 上次执行 YOLO 检测的时间
        self._yolo_publish_interval = 0.3  # YOLO 图像发布间隔（秒），匹配原始图像频率（约 3Hz）
        self._yolo_detection_interval = 0.3  # YOLO 检测执行间隔（秒），与发布间隔一致
        self._prev_velodyne_points: Optional[np.ndarray] = None  # 用于计算速度
        self._prev_depth_points: Optional[np.ndarray] = None  # 用于计算速度
        self._prev_depth_timestamp = None  # 深度相机时间戳
        self._robot_position: Optional[Tuple[float, float]] = None  # 机器人当前位置（世界坐标）
        self._tick_count = 0  # 用于调试计数
        self._yolo_model = None  # YOLO 模型，延迟加载
        self._lidar_proximity_summary = {
            "min_distance": 10.0,
            "mean_distance": 10.0,
            "close_density": 0.0,
            "max_speed": 0.0,
        }
        if self.use_ros:
            self._init_ros_subscribers()

    # ------------------------------------------------------------------ ROS 输入
    def _init_ros_subscribers(self) -> None:
        if self.node is None:
            return
        self.node.create_subscription(
            LaserScan,
            self.ros_config.lidar_topic,
            self._lidar_callback,
            qos_profile_sensor_data,
        )
        # 订阅 RGB 图像话题
        camera_sub = self.node.create_subscription(
            Image,
            self.ros_config.camera_topic,
            self._camera_callback,
            qos_profile_sensor_data,
        )
        if self.node:
            self.node.get_logger().info(
                f"[CAMERA] Subscribed to RGB image topic: {self.ros_config.camera_topic}"
            )
        self.node.create_subscription(
            Imu,
            self.ros_config.imu_topic,
            self._imu_callback,
            qos_profile_sensor_data,
        )
        if self.ros_config.use_3d_lidar:
            self.node.create_subscription(
                PointCloud2,
                self.ros_config.velodyne_topic,
                self._velodyne_callback,
                qos_profile_sensor_data,
            )
        if self.ros_config.use_depth_camera:
            self.node.create_subscription(
                PointCloud2,
                self.ros_config.depth_topic,
                self._depth_callback,
                qos_profile_sensor_data,
            )
        if self.ros_config.use_model_states:
            self.node.create_subscription(
                ModelStates,
                self.ros_config.model_states_topic,
                self._model_states_callback,
                10,
            )
        # 发布 YOLO 可视化图像
        if self.ros_config.use_yolo_detection:
            from sensor_msgs.msg import Image as ImageMsg
            # 总是发布到新话题，便于在 RViz 中同时查看原始图像和检测结果
            self._yolo_image_pub = self.node.create_publisher(
                ImageMsg,
                "/g1/yolo_detections/annotated_image",
                10,
            )
            if self.node:
                self.node.get_logger().info(
                    "✅ YOLO visualization will be published to /g1/yolo_detections/annotated_image"
                )
            
            # 如果配置为同时发布到原话题（可选）
            if self.ros_config.publish_yolo_to_original_topic:
                self._yolo_image_pub_original = self.node.create_publisher(
                    ImageMsg,
                    "/g1/g1_rgbd_camera/image_raw",
                    10,
                )
                if self.node:
                    self.node.get_logger().info(
                        "⚠️  YOLO visualization will ALSO be published to /g1/g1_rgbd_camera/image_raw (overwriting original)"
                    )
            else:
                self._yolo_image_pub_original = None
        topics = f"{self.ros_config.lidar_topic} / {self.ros_config.camera_topic} / {self.ros_config.imu_topic}"
        if self.ros_config.use_3d_lidar:
            topics += f" / {self.ros_config.velodyne_topic}"
        if self.ros_config.use_depth_camera:
            topics += f" / {self.ros_config.depth_topic}"
        if self.ros_config.use_model_states:
            topics += f" / {self.ros_config.model_states_topic}"
        self.node.get_logger().info(f"PerceptionPipeline subscribed to {topics}")

    def _lidar_callback(self, msg: LaserScan) -> None:
        self._latest_scan = msg

    def _camera_callback(self, msg: Image) -> None:
        self._latest_image = msg
        if self.node and self._tick_count % 50 == 0:  # 每50帧输出一次，便于调试
            self.node.get_logger().info(
                f"[CAMERA] Received image: width={msg.width}, height={msg.height}, encoding={msg.encoding}"
            )
        
        # 如果启用了YOLO检测，尝试在图像回调中触发检测（基于时间间隔）
        # 这样可以确保每次有新图像时都会尝试处理，而不是等待 tick 计数
        if (self.use_ros and self.ros_config.use_yolo_detection and 
            self._yolo_model is not False and self.node is not None):
            current_time = self.node.get_clock().now().nanoseconds / 1e9
            # 如果距离上次检测超过间隔，触发异步检测
            if (current_time - self._last_yolo_detection_time >= self._yolo_detection_interval or 
                self._last_yolo_detection_time == 0.0):
                # 注意：这里不直接执行检测（因为可能在回调中），而是标记需要检测
                # 实际的检测会在 decode_agents 中执行
                pass

    def _imu_callback(self, msg: Imu) -> None:
        self._latest_imu = msg

    def _velodyne_callback(self, msg: PointCloud2) -> None:
        self._latest_velodyne = msg

    def _depth_callback(self, msg: PointCloud2) -> None:
        self._latest_depth = msg

    def _model_states_callback(self, msg: ModelStates) -> None:
        self._latest_model_states = msg

    # ------------------------------------------------------------------ 离线/兼容模式
    def fuse_observations(self, observations: Dict[str, np.ndarray]) -> np.ndarray:
        """多源信息融合：ROS 模式下忽略此函数，离线模式默认求平均。"""

        if not observations:
            raise ValueError("缺少传感器输入")
        stacks = [obs for obs in observations.values()]
        return np.mean(np.stack(stacks, axis=0), axis=0)

    def decode_agents(self, fused_map: Optional[np.ndarray] = None) -> List[AgentState]:
        """将特征图转为智能体列表；优先使用融合的 3D LiDAR + 深度相机。
        
        Args:
            fused_map: 离线模式的特征图（ROS 模式下为 None，会使用 ROS 数据）
        """
        # 优先使用 Gazebo 模型状态（最准确）
        if self.use_ros and self.ros_config.use_model_states and self._latest_model_states is not None:
            agents = self._decode_from_model_states()
            if agents:
                return agents
        
        # 优先使用 3D LiDAR 点云（最高优先级）
        lidar_agents: List[AgentState] = []
        try:
            if self.use_ros and self.ros_config.use_3d_lidar and self._latest_velodyne is not None:
                lidar_agents = self._decode_from_3d_lidar()
                # 如果 LiDAR 检测到物体，记录日志但继续执行YOLO用于可视化
                if lidar_agents:
                    if self.node and self._tick_count % 20 == 0:
                        min_dist = min(a.attributes.get("distance", 999.0) for a in lidar_agents if "distance" in a.attributes)
                        self.node.get_logger().info(
                            f"[3D LiDAR PRIORITY] Using {len(lidar_agents)} LiDAR detections, "
                            f"min_distance={min_dist:.2f}m"
                        )
        except Exception as e:
            if self.node:
                self.node.get_logger().warn(f"Failed to decode 3D LiDAR in decode_agents: {e}")
        
        # 如果 LiDAR 没有检测到，尝试深度相机
        depth_agents: List[AgentState] = []
        try:
            if self.use_ros and self.ros_config.use_depth_camera and self._latest_depth is not None:
                depth_agents = self._decode_from_depth_camera()
                if depth_agents and not lidar_agents:  # 只有在LiDAR没有检测到时才使用深度相机
                    if self.node and self._tick_count % 20 == 0:
                        self.node.get_logger().info(f"[DEPTH CAMERA] Using {len(depth_agents)} depth detections")
        except Exception as e:
            if self.node:
                self.node.get_logger().warn(f"Failed to decode depth camera: {e}")
        
        # 总是执行 YOLO 检测用于可视化（即使LiDAR已经检测到物体）
        # 注意：YOLO检测频率受发布间隔限制，避免过于频繁
        yolo_agents: List[AgentState] = []
        try:
            if self.use_ros and self.ros_config.use_yolo_detection:
                # 添加调试日志，检查图像是否接收
                if self._latest_image is None:
                    if self.node and self._tick_count % 50 == 0:  # 每50个tick输出一次，减少日志
                        self.node.get_logger().warn(
                            "[YOLO] use_yolo_detection=True but _latest_image is None. "
                            "Waiting for camera image..."
                        )
                else:
                    # 检查是否应该执行YOLO检测（基于时间间隔，而不是tick计数）
                    should_run_yolo = False
                    if self.node:
                        current_time = self.node.get_clock().now().nanoseconds / 1e9
                        # 如果距离上次检测超过间隔，或者这是第一次运行，则执行
                        time_since_last = current_time - self._last_yolo_detection_time
                        if (time_since_last >= self._yolo_detection_interval or 
                            self._last_yolo_detection_time == 0.0):
                            should_run_yolo = True
                            self._last_yolo_detection_time = current_time
                    
                    if should_run_yolo:
                        # 图像已接收，执行YOLO检测
                        if self.node and self._tick_count % 20 == 0:  # 每20个tick输出一次日志
                            self.node.get_logger().info(
                                f"[YOLO] Running YOLO detection, tick={self._tick_count}, "
                                f"image available=True (shape={self._latest_image.width}x{self._latest_image.height})"
                            )
                        yolo_agents = self._decode_from_yolo()
                        # YOLO 仅用于可视化，不返回作为主要检测结果
                        if self.node and self._tick_count % 20 == 0:  # 每20个tick输出一次
                            self.node.get_logger().info(
                                f"[YOLO] Detection completed, found {len(yolo_agents)} agents "
                                f"(visualization only, not used for navigation)"
                            )
        except Exception as e:
            if self.node:
                self.node.get_logger().warn(f"[YOLO] Failed in decode_agents: {e}")
                import traceback
                self.node.get_logger().debug(traceback.format_exc())
        
        # 返回检测结果：优先LiDAR，其次深度相机，YOLO仅用于可视化
        if lidar_agents:
            return lidar_agents
        elif depth_agents:
            return depth_agents
        
        # 离线模式：使用 2D LiDAR 数据（旧方法，可能检测到墙壁）
        if fused_map is not None:
        agents: List[AgentState] = []
        num_agents = min(5, fused_map.shape[0])
        for idx in range(num_agents):
            y, x = fused_map[idx, :2]
            vy, vx = fused_map[idx, 2:4]
            agent = AgentState(
                agent_id=f"agent_{idx}",
                position=(float(x), float(y)),
                velocity=(float(vx), float(vy)),
            )
            agents.append(agent)
        return agents

        # ROS 模式：如果没有检测到任何物体，返回空列表
        return []

    def _decode_from_3d_lidar(self) -> List[AgentState]:
        """从 3D LiDAR 点云中检测周围所有物体（简化版：优先使用点云信息）。"""
        agents: List[AgentState] = []
        if self._latest_velodyne is None or point_cloud2 is None:
            return agents
        
        try:
            # 提取点云数据 (x, y, z)
            points_gen = point_cloud2.read_points(
                self._latest_velodyne, field_names=("x", "y", "z"), skip_nans=True
            )
            points_list = []
            for point in points_gen:
                try:
                    if hasattr(point, 'x') and hasattr(point, 'y') and hasattr(point, 'z'):
                        x, y, z = float(point.x), float(point.y), float(point.z)
                    elif isinstance(point, np.ndarray) and point.dtype.names:
                        x, y, z = float(point['x']), float(point['y']), float(point['z'])
                    elif isinstance(point, (list, tuple)) and len(point) >= 3:
                        x, y, z = float(point[0]), float(point[1]), float(point[2])
                    else:
                        x, y, z = float(point['x']), float(point['y']), float(point['z'])
                    points_list.append([x, y, z])
                except (TypeError, KeyError, IndexError, AttributeError):
                    continue
            
            if not points_list:
                return agents
            
            points = np.array(points_list, dtype=np.float32)
            
            # 简化过滤：只去除机器人自身（0.3m 内）和过远点（15m 外）
            # 放宽高度限制，检测所有高度的物体（包括静态和动态）
            dist_2d = np.sqrt(points[:, 0]**2 + points[:, 1]**2)
            mask = (dist_2d > 0.3) & (dist_2d < 15.0) & (np.abs(points[:, 2]) < 2.0)  # 高度范围 -2m 到 +2m
            points = points[mask]
            
            if len(points) == 0:
                return agents
            
            xy_points = points[:, :2]
            
            # 计算速度（如果有上一帧）
            dt = 0.5  # 默认时间间隔
            velocities = np.zeros((len(xy_points), 2))
            if self._prev_velodyne_points is not None and len(self._prev_velodyne_points) > 0:
                prev_xy = self._prev_velodyne_points[:, :2]
                for i, point in enumerate(xy_points):
                    distances = np.sqrt(np.sum((prev_xy - point)**2, axis=1))
                    closest_idx = np.argmin(distances)
                    if distances[closest_idx] < 1.0:  # 放宽匹配阈值到 1.0m
                        displacement = point - prev_xy[closest_idx]
                        velocities[i] = displacement / dt
            
            # 简化的聚类：使用更大的网格（1.0m），降低点数要求
            grid_size = 1.0  # 增大网格到 1.0m，减少聚类数量
            if len(xy_points) > 0:
                x_min, x_max = xy_points[:, 0].min() - 1.0, xy_points[:, 0].max() + 1.0
                y_min, y_max = xy_points[:, 1].min() - 1.0, xy_points[:, 1].max() + 1.0
                
                x_indices = ((xy_points[:, 0] - x_min) / grid_size).astype(int)
                y_indices = ((xy_points[:, 1] - y_min) / grid_size).astype(int)
                
                clusters = {}
                for i in range(len(xy_points)):
                    key = (x_indices[i], y_indices[i])
                    if key not in clusters:
                        clusters[key] = []
                    clusters[key].append(i)
                
                # 提取每个聚类（降低点数要求到 1 个点）
                agent_idx = 0
                for key, indices in clusters.items():
                    if len(indices) < 1:  # 降低到 1 个点即可
                        continue
                    
                    cluster_points = xy_points[indices]
                    cluster_velocities = velocities[indices]
                    
                    # 使用中位数作为中心（更鲁棒）
                    center = np.median(cluster_points, axis=0)
                    avg_velocity = np.mean(cluster_velocities, axis=0) if len(cluster_velocities) > 0 else np.array([0.0, 0.0])
                    
                    # 转换到世界坐标系
                    # 首先计算相对坐标（相对于机器人）
                    rel_x = float(center[0])
                    rel_y = float(center[1])
                    
                    if self.ros_config.invert_lidar_x:
                        rel_x = -rel_x
                    
                    # 计算到机器人的距离（使用相对坐标）
                    distance = np.sqrt(rel_x**2 + rel_y**2)
                    
                    # 转换到世界坐标系
                    if self._robot_position is not None:
                        world_x = float(self._robot_position[0] + rel_x)
                        world_y = float(self._robot_position[1] + rel_y)
                    else:
                        # 如果没有机器人位置，使用相对坐标作为世界坐标
                        world_x = float(rel_x)
                        world_y = float(rel_y)
                    
                    agent = AgentState(
                        agent_id=f"lidar_obj_{agent_idx}",
                        position=(world_x, world_y),
                        velocity=(float(avg_velocity[0]), float(avg_velocity[1])),
                        detection_sources=["lidar"],
                        confidence=min(len(indices) / 10.0, 1.0),  # 降低点数要求
                        attributes={"distance": float(distance), "point_count": len(indices)},
                    )
                    agents.append(agent)
                    agent_idx += 1
                    
                    if agent_idx >= 20:  # 增加最大检测数量到 20 个
                        break
                
                # 按距离排序，最近的在前
                agents.sort(key=lambda a: a.attributes.get("distance", 999.0))
            
            # 更新点云摘要（用于风险计算）
            self._prev_velodyne_points = points
            self._update_lidar_proximity_summary(points, velocities)
            
            # 调试信息
            if self.node and self._tick_count % 20 == 0 and len(agents) > 0:
                min_dist = min(a.attributes.get("distance", 999.0) for a in agents)
                self.node.get_logger().info(
                    f"[3D LiDAR] Detected {len(agents)} objects, min_distance={min_dist:.2f}m, "
                    f"total_points={len(points)}"
                )
            
        except Exception as e:
            if self.node:
                self.node.get_logger().warn(f"Failed to decode 3D LiDAR: {e}")
                import traceback
                self.node.get_logger().debug(traceback.format_exc())
        
        return agents

    def _update_lidar_proximity_summary(self, points: np.ndarray, velocities: np.ndarray) -> None:
        if points.size == 0:
            self._lidar_proximity_summary = {
                "min_distance": 10.0,
                "mean_distance": 10.0,
                "close_density": 0.0,
                "max_speed": 0.0,
            }
            return

        distances = np.linalg.norm(points[:, :2], axis=1)
        min_distance = float(np.min(distances))
        mean_distance = float(np.mean(distances))
        close_density = float(np.mean(distances < 3.0))
        if velocities is not None and velocities.size > 0:
            speed_mags = np.linalg.norm(velocities, axis=1)
            max_speed = float(speed_mags.max())
        else:
            max_speed = 0.0

        self._lidar_proximity_summary = {
            "min_distance": min(min_distance, 10.0),
            "mean_distance": min(mean_distance, 10.0),
            "close_density": close_density,
            "max_speed": max_speed,
        }

    def get_lidar_proximity_summary(self) -> Dict[str, float]:
        """返回 LiDAR 聚类的距离摘要，用于风险评估。"""
        return dict(self._lidar_proximity_summary)

    def _decode_from_model_states(self) -> List[AgentState]:
        """从 Gazebo 模型状态中提取移动盒子（actors）。"""
        agents: List[AgentState] = []
        if self._latest_model_states is None:
            return agents
        
        # 四个移动盒子的名称（根据 hospital.world 中的定义）
        box_names = ["nurse_static_01", "nurse_static_02", "staff_static_01", "elevator_staff_static"]
        
        for idx, name in enumerate(self._latest_model_states.name):
            if name in box_names:
                pose = self._latest_model_states.pose[idx]
                twist = self._latest_model_states.twist[idx]
                agent = AgentState(
                    agent_id=name,
                    position=(float(pose.position.x), float(pose.position.y)),
                    velocity=(float(twist.linear.x), float(twist.linear.y)),
                )
                agents.append(agent)
        
        return agents

    def _decode_from_depth_camera(self) -> List[AgentState]:
        """从深度相机点云中检测移动盒子（使用聚类和速度估计）。"""
        agents: List[AgentState] = []
        if self._latest_depth is None or point_cloud2 is None:
            return agents
        
        try:
            # 限制处理的点云数量，避免性能问题
            max_depth_points = 10000  # 最多处理 10000 个点
            
            # 提取点云数据 (x, y, z)
            # 深度相机坐标系：Z 前，X 右，Y 下（ROS 标准相机坐标系）
            points_gen = point_cloud2.read_points(
                self._latest_depth, field_names=("x", "y", "z"), skip_nans=True
            )
            points_list = []
            point_count = 0
            for point in points_gen:
                if point_count >= max_depth_points:
                    break
                try:
                    if hasattr(point, 'x'):
                        x, y, z = point.x, point.y, point.z
                    elif isinstance(point, (list, tuple)) and len(point) >= 3:
                        x, y, z = float(point[0]), float(point[1]), float(point[2])
                    else:
                        x, y, z = float(point['x']), float(point['y']), float(point['z'])
                    # 只处理有效的点（非无穷大和 NaN）
                    if np.isfinite(x) and np.isfinite(y) and np.isfinite(z):
                        points_list.append([x, y, z])
                        point_count += 1
                except (TypeError, KeyError, IndexError, AttributeError):
                    continue
            
            if not points_list:
                if self.node and self._tick_count % 50 == 0:
                    self.node.get_logger().debug("No valid depth points found")
                return agents
            
            points = np.array(points_list, dtype=np.float32)
            
            # 深度相机坐标系：Z 前，X 右，Y 下
            # 转换为机器人坐标系：X 前，Y 左，Z 上
            # 变换：robot_x = z, robot_y = -x, robot_z = -y
            robot_points = np.zeros_like(points)
            robot_points[:, 0] = points[:, 2]   # robot_x = camera_z (前方)
            robot_points[:, 1] = -points[:, 0]  # robot_y = -camera_x (左侧)
            robot_points[:, 2] = -points[:, 1]  # robot_z = -camera_y (上方)
            
            # 过滤：距离在 0.5-8m，高度在 0.3-1.5m（盒子高度范围）
            dist_2d = np.sqrt(robot_points[:, 0]**2 + robot_points[:, 1]**2)
            mask = (dist_2d > 0.5) & (dist_2d < 8.0) & (robot_points[:, 2] > 0.3) & (robot_points[:, 2] < 1.5)
            robot_points = robot_points[mask]
            
            if len(robot_points) == 0:
                return agents
            
            xy_points = robot_points[:, :2]
            
            # 计算速度（如果有上一帧）
            velocities = np.zeros((len(xy_points), 2))
            if (self._prev_depth_points is not None and len(self._prev_depth_points) > 0 
                and self._prev_depth_timestamp is not None):
                try:
                    prev_xy = self._prev_depth_points[:, :2]
                    # 计算时间差
                    curr_time = self._latest_depth.header.stamp.sec + self._latest_depth.header.stamp.nanosec * 1e-9
                    prev_time = self._prev_depth_timestamp.sec + self._prev_depth_timestamp.nanosec * 1e-9
                    time_diff = curr_time - prev_time
                    if time_diff > 0 and time_diff < 1.0:  # 合理的时间间隔
                        # 优化：只计算前 100 个点的速度，避免性能问题
                        max_vel_points = min(100, len(xy_points))
                        for i in range(max_vel_points):
                            point = xy_points[i]
                            distances = np.sqrt(np.sum((prev_xy - point)**2, axis=1))
                            closest_idx = np.argmin(distances)
                            if distances[closest_idx] < 0.5:
                                velocities[i] = (point - prev_xy[closest_idx]) / time_diff
                except Exception as e:
                    # 速度计算失败不影响检测
                    if self.node:
                        self.node.get_logger().debug(f"Failed to calculate depth velocity: {e}")
            
            # 简单的网格聚类
            grid_size = 0.4  # 稍微小一点的网格，因为深度相机更精确
            x_min, x_max = xy_points[:, 0].min() - 0.5, xy_points[:, 0].max() + 0.5
            y_min, y_max = xy_points[:, 1].min() - 0.5, xy_points[:, 1].max() + 0.5
            
            x_indices = ((xy_points[:, 0] - x_min) / grid_size).astype(int)
            y_indices = ((xy_points[:, 1] - y_min) / grid_size).astype(int)
            
            clusters = {}
            for i in range(len(xy_points)):
                key = (x_indices[i], y_indices[i])
                if key not in clusters:
                    clusters[key] = []
                clusters[key].append(i)
            
            agent_idx = 0
            for key, indices in clusters.items():
                if len(indices) < 5:  # 至少需要 5 个点（深度相机精度更高）
                    continue
                
                cluster_points = xy_points[indices]
                cluster_velocities = velocities[indices]
                
                center = np.median(cluster_points, axis=0)
                avg_velocity = np.mean(cluster_velocities, axis=0)
                
                # 转换到世界坐标系
                if self._robot_position is not None:
                    rel_x = float(center[0])
                    rel_y = float(center[1])
                    world_x = float(self._robot_position[0] + rel_x)
                    world_y = float(self._robot_position[1] + rel_y)
                else:
                    world_x = float(center[0])
                    world_y = float(center[1])
                
                agent = AgentState(
                    agent_id=f"depth_box_{agent_idx}",
                    position=(world_x, world_y),
                    velocity=(float(avg_velocity[0]), float(avg_velocity[1])),
                    detection_sources=["depth"],
                    confidence=min(len(indices) / 30.0, 1.0),  # 点数越多置信度越高
                )
                agents.append(agent)
                agent_idx += 1
                
                if agent_idx >= 4:
                    break
            
            # 保存当前帧用于下一帧速度计算
            self._prev_depth_points = robot_points
            self._prev_depth_timestamp = self._latest_depth.header.stamp
            
        except Exception as e:
            if self.node:
                self.node.get_logger().warn(f"Failed to decode depth camera: {e}")
                import traceback
                self.node.get_logger().debug(traceback.format_exc())
        
        return agents

    def _fuse_detections(
        self, lidar_agents: List[AgentState], depth_agents: List[AgentState]
    ) -> List[AgentState]:
        """融合 LiDAR 和深度相机的检测结果。"""
        if not lidar_agents and not depth_agents:
            return []
        
        if not lidar_agents:
            return depth_agents
        if not depth_agents:
            return lidar_agents
        
        # 将检测结果融合
        # 如果两个传感器检测到同一目标（距离小于阈值），合并为一个
        fused: List[AgentState] = []
        used_depth = set()
        
        for lidar_agent in lidar_agents:
            best_match = None
            best_dist = float('inf')
            
            for i, depth_agent in enumerate(depth_agents):
                if i in used_depth:
                    continue
                dist = np.sqrt(
                    (lidar_agent.position[0] - depth_agent.position[0])**2 +
                    (lidar_agent.position[1] - depth_agent.position[1])**2
                )
                if dist < best_dist and dist < self.ros_config.fusion_distance_threshold:
                    best_dist = dist
                    best_match = (i, depth_agent)
            
            if best_match:
                # 融合两个检测结果：加权平均位置和速度
                idx, depth_agent = best_match
                used_depth.add(idx)
                
                # 加权平均（置信度越高权重越大）
                w_lidar = lidar_agent.confidence
                w_depth = depth_agent.confidence
                total_w = w_lidar + w_depth
                
                fused_pos = (
                    (lidar_agent.position[0] * w_lidar + depth_agent.position[0] * w_depth) / total_w,
                    (lidar_agent.position[1] * w_lidar + depth_agent.position[1] * w_depth) / total_w,
                )
                fused_vel = (
                    (lidar_agent.velocity[0] * w_lidar + depth_agent.velocity[0] * w_depth) / total_w,
                    (lidar_agent.velocity[1] * w_lidar + depth_agent.velocity[1] * w_depth) / total_w,
                )
                
                fused_agent = AgentState(
                    agent_id=f"fused_box_{len(fused)}",
                    position=fused_pos,
                    velocity=fused_vel,
                    detection_sources=["lidar", "depth"],
                    confidence=min(w_lidar + w_depth, 1.0),
                )
                fused.append(fused_agent)
            else:
                # 只有 LiDAR 检测到
                fused.append(lidar_agent)
        
        # 添加未被匹配的深度相机检测结果
        for i, depth_agent in enumerate(depth_agents):
            if i not in used_depth:
                fused.append(depth_agent)
        
        # 限制数量并重新编号
        fused = fused[:4]
        for i, agent in enumerate(fused):
            agent.agent_id = f"box_{i}"
        
        return fused

    def _decode_from_yolo(self) -> List[AgentState]:
        """使用 YOLO 从 RGB 图像中检测目标（人、盒子等）。"""
        agents: List[AgentState] = []
        if self._latest_image is None:
            if self.node and self._tick_count % 30 == 0:
                self.node.get_logger().warn("[YOLO] _decode_from_yolo called but _latest_image is None")
            return agents
        
        try:
            # 延迟加载 YOLO 模型
            if self._yolo_model is None:
                if self.node:
                    self.node.get_logger().info("[YOLO] Loading YOLO model (first time)...")
                try:
                    from ultralytics import YOLO
                    if self.ros_config.yolo_model_path:
                        self._yolo_model = YOLO(self.ros_config.yolo_model_path)
                        if self.node:
                            self.node.get_logger().info(f"[YOLO] Loaded YOLO model from {self.ros_config.yolo_model_path}")
                    else:
                        # 使用预训练的 YOLOv8n（nano，速度快）
                        # 如果模型不存在，会自动下载
                        if self.node:
                            self.node.get_logger().info("[YOLO] Loading default YOLOv8n model (may download if not cached)...")
                        self._yolo_model = YOLO("yolov8n.pt")
                        if self.node:
                            self.node.get_logger().info("[YOLO] Loaded default YOLOv8n model successfully")
                except (ImportError, OSError, Exception) as e:
                    if self.node:
                        self.node.get_logger().error(
                            f"[YOLO] Failed to load model ({type(e).__name__}: {e}), YOLO detection disabled. "
                            f"Install with: pip install ultralytics"
                        )
                        import traceback
                        self.node.get_logger().error(traceback.format_exc())
                    # 标记为不可用，避免重复尝试
                    self._yolo_model = False
                    return agents
            
            # 如果模型加载失败（False 表示不可用）
            if self._yolo_model is False:
                if self.node and self._tick_count % 30 == 0:
                    self.node.get_logger().warn("[YOLO] Model marked as unavailable (False), skipping detection")
                # 即使 YOLO 不可用，也发布原图用于调试
                rgb_image = self.get_latest_rgb_image()
                if rgb_image is not None and self._yolo_image_pub is not None:
                    self._publish_visualization_image(rgb_image, [])
                return agents
            
            # 获取 RGB 图像
            rgb_image = self.get_latest_rgb_image()
            if rgb_image is None:
                return agents
            
            # 运行 YOLO 检测
            # 我们主要关注：person (0), 但也检测其他常见物体（如 box, chair 等）
            # 对于标准 COCO 模型，person=0, chair=56, 但我们先检测所有物体
            if self.node:
                self.node.get_logger().info(f"[YOLO] Running detection on image shape={rgb_image.shape}")
            
            # 不限制类别，检测所有物体（包括 person, chair, box 等）
            # 使用较低的内部阈值（0.1）来获取所有可能的检测，然后在后处理中应用用户阈值
            # 这样可以查看是否有低置信度的检测被过滤
            internal_conf_threshold = min(0.1, self.ros_config.yolo_confidence_threshold)
            results = self._yolo_model.predict(
                rgb_image,
                conf=internal_conf_threshold,  # 使用较低阈值获取所有检测
                verbose=False,
                # 不限制 classes，检测所有物体
            )
            
            if self.node:
                self.node.get_logger().info(f"[YOLO] Prediction completed, results count={len(results) if results else 0}")
            
            if not results or len(results) == 0:
                # 即使没有检测到目标，也发布原图（带"无检测"标签）
                vis_image = rgb_image.copy()
                try:
                    import cv2
                    # 在图像上添加"无检测"文本
                    cv2.putText(
                        vis_image,
                        "No YOLO detections",
                        (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 255, 0),
                        2,
                    )
                except ImportError:
                    pass
                self._yolo_vis_image = vis_image
                self._publish_visualization_image(vis_image, [])
                if self.node:
                    self.node.get_logger().info("[YOLO] No detections, published original image with 'No YOLO detections' label")
                return agents
            
            result = results[0]
            h, w = rgb_image.shape[:2]
            image_area = h * w
            
            # 解析检测结果
            if result.boxes is not None:
                boxes = result.boxes.xyxy.cpu().numpy()  # x1, y1, x2, y2
                confidences = result.boxes.conf.cpu().numpy()
                classes = result.boxes.cls.cpu().numpy()
                
                # 获取类别名称（COCO 数据集）
                try:
                    class_names = result.names  # YOLO 结果包含类别名称映射
                except AttributeError:
                    # 如果没有名称映射，使用默认 COCO 类别
                    class_names = {
                        0: "person", 1: "bicycle", 2: "car", 3: "motorcycle", 4: "airplane",
                        5: "bus", 6: "train", 7: "truck", 8: "boat", 9: "traffic light",
                        10: "fire hydrant", 11: "stop sign", 12: "parking meter", 13: "bench",
                        14: "bird", 15: "cat", 16: "dog", 17: "horse", 18: "sheep", 19: "cow",
                        20: "elephant", 21: "bear", 22: "zebra", 23: "giraffe", 24: "backpack",
                        25: "umbrella", 26: "handbag", 27: "tie", 28: "suitcase", 29: "frisbee",
                        30: "skis", 31: "snowboard", 32: "sports ball", 33: "kite", 34: "baseball bat",
                        35: "baseball glove", 36: "skateboard", 37: "surfboard", 38: "tennis racket",
                        39: "bottle", 40: "wine glass", 41: "cup", 42: "fork", 43: "knife",
                        44: "spoon", 45: "bowl", 46: "banana", 47: "apple", 48: "sandwich",
                        49: "orange", 50: "broccoli", 51: "carrot", 52: "hot dog", 53: "pizza",
                        54: "donut", 55: "cake", 56: "chair", 57: "couch", 58: "potted plant",
                        59: "bed", 60: "dining table", 61: "toilet", 62: "tv", 63: "laptop",
                        64: "mouse", 65: "remote", 66: "keyboard", 67: "cell phone", 68: "microwave",
                        69: "oven", 70: "toaster", 71: "sink", 72: "refrigerator", 73: "book",
                        74: "clock", 75: "vase", 76: "scissors", 77: "teddy bear", 78: "hair drier",
                        79: "toothbrush"
                    }
                
                # 详细调试日志：显示所有检测结果（包括被过滤的）
                if self.node:
                    all_detections_info = []
                    valid_detections_info = []
                    filtered_detections_info = []
                    
                    for cls_id, conf in zip(classes, confidences):
                        cls_name = class_names.get(int(cls_id), f"class_{int(cls_id)}")
                        det_str = f"{cls_name}({conf:.3f})"
                        all_detections_info.append(det_str)
                        if conf >= self.ros_config.yolo_confidence_threshold:
                            valid_detections_info.append(det_str)
                        else:
                            filtered_detections_info.append(det_str)
                    
                    self.node.get_logger().info(
                        f"[YOLO] Total {len(boxes)} detections (internal threshold=0.1), "
                        f"valid {len(valid_detections_info)} (user threshold={self.ros_config.yolo_confidence_threshold}): "
                        f"{', '.join(valid_detections_info) if valid_detections_info else 'none'}"
                    )
                    
                    # 显示被过滤的检测
                    if filtered_detections_info:
                        self.node.get_logger().info(
                            f"[YOLO] Filtered {len(filtered_detections_info)} low-confidence detections: "
                            f"{', '.join(filtered_detections_info)}"
                        )
                
                # 应用用户设置的置信度阈值
                for i, (box, conf, cls) in enumerate(zip(boxes, confidences, classes)):
                    # 检查是否被置信度阈值过滤
                    if conf < self.ros_config.yolo_confidence_threshold:
                        continue  # 跳过低置信度检测
                    
                    # 获取类别名称
                    cls_id = int(cls)
                    cls_name = class_names.get(cls_id, f"class_{cls_id}")
                    
                    # 计算边界框面积和图像占比
                    x1, y1, x2, y2 = box
                    box_area = (x2 - x1) * (y2 - y1)
                    area_ratio = box_area / image_area
                    
                    # 根据边界框面积估计距离
                    # 面积越大（占比越大），距离越近
                    # 使用经验公式：distance ≈ base_distance / sqrt(area_ratio)
                    # 当 area_ratio = 0.1 (10% 面积) 时，距离约 2m
                    # 当 area_ratio = 0.4 (40% 面积) 时，距离约 1m
                    base_distance = 2.0
                    if area_ratio > 0.01:  # 至少占 1% 的面积
                        estimated_distance = base_distance / np.sqrt(area_ratio)
                        # 限制在合理范围内（0.5m - 10m）
                        estimated_distance = max(0.5, min(10.0, estimated_distance))
                    else:
                        estimated_distance = 10.0
                    
                    # 计算边界框中心在图像中的位置
                    center_x = (x1 + x2) / 2.0
                    center_y = (y1 + y2) / 2.0
                    
                    # 将图像坐标转换为机器人坐标系
                    # 假设相机 FOV 约为 60 度（1.047 弧度）
                    camera_fov = 1.047  # 从 URDF 中获取
                    focal_length = w / (2.0 * np.tan(camera_fov / 2.0))
                    
                    # 计算相对于相机的角度（左右）
                    image_center_x = w / 2.0
                    pixel_offset_x = center_x - image_center_x
                    angle_x = np.arctan(pixel_offset_x / focal_length)
                    
                    # 计算相对于相机的角度（上下）
                    image_center_y = h / 2.0
                    pixel_offset_y = center_y - image_center_y
                    angle_y = np.arctan(pixel_offset_y / focal_length)
                    
                    # 转换为机器人坐标系（X 前，Y 左）
                    # 相机坐标系：Z 前，X 右，Y 下
                    # 机器人坐标系：X 前，Y 左
                    robot_x = estimated_distance * np.cos(angle_x)
                    robot_y = -estimated_distance * np.sin(angle_x)  # 左侧为正
                    
                    # 转换到世界坐标系
                    if self._robot_position is not None:
                        world_x = self._robot_position[0] + robot_x
                        world_y = self._robot_position[1] + robot_y
                    else:
                        world_x = robot_x
                        world_y = robot_y
                    
                    # 置信度基于 YOLO 置信度和面积占比（面积越大，置信度越高）
                    visual_confidence = conf * min(area_ratio * 3.0, 1.0)  # 面积占比影响置信度
                    
                    agent = AgentState(
                        agent_id=f"yolo_{cls_name}_{i}",
                        position=(float(world_x), float(world_y)),
                        velocity=(0.0, 0.0),  # YOLO 无法直接估计速度
                        detection_sources=["yolo"],
                        confidence=float(visual_confidence),
                        attributes={
                            "bbox_area_ratio": float(area_ratio),
                            "estimated_distance": float(estimated_distance),
                            "yolo_confidence": float(conf),
                            "yolo_class_id": cls_id,  # 保存类别ID
                            "yolo_class_name": cls_name,  # 保存类别名称
                            "bbox": [float(x1), float(y1), float(x2), float(y2)],  # 用于可视化
                        },
                    )
                    agents.append(agent)
            
            # 可视化检测结果（无论是否有检测都发布，便于调试）
            try:
                import cv2
                if agents:
                    vis_image = self._visualize_yolo_detections(rgb_image, agents)
                else:
                    # 没有检测到目标，发布原图
                    vis_image = rgb_image.copy()
                self._yolo_vis_image = vis_image
                
                # 发布可视化图像
                self._publish_visualization_image(vis_image, agents)
            except ImportError:
                # OpenCV 不可用，跳过可视化
                if self.node:
                    self.node.get_logger().debug("OpenCV not available for YOLO visualization")
            
        except Exception as e:
            if self.node:
                self.node.get_logger().warn(f"Failed to decode YOLO: {e}")
                import traceback
                self.node.get_logger().debug(traceback.format_exc())
        
        return agents

    def _publish_visualization_image(
        self, vis_image: np.ndarray, agents: List[AgentState]
    ) -> None:
        """发布可视化图像到 ROS 话题。"""
        if self._yolo_image_pub is None:
            return
        
        # 限制发布频率，匹配原始图像频率（约3Hz，间隔0.3秒）
        # 注意：这个检查已经在 decode_agents 中做了，这里只是双重保险
        if self.node:
            current_time = self.node.get_clock().now().nanoseconds / 1e9
            time_since_last = current_time - self._last_yolo_publish_time
            if time_since_last < self._yolo_publish_interval and self._last_yolo_publish_time > 0.0:
                # 只在调试时输出，避免日志过多
                if self.node and self._tick_count % 100 == 0:
                    self.node.get_logger().debug(
                        f"[YOLO VIS] Skipping publish (too soon: {time_since_last:.3f}s < {self._yolo_publish_interval}s)"
                    )
                return  # 跳过，发布太频繁
            self._last_yolo_publish_time = current_time
        
        # 确保 cv_bridge 已初始化
        if self._cv_bridge is None:
            try:
                from cv_bridge import CvBridge
                self._cv_bridge = CvBridge()
            except (ImportError, AttributeError, Exception) as e:
                if self.node:
                    self.node.get_logger().warn(f"cv_bridge not available: {e}")
                return
        
        if self._latest_image is None:
            return
        
        try:
            import cv2
            # 确保图像是 BGR 格式（OpenCV 标准）
            if len(vis_image.shape) == 3 and vis_image.shape[2] == 3:
                # 检查是否是 RGB（需要转换）
                vis_bgr = cv2.cvtColor(vis_image, cv2.COLOR_RGB2BGR)
            else:
                vis_bgr = vis_image
            
            ros_image = self._cv_bridge.cv2_to_imgmsg(vis_bgr, "bgr8")
            # 使用当前时间戳，确保时间戳是递增的（避免 RViz 丢弃旧时间戳的帧导致闪烁）
            if self.node:
                ros_image.header.stamp = self.node.get_clock().now().to_msg()
            else:
                ros_image.header = self._latest_image.header  # 回退到原图像的时间戳
            ros_image.header.frame_id = "g1_rgbd_camera_optical_frame"  # 设置正确的 frame_id
            
            # 发布到新话题（总是发布）
            if self._yolo_image_pub is not None:
                self._yolo_image_pub.publish(ros_image)
            
            # 如果配置了，也发布到原话题
            if self._yolo_image_pub_original is not None:
                self._yolo_image_pub_original.publish(ros_image)
            
            if self.node:  # 每次发布都输出日志，便于调试
                topics_published = ["/g1/yolo_detections/annotated_image"]
                if self._yolo_image_pub_original is not None:
                    topics_published.append("/g1/g1_rgbd_camera/image_raw")
                self.node.get_logger().info(
                    f"[YOLO VIS] Published visualization image: shape={vis_image.shape}, "
                    f"detections={len(agents)}, topics={', '.join(topics_published)}"
                )
        except Exception as e:
            if self.node:
                self.node.get_logger().warn(f"Failed to publish YOLO visualization: {e}")
                import traceback
                self.node.get_logger().debug(traceback.format_exc())

    def _visualize_yolo_detections(
        self, image: np.ndarray, agents: List[AgentState]
    ) -> np.ndarray:
        """在图像上绘制 YOLO 检测结果（边界框、标签、置信度）。"""
        try:
            import cv2
        except ImportError:
            # 如果没有 OpenCV，返回原图
            return image
        
        # 复制图像，避免修改原图
        vis_image = image.copy()
        
        # 如果图像是 RGB，转换为 BGR（OpenCV 使用 BGR）
        if len(vis_image.shape) == 3 and vis_image.shape[2] == 3:
            vis_image_bgr = cv2.cvtColor(vis_image, cv2.COLOR_RGB2BGR)
        else:
            vis_image_bgr = vis_image
        
        h, w = vis_image.shape[:2]
        
        for agent in agents:
            if "bbox" not in agent.attributes:
                continue
            
            x1, y1, x2, y2 = agent.attributes["bbox"]
            x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
            
            # 获取置信度和距离信息
            conf = agent.attributes.get("yolo_confidence", agent.confidence)
            distance = agent.attributes.get("estimated_distance", 0.0)
            area_ratio = agent.attributes.get("bbox_area_ratio", 0.0)
            class_name = agent.attributes.get("yolo_class_name", "object")  # 获取类别名称
            
            # 根据置信度和距离选择颜色
            # 高置信度 + 近距离 = 红色（危险/接近）
            # 中等置信度 = 黄色
            # 低置信度 = 绿色
            if conf > 0.7 and distance < 2.0:
                color = (0, 0, 255)  # 红色 (BGR)
            elif conf > 0.5:
                color = (0, 255, 255)  # 黄色
            else:
                color = (0, 255, 0)  # 绿色
            
            # 绘制边界框
            thickness = 2
            cv2.rectangle(vis_image_bgr, (x1, y1), (x2, y2), color, thickness)
            
            # 准备标签文本（使用实际的类别名称）
            label = f"{class_name} {conf:.2f}"
            info_text = f"Dist: {distance:.2f}m"
            area_text = f"Area: {area_ratio*100:.1f}%"
            
            # 计算文本位置
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.5
            font_thickness = 1
            
            # 获取文本大小
            (label_w, label_h), _ = cv2.getTextSize(label, font, font_scale, font_thickness)
            (info_w, info_h), _ = cv2.getTextSize(info_text, font, font_scale, font_thickness)
            (area_w, area_h), _ = cv2.getTextSize(area_text, font, font_scale, font_thickness)
            
            # 绘制标签背景
            label_y = y1 - 10 if y1 > 40 else y2 + 25
            text_height = label_h + info_h + area_h + 15
            cv2.rectangle(
                vis_image_bgr,
                (x1, label_y - text_height),
                (x1 + max(label_w, info_w, area_w) + 10, label_y),
                color,
                -1,
            )
            
            # 绘制标签文本
            text_y = label_y - text_height + label_h + 3
            cv2.putText(
                vis_image_bgr,
                label,
                (x1 + 5, text_y),
                font,
                font_scale,
                (255, 255, 255),  # 白色文字
                font_thickness,
                cv2.LINE_AA,
            )
            text_y += info_h + 3
            cv2.putText(
                vis_image_bgr,
                info_text,
                (x1 + 5, text_y),
                font,
                font_scale,
                (255, 255, 255),
                font_thickness,
                cv2.LINE_AA,
            )
            text_y += area_h + 3
            cv2.putText(
                vis_image_bgr,
                area_text,
                (x1 + 5, text_y),
                font,
                font_scale,
                (255, 255, 255),
                font_thickness,
                cv2.LINE_AA,
            )
        
        # 如果原图是 RGB，转换回 RGB
        if len(vis_image.shape) == 3 and vis_image.shape[2] == 3:
            vis_image = cv2.cvtColor(vis_image_bgr, cv2.COLOR_BGR2RGB)
        else:
            vis_image = vis_image_bgr
        
        return vis_image

    def get_latest_yolo_visualization(self) -> Optional[np.ndarray]:
        """获取最新的 YOLO 可视化图像（numpy 数组，形状为 H×W×3，RGB 格式）。"""
        return self._yolo_vis_image

    def _fuse_with_yolo(
        self, lidar_depth_agents: List[AgentState], yolo_agents: List[AgentState]
    ) -> List[AgentState]:
        """融合 LiDAR/深度相机检测结果与 YOLO 视觉检测，YOLO 检测优先级更高。"""
        if not yolo_agents:
            return lidar_depth_agents
        if not lidar_depth_agents:
            return yolo_agents
        
        # 对于每个 YOLO 检测，寻找最近的 LiDAR/深度相机检测
        fused: List[AgentState] = []
        used_lidar_depth = set()
        
        for yolo_agent in yolo_agents:
            best_match = None
            best_dist = float('inf')
            best_idx = -1
            
            for i, lidar_depth_agent in enumerate(lidar_depth_agents):
                if i in used_lidar_depth:
                    continue
                dist = np.sqrt(
                    (yolo_agent.position[0] - lidar_depth_agent.position[0])**2 +
                    (yolo_agent.position[1] - lidar_depth_agent.position[1])**2
                )
                if dist < best_dist and dist < self.ros_config.fusion_distance_threshold * 1.5:  # YOLO 允许更大的匹配范围
                    best_dist = dist
                    best_match = lidar_depth_agent
                    best_idx = i
            
            if best_match:
                # 融合：给予 YOLO 更高的权重（因为视觉确认更可靠）
                used_lidar_depth.add(best_idx)
                
                w_yolo = yolo_agent.confidence * 2.0  # YOLO 权重加倍
                w_other = best_match.confidence
                total_w = w_yolo + w_other
                
                fused_pos = (
                    (yolo_agent.position[0] * w_yolo + best_match.position[0] * w_other) / total_w,
                    (yolo_agent.position[1] * w_yolo + best_match.position[1] * w_other) / total_w,
                )
                # 使用 LiDAR/深度相机的速度（更准确）
                fused_vel = best_match.velocity
                
                # 合并检测来源
                combined_sources = list(set(best_match.detection_sources + ["yolo"]))
                
                fused_agent = AgentState(
                    agent_id=f"fused_yolo_{len(fused)}",
                    position=fused_pos,
                    velocity=fused_vel,
                    detection_sources=combined_sources,
                    confidence=min(w_yolo + w_other, 1.0),
                    attributes={**best_match.attributes, **yolo_agent.attributes},
                )
                fused.append(fused_agent)
            else:
                # 只有 YOLO 检测到（可能是新目标或遮挡）
                fused.append(yolo_agent)
        
        # 添加未被匹配的 LiDAR/深度相机检测（可能 YOLO 未检测到）
        for i, lidar_depth_agent in enumerate(lidar_depth_agents):
            if i not in used_lidar_depth:
                fused.append(lidar_depth_agent)
        
        # 限制数量并重新编号
        fused = fused[:4]
        for i, agent in enumerate(fused):
            agent.agent_id = f"box_{i}"
        
        return fused

    # ------------------------------------------------------------------ ROS 数据处理
    def _fuse_ros_data(self) -> np.ndarray:
        if self._latest_scan is None:
            raise RuntimeError("还未收到 LiDAR 数据，无法构建 AgentState")

        ranges = np.array(self._latest_scan.ranges, dtype=np.float32)
        angles = self._latest_scan.angle_min + np.arange(len(ranges)) * self._latest_scan.angle_increment
        mask = np.isfinite(ranges)
        ranges = ranges[mask]
        angles = angles[mask]

        # 调试：记录有效的点数量
        if self.node and len(ranges) > 0:
            self.node.get_logger().debug(f"LiDAR: {len(ranges)} valid points, range: [{ranges.min():.2f}, {ranges.max():.2f}]")

        xs = ranges * np.cos(angles)
        ys = ranges * np.sin(angles)
        zeros = np.zeros_like(xs)

        fused = np.stack([ys, xs, zeros, zeros], axis=1)
        if fused.shape[0] == 0:
            fused = np.zeros((1, 4), dtype=np.float32)

        max_points = self.ros_config.max_points
        if fused.shape[0] > max_points:
            fused = fused[:max_points]

        # 简单地利用加速度估算速度分量
        if self._latest_imu is not None:
            accel = self._latest_imu.linear_acceleration
            fused[:, 2] = accel.x
            fused[:, 3] = accel.y

        return fused

    # ------------------------------------------------------------------ 对外接口
    def set_robot_position(self, position: Tuple[float, float]) -> None:
        """设置机器人当前位置（世界坐标），用于坐标转换。"""
        self._robot_position = position

    def process(self, observations: Optional[Dict[str, np.ndarray]] = None, robot_position: Optional[Tuple[float, float]] = None) -> Dict[str, AgentState]:
        """返回结构化 AgentState；ROS 模式下忽略参数，离线模式仍可传 numpy。"""
        # 更新机器人位置（如果提供）
        if robot_position is not None:
            self.set_robot_position(robot_position)
        
        self._tick_count += 1

        if self.use_ros:
            # ROS 模式：直接使用 decode_agents() 从 ROS 数据中解码
            try:
                agents = self.decode_agents(None)  # 传入 None，让 decode_agents 使用 ROS 数据
                return {agent.agent_id: agent for agent in agents}
            except Exception as e:
                # 如果解码失败（例如还没有收到传感器数据），返回空字典
                if self.node and self._tick_count % 50 == 0:  # 每50次输出一次，避免日志过多
                    self.node.get_logger().debug(f"Waiting for sensor data: {e}")
                return {}
        else:
            # 离线模式：使用提供的 observations
            if observations is None:
                raise ValueError("离线模式需要提供 observations")
        fused = self.fuse_observations(observations)
        agents = self.decode_agents(fused)
        return {agent.agent_id: agent for agent in agents}

    def dump_debug(self, agents: Dict[str, AgentState]) -> None:  # pragma: no cover
        for agent in agents.values():
            print(asdict(agent))

    def get_latest_rgb_image(self) -> Optional[np.ndarray]:
        """获取最新的 RGB 图像（numpy 数组，形状为 H×W×3）。"""
        if self._latest_image is None:
            return None
        if self._cv_bridge is None:
            try:
                from cv_bridge import CvBridge
                self._cv_bridge = CvBridge()
            except (ImportError, AttributeError, Exception) as e:
                # Handle NumPy compatibility issues and other errors
                if self.node:
                    self.node.get_logger().error(
                        f"[CAMERA] Failed to initialize cv_bridge: {e}. "
                        f"This is likely a NumPy version issue. Please run: pip install 'numpy<2.0'"
                    )
                return None
        try:
            cv_image = self._cv_bridge.imgmsg_to_cv2(self._latest_image, "rgb8")
            return cv_image
        except (AttributeError, Exception) as e:
            if self.node:
                self.node.get_logger().error(
                    f"[CAMERA] Failed to convert image: {e}. "
                    f"This is likely a NumPy version issue. Please run: pip install 'numpy<2.0'"
                )
            return None

    def get_latest_lidar_ranges(self) -> Optional[np.ndarray]:
        """获取最新的 LiDAR 扫描范围数组。"""
        if self._latest_scan is None:
            return None
        ranges = np.array(self._latest_scan.ranges, dtype=np.float32)
        return ranges[np.isfinite(ranges)]
