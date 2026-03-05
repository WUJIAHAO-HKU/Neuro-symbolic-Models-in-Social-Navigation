#!/usr/bin/env python3
"""ROS 2 trial runner for the mall social navigation scenario."""
from __future__ import annotations

import csv
import math
import time
from pathlib import Path
from typing import Dict, List

import numpy as np
import rclpy
import yaml
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from sensor_msgs.msg import LaserScan

from src.data_models import AgentState, SocialContext
from src.grounding.symbol_grounder import SymbolGrounder
from src.perception.perception_pipeline import PerceptionPipeline
from src.planning.hrl_planner import HRLPlanner
from src.reasoning.social_reasoner import SocialReasoner

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class MallTrialRunner(Node):
    def __init__(self, tasks_file: Path) -> None:
        super().__init__("mall_trial_runner")
        self.tasks = self._load_tasks(tasks_file)
        if not self.tasks:
            raise RuntimeError("No tasks defined in mall_tasks.yaml")

        self.pipeline = PerceptionPipeline(sensor_names=["lidar"])
        self.grounder = SymbolGrounder()
        self.reasoner = SocialReasoner(rule_path=PROJECT_ROOT / "src" / "config" / "social_rules.yaml")
        self.planner = HRLPlanner()

        self.cmd_pub = self.create_publisher(Twist, "/g1/cmd_vel", 10)
        self.scan_sub = self.create_subscription(LaserScan, "/g1/scan", self._scan_cb, 10)
        self.odom_sub = self.create_subscription(Odometry, "/g1/odom", self._odom_cb, 10)

        self.current_task_idx = -1
        self.current_task: Dict | None = None
        self.task_start_time = None
        self.pose = None
        self.yaw = 0.0
        self.velocity = (0.0, 0.0)
        self.latest_scan: LaserScan | None = None
        self.mental_models = {}
        self.logger_file = None
        self.logger_writer = None

        self.timer = self.create_timer(0.1, self._tick)
        self._start_next_task()

    # --- ROS callbacks ---
    def _scan_cb(self, msg: LaserScan) -> None:
        self.latest_scan = msg

    def _odom_cb(self, msg: Odometry) -> None:
        position = msg.pose.pose.position
        orientation = msg.pose.pose.orientation
        self.pose = (position.x, position.y)
        self.yaw = self._yaw_from_quaternion(orientation.x, orientation.y, orientation.z, orientation.w)
        vx_body = msg.twist.twist.linear.x
        vy_body = msg.twist.twist.linear.y
        self.velocity = self._body_to_world(vx_body, vy_body, self.yaw)

    # --- Task management ---
    def _start_next_task(self) -> None:
        if self.logger_file:
            self.logger_file.close()
            self.logger_file = None
        self.current_task_idx += 1
        if self.current_task_idx >= len(self.tasks):
            self.get_logger().info("All tasks completed")
            self._stop_robot()
            self.timer.cancel()
            rclpy.shutdown()
            return
        self.current_task = self.tasks[self.current_task_idx]
        self.task_start_time = self.get_clock().now().nanoseconds * 1e-9
        log_dir = PROJECT_ROOT / "data" / "experiments" / "mall_trials"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / f"{self.current_task['name']}.csv"
        self.logger_file = log_path.open("w", newline="", encoding="utf-8")
        self.logger_writer = csv.writer(self.logger_file)
        self.logger_writer.writerow(
            [
                "timestamp",
                "task",
                "pose_x",
                "pose_y",
                "goal_x",
                "goal_y",
                "action",
                "linear_cmd",
                "angular_cmd",
                "predicates",
            ]
        )
        self.get_logger().info(f"Starting task {self.current_task['name']}: {self.current_task['description']}")

    def _complete_task(self, status: str) -> None:
        self.get_logger().info(f"Task {self.current_task['name']} completed with status: {status}")
        self._start_next_task()

    # --- Control loop ---
    def _tick(self) -> None:
        if self.pose is None or self.latest_scan is None or self.current_task is None:
            return

        observations = self._build_observations()
        if observations is None:
            return

        humans = self.pipeline.process(observations)
        robot_state = AgentState(
            agent_id="g1",
            position=self.pose,
            velocity=self.velocity,
            desired_goal=tuple(self.current_task["goal"][:2]),
        )
        predicates = self.grounder.ground(robot_state, humans)
        context = SocialContext(
            timestamp=time.time(),
            robot=robot_state,
            humans=humans,
            predicates=predicates,
            mental_models=self.mental_models,
        )
        self.mental_models = self.reasoner.infer(context)
        subgoals = self.planner.synthesize_subgoals(robot_state, self.mental_models.values())
        action = self.planner.select_action(subgoals)

        linear, angular, distance = self._compute_cmd(robot_state)
        self._publish_cmd(linear, angular)
        self._log_step(action, linear, angular, predicates)

        elapsed = self.get_clock().now().nanoseconds * 1e-9 - self.task_start_time
        if distance < 0.4:
            self._complete_task("goal_reached")
        elif elapsed > float(self.current_task.get("max_duration", 90.0)):
            self._complete_task("timeout")

    # --- Helpers ---
    def _build_observations(self) -> Dict[str, np.ndarray] | None:
        if self.latest_scan is None:
            return None
        ranges_full = np.array(self.latest_scan.ranges, dtype=np.float32)
        valid = np.isfinite(ranges_full)
        ranges = ranges_full[valid]
        if ranges.size < 5:
            return None
        angles_full = np.linspace(
            self.latest_scan.angle_min, self.latest_scan.angle_max, ranges_full.shape[0], dtype=np.float32
        )
        angles = angles_full[valid]
        xs = ranges * np.cos(angles)
        ys = ranges * np.sin(angles)
        fused = np.stack((ys, xs, np.zeros_like(xs), np.zeros_like(xs)), axis=1)
        return {"lidar": fused}

    def _compute_cmd(self, robot_state: AgentState) -> tuple[float, float, float]:
        goal_x, goal_y = self.current_task["goal"][:2]
        dx = goal_x - robot_state.position[0]
        dy = goal_y - robot_state.position[1]
        distance = math.hypot(dx, dy)
        target_yaw = math.atan2(dy, dx)
        yaw_error = self._wrap_angle(target_yaw - self.yaw)
        linear = float(max(min(0.8, 0.6 * distance), -0.8))
        angular = float(max(min(1.2, 1.5 * yaw_error), -1.2))
        if distance < 0.5:
            linear *= distance / 0.5
        return linear, angular, distance

    def _publish_cmd(self, linear: float, angular: float) -> None:
        cmd = Twist()
        cmd.linear.x = linear
        cmd.angular.z = angular
        self.cmd_pub.publish(cmd)

    def _log_step(self, action: str, linear: float, angular: float, predicates: List) -> None:
        if not self.logger_writer:
            return
        self.logger_writer.writerow(
            [
                time.time(),
                self.current_task["name"],
                self.pose[0],
                self.pose[1],
                self.current_task["goal"][0],
                self.current_task["goal"][1],
                action,
                linear,
                angular,
                ";".join(str(p) for p in predicates),
            ]
        )

    def _stop_robot(self) -> None:
        self._publish_cmd(0.0, 0.0)
        if self.logger_file:
            self.logger_file.close()
            self.logger_file = None

    @staticmethod
    def _load_tasks(tasks_file: Path) -> List[Dict]:
        data = yaml.safe_load(Path(tasks_file).read_text(encoding="utf-8"))
        return data.get("tasks", [])

    @staticmethod
    def _yaw_from_quaternion(x: float, y: float, z: float, w: float) -> float:
        siny_cosp = 2 * (w * z + x * y)
        cosy_cosp = 1 - 2 * (y * y + z * z)
        return math.atan2(siny_cosp, cosy_cosp)

    @staticmethod
    def _body_to_world(vx: float, vy: float, yaw: float) -> tuple[float, float]:
        wx = math.cos(yaw) * vx - math.sin(yaw) * vy
        wy = math.sin(yaw) * vx + math.cos(yaw) * vy
        return wx, wy

    @staticmethod
    def _wrap_angle(angle: float) -> float:
        while angle > math.pi:
            angle -= 2 * math.pi
        while angle < -math.pi:
            angle += 2 * math.pi
        return angle


def main() -> None:
    rclpy.init()
    tasks_file = PROJECT_ROOT / "config" / "mall_tasks.yaml"
    node = MallTrialRunner(tasks_file)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info("Interrupted by user")
    finally:
        node._stop_robot()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
