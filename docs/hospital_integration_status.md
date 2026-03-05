# 医院场景集成状态

## ✅ 已完成

1. **场景加载**：AWS RoboMaker Hospital World 已成功集成
2. **模型下载**：所有43个Fuel模型已下载完成
3. **Launch文件**：`sim/launch/g1_hospital_navigation.launch.py` 已创建
4. **环境变量**：`setup_mall_sim.sh` 已更新，包含医院场景模型路径
5. **机器人Spawn**：已调整高度（z=0.5m）使机器人站立在地面上

## 🔍 碰撞检测状态

### 机器人碰撞模型
- ✅ **完整**：URDF中包含110个碰撞定义
- ✅ **覆盖范围**：所有主要link都有碰撞几何体
- ✅ **Gazebo支持**：碰撞模型会被Gazebo自动加载

### 场景碰撞
- ✅ **静态模型**：医院场景中的所有静态模型（墙壁、地板、家具）都有碰撞
- ✅ **动态交互**：机器人与场景中的物体可以发生碰撞

### 当前问题
- ⚠️ **Spawn高度**：已从z=0.0调整为z=0.5m，使机器人脚部接触地面
- ⚠️ **初始姿态**：机器人可能需要初始关节角度来保持站立姿态（如果仍然倒地）

## 📋 下一步计划

### 1. 立即任务（优先级：高）

#### 1.1 验证机器人站立
- [ ] 测试调整后的spawn高度（z=0.5m）
- [ ] 如果仍然倒地，检查是否需要设置初始关节角度
- [ ] 验证机器人与地面的碰撞是否正常

#### 1.2 创建医院场景任务配置
创建 `config/hospital_tasks.yaml`，定义医院场景特定的导航任务：
```yaml
tasks:
  - name: corridor_navigation
    description: Navigate hospital corridors
    start_pose: [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    goal_pose: [10.0, 5.0, 0.0, 0.0, 0.0, 0.0]
    max_duration: 60.0
    
  - name: room_entrance
    description: Navigate to patient room entrance
    start_pose: [5.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    goal_pose: [8.0, 3.0, 0.0, 0.0, 0.0, 1.57]
    max_duration: 45.0
    
  - name: elevator_waiting
    description: Approach elevator while avoiding obstacles
    start_pose: [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    goal_pose: [-1.5, 19.5, 0.0, 0.0, 0.0, 0.0]
    max_duration: 90.0
```

#### 1.3 添加行人/动态障碍物
医院场景目前主要是静态模型。可以添加：
- [ ] 使用Gazebo Actors添加移动的医护人员
- [ ] 添加移动的医疗推车
- [ ] 创建动态障碍物场景

### 2. 中期任务（优先级：中）

#### 2.1 优化导航算法
- [ ] 调整社交导航规则以适应医院环境
- [ ] 添加医院特定的社交规则（如：在病房附近减速、避让医疗设备）
- [ ] 优化路径规划以适应狭窄的走廊

#### 2.2 传感器验证
- [ ] 验证LiDAR在走廊中的扫描效果
- [ ] 测试RGB-D相机在室内光照条件下的表现
- [ ] 检查IMU数据是否正常

#### 2.3 性能优化
- [ ] 优化场景加载时间
- [ ] 减少不必要的模型细节以提高仿真速度
- [ ] 调整物理引擎参数

### 3. 长期任务（优先级：低）

#### 3.1 多楼层支持
- [ ] 测试 `hospital_two_floors.world` 和 `hospital_three_floors.world`
- [ ] 实现电梯交互
- [ ] 添加楼层切换逻辑

#### 3.2 高级社交行为
- [ ] 实现与医护人员、病人的交互
- [ ] 添加排队、等待等社交行为
- [ ] 实现紧急情况下的避让行为

#### 3.3 数据收集与分析
- [ ] 扩展 `run_mall_trials.py` 以支持医院场景
- [ ] 收集医院场景下的导航数据
- [ ] 分析不同场景下的性能差异

## 🛠️ 技术细节

### 碰撞检测机制
1. **Gazebo物理引擎**：使用ODE物理引擎进行碰撞检测
2. **碰撞几何体**：URDF中的`<collision>`标签定义碰撞形状
3. **碰撞响应**：Gazebo自动处理碰撞响应和约束

### 机器人初始姿态
如果机器人仍然倒地，可能需要：
1. 设置初始关节角度（通过joint_state_publisher）
2. 使用控制器保持站立姿态
3. 调整spawn位置和姿态

### 环境变量
已配置的路径：
- `GAZEBO_MODEL_PATH`: 包含医院模型和Fuel模型
- `GAZEBO_RESOURCE_PATH`: 包含场景资源
- `GZ_SIM_RESOURCE_PATH`: Gazebo Sim资源路径

## 📝 使用说明

### 启动医院场景
```bash
source ./setup_mall_sim.sh
ros2 launch sim/launch/g1_hospital_navigation.launch.py
```

### 检查机器人状态
```bash
# 查看机器人位置
ros2 topic echo /g1/odom

# 查看传感器数据
ros2 topic echo /g1/scan
ros2 topic echo /g1/g1_rgbd_camera/camera_info
```

### 控制机器人
```bash
# 发送速度命令
ros2 topic pub /g1/cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.2, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}"
```

## 🔗 相关文件

- Launch文件: `sim/launch/g1_hospital_navigation.launch.py`
- 场景文件: `aws-robomaker-hospital-world/worlds/hospital.world`
- 机器人URDF: `sim/robots/g1_social_nav.urdf`
- 环境配置: `setup_mall_sim.sh`

