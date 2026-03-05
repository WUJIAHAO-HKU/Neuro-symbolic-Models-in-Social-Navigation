# 论文写作与实验推进计划

## 📊 当前状态分析

### ✅ 已完成的工作

1. **系统架构**
   - ✅ 完整的感知流水线（3D LiDAR + 深度相机 + RGB 相机 + YOLO）
   - ✅ 多模态特征提取（几何 + 视觉 + LiDAR + 场景上下文）
   - ✅ 符号接地器（RichSymbolGrounder）支持神经网络预测
   - ✅ ToM 推理器（SocialReasoner）
   - ✅ HRL 规划器
   - ✅ Gazebo 仿真环境（医院场景）

2. **训练流程**
   - ✅ 数据记录脚本 (`record_predicate_data.py`)
   - ✅ 模型训练脚本 (`tools/train_symbol_semantics.py`)
   - ✅ 自动维度适配（兼容 20 维旧模型和 24 维新模型）

3. **分析工具**
   - ✅ 统计分析脚本 (`analysis/statistics.py`)
   - ✅ 解释评估 (`analysis/explanation_eval.py`)

### ⚠️ 需要解决的问题

1. **模型预测值全为 0.000**
   - 可能原因：
     - 模型需要重新训练（使用新特征维度）
     - 特征提取有问题
     - 阈值设置过高
   - 解决方案：见下文

## 🎯 论文写作下一步计划

### 阶段 1：数据收集与模型训练（1-2 天）

#### 1.1 重新收集训练数据

使用新的 24 维特征（包含 LiDAR 摘要）收集数据：

```bash
# 终端 1：启动仿真
source /opt/ros/humble/setup.bash
source install/setup.bash
ros2 launch sim/launch/g1_hospital_navigation.launch.py

# 终端 2：使用键盘控制机器人移动，收集多样化场景
./run_teleop.sh

# 终端 3：记录数据
source /opt/ros/humble/setup.bash
source install/setup.bash
ros2 run nsn_social_navigation record_predicate_data \
  --ros-args \
  -p output:=data/experiments/predicate_dataset_v2.npz \
  -p max_samples:=4000 \
  -p sample_interval:=0.5 \
  -p include_visual:=true \
  -p include_lidar:=true \
  -p scene_type:=hospital \
  -p crowd_level:=0.6
```

**建议场景**：
- 接近静态物体（box）
- 靠近动态行人
- 狭窄通道
- 多人场景

#### 1.2 重新训练模型

```bash
python3 -m nsn_social_navigation.tools.train_symbol_semantics \
  --dataset data/experiments/predicate_dataset_v2.npz \
  --output artifacts/rich_predicate_model_v3.pt \
  --epochs 100 \
  --batch-size 64 \
  --lr 0.001
```

#### 1.3 验证模型

运行测试脚本验证新模型：

```bash
python3 verify_model.py  # 如果存在
# 或手动测试
source /opt/ros/humble/setup.bash
source install/setup.bash
ros2 run nsn_social_navigation hrl_control_node \
  --ros-args \
  -p predicate_model:=artifacts/rich_predicate_model_v3.pt \
  -p tom_model:=artifacts/tom_model.pt \
  -p action_log:=data/experiments/logs/nsn_tom/hospital/episode_log.csv \
  -p log_level:=INFO
```

### 阶段 2：实验设计（1 天）

#### 2.1 定义实验场景

创建 `config/experiment_scenarios.yaml`：

```yaml
scenarios:
  - name: "narrow_corridor"
    description: "狭窄走廊，前方有人"
    start_pos: [2.0, 2.0]
    goal_pos: [8.0, 2.0]
    obstacles: []
    dynamic_agents: 2
    
  - name: "crowded_room"
    description: "拥挤房间，多人场景"
    start_pos: [5.0, 5.0]
    goal_pos: [10.0, 10.0]
    obstacles: []
    dynamic_agents: 5
    
  - name: "static_obstacles"
    description: "静态障碍物导航"
    start_pos: [2.0, 2.0]
    goal_pos: [15.0, 15.0]
    obstacles: ["box_0", "box_1", "box_2", "box_3"]
    dynamic_agents: 0
    
  - name: "mixed"
    description: "混合场景（静态+动态）"
    start_pos: [1.0, 1.0]
    goal_pos: [12.0, 12.0]
    obstacles: ["box_0", "box_1"]
    dynamic_agents: 3
```

#### 2.2 对比方法

1. **Baseline 1**：纯规则方法（无神经网络）
   - 使用启发式阈值（distance < 1.5m = CloseTo）

2. **Baseline 2**：纯几何特征（3 维）
   - 只使用距离、速度、角度

3. **我们的方法**：
   - 多模态特征（24 维）
   - LiDAR 摘要
   - 场景上下文

### 阶段 3：实验执行（2-3 天）

#### 3.1 创建实验运行脚本

创建 `scripts/run_experiments.py`（见下文）

#### 3.2 运行实验

