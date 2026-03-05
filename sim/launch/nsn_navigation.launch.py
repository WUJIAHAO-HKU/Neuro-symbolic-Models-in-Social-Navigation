from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch.actions import ExecuteProcess
from pathlib import Path


def generate_launch_description():
    world_arg = DeclareLaunchArgument(
        'world',
        default_value=str(Path(__file__).resolve().parents[1] / 'worlds' / 'social_hall.world')
    )

    gazebo = ExecuteProcess(
        cmd=['gazebo', LaunchConfiguration('world')],
        output='screen'
    )

    symbol_bridge = Node(
        package='nsn_bridge',
        executable='bridge_node',
        name='nsn_bridge',
        output='screen',
        parameters=[{'rules_path': 'src/config/social_rules.yaml'}]
    )

    return LaunchDescription([
        world_arg,
        gazebo,
        symbol_bridge,
    ])
