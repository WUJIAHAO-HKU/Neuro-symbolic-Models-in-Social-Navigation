# 医院场景问题修复总结

## ✅ 已修复的问题

### 1. 机器人卡在墙中间
**问题**: 机器人spawn在(0, 0, 0.5)，可能卡在墙壁或障碍物中

**修复**:
- 调整spawn位置到 `(0, -2, 0.5)` - 主走廊的开放区域
- 设置朝向为北方（yaw=1.5708），面向电梯区域
- 位置远离墙壁和静态障碍物

**文件**: `sim/launch/g1_hospital_navigation.launch.py` (第80-83行)

### 2. 移动的医护人员不可见
**问题**: Actors只有skin和animation，没有可见的link

**修复**:
- 为所有4个actors添加了`<link>`元素
- 使用红色盒子（0.5x0.5x1.6m）作为可视化
- 颜色：红色 (0.8, 0.2, 0.2, 1) 便于识别

**文件**: `aws-robomaker-hospital-world/worlds/hospital.world`

**Actors列表**:
- `nurse_corridor_01`: 主走廊，从入口向电梯移动
- `nurse_corridor_02`: 主走廊，从电梯向入口移动（反向）
- `staff_crossing`: 横穿走廊
- `elevator_area_staff`: 电梯区域附近移动

### 3. RViz可视化配置
**问题**: 需要可视化传感器数据

**修复**:
- 创建了RViz配置文件：`config/hospital_rviz.rviz`
- 在launch文件中自动启动RViz
- 配置了以下显示：
  - **Grid**: 网格参考
  - **RobotModel**: 机器人模型
  - **LaserScan**: LiDAR扫描数据（红色点云）
  - **Camera**: RGB相机图像
  - **IMU**: IMU数据可视化
  - **TF**: 坐标变换树

**文件**: 
- `config/hospital_rviz.rviz` - RViz配置
- `sim/launch/g1_hospital_navigation.launch.py` - 添加了RViz节点

## 🚀 使用方法

### 启动完整系统（包含RViz）

```bash
source ./setup_mall_sim.sh
ros2 launch sim/launch/g1_hospital_navigation.launch.py
```

这将启动：
1. ✅ Gazebo仿真（医院场景）
2. ✅ 机器人spawn在开放区域
3. ✅ 4个移动的医护人员（红色盒子）
4. ✅ RViz可视化窗口

### 在RViz中查看传感器

RViz会自动打开并显示：
- **LiDAR点云**: 红色点显示障碍物
- **相机图像**: 实时RGB图像
- **机器人模型**: G1机器人
- **TF树**: 坐标变换关系

### 手动启动RViz（如果需要）

如果RViz没有自动启动，可以手动运行：

```bash
rviz2 -d config/hospital_rviz.rviz
```

## 🔍 验证步骤

### 1. 检查机器人位置
- [ ] 机器人应该在主走廊的开放区域
- [ ] 不卡在墙壁或障碍物中
- [ ] 机器人朝向北方（面向电梯区域）

### 2. 检查动态障碍物
- [ ] 能看到4个红色盒子在移动
- [ ] `nurse_corridor_01` 和 `nurse_corridor_02` 在主走廊中移动
- [ ] `staff_crossing` 横穿走廊
- [ ] `elevator_area_staff` 在电梯区域移动

### 3. 检查RViz
- [ ] RViz窗口自动打开
- [ ] 能看到LiDAR点云（红色点）
- [ ] 能看到相机图像
- [ ] 能看到机器人模型

### 4. 检查传感器数据

在终端中运行：

```bash
# 查看LiDAR数据
ros2 topic echo /g1/scan --once

# 查看IMU数据
ros2 topic echo /g1/imu/data --once

# 查看相机信息
ros2 topic echo /g1/g1_rgbd_camera/rgb/camera_info --once
```

## 📊 RViz显示说明

### LiDAR点云
- **颜色**: 红色点
- **大小**: 3像素
- **话题**: `/g1/scan`
- **显示**: 实时扫描数据，显示障碍物位置

### 相机图像
- **话题**: `/g1/g1_rgbd_camera/rgb/image_raw`
- **分辨率**: 640x480
- **显示**: 实时RGB图像

### IMU可视化
- **话题**: `/g1/imu/data`
- **显示**: 加速度和角速度箭头

### TF树
- **固定坐标系**: `odom`
- **显示**: 所有坐标变换关系

## 🎯 动态障碍物位置

### nurse_corridor_01
- 路径: (0, 0) → (0, 12)
- 速度: ~0.4 m/s
- 循环: 是

### nurse_corridor_02
- 路径: (0, 12) → (0, 0)
- 速度: ~0.4 m/s
- 循环: 是

### staff_crossing
- 路径: (-5, 5) → (5, 5)
- 速度: ~0.5 m/s
- 循环: 是

### elevator_area_staff
- 路径: (-1.5, 18) → (-1.5, 19.5) → (-1.5, 18)
- 速度: ~0.1 m/s
- 循环: 是

## 🐛 如果仍然有问题

### 机器人仍然卡住
1. 尝试调整spawn位置：
   - 修改 `g1_hospital_navigation.launch.py` 中的 `-x`, `-y` 参数
   - 建议位置：`(0, -3, 0.5)` 或 `(2, -2, 0.5)`

### 仍然看不到医护人员
1. 检查Gazebo日志中的actor错误
2. 确认 `walking_person` 模型存在：`ls ~/.gazebo/models/walking_person/`
3. 在Gazebo中查看是否有红色盒子在移动

### RViz不显示数据
1. 检查话题是否发布：`ros2 topic list | grep g1`
2. 检查RViz中的话题名称是否正确
3. 确认Fixed Frame设置为 `odom`

## 📝 相关文件

- Launch文件: `sim/launch/g1_hospital_navigation.launch.py`
- RViz配置: `config/hospital_rviz.rviz`
- 场景文件: `aws-robomaker-hospital-world/worlds/hospital.world`
- 任务配置: `config/hospital_tasks.yaml`
- 传感器测试: `scripts/test_sensors.py`

