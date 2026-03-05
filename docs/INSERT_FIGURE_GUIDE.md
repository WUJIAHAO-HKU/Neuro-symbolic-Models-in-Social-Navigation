# 如何插入系统架构图到论文中

## 步骤1：编译系统架构图

### 方法1：使用Python脚本（推荐）

```bash
cd "/home/wujiahao/Neuro-symbolic Models in Social Navigation"
python3 scripts/compile_architecture_figure.py
```

### 方法2：使用Bash脚本

```bash
cd "/home/wujiahao/Neuro-symbolic Models in Social Navigation"
bash scripts/compile_architecture_figure.sh
```

### 方法3：手动编译

```bash
cd docs
pdflatex system_architecture.tex
# 然后使用ImageMagick或pdftoppm转换为PNG
convert -density 300 system_architecture.pdf -quality 100 ../artifacts/analysis/publication/system_architecture.png
```

## 步骤2：验证图片已生成

检查以下文件是否存在：
- `docs/system_architecture.pdf`
- `artifacts/analysis/publication/system_architecture.png`

## 步骤3：编译论文

图片已经插入到论文的 `System Architecture` 部分（Section III, Subsection 3.1）。编译论文：

```bash
cd docs
pdflatex paper_latex.tex
bibtex paper_latex  # 如果需要参考文献
pdflatex paper_latex.tex
pdflatex paper_latex.tex  # 第二次编译以解决交叉引用
```

## 论文中的位置

系统架构图已经插入到：
- **位置**: Section III (Methodology), Subsection 3.1 (System Architecture)
- **引用**: `Figure~\ref{fig:system_architecture}`
- **图片路径**: `artifacts/analysis/publication/system_architecture.png`

## 逻辑分析内容

论文中已经包含了详细的架构分析，包括：

1. **Hierarchical Abstraction**: 从传感器数据到动作的层次化抽象
2. **Multi-Modal Fusion**: 多模态特征融合
3. **Neuro-Symbolic Integration**: 神经符号集成
4. **Theory of Mind Reasoning**: 心理理论推理
5. **Hierarchical Action Selection**: 分层动作选择
6. **Continuous Learning**: 持续学习机制

## 图片说明

图片使用 `figure*` 环境（跨两列），包含：
- 完整的系统架构流程图
- 从左到右的数据流
- 训练反馈循环（虚线箭头）
- 颜色编码的模块分组

## 故障排除

### 问题1：pdflatex未找到
```bash
sudo apt install texlive-latex-base texlive-latex-extra
```

### 问题2：图片转换工具未找到
```bash
# ImageMagick
sudo apt install imagemagick

# 或 poppler-utils
sudo apt install poppler-utils
```

### 问题3：图片路径错误
确保 `paper_latex.tex` 中的图片路径设置正确：
```latex
\graphicspath{{../artifacts/analysis/publication/}{../Computer_Society_LaTeX_template/}}
```

### 问题4：编译错误
如果遇到编译错误，检查：
1. 所有必需的LaTeX包是否已安装
2. TikZ库是否正确加载
3. 图片文件是否存在

## 自定义修改

如果需要修改架构图：
1. 编辑 `docs/system_architecture.tex`
2. 重新编译生成PNG
3. 论文会自动使用新的图片

## 验证

编译完成后，检查：
- PDF中图片是否正确显示
- 图片清晰度是否足够（300 DPI）
- 所有模块和箭头是否可见
- 颜色编码是否正确

