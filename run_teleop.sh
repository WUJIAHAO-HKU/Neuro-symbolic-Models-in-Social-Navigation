#!/bin/bash
# 键盘控制启动脚本
# 自动设置 ROS 2 和项目环境

# 设置 ROS 2 环境
source /opt/ros/humble/setup.bash

# 设置项目环境
cd "$(dirname "$0")"
source install/setup.bash

# 运行键盘控制
echo "启动键盘控制节点..."
echo "控制说明:"
echo "  i - 前进"
echo "  , - 后退"
echo "  j - 左转"
echo "  l - 右转"
echo "  k - 停止"
echo ""
echo "按 Ctrl+C 退出"
echo ""

ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=/g1/cmd_vel

