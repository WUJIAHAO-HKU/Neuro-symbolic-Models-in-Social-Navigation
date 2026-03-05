#!/usr/bin/env python3
"""自动化运行实验并收集结果数据。"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import yaml


def run_experiment(
    scenario: Dict[str, Any],
    method: str,
    run_id: int,
    output_dir: Path,
    predicate_model: str = "",
    tom_model: str = "",
    log_level: str = "INFO",
) -> Dict[str, Any]:
    """运行单个实验并收集结果。"""
    print(f"Running experiment: {scenario['name']}, method={method}, run={run_id}")
    
    # 创建输出目录
    experiment_dir = output_dir / scenario["name"] / method / f"run_{run_id}"
    experiment_dir.mkdir(parents=True, exist_ok=True)
    
    # 构建日志路径
    log_path = experiment_dir / "episode_log.csv"
    
    # 构建命令
    cmd = [
        "ros2",
        "run",
        "nsn_social_navigation",
        "hrl_control_node",
        "--ros-args",
        "-p",
        f"predicate_model:={predicate_model}",
        "-p",
        f"tom_model:={tom_model}",
        "-p",
        f"action_log:={log_path}",
        "-p",
        f"log_level:={log_level}",
    ]
    
    # 如果使用 baseline（无模型），不使用 predicate_model
    if method == "baseline1":
        cmd = [c for c in cmd if not c.startswith("predicate_model:")]
    
    # 运行实验（这里简化，实际应该控制仿真环境）
    print(f"Command: {' '.join(cmd)}")
    print(f"Note: This script assumes simulation and control are running separately.")
    print(f"Please run the simulation and control nodes manually, then press Enter...")
    input()
    
    # 读取结果
    results = {}
    if log_path.exists():
        try:
            df = pd.read_csv(log_path)
            results = {
                "scenario": scenario["name"],
                "method": method,
                "run_id": run_id,
                "completion_time": df["timestamp"].max() - df["timestamp"].min() if len(df) > 0 else 0.0,
                "num_actions": len(df),
                "log_path": str(log_path),
            }
        except Exception as e:
            print(f"Error reading log file: {e}")
            results = {
                "scenario": scenario["name"],
                "method": method,
                "run_id": run_id,
                "error": str(e),
            }
    else:
        results = {
            "scenario": scenario["name"],
            "method": method,
            "run_id": run_id,
            "error": "Log file not found",
        }
    
    return results


def load_scenarios(scenarios_file: Path) -> List[Dict[str, Any]]:
    """加载实验场景配置。"""
    with open(scenarios_file, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data.get("scenarios", [])


def main() -> None:
    parser = argparse.ArgumentParser(description="Run experiments and collect results")
    parser.add_argument(
        "--scenarios",
        type=Path,
        default=Path("config/experiment_scenarios.yaml"),
        help="Path to scenarios YAML file",
    )
    parser.add_argument(
        "--methods",
        type=str,
        default="baseline1,baseline2,our_method",
        help="Comma-separated list of methods to test",
    )
    parser.add_argument(
        "--num-runs",
        type=int,
        default=10,
        help="Number of runs per scenario-method combination",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/experiments/results"),
        help="Output directory for results",
    )
    parser.add_argument(
        "--predicate-model",
        type=str,
        default="artifacts/rich_predicate_model_v3.pt",
        help="Path to predicate model",
    )
    parser.add_argument(
        "--tom-model",
        type=str,
        default="artifacts/tom_model.pt",
        help="Path to ToM model",
    )
    parser.add_argument(
        "--log-level",
        type=str,
        default="INFO",
        help="Log level",
    )
    
    args = parser.parse_args()
    
    # 加载场景
    scenarios = load_scenarios(args.scenarios)
    methods = [m.strip() for m in args.methods.split(",")]
    
    print(f"Loaded {len(scenarios)} scenarios")
    print(f"Testing {len(methods)} methods")
    print(f"Running {args.num_runs} runs per scenario-method combination")
    print(f"Total experiments: {len(scenarios) * len(methods) * args.num_runs}")
    
    # 运行实验
    all_results: List[Dict[str, Any]] = []
    
    for scenario in scenarios:
        for method in methods:
            for run_id in range(1, args.num_runs + 1):
                results = run_experiment(
                    scenario=scenario,
                    method=method,
                    run_id=run_id,
                    output_dir=args.output_dir,
                    predicate_model=args.predicate_model if method != "baseline1" else "",
                    tom_model=args.tom_model if method != "baseline1" else "",
                    log_level=args.log_level,
                )
                all_results.append(results)
                
                # 保存中间结果
                results_df = pd.DataFrame(all_results)
                results_csv = args.output_dir / "sim_results.csv"
                results_csv.parent.mkdir(parents=True, exist_ok=True)
                results_df.to_csv(results_csv, index=False)
                
                print(f"Saved intermediate results to {results_csv}")
    
    # 保存最终结果
    results_df = pd.DataFrame(all_results)
    results_csv = args.output_dir / "sim_results.csv"
    results_df.to_csv(results_csv, index=False)
    
    print(f"\nAll experiments completed!")
    print(f"Results saved to {results_csv}")
    print(f"Total experiments: {len(all_results)}")


if __name__ == "__main__":
    main()

