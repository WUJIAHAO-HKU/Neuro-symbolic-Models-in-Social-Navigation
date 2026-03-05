# 图表放置指南

## 📊 已添加的图表位置

### 1. 训练损失图表 ✅

**文件**: `artifacts/analysis/publication/figure_training_loss.png` (505 KB)

**位置**: Section IV (System Implementation and Training) - Subsection IV-A.2

**引用**: `Figure~\ref{fig:training_loss}`

**内容**: 
- (a) 线性尺度的训练和验证损失
- (b) 对数尺度的训练和验证损失
- 显示98.2%的损失下降

### 2. Gazebo场景截图（需要添加）📸

**预留位置**: Section IV-B (Simulation Environment)

**Figure引用**: `Figure~\ref{fig:gazebo_scene}`

**需要的文件**:
- `gazebo_scene_1.png` - 初始场景（机器人和动态障碍物）
- `gazebo_scene_2.png` - 机器人在拥挤走廊中导航

**如何获取**:
1. 启动Gazebo仿真：
   ```bash
   ros2 launch sim/launch/g1_hospital_navigation.launch.py
   ```
2. 在Gazebo中截图：
   - 场景1：初始状态，显示机器人、静态障碍物和动态行人
   - 场景2：机器人正在导航，周围有多个动态代理
3. 保存为PNG格式，分辨率至少1920x1080
4. 放置到：`Computer_Society_LaTeX_template/gazebo_scene_1.png` 和 `gazebo_scene_2.png`

### 3. RViz多模态感知可视化（需要添加）📸

**预留位置**: Section IV-C (Multi-Modal Perception Visualization)

**Figure引用**: `Figure~\ref{fig:perception_visualization}`

**需要的文件**:
- `rviz_depth_camera.png` - 深度相机图像
- `rviz_lidar_pointcloud.png` - 3D LiDAR点云
- `rviz_yolo_detection.png` - YOLO检测结果

**如何获取**:
1. 启动RViz：
   ```bash
   ros2 launch sim/launch/g1_hospital_navigation.launch.py
   # RViz会自动打开
   ```
2. 在RViz中配置显示：
   - **深度相机**: 添加 `Image` 显示，订阅 `/g1/g1_rgbd_camera/depth/image_raw`
   - **3D LiDAR**: 添加 `PointCloud2` 显示，订阅 `/g1_velodyne_points/out`
   - **YOLO检测**: 添加 `Image` 显示，订阅 `/g1/g1_rgbd_camera/image_raw`（已包含YOLO标注）
3. 调整视角和颜色方案，确保清晰可见
4. 截图并保存为PNG格式
5. 放置到：`Computer_Society_LaTeX_template/rviz_depth_camera.png` 等

## 📝 论文中的图表引用

### 已完成的图表

1. **Figure 1** (`figure_1_performance_comparison.png`): 综合性能对比
   - 位置: Section V-B.2
   - 引用: `Figure~\ref{fig:performance_comparison}`

2. **Figure 2** (`figure_2_scenario_analysis.png`): 场景分析
   - 位置: Section V-B.3
   - 引用: `Figure~\ref{fig:scenario_analysis}`

3. **Figure 3** (`figure_3_statistical_significance.png`): 统计显著性分析
   - 位置: Section V-B.2
   - 引用: `Figure~\ref{fig:statistical_significance}`

4. **Figure 4** (`figure_4_risk_action_timeline.png`): 动态风险-动作时间线
   - 位置: Section VI (Dynamic Risk Assessment)
   - 引用: `Figure~\ref{fig:risk_timeline}`

5. **Figure 5** (`figure_training_loss.png`): 训练损失曲线 ✅
   - 位置: Section IV-A.2
   - 引用: `Figure~\ref{fig:training_loss}`

### 需要添加的图表

6. **Figure 6** (`gazebo_scene_1.png`, `gazebo_scene_2.png`): Gazebo场景截图
   - 位置: Section IV-B
   - 引用: `Figure~\ref{fig:gazebo_scene}`
   - 状态: ⏳ 等待添加截图

7. **Figure 7** (`rviz_depth_camera.png`, `rviz_lidar_pointcloud.png`, `rviz_yolo_detection.png`): RViz多模态感知可视化
   - 位置: Section IV-C
   - 引用: `Figure~\ref{fig:perception_visualization}`
   - 状态: ⏳ 等待添加截图

## 🎯 截图要求

### Gazebo截图要求

- **分辨率**: 至少 1920×1080
- **格式**: PNG
- **内容**:
  - 清晰显示G1机器人
  - 显示医院环境（走廊、房间等）
  - 显示动态障碍物（行人、推车等）
  - 良好的光照和视角

### RViz截图要求

- **分辨率**: 至少 1920×1080
- **格式**: PNG
- **内容**:
  - **深度相机**: 清晰的深度图，颜色编码（红=近，蓝=远）
  - **3D LiDAR**: 点云可视化，不同对象用不同颜色
  - **YOLO检测**: 带边界框和标签的RGB图像

## 📂 文件结构

```
Computer_Society_LaTeX_template/
├── gazebo_scene_1.png          ← 需要添加
├── gazebo_scene_2.png          ← 需要添加
├── rviz_depth_camera.png      ← 需要添加
├── rviz_lidar_pointcloud.png  ← 需要添加
└── rviz_yolo_detection.png    ← 需要添加

artifacts/analysis/publication/
├── figure_1_performance_comparison.png      ✅
├── figure_2_scenario_analysis.png          ✅
├── figure_3_statistical_significance.png   ✅
├── figure_4_risk_action_timeline.png       ✅
└── figure_training_loss.png                 ✅
```

## 🔧 快速截图脚本

创建 `scripts/capture_screenshots.sh` 来帮助截图：

```bash
#!/bin/bash
# 截图辅助脚本

echo "=== Gazebo和RViz截图指南 ==="
echo ""
echo "1. 启动仿真："
echo "   ros2 launch sim/launch/g1_hospital_navigation.launch.py"
echo ""
echo "2. 等待Gazebo和RViz完全加载"
echo ""
echo "3. 在Gazebo中截图："
echo "   - 场景1：初始状态"
echo "   - 场景2：导航中"
echo "   - 保存到: Computer_Society_LaTeX_template/gazebo_scene_1.png"
echo ""
echo "4. 在RViz中配置并截图："
echo "   - 深度相机: /g1/g1_rgbd_camera/depth/image_raw"
echo "   - 3D LiDAR: /g1_velodyne_points/out"
echo "   - YOLO: /g1/g1_rgbd_camera/image_raw"
echo "   - 保存到: Computer_Society_LaTeX_template/rviz_*.png"
```

## ✅ 检查清单

- [x] 训练损失图表已生成
- [x] LaTeX文档中已预留Gazebo截图位置
- [x] LaTeX文档中已预留RViz可视化位置
- [x] 所有图表引用已添加
- [ ] Gazebo场景截图需要添加（用户操作）
- [ ] RViz可视化截图需要添加（用户操作）

## 📝 论文中的分析文本

论文中已经包含了以下分析：

1. **训练损失分析** (Section IV-A.2):
   - 损失下降98.2%
   - 收敛行为分析
   - 最佳训练/验证损失

2. **Gazebo场景描述** (Section IV-B):
   - 仿真环境说明
   - 场景设置描述

3. **多模态感知分析** (Section IV-C):
   - 深度相机的作用
   - 3D LiDAR的优势
   - YOLO检测的意义
   - 多模态融合的创新点

所有分析文本已包含在LaTeX文档中，只需要添加实际的截图文件即可。

