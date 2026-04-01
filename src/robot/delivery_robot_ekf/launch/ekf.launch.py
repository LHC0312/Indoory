"""
ekf.launch.py — robot_localization EKF + rf2o LiDAR Odometry
"""
import os
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory


def generate_launch_description():
    pkg_ekf = get_package_share_directory('delivery_robot_ekf')
    ekf_params = os.path.join(pkg_ekf, 'config', 'ekf_params.yaml')

    use_sim_time = LaunchConfiguration('use_sim_time', default='true')

    # --- rf2o LiDAR Odometry ---
    rf2o = Node(
        package='rf2o_laser_odometry',
        executable='rf2o_laser_odometry_node',
        name='rf2o_laser_odometry',
        output='screen',
        parameters=[{
            'use_sim_time': use_sim_time,
            'laser_scan_topic': '/scan',
            'odom_topic': '/odom/lidar',
            'publish_tf': False,          # EKF가 TF 발행
            'base_frame_id': 'base_link',
            'odom_frame_id': 'odom',
            'init_pose_from_topic': '',
            'freq': 10.0,
        }],
    )

    # --- EKF (robot_localization) ---
    ekf = Node(
        package='robot_localization',
        executable='ekf_node',
        name='ekf_filter_node',
        output='screen',
        parameters=[ekf_params, {'use_sim_time': use_sim_time}],
        remappings=[('odometry/filtered', '/odom')],
    )

    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='true'),
        rf2o,
        ekf,
    ])
