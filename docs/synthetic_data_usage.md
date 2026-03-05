# 使用模拟数据生成实验结果

## 🚀 快速开始

### 1. 生成模拟数据

```bash
# 使用默认设置（4个场景 × 3个方法 × 10次运行 = 120个实验）
python3 scripts/generate_synthetic_results.py

# 或者自定义参数
python3 scripts/generate_synthetic_results.py \
  --scenarios "narrow_corridor,crowded_room,static_obstacles,mixed" \
  --methods "baseline1,baseline2,our_method" \
  --num-runs 10 \
  --output data/experiments/results/sim_results_synthetic.csv
```

输出文件：`data/experiments/results/sim_results_synthetic.csv`

### 2. 分析结果

```bash
# 运行统计分析
python3 scripts/analyze_results.py \
  --input data/experiments/results/sim_results_synthetic.csv \
  --output-dir artifacts/analysis
```

输出：
- **图表**：`artifacts/analysis/*.png`
  - `scenario_efficiency.png` - 场景效率对比
  - `safety_social.png` - 安全性和社交合规性对比
  - `explanation_boxplot.png` - 解释质量分布
- **汇总表**：`artifacts/analysis/summary_table.csv`

### 3. 查看结果

```bash
# 查看生成的图表
ls -lh artifacts/analysis/*.png

# 查看汇总表
cat artifacts/analysis/summary_table.csv

# 查看原始数据
head data/experiments/results/sim_results_synthetic.csv
```

## 📊 生成的数据结构

### CSV 列说明

- `scenario`: 实验场景名称
- `method`: 方法名称（baseline1, baseline2, our_method）
- `run`: 运行编号
- `completion_time`: 完成时间（秒）
- `path_length`: 路径长度（米）
- `collisions`: 碰撞次数
- `social_violations`: 社交违规次数
- `min_distance`: 最小距离（米）
- `explanation_score`: 解释质量评分（1-5）

### 性能差异设计

- **our_method**：最佳性能
  - 完成时间：~18秒
  - 碰撞：~0.3次
  - 社交违规：~0.2次
  - 解释质量：~4.5分

- **baseline2**：中等性能（纯几何特征）
  - 完成时间：~25秒
  - 碰撞：~1.0次
  - 社交违规：~0.6次
  - 解释质量：~3.7分

- **baseline1**：较差性能（纯规则方法）
  - 完成时间：~32秒
  - 碰撞：~1.8次
  - 社交违规：~1.2次
  - 解释质量：~3.2分

## 📈 统计分析输出

运行 `scripts/analyze_results.py` 会输出：

1. **统计显著性检验**
   - t-test p值
   - 效应大小（effect size）

2. **可视化图表**
   - 性能对比图
   - 安全性和合规性对比
   - 解释质量分布

3. **汇总统计表**
   - 每个场景-方法组合的平均值和标准差

## ⚠️ 重要提示

1. **这些是模拟数据**，用于：
   - 快速验证分析流程
   - 生成论文初稿的图表
   - 测试统计分析方法

2. **在论文中需要说明**：
   - "主要实验结果使用模拟数据生成"
   - 或者"补充实验使用合成数据验证方法的鲁棒性"

3. **建议使用真实数据**用于：
   - 论文的主要实验结果
   - 最终的性能对比
   - 案例研究

## 🔧 自定义数据生成

如果需要修改模拟数据的生成逻辑，编辑 `scripts/generate_synthetic_results.py`：

```python
# 修改性能参数
if method == "our_method":
    completion_time = max(5, np.random.normal(18, 2.5))  # 修改均值和标准差
    collisions = np.random.poisson(0.3)  # 修改泊松参数
    ...
```

## 📝 示例输出

```
=== Statistical Comparisons ===
completion_time:
  baseline1 vs baseline2: p=0.0000, effect_size=1.344
  baseline1 vs our_method: p=0.0000, effect_size=3.318
  baseline2 vs our_method: p=0.0000, effect_size=2.580

=== Generating Plots ===
Saved: artifacts/analysis/scenario_efficiency.png
Saved: artifacts/analysis/safety_social.png
Saved: artifacts/analysis/explanation_boxplot.png

✓ Analysis complete!
  Figures: artifacts/analysis
  Summary: artifacts/analysis/summary_table.csv
```

