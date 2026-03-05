# 医院医护人员移动功能

## 概述

已实现让可见的Scrubs模型（医护人员）沿着预定轨迹移动的功能。这解决了actors不可见的问题，同时保持了动态障碍物的功能。

## 实现方案

### 1. 静态Scrubs模型（可见）
- 4个Scrubs模型已添加到场景中
- 位置与actors轨迹的起点/终点对应
- 使用医院场景中的真实医护人员模型

### 2. ROS2移动节点（`move_hospital_staff.py`）
- 通过Gazebo服务 `/gazebo/set_entity_state` 控制模型位置
- 10Hz更新频率（每0.1秒更新一次）
- 支持循环轨迹和单次移动
- 自动插值计算中间位置

## 医护人员配置

### nurse_static_01
- **轨迹**: (0, 0) → (0, 12)
- **速度**: 0.4 m/s
- **循环**: 是
- **描述**: 在主走廊从南向北移动

### nurse_static_02
- **轨迹**: (0, 12) → (0, 0)
- **速度**: 0.4 m/s
- **循环**: 是
- **描述**: 在主走廊从北向南移动（与nurse_static_01相反方向）

### staff_static_01
- **轨迹**: (-5, 5) → (5, 5)
- **速度**: 0.5 m/s
- **循环**: 是
- **描述**: 横向穿越走廊

### elevator_staff_static
- **轨迹**: (-1.5, 18) → (-1.5, 19.5) → (-1.5, 18)
- **速度**: 0.1 m/s
- **循环**: 是
- **描述**: 在电梯区域来回移动

## 使用方法

### 自动启动（推荐）

启动launch文件时，`move_hospital_staff.py`会自动启动：

```bash
source ./setup_mall_sim.sh
ros2 launch sim/launch/g1_hospital_navigation.launch.py
```

### 手动启动

如果需要单独测试移动功能：

```bash
# 终端1: 启动Gazebo
source ./setup_mall_sim.sh
ros2 launch sim/launch/g1_hospital_navigation.launch.py

# 终端2: 启动移动节点
source /opt/ros/humble/setup.bash
python3 scripts/move_hospital_staff.py
```

## 技术细节

### 位置插值算法

使用线性插值计算两个航点之间的位置：

```python
alpha = (current_time - start_time) / (end_time - start_time)
x = start_x + alpha * (end_x - start_x)
y = start_y + alpha * (end_y - start_y)
```

### 角度插值

处理角度环绕（-π到π）：

```python
dyaw = end_yaw - start_yaw
if dyaw > π: dyaw -= 2π
if dyaw < -π: dyaw += 2π
yaw = start_yaw + alpha * dyaw
```

### Gazebo服务调用

使用异步调用避免阻塞：

```python
request = SetEntityState.Request()
request.state.name = entity_name
request.state.pose.position = Point(x=x, y=y, z=z)
# ... 设置姿态 ...
future = self.set_state_client.call_async(request)
```

## 验证清单

启动后检查：

- [ ] `hospital_staff_mover`节点成功启动
- [ ] 日志显示"Gazebo services ready!"
- [ ] 在Gazebo中看到Scrubs模型移动
- [ ] 模型沿着预定轨迹移动
- [ ] 模型在轨迹终点后循环回到起点

## 故障排除

### 问题1: 节点无法连接到Gazebo服务

**症状**: 日志显示"Timeout waiting for Gazebo services!"

**解决方案**:
1. 确保Gazebo已完全启动
2. 检查Gazebo服务是否可用：
   ```bash
   ros2 service list | grep gazebo
   ```
3. 增加等待时间（修改`max_wait`变量）

### 问题2: 模型不移动

**症状**: 模型保持在初始位置

**解决方案**:
1. 检查模型名称是否正确（在Gazebo中查看模型名称）
2. 检查轨迹配置是否正确
3. 查看节点日志是否有错误信息

### 问题3: 模型移动不流畅

**症状**: 模型移动有跳跃

**解决方案**:
1. 增加更新频率（减小timer周期）
2. 检查Gazebo物理引擎设置
3. 确保没有其他节点同时控制模型

## 自定义配置

### 修改轨迹

编辑`scripts/move_hospital_staff.py`中的`self.staff_configs`：

```python
{
    'name': 'your_model_name',
    'trajectory': [
        {'time': 0, 'x': 0.0, 'y': 0.0, 'yaw': 0.0},
        {'time': 30, 'x': 10.0, 'y': 10.0, 'yaw': 1.5708},
    ],
    'speed': 0.5,  # m/s (仅供参考，实际速度由轨迹时间决定)
    'loop': True,
}
```

### 添加更多医护人员

在`self.staff_configs`列表中添加新配置：

```python
{
    'name': 'new_staff_member',
    'trajectory': [...],
    'speed': 0.4,
    'loop': True,
}
```

然后在`hospital.world`中添加对应的Scrubs模型。

## 性能考虑

- **更新频率**: 10Hz（每0.1秒）提供流畅的移动
- **服务调用**: 异步调用避免阻塞主循环
- **计算开销**: 线性插值计算量很小，可忽略

## 未来改进

1. **速度控制**: 根据轨迹自动计算速度，而不是固定值
2. **避障**: 添加简单的避障逻辑
3. **交互**: 与机器人交互时暂停或改变轨迹
4. **可视化**: 在RViz中显示轨迹路径
5. **配置文件**: 将轨迹配置移到YAML文件

## 相关文件

- `scripts/move_hospital_staff.py`: 移动节点实现
- `sim/launch/g1_hospital_navigation.launch.py`: Launch文件（包含staff_mover）
- `aws-robomaker-hospital-world/worlds/hospital.world`: 世界文件（包含Scrubs模型定义）

