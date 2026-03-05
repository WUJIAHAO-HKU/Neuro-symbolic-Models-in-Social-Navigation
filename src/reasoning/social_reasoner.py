"""符号推理器，解析社会规则并构建心理状态。"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Dict, Iterable, List

import yaml

from src.data_models import MentalState, SocialContext, SymbolicPredicate


class SocialReasoner:
    def __init__(self, rule_path: str | Path) -> None:
        self.rule_path = Path(rule_path)
        self.rules = self._load_rules()

    def _load_rules(self) -> List[dict]:
        data = yaml.safe_load(self.rule_path.read_text(encoding="utf-8"))
        return data.get("rules", [])

    def refresh_rules(self) -> None:
        """Reload rule file from disk."""
        self.rules = self._load_rules()

    def extend_rules(self, rules: List[dict]) -> None:
        """Append additional rules, e.g., learned automatically."""
        self.rules.extend(rules)

    def infer(self, context: SocialContext) -> Dict[str, MentalState]:
        updated = dict(context.mental_models)
        for predicate in context.predicates:
            matched_rules = self._match_rules(predicate)
            for rule in matched_rules:
                human = predicate.arguments[-1]
                current = updated.get(human, MentalState())
                for action in rule.get("actions", []):
                    template = action.get("template", "")
                    statement = template.format(robot=context.robot.agent_id, human=human)
                    match action.get("type"):
                        case "goal":
                            current.goals[rule["name"]] = statement
                        case "intention":
                            current.intentions[rule["name"]] = statement
                        case "belief":
                            current.beliefs[rule["name"]] = statement
                        case _:
                            current.beliefs[f"meta::{rule['name']}"] = statement
                updated[human] = replace(current)
        return updated

    def _match_rules(self, predicate: SymbolicPredicate) -> Iterable[dict]:
        for rule in self.rules:
            conds = rule.get("conditions", [])
            for cond in conds:
                if cond.get("predicate") != predicate.name:
                    continue
                threshold = cond.get("confidence_gt", 0)
                if predicate.confidence >= threshold:
                    yield rule
