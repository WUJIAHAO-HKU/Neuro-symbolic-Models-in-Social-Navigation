"""核心数据结构：智能体状态、符号谓词等。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple


@dataclass
class AgentState:
    """描述单个智能体（人或机器人）的连续状态。"""

    agent_id: str
    position: Tuple[float, float]
    velocity: Tuple[float, float]
    desired_goal: Tuple[float, float] | None = None
    attributes: Dict[str, float] = field(default_factory=dict)
    # 检测来源和置信度（用于融合）
    detection_sources: List[str] = field(default_factory=list)  # ["lidar", "depth"] 等
    confidence: float = 1.0  # 检测置信度（0-1）


@dataclass
class SymbolicPredicate:
    """符号谓词，兼容神经符号接地图谱。"""

    name: str
    arguments: Tuple[str, ...]
    confidence: float = 1.0

    def __str__(self) -> str:  # pragma: no cover - 调试辅助
        args = ", ".join(self.arguments)
        return f"{self.name}({args})[{self.confidence:.2f}]"


@dataclass
class MentalState:
    """心理理论三元组：信念、目标、意图。"""

    beliefs: Dict[str, str] = field(default_factory=dict)
    goals: Dict[str, str] = field(default_factory=dict)
    intentions: Dict[str, str] = field(default_factory=dict)


@dataclass
class SocialContext:
    """聚合感知、心理状态与符号事实。"""

    timestamp: float
    robot: AgentState
    humans: Dict[str, AgentState]
    predicates: List[SymbolicPredicate]
    mental_models: Dict[str, MentalState]
