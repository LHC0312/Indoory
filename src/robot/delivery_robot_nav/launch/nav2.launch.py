"""
nav2.launch.py — Nav2 전체 스택 런치 (Robot Server)

포함:
  - map_server (층별 맵 로드)
  - amcl (LiDAR fallback localization)
  - nav2_lifecycle_manager → planner, controller, behavior, bt_navigator
  - velocity_smoother
  - EKF (robot_localization)

사용법:
  ros2 launch delivery_robot_nav nav2.launch.py map_file:=/path/to/floor_1.yaml
"""
import os
import yaml
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory


def _resolve_initial_map(map_file: str, building_config: str, initial_floor: str) -> str:
    if map_file:
        return map_file

    with open(building_config, "r", encoding="utf-8") as file:
        cfg = yaml.safe_load(file)

    target_floor = int(initial_floor)
    for floor in cfg.get("building", {}).get("floors", []):
        if int(floor.get("id", -1)) == target_floor:
            chosen = floor["map_file"]
            if os.path.isabs(chosen):
                return chosen

            workspace_root = os.path.dirname(os.path.dirname(building_config))
            return os.path.normpath(os.path.join(workspace_root, chosen))

    raise RuntimeError(f"Initial floor {target_floor} not found in {building_config}")


def generate_launch_description():
    pkg_nav = get_package_share_directory('delivery_robot_nav')
    nav2_params_file = os.path.join(pkg_nav, 'config', 'nav2_params.yaml')

    use_sim_time = LaunchConfiguration('use_sim_time', default='true')
    map_file     = LaunchConfiguration('map_file',     default='')
    building_config = LaunchConfiguration('building_config', default='/ros_v4/config/building.yaml')
    initial_floor = LaunchConfiguration('initial_floor', default='1')
    autostart    = LaunchConfiguration('autostart',    default='true')

    def create_map_server(context, *args, **kwargs):
        resolved_map = _resolve_initial_map(
            map_file.perform(context),
            building_config.perform(context),
            initial_floor.perform(context),
        )

        return [
            Node(
                package='nav2_map_server',
                executable='map_server',
                name='map_server',
                output='screen',
                parameters=[
                    nav2_params_file,
                    {'yaml_filename': resolved_map, 'use_sim_time': use_sim_time}
                ],
            )
        ]

    # --- AMCL (LiDAR fallback localization) ---
    amcl = Node(
        package='nav2_amcl',
        executable='amcl',
        name='amcl',
        output='screen',
        parameters=[nav2_params_file, {'use_sim_time': use_sim_time}],
    )

    # --- Planner Server (SmacPlanner2D) ---
    planner = Node(
        package='nav2_planner',
        executable='planner_server',
        name='planner_server',
        output='screen',
        parameters=[nav2_params_file, {'use_sim_time': use_sim_time}],
    )

    # --- Controller Server (MPPI Omni) ---
    controller = Node(
        package='nav2_controller',
        executable='controller_server',
        name='controller_server',
        output='screen',
        parameters=[nav2_params_file, {'use_sim_time': use_sim_time}],
        remappings=[('cmd_vel', 'cmd_vel_nav')],
    )

    # --- Behavior Server ---
    behavior_server = Node(
        package='nav2_behaviors',
        executable='behavior_server',
        name='behavior_server',
        output='screen',
        parameters=[nav2_params_file, {'use_sim_time': use_sim_time}],
    )

    # --- BT Navigator ---
    bt_navigator = Node(
        package='nav2_bt_navigator',
        executable='bt_navigator',
        name='bt_navigator',
        output='screen',
        parameters=[
            nav2_params_file,
            {
                'use_sim_time': use_sim_time,
                'default_nav_to_pose_bt_xml': os.path.join(
                    pkg_nav, 'behavior_trees', 'delivery_task.xml'
                )
            }
        ],
    )

    # --- Waypoint Follower ---
    waypoint_follower = Node(
        package='nav2_waypoint_follower',
        executable='waypoint_follower',
        name='waypoint_follower',
        output='screen',
        parameters=[nav2_params_file, {'use_sim_time': use_sim_time}],
    )

    # --- Velocity Smoother ---
    velocity_smoother = Node(
        package='nav2_velocity_smoother',
        executable='velocity_smoother',
        name='velocity_smoother',
        output='screen',
        parameters=[nav2_params_file, {'use_sim_time': use_sim_time}],
        remappings=[
            ('cmd_vel',        'cmd_vel_nav'),
            ('cmd_vel_smoothed', 'cmd_vel'),
        ],
    )

    # --- Lifecycle Manager ---
    lifecycle_manager = Node(
        package='nav2_lifecycle_manager',
        executable='lifecycle_manager',
        name='lifecycle_manager_navigation',
        output='screen',
        parameters=[{
            'use_sim_time': use_sim_time,
            'autostart': autostart,
            'node_names': [
                'map_server',
                'amcl',
                'planner_server',
                'controller_server',
                'behavior_server',
                'bt_navigator',
                'waypoint_follower',
                'velocity_smoother',
            ]
        }],
    )

    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='true'),
        DeclareLaunchArgument('map_file',     default_value='',
                              description='맵 YAML 파일 경로'),
        DeclareLaunchArgument('building_config', default_value='/ros_v4/config/building.yaml',
                              description='건물 설정 YAML 경로'),
        DeclareLaunchArgument('initial_floor', default_value='1',
                              description='초기 활성 층 번호'),
        DeclareLaunchArgument('autostart',    default_value='true'),
        OpaqueFunction(function=create_map_server),
        amcl,
        planner,
        controller,
        behavior_server,
        bt_navigator,
        waypoint_follower,
        velocity_smoother,
        lifecycle_manager,
    ])
