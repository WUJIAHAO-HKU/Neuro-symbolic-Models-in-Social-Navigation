# 键盘控制机器人快速指南

## 🚀 快速开始

### 方法 1：使用启动脚本（推荐）

```bash
# 在项目根目录下运行
./run_teleop.sh
```

### 方法 2：手动启动

```bash
# 1. 设置 ROS 2 环境
source /opt/ros/humble/setup.bash

# 2. 设置项目环境
source install/setup.bash

# 3. 运行键盘控制
ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=/g1/cmd_vel
```

## 📋 完整工作流程（3个终端）

### 终端 1：启动仿真环境

```bash
cd "/home/wujiahao/Neuro-symbolic Models in Social Navigation"
source /opt/ros/humble/setup.bash
source install/setup.bash
ros2 launch sim/launch/g1_hospital_navigation.launch.py
```

等待 Gazebo 和 RViz 完全启动后，继续下一步。

### 终端 2：启动键盘控制

```bash
cd "/home/wujiahao/Neuro-symbolic Models in Social Navigation"
./run_teleop.sh
```

**重要：** 确保终端 2 处于活动状态（点击终端窗口），这样键盘输入才能被捕获。

### 终端 3：启动 HRL 控制节点（可选）

如果你想同时运行智能控制：

```bash
cd "/home/wujiahao/Neuro-symbolic Models in Social Navigation"
source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 run nsn_social_navigation hrl_control_node \
  --ros-args \
  -p predicate_model:=artifacts/rich_predicate_model_v2.pt \
  -p tom_model:=artifacts/tom_model.pt \
  -p action_log:=data/experiments/logs/nsn_tom/hospital/episode_log.csv \
  -p log_level:=INFO \
  -p yolo_confidence_threshold:=0.05
```

**注意：** 如果同时运行键盘控制和 HRL 节点，两者都会向 `/g1/cmd_vel` 发布命令，可能会发生冲突。建议：
- 只使用键盘控制：只运行终端 1 和 2
- 只使用 HRL 控制：只运行终端 1 和 3
- 或者修改代码，让键盘控制使用不同的话题（如 `/g1/manual_cmd_vel`）

## ⌨️ 键盘控制说明

### 基本移动

| 按键 | 功能 | 说明 |
|------|------|------|
| `i` | 前进 | 机器人向前移动 |
| `,` (逗号) | 后退 | 机器人向后移动 |
| `j` | 左转 | 机器人逆时针旋转 |
| `l` | 右转 | 机器人顺时针旋转 |
| `k` | 停止 | 机器人停止移动 |

### 速度调节

| 按键 | 功能 |
|------|------|
| `q` | 增加线速度（前进/后退速度） |
| `z` | 减少线速度 |
| `w` | 增加角速度（旋转速度） |
| `x` | 减少角速度 |

### 其他

- `Ctrl+C` - 退出键盘控制程序

## 🎯 使用技巧

1. **确保终端处于活动状态**
   - 键盘控制需要在终端 2 处于活动状态时才能工作
   - 点击终端 2 的窗口使其获得焦点

2. **速度控制**
   - 默认速度可能较快，建议先按几次 `z` 降低线速度
   - 在狭窄空间中移动时，使用较低速度更安全

3. **停止操作**
   - 随时按 `k` 可以立即停止机器人
   - 松开所有按键时，机器人也会停止

4. **平滑控制**
   - 短按按键进行微调
   - 长按按键进行连续移动
   - 组合使用（如 `i` + `j`）可以边前进边转弯

## 🔧 故障排除

### 问题：键盘控制没有反应

**解决方案：**
1. 检查终端 2 是否处于活动状态（点击窗口）
2. 确认仿真环境已启动（终端 1 显示 Gazebo 和 RViz 运行中）
3. 检查话题是否正确：
   ```bash
   ros2 topic echo /g1/cmd_vel --once
   ```
   在终端 2 按键时应该能看到消息输出

### 问题：提示 "ros2: command not found"

**解决方案：**
确保已经 source 了 ROS 2 环境：
```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
```

### 问题：机器人移动太快

**解决方案：**
在启动键盘控制后，先按几次 `z` 键降低线速度，按几次 `x` 键降低角速度。

### 问题：想同时使用键盘和 HRL 控制

**解决方案：**
需要修改代码，让它们使用不同的话题。或者：
- 启动时先让 HRL 控制运行
- 需要手动干预时，临时停止 HRL 节点，启动键盘控制
- 完成手动控制后，重新启动 HRL 节点

## 📝 示例会话

```bash
# 终端 1
$ source /opt/ros/humble/setup.bash
$ source install/setup.bash
$ ros2 launch sim/launch/g1_hospital_navigation.launch.py
# ... Gazebo 启动 ...

# 终端 2
$ cd "/home/wujiahao/Neuro-symbolic Models in Social Navigation"
$ ./run_teleop.sh
启动键盘控制节点...
控制说明:
  i - 前进
  , - 后退
  j - 左转
  l - 右转
  k - 停止

按 Ctrl+C 退出

# 此时可以开始按键控制机器人
```

## 🎓 进阶用法

### 录制控制轨迹

如果你想录制机器人的控制轨迹用于后续分析：

```bash
# 在终端 2 启动键盘控制之前，先录制 cmd_vel 话题
ros2 bag record /g1/cmd_vel -o control_trajectory
```

### 可视化控制命令

在 RViz2 中，你可以添加：
- **RobotModel** - 查看机器人模型
- **TF** - 查看坐标变换
- **LaserScan** - 查看激光扫描数据
- **PointCloud2** - 查看点云数据

这些都可以帮助你更好地理解机器人的状态和控制效果。

