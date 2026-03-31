# delivery_robot_ros_v4

실내 자율주행 배달 로봇 ROS2 구현 — v4

## 개요
- 하드웨어: BamBot (LeKiwi 옴니3륜 + SO-100 양팔)
- AI: DA3(통합 Depth+Pose), Grounded SAM 2, SALAD+LightGlue, LeRobot ACT
- 네비게이션: Nav2 + MPPI + EKF (DA3 Visual + LiDAR + IMU)
- 제어: MoveIt2 + LeRobot 정책
- 관리: Admin Web (React + FastAPI + PostgreSQL)
- RL 보조: MuJoCo MJX (grasping/pressing 데이터 augmentation)

## 아키텍처
4-Tier 분산 아키텍처:
- **Admin Web Server**: React + FastAPI + PostgreSQL
- **Sim Server**: Unity + MuJoCo + ROS-TCP-Connector
- **GPU Server**: DA3, GSAM2, SALAD+LightGlue, LeRobot 학습
- **Robot Server**: Nav2, MoveIt2, EKF, LeRobot 배포, Behavior Tree

## 구현 로드맵
| Phase | 기간 | 내용 |
|-------|------|------|
| **1. 기반** | 2주 | core/ 인터페이스, ModelFactory, config, Docker |
| **2. 시뮬** | 2주 | Unity 다층 환경, 센서 시뮬, 엘레베이터 |
| **3. Perception** | 3주 | DA3, YOLO-World, GSAM2, SALAD+LightGlue |
| **4. Nav + 다층** | 2주 | Nav2+MPPI, EKF, 다층 맵 전환 |
| **5. 매니퓰레이션** | 3주 | MoveIt2, LeRobot ACT, 버튼 인식/누르기 |
| **6. Admin Web** | 2주 | FastAPI+React, rosbridge, 맵/작업 관리 |
| **7. 배포** | 2주 | HW 셋업, 실환경 테스트 |

## 빠른 시작
```bash
# GPU Server
docker compose -f docker/gpu_server.yml up

# Robot Server
docker compose -f docker/robot_server.yml up

# Admin Web
docker compose -f docker/admin_web.yml up
```

## 디렉토리 구조
```
ros_v4/
├── src/
│   ├── core/           # ABC 인터페이스 + ModelFactory
│   ├── models/         # AI 모델 어댑터 (교체 가능)
│   ├── nodes/          # ROS2 노드 (모델 독립적)
│   ├── robot/          # Nav2, MoveIt2, URDF, 드라이버
│   ├── elevator/       # 엘레베이터 전용 모듈
│   ├── web_bridge/     # rosbridge ↔ Admin Web
│   ├── sim/            # Sim Server 연동
│   └── msgs/           # 커스텀 ROS2 msg/srv
├── config/             # models.yaml, building.yaml 등
├── admin_web/          # React + FastAPI
├── training/
│   ├── lerobot/        # ACT/Diffusion Policy 학습
│   └── rl_augmentation/ # MuJoCo MJX RL 보조 학습
├── docker/             # 서버별 Dockerfile + compose
└── docs/               # 설계 문서
```
