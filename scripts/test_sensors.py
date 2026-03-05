#!/usr/bin/env python3
"""
Test script to verify sensor functionality in hospital environment
Tests LiDAR, RGB-D camera, and IMU sensors
"""
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan, Image, CameraInfo, Imu
import numpy as np
import time
from datetime import datetime


class SensorTester(Node):
    def __init__(self):
        super().__init__('sensor_tester')
        
        # Sensor data storage
        self.lidar_data = None
        self.camera_data = None
        self.camera_info = None
        self.imu_data = None
        
        # Timestamps
        self.lidar_time = None
        self.camera_time = None
        self.imu_time = None
        
        # Statistics
        self.lidar_count = 0
        self.camera_count = 0
        self.imu_count = 0
        
        # Subscribers
        self.lidar_sub = self.create_subscription(
            LaserScan,
            '/g1/scan',
            self.lidar_callback,
            10
        )
        
        self.camera_sub = self.create_subscription(
            Image,
            '/g1/g1_rgbd_camera/rgb/image_raw',
            self.camera_callback,
            10
        )
        
        self.camera_info_sub = self.create_subscription(
            CameraInfo,
            '/g1/g1_rgbd_camera/rgb/camera_info',
            self.camera_info_callback,
            10
        )
        
        self.imu_sub = self.create_subscription(
            Imu,
            '/g1/imu/data',
            self.imu_callback,
            10
        )
        
        # Timer for periodic reporting
        self.report_timer = self.create_timer(5.0, self.report_status)
        
        self.get_logger().info('Sensor tester initialized. Waiting for sensor data...')
        
    def lidar_callback(self, msg):
        """Process LiDAR scan data"""
        self.lidar_data = msg
        self.lidar_time = time.time()
        self.lidar_count += 1
        
        # Calculate statistics
        ranges = np.array(msg.ranges)
        valid_ranges = ranges[~np.isnan(ranges) & ~np.isinf(ranges)]
        
        if len(valid_ranges) > 0:
            min_range = np.min(valid_ranges)
            max_range = np.max(valid_ranges)
            mean_range = np.mean(valid_ranges)
            
            if self.lidar_count % 20 == 0:  # Log every 20 scans
                self.get_logger().info(
                    f'LiDAR: min={min_range:.2f}m, max={max_range:.2f}m, '
                    f'mean={mean_range:.2f}m, points={len(valid_ranges)}/{len(ranges)}'
                )
    
    def camera_callback(self, msg):
        """Process RGB camera data"""
        self.camera_data = msg
        self.camera_time = time.time()
        self.camera_count += 1
        
        if self.camera_count % 30 == 0:  # Log every 30 frames
            self.get_logger().info(
                f'Camera: {msg.width}x{msg.height}, encoding={msg.encoding}, '
                f'frame_id={msg.header.frame_id}'
            )
    
    def camera_info_callback(self, msg):
        """Process camera info"""
        self.camera_info = msg
        
    def imu_callback(self, msg):
        """Process IMU data"""
        self.imu_data = msg
        self.imu_time = time.time()
        self.imu_count += 1
        
        if self.imu_count % 50 == 0:  # Log every 50 readings
            accel = msg.linear_acceleration
            gyro = msg.angular_velocity
            self.get_logger().info(
                f'IMU: accel=({accel.x:.2f}, {accel.y:.2f}, {accel.z:.2f}), '
                f'gyro=({gyro.x:.2f}, {gyro.y:.2f}, {gyro.z:.2f})'
            )
    
    def report_status(self):
        """Periodic status report"""
        now = time.time()
        
        status = []
        
        # LiDAR status
        if self.lidar_data:
            age = now - self.lidar_time if self.lidar_time else 0
            status.append(f'LiDAR: {self.lidar_count} scans, age={age:.1f}s')
        else:
            status.append('LiDAR: No data received')
        
        # Camera status
        if self.camera_data:
            age = now - self.camera_time if self.camera_time else 0
            status.append(f'Camera: {self.camera_count} frames, age={age:.1f}s')
        else:
            status.append('Camera: No data received')
        
        # IMU status
        if self.imu_data:
            age = now - self.imu_time if self.imu_time else 0
            status.append(f'IMU: {self.imu_count} readings, age={age:.1f}s')
        else:
            status.append('IMU: No data received')
        
        self.get_logger().info(' | '.join(status))
    
    def generate_report(self):
        """Generate final test report"""
        report = []
        report.append("=" * 60)
        report.append("SENSOR TEST REPORT")
        report.append("=" * 60)
        report.append(f"Test time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("")
        
        # LiDAR report
        report.append("LiDAR Sensor:")
        if self.lidar_data:
            ranges = np.array(self.lidar_data.ranges)
            valid_ranges = ranges[~np.isnan(ranges) & ~np.isinf(ranges)]
            report.append(f"  - Total scans received: {self.lidar_count}")
            report.append(f"  - Valid range points: {len(valid_ranges)}/{len(ranges)}")
            if len(valid_ranges) > 0:
                report.append(f"  - Range: {np.min(valid_ranges):.2f}m - {np.max(valid_ranges):.2f}m")
                report.append(f"  - Mean range: {np.mean(valid_ranges):.2f}m")
            report.append(f"  - Frame ID: {self.lidar_data.header.frame_id}")
            report.append(f"  - Angle range: {np.degrees(self.lidar_data.angle_min):.1f}° to {np.degrees(self.lidar_data.angle_max):.1f}°")
        else:
            report.append("  - Status: NO DATA")
        report.append("")
        
        # Camera report
        report.append("RGB-D Camera:")
        if self.camera_data:
            report.append(f"  - Total frames received: {self.camera_count}")
            report.append(f"  - Resolution: {self.camera_data.width}x{self.camera_data.height}")
            report.append(f"  - Encoding: {self.camera_data.encoding}")
            report.append(f"  - Frame ID: {self.camera_data.header.frame_id}")
        else:
            report.append("  - Status: NO DATA")
        
        if self.camera_info:
            report.append(f"  - Camera matrix available: Yes")
            report.append(f"  - FOV: {self.camera_info.width}x{self.camera_info.height}")
        report.append("")
        
        # IMU report
        report.append("IMU Sensor:")
        if self.imu_data:
            report.append(f"  - Total readings received: {self.imu_count}")
            accel = self.imu_data.linear_acceleration
            gyro = self.imu_data.angular_velocity
            report.append(f"  - Linear acceleration: ({accel.x:.3f}, {accel.y:.3f}, {accel.z:.3f}) m/s²")
            report.append(f"  - Angular velocity: ({gyro.x:.3f}, {gyro.y:.3f}, {gyro.z:.3f}) rad/s")
            report.append(f"  - Frame ID: {self.imu_data.header.frame_id}")
        else:
            report.append("  - Status: NO DATA")
        report.append("")
        
        report.append("=" * 60)
        
        return "\n".join(report)


def main(args=None):
    rclpy.init(args=args)
    
    tester = SensorTester()
    
    try:
        # Run for 30 seconds to collect data
        rclpy.spin_once(tester, timeout_sec=30.0)
        
        # Generate and print report
        report = tester.generate_report()
        print("\n" + report)
        
    except KeyboardInterrupt:
        tester.get_logger().info('Test interrupted by user')
    finally:
        # Generate final report
        report = tester.generate_report()
        print("\n" + report)
        tester.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()

