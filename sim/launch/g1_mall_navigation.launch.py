from __future__ import annotations

import os
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription, SetEnvironmentVariable
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SIM_DIR = Path(__file__).resolve().parents[1]


def generate_launch_description() -> LaunchDescription:
    world_default = str(SIM_DIR / "worlds" / "mall_world.world")
    robot_default = str(SIM_DIR / "robots" / "g1_social_nav.urdf")
    tasks_default = str(PROJECT_ROOT / "config" / "mall_tasks.yaml")

    # Verify world file exists
    if not Path(world_default).exists():
        raise FileNotFoundError(f"World file not found: {world_default}")
    print(f"[launch] Loading world: {world_default}")

    world_arg = DeclareLaunchArgument("world", default_value=world_default)
    robot_arg = DeclareLaunchArgument("robot", default_value=robot_default)
    tasks_arg = DeclareLaunchArgument("tasks", default_value=tasks_default)

    gazebo_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory("gazebo_ros"), "launch", "gazebo.launch.py")
        ),
        launch_arguments={"world": LaunchConfiguration("world"), "verbose": "true"}.items(),
    )

    robot_description = (SIM_DIR / "robots" / "g1_social_nav.urdf").read_text(encoding="utf-8")
    state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        name="g1_state_publisher",
        parameters=[{"use_sim_time": True, "robot_description": robot_description}],
        output="screen",
    )

    spawn_entity = Node(
        package="gazebo_ros",
        executable="spawn_entity.py",
        arguments=["-entity", "g1", "-file", LaunchConfiguration("robot"), "-x", "0", "-y", "0", "-z", "1.0"],
        output="screen",
    )

    runner_env = os.environ.copy()
    runner_env["PYTHONPATH"] = f"{PROJECT_ROOT}:{runner_env.get('PYTHONPATH', '')}"
    trial_runner = ExecuteProcess(
        cmd=[
            "python3",
            str(PROJECT_ROOT / "scripts" / "run_mall_trials.py"),
            "--tasks",
            LaunchConfiguration("tasks"),
        ],
        env=runner_env,
        output="screen",
    )

    return LaunchDescription(
        [
            SetEnvironmentVariable("RCUTILS_LOGGING_BUFFERED_STREAM", "1"),
            world_arg,
            robot_arg,
            tasks_arg,
            gazebo_launch,
            state_publisher,
            spawn_entity,
            trial_runner,
        ]
    )