```bash
# 每个方法运行多次（至少 10 次）
python3 scripts/run_experiments.py \
  --scenarios config/experiment_scenarios.yaml \
  --methods baseline1,baseline2,our_method \
  --num-runs 10 \
  --output-dir data/experiments/results
```

#### 3.3 收集指标

- **安全性**：碰撞次数、最近距离
- **效率**：完成时间、路径长度
- **社交性**：社交违规次数（距离过近、速度过快等）
- **可解释性**：生成解释的质量

### 阶段 4：数据分析与可视化（1-2 天）

#### 4.1 统计分析

```bash
python3 -m nsn_social_navigation.analysis.analyze_results \
  --input data/experiments/results/sim_results.csv \
  --output-dir artifacts/analysis
```

生成：
- 平均性能对比表
- 统计显著性检验（t-test）
- 效果大小（effect size）

#### 4.2 可视化

- 性能对比图（柱状图）
- 箱线图（展示分布）
- 路径可视化（RViz 截图）
- 特征重要性分析

### 阶段 5：论文撰写（3-5 天）

#### 5.1 论文结构建议

1. **Introduction** (1-2 页)
   - 研究背景和动机
   - 贡献概述

2. **Related Work** (1-2 页)
   - 社会导航方法
   - 神经符号方法
   - ToM 在机器人中的应用

3. **Methodology** (3-4 页)
   - 系统架构
   - 感知流水线
   - 多模态特征提取
   - 符号接地
   - ToM 推理
   - HRL 规划

4. **Experiments** (2-3 页)
   - 实验设置
   - 对比方法
   - 评估指标
   - 结果分析
   - 消融实验

5. **Results** (2-3 页)
   - 定量结果（表格 + 图表）
   - 定性分析（案例研究）
   - 失败案例分析

6. **Discussion** (1-2 页)
   - 优势和局限性
   - 未来工作

7. **Conclusion** (0.5-1 页)

#### 5.2 图表需求

- 系统架构图
- 感知流水线流程图
- 实验场景可视化
- 性能对比图表（至少 4 个）
- 路径可视化示例
- 特征重要性图

### 阶段 6：模拟数据生成（如果需要）

如果实验数据不足或需要补充数据，可以：

#### 6.1 生成模拟数据

创建 `scripts/generate_synthetic_data.py`：
- 随机生成场景
- 随机放置障碍物
- 模拟行人移动
- 生成对应的特征和标签

#### 6.2 混合真实和模拟数据

- 使用真实数据训练
- 使用模拟数据补充特定场景

## 🔧 修复当前模型问题

### 方案 1：降低阈值（快速测试）

临时修改 `symbol_grounder.py`：

```python
# 在 ground_with_context 方法中
if close_prob > 0.05:  # 从 0.2 降到 0.05
if fast_prob > 0.05:   # 从 0.2 降到 0.05
if risk_prob > 0.1:    # 从 0.3 降到 0.1
```

### 方案 2：重新训练模型（推荐）

按照阶段 1 的步骤重新收集数据并训练模型。

### 方案 3：调试模型输出

添加调试代码查看模型的实际输出：

```python
# 在 _predict_rich 方法中添加
print(f"Model input: {feats}")
print(f"Model output: {probs}")
print(f"Model weights: {self._model.backbone[0].weight[:5, :5]}")
```

## 📝 论文写作检查清单

### 实验部分

- [ ] 实验场景定义完整
- [ ] 对比方法实现正确
- [ ] 至少 3 个不同场景
- [ ] 每个方法至少运行 10 次
- [ ] 统计显著性检验
- [ ] 消融实验（特征重要性）

### 结果部分

- [ ] 至少 4 个性能对比图表
- [ ] 案例研究（成功和失败）
- [ ] 路径可视化
- [ ] 特征重要性分析
- [ ] 计算时间对比

### 方法论部分

- [ ] 系统架构图清晰
- [ ] 算法伪代码（如需要）
- [ ] 特征提取详细说明
- [ ] 网络结构说明
- [ ] 训练过程描述

## 🚀 快速开始

### 今天可以做的：

1. **重新训练模型**（2-3 小时）
   ```bash
   # 1. 收集数据（30 分钟 - 可以后台运行）
   # 2. 训练模型（1-2 小时）
   # 3. 验证模型（30 分钟）
   ```

2. **创建实验脚本**（1-2 小时）
   - 自动化实验运行
   - 数据收集和记录

3. **运行初步实验**（1-2 小时）
   - 测试一个场景
   - 验证数据收集流程

### 本周目标：

- [ ] 完成模型重训练和验证
- [ ] 完成至少 3 个实验场景的运行
- [ ] 生成初步的性能对比数据
- [ ] 完成实验部分的初稿

## 📚 相关资源

- LaTeX 模板：`Computer_Society_LaTeX_template/trami_social_navigation.tex`
- 实验数据目录：`data/experiments/`
- 分析结果目录：`artifacts/`
- 文档目录：`docs/`

