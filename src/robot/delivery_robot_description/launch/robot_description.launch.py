"""
robot_description.launch.py
robot_state_publisher + joint_state_publisher 실행
시뮬과 실환경 모두 사용 (use_sim_time 파라미터로 구분)
"""
import os
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, Command
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    pkg_description = get_package_share_directory('delivery_robot_description')
    xacro_file = os.path.join(pkg_description, 'urdf', 'bambot.urdf.xacro')

    use_sim_time = LaunchConfiguration('use_sim_time', default='true')
    robot_description_content = ParameterValue(
        Command(['xacro ', xacro_file]),
        value_type=str
    )

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': robot_description_content,
            'use_sim_time': use_sim_time,
        }]
    )

    joint_state_publisher = Node(
        package='joint_state_publisher',
        executable='joint_state_publisher',
        name='joint_state_publisher',
        parameters=[{'use_sim_time': use_sim_time}]
    )

    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='true',
                              description='시뮬 시간 사용 여부'),
        robot_state_publisher,
        joint_state_publisher,
    ])
