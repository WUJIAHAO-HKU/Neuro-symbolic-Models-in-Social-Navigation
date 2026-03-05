import pandas as pd

from src.analysis.statistics import ScenarioResult, aggregate_results, method_comparison


def test_aggregate_results_computes_mean_std():
    rows = [
        ScenarioResult("scene", "nsn_tom", 30.0, 20.0, 0, 0.6, 1, 4.5, 0),
        ScenarioResult("scene", "nsn_tom", 32.0, 22.0, 0, 0.7, 0, 4.4, 1),
    ]
    summary = aggregate_results(rows)
    assert round(summary["completion_time_mean"], 2) == 31.0
    assert summary["collisions_std"] == 0.0


def test_method_comparison_returns_stats():
    data = pd.DataFrame(
        {
            "scenario": ["s1"] * 6,
            "method": ["nsn_tom"] * 3 + ["deep_rl"] * 3,
            "completion_time": [30, 31, 29, 40, 39, 38],
            "collisions": [0, 0, 0, 1, 1, 2],
            "path_length": [20, 21, 19, 25, 24, 26],
            "min_distance": [0.6] * 6,
            "social_violations": [1, 1, 2, 3, 3, 4],
            "explanation_score": [4.5, 4.4, 4.6, 2.5, 2.4, 2.6],
            "episode": list(range(6)),
        }
    )
    stats_result = method_comparison(data, "completion_time", "nsn_tom", "deep_rl")
    assert stats_result["p_value"] < 0.05
