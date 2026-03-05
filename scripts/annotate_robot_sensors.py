#!/usr/bin/env python3
"""在机器人图片上标注传感器位置"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')  # 使用非交互式后端

import cv2
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np

def annotate_robot_sensors(input_path, output_path):
    """在机器人图片上标注传感器位置"""
    # 读取图片
    img = cv2.imread(str(input_path))
    if img is None:
        raise ValueError(f"无法读取图片: {input_path}")
    
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    height, width = img_rgb.shape[:2]
    
    # 创建图形
    fig, ax = plt.subplots(1, 1, figsize=(12, 16))
    ax.imshow(img_rgb)
    ax.axis('off')
    
    # 定义传感器位置（基于图片坐标，需要根据实际图片调整）
    # 这些是相对位置（0-1范围），需要转换为实际像素坐标
    
    # 头部区域（深度相机、RGB相机）
    head_x = width * 0.5
    head_y = height * 0.15
    
    # 胸部区域（3D激光雷达通常在这里）
    chest_x = width * 0.5
    chest_y = height * 0.35
    
    # 手部区域（可能的手部传感器）
    left_hand_x = width * 0.25
    left_hand_y = height * 0.5
    right_hand_x = width * 0.75
    right_hand_y = height * 0.5
    
    # 定义标注样式
    box_style = dict(boxstyle="round,pad=0.5", facecolor='yellow', alpha=0.7, edgecolor='black', linewidth=2)
    arrow_style = dict(arrowstyle='->', lw=2, color='red', alpha=0.8)
    text_style = dict(fontsize=24, fontweight='bold', ha='center', va='center')
    
    # 标注1: 深度相机（头部）
    ax.annotate('Depth Camera', 
                xy=(head_x, head_y - height*0.05), 
                xytext=(head_x - width*0.25, head_y - height*0.08),
                bbox=box_style,
                arrowprops=arrow_style,
                **text_style)
    
    # 标注2: RGB相机（头部，稍微偏右）
    ax.annotate('RGB Camera', 
                xy=(head_x + width*0.02, head_y), 
                xytext=(head_x + width*0.20, head_y - height*0.08),
                bbox=box_style,
                arrowprops=arrow_style,
                **text_style)
    
    # 标注3: 3D激光雷达（胸部）
    ax.annotate('3D LiDAR', 
                xy=(chest_x, chest_y), 
                xytext=(chest_x - width*0.20, chest_y - height*0.1),
                bbox=dict(boxstyle="round,pad=0.5", facecolor='lightblue', alpha=0.7, edgecolor='blue', linewidth=2),
                arrowprops=arrow_style,
                **text_style)
    
    # 标注4: IMU（通常在躯干中心）
    imu_x = width * 0.5
    imu_y = height * 0.4
    ax.annotate('IMU\nInertial Measurement Unit', 
                xy=(imu_x, imu_y), 
                xytext=(imu_x + width*0.2, imu_y + width*0.2),
                bbox=dict(boxstyle="round,pad=0.5", facecolor='lightgreen', alpha=0.7, edgecolor='green', linewidth=2),
                arrowprops=arrow_style,
                **text_style)
    
    # 可选：标注手部传感器
    # ax.annotate('手部传感器\nHand Sensors', 
    #             xy=(right_hand_x, right_hand_y), 
    #             xytext=(right_hand_x + width*0.15, right_hand_y),
    #             bbox=dict(boxstyle="round,pad=0.5", facecolor='orange', alpha=0.7, edgecolor='red', linewidth=2),
    #             arrowprops=arrow_style,
    #             **text_style)
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"✓ 已保存标注后的图片: {output_path}")


def main():
    parser = argparse.ArgumentParser(description="在机器人图片上标注传感器位置")
    parser.add_argument("--input", type=Path, 
                       default=Path("artifacts/analysis/publication/g1_29dof_with_hand_cropped.png"),
                       help="输入图片路径")
    parser.add_argument("--output", type=Path,
                       default=Path("artifacts/analysis/publication/g1_29dof_with_hand_cropped_annotated.png"),
                       help="输出图片路径")
    
    args = parser.parse_args()
    
    if not args.input.exists():
        print(f"错误: 找不到输入文件: {args.input}")
        return
    
    args.output.parent.mkdir(parents=True, exist_ok=True)
    
    annotate_robot_sensors(args.input, args.output)


if __name__ == "__main__":
    main()

