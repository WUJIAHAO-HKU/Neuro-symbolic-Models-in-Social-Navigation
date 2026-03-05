"""解析真实机器人日志并输出评估指标。"""
from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

import pandas as pd

from src.analysis.statistics import aggregate_results, ScenarioResult


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Process real-world log files")
    parser.add_argument("--logs", type=Path, default=Path("data/experiments/real_logs.jsonl"))
    parser.add_argument("--output", type=Path, default=Path("data/experiments/real_results.csv"))
    return parser.parse_args()


def load_logs(path: Path) -> list[dict]:
    entries: list[dict] = []
    if not path.exists():
        raise FileNotFoundError(path)
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entries.append(json.loads(line))
    return entries


def compute_metrics(entries: list[dict]) -> pd.DataFrame:
    records: list[ScenarioResult] = []
    for entry in entries:
        records.append(
            ScenarioResult(
                scenario=entry.get("scenario", "real_test"),
                method=entry.get("method", "nsn_tom"),
                completion_time=entry.get("completion_time", 0.0),
                path_length=entry.get("path_length", 0.0),
                collisions=entry.get("collisions", 0),
                min_distance=entry.get("min_distance", 1.0),
                social_violations=entry.get("social_violations", 0),
                explanation_score=entry.get("explanation_score", 4.0),
                episode=entry.get("episode", 0),
            )
        )
    df = pd.DataFrame([vars(r) for r in records])
    df.to_csv("data/experiments/real_results_detailed.csv", index=False)
    return df


def main() -> None:
    args = parse_args()
    entries = load_logs(args.logs)
    df = compute_metrics(entries)
    aggregate = aggregate_results((ScenarioResult(**row) for row in df.to_dict("records")))
    print("Summary:", aggregate)
    df.to_csv(args.output, index=False)
    print(f"Saved processed metrics to {args.output}")


if __name__ == "__main__":
    main()
