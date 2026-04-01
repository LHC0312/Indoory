# 구현 진행 기록 (ros_v4)

---

## Phase 1 — 기반 구축 (1주차)
**기간**: 2026-03-31 ~

### 완료 항목

#### 2026-03-31
- [x] 프로젝트 디렉토리 구조 생성 (`delivery_robot_ws/` → `ros_v4/`)
- [x] Git 초기화 (main 브랜치)
- [x] `.gitignore` 설정 (모델 가중치, 빌드 결과물 제외)
- [x] `README.md` 작성

**core/ 인터페이스 (Strategy 패턴)**
- [x] `UnifiedSLAMBase` + `UnifiedResult` — DA3, MASt3R-SLAM, VGGT 교체 인터페이스
  - `to_point_cloud()` back-projection 기본 구현 포함
  - `get_pose_covariance()` EKF 연동용
- [x] `ObjectDetectorBase` + `Detection2D/3D` — YOLO-World, GSAM2 교체 인터페이스
  - `detect_3d()` depth+intrinsics → 3D 위치 기본 구현 포함
- [x] `SegmentorBase` + `SegmentResult` — Grounded SAM 2, SAM 2
- [x] `PlaceRecognizerBase` + `PlaceMatch` — SALAD, AnyLoc
- [x] `FeatureMatcherBase` + `MatchResult` — LightGlue
  - `estimate_pose_pnp()` PnP RANSAC 기본 구현 포함
- [x] `GraspPlannerBase` + `GraspPose/Result` — LeRobot ACT, RL SAC
  - `GraspAction` enum (GRASP/PLACE/PRESS/HANDOVER)
  - `get_rl_augmented()` RL 증강 정책 여부
- [x] `datatypes.py` — RobotState, DeliveryTask, SemanticObject, BuildingMap, POI, ElevatorInfo
- [x] `utils/` — image_utils, tf_utils, ros_helpers

**ModelFactory**
- [x] `core/factory.py` — YAML 기반 동적 모델 로드
  - `create()`, `switch_model()` (런타임 교체), `cleanup_all()`
  - Admin Web Model Manager 연동 지원

**YAML 설정**
- [x] `config/models.yaml` — 6개 모듈 × 복수 모델 설정
  - DA3, MASt3R-SLAM, VGGT, DPV-SLAM, ORB-SLAM3
  - YOLO-World, Grounded SAM 2
  - SAM 2, Grounded SAM 2 Seg
  - SALAD, AnyLoc
  - LightGlue + SuperPoint
  - LeRobot ACT, Diffusion Policy, Heuristic, RL SAC
- [x] `config/building.yaml` — 3층 건물, 엘레베이터 A, POI 전체
- [x] `config/servers.yaml` — Robot/GPU/Sim/AdminWeb 서버 주소
- [x] `config/robot.yaml` — LeKiwi, SO-100, 센서, EKF 파라미터

**ROS2 노드 스켈레톤**
- [x] `src/msgs/` — 커스텀 msg/srv/action 정의
  - Msg: RobotStatus, DeliveryTask, SemanticObject, ElevatorStatus
  - Srv: CreateDeliveryTask, SwitchFloor, GlobalLocalize, SwitchAIModel
  - Action: DeliverPackage, GraspObject, RideElevator
- [x] `src/nodes/perception_node.py` — DA3 통합 노드 (depth+pose+cloud 발행)
- [x] `src/nodes/object_detection_node.py` — YOLO-World 탐지 노드
- [x] `src/nodes/global_localization_node.py` — SALAD+LightGlue Global Loc
- [x] `src/nodes/grasp_planner_node.py` — LeRobot ACT Action Server
- [x] `src/elevator/elevator_manager_node.py` — 엘레베이터 상태 머신
- [x] `src/elevator/button_detector.py` — 버튼 3D 위치 탐지
- [x] `src/elevator/floor_map_switcher.py` — 층 전환 파이프라인

**RL Augmentation (training/rl_augmentation/)**
- [x] `envs/base_env.py` — MuJoCo MJX 환경 베이스 (도메인 랜덤화)
- [x] `envs/grasp_env.py` — 택배 잡기 환경 + 버튼 누르기 환경
  - Reward shaping: approach + lift + success + energy penalty
  - Domain rand: 물체 위치/크기, 마찰, 조명, 카메라 노이즈
- [x] `policies/sac_policy.py` — SAC 정책 (PyTorch / JAX 지원)
- [x] `train_rl.py` — RL 학습 메인 스크립트
- [x] `collect_rl_demos.py` — RL 궤적 → LeRobot Dataset 변환
- [x] `configs/sac_grasp.yaml`, `sac_press.yaml`

**Docker**
- [x] `docker/gpu_server.Dockerfile` — CUDA 12.1 + ROS2 Humble + AI 의존성
- [x] `docker/robot_server.Dockerfile` — Nav2, MoveIt2, EKF
- [x] `docker/admin_web.Dockerfile` — FastAPI
- [x] `docker/docker-compose.yml` — 전체 스택 (GPU+Web+DB+Redis)
- [x] `docker/init.sql` — PostgreSQL 스키마

---

## Phase 2 — 시뮬 인프라 (2주차)
**기간**: 2026-03-31 ~

### 완료 항목

#### 2026-03-31

**Robot Description (URDF)**
- [x] `src/robot/delivery_robot_description/urdf/lekiwi_base.urdf.xacro`
  - LeKiwi 옴니 3-wheel base (base_link, 3× omni wheel joint, lidar/imu mount)
  - base_footprint → base_link TF (Nav2 용)
