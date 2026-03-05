"""神经符号社会导航示例主程序。"""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from src.data_models import AgentState, SocialContext
from src.grounding.symbol_grounder import SymbolGrounder
from src.perception.perception_pipeline import PerceptionPipeline
from src.planning.hrl_planner import HRLPlanner
from src.reasoning.social_reasoner import SocialReasoner


def simulate_observations(num_points: int = 5) -> dict[str, np.ndarray]:
    lidar = np.random.rand(num_points, 4)
    camera = np.random.rand(num_points, 4)
    return {"lidar": lidar, "camera": camera}


def build_context(perception: PerceptionPipeline, grounder: SymbolGrounder) -> SocialContext:
    observations = simulate_observations()
    humans = perception.process(observations)
    robot = AgentState(agent_id="robot", position=(0.0, 0.0), velocity=(0.0, 0.0), desired_goal=(5.0, 5.0))
    predicates = grounder.ground(robot, humans)
    return SocialContext(
        timestamp=time.time(),
        robot=robot,
        humans=humans,
        predicates=predicates,
        mental_models={},
    )


def main() -> None:
    perception = PerceptionPipeline(sensor_names=["lidar", "camera"])
    grounder = SymbolGrounder()
    reasoner = SocialReasoner(rule_path=Path(__file__).parent / "config" / "social_rules.yaml")
    planner = HRLPlanner()

    context = build_context(perception, grounder)
    mental = reasoner.infer(context)
    subgoals = planner.synthesize_subgoals(context.robot, mental.values())
    action = planner.select_action(subgoals)

    print(f"Predicates: {[str(p) for p in context.predicates]}")
    print(f"Mental models: {mental}")
    print(f"Selected action: {action}")


if __name__ == "__main__":
    main()
