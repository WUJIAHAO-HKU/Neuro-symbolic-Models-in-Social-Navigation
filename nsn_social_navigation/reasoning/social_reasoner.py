"""符号 + 学习型 ToM 推理器。"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Dict, Iterable, List, Optional

import yaml

try:
    import torch
    import torch.nn as nn
except ImportError:  # pragma: no cover
    torch = None  # type: ignore
    nn = None  # type: ignore

try:
    from src.data_models import MentalState, SocialContext, SymbolicPredicate  # type: ignore[import]
except ImportError:  # pragma: no cover
    from nsn_social_navigation.data_models import MentalState, SocialContext, SymbolicPredicate  # type: ignore[import]


class _ToMHead(nn.Module):  # pragma: no cover
    def __init__(self, input_dim: int = 2) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, 16),
            nn.ReLU(),
            nn.Linear(16, 2),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return torch.sigmoid(self.net(x))


class SocialReasoner:
    def __init__(self, rule_path: str | Path, tom_model_path: Optional[str] = None) -> None:
        self.rule_path = Path(rule_path)
        self.rules = self._load_rules()
        self.tom_model = None
        if tom_model_path and torch is not None and Path(tom_model_path).exists():
            self.tom_model = _ToMHead()
            self.tom_model.load_state_dict(torch.load(tom_model_path, map_location="cpu"))
            self.tom_model.eval()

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
        per_human_features: Dict[str, List[float]] = {}
        for predicate in context.predicates:
            human = predicate.arguments[-1]
            current = updated.get(human, MentalState())
            matched_rules = self._match_rules(predicate)
            for rule in matched_rules:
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

            if self.tom_model is not None:
                feats = per_human_features.setdefault(human, [0.0, 0.0])
                if predicate.name == "CloseTo":
                    feats[0] = max(feats[0], predicate.confidence)
                if predicate.name == "MovingFast":
                    feats[1] = max(feats[1], predicate.confidence)

        if self.tom_model is not None:
            for human, feats in per_human_features.items():
                tensor = torch.tensor([feats], dtype=torch.float32)
                probs = self.tom_model(tensor).detach().numpy()[0]
                current = updated.get(human, MentalState())
                current.goals["learned_goal"] = f"front_goal_prob={probs[0]:.2f}"
                current.intentions["learned_intention"] = f"urgent_pass_prob={probs[1]:.2f}"
                updated[human] = replace(current)
        return updated

    def build_explanations(self, mental_models: Dict[str, MentalState]) -> List[str]:
        """根据心理状态生成自然语言解释。"""

        explanations: List[str] = []
        for human, state in mental_models.items():
            special = self._render_special_explanation(human, state)
            if special:
                explanations.append(special)
                continue
            goal_text = ", ".join(state.goals.values()) if state.goals else "未知目标"
            intent_text = ", ".join(state.intentions.values()) if state.intentions else "无显著意图"
            belief_text = ", ".join(state.beliefs.values()) if state.beliefs else "无额外信息"
            explanations.append(
                f"{human}: Goal[{goal_text}] Intent[{intent_text}] Belief[{belief_text}]"
            )
        return explanations

    def _match_rules(self, predicate: SymbolicPredicate) -> Iterable[dict]:
        for rule in self.rules:
            conds = rule.get("conditions", [])
            for cond in conds:
                if cond.get("predicate") != predicate.name:
                    continue
                threshold = cond.get("confidence_gt", 0)
                if predicate.confidence >= threshold:
                    yield rule

    def _render_special_explanation(self, human: str, state: MentalState) -> Optional[str]:
        """为电梯等特定情景生成模板化解释。"""

        texts = list(state.beliefs.values()) + list(state.goals.values()) + list(state.intentions.values())
        if not any("电梯" in text for text in texts):
            return None

        belief_sentence = next(
            (text for text in state.beliefs.values() if "电梯" in text),
            f"机器人认为{human}相信电梯门即将关闭",
        )
        goal_sentence = next(
            (text for text in state.goals.values() if "电梯" in text or "赶上" in text),
            f"机器人推断{human}想要赶上电梯",
        )
        intention_sentence = next(
            (text for text in state.intentions.values() if "加速" in text),
            f"机器人预测{human}可能突然加速",
        )
        return f"{human}: {belief_sentence}，{goal_sentence}，{intention_sentence}"
