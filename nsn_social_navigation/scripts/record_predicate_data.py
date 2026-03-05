#!/usr/bin/env python3
"""记录 Gazebo/ROS 传感器数据用于训练谓词模型。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from sensor_msgs.msg import Image, LaserScan, PointCloud2
from sensor_msgs_py import point_cloud2

from nsn_social_navigation.data_models import AgentState
from nsn_social_navigation.grounding.symbol_grounder import RichSymbolGrounder, SymbolGrounder
from nsn_social_navigation.perception.perception_pipeline import PerceptionPipeline


class PredicateDataRecorder(Node):
    def __init__(self) -> None:
        super().__init__("predicate_data_recorder")
        self.declare_parameter("output", "data/experiments/predicate_dataset.npz")
        self.declare_parameter("max_samples", 2000)
        self.declare_parameter("sample_interval", 0.5)
        self.declare_parameter("include_visual", True)
        self.declare_parameter("include_lidar", True)
        self.declare_parameter("scene_type", "hospital")
        self.declare_parameter("crowd_level", 0.6)
        self.declare_parameter("lighting", 0.6)
        self.declare_parameter("elevator_emergency", False)

        self.output_path = Path(self.get_parameter("output").get_parameter_value().string_value)
        self.max_samples = self.get_parameter("max_samples").get_parameter_value().integer_value
        interval = self.get_parameter("sample_interval").get_parameter_value().double_value
        include_visual = self.get_parameter("include_visual").get_parameter_value().bool_value
        include_lidar = self.get_parameter("include_lidar").get_parameter_value().bool_value

        self.pipeline = PerceptionPipeline(ros_node=self)
        self.grounder = SymbolGrounder()
        self.rich_grounder = RichSymbolGrounder(
            learnable=False,
            use_visual=include_visual,
            use_lidar=include_lidar,
            use_lidar_summary=True,  # 启用 LiDAR 摘要特征（用于新模型训练）
            use_scene_context=True,
        )
        self.robot_state = AgentState(agent_id="robot", position=(0.0, 0.0), velocity=(0.0, 0.0))
        self.samples: List[Dict[str, Any]] = []

        self.create_subscription(Odometry, "/g1/odom", self._odom_callback, 10)
        self.create_subscription(Twist, "/g1/cmd_vel", self._cmd_callback, 10)
        self.create_subscription(LaserScan, "/g1/scan", self._scan_callback, 10)
        self.create_subscription(Image, "/g1/g1_rgbd_camera/image_raw", self._rgb_callback, 10)
        self.create_subscription(PointCloud2, "/g1/g1_rgbd_camera/points", self._depth_callback, 10)
        self.create_subscription(PointCloud2, "/g1_velodyne_points/out", self._velodyne_callback, 10)
        self._latest_scan: Optional[LaserScan] = None
        self._latest_rgb: Optional[Image] = None

        self.scene_context = {
            "type": self.get_parameter("scene_type").get_parameter_value().string_value or "hospital",
            "crowd_level": float(self.get_parameter("crowd_level").get_parameter_value().double_value),
            "lighting": float(self.get_parameter("lighting").get_parameter_value().double_value),
            "emergency": bool(self.get_parameter("elevator_emergency").get_parameter_value().bool_value),
        }

        self._latest_depth: Optional[PointCloud2] = None
        self._latest_velodyne: Optional[PointCloud2] = None
        self._last_logged_progress = -10

        self.create_timer(interval, self._capture_sample)
        self.get_logger().info(f"Predicate data recorder started, saving to {self.output_path}")

    def _odom_callback(self, msg: Odometry) -> None:
        pos = msg.pose.pose.position
        vel = msg.twist.twist.linear
        self.robot_state = AgentState(
            agent_id="robot",
            position=(pos.x, pos.y),
            velocity=(vel.x, vel.y),
            desired_goal=self.robot_state.desired_goal,
        )

    def _cmd_callback(self, msg: Twist) -> None:
        if self.robot_state.desired_goal is None:
            self.robot_state.desired_goal = (msg.linear.x, msg.linear.y)

    def _scan_callback(self, msg: LaserScan) -> None:
        self._latest_scan = msg

    def _rgb_callback(self, msg: Image) -> None:
        self._latest_rgb = msg

    def _depth_callback(self, msg: PointCloud2) -> None:
        self._latest_depth = msg

    def _velodyne_callback(self, msg: PointCloud2) -> None:
        self._latest_velodyne = msg

    def _capture_sample(self) -> None:
        try:
            humans = self.pipeline.process()
        except RuntimeError as exc:  # 尚未收到传感器数据
            self.get_logger().debug(str(exc))
            return

        rgb_array = self._convert_image(self._latest_rgb)
        lidar_ranges = self._convert_scan(self._latest_scan)
        depth_stats = self._convert_pointcloud(self._latest_depth)
        velodyne_stats = self._convert_pointcloud(self._latest_velodyne)
        
        # 获取 LiDAR 摘要特征（用于新模型训练）
        lidar_summary = self.pipeline.get_lidar_proximity_summary()

        for human in humans.values():
            feature = self.grounder.build_feature_vector(self.robot_state, human)
            close_label = int(feature[0] < self.grounder.distance_threshold)
            fast_label = int(feature[1] > self.grounder.speed_threshold)
            predicate_labels = (close_label, fast_label)

            # 简单的 ToM 标签：判断目标是否在机器人前方以及是否急需通行
            goal_label = int(human.position[1] > self.robot_state.position[1])
            intent_label = int(close_label and fast_label)
            rich_feature = self.rich_grounder.build_rich_feature_vector(
                self.robot_state,
                human,
                rgb_image=rgb_array,
                lidar_scan=lidar_ranges,
                lidar_summary=lidar_summary,  # 添加 LiDAR 摘要特征
                scene_context=self.scene_context,
            )
            risk_label = int(close_label and (fast_label or self.scene_context.get("crowd_level", 0.5) > 0.65))
            self.samples.append(
                {
                    "basic": feature,
                    "predicate": predicate_labels,
                    "mental": (goal_label, intent_label),
                    "rich_feature": rich_feature,
                    "rich_labels": (close_label, fast_label, risk_label),
                }
            )

        progress = int(len(self.samples) / self.max_samples * 100)
        if progress >= self._last_logged_progress + 5:
            self._last_logged_progress = progress
            self.get_logger().info(
                f"Collecting samples... {progress}% ({len(self.samples)}/{self.max_samples})"
            )
        if len(self.samples) >= self.max_samples:
            self._save_and_shutdown()

    def _save_and_shutdown(self) -> None:
        features = np.stack([sample["basic"] for sample in self.samples], axis=0)
        predicate_labels = np.stack([sample["predicate"] for sample in self.samples], axis=0)
        mental_labels = np.stack([sample["mental"] for sample in self.samples], axis=0)
        rich_features = np.stack([sample["rich_feature"] for sample in self.samples], axis=0)
        rich_labels = np.stack([sample["rich_labels"] for sample in self.samples], axis=0)
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            self.output_path,
            features=features,
            predicate_labels=predicate_labels,
            mental_labels=mental_labels,
            rich_features=rich_features,
            rich_labels=rich_labels,
        )
        meta = {"count": len(self.samples)}
        self.output_path.with_suffix(".json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        self.get_logger().info(f"Saved dataset with {len(self.samples)} samples to {self.output_path}")
        rclpy.shutdown()

    def _convert_scan(self, scan: Optional[LaserScan]) -> Optional[Sequence[float]]:
        if scan is None:
            return None
        return list(scan.ranges)

    def _convert_pointcloud(self, cloud: Optional[PointCloud2]) -> Optional[np.ndarray]:
        if cloud is None:
            return None
        try:
            points = np.array(
                list(point_cloud2.read_points(cloud, field_names=("x", "y", "z"), skip_nans=True)),
                dtype=np.float32,
            )
        except Exception:
            return None
        if points.size == 0:
            return None
        if points.ndim == 1:
            points = points.reshape(1, -1)
        xyz = points[:, :3]
        centroid = xyz.mean(axis=0)
        spread = xyz.std(axis=0)
        min_vals = xyz.min(axis=0)
        max_vals = xyz.max(axis=0)
        return np.concatenate([centroid, spread, min_vals, max_vals], axis=0)
    def _convert_image(self, image: Optional[Image]) -> Optional[np.ndarray]:
        if image is None:
            return None
        if image.encoding not in ("rgb8", "rgba8", "bgr8"):
            self.get_logger().warning("Unsupported image encoding: %s", image.encoding)
        channels = 3 if image.encoding != "rgba8" else 4
        arr = np.frombuffer(image.data, dtype=np.uint8)
        if arr.size != image.height * image.width * channels:
            return None
        arr = arr.reshape(image.height, image.width, channels)
        if image.encoding == "bgr8":
            arr = arr[:, :, ::-1]
        if image.encoding == "rgba8":
            arr = arr[:, :, :3]
        return arr


def main() -> None:
    rclpy.init()
    node = PredicateDataRecorder()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info("Interrupted by user, saving current buffer.")
        node._save_and_shutdown()


if __name__ == "__main__":
    main()

