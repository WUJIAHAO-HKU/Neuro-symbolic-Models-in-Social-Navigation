"""实验结果统计与可视化工具函数。"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, Iterable, List

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats


@dataclass
class ScenarioResult:
    scenario: str
    method: str
    completion_time: float
    path_length: float
    collisions: int
    min_distance: float
    social_violations: int
    explanation_score: float
    episode: int = 0


def aggregate_results(rows: Iterable[ScenarioResult]) -> Dict[str, float]:
    df = pd.DataFrame([asdict(row) for row in rows])
    summary: Dict[str, float] = {}
    for metric in ["completion_time", "path_length", "collisions", "min_distance", "social_violations", "explanation_score"]:
        summary[f"{metric}_mean"] = float(df[metric].mean())
        summary[f"{metric}_std"] = float(df[metric].std(ddof=1) if len(df) > 1 else 0.0)
    return summary


def load_results(csv_path: str | Path) -> pd.DataFrame:
    """加载 run_sim_suite.py 生成的真实结果。"""
    return pd.read_csv(csv_path)


def method_comparison(df: pd.DataFrame, metric: str, method_a: str, method_b: str) -> Dict[str, float]:
    values_a = df[df["method"] == method_a][metric]
    values_b = df[df["method"] == method_b][metric]
    if len(values_a) < 2 or len(values_b) < 2:
        return {"p_value": np.nan, "effect_size": np.nan}
    stat, p_value = stats.ttest_ind(values_a, values_b, equal_var=False)
    effect = (values_a.mean() - values_b.mean()) / np.sqrt(((values_a.std() ** 2) + (values_b.std() ** 2)) / 2)
    return {"t_stat": float(stat), "p_value": float(p_value), "effect_size": float(effect)}


def generate_plots(df: pd.DataFrame, output_dir: str | Path) -> List[Path]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    figures: List[Path] = []

    def _save(fig, name: str) -> Path:
        path = output / name
        fig.tight_layout()
        fig.savefig(path, dpi=200)
        plt.close(fig)
        figures.append(path)
        return path

    grouped = df.groupby(["scenario", "method"]).mean(numeric_only=True).reset_index()

    fig1, ax1 = plt.subplots(figsize=(6, 4))
    for method in df["method"].unique():
        subset = grouped[grouped["method"] == method]
        ax1.plot(subset["scenario"], subset["completion_time"], marker="o", label=method)
    ax1.set_ylabel("Completion Time (s)")
    ax1.set_title("Scenario Efficiency")
    ax1.legend()
    _save(fig1, "scenario_efficiency.png")

    fig2, ax2 = plt.subplots(figsize=(6, 4))
    bars = []
    metrics = ["collisions", "social_violations"]
    x = np.arange(len(metrics))
    width = 0.25
    for idx, method in enumerate(df["method"].unique()):
        means = [df[df["method"] == method][metric].mean() for metric in metrics]
        bars.append(ax2.bar(x + idx * width, means, width, label=method))
    ax2.set_xticks(x + width)
    ax2.set_xticklabels(["Collisions", "Social Violations"])
    ax2.set_ylabel("Count")
    ax2.set_title("Safety & Social Compliance")
    ax2.legend()
    _save(fig2, "safety_social.png")

    fig3, ax3 = plt.subplots(figsize=(6, 4))
    sns_data = df[["method", "explanation_score"]]
    ax3 = sns_data.boxplot(by="method", column="explanation_score", ax=ax3)
    ax3.set_title("Explanation Score Distribution")
    ax3.set_ylabel("Score (1-5)")
    fig3.suptitle("")
    _save(fig3, "explanation_boxplot.png")

    return figures


def export_summary_tables(df: pd.DataFrame, output_path: str | Path) -> None:
    pivot = df.pivot_table(
        index=["scenario"], columns="method", values=["completion_time", "collisions", "social_violations"], aggfunc="mean"
    )
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pivot.to_csv(output_path)
