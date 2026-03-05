# YOLO检测问题排查指南

## 问题：在RViz中看不到YOLO检测结果

### 已修复的问题 ✅

**问题**: 当3D LiDAR检测到物体时，代码会直接返回，导致YOLO检测永远不会执行。

**修复**: 代码已更新，现在YOLO检测会在LiDAR检测之后仍然执行，用于可视化。

### 可能的原因和解决方案

#### 1. YOLO模型未加载成功

**症状**: 日志中出现 `[YOLO] Failed to load model` 错误

**解决方案**:
```bash
# 安装ultralytics
pip install ultralytics

# 或者使用清华源
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple ultralytics
```

**验证**:
```bash
python3 -c "import ultralytics; print('OK')"
```

#### 2. 图像话题未接收

**症状**: 日志中没有 `[CAMERA] Received image` 信息

**检查**:
```bash
# 检查话题是否存在
ros2 topic list | grep image

# 检查话题是否在发布
ros2 topic hz /g1/g1_rgbd_camera/image_raw
```

**解决方案**:
- 确保Gazebo仿真正在运行
- 确保相机传感器已正确配置
- 检查话题名称是否正确：`/g1/g1_rgbd_camera/image_raw`

#### 3. YOLO检测被置信度阈值过滤

**症状**: 日志显示 `[YOLO] Total X detections, valid 0`

**解决方案**:
- 降低置信度阈值（已设置 `yolo_confidence_threshold:=0.05`）
- 检查日志中的检测信息，查看是否有低置信度检测被过滤

#### 4. RViz配置问题

**症状**: 话题在发布，但RViz中看不到

**检查清单**:
- [ ] RViz中已添加 `Image` 显示
- [ ] 订阅的话题是 `/g1/g1_rgbd_camera/image_raw`
- [ ] Fixed Frame 设置正确（通常是 `odom` 或 `base_link`）
- [ ] Image显示已启用（复选框已勾选）

**配置步骤**:
1. 在RViz中点击 `Add` → `By topic`
2. 选择 `/g1/g1_rgbd_camera/image_raw`
3. 类型选择 `Image`
4. 确保显示已启用

#### 5. 发布频率限制

**症状**: 偶尔能看到图像，但不稳定

**说明**: YOLO图像每0.1秒发布一次（10Hz），这是正常的。如果看不到，等待几秒钟。

#### 6. NumPy兼容性问题

**症状**: `cv_bridge` 相关错误

**解决方案**:
```bash
pip install 'numpy<2.0' 'opencv-python<4.9.0'
```

## 诊断步骤

### 步骤1: 运行诊断脚本

```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
./scripts/diagnose_yolo.sh
```

### 步骤2: 检查节点日志

运行节点时，查找以下日志信息：

**正常情况应该看到**:
```
[INFO] [CAMERA] Subscribed to RGB image topic: /g1/g1_rgbd_camera/image_raw
[INFO] YOLO visualization will be published to /g1/g1_rgbd_camera/image_raw (overwriting original)
[INFO] [YOLO] Loading YOLO model (first time)...
[INFO] [YOLO] Loaded default YOLOv8n model successfully
[INFO] [YOLO] Running detection on image shape=(480, 640, 3)
[INFO] [YOLO] Prediction completed, results count=1
[INFO] [YOLO] Found X detections: classes=[...], confidences=[...]
[INFO] [YOLO VIS] Published visualization image: shape=(480, 640, 3), detections=X, topic=/g1/g1_rgbd_camera/image_raw
```

**如果看到错误**:
- `[YOLO] Failed to load model`: 安装ultralytics
- `[YOLO] _decode_from_yolo called but _latest_image is None`: 图像话题未接收
- `[YOLO] Model marked as unavailable`: YOLO模型加载失败

### 步骤3: 手动检查话题

```bash
# 检查图像话题
ros2 topic echo /g1/g1_rgbd_camera/image_raw --once

# 检查话题频率
ros2 topic hz /g1/g1_rgbd_camera/image_raw
```

### 步骤4: 验证RViz配置

1. 打开RViz
2. 检查 `Displays` 面板
3. 确保有 `Image` 显示，订阅 `/g1/g1_rgbd_camera/image_raw`
4. 确保显示已启用

## 代码逻辑说明

### YOLO检测执行流程

1. **LiDAR检测** (优先)
   - 如果检测到物体，记录日志
   - **但不立即返回**，继续执行YOLO

2. **深度相机检测** (如果LiDAR未检测到)
   - 仅在LiDAR没有检测到时执行

3. **YOLO检测** (总是执行，用于可视化)
   - 无论LiDAR是否检测到，都会执行
   - 用于生成可视化图像并发布到ROS话题

4. **返回检测结果**
   - 优先返回LiDAR检测结果
   - 其次返回深度相机检测结果
   - YOLO检测仅用于可视化，不返回

### YOLO可视化发布

- **话题**: `/g1/g1_rgbd_camera/image_raw` (覆盖原始图像)
- **频率**: 10Hz (每0.1秒)
- **内容**: 带边界框和标签的RGB图像
- **格式**: BGR8 (OpenCV标准)

## 快速测试

### 测试1: 检查YOLO是否工作

```bash
# 在一个终端运行节点
source /opt/ros/humble/setup.bash
source install/setup.bash
ros2 run nsn_social_navigation hrl_control_node \
  --ros-args \
  -p predicate_model:=artifacts/rich_predicate_model_v2.pt \
  -p tom_model:=artifacts/tom_model.pt \
  -p yolo_confidence_threshold:=0.05 \
  -p log_level:=DEBUG
```

查看日志中是否有 `[YOLO]` 相关信息。

### 测试2: 检查话题发布

```bash
# 在另一个终端
source /opt/ros/humble/setup.bash
ros2 topic hz /g1/g1_rgbd_camera/image_raw
```

应该看到约10Hz的发布频率。

### 测试3: 在RViz中查看

1. 启动RViz
2. 添加 `Image` 显示
3. 订阅 `/g1/g1_rgbd_camera/image_raw`
4. 应该看到带YOLO标注的图像

## 如果仍然看不到

1. **检查日志级别**: 使用 `log_level:=DEBUG` 获取更多信息
2. **检查YOLO模型**: 确认ultralytics已正确安装
3. **检查图像接收**: 确认相机话题正在发布
4. **检查RViz配置**: 确认订阅的话题和显示类型正确
5. **等待几秒**: YOLO检测需要时间加载模型和处理图像

## 预期行为

- **首次运行**: YOLO模型需要下载（如果未缓存），可能需要10-30秒
- **后续运行**: YOLO模型从缓存加载，几乎立即可用
- **检测频率**: 每30个tick执行一次YOLO检测（约每1.5秒）
- **发布频率**: 每0.1秒发布一次可视化图像（10Hz）

## 联系支持

如果问题仍然存在，请提供：
1. 完整的节点日志（包含 `[YOLO]` 相关信息）
2. `ros2 topic list` 的输出
3. `ros2 topic hz /g1/g1_rgbd_camera/image_raw` 的输出
4. RViz的配置截图

