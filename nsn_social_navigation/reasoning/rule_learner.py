"""基于交互日志自动抽取社会规则。"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List

from src.data_models import SymbolicPredicate


@dataclass
class InteractionRecord:
    predicate: str
    confidence: float
    human: str
    action: str
    feedback: int

    @classmethod
    def from_json(cls, payload: dict) -> "InteractionRecord":
        return cls(
            predicate=payload["predicate"],
            confidence=float(payload.get("confidence", 0.0)),
            human=payload.get("human", "unknown"),
            action=payload.get("action", "noop"),
            feedback=int(payload.get("feedback", 0)),
        )


class RuleLearner:
    """简单的频率驱动规则学习器：统计 predicate-action 对的成功率。"""

    def __init__(self, confidence_bins: int = 5, min_support: int = 2, min_success: float = 0.6) -> None:
        self.confidence_bins = confidence_bins
        self.min_support = min_support
        self.min_success = min_success
        self._rule_stats: Dict[str, Counter[str]] = defaultdict(Counter)
        self._rule_success: Dict[str, Counter[str]] = defaultdict(Counter)

    def fit(self, records: Iterable[InteractionRecord]) -> None:
        for record in records:
            predicate_bucket = self._bucket(record)
            self._rule_stats[predicate_bucket][record.action] += 1
            if record.feedback:
                self._rule_success[predicate_bucket][record.action] += 1

    def _bucket(self, record: InteractionRecord) -> str:
        bin_idx = min(int(record.confidence * self.confidence_bins), self.confidence_bins - 1)
        return f"{record.predicate}@{bin_idx}"

    def learned_rules(self) -> List[dict]:
        rules: List[dict] = []
        for bucket, action_counts in self._rule_stats.items():
            total = sum(action_counts.values())
            if total < self.min_support:
                continue
            predicate, bin_idx = bucket.split("@")
            best_action, best_count = action_counts.most_common(1)[0]
            success = self._rule_success[bucket][best_action] / best_count
            if success < self.min_success:
                continue
            threshold = (int(bin_idx) / self.confidence_bins) + (1 / self.confidence_bins)
            rules.append(
                {
                    "name": f"auto::{predicate.lower()}::{best_action}",
                    "conditions": [
                        {
                            "predicate": predicate,
                            "confidence_gt": round(min(threshold, 0.99), 2),
                        }
                    ],
                    "actions": [
                        {
                            "type": "intention",
                            "template": best_action + "({human})",
                        }
                    ],
                }
            )
        return rules

    def export_yaml(self, target_path: str | Path) -> None:
        import yaml

        rules = self.learned_rules()
        payload = {"rules": rules}
        Path(target_path).write_text(yaml.safe_dump(payload, sort_keys=False, allow_unicode=True), encoding="utf-8")

    @staticmethod
    def load_records(jsonl_path: str | Path) -> List[InteractionRecord]:
        path = Path(jsonl_path)
        records: List[InteractionRecord] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            payload = json.loads(line)
            records.append(InteractionRecord.from_json(payload))
        return records


class MentalModelLearner:
    """根据符号事件学习行人的信念/目标/意图概率。"""

    def __init__(self, min_support: int = 3, belief_threshold: float = 0.5) -> None:
        self.min_support = min_support
        self.belief_threshold = belief_threshold
        self._counts: Dict[str, Counter[str]] = defaultdict(Counter)

    def observe(self, predicate: SymbolicPredicate, label: str) -> None:
        key = predicate.name
        self._counts[key][label] += 1

    def infer(self) -> Dict[str, Dict[str, float]]:
        posterior: Dict[str, Dict[str, float]] = {}
        for predicate, label_counts in self._counts.items():
            total = sum(label_counts.values())
            if total < self.min_support:
                continue
            posterior[predicate] = {label: count / total for label, count in label_counts.items()}
        return posterior

    def extract_mental_states(self) -> Dict[str, Dict[str, str]]:
        posterior = self.infer()
        states: Dict[str, Dict[str, str]] = {}
        for predicate, dist in posterior.items():
            best_label, prob = max(dist.items(), key=lambda item: item[1])
            if prob >= self.belief_threshold:
                states[predicate] = {"belief": best_label, "confidence": f"{prob:.2f}"}
        return states
