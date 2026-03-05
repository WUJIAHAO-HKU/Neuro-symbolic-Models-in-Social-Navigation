# 医院场景使用指南

## ✅ 已完成的功能

### 1. 医院场景任务配置
**文件**: `config/hospital_tasks.yaml`

定义了6个医院场景特定的导航任务：
- **corridor_navigation**: 从入口到电梯区域的主走廊导航
- **nurses_station_approach**: 接近护士站，避开医疗设备
- **elevator_waiting**: 导航到电梯区域，避开障碍物和人群
- **room_entrance**: 导航到病房入口，礼让医护人员
- **hallway_crossing**: 穿越主走廊，避开移动障碍物
- **emergency_evasion**: 绕过紧急设备和人员

### 2. 传感器测试脚本
**文件**: `scripts/test_sensors.py`

功能：
- 实时监控 LiDAR、RGB-D 相机、IMU 传感器数据
- 统计传感器接收的数据量和质量
- 生成详细的测试报告
- 检测传感器是否正常工作

### 3. 动态障碍物（Actors）
**文件**: `aws-robomaker-hospital-world/worlds/hospital.world`

已添加4个动态医护人员：
- **nurse_corridor_01**: 在主走廊中从入口向电梯方向移动
- **nurse_corridor_02**: 在主走廊中从电梯向入口方向移动（反向）
- **staff_crossing**: 横穿走廊的医护人员
- **elevator_area_staff**: 在电梯区域附近移动的医护人员

## 🚀 使用方法

### 启动医院场景

```bash
# 1. 设置环境变量
source ./setup_mall_sim.sh

# 2. 启动医院场景（包含动态障碍物）
ros2 launch sim/launch/g1_hospital_navigation.launch.py
```

### 测试传感器

在另一个终端中运行：

```bash
# 启动传感器测试脚本
python3 scripts/test_sensors.py
```

或者作为ROS2节点运行：

```bash
ros2 run python3 scripts/test_sensors.py
```

测试脚本会：
- 订阅所有传感器话题
- 每5秒输出一次状态报告
- 30秒后生成完整测试报告
- 显示传感器数据统计信息

### 运行医院场景任务

修改 `scripts/run_mall_trials.py` 以支持医院任务，或创建新的脚本：

```python
# 在 run_mall_trials.py 中添加
tasks_file = 'config/hospital_tasks.yaml'  # 使用医院任务配置
```

## 📊 传感器话题

### LiDAR
- **话题**: `/g1/scan`
- **类型**: `sensor_msgs/LaserScan`
- **范围**: 0.1m - 20.0m
- **角度**: -180° 到 +180°
- **采样数**: 720点

### RGB-D 相机
- **RGB图像**: `/g1/g1_rgbd_camera/rgb/image_raw`
- **相机信息**: `/g1/g1_rgbd_camera/rgb/camera_info`
- **深度图像**: `/g1/g1_rgbd_camera/depth/image_raw` (如果启用)
- **分辨率**: 640x480
- **FOV**: 60° (1.047弧度)

### IMU
- **话题**: `/g1/imu/data`
- **类型**: `sensor_msgs/Imu`
- **更新率**: 100Hz
- **数据**: 线性加速度、角速度、方向

## 🎯 动态障碍物行为

### 医护人员移动模式

1. **nurse_corridor_01**
   - 起点: (0, 0, 1.0)
   - 终点: (0, 12, 1.0)
   - 方向: 向北（朝向电梯）
   - 速度: 约 0.4 m/s
   - 循环: 是

2. **nurse_corridor_02**
   - 起点: (0, 12, 1.0)
   - 终点: (0, 0, 1.0)
   - 方向: 向南（朝向入口）
   - 速度: 约 0.4 m/s
   - 循环: 是

3. **staff_crossing**
   - 起点: (-5, 5, 1.0)
   - 终点: (5, 5, 1.0)
   - 方向: 东西向横穿
   - 速度: 约 0.5 m/s
   - 循环: 是

