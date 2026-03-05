import math
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional

import rclpy
from rclpy.node import Node


class HospitalStaffMover(Node):
    """Move visible Scrubs models along predefined trajectories using gz model command."""

    def __init__(self) -> None:
        super().__init__('hospital_staff_mover')
        self.get_logger().info('Initializing HospitalStaffMover (using gz model command)...')
        self.update_period = self.declare_parameter('update_period', 0.2).value  # 20Hz for smoother movement
        self.post_connect_delay = self.declare_parameter('post_connect_delay', 2.0).value

        self.staff_configs = self._load_staff_configs()
        self.get_logger().info(f'Loaded {len(self.staff_configs)} staff configurations')
        self.start_time = None  # Will be set when movement actually starts
        self.ready_time = None
        self.update_count = 0
        self.connect_delay_start = self.get_clock().now()
        
        # Use thread pool executor for async command execution
        self.cmd_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix='staff_mover')

        # Delay start to allow Gazebo to fully initialize
        self.get_logger().info(f'Waiting {self.post_connect_delay}s for Gazebo to initialize...')
        self.connect_timer = self.create_timer(0.1, self._delayed_start)
        self.timer = self.create_timer(self.update_period, self.update_positions)

    def _delayed_start(self) -> None:
        """Delayed start after Gazebo initialization."""
        elapsed = (self.get_clock().now() - self.connect_delay_start).nanoseconds * 1e-9
        if elapsed >= self.post_connect_delay:
            self.start_time = self.get_clock().now()  # Set start time when movement actually begins
            self.ready_time = self.get_clock().now()
            self.get_logger().info('Starting staff movement...')
            self.connect_timer.cancel()

    def _load_staff_configs(self) -> List[Dict]:
        """Define staff members and their trajectories."""
        return [
            {
                'name': 'nurse_static_01',
                'loop': True,
                'trajectory': [
                    {'time': 0.0, 'x': 0.0, 'y': 1.0, 'z': 0.75, 'yaw': 1.5708},
                    {'time': 2.5, 'x': 5.0, 'y': 1.0, 'z': 0.75, 'yaw': 1.5708},
                    {'time': 5.0, 'x': 0.0, 'y': 1.0, 'z': 0.75, 'yaw': 1.5708},
                ],
            },
            {
                'name': 'nurse_static_02',
                'loop': True,
                'trajectory': [
                    {'time': 0.0, 'x': 0.0, 'y': 11.0, 'z': 0.75, 'yaw': -1.5708},
                    {'time': 2.5, 'x': 0.0, 'y': 7.5, 'z': 0.75, 'yaw': -1.5708},
                    {'time': 5.0, 'x': 0.0, 'y': 11.0, 'z': 0.75, 'yaw': -1.5708},
                ],
            },
            {
                'name': 'staff_static_01',
                'loop': True,
                'trajectory': [
                    {'time': 0.0, 'x': -2.0, 'y': 10.0, 'z': 0.75, 'yaw': 0.0},
                    {'time': 2.5, 'x': 2.0, 'y': 10.0, 'z': 0.75, 'yaw': 0.0},
                    {'time': 5.0, 'x': -2.0, 'y': 10.0, 'z': 0.75, 'yaw': 0.0},
                ],
            },
            {
                'name': 'elevator_staff_static',
                'loop': True,
                'trajectory': [
                    {'time': 0.0, 'x': -1.5, 'y': 12.5, 'z': 0.75, 'yaw': 0.0},
                    {'time': 2.5, 'x': -1.5, 'y': 16.0, 'z': 0.75, 'yaw': 0.0},
                    {'time': 5.0, 'x': -1.5, 'y': 12.5, 'z': 0.75, 'yaw': 0.0},
                ],
            },
        ]

    def update_positions(self) -> None:
        """Timer callback to update staff positions."""
        if self.ready_time is None or self.get_clock().now() < self.ready_time:
            return
        
        if self.start_time is None:
            return  # Not started yet

        elapsed = (self.get_clock().now() - self.start_time).nanoseconds * 1e-9
        self.update_count += 1

        # Log first update
        if self.update_count == 1:
            self.get_logger().info(f'First update: elapsed={elapsed:.1f}s')

        for config in self.staff_configs:
            pose = self._compute_pose(config['trajectory'], elapsed, config.get('loop', True))
            if pose is None:
                if self.update_count == 1:
                    self.get_logger().warn(f'Failed to compute pose for {config["name"]}')
                continue
            self._set_model_pose(config['name'], pose)

        # Debug log every 100 updates (about every 5 seconds at 20Hz)
        if self.update_count % 100 == 0:
            self.get_logger().info(
                f'Updating staff positions (elapsed={elapsed:.1f}s, count={self.update_count})'
            )

    def _compute_pose(self, trajectory: List[Dict], elapsed: float, loop: bool) -> Optional[Dict]:
        """Compute interpolated pose along the trajectory."""
        if len(trajectory) < 2:
            return None

        total_time = trajectory[-1]['time']
        if total_time <= 0:
            return None

        local_time = elapsed
        if loop:
            local_time = local_time % total_time
        else:
            local_time = min(local_time, total_time)

        prev_wp = trajectory[0]
        for next_wp in trajectory[1:]:
            if local_time <= next_wp['time']:
                segment_duration = next_wp['time'] - prev_wp['time']
                alpha = 0.0 if segment_duration == 0 else (local_time - prev_wp['time']) / segment_duration
                return self._interpolate_pose(prev_wp, next_wp, alpha)
            prev_wp = next_wp

        # If we reach here due to floating point errors, return last pose
        return trajectory[-1]

    def _interpolate_pose(self, start_wp: Dict, end_wp: Dict, alpha: float) -> Dict:
        """Interpolate between two waypoints."""
        pose = {
            'x': self._lerp(start_wp['x'], end_wp['x'], alpha),
            'y': self._lerp(start_wp['y'], end_wp['y'], alpha),
            'z': self._lerp(start_wp.get('z', 0.75), end_wp.get('z', 0.75), alpha),
            'yaw': self._lerp_angle(start_wp.get('yaw', 0.0), end_wp.get('yaw', 0.0), alpha),
        }
        # Clamp coordinates to reasonable bounds to prevent going through walls
        pose['x'] = max(-4.0, min(4.0, pose['x']))  # Main corridor width
        pose['y'] = max(-1.0, min(18.0, pose['y']))  # Corridor length
        return pose

    def _lerp(self, start: float, end: float, alpha: float) -> float:
        return start + alpha * (end - start)

    def _lerp_angle(self, start: float, end: float, alpha: float) -> float:
        """Interpolate angles while handling wrap-around."""
        delta = end - start
        while delta > math.pi:
            delta -= 2 * math.pi
        while delta < -math.pi:
            delta += 2 * math.pi
        return start + alpha * delta

    def _set_model_pose(self, model_name: str, pose: Dict) -> None:
        """Set model pose using gz model command (async)."""
        # Convert yaw to roll, pitch, yaw (we only use yaw)
        roll = 0.0
        pitch = 0.0
        yaw = pose['yaw']

        # Build gz model command with correct parameter names
        cmd = [
            'gz', 'model',
            '-m', model_name,
            '-x', str(pose['x']),
            '-y', str(pose['y']),
            '-z', str(pose['z']),
            '-R', str(roll),
            '-P', str(pitch),
            '-Y', str(yaw),
        ]

        # Log command only for first update
        if self.update_count == 1:
            self.get_logger().info(f'Executing: {" ".join(cmd)}')

        # Execute command asynchronously to avoid blocking
        future = self.cmd_executor.submit(self._execute_gz_command, cmd, model_name)
        
    def _execute_gz_command(self, cmd: List[str], model_name: str) -> None:
        """Execute gz model command in a thread."""
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                timeout=1.0,  # Longer timeout to avoid premature timeouts
                text=True
            )

            # Log errors only (first 5 updates, then every 100)
            should_log = self.update_count <= 5 or self.update_count % 100 == 0
            
            if result.returncode != 0:
                if should_log:
                    self.get_logger().warn(
                        f'Failed to set pose for {model_name} (code {result.returncode}): '
                        f'stderr="{result.stderr.strip()}", stdout="{result.stdout.strip()}"'
                    )

        except subprocess.TimeoutExpired:
            if self.update_count % 100 == 0:
                self.get_logger().warn(f'Timeout setting pose for {model_name}')
        except Exception as e:
            if self.update_count % 100 == 0:
                self.get_logger().warn(f'Error setting pose for {model_name}: {e}')

    def destroy_node(self):
        """Clean up resources when node is destroyed."""
        if hasattr(self, 'cmd_executor'):
            self.cmd_executor.shutdown(wait=True, timeout=5.0)
        super().destroy_node()


def main(args=None) -> None:
    rclpy.init(args=args)
    node = HospitalStaffMover()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
