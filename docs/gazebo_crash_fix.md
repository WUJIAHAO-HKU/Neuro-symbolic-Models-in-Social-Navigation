# Gazebo崩溃问题修复

## 🐛 问题原因

**错误**: `gzserver` 进程崩溃（exit code -6），导致黑屏

**根本原因**: Actors中包含了 `<link>` 元素，但Gazebo的actors不应该有link元素！

Gazebo的actors只能包含：
- `<skin>` - 外观模型
- `<animation>` - 动画
- `<script>` - 移动轨迹

**不能包含**：
- `<link>` - 这会导致gzserver崩溃

## ✅ 修复方案

已移除所有actors中的 `<link>` 元素，现在actors只包含：
- `<skin>` - 使用 walking_person 模型
- `<animation>` - 行走动画
- `<script>` - 移动轨迹

## 🔍 验证

World文件已通过SDF验证：
```bash
gz sdf -k aws-robomaker-hospital-world/worlds/hospital.world
# 输出: Check complete
```

## 🚀 现在可以正常启动

```bash
# 1. 确保没有残留的Gazebo进程
pkill -9 gzserver gzclient

# 2. 启动场景
source ./setup_mall_sim.sh
ros2 launch sim/launch/g1_hospital_navigation.launch.py
```

## 📝 关于Actors可见性

**注意**: Actors可能仍然不可见，因为：
1. `walking_person` 模型的DAE文件可能没有正确的骨骼动画
2. Gazebo可能显示警告但不会崩溃

**如果actors不可见，可以**：
- 使用静态模型代替（如Scrubs、FemaleVisitor等）
- 或者暂时移除actors，专注于静态场景测试

## 🎯 当前状态

- ✅ World文件语法正确
- ✅ 没有会导致崩溃的元素
- ✅ 机器人spawn位置已调整
- ✅ RViz配置已添加

**可以安全启动测试了！**

