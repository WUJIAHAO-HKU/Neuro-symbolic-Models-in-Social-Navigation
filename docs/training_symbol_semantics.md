# 训练机器人理解符号语义：完整指南

## 1. 符号语义学习的核心挑战

根据项目文档，**符号接地（Symbol Grounding）** 是神经符号系统的核心挑战：如何将连续、低级的传感器数据映射到离散、高级的符号表示，并让机器人真正"理解"这些符号的**语义含义**。

当前实现（`SymbolGrounder`）已具备基础框架，但存在以下局限性：

### 1.1 当前实现的局限
- **特征维度简单**：仅使用距离、速度、相对角度（3维），缺少丰富的语义上下文
- **符号语义单一**：只定义了 `CloseTo`、`MovingFast` 两个基础谓词
- **标注方法简单**：基于固定阈值自动标注，缺乏人工语义验证
- **多模态缺失**：未整合视觉（RGB图像）和点云数据

### 1.2 符号语义理解的目标
- **可解释性**：机器人能解释"为什么认为行人A是 CloseTo 状态"
- **上下文感知**：理解符号在不同场景下的语义差异（如"医院走廊"vs"广场"）
- **关系推理**：理解符号之间的关系（如"CloseTo + MovingFast → 可能碰撞"）
- **泛化能力**：在新场景中正确理解符号语义

## 2. 改进的训练策略

### 2.1 多模态特征提取

当前 `build_feature_vector()` 只使用几何特征，应扩展为多模态特征：

```python
def build_rich_feature_vector(
    robot: AgentState,
    human: AgentState,
    rgb_image: Optional[np.ndarray] = None,  # 视觉上下文
    lidar_scan: Optional[np.ndarray] = None,  # 环境结构
    scene_context: Optional[Dict] = None  # 场景类型（医院/商场等）
) -> np.ndarray:
    """提取丰富的多模态特征用于符号语义学习"""
    features = []
    
    # 1. 几何特征（当前已有）
    distance = math.dist(robot.position, human.position)
    speed = math.hypot(human.velocity[0], human.velocity[1])
    rel_angle = math.atan2(
        human.position[1] - robot.position[1],
        human.position[0] - robot.position[0]
    )
    features.extend([distance, speed, rel_angle])
    
    # 2. 视觉特征（如果可用）
    if rgb_image is not None:
        # 使用预训练的视觉编码器（如 ResNet）提取特征
        # 聚焦于 human bounding box 区域
        visual_feat = extract_visual_features(rgb_image, human_bbox)
        features.extend(visual_feat[:16])  # 取前16维
    
    # 3. 环境结构特征（LiDAR）
    if lidar_scan is not None:
        # 计算周围障碍物密度、通行空间等
        free_space = compute_free_space(lidar_scan)
        obstacle_density = compute_obstacle_density(lidar_scan, human.position)
        features.extend([free_space, obstacle_density])
    
    # 4. 场景上下文特征
    if scene_context:
        scene_type = scene_context.get("type", "unknown")
        # 编码场景类型（医院=1, 商场=2, ...）
        scene_encoding = [1.0 if scene_type == "hospital" else 0.0,
                         1.0 if scene_type == "mall" else 0.0]
        features.extend(scene_encoding)
    
    return np.array(features, dtype=np.float32)
```

### 2.2 弱监督学习与半自动标注

当前使用阈值自动标注，应引入**人工验证与半监督学习**：

