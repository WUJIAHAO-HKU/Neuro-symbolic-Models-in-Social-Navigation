#!/usr/bin/env python3
"""
Launch file for G1 robot in AWS RoboMaker Hospital World
"""
from launch import LaunchDescription
from launch.actions import LogInfo, SetEnvironmentVariable, IncludeLaunchDescription, ExecuteProcess, RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare
import os
from ament_index_python.packages import get_package_share_directory

def generate_launch_description():
    # Get project root directory
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    hospital_world_dir = os.path.join(project_root, 'aws-robomaker-hospital-world')
    
    # World file path
    world_file = os.path.join(hospital_world_dir, 'worlds', 'hospital.world')
    
    # Model paths
    hospital_models = os.path.join(hospital_world_dir, 'models')
    fuel_models = os.path.join(hospital_world_dir, 'fuel_models')
    
    # Log the world file being loaded
    log_world = LogInfo(msg=['Loading hospital world: ', world_file])
    
    # Set up environment variables for Gazebo
    env_vars = [
        SetEnvironmentVariable(
            'GAZEBO_MODEL_PATH',
            f'{hospital_models}:{fuel_models}:{os.environ.get("GAZEBO_MODEL_PATH", "")}'
        ),
        SetEnvironmentVariable(
            'GAZEBO_RESOURCE_PATH',
            f'{hospital_world_dir}:{os.environ.get("GAZEBO_RESOURCE_PATH", "")}'
        ),
        SetEnvironmentVariable(
            'GZ_SIM_RESOURCE_PATH',
            f'{hospital_models}:{fuel_models}:{os.environ.get("GZ_SIM_RESOURCE_PATH", "")}'
        ),
    ]
    
    # Launch Gazebo with hospital world
    
    gazebo_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([
            FindPackageShare('gazebo_ros'),
            '/launch',
            '/gazebo.launch.py'
        ]),
        launch_arguments={
            'world': world_file,
            'verbose': 'true',
        }.items()
    )
    
    # Robot state publisher
    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='g1_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': open(
                os.path.join(project_root, 'sim', 'robots', 'g1_social_nav.urdf')
            ).read(),
            'use_sim_time': True,
        }]
    )
    
    # Spawn robot in an open area of the hospital
    # Position: near entrance, away from walls and obstacles
    # Hospital floor is at z=0, spawn at z=0.5m so feet are on ground
    spawn_entity = Node(
        package='gazebo_ros',
        executable='spawn_entity.py',
        arguments=[
            '-entity', 'g1',
            '-file', os.path.join(project_root, 'sim', 'robots', 'g1_social_nav.urdf'),
            '-x', '2.0',      # Center of main corridor
            '-y', '2.0',     # Slightly south of origin, open area
            '-z', '0.8',      # Height so feet are on ground
            '-Y', '1.5708',   # Face north (toward elevator area)
        ],
        output='screen'
    )
    
    # Trial runner process
    trial_runner = ExecuteProcess(
        cmd=['python3', os.path.join(project_root, 'scripts', 'run_mall_trials.py')],
        name='hospital_trial_runner',
        output='screen',
        env={
            'PYTHONPATH': f'{project_root}:{os.environ.get("PYTHONPATH", "")}',
            **os.environ
        }
    )
    
    # RViz for visualization
    rviz_config = os.path.join(project_root, 'config', 'hospital_rviz.rviz')
    rviz = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        arguments=['-d', rviz_config],
        output='screen'
    )
    
    return LaunchDescription([
        log_world,
        *env_vars,
        gazebo_launch,
        robot_state_publisher,
        spawn_entity,
        trial_runner,
        rviz,
    ])

