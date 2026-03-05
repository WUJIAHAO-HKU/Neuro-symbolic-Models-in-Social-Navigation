"""分层强化学习规划器：生成可执行命令。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple

try:
    from src.data_models import AgentState, MentalState  # type: ignore[import]
except ImportError:  # pragma: no cover
    from nsn_social_navigation.data_models import AgentState, MentalState  # type: ignore[import]


@dataclass
class SubGoal:
    kind: str
    priority: float
    target: Optional[Tuple[float, float]] = None
    metadata: Dict[str, str] = field(default_factory=dict)


@dataclass
class ActionCommand:
    kind: str
    target: Optional[Tuple[float, float]] = None
    metadata: Dict[str, str] = field(default_factory=dict)


class HRLPlanner:
    def __init__(self, comfort_radius: float = 1.0) -> None:
        self.comfort_radius = comfort_radius

    def synthesize_subgoals(self, robot: AgentState, mental_models: Iterable[MentalState]) -> List[SubGoal]:
        goals: List[SubGoal] = []
        for mental in mental_models:
            for rule, intent in mental.intentions.items():
                goals.append(
                    SubGoal(
                        kind="buffer",
                        priority=0.7,
                        metadata={"rule": rule, "statement": intent},
                    )
                )
            for rule, goal in mental.goals.items():
                goals.append(
                    SubGoal(
                        kind="support",
                        priority=0.5,
                        metadata={"rule": rule, "statement": goal},
                    )
                )
        if robot.desired_goal:
            goals.append(
                SubGoal(
                    kind="navigate",
                    target=robot.desired_goal,
                    priority=1.0,
                )
            )
        return sorted(goals, key=lambda g: g.priority, reverse=True)

    def select_action(self, subgoals: List[SubGoal]) -> ActionCommand:
        if not subgoals:
            return ActionCommand(kind="hold")
        top = subgoals[0]
        if top.kind == "navigate" and top.target:
            return ActionCommand(kind="navigate", target=top.target, metadata=top.metadata)
        if top.kind == "buffer":
            return ActionCommand(kind="buffer", metadata=top.metadata)
        if top.kind == "support":
            return ActionCommand(kind="support", metadata=top.metadata)
        return ActionCommand(kind="hold")