```python
class SemiSupervisedLabeler:
    """半监督标注：自动生成候选标签，人工验证语义边界案例"""
    
    def generate_candidate_labels(self, features, confidence_threshold=0.7):
        """自动生成高置信度标签"""
        # 对于距离很远的（>3m），自动标记为 "非CloseTo"
        # 对于距离很近的（<0.5m），自动标记为 "CloseTo"
        # 对于中间区域（0.5-3m），标记为"需要人工验证"
        
        candidates = []
        for feat in features:
            distance = feat[0]
            if distance > 3.0:
                candidates.append((feat, (0, 0), "auto"))  # 非CloseTo, 非MovingFast
            elif distance < 0.5:
                candidates.append((feat, (1, 1), "auto"))  # CloseTo, 可能MovingFast
            else:
                candidates.append((feat, None, "manual"))  # 需要人工验证
        return candidates
    
    def save_for_manual_review(self, ambiguous_samples, output_path):
        """保存模糊样本供人工标注"""
        # 保存为 JSON，包含传感器截图、特征值、建议标签
        with open(output_path, 'w') as f:
            json.dump(ambiguous_samples, f, indent=2)
```

### 2.3 符号语义网络学习

不仅学习单个符号，还要学习符号之间的**语义关系**：

```python
class SymbolSemanticNetwork(nn.Module):
    """符号语义网络：学习符号之间的关系"""
    
    def __init__(self, feature_dim, predicate_vocab_size):
        super().__init__()
        # 共享的特征提取器
        self.feature_extractor = nn.Sequential(
            nn.Linear(feature_dim, 64),
            nn.ReLU(),
            nn.Linear(64, 32)
        )
        
        # 多个谓词头（Multi-task learning）
        self.close_to_head = nn.Linear(32, 1)
        self.moving_fast_head = nn.Linear(32, 1)
        self.has_priority_head = nn.Linear(32, 1)  # 新增：优先级推理
        
        # 关系推理层：学习谓词之间的关系
        # 例如：CloseTo + MovingFast → 高碰撞风险
        self.relation_net = nn.Sequential(
            nn.Linear(3, 16),  # 3个谓词的组合
            nn.ReLU(),
            nn.Linear(16, 1)   # 输出：语义关系强度
        )
    
    def forward(self, features):
        # 提取共享特征
        shared_feat = self.feature_extractor(features)
        
        # 预测多个谓词
        close_prob = torch.sigmoid(self.close_to_head(shared_feat))
        fast_prob = torch.sigmoid(self.moving_fast_head(shared_feat))
        priority_prob = torch.sigmoid(self.has_priority_head(shared_feat))
        
        # 关系推理：组合谓词预测关系
        predicate_vector = torch.cat([close_prob, fast_prob, priority_prob], dim=1)
        relation_strength = torch.sigmoid(self.relation_net(predicate_vector))
        
        return {
            "predicates": (close_prob, fast_prob, priority_prob),
            "relations": relation_strength
        }
```

### 2.4 对比学习与语义表示

使用**对比学习**让机器人学习语义相似性：

```python
class ContrastiveSemanticLearner:
    """对比学习：让相似语义的样本在特征空间中靠近"""
    
    def contrastive_loss(self, anchor_feat, positive_feat, negative_feat, margin=1.0):
        """
        anchor_feat: 锚点特征（如：CloseTo 样本）
        positive_feat: 正样本（如：另一个 CloseTo 样本）
        negative_feat: 负样本（如：非 CloseTo 样本）
        """
        pos_distance = F.pairwise_distance(anchor_feat, positive_feat)
        neg_distance = F.pairwise_distance(anchor_feat, negative_feat)
        
        # 损失：正样本距离应该 < 负样本距离 - margin
        loss = torch.clamp(pos_distance - neg_distance + margin, min=0.0)
        return loss.mean()
```

### 2.5 持续学习与在线适应

支持**在线学习**，让机器人在运行时持续改进符号语义理解：

