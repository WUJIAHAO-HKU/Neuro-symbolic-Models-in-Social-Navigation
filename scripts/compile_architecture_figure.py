#!/usr/bin/env python3
"""编译系统架构图为PNG格式"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

def compile_architecture_figure():
    """编译system_architecture.tex为PNG"""
    script_dir = Path(__file__).parent
    project_root = script_dir.parent
    docs_dir = project_root / "docs"
    artifacts_dir = project_root / "artifacts" / "analysis" / "publication"
    
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    
    # 切换到docs目录
    original_cwd = Path.cwd()
    os.chdir(docs_dir)
    
    try:
        # 编译PDF
        print("Compiling system_architecture.tex to PDF...")
        result = subprocess.run(
            ["pdflatex", "-interaction=nonstopmode", "system_architecture.tex"],
            capture_output=True,
            text=True
        )
        
        if result.returncode != 0:
            print("Error: Failed to compile system_architecture.tex")
            print(result.stdout)
            print(result.stderr)
            return False
        
        pdf_path = docs_dir / "system_architecture.pdf"
        if not pdf_path.exists():
            print("Error: PDF file not generated")
            return False
        
        print("✓ PDF generated successfully")
        
        # 转换为PNG
        png_path = artifacts_dir / "system_architecture.png"
        
        # 尝试使用ImageMagick
        try:
            print("Converting PDF to PNG using ImageMagick...")
            subprocess.run(
                ["convert", "-density", "300", str(pdf_path), "-quality", "100", str(png_path)],
                check=True,
                capture_output=True
            )
            print(f"✓ PNG generated: {png_path}")
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            pass
        
        # 尝试使用pdftoppm
        try:
            print("Converting PDF to PNG using pdftoppm...")
            temp_png = artifacts_dir / "system_architecture-1.png"
            subprocess.run(
                ["pdftoppm", "-png", "-r", "300", str(pdf_path), str(artifacts_dir / "system_architecture")],
                check=True,
                capture_output=True
            )
            if temp_png.exists():
                temp_png.rename(png_path)
                print(f"✓ PNG generated: {png_path}")
                return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            pass
        
        # 如果都失败了，提示用户手动转换
        print("\nWarning: Could not automatically convert PDF to PNG.")
        print(f"PDF file is available at: {pdf_path}")
        print("Please install ImageMagick (convert) or poppler-utils (pdftoppm)")
        print("Or manually convert the PDF to PNG using your preferred tool.")
        return False
        
    finally:
        os.chdir(original_cwd)

if __name__ == "__main__":
    success = compile_architecture_figure()
    sys.exit(0 if success else 1)

