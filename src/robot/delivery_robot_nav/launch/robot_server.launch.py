"""
robot_server.launch.py — Robot Server 전체 스택 런치

포함:
  1. robot_description (URDF + TF)
  2. EKF (rf2o + robot_localization)
  3. Nav2 (MPPI + SmacPlanner + BT)
  4. 드라이버 (카메라, LiDAR, IMU) — 실하드웨어 시

사용법 (시뮬):
  ros2 launch delivery_robot_nav robot_server.launch.py \\
    use_sim_time:=true map_file:=/ws/maps/floor_1.yaml

사용법 (실환경):
  ros2 launch delivery_robot_nav robot_server.launch.py \\
    use_sim_time:=false map_file:=/ws/maps/floor_1.yaml
"""
import os
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from ament_index_python.packages import get_package_share_directory
from launch_ros.actions import Node


def generate_launch_description():
    pkg_desc = get_package_share_directory('delivery_robot_description')
    pkg_nav  = get_package_share_directory('delivery_robot_nav')
    pkg_ekf  = get_package_share_directory('delivery_robot_ekf')

    use_sim_time = LaunchConfiguration('use_sim_time', default='true')
    map_file     = LaunchConfiguration('map_file',     default='')
    building_config = LaunchConfiguration('building_config', default='/ros_v4/config/building.yaml')
    initial_floor = LaunchConfiguration('initial_floor', default='1')

    # ---- Robot Description ----
    description = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_desc, 'launch', 'robot_description.launch.py')
        ),
        launch_arguments={'use_sim_time': use_sim_time}.items()
    )

    # ---- EKF ----
    ekf = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_ekf, 'launch', 'ekf.launch.py')
        ),
        launch_arguments={'use_sim_time': use_sim_time}.items()
    )

    # ---- Nav2 ----
    nav2 = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_nav, 'launch', 'nav2.launch.py')
        ),
        launch_arguments={
            'use_sim_time': use_sim_time,
            'map_file': map_file,
            'building_config': building_config,
            'initial_floor': initial_floor,
        }.items()
    )

    floor_switcher = Node(
        package='delivery_robot_ops',
        executable='floor_map_switcher_node',
        name='floor_map_switcher',
        output='screen',
        parameters=[{
            'config_path': building_config,
            'initial_floor': initial_floor,
        }],
    )

    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='true',
                              description='시뮬 시간 사용 여부'),
        DeclareLaunchArgument('map_file', default_value='',
                              description='Nav2 맵 YAML 경로'),
        DeclareLaunchArgument('building_config', default_value='/ros_v4/config/building.yaml',
                              description='건물 설정 YAML 경로'),
        DeclareLaunchArgument('initial_floor', default_value='1',
                              description='초기 활성 층 번호'),
        description,
        ekf,
        nav2,
        floor_switcher,
    ])
