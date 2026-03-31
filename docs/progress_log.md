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

## 다음 단계 — Phase 2 (2주차)

### 2주차 계획
- [ ] Unity 다층 환경 구성 (1F 로비, 2F~3F, 엘레베이터)
- [ ] MuJoCo Plugin 설정 (택배 물리, SO-100 URDF)
- [ ] ROS-TCP-Connector 연동
- [ ] 센서 시뮬 구현 (RGB, LiDAR, IMU, GT Pose)
- [ ] 엘레베이터 시뮬 (문 열림/닫힘, 층 이동)
- [ ] `ElevatorStatus` 토픽 발행 구현
- [ ] Sim Server launch 파일

---

## 알려진 이슈 / 결정 사항

| 이슈 | 상태 | 결정 |
|------|------|------|
| LiDAR 선택 | 미결 | RPLIDAR A2 ($100 예산) 권장 |
| ROS2 버전 | 결정 | Humble LTS |
| GPU 서버 스펙 | 미결 | RTX 4090 권장 |
| 엘레베이터 API | 미결 | 물리 모드 우선, API 보조 |
| MJX MJCF XML | Phase 5 | SO-100 MJCF 파일 필요 |
