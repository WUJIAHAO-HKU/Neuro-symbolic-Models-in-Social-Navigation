"""读取仿真与真实结果，执行统计检验并绘图。"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from src.analysis.statistics import export_summary_tables, generate_plots, method_comparison


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analyze experiment results")
    parser.add_argument("--sim", type=Path, default=Path("data/experiments/sim_results_sample.csv"))
    parser.add_argument("--real", type=Path, default=Path("data/experiments/real_results.csv"))
    parser.add_argument("--figures", type=Path, default=Path("artifacts/figures"))
    parser.add_argument("--summary", type=Path, default=Path("artifacts/summary_tables/sim_summary.csv"))
    return parser.parse_args()


def load_data(sim_path: Path, real_path: Path) -> pd.DataFrame:
    dfs = []
    if sim_path.exists():
        dfs.append(pd.read_csv(sim_path))
    if real_path.exists():
        dfs.append(pd.read_csv(real_path))
    if not dfs:
        raise FileNotFoundError("No result files provided")
    df = pd.concat(dfs, ignore_index=True)
    return df


def run_stats(df: pd.DataFrame) -> None:
    metrics = ["completion_time", "collisions", "social_violations", "explanation_score"]
    comparisons = [("nsn_tom", "deep_rl"), ("nsn_tom", "symbolic_planner")]
    for metric in metrics:
        for a, b in comparisons:
            stats_result = method_comparison(df, metric, a, b)
            print(f"{metric} {a} vs {b}: {stats_result}")


def main() -> None:
    args = parse_args()
    df = load_data(args.sim, args.real)
    run_stats(df)
    generate_plots(df, args.figures)
    export_summary_tables(df, args.summary)
    print(f"Figures saved to {args.figures}, summary to {args.summary}")


if __name__ == "__main__":
    main()
