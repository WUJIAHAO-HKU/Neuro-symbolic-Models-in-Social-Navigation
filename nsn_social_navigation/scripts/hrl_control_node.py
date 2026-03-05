#!/usr/bin/env python3
"""HRL 规划控制节点：闭环执行分层策略并反馈到 ROS 控制器。"""
from __future__ import annotations

import csv
import time
from pathlib import Path
from typing import Dict

import rclpy
from geometry_msgs.msg import PoseStamped, Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from std_msgs.msg import String
from visualization_msgs.msg import Marker, MarkerArray

from nsn_social_navigation.data_models import AgentState, SocialContext
from nsn_social_navigation.grounding.symbol_grounder import RichSymbolGrounder
from nsn_social_navigation.perception.perception_pipeline import PerceptionPipeline, ROSPerceptionConfig
from nsn_social_navigation.planning.hrl_planner import ActionCommand, HRLPlanner
from nsn_social_navigation.reasoning.social_reasoner import SocialReasoner


class HRLControlNode(Node):
    def __init__(self) -> None:
        super().__init__("hrl_control_node")
        self.declare_parameter("rules_path", "nsn_social_navigation/config/social_rules.yaml")
        self.declare_parameter("predicate_model", "")
        self.declare_parameter("tom_model", "")
        self.declare_parameter("action_log", "data/experiments/action_trace.csv")
        self.declare_parameter("timer_period", 0.5)
        self.declare_parameter("log_level", "INFO")
        self.declare_parameter("yolo_confidence_threshold", 0.05)  # YOLO 检测置信度阈值

        rules_path = self.get_parameter("rules_path").get_parameter_value().string_value
        predicate_model = self.get_parameter("predicate_model").get_parameter_value().string_value
        tom_model = self.get_parameter("tom_model").get_parameter_value().string_value
        self.action_log_path = Path(self.get_parameter("action_log").get_parameter_value().string_value)
        period = self.get_parameter("timer_period").get_parameter_value().double_value
        log_level = self.get_parameter("log_level").get_parameter_value().string_value
        
        # 设置日志级别
        if hasattr(self.get_logger(), 'set_level'):
            from rclpy.logging import LoggingSeverity
            level_map = {"DEBUG": LoggingSeverity.DEBUG, "INFO": LoggingSeverity.INFO, 
                        "WARN": LoggingSeverity.WARN, "ERROR": LoggingSeverity.ERROR}
            self.get_logger().set_level(level_map.get(log_level.upper(), LoggingSeverity.INFO))

        # 获取 YOLO 置信度阈值参数
        yolo_conf_threshold = self.get_parameter("yolo_confidence_threshold").get_parameter_value().double_value
        self.get_logger().info(f"YOLO confidence threshold set to: {yolo_conf_threshold}")
        
        # 创建 PerceptionPipeline，并配置 YOLO 置信度阈值
        ros_config = ROSPerceptionConfig(yolo_confidence_threshold=yolo_conf_threshold)
        self.pipeline = PerceptionPipeline(ros_node=self, ros_config=ros_config)
        self.grounder = RichSymbolGrounder(
            learnable=bool(predicate_model),
            use_visual=True,
            use_lidar=True,
            use_scene_context=True,
        )
        if predicate_model:
            try:
                # 在加载前检查模型是否已创建
                if not self.grounder._model:
                    self.get_logger().error(f"Model not created before loading! learnable={self.grounder.learnable}")
                self.grounder.load(predicate_model)
                self.get_logger().info(
                    f"Loaded RichSymbolGrounder model from {predicate_model}, "
                    f"model exists: {self.grounder._model is not None}"
                )
            except Exception as e:
                self.get_logger().warning(
                    f"Failed to load predicate model {predicate_model}: {e}, fallback to thresholds"
                )

        self.reasoner = SocialReasoner(rule_path=rules_path, tom_model_path=tom_model if tom_model else None)
        self.planner = HRLPlanner()
        self.mental_models: Dict[str, AgentState] = {}

        self.robot_state = AgentState(agent_id="robot", position=(0.0, 0.0), velocity=(0.0, 0.0))
        self.odom_sub = self.create_subscription(Odometry, "/g1/odom", self._odom_callback, 10)

        self.cmd_pub = self.create_publisher(Twist, "/g1/cmd_vel", 10)
        self.goal_pub = self.create_publisher(PoseStamped, "/nsn/nav_goal", 10)
        self.trace_pub = self.create_publisher(String, "/nsn/action_trace", 10)
        self.expl_text_pub = self.create_publisher(String, "/nsn/explanations/text", 10)
        self.expl_tts_pub = self.create_publisher(String, "/nsn/explanations/tts", 10)
        self.expl_marker_pub = self.create_publisher(MarkerArray, "/nsn/explanations/markers", 10)

        self.timer = self.create_timer(period, self._tick)
        self._action_log_file = None
        self._init_log()
        self._tick_count = 0
        self.get_logger().info("HRL control node initialized.")

    # ------------------------------------------------------------------ ROS callbacks
    def _odom_callback(self, msg: Odometry) -> None:
        pos = msg.pose.pose.position
        vel = msg.twist.twist.linear
        self.robot_state = AgentState(
            agent_id="robot",
            position=(pos.x, pos.y),
            velocity=(vel.x, vel.y),
            desired_goal=self.robot_state.desired_goal,
        )

    # ------------------------------------------------------------------ main loop
    def _tick(self) -> None:
        self._tick_count += 1
        try:
            # 传递机器人位置给 PerceptionPipeline，用于坐标转换
            humans = self.pipeline.process(robot_position=(self.robot_state.position[0], self.robot_state.position[1]))
        except RuntimeError as exc:
            # 每 10 次 tick 输出一次状态（大约每 5 秒）
            if self._tick_count % 10 == 0:
                self.get_logger().info(f"Waiting for sensor data: {exc}")
            return

        # 获取多模态数据
        rgb_image = self.pipeline.get_latest_rgb_image()
        lidar_ranges = self.pipeline.get_latest_lidar_ranges()
        lidar_summary = self.pipeline.get_lidar_proximity_summary()
        scene_context = {"scene_type": "hospital", "crowd_level": 0.7, "lighting": "normal"}
        if lidar_summary:
            # 将完整的 LiDAR 摘要添加到 scene_context，供风险计算使用
            scene_context.update(
                {
                    "lidar_close_density": lidar_summary.get("close_density", 0.0),
                    "lidar_min_distance": lidar_summary.get("min_distance", 10.0),
                    "lidar_proximity_summary": lidar_summary,  # 完整摘要
                }
            )
            # 调试：输出最近距离
            if self._tick_count % 20 == 0:
                min_dist = lidar_summary.get("min_distance", 10.0)
                self.get_logger().info(
                    f"[LiDAR Summary] min_distance={min_dist:.2f}m, "
                    f"close_density={lidar_summary.get('close_density', 0.0):.2f}"
                )

        # 调试信息：显示检测状态
        num_humans = len(humans)
        if num_humans == 0:
            self.get_logger().debug(
                f"No humans detected. Robot at ({self.robot_state.position[0]:.2f}, {self.robot_state.position[1]:.2f})"
            )
        else:
            # 每 10 次 tick 输出一次详细信息（减少日志量）
            if self._tick_count % 10 == 0:
                self.get_logger().info(
                    f"Robot position: ({self.robot_state.position[0]:.2f}, {self.robot_state.position[1]:.2f})"
                )
                self.get_logger().info(f"Detected {num_humans} human(s): {list(humans.keys())}")
                for agent_id, agent in list(humans.items())[:3]:  # 只显示前 3 个
                    dist = ((agent.position[0] - self.robot_state.position[0])**2 + 
                           (agent.position[1] - self.robot_state.position[1])**2)**0.5
                    speed = (agent.velocity[0]**2 + agent.velocity[1]**2)**0.5
                    # 计算相对位置（相对于机器人）
                    rel_x = agent.position[0] - self.robot_state.position[0]
                    rel_y = agent.position[1] - self.robot_state.position[1]
                    self.get_logger().info(
                        f"  {agent_id}: world_pos=({agent.position[0]:.2f}, {agent.position[1]:.2f}), "
                        f"rel_pos=({rel_x:.2f}, {rel_y:.2f}), dist={dist:.2f}m, speed={speed:.2f}m/s"
                    )

        # 使用多模态特征进行符号接地
        predicates = self.grounder.ground_with_context(
            self.robot_state,
            humans,
            rgb_image=rgb_image,
            lidar_scan=lidar_ranges.tolist() if lidar_ranges is not None else None,
            lidar_summary=lidar_summary,
            scene_context=scene_context,
        )
        
        # 每 20 次 tick 输出一次详细的谓词信息
        if self._tick_count % 20 == 0 and humans:
            # 手动计算所有智能体的预测概率（用于调试）
            all_predictions = []
            for human_id, human in list(humans.items())[:3]:  # 只检查前3个
                sample_feature = self.grounder.build_rich_feature_vector(
                    self.robot_state,
                    human,
                    rgb_image=rgb_image,
                    lidar_scan=lidar_ranges.tolist() if lidar_ranges is not None else None,
                    lidar_summary=lidar_summary,
                    scene_context=scene_context,
                )
                # 调试：显示特征向量和模型状态
                if self._tick_count == 20 and human_id == list(humans.keys())[0]:  # 只在第一次详细输出
                    self.get_logger().info(
                        f"Feature vector shape: {sample_feature.shape}, "
                        f"learnable: {self.grounder.learnable}, "
                        f"has_model: {self.grounder._model is not None if hasattr(self.grounder, '_model') else False}"
                    )
                    self.get_logger().info(
                        f"Feature values: distance={sample_feature[0]:.2f}, speed={sample_feature[1]:.2f}, "
                        f"feature_dim={len(sample_feature)}"
                    )
                if self.grounder.learnable and hasattr(self.grounder, '_predict_rich'):
                    close_p, fast_p, risk_p = self.grounder._predict_rich(sample_feature, scene_context)
                    all_predictions.append((human_id, close_p, fast_p, risk_p))
                    self.get_logger().info(
                        f"[{human_id}] predictions: close={close_p:.3f}, fast={fast_p:.3f}, risk={risk_p:.3f}"
                    )
                else:
                    # 如果不是 learnable，显示启发式预测
                    close_p, fast_p, risk_p = self.grounder._predict_rich(sample_feature, scene_context)
                    self.get_logger().info(
                        f"[{human_id}] heuristic: close={close_p:.3f}, fast={fast_p:.3f}, risk={risk_p:.3f}"
                    )
        
        # 显示所有生成的谓词（包括空列表）
        if self._tick_count % 20 == 0:
            if predicates:
                self.get_logger().info(f"Generated {len(predicates)} predicate(s): {[f'{p.name}({p.arguments})' for p in predicates]}")
            else:
                self.get_logger().info(f"No predicates generated (all predictions below thresholds)")
        
        context = SocialContext(
            timestamp=time.time(),
            robot=self.robot_state,
            humans=humans,
            predicates=predicates,
            mental_models=self.mental_models,
        )
        mental = self.reasoner.infer(context)
        
        if mental and self._tick_count % 20 == 0:
            self.get_logger().info(f"Mental states: {list(mental.keys())}")
        elif not mental and self._tick_count % 20 == 0:
            self.get_logger().info("No mental states inferred (no predicates)")
        
        subgoals = self.planner.synthesize_subgoals(self.robot_state, mental.values())
        command = self.planner.select_action(subgoals)
        
        # 只在动作变化时输出，或每20次tick输出一次
        if not hasattr(self, '_last_action') or self._last_action != command.kind or self._tick_count % 20 == 0:
            self.get_logger().info(f"Action: {command.kind}, target: {command.target}")
            self._last_action = command.kind
        
        self._execute_command(command)
        self._publish_trace(command)
        self._publish_explanations(humans, mental)
        self._log_action(command, predicates)
        self.mental_models = mental

    # ------------------------------------------------------------------ command execution
    def _execute_command(self, command: ActionCommand) -> None:
        if command.kind == "navigate" and command.target:
            pose = PoseStamped()
            pose.header.frame_id = "map"
            pose.header.stamp = self.get_clock().now().to_msg()
            pose.pose.position.x = float(command.target[0])
            pose.pose.position.y = float(command.target[1])
            pose.pose.orientation.w = 1.0
            self.goal_pub.publish(pose)
            self.get_logger().info(f"Navigate to ({pose.pose.position.x:.2f}, {pose.pose.position.y:.2f})")
            return

        twist = Twist()
        if command.kind == "buffer":
            twist.linear.x = -0.2
            twist.angular.z = 0.3
        elif command.kind == "support":
            twist.linear.x = 0.0
            twist.angular.z = 0.5
        else:  # hold or unknown
            twist.linear.x = 0.0
            twist.angular.z = 0.0
        self.cmd_pub.publish(twist)

    def _publish_trace(self, command: ActionCommand) -> None:
        msg = String()
        msg.data = f"{command.kind}|target={command.target}|meta={command.metadata}"
        self.trace_pub.publish(msg)

    def _publish_explanations(self, humans: Dict[str, AgentState], mental) -> None:
        explanations = self.reasoner.build_explanations(mental)
        text = "\n".join(explanations) if explanations else "No explanations available"
        msg = String()
        msg.data = text
        self.expl_text_pub.publish(msg)
        self.expl_tts_pub.publish(msg)

        markers = MarkerArray()
        now = self.get_clock().now().to_msg()
        for idx, (human_id, agent) in enumerate(humans.items()):
            marker = Marker()
            marker.header.frame_id = "map"
            marker.header.stamp = now
            marker.ns = "nsn_explanations"
            marker.id = idx
            marker.type = Marker.TEXT_VIEW_FACING
            marker.action = Marker.ADD
            marker.pose.position.x = agent.position[0]
            marker.pose.position.y = agent.position[1]
            marker.pose.position.z = 1.5
            marker.scale.z = 0.3
            marker.color.r = 1.0
            marker.color.g = 1.0
            marker.color.b = 1.0
            marker.color.a = 1.0
            marker.text = explanations[idx] if idx < len(explanations) else human_id
            markers.markers.append(marker)
        self.expl_marker_pub.publish(markers)

    # ------------------------------------------------------------------ logging
    def _init_log(self) -> None:
        self.action_log_path.parent.mkdir(parents=True, exist_ok=True)
        self._action_log_file = self.action_log_path.open("w", newline="", encoding="utf-8")
        self._csv_writer = csv.DictWriter(
            self._action_log_file,
            fieldnames=["timestamp", "action", "target_x", "target_y", "metadata"],
        )
        self._csv_writer.writeheader()

    def _log_action(self, command: ActionCommand, predicates) -> None:
        if not self._action_log_file:
            return
        row = {
            "timestamp": time.time(),
            "action": command.kind,
            "target_x": command.target[0] if command.target else "",
            "target_y": command.target[1] if command.target else "",
            "metadata": str(command.metadata),
        }
        self._csv_writer.writerow(row)
        self._action_log_file.flush()

    def destroy_node(self) -> None:
        if self._action_log_file:
            self._action_log_file.close()
        super().destroy_node()


def main() -> None:
    rclpy.init()
    node = HRLControlNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info("HRL control node interrupted by user.")
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()

