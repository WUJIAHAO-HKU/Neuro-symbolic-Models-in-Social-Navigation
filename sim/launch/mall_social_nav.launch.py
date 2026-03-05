from __future__ import annotations

import os
from pathlib import Path

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, SetEnvironmentVariable
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    workspace = Path(__file__).resolve().parents[2]
    sim_dir = workspace / "sim"
    world_default = sim_dir / "worlds" / "mall_world.world"
    robot_urdf = sim_dir / "robots" / "g1_social_nav.urdf"

    gazebo_model_path = os.pathsep.join(
        [
            str(workspace / "sim" / "models"),
            str(workspace / "unitree_ros" / "unitree_gazebo"),
            os.environ.get("GAZEBO_MODEL_PATH", ""),
        ]
    )

    world_arg = DeclareLaunchArgument(
        "world",
        default_value=str(world_default),
        description="Path to Gazebo world file",
    )

    set_model_path = SetEnvironmentVariable("GAZEBO_MODEL_PATH", gazebo_model_path)

    gazebo = ExecuteProcess(
        cmd=["gazebo", "--verbose", LaunchConfiguration("world")],
        output="screen",
    )

    robot_description = robot_urdf.read_text(encoding="utf-8")
    state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        name="g1_state_publisher",
        output="screen",
        parameters=[{"use_sim_time": True, "robot_description": robot_description}]
    )

    spawn_entity = Node(
        package="gazebo_ros",
        executable="spawn_entity.py",
        arguments=["-entity", "g1", "-file", str(robot_urdf), "-z", "1.0"],
        output="screen",
    )

    return LaunchDescription(
        [
            world_arg,
            set_model_path,
            gazebo,
            state_publisher,
            spawn_entity,
        ]
    )