- [x] `src/robot/delivery_robot_description/urdf/so100_arm.urdf.xacro`
  - SO-100 6-DOF 매크로 (`so100_arm`) — shoulder_pan/lift, elbow_flex, wrist_flex/roll, gripper
  - 툴 프레임 (tool_link), 손목 카메라 마운트
- [x] `src/robot/delivery_robot_description/urdf/bambot.urdf.xacro`
  - LeKiwi + torso + camera_link + left/right SO-100 조립
  - camera_optical_frame (ROS 관례 좌표계)
- [x] `launch/robot_description.launch.py` — robot_state_publisher + joint_state_publisher

**Sim Bridge (src/sim/)**
- [x] `sensor_bridge_node.py` — Unity → ROS 토픽 리맵핑
  - `/sim/camera/rgb` → `/camera/image_raw`
  - `/sim/scan` → `/scan`
  - `/sim/imu` → `/imu/data`
  - `/sim/ground_truth/pose` → `/sim/gt_pose`
  - stamp 갱신 처리
- [x] `elevator_sim_node.py` — 엘레베이터 상태 머신
  - 상태: IDLE→DOOR_OPENING→WAITING→DOOR_CLOSING→MOVING→ARRIVED
  - `/elevator/call_floor` (Int32) 수신 → 층 이동 시뮬
  - `/sim/elevator/door_cmd` (Bool) → Unity 문 애니메이션 트리거
  - `/elevator/status` (JSON String), `/elevator/arrived` 발행
- [x] `package_sim_node.py` — 택배 오브젝트 관리
  - 프리셋 4종 (소형봉투/소형박스/중형박스/대형박스)
  - 스폰/삭제 서비스 + Unity PoseArray 동기화
  - 초기 배치: 1F 택배 보관소에 소형박스 2개
- [x] `ros_tcp_config.py` — ROS-TCP-Connector 토픽/서비스 레지스트리
- [x] `launch/sim_server.launch.py` — ros_tcp_endpoint + 브릿지 + 시뮬 노드 통합 런치

**Nav2 설정 (src/robot/delivery_robot_nav/)**
- [x] `config/nav2_params.yaml`
  - MPPI Controller (Omni motion model, batch=2000, steps=56)
  - SmacPlanner2D (전역 경로)
  - 로컬 costmap: LiDAR obstacle + depth voxel + inflation
  - 글로벌 costmap: static + obstacle + inflation
  - AMCL: OmniMotionModel, 1000~2000 particles
- [x] `behavior_trees/delivery_task.xml` — 메인 BT
  - PackagePickup: NavigateToPose → DetectPackage → GraspObject
  - ElevatorRide: 버튼 감지→누르기→탑승→층 선택→하차→맵전환→Re-loc
  - PackageDropoff: NavigateToPose → PlaceObject → 완료 알림
- [x] `behavior_trees/elevator_ride.xml` — 엘레베이터 단독 BT
- [x] `launch/nav2.launch.py` — 전체 Nav2 스택 런치
- [x] `launch/robot_server.launch.py` — Robot Server 통합 런치

**EKF (src/robot/delivery_robot_ekf/)**
- [x] `config/ekf_params.yaml`
  - odom0: DA3 Visual Odometry `/perception/pose` (x,y,z 퓨전)
  - odom1: rf2o LiDAR Odometry `/odom/lidar` (vx,vy,vyaw 퓨전)
  - imu0: BNO055 `/imu/data` (각속도 + 선가속도 퓨전)
  - 50Hz, 3D mode (엘레베이터 고려), gravity 제거
- [x] `launch/ekf.launch.py` — rf2o + ekf_node

**MJCF (training/rl_augmentation/envs/mjcf/)**
- [x] `bambot.xml` — BamBot 전체 MJCF
  - freejoint base, 3-wheel velocity actuator
  - left/right SO-100 (motor actuator, 13 DOF total)
  - 카메라, force/touch 센서
- [x] `packages.xml` — 택배 4종 + 배달 목표 site
- [x] `elevator_env.xml` — 엘레베이터 씬
  - 내부 벽/문/바닥, 슬라이딩 도어 joint
  - 버튼 패널 (1F/2F/3F/호출) + 외부 호출 패널
  - 버튼 press joint (slide, stiffness) + touch 센서

---

## 다음 단계 — Phase 3 (3주차~5주차)

### 3주차 계획
- [ ] DA3 어댑터 구현 (`src/models/slam/da3_adapter.py`)
- [ ] MASt3R-SLAM 백업 어댑터
- [ ] YOLO-World 어댑터 (`src/models/detection/`)
- [ ] Grounded SAM 2 어댑터 (`src/models/segmentation/`)
- [ ] SALAD + LightGlue 어댑터 (`src/models/localization/`)
- [ ] 맵 생성 파이프라인 (3D point cloud → 2D occupancy)
- [ ] `src/nodes/semantic_mapping_node.py`, `map_builder_node.py`

---

## 알려진 이슈 / 결정 사항

| 이슈 | 상태 | 결정 |
|------|------|------|
| LiDAR 선택 | 미결 | RPLIDAR A2 ($100 예산) 권장 |
| ROS2 버전 | 결정 | Humble LTS |
| GPU 서버 스펙 | 미결 | RTX 4090 권장 |
| 엘레베이터 API | 미결 | 물리 모드 우선, API 보조 |
| MJX MJCF XML | Phase 5 | SO-100 MJCF 파일 필요 |
