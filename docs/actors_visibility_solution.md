# Actors可见性解决方案

## 当前状态

### Actors（移动的医护人员）
- 4个actors已定义，使用 `walking_person` 模型
- 有移动轨迹，但可能不可见（DAE文件可能没有正确的动画）

### 静态Scrubs模型（可见的医护人员）
- 4个静态Scrubs模型已添加在相同位置
- 这些模型**可见**，但**不会移动**
- 作为视觉参考，帮助识别医护人员位置

## 解决方案选项

### 方案1：使用改进的DAE文件（当前）
- ✅ 已创建 `walking_person/meshes/walk.dae`
- ✅ 包含可见的几何体（蓝色胶囊）
- ⚠️ 需要测试是否在Gazebo中可见

### 方案2：使用医院场景中的模型
由于医院场景中的模型（Scrubs、FemaleVisitor等）是静态模型（OBJ格式），不能直接用于actors。

**替代方案**：
1. 将Scrubs模型转换为DAE格式（需要工具）
2. 使用Gazebo插件让Scrubs模型移动（需要编写插件）
3. 创建简单的DAE文件，引用Scrubs的mesh

### 方案3：混合方案（推荐）
- **Actors**: 用于移动逻辑（可能不可见）
- **静态Scrubs模型**: 用于可视化（可见但不移动）
- 将它们放在相同位置，这样可以看到医护人员

## 测试步骤

1. **启动场景**：
   ```bash
   source ./setup_mall_sim.sh
   ros2 launch sim/launch/g1_hospital_navigation.launch.py
   ```

2. **检查可见性**：
   - 在Gazebo中查找蓝色的胶囊（actors）
   - 查找Scrubs模型（穿蓝色衣服的医护人员）

3. **如果actors不可见**：
   - 静态Scrubs模型仍然可见
   - 可以手动移动它们来模拟动态障碍物
   - 或者使用Gazebo的模型插件让它们移动

## 未来改进

如果需要真正的移动医护人员：

1. **创建DAE动画文件**：
   - 使用Blender或其他工具
   - 将Scrubs模型转换为带动画的DAE
   - 用于actors

2. **使用Gazebo插件**：
   - 编写自定义插件
   - 让Scrubs模型沿着轨迹移动
   - 更灵活但需要编程

3. **使用ROS2节点**：
   - 创建ROS2节点
   - 通过Gazebo服务移动模型
   - 实时控制位置和姿态

## 当前配置

- **Actors位置**（移动，可能不可见）：
  - nurse_corridor_01: (0, 0) → (0, 12)
  - nurse_corridor_02: (0, 12) → (0, 0)
  - staff_crossing: (-5, 5) → (5, 5)
  - elevator_area_staff: (-1.5, 18) ↔ (-1.5, 19.5)

- **静态Scrubs位置**（可见，不移动）：
  - nurse_static_01: (0, 0)
  - nurse_static_02: (0, 12)
  - staff_static_01: (-5, 5)
  - elevator_staff_static: (-1.5, 18)

## 建议

**当前最佳方案**：
1. 测试actors是否可见（使用更新后的DAE文件）
2. 如果不可见，使用静态Scrubs模型作为视觉参考
3. 对于导航测试，可以手动移动Scrubs模型或使用Gazebo GUI

**长期方案**：
- 创建或下载带有正确动画的DAE文件
- 或开发Gazebo插件让Scrubs模型移动

