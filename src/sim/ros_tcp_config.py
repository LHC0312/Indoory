"""
ros_tcp_config.py — ROS-TCP-Connector 설정 헬퍼

Unity의 ROS-TCP-Connector 플러그인과 통신하기 위한 설정 및 런타임 헬퍼.
실제 연결은 ROS-TCP-Endpoint ROS 패키지가 담당하고,
이 파일은 토픽/서비스 등록 정보를 관리합니다.

설치:
  pip install ros-tcp-endpoint
  또는: apt install ros-humble-ros-tcp-endpoint

사용법 (Sim Server에서):
  ros2 run ros_tcp_endpoint default_server_endpoint --ros-args -p ROS_IP:=<SIM_SERVER_IP>
"""
from dataclasses import dataclass, field
from typing import List


@dataclass
class TopicEntry:
    topic: str
    msg_type: str
    direction: str   # 'unity_to_ros' | 'ros_to_unity' | 'bidirectional'
    hz: float = 0.0
    description: str = ''


@dataclass
class ServiceEntry:
    service: str
    srv_type: str
    direction: str   # 'unity_calls_ros' | 'ros_calls_unity'
    description: str = ''


# Unity ↔ ROS 토픽 레지스트리
# Unity 씬에서 RosSubscriber / RosPublisher 컴포넌트 설정 시 이 목록 참조
TOPIC_REGISTRY: List[TopicEntry] = [
    # Unity → ROS (센서 시뮬 데이터)
    TopicEntry('/sim/camera/rgb',           'sensor_msgs/Image',        'unity_to_ros', 30,  'RGB 카메라'),
    TopicEntry('/sim/camera/depth',         'sensor_msgs/Image',        'unity_to_ros', 30,  'Depth GT'),
    TopicEntry('/sim/camera/camera_info',   'sensor_msgs/CameraInfo',   'unity_to_ros',  1,  '카메라 내부 파라미터'),
    TopicEntry('/sim/scan',                 'sensor_msgs/LaserScan',    'unity_to_ros', 10,  'LiDAR'),
    TopicEntry('/sim/imu',                  'sensor_msgs/Imu',          'unity_to_ros', 100, 'IMU'),
    TopicEntry('/sim/ground_truth/pose',    'geometry_msgs/PoseStamped','unity_to_ros', 30,  'GT Pose'),
    TopicEntry('/sim/package_poses',        'geometry_msgs/PoseArray',  'unity_to_ros', 10,  '택배 pose'),

    # ROS → Unity (제어 명령)
    TopicEntry('/cmd_vel',                  'geometry_msgs/Twist',      'ros_to_unity', 20,  '베이스 속도 명령'),
    TopicEntry('/sim/spawn_package_cmd',    'std_msgs/String',          'ros_to_unity',  0,  '택배 스폰'),
    TopicEntry('/sim/remove_package_cmd',   'std_msgs/String',          'ros_to_unity',  0,  '택배 제거'),
    TopicEntry('/sim/elevator/door_cmd',    'std_msgs/Bool',            'ros_to_unity',  0,  '엘레베이터 문'),

    # 양방향 (조인트 상태)
    TopicEntry('/joint_states',             'sensor_msgs/JointState',   'bidirectional', 50, '조인트 상태'),
]

SERVICE_REGISTRY: List[ServiceEntry] = [
    ServiceEntry('/sim/spawn_package',  'std_srvs/SetBool', 'unity_calls_ros', '택배 생성/삭제'),
    ServiceEntry('/elevator/call_floor','std_srvs/Empty',   'unity_calls_ros', '엘레베이터 호출'),
]


def print_ros_tcp_summary():
    """ROS-TCP-Connector에 등록해야 할 항목 출력 (디버그용)."""
    print('=== ROS-TCP Topic Registry ===')
    for t in TOPIC_REGISTRY:
        arrow = '←' if t.direction == 'unity_to_ros' else ('→' if t.direction == 'ros_to_unity' else '↔')
        hz_str = f'  {t.hz}Hz' if t.hz > 0 else ''
        print(f'  {arrow} {t.topic:<45} [{t.msg_type}]{hz_str}')
    print(f'\n  {len(TOPIC_REGISTRY)} topics, {len(SERVICE_REGISTRY)} services')


if __name__ == '__main__':
    print_ros_tcp_summary()
