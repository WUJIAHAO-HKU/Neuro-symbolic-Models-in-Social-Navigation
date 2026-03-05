#!/bin/bash
# YOLO检测诊断脚本

echo "=========================================="
echo "YOLO检测诊断工具"
echo "=========================================="
echo ""

echo "1. 检查YOLO相关话题："
echo "----------------------------------------"
ros2 topic list | grep -E "(yolo|camera|image)" || echo "  未找到相关话题"
echo ""

echo "2. 检查图像话题是否在发布："
echo "----------------------------------------"
if ros2 topic hz /g1/g1_rgbd_camera/image_raw 2>&1 | head -3; then
    echo "   ✓ 图像话题正在发布"
else
    echo "   ✗ 图像话题未发布或不存在"
fi
echo ""

echo "3. 检查YOLO检测话题（如果存在）："
echo "----------------------------------------"
if ros2 topic hz /g1/yolo_detections/annotated_image 2>&1 | head -3; then
    echo "   ✓ YOLO检测话题正在发布"
else
    echo "   ℹ YOLO检测话题不存在（可能发布到原话题）"
fi
echo ""

echo "4. 检查节点日志中的YOLO信息："
echo "----------------------------------------"
echo "   请查看hrl_control_node的输出，查找以下关键词："
echo "   - [YOLO] Loading YOLO model"
echo "   - [YOLO] Running detection"
echo "   - [YOLO VIS] Published visualization image"
echo "   - [YOLO] Detected X objects"
echo ""

echo "5. 常见问题排查："
echo "----------------------------------------"
echo "   a) YOLO模型未加载："
echo "      - 检查是否有 '[YOLO] Failed to load model' 错误"
echo "      - 运行: pip install ultralytics"
echo ""
echo "   b) 图像未接收："
echo "      - 检查是否有 '[CAMERA] Received image' 日志"
echo "      - 检查话题名称是否正确: /g1/g1_rgbd_camera/image_raw"
echo ""
echo "   c) 发布频率限制："
echo "      - YOLO图像每0.1秒发布一次（10Hz）"
echo "      - 如果看不到，等待几秒钟"
echo ""
echo "   d) RViz配置："
echo "      - 确保订阅话题: /g1/g1_rgbd_camera/image_raw"
echo "      - 类型: Image"
echo "      - 检查Fixed Frame是否正确"
echo ""

echo "6. 手动测试YOLO话题："
echo "----------------------------------------"
echo "   运行以下命令查看话题内容："
echo "   ros2 topic echo /g1/g1_rgbd_camera/image_raw --once"
echo ""

echo "7. 检查ultralytics是否安装："
echo "----------------------------------------"
python3 -c "import ultralytics; print(f'✓ ultralytics版本: {ultralytics.__version__}')" 2>&1 || echo "   ✗ ultralytics未安装，运行: pip install ultralytics"
echo ""

echo "8. 检查opencv是否可用："
echo "----------------------------------------"
python3 -c "import cv2; print(f'✓ OpenCV版本: {cv2.__version__}')" 2>&1 || echo "   ✗ OpenCV未安装"
echo ""

echo "=========================================="
echo "诊断完成"
echo "=========================================="