4. **elevator_area_staff**
   - 路径: 在电梯区域来回移动
   - 范围: y=18.0 到 y=19.5
   - 速度: 约 0.1 m/s
   - 循环: 是

## 🔧 自定义配置

### 添加更多动态障碍物

编辑 `aws-robomaker-hospital-world/worlds/hospital.world`，在 `</world>` 标签前添加：

```xml
<actor name="your_actor_name">
  <skin>
    <filename>model://walking_person/meshes/walk.dae</filename>
  </skin>
  <animation name="walk">
    <filename>model://walking_person/meshes/walk.dae</filename>
    <scale>1.0</scale>
  </animation>
  <script>
    <loop>true</loop>
    <delay_start>0</delay_start>
    <trajectory id="0" type="walking">
      <waypoint>
        <time>0</time>
        <pose>x y z roll pitch yaw</pose>
      </waypoint>
      <waypoint>
        <time>duration</time>
        <pose>x y z roll pitch yaw</pose>
      </waypoint>
    </trajectory>
  </script>
</actor>
```

### 修改任务配置

编辑 `config/hospital_tasks.yaml`：

```yaml
tasks:
  - name: your_task_name
    description: "Task description"
    start: [x, y, yaw]  # 起始位置和朝向
    goal: [x, y, yaw]   # 目标位置和朝向
    max_duration: 60.0  # 最大持续时间（秒）
```

## 📝 验证清单

### 场景加载
- [ ] Gazebo窗口正常打开
- [ ] 医院场景完整显示（墙壁、地板、家具）
- [ ] 机器人正确spawn在地面上（z=0.5m）

### 动态障碍物
- [ ] 能看到4个移动的医护人员
- [ ] 医护人员按预期路径移动
- [ ] 移动速度合理（约0.1-0.5 m/s）

### 传感器
- [ ] LiDAR数据正常（`ros2 topic echo /g1/scan`）
- [ ] 相机图像正常（`ros2 topic echo /g1/g1_rgbd_camera/rgb/image_raw`）
- [ ] IMU数据正常（`ros2 topic echo /g1/imu/data`）
- [ ] 传感器测试脚本运行正常

### 导航功能
- [ ] 机器人能接收速度命令（`ros2 topic pub /g1/cmd_vel ...`）
- [ ] 里程计数据正常（`ros2 topic echo /g1/odom`）
- [ ] 能检测到动态障碍物（通过LiDAR）

## 🐛 故障排除

### 机器人倒地
- 检查spawn高度（当前z=0.5m）
- 尝试调整到0.6m或0.7m
- 检查URDF中的碰撞模型

### 动态障碍物不显示
- 检查 `walking_person` 模型是否存在：`ls ~/.gazebo/models/walking_person/`
- 验证world文件SDF格式：`gz sdf -k aws-robomaker-hospital-world/worlds/hospital.world`
- 检查Gazebo日志中的actor错误

### 传感器无数据
- 检查话题是否发布：`ros2 topic list | grep g1`
- 验证传感器插件是否正确加载
- 检查URDF中的传感器配置

### 场景不显示
- 确认环境变量设置：`echo $GAZEBO_MODEL_PATH`
- 检查模型路径是否正确
- 查看Gazebo日志中的模型加载错误

## 📚 相关文件

- 任务配置: `config/hospital_tasks.yaml`
- 传感器测试: `scripts/test_sensors.py`
- Launch文件: `sim/launch/g1_hospital_navigation.launch.py`
- 场景文件: `aws-robomaker-hospital-world/worlds/hospital.world`
- 机器人URDF: `sim/robots/g1_social_nav.urdf`

## 🎓 下一步建议

1. **运行传感器测试**：验证所有传感器正常工作
2. **测试动态障碍物检测**：使用LiDAR检测移动的医护人员
3. **实现社交导航**：让机器人能够避让动态障碍物
4. **收集数据**：运行多个任务并记录数据
5. **优化性能**：根据测试结果调整参数

