"""评估解释质量：读取问卷/专家打分并输出统计。"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate explanation quality from surveys")
    parser.add_argument("--responses", type=Path, default=Path("data/experiments/explanation_surveys.csv"))
    parser.add_argument("--output", type=Path, default=Path("artifacts/explanation_eval.txt"))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.responses.exists():
        raise FileNotFoundError(f"Survey file {args.responses} not found.")

    df = pd.read_csv(args.responses)
    required_cols = {"method", "clarity", "trust", "usefulness"}
    if not required_cols.issubset(df.columns):
        raise ValueError(f"Survey file must contain {required_cols}")

    summary = df.groupby("method")[["clarity", "trust", "usefulness"]].agg(["mean", "std", "count"])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as fh:
        fh.write("Explanation Quality Evaluation\n")
        fh.write(summary.to_string())
    print(summary)
    print(f"Saved summary to {args.output}")


if __name__ == "__main__":
    main()