```python
class OnlineSemanticAdapter:
    """在线语义适配器：在运行时微调符号理解"""
    
    def __init__(self, base_model, learning_rate=1e-4):
        self.base_model = base_model
        self.optimizer = torch.optim.Adam(base_model.parameters(), lr=learning_rate)
        self.replay_buffer = []  # 存储最近的交互数据
        self.buffer_size = 1000
    
    def update_from_feedback(self, feature, predicted_label, human_feedback):
        """从人类反馈中学习（如：机器人认为 CloseTo，但人类说不对）"""
        self.replay_buffer.append({
            "feature": feature,
            "predicted": predicted_label,
            "correct": human_feedback
        })
        
        if len(self.replay_buffer) > self.buffer_size:
            self.replay_buffer.pop(0)
        
        # 定期微调（例如每10个新样本）
        if len(self.replay_buffer) % 10 == 0:
            self.fine_tune_from_buffer()
    
    def fine_tune_from_buffer(self):
        """从缓冲区数据中微调模型"""
        batch = random.sample(self.replay_buffer, min(32, len(self.replay_buffer)))
        # ... 执行梯度更新
```

## 3. 完整的训练流程

### 3.1 数据收集阶段

```bash
# 1. 收集原始传感器数据（多模态）
ros2 run nsn_social_navigation record_rich_predicate_data \
  --ros-args \
  -p output:=data/training/rich_predicate_dataset.npz \
  -p include_visual:=true \
  -p include_lidar:=true \
  -p scene_context:=hospital \
  -p max_samples:=10000

# 2. 生成候选标签（自动+半自动）
python3 -m nsn_social_navigation.tools.generate_candidate_labels \
  --dataset data/training/rich_predicate_dataset.npz \
  --output data/training/candidate_labels.json \
  --confidence_threshold 0.7

# 3. 人工验证模糊样本（可选，但强烈推荐）
python3 -m nsn_social_navigation.tools.manual_label_review \
  --candidates data/training/candidate_labels.json \
  --output data/training/verified_labels.json
```

### 3.2 模型训练阶段

```bash
# 1. 训练基础符号语义网络
python3 -m nsn_social_navigation.tools.train_symbol_semantics \
  --dataset data/training/rich_predicate_dataset.npz \
  --labels data/training/verified_labels.json \
  --model-type semantic_network \
  --epochs 50 \
  --output artifacts/symbol_semantic_model.pt

# 2. 训练对比学习表示（可选，用于提升泛化能力）
python3 -m nsn_social_navigation.tools.train_contrastive_representation \
  --dataset data/training/rich_predicate_dataset.npz \
  --base-model artifacts/symbol_semantic_model.pt \
  --output artifacts/contrastive_representation.pt

# 3. 场景特定微调（如果需要）
python3 -m nsn_social_navigation.tools.fine_tune_for_scene \
  --base-model artifacts/symbol_semantic_model.pt \
  --scene-data data/training/hospital_scene.npz \
  --output artifacts/hospital_specific_model.pt
```

### 3.3 评估与验证

```bash
# 1. 评估符号语义理解准确率
python3 -m nsn_social_navigation.tools.evaluate_symbol_semantics \
  --model artifacts/symbol_semantic_model.pt \
  --test-set data/testing/test_dataset.npz \
  --metrics accuracy,f1_score,confusion_matrix

# 2. 可解释性验证（检查模型是否能解释预测）
python3 -m nsn_social_navigation.tools.explain_symbol_predictions \
  --model artifacts/symbol_semantic_model.pt \
  --samples data/testing/explanation_samples.npz \
  --output artifacts/explanations.json

# 3. 跨场景泛化测试
python3 -m nsn_social_navigation.tools.test_generalization \
  --model artifacts/symbol_semantic_model.pt \
  --scenes hospital,mall,office \
  --output artifacts/generalization_report.json
```

## 4. 具体实现建议

### 4.1 扩展 SymbolGrounder

在 `nsn_social_navigation/grounding/symbol_grounder.py` 中添加：

