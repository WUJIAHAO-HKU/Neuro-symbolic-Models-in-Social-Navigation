"""批量读取 Gazebo/ROS 的真实任务日志并汇总为结果文件。"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Dict, Iterable, List

import pandas as pd
import yaml

try:
    from src.analysis.statistics import ScenarioResult, aggregate_results  # type: ignore[import]
except ImportError:  # pragma: no cover
    from nsn_social_navigation.analysis.statistics import ScenarioResult, aggregate_results  # type: ignore[import]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Aggregate real navigation logs into sim_results.csv")
    parser.add_argument("--scenarios", type=Path, default=Path("config/experiment_scenarios.yaml"))
    parser.add_argument("--log-dir", type=Path, default=Path("data/experiments/logs"))
    parser.add_argument("--output", type=Path, default=Path("data/experiments/sim_results.csv"))
    return parser.parse_args()


def load_scenarios(path: Path) -> Dict[str, dict]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {item["name"]: item for item in data.get("scenarios", [])}


def load_episode_log(log_path: Path) -> dict:
    """日志格式约定：JSON 文件包含各项指标。"""
    if log_path.suffix == ".json":
        return json.loads(log_path.read_text(encoding="utf-8"))
    if log_path.suffix == ".csv":
        df = pd.read_csv(log_path)
        return df.iloc[-1].to_dict()
    raise ValueError(f"Unsupported log format: {log_path}")


def collect_logs(log_dir: Path) -> Iterable[dict]:
    for method_dir in log_dir.iterdir():
        if not method_dir.is_dir():
            continue
        method = method_dir.name
        for scenario_dir in method_dir.iterdir():
            if not scenario_dir.is_dir():
                continue
            scenario = scenario_dir.name
            for episode_log in scenario_dir.glob("episode_*.json"):
                data = load_episode_log(episode_log)
                yield {
                    "scenario": scenario,
        "method": method,
                    "episode": data.get("episode", int(episode_log.stem.split("_")[-1])),
                    "completion_time": float(data.get("completion_time", 0.0)),
                    "path_length": float(data.get("path_length", 0.0)),
                    "collisions": int(data.get("collisions", 0)),
                    "min_distance": float(data.get("min_distance", 0.0)),
                    "social_violations": int(data.get("social_violations", 0)),
                    "explanation_score": float(data.get("explanation_score", 0.0)),
    }


def write_results(path: Path, rows: List[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "scenario",
                "method",
                "episode",
                "completion_time",
                "path_length",
                "collisions",
                "min_distance",
                "social_violations",
                "explanation_score",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    args = parse_args()
    scenarios = load_scenarios(args.scenarios)
    rows = list(collect_logs(args.log_dir))
    if not rows:
        raise RuntimeError(f"No logs found under {args.log_dir}; run HRL control node to generate trajectories.")
    write_results(args.output, rows)

    for scenario_name in scenarios:
        subset = [ScenarioResult(**row) for row in rows if row["scenario"] == scenario_name]
        if subset:
            summary = aggregate_results(subset)
            print(f"[{scenario_name}] completion={summary['completion_time_mean']:.2f}s ± {summary['completion_time_std']:.2f}")


if __name__ == "__main__":
    main()
