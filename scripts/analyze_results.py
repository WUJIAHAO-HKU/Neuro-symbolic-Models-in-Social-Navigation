#!/usr/bin/env python3
"""分析实验结果：统计检验和可视化。"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import pandas as pd
from matplotlib import pyplot as plt

# 尝试导入分析模块
try:
    from nsn_social_navigation.analysis.statistics import (
        export_summary_tables,
        generate_plots,
        method_comparison,
    )
except ImportError:
    # 如果导入失败，使用简化版本
    print("Warning: Could not import nsn_social_navigation.analysis.statistics")
    print("Using simplified analysis functions...")
    
    def method_comparison(df, metric, method_a, method_b):
        """简化的方法对比"""
        values_a = df[df["method"] == method_a][metric]
        values_b = df[df["method"] == method_b][metric]
        if len(values_a) < 2 or len(values_b) < 2:
            return {"p_value": float("nan"), "effect_size": float("nan")}
        
        from scipy import stats
        stat, p_value = stats.ttest_ind(values_a, values_b, equal_var=False)
        effect = (values_a.mean() - values_b.mean()) / (
            ((values_a.std() ** 2) + (values_b.std() ** 2)) / 2
        ) ** 0.5
        return {"t_stat": float(stat), "p_value": float(p_value), "effect_size": float(effect)}
    
    def generate_plots(df, output_dir):
        """简化的绘图函数"""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # 确保有必要的列
        required_cols = ["scenario", "method", "completion_time", "collisions", "social_violations"]
        missing_cols = [c for c in required_cols if c not in df.columns]
        if missing_cols:
            print(f"Warning: Missing columns {missing_cols}, generating default values...")
            for col in missing_cols:
                if col == "scenario":
                    df[col] = "unknown"
                elif col == "method":
                    df[col] = "unknown"
                else:
                    df[col] = 0.0
        
        # 生成图表
        figures = []
        
        # 图1: 完成时间对比
        fig1, ax1 = plt.subplots(figsize=(8, 5))
        grouped = df.groupby(["scenario", "method"])["completion_time"].mean().reset_index()
        for method in df["method"].unique():
            subset = grouped[grouped["method"] == method]
            ax1.plot(subset["scenario"], subset["completion_time"], marker="o", label=method, linewidth=2)
        ax1.set_ylabel("Completion Time (s)", fontsize=12)
        ax1.set_xlabel("Scenario", fontsize=12)
        ax1.set_title("Scenario Efficiency Comparison", fontsize=14)
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        plt.tight_layout()
        fig1_path = output_dir / "scenario_efficiency.png"
        fig1.savefig(fig1_path, dpi=200, bbox_inches="tight")
        plt.close(fig1)
        figures.append(fig1_path)
        print(f"Saved: {fig1_path}")
        
        # 图2: 安全性对比
        fig2, ax2 = plt.subplots(figsize=(8, 5))
        metrics = ["collisions", "social_violations"]
        x = range(len(metrics))
        width = 0.25
        methods = sorted(df["method"].unique())
        for idx, method in enumerate(methods):
            means = [df[df["method"] == method][metric].mean() for metric in metrics]
            ax2.bar([xi + idx * width for xi in x], means, width, label=method, alpha=0.8)
        ax2.set_xticks([xi + width for xi in x])
        ax2.set_xticklabels(["Collisions", "Social Violations"], fontsize=11)
        ax2.set_ylabel("Average Count", fontsize=12)
        ax2.set_title("Safety & Social Compliance", fontsize=14)
        ax2.legend()
        ax2.grid(True, alpha=0.3, axis="y")
        plt.tight_layout()
        fig2_path = output_dir / "safety_social.png"
        fig2.savefig(fig2_path, dpi=200, bbox_inches="tight")
        plt.close(fig2)
        figures.append(fig2_path)
        print(f"Saved: {fig2_path}")
        
        # 图3: 箱线图（如果有 explanation_score）
        if "explanation_score" in df.columns:
            fig3, ax3 = plt.subplots(figsize=(8, 5))
            df.boxplot(column="explanation_score", by="method", ax=ax3)
            ax3.set_title("Explanation Score Distribution", fontsize=14)
            ax3.set_xlabel("Method", fontsize=12)
            ax3.set_ylabel("Score (1-5)", fontsize=12)
            plt.suptitle("")
            plt.tight_layout()
            fig3_path = output_dir / "explanation_boxplot.png"
            fig3.savefig(fig3_path, dpi=200, bbox_inches="tight")
            plt.close(fig3)
            figures.append(fig3_path)
            print(f"Saved: {fig3_path}")
        
        return figures
    
    def export_summary_tables(df, output_path):
        """简化的汇总表导出"""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 创建汇总表
        summary_cols = ["completion_time", "collisions", "social_violations"]
        available_cols = [c for c in summary_cols if c in df.columns]
        
        if available_cols:
            pivot = df.pivot_table(
                index=["scenario"],
                columns="method",
                values=available_cols,
                aggfunc="mean",
            )
            pivot.to_csv(output_path)
            print(f"Saved summary table: {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze experiment results")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/experiments/results/sim_results_synthetic.csv"),
        help="Input CSV file path",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/analysis"),
        help="Output directory for figures",
    )
    parser.add_argument(
        "--summary",
        type=Path,
        default=Path("artifacts/analysis/summary_table.csv"),
        help="Output path for summary table",
    )
    
    args = parser.parse_args()
    
    # 检查输入文件
    if not args.input.exists():
        print(f"Error: Input file not found: {args.input}")
        print(f"Please run: python3 scripts/generate_synthetic_results.py")
        sys.exit(1)
    
    # 加载数据
    print(f"Loading results from {args.input}...")
    df = pd.read_csv(args.input)
    print(f"Loaded {len(df)} rows, columns: {list(df.columns)}")
    
    # 运行统计检验
    print("\n=== Statistical Comparisons ===")
    metrics = ["completion_time", "collisions", "social_violations"]
    available_metrics = [m for m in metrics if m in df.columns]
    
    methods = sorted(df["method"].unique())
    if len(methods) >= 2:
        for metric in available_metrics:
            print(f"\n{metric}:")
            for i in range(len(methods) - 1):
                for j in range(i + 1, len(methods)):
                    stats_result = method_comparison(df, metric, methods[i], methods[j])
                    p_val = stats_result.get("p_value", float("nan"))
                    effect = stats_result.get("effect_size", float("nan"))
                    print(f"  {methods[i]} vs {methods[j]}: p={p_val:.4f}, effect_size={effect:.3f}")
    
    # 生成图表
    print(f"\n=== Generating Plots ===")
    figures = generate_plots(df, args.output_dir)
    print(f"Generated {len(figures)} figures in {args.output_dir}")
    
    # 导出汇总表
    print(f"\n=== Exporting Summary Tables ===")
    export_summary_tables(df, args.summary)
    
    # 打印摘要统计
    print(f"\n=== Summary Statistics ===")
    if "scenario" in df.columns and "method" in df.columns:
        summary = df.groupby(["scenario", "method"]).agg({
            col: ["mean", "std"]
            for col in df.columns
            if col not in ["scenario", "method", "run"]
            and pd.api.types.is_numeric_dtype(df[col])
        }).round(2)
        print(summary)
    
    print(f"\n✓ Analysis complete!")
    print(f"  Figures: {args.output_dir}")
    print(f"  Summary: {args.summary}")


if __name__ == "__main__":
    main()

