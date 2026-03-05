"""简化的Gazebo交互封装。"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Iterable

from src.data_models import AgentState


class GazeboBridge:
    def __init__(self, world_path: str | Path) -> None:
        self.world_path = Path(world_path)
        self.process: subprocess.Popen[str] | None = None

    def launch(self) -> None:
        if self.process:
            return
        cmd = ["gazebo", str(self.world_path)]
        self.process = subprocess.Popen(cmd)

    def shutdown(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=10)
        self.process = None

    def publish_agent_states(self, agents: Iterable[AgentState]) -> None:
        # 实际实现应通过ROS话题发布；此处仅输出日志。
        for agent in agents:
            print(f"[GazeboBridge] {agent.agent_id} -> pos={agent.position}, vel={agent.velocity}")
