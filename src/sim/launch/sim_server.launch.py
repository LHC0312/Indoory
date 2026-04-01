"""
sim_server.launch.py — Sim Server 전체 런치

Robot Server와 DDS를 통해 통신합니다.
ROS-TCP-Endpoint는 별도로 실행:
  ros2 run ros_tcp_endpoint default_server_endpoint \\
    --ros-args -p ROS_IP:=<SIM_SERVER_IP> -p ROS_TCP_PORT:=10000

실행 순서:
  1. ros_tcp_endpoint   (Unity↔ROS 브릿지)
  2. sensor_bridge_node (sim/* → robot 토픽 리맵핑)
  3. elevator_sim_node  (엘레베이터 상태 머신)
  4. package_sim_node   (택배 오브젝트 관리)
  5. robot_state_publisher (URDF TF)
"""
import os
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory


def generate_launch_description():
    use_sim_time = LaunchConfiguration('use_sim_time', default='true')
    ros_ip = LaunchConfiguration('ros_ip', default='127.0.0.1')

    # --- ROS-TCP-Endpoint ---
    ros_tcp_endpoint = Node(
        package='ros_tcp_endpoint',
        executable='default_server_endpoint',
        name='ros_tcp_endpoint',
        parameters=[{
            'ROS_IP': ros_ip,
            'ROS_TCP_PORT': 10000,
        }],
        output='screen',
    )

    # --- Sensor Bridge ---
    sensor_bridge = Node(
        package='delivery_robot_sim',
        executable='sensor_bridge_node',
        name='sensor_bridge',
        output='screen',
        parameters=[{'use_sim_time': use_sim_time}],
    )

    # --- Elevator Simulator ---
    elevator_sim = Node(
        package='delivery_robot_sim',
        executable='elevator_sim_node',
        name='elevator_sim',
        output='screen',
        parameters=[{
            'use_sim_time': use_sim_time,
            'num_floors': 3,
            'initial_floor': 1,
            'elevator_id': 'elevator_A',
        }],
    )

    # --- Package Simulator ---
    package_sim = Node(
        package='delivery_robot_sim',
        executable='package_sim_node',
        name='package_sim',
        output='screen',
        parameters=[{'use_sim_time': use_sim_time}],
    )

    # --- Robot Description (URDF + TF) ---
    description_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                get_package_share_directory('delivery_robot_description'),
                'launch', 'robot_description.launch.py'
            )
        ),
        launch_arguments={'use_sim_time': use_sim_time}.items()
    )

    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='true'),
        DeclareLaunchArgument('ros_ip', default_value='127.0.0.1',
                              description='Sim Server IP for ROS-TCP-Endpoint'),
        ros_tcp_endpoint,
        sensor_bridge,
        elevator_sim,
        package_sim,
        description_launch,
    ])
