#!/bin/bash
# 创建一个Python脚本来批量标记修改
python3 << 'PYEOF'
import re

# 读取文件
with open('paper_latex_revision.tex', 'r', encoding='utf-8') as f:
    content = f.read()

# 定义需要标记的部分（正则表达式模式）
revisions = [
    # Related Work整个章节已部分标记
    # 标记Related Work的子章节
    (r'(\\subsection{Social Robot Navigation}\n\n\\subsubsection{Classical Methods}.*?\\subsubsection{Hybrid Approaches}.*?\n\n)', 
     r'\\revision{\1}', re.DOTALL),
    
    # 标记Table II
    (r'(\\begin{table\*}\[t\].*?\\label{tab:related_work_comparison}.*?\\end{table\*})',
     r'\\revision{\1}', re.DOTALL),
    
    # 标记Positioning章节  
    (r'(\\subsection{Positioning of Our Work}.*?)(\n\n\\section{Problem Formulation})',
     r'\\revision{\1}\2', re.DOTALL),
]

# 应用替换
for pattern, replacement, flags in revisions:
    content = re.sub(pattern, replacement, content, flags=flags)

# 保存
with open('paper_latex_revision_temp.tex', 'w', encoding='utf-8') as f:
    f.write(content)

print("Marked sections created in paper_latex_revision_temp.tex")
PYEOF