```python
class RichSymbolGrounder(SymbolGrounder):
    """扩展的符号接地器：支持多模态特征和语义网络"""
    
    def __init__(self, *args, use_visual=True, use_lidar=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.use_visual = use_visual
        self.use_lidar = use_lidar
        
        if self.learnable:
            # 使用更复杂的语义网络
            feature_dim = 3  # 基础几何特征
            if use_visual:
                feature_dim += 16  # 视觉特征
            if use_lidar:
                feature_dim += 2   # LiDAR特征
            
            self._model = SymbolSemanticNetwork(feature_dim, predicate_vocab_size=3)
            self._optimizer = torch.optim.Adam(self._model.parameters(), lr=1e-3)
    
    def build_rich_feature_vector(
        self, robot, human, rgb_image=None, lidar_scan=None, scene_context=None
    ):
        """构建丰富的多模态特征向量"""
        # ... (实现如上所述)
```

### 4.2 创建训练脚本

创建 `nsn_social_navigation/tools/train_symbol_semantics.py`：

```python
"""训练符号语义理解模型"""
import torch
import torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader

class SymbolSemanticsDataset(Dataset):
    """符号语义数据集"""
    def __init__(self, features, labels, metadata=None):
        self.features = torch.tensor(features, dtype=torch.float32)
        self.labels = torch.tensor(labels, dtype=torch.float32)
        self.metadata = metadata or {}
    
    def __len__(self):
        return len(self.features)
    
    def __getitem__(self, idx):
        return {
            "features": self.features[idx],
            "labels": self.labels[idx],
            "metadata": {k: v[idx] for k, v in self.metadata.items()}
        }

def train_symbol_semantics(
    dataset_path,
    model_output_path,
    epochs=50,
    batch_size=64,
    learning_rate=1e-3
):
    """训练符号语义模型"""
    # 加载数据
    data = np.load(dataset_path)
    features = data["features"]
    labels = data["predicate_labels"]
    
    # 创建数据集和数据加载器
    dataset = SymbolSemanticsDataset(features, labels)
    dataloader = DataLoader(dataset, batch_size=batch_size, shuffle=True)
    
    # 初始化模型
    model = SymbolSemanticNetwork(feature_dim=features.shape[1], predicate_vocab_size=3)
    optimizer = torch.optim.Adam(model.parameters(), lr=learning_rate)
    criterion = nn.BCELoss()
    
    # 训练循环
    for epoch in range(epochs):
        epoch_loss = 0.0
        for batch in dataloader:
            feat = batch["features"]
            target = batch["labels"]
            
            # 前向传播
            output = model(feat)
            pred_probs = torch.cat(output["predicates"], dim=1)
            
            # 计算损失
            loss = criterion(pred_probs, target)
            
            # 反向传播
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            
            epoch_loss += loss.item()
        
        print(f"Epoch {epoch+1}/{epochs}, Loss: {epoch_loss/len(dataloader):.4f}")
    
    # 保存模型
    torch.save(model.state_dict(), model_output_path)
    print(f"Model saved to {model_output_path}")

if __name__ == "__main__":
    # ... argparse 和 main()
```

## 5. 关键要点总结

1. **多模态特征**：整合视觉、LiDAR、场景上下文，提供更丰富的语义信息
2. **半监督学习**：自动标注 + 人工验证，平衡效率与准确性
3. **符号关系学习**：不仅学习单个符号，还要学习符号之间的语义关系
4. **对比学习**：让语义相似的样本在特征空间中靠近
5. **持续学习**：支持在线微调，适应新场景
6. **可解释性**：模型应能解释"为什么认为某个符号成立"

## 6. 下一步行动

1. **实现多模态特征提取**：扩展 `build_feature_vector()` 支持 RGB 和 LiDAR
2. **创建训练脚本**：实现 `train_symbol_semantics.py` 和相关的数据集类
3. **收集多样化数据**：在医院场景中收集不同情况下的传感器数据
4. **人工标注验证集**：创建100-200个高质量标注样本用于验证
5. **评估与迭代**：训练模型，评估性能，根据结果调整架构

通过这些改进，机器人将能够更深入地理解符号的语义，不仅知道"CloseTo"是什么意思，还能理解"在什么情况下CloseTo更重要"、"CloseTo与其他符号如何相互作用"等高级语义概念。
