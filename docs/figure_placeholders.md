# 论文图表占位说明

本文档说明需要在论文中添加的图像文件及其位置。

## 需要添加的图像

### 1. 训练损失图表 ✅
- **文件**: `artifacts/analysis/publication/figure_training_loss.png`
- **状态**: ✅ 已生成
- **位置**: Section III-C (Training Objective 部分之后)
- **说明**: 展示符号接地网络的训练损失下降过程

### 2. G1机器人在Gazebo医院场景截图 (2张)

#### 2.1 机器人整体视图
- **文件位置**: `artifacts/figures/gazebo_robot_overview.png`
- **说明**: G1机器人在医院走廊中的整体视图，展示机器人、环境和周围障碍物
- **LaTeX位置**: Section III-A (System Architecture) 或 Section IV-A (Experimental Setup)

#### 2.2 机器人局部视图
- **文件位置**: `artifacts/figures/gazebo_robot_closeup.png`
- **说明**: G1机器人的近距离视图，清晰显示传感器位置和机器人结构
- **LaTeX位置**: Section III-A (System Architecture)

### 3. RViz可视化图像 (3张)

#### 3.1 深度相机图像
- **文件位置**: `artifacts/figures/rviz_depth_camera.png`
- **说明**: RViz中显示的深度相机点云图像
- **LaTeX位置**: Section III-B.2 (Multi-Modal Feature Extraction - Visual Features)

#### 3.2 3D LiDAR点云图像
- **文件位置**: `artifacts/figures/rviz_3d_lidar.png`
- **说明**: RViz中显示的3D LiDAR点云，展示周围物体的点云分布
- **LaTeX位置**: Section III-B.3 (Multi-Modal Feature Extraction - LiDAR Features)

#### 3.3 YOLO分类图像
- **文件位置**: `artifacts/figures/rviz_yolo_detection.png`
- **说明**: RViz中显示的YOLO检测结果，包含边界框和分类标签
- **LaTeX位置**: Section III-B.2 (Multi-Modal Feature Extraction - Visual Features) 或 Section IV (Experiments)

## 如何生成这些图像

### 方法1：从运行中的系统截图

1. **Gazebo场景截图**:
   ```bash
   # 启动仿真
   ros2 launch sim/launch/g1_hospital_navigation.launch.py
   
   # 使用截图工具或Gazebo的截图功能
   # 保存为 artifacts/figures/gazebo_robot_overview.png
   # 保存为 artifacts/figures/gazebo_robot_closeup.png
   ```

2. **RViz图像截图**:
   ```bash
   # RViz会自动打开，使用截图工具保存：
   # - 深度相机图像视图
   # - 3D LiDAR点云视图  
   # - YOLO检测结果视图
   ```

### 方法2：使用ROS2工具录制和导出

```bash
# 录制ROS bag
ros2 bag record /g1/g1_rgbd_camera/points /g1_velodyne_points/out /g1/g1_rgbd_camera/image_raw

# 使用rviz2的回放功能可视化并截图
```

## 图像要求

1. **分辨率**: 至少 300 DPI，适合打印
2. **格式**: PNG 或 PDF（矢量图更佳）
3. **尺寸**: 
   - 单列图像: 宽度 ≤ 3.5 英寸 (8.89 cm)
   - 双列图像: 宽度 ≤ 7.0 英寸 (17.78 cm)
4. **标注**: 添加清晰的标签和箭头（如需要）
5. **质量**: 清晰、对比度良好、无压缩伪影

## LaTeX中的使用方法

图像将在LaTeX文档中使用以下格式：

```latex
\begin{figure}[!t]
\centering
\includegraphics[width=0.95\columnwidth]{gazebo_robot_overview}
\caption{G1 robot in hospital corridor environment. The robot is equipped with multiple sensors including 3D LiDAR, depth camera, and RGB camera for multi-modal perception.}
\label{fig:gazebo_overview}
\end{figure}
```

## 临时占位符

在图像准备好之前，LaTeX文档中使用占位符：

```latex
% TODO: Replace with actual screenshot
% \includegraphics[width=\columnwidth]{gazebo_robot_overview}
\fbox{\parbox{0.95\columnwidth}{\centering [Placeholder for Gazebo Robot Overview]}}
```

