#!/bin/bash
# YOLO检测图像保存脚本
# 自动设置ROS 2和项目环境，然后运行图像保存节点

# 设置ROS 2环境
source /opt/ros/humble/setup.bash

# 设置项目环境
cd "$(dirname "$0")/.."
source install/setup.bash

# 创建输出目录
mkdir -p artifacts/yolo_detections

# 解析参数
OUTPUT_DIR="${1:-artifacts/yolo_detections}"
INTERVAL="${2:-1.0}"

echo "=========================================="
echo "YOLO检测图像保存工具"
echo "=========================================="
echo "📁 输出目录: $(pwd)/$OUTPUT_DIR"
echo "⏱️  保存间隔: $INTERVAL 秒"
echo ""
echo "💡 提示："
echo "  - 确保 hrl_control_node 正在运行"
echo "  - 图像将保存到: $OUTPUT_DIR"
echo "  - 按 Ctrl+C 停止"
echo "=========================================="
echo ""

# 运行保存脚本
python3 scripts/save_yolo_detections.py \
  --output-dir "$OUTPUT_DIR" \
  --interval "$INTERVAL"

