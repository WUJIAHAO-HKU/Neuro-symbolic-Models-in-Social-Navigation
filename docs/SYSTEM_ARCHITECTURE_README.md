# 系统架构图说明

本目录包含使用 LaTeX 和 TikZ 绘制的 NSN-TOM 系统架构示意图。

## 文件说明

### 1. `system_architecture.tex`
**单图版本 - 完整系统架构**

包含完整的系统流程，从传感器输入到最终动作输出，包括：
- 传感器层：3D LiDAR, Depth Camera, RGB Camera, IMU
- 特征提取层：Geometric, Visual, LiDAR, Context Features
- 特征融合：24维特征向量
- 符号接地：神经网络预测谓词（CloseTo, MovingFast, HighRisk）
- ToM推理：意图预测、目标推断、心理状态建模
- HRL规划：Navigate, Buffer, Support, Hold 动作
- 训练模块：谓词训练、规则学习、符号语义学习

**使用方法：**
```bash
pdflatex system_architecture.tex
```

### 2. `system_architecture_detailed.tex`
**详细版本 - 包含数学公式和训练反馈**

在基础版本上增加了：
- 特征提取的数学表示（$d, v, \theta$, $\mu, \sigma$等）
- 神经网络架构（MLP: $24 \to 64 \to 64 \to 3$）
- 训练损失函数（$\mathcal{L}_{BCE}$, $\mathcal{L}_{rule}$, $\mathcal{L}_{sem}$）
- 训练数据流和反馈循环

**使用方法：**
```bash
pdflatex system_architecture_detailed.tex
```

### 3. `system_architecture_subfigures.tex`
**多子图版本 - 独立子图**

包含4个独立的子图：
- (a) 系统架构：整体数据流
- (b) 训练流程：从数据到模型训练
- (c) 符号语义：从特征到符号的映射
- (d) ToM推理：从谓词到心理状态的推理

**使用方法：**
```bash
pdflatex system_architecture_subfigures.tex
```

### 4. `system_architecture_complete.tex`
**论文版本 - 包含完整figure环境**

适合直接插入论文的版本，包含：
- `figure` 环境
- `subfigure` 环境（4个子图）
- 完整的标题和标签
- 适合期刊论文的格式

**使用方法：**
```bash
pdflatex system_architecture_complete.tex
```

## 编译要求

需要安装 LaTeX 发行版：
```bash
# Ubuntu/Debian
sudo apt install texlive-latex-base texlive-latex-extra texlive-fonts-recommended

# 或者完整安装
sudo apt install texlive-full
```

## 在论文中使用

### 方法1：直接包含
```latex
\input{system_architecture_complete.tex}
```

### 方法2：作为独立图片
```latex
\begin{figure}[htbp]
\centering
\input{system_architecture.tex}
\caption{NSN-TOM System Architecture}
\label{fig:system_arch}
\end{figure}
```

### 方法3：使用子图
```latex
\begin{figure}[htbp]
\centering
\begin{subfigure}[b]{0.48\textwidth}
\centering
\input{system_architecture_subfigures.tex}
\caption{System Overview}
\end{subfigure}
...
\end{figure}
```

## 自定义修改

### 修改颜色
在文件开头修改颜色定义：
```latex
\definecolor{sensorblue}{RGB}{100,149,237}
\definecolor{featuregreen}{RGB}{144,238,144}
% ... 等等
```

### 修改节点样式
修改节点样式定义：
```latex
sensor/.style={rectangle, rounded corners=3pt, draw=black, fill=sensorblue!30, 
               text width=2.5cm, text centered, minimum height=1cm, font=\small}
```

### 调整布局
修改节点位置坐标：
```latex
\node[sensor] (lidar) at (0,0) {3D LiDAR};
```

## 推荐使用

- **论文主图**：使用 `system_architecture_complete.tex`
- **演示文稿**：使用 `system_architecture_detailed.tex`
- **单独展示**：使用 `system_architecture.tex`

## 注意事项

1. 确保安装了所有必需的 LaTeX 包
2. 如果中文显示有问题，可能需要安装中文字体包
3. 编译可能需要多次运行以正确生成交叉引用
4. 图片大小可以通过 `scale` 参数调整

