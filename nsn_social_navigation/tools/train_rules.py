"""基于交互日志学习社会规则与心理模型。"""
from __future__ import annotations

import argparse
from pathlib import Path

from src.data_models import SymbolicPredicate
from src.reasoning.rule_learner import MentalModelLearner, RuleLearner


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Learn social rules from interaction logs")
    parser.add_argument("--log", type=Path, default=Path("data/samples/interaction_log.jsonl"), help="交互日志 JSONL")
    parser.add_argument(
        "--rules-out",
        type=Path,
        default=Path("artifacts/social_rules_learned.yaml"),
        help="输出规则文件",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    records = RuleLearner.load_records(args.log)
    learner = RuleLearner()
    learner.fit(records)
    learner.export_yaml(args.rules_out)
    mental = MentalModelLearner(min_support=1)
    for record in records:
        predicate = SymbolicPredicate(name=record.predicate, arguments=(record.human,), confidence=record.confidence)
        mental.observe(predicate=predicate, label=record.action)
    print(f"Rules exported to {args.rules_out}")
    print("Mental model prototypes:", mental.extract_mental_states())


if __name__ == "__main__":
    main()
