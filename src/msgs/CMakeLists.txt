cmake_minimum_required(VERSION 3.8)
project(delivery_robot_msgs)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(std_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(nav_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  # ─── Service: 배달 작업 생성 ───────────────────
  "srv/CreateDeliveryTask.srv"
  "srv/CancelDeliveryTask.srv"
  "srv/GetDeliveryStatus.srv"

  # ─── Service: 맵 관리 ──────────────────────────
  "srv/LoadFloorMap.srv"
  "srv/SwitchFloor.srv"
  "srv/GlobalLocalize.srv"

  # ─── Service: 엘레베이터 ───────────────────────
  "srv/CallElevator.srv"
  "srv/PressElevatorButton.srv"

  # ─── Service: AI 모델 관리 ─────────────────────
  "srv/SwitchAIModel.srv"

  # ─── Action: 배달 작업 (Nav2 스타일) ──────────
  "action/DeliverPackage.action"
  "action/GraspObject.action"
  "action/PressButton.action"
  "action/RideElevator.action"

  # ─── Message: 로봇 상태 ───────────────────────
  "msg/RobotStatus.msg"
  "msg/DeliveryTask.msg"
  "msg/SemanticObject.msg"
  "msg/ElevatorStatus.msg"
  "msg/FloorInfo.msg"

  DEPENDENCIES std_msgs geometry_msgs sensor_msgs nav_msgs
)

ament_package()
