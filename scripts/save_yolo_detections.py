#!/usr/bin/env python3
"""
脚本：保存YOLO检测图像
订阅 /g1/g1_rgbd_camera/image_raw 话题，接收YOLO检测结果图像并保存为文件。
"""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
import cv2
import os
from datetime import datetime
import argparse


class YOLODetectionSaver(Node):
    def __init__(self, output_dir: str = "artifacts/yolo_detections", save_interval: float = 1.0):
        super().__init__('yolo_detection_saver')
        
        self.output_dir = output_dir
        self.save_interval = save_interval  # 保存间隔（秒）
        self.last_save_time = 0.0
        self.frame_count = 0
        
        # 创建输出目录
        os.makedirs(self.output_dir, exist_ok=True)
        
        # 初始化 cv_bridge
        self.bridge = CvBridge()
        
        # 订阅YOLO检测图像话题
        self.subscription = self.create_subscription(
            Image,
            '/g1/g1_rgbd_camera/image_raw',
            self.image_callback,
            10
        )
        
        self.get_logger().info(f"✅ 已订阅话题: /g1/g1_rgbd_camera/image_raw")
        self.get_logger().info(f"📁 保存目录: {os.path.abspath(self.output_dir)}")
        self.get_logger().info(f"⏱️  保存间隔: {save_interval} 秒")
        self.get_logger().info(f"💡 等待接收图像...")
    
    def image_callback(self, msg: Image):
        """接收图像并保存"""
        try:
            # 转换ROS图像消息为OpenCV图像
            cv_image = self.bridge.imgmsg_to_cv2(msg, "bgr8")
            
            # 检查是否应该保存（基于时间间隔）
            current_time = self.get_clock().now().nanoseconds / 1e9
            time_since_last = current_time - self.last_save_time
            
            if time_since_last >= self.save_interval or self.last_save_time == 0.0:
                # 生成文件名（带时间戳）
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]  # 精确到毫秒
                filename = f"yolo_detection_{timestamp}.jpg"
                filepath = os.path.join(self.output_dir, filename)
                
                # 保存图像
                cv2.imwrite(filepath, cv_image)
                
                self.frame_count += 1
                self.last_save_time = current_time
                
                # 获取图像信息
                h, w = cv_image.shape[:2]
                self.get_logger().info(
                    f"💾 已保存第 {self.frame_count} 帧: {filename} "
                    f"(尺寸: {w}x{h}, 时间戳: {msg.header.stamp.sec}.{msg.header.stamp.nanosec})"
                )
            else:
                # 即使不保存，也显示接收到的信息（降低频率）
                if self.frame_count % 10 == 0:
                    h, w = cv_image.shape[:2]
                    self.get_logger().debug(
                        f"📷 接收到图像 (尺寸: {w}x{h}), "
                        f"距离上次保存还有 {self.save_interval - time_since_last:.2f} 秒"
                    )
        
        except Exception as e:
            self.get_logger().error(f"❌ 处理图像时出错: {e}")
            import traceback
            self.get_logger().debug(traceback.format_exc())


def main():
    parser = argparse.ArgumentParser(description='保存YOLO检测图像')
    parser.add_argument(
        '--output-dir',
        type=str,
        default='artifacts/yolo_detections',
        help='保存图像的目录（默认: artifacts/yolo_detections）'
    )
    parser.add_argument(
        '--interval',
        type=float,
        default=1.0,
        help='保存间隔（秒，默认: 1.0）'
    )
    
    args = parser.parse_args()
    
    rclpy.init()
    
    node = YOLODetectionSaver(
        output_dir=args.output_dir,
        save_interval=args.interval
    )
    
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info(f"\n✅ 已保存 {node.frame_count} 帧图像到 {os.path.abspath(args.output_dir)}")
        node.get_logger().info("👋 退出中...")
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()

