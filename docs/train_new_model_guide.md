# 使用新特征维度（24维）重新训练模型指南

## 概述

新模型包含以下特征维度（共24维）：
- 3维：几何特征（距离、速度、相对角度）
- 8维：视觉特征（RGB统计、纹理、面积比）
- 4维：LiDAR特征（min/max/mean/free_ratio）
- **4维：LiDAR摘要特征（min_distance, mean_distance, close_density, max_speed）** ← 新增
- 5维：场景上下文（场景类型、人群密度、光照、紧急情况）

旧模型（20维）缺少 LiDAR 摘要特征，新模型（24维）包含这些特征，能够更准确地评估风险。

## 步骤 1: 重新收集训练数据

### 1.1 启动仿真环境

```bash
# 在第一个终端启动 Gazebo 仿真
ros2 launch sim/launch/g1_hospital_navigation.launch.py
```

### 1.2 收集数据（包含新的 LiDAR 摘要特征）

```bash
# 在第二个终端运行数据收集脚本
source install/setup.bash

ros2 run nsn_social_navigation record_predicate_data \
  --ros-args \
  -p output:=data/experiments/rich_predicate_dataset_v2.npz \
  -p max_samples:=2000 \
  -p include_visual:=True \
  -p include_lidar:=True \
  -p scene_type:=hospital \
  -p crowd_level:=0.7 \
  -p lighting:=normal
```

**重要提示**：
- 数据收集脚本已更新，会自动包含 LiDAR 摘要特征
- 建议收集至少 2000 个样本
- 可以在机器人移动时收集数据（使用键盘控制或自动导航）

### 1.3 验证数据维度

```bash
# 检查数据集是否包含正确的特征维度
python3 - <<'PY'
import numpy as np
data = np.load("data/experiments/rich_predicate_dataset_v2.npz")
print("数据集文件:", data.files)
print("rich_features 形状:", data["rich_features"].shape)
print("rich_labels 形状:", data["rich_labels"].shape)

# 检查特征维度（应该是 24）
if "rich_features" in data.files:
    feat_dim = data["rich_features"].shape[1]
    print(f"\n特征维度: {feat_dim}")
    if feat_dim == 24:
        print("✓ 特征维度正确（24维，包含 LiDAR 摘要）")
    elif feat_dim == 20:
        print("✗ 特征维度是旧版本（20维），需要重新收集数据")
    else:
        print(f"⚠ 特征维度异常: {feat_dim}")
PY
```

## 步骤 2: 训练新模型

### 2.1 使用训练脚本训练模型

```bash
source install/setup.bash

python3 -m nsn_social_navigation.tools.train_symbol_semantics \
  --dataset data/experiments/rich_predicate_dataset_v2.npz \
  --features-key rich_features \
  --labels-key rich_labels \
  --epochs 40 \
  --batch 128 \
  --lr 1e-3 \
  --output artifacts/rich_predicate_model_v2.pt \
  --use-gpu  # 如果有 GPU，添加此选项
```

### 2.2 训练参数说明

- `--dataset`: 数据集路径（使用新收集的数据）
- `--features-key`: 使用 `rich_features`（包含 LiDAR 摘要）
- `--labels-key`: 使用 `rich_labels`（包含 CloseTo, MovingFast, HighRisk）
- `--epochs`: 训练轮数（建议 40-60）
- `--batch`: 批次大小（建议 128）
- `--lr`: 学习率（建议 1e-3）
- `--output`: 输出模型路径
- `--use-gpu`: 如果系统有 GPU，添加此选项加速训练

### 2.3 验证训练结果

训练完成后，检查模型文件：

```bash
python3 - <<'PY'
import torch
model_path = "artifacts/rich_predicate_model_v2.pt"
state = torch.load(model_path, map_location="cpu")
if "backbone.0.weight" in state:
    input_dim = state["backbone.0.weight"].shape[1]
    print(f"模型输入维度: {input_dim}")
    if input_dim == 24:
        print("✓ 模型维度正确（24维）")
    else:
        print(f"✗ 模型维度异常: {input_dim}")
PY
```

## 步骤 3: 使用新模型

### 3.1 更新模型路径

使用新训练的模型运行 HRL 控制节点：

```bash
source install/setup.bash

ros2 run nsn_social_navigation hrl_control_node \
  --ros-args \
  -p predicate_model:=artifacts/rich_predicate_model_v2.pt \
  -p tom_model:=artifacts/tom_model.pt \
  -p action_log:=data/experiments/logs/nsn_tom/hospital/episode_log.csv \
  -p log_level:=INFO \
  -p yolo_confidence_threshold:=0.05
```

### 3.2 验证模型加载

运行后，检查日志中是否显示：

```
[INFO] Loaded RichSymbolGrounder model from artifacts/rich_predicate_model_v2.pt
```

**不应该**看到维度不匹配的警告。

## 步骤 4: 对比新旧模型性能

### 4.1 旧模型（20维，无 LiDAR 摘要）

- 特征：几何 + 视觉 + LiDAR + 场景上下文
- 风险评估：主要基于距离和速度的启发式规则
- 局限性：无法利用点云的最近距离信息

### 4.2 新模型（24维，包含 LiDAR 摘要）

- 特征：几何 + 视觉 + LiDAR + **LiDAR 摘要** + 场景上下文
- 风险评估：基于最近距离的精确计算（1m内=高风险，1-2m=中高风险等）
- 优势：
  - 更准确的距离感知
  - 更好的风险评估
  - 能够检测到更近的障碍物

## 故障排除

### 问题 1: 数据维度仍然是 20

**原因**：数据收集脚本可能使用了旧版本。

**解决**：
1. 确保已重新构建包：`colcon build --packages-select nsn_social_navigation`
2. 重新 source：`source install/setup.bash`
3. 重新收集数据

### 问题 2: 训练时维度不匹配

**原因**：数据集和模型期望的维度不一致。

**解决**：
1. 检查数据集维度（见步骤 1.3）
2. 确保使用 `--features-key rich_features`
3. 训练脚本会自动根据数据集维度创建模型

### 问题 3: 模型加载失败

**原因**：模型文件损坏或路径错误。

**解决**：
1. 检查模型文件是否存在
2. 验证模型维度（见步骤 2.3）
3. 如果维度是 20，系统会自动适配（但建议使用新模型）

## 总结

1. **重新收集数据**：使用更新后的数据收集脚本（包含 LiDAR 摘要）
2. **训练新模型**：使用 24 维特征训练模型
3. **使用新模型**：在 HRL 控制节点中使用新模型路径
4. **验证效果**：观察风险评估是否更准确，特别是近距离障碍物的检测

新模型能够更好地利用 3D LiDAR 点云信息，提供更准确的风险评估和导航决策。

