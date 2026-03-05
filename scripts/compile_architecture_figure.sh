#!/bin/bash
# 编译系统架构图为PDF，然后转换为PNG

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
DOCS_DIR="$PROJECT_ROOT/docs"
ARTIFACTS_DIR="$PROJECT_ROOT/artifacts/analysis/publication"

cd "$DOCS_DIR"

# 编译TikZ standalone文件为PDF
echo "Compiling system_architecture.tex to PDF..."
pdflatex -interaction=nonstopmode -output-directory="$DOCS_DIR" system_architecture.tex

# 检查PDF是否生成
if [ ! -f "system_architecture.pdf" ]; then
    echo "Error: Failed to compile system_architecture.tex"
    exit 1
fi

# 转换为PNG（需要安装ImageMagick或使用pdftoppm）
if command -v convert &> /dev/null; then
    echo "Converting PDF to PNG using ImageMagick..."
    convert -density 300 system_architecture.pdf -quality 100 "$ARTIFACTS_DIR/system_architecture.png"
elif command -v pdftoppm &> /dev/null; then
    echo "Converting PDF to PNG using pdftoppm..."
    pdftoppm -png -r 300 system_architecture.pdf "$ARTIFACTS_DIR/system_architecture"
    mv "$ARTIFACTS_DIR/system_architecture-1.png" "$ARTIFACTS_DIR/system_architecture.png"
else
    echo "Warning: Neither ImageMagick nor pdftoppm found. PDF generated but not converted to PNG."
    echo "You can manually convert system_architecture.pdf to PNG or install ImageMagick/pdftoppm."
fi

echo "✓ System architecture figure compiled successfully!"
echo "  PDF: $DOCS_DIR/system_architecture.pdf"
if [ -f "$ARTIFACTS_DIR/system_architecture.png" ]; then
    echo "  PNG: $ARTIFACTS_DIR/system_architecture.png"
fi

