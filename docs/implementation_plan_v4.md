# 실내 자율주행 배달 로봇 — 최종 종합 구현 계획 (v4)

---

## 1. 프로젝트 개요

실내 환경에서 자율주행하며 **택배를 잡아 배달하고, 엘레베이터를 눌러 층간 이동**하는 모바일 매니퓰레이터 로봇.
BamBot(LeRobot 포크) 하드웨어 기반, Unity+MuJoCo 시뮬레이션, AI 기반 맵핑, Nav2 네비게이션, Admin Web 관리 시스템.

### 핵심 차별점
1. **엘레베이터 버튼 누르기** — 비전 기반 인식 + 팔로 물리적 조작
2. **택배 잡기 (Grasping)** — LeRobot ACT/Diffusion Policy 기반 grasping
3. **Admin Web Dashboard** — 맵 관리, 작업 배정, 로봇 모니터링 통합 웹
4. **Plugin Architecture** — AI 모델을 언제든 교체 가능한 에자일 구조

### v4 핵심 변경 사항
| 변경 | 이전 (v3) | v4 |
|------|-----------|-----|
| Depth+Pose | Depth Pro (별도) + DPV-SLAM (별도) | **DA3 하나로 통합** |
| VLA | π0 포함 | **제거** (Admin Web이 Language 역할 대체) |
| 학습 | RL PPO/SAC from scratch | **LeRobot ACT** (텔레오퍼 데모 기반) |

---

## 2. 4-Tier 분산 아키텍처

```mermaid
graph TB
    subgraph AdminWeb["Admin Web"]
        WEB["React + FastAPI\nPostgreSQL"]
    end
    subgraph SimServer["Sim Server - Unity PC"]
        SIM["Unity + MuJoCo\nROS-TCP-Connector"]
    end
    subgraph GPUServer["GPU Server"]
        GPU["DA3 SLAM\nGrounded SAM 2\nSALAD + LightGlue"]
    end
    subgraph RobotServer["Robot Server"]
        ROBOT["Nav2 + MoveIt2\nLeRobot + EKF\nBehavior Tree"]
    end
    WEB <-->|rosbridge WS| ROBOT
    SIM <-->|ROS2 DDS| ROBOT
    SIM <-->|ROS2 DDS| GPU
    ROBOT -->|센서 데이터| GPU
    GPU -->|추론 결과| ROBOT
```

### 서버별 역할

| 서버 | 하드웨어 | 역할 | 핵심 프로세스 |
|------|---------|------|-------------|
| **Admin Web** | Docker (아무 서버) | 맵/작업/로봇 관리 웹 | React, FastAPI, PostgreSQL |
| **Sim Server** | 현재 PC (Unity) | 시뮬 환경, 센서 시뮬, 시각화 | Unity, MuJoCo Plugin, ROS-TCP |
| **GPU Server** | GPU 워크스테이션 | AI 모델 추론 & 학습 | DA3, GSAM2, SALAD, LeRobot 학습 |
| **Robot Server** | Pi5 + (선택)Jetson | 로봇 제어, 센서, Nav2, EKF | ros2_control, Nav2, MoveIt2, LeRobot 배포 |

### 서버 간 통신 토픽

```yaml
# Robot → GPU (센서 데이터)
/camera/image_raw:          sensor_msgs/Image           # ~30Hz
/scan:                      sensor_msgs/LaserScan       # ~10Hz
/imu/data:                  sensor_msgs/Imu             # ~100Hz

# GPU → Robot (AI 추론 결과)
/perception/depth:          sensor_msgs/Image           # ~10-15Hz
/perception/pose:           nav_msgs/Odometry           # ~10-15Hz
/perception/cloud:          sensor_msgs/PointCloud2     # ~5Hz
/perception/intrinsics:     sensor_msgs/CameraInfo      # ~1Hz
/global_loc/pose:           PoseWithCovarianceStamped   # ~1Hz
/semantic/detections:       Detection3DArray            # ~2Hz

# Sim ↔ Robot (시뮬레이션 모드)
/sim/camera/rgb:            sensor_msgs/Image
/sim/scan:                  sensor_msgs/LaserScan
/sim/ground_truth/pose:     geometry_msgs/PoseStamped
/cmd_vel:                   geometry_msgs/Twist
```

---

## 3. 하드웨어

| 컴포넌트 | 스펙 | 서버 | 비고 |
|---------|------|------|------|
| 베이스 | LeKiwi (옴니 3륜) | Robot | BamBot 포크 |
| 매니퓰레이터 | SO-100 x2 (양팔) | Robot | STS3215 서보, LeRobot 호환 |
| RGB 카메라 | USB3 1080p@30fps | Robot | DA3가 intrinsics 자동 추정 |
| LiDAR | TBD (RPLIDAR A1/A2 추천) | Robot | Nav2 costmap 입력 |
| IMU | BNO055 (추천 추가) | Robot | EKF 오도메트리 보정 |
| 온보드 컴퓨트 | Raspberry Pi 5 | Robot | 모터제어 + Nav2 |
| AI 컴퓨트 | GPU 워크스테이션 (RTX 4090+) | GPU | 모든 AI 추론 |
| 시뮬 컴퓨트 | 현재 Unity PC | Sim | Unity + MuJoCo |

> [!TIP]
> **DA3가 카메라 intrinsics를 자동 추정**하므로, 비싼 RGB-D 카메라 대신 일반 USB 카메라만으로 충분합니다.

---

## 4. AI 모델 기술 비교표 (2025~2026 최신)

### 4.1 통합 Depth + Pose (Visual SLAM)

> 기존 Depth 추정과 Visual SLAM을 분리했으나, **DA3** 등 최신 모델은 Depth + Pose를 동시 추정하므로 **통합 모듈**로 운영합니다.

| 모델 | 발표 | Depth | Pose | 캘리브 필요 | FPS | 특징 | 추천 |
|------|------|:---:|:---:|:---:|:---:|------|:---:|
| **DA3 (Depth Anything 3)** | Nov 2025 | ✅ Metric | ✅ | **❌** | ~15 | 단일 모델로 depth+pose+ray 통합, DINOv2 백본, depth-ray prediction | **✅ 1순위** |
| MASt3R-SLAM | CVPR'25 | ✅ Dense | ✅ | **❌** | ~15 | 2-view 3D prior Dense SLAM, graph optimization | **✅ 2순위** |
| VGGT | CVPR'25 Best Paper | ✅ | ✅ | **❌** | 실시간 | Feed-forward, depth+pose+tracks 동시 | 3D 재구성 보조 |
| Spann3R | 2025 | ✅ | ✅ | ❌ | ~10 | Spatial memory transformer, global 좌표 직접 회귀 | 대규모 씬 |
| DPV-SLAM | NeurIPS'24 | ❌ | ✅ | ✅ | ~25 | 경량 SLAM, Loop Closure | 경량 백업 |
| DROID-SLAM Wild | 2026 | ❌ | ✅ | ✅ | ~10 | 동적환경 특화 | 동적씬 |
| ORB-SLAM3 | 2021 | ❌ | ✅ | ✅ | ~30 | 전통 SLAM, 검증됨 | fallback |

**DA3 선택 이유:**
1. **통합 아키텍처**: depth + pose + camera intrinsics를 **하나의 모델**이 한번에 추정
2. **캘리브 불필요**: 카메라 내부 파라미터 자동 추정 → 일반 USB 카메라 OK
3. **입력 유연성**: 단일 이미지, 스테레오, 멀티뷰, 비디오 모두 처리
4. **DINOv2 백본**: 사전학습된 강력한 feature → 실내 환경에서 robust

**운영 모드:**
- **맵핑 모드 (오프라인)**: DA3 full pipeline → dense depth + accurate pose → 3D 맵 생성
- **실시간 주행 모드**: DA3 lightweight inference → depth for costmap + pose for localization
- **Fallback**: DPV-SLAM (GPU 리소스 부족 시)

---

### 4.2 Object Detection & Segmentation

| 모델 | 기능 | Open-vocab | 속도 | 세그멘테이션 | 추적 | 추천 |
|------|------|:---:|------|:---:|:---:|:---:|
| **Grounded SAM 2** | Det + Seg | ✅ | ~0.5s | ⭐⭐⭐⭐⭐ | ✅ | **✅ 정밀 매핑** |
| **YOLO-World** | Det | ✅ | **~15ms** | bbox만 | ❌ | **✅ 실시간** |
| Florence-2 | Multi-task | ✅ | ~0.2s | ⭐⭐⭐ | ❌ | 다목적 |
| SAM 2 | Seg only | ❌ | ~0.1s | ⭐⭐⭐⭐⭐ | ✅ | 마스크 전용 |

> **추천: 2단계** — 실시간(YOLO-World, 15ms) + 정밀(Grounded SAM 2, 텍스트 프롬프트 + 비디오 추적)

---

### 4.3 Visual Place Recognition + Feature Matching

| 모델 | 용도 | 실내 성능 | 속도 | 추천 |
|------|------|:---:|------|:---:|
| **SALAD** | VPR | ⭐⭐⭐⭐⭐ | 빠름 | **✅** |
| AnyLoc | VPR | ⭐⭐⭐ | 중간 | Zero-shot |
| **LightGlue** | Feature Match | ⭐⭐⭐⭐⭐ | 빠름 | **✅ 업계 표준** |
| SuperGlue | Feature Match | ⭐⭐⭐⭐⭐ | 느림 | 레거시 |

> **추천: SALAD + SuperPoint + LightGlue** — 실내 반복 구조에서 높은 Recall

---

### 4.4 Manipulation (LeRobot 기반)

| 방법 | 데이터 | Sim-to-Real Gap | LeRobot 지원 | 추천 |
|------|------|:---:|:---:|:---:|
| **ACT** | 텔레오퍼 10~50개 | **없음** | ✅ 내장 | **✅ 1순위** |
| **Diffusion Policy** | 텔레오퍼 30~100개 | 없음 | ✅ 내장 | **✅ 복잡 조작** |
| RL (PPO/SAC) | 시뮬 자동 | 큼 | 부분 | 시뮬 보조 |

| | ACT | Diffusion Policy |
|--|------|-----------------|
| 추론 속도 | 빠름 (~1ms) | 느림 (~100ms) |
| 필요 데모 수 | 10~30개 | 30~100개 |
| 적합 대상 | 빠른 반복 동작 (잡기) | 복잡한 조작 (정밀 배치) |

---

### 4.5 시뮬레이션 & Nav2

| 플랫폼 | GPU 가속 | 렌더링 | 추천 용도 |
|--------|:---:|:---:|------|
| **Unity + MuJoCo** | CPU 물리 | ✅ 고품질 | **✅ 환경 구축 (Sim Server)** |
| **MuJoCo MJX** | ✅ JAX | ❌ | **✅ RL 보조 학습 (GPU Server)** |

| Nav2 Controller | 동적 장애물 | 옴니 드라이브 | 추천 |
|-----------|:---:|:---:|:---:|
| **MPPI** | ⭐⭐⭐⭐⭐ | ✅ | **✅** |
| DWB | ⭐⭐⭐ | ✅ | 대안 |

---

## 5. 에자일 아키텍처 — Strategy + Plugin 패턴

AI 모델을 **핫스왑** 가능하도록 모든 AI 모듈에 동일한 추상 인터페이스를 적용합니다.

### 5.1 핵심 디자인 패턴

| 패턴 | 역할 | 적용 위치 |
|------|------|---------|
| **Strategy** | ABC 인터페이스로 모델 교체 가능 | `core/interfaces/` |
| **Factory** | YAML → 동적 모델 로드 (`importlib`) | `core/factory.py` |
| **Adapter** | 3rd-party 라이브러리 래핑 | `models/*/` |
| **DI** | ROS Node에 모델 주입 (독립적) | `nodes/` |

### 5.2 DA3 통합 인터페이스

```python
# core/interfaces/unified_slam.py
from abc import ABC, abstractmethod
from dataclasses import dataclass
import numpy as np
from typing import List, Optional

@dataclass
class UnifiedResult:
    depth_map: np.ndarray       # (H, W) meters
    camera_pose: np.ndarray     # (4, 4) SE3
    intrinsics: np.ndarray      # (3, 3) K matrix
    confidence: np.ndarray      # (H, W) 0~1
    point_cloud: Optional[np.ndarray] = None  # (N, 3)
    ray_map: Optional[np.ndarray] = None      # (H, W, 3) DA3 특유

class UnifiedSLAMBase(ABC):
    """depth + pose 통합 모델 인터페이스 (DA3, MASt3R-SLAM, VGGT 등)"""
    @abstractmethod
    def initialize(self, config: dict) -> None: ...
    @abstractmethod
    def process_frame(self, rgb: np.ndarray) -> UnifiedResult: ...
    @abstractmethod
    def process_sequence(self, frames: List[np.ndarray]) -> List[UnifiedResult]: ...
    @abstractmethod
    def get_model_info(self) -> dict: ...
    def cleanup(self) -> None: pass
```

### 전체 인터페이스 목록

```python
# core/interfaces/__init__.py
class UnifiedSLAMBase(ABC): ...      # DA3 등 (depth+pose 통합)
class ObjectDetectorBase(ABC): ...   # YOLO-World 등
class SegmentorBase(ABC): ...        # Grounded SAM 2 등
class PlaceRecognizerBase(ABC): ...  # SALAD 등
class FeatureMatcherBase(ABC): ...   # LightGlue 등
class GraspPlannerBase(ABC): ...     # LeRobot ACT 래핑 등
```

### 5.3 YAML 기반 모델 교체

```yaml
# config/models.yaml — 이 파일만 수정하면 모델 교체!
unified_slam:
  active_model: "da3"              # ← 한 줄만 바꾸면 모델 교체!
  models:
    da3:
      module: "models.slam.da3_adapter"
      class: "DA3Adapter"
      params:
        checkpoint: "/models/da3/weights.pth"
        backbone: "dinov2_large"
        mode: "online"             # "online" (실시간) | "offline" (맵핑)
    mastr_slam:
      module: "models.slam.mastr_slam_adapter"
      class: "MASt3RSLAMAdapter"
    vggt:
      module: "models.slam.vggt_adapter"
      class: "VGGTAdapter"

object_detection:
  active_model: "yolo_world"       # "grounded_sam2" | "florence2"
segmentation:
  active_model: "sam2"
place_recognition:
  active_model: "salad"
feature_matching:
  active_model: "lightglue"
grasp_planning:
  active_model: "lerobot_act"      # "lerobot_diffusion" | "heuristic"
```

### 5.4 ModelFactory + ROS2 노드 (DI)

```python
# core/factory.py
class ModelFactory:
    def __init__(self, config_path: str):
        with open(config_path) as f:
            self.config = yaml.safe_load(f)
    def create(self, module_type: str) -> object:
        cfg = self.config[module_type]
        active = cfg["active_model"]
        model_cfg = cfg["models"][active]
        module = importlib.import_module(model_cfg["module"])
        cls = getattr(module, model_cfg["class"])
        instance = cls()
        instance.initialize(model_cfg.get("params", {}))
        return instance

# nodes/perception_node.py — 모델 독립적
class PerceptionNode(Node):
    def __init__(self):
        super().__init__('perception')
        factory = ModelFactory('/config/models.yaml')
        self.slam = factory.create('unified_slam')  # DA3 or MASt3R-SLAM
        self.sub = self.create_subscription(Image, '/camera/image_raw', self.cb, 10)
        self.pub_depth = self.create_publisher(Image, '/perception/depth', 10)
        self.pub_pose = self.create_publisher(Odometry, '/perception/pose', 10)
    def cb(self, msg):
        rgb = self.bridge.imgmsg_to_cv2(msg)
        result: UnifiedResult = self.slam.process_frame(rgb)  # 어떤 모델이든 동일
        self.pub_depth.publish(self.to_depth_msg(result.depth_map))
        self.pub_pose.publish(self.to_odom_msg(result.camera_pose))
```

### 5.5 어댑터 구현 예시

```python
# models/slam/da3_adapter.py
class DA3Adapter(UnifiedSLAMBase):
    def initialize(self, config: dict) -> None:
        from depth_anything_3 import DA3Model
        self.model = DA3Model.from_pretrained(config["checkpoint"])
        self.model.eval().cuda()
    def process_frame(self, rgb: np.ndarray) -> UnifiedResult:
        with torch.no_grad():
            output = self.model.predict(self._preprocess(rgb))
        return UnifiedResult(
            depth_map=output.depth.cpu().numpy(),
            camera_pose=output.pose.cpu().numpy(),
            intrinsics=output.intrinsics.cpu().numpy(),
            confidence=output.confidence.cpu().numpy(),
            ray_map=output.ray_map.cpu().numpy()
        )
    def get_model_info(self) -> dict:
        return {"name": "DA3", "version": "1.0"}
```

---

## 6. AI Perception Pipeline (GPU Server)

```mermaid
graph TD
    subgraph Input["센서 입력"]
        RGB["RGB Image 30Hz"]
        LIDAR["LiDAR 10Hz"]
    end
    subgraph DA3Module["DA3 통합 모듈"]
        DA3["DA3\nDepth + Pose + Intrinsics"]
        DA3 --> DEPTH_OUT["Dense Depth Map"]
        DA3 --> POSE_OUT["Camera Pose 6-DoF"]
    end
    subgraph MapBuild["맵 생성"]
        BACKPROJ["Back-projection 3D"]
        OCC["2D Occupancy Grid"]
    end
    subgraph Semantic["시멘틱"]
        YOLO["YOLO-World 15ms"]
        GSAM["Grounded SAM 2"]
        DB[("Semantic DB")]
    end
    subgraph Reloc["Relocalization"]
        SALAD_N["SALAD VPR"]
        LG["LightGlue"]
        PNP_N["PnP 6-DoF"]
    end
    RGB --> DA3
    DEPTH_OUT --> BACKPROJ --> OCC
    POSE_OUT --> BACKPROJ
    RGB --> YOLO --> GSAM --> DB
    DEPTH_OUT --> DB
    RGB --> SALAD_N --> LG --> PNP_N
```

### 맵 생성 파이프라인
```
DA3 depth + pose → Back-projection (3D world 좌표) → Voxel Filtering (Open3D, 1cm)
→ 3D Point Cloud 누적 → Z-axis projection → 2D Occupancy Grid → Nav2 map_server
```

### 시멘틱 매핑
1. **YOLO-World** (15ms): 프레임마다 물체 bbox + label
2. **Grounded SAM 2** (~2Hz): 고품질 마스크
3. **CLIP**: 각 물체 → feature embedding
4. **3D 위치**: DA3 depth + pose → world 좌표
5. **Semantic DB 저장**: `{label, position_3d, clip_feature, confidence, floor}`

### Global Localization 전략
1. **1차 (AI)**: SALAD → Top-K 후보 → SuperPoint+LightGlue 매칭 → PnP → 6-DoF 포즈
2. **2차 (Fallback)**: Nav2 AMCL (LiDAR 파티클 필터)
3. **주행 중**: DA3 연속 pose 추정 + EKF 퓨전
4. **트리거**: 로봇 시작, 엘레베이터 하차, pose uncertainty 초과, kidnapped 감지

---

## 7. 네비게이션 (Robot Server — Nav2)

### Nav2 핵심 구성

| 컴포넌트 | 선택 | 이유 |
|---------|------|------|
| Global Planner | **SmacPlanner2D** | 격자 맵, 옴니 로봇 최적 |
| Local Controller | **MPPI** | 동적 환경 최적, 옴니 네이티브, 50Hz+ |
| Localization | **하이브리드** | DA3 Visual + AMCL LiDAR |
| Costmap | **멀티 레이어** | static + LiDAR + depth + semantic |

### MPPI 파라미터 (옴니)

```yaml
controller_server:
  ros__parameters:
    FollowPath:
      plugin: "nav2_mppi_controller::MPPIController"
      motion_model: "Omni"
      batch_size: 2000
      time_steps: 56
      model_dt: 0.05
      vx_max: 0.5
      vy_max: 0.5
      wz_max: 1.9
```

### Costmap 레이어

```yaml
global_costmap:
  plugins:
    - {name: static_layer, type: "StaticLayer"}         # DA3 생성 맵
    - {name: obstacle_layer, type: "ObstacleLayer"}     # LiDAR 실시간
    - {name: depth_layer, type: "custom::DepthLayer"}   # DA3 depth 장애물
    - {name: semantic_layer, type: "custom::SemanticLayer"}  # SAM 물체
    - {name: inflation_layer, type: "InflationLayer"}
```

### EKF 센서 퓨전

```yaml
ekf_filter_node:
  ros__parameters:
    frequency: 50.0
    odom0: /perception/pose     # DA3 Visual Odom (GPU Server)
    imu0:  /imu/data             # IMU (Robot 온보드)
    odom1: /odom/lidar           # LiDAR Odom (rf2o, Robot 온보드)
```

### TF Tree
```
map → odom (EKF) → base_link → lidar_link
                              → camera_link → camera_optical_frame
                              → imu_link
                              → left_arm_base → (6 joints)
                              → right_arm_base → (6 joints)
```

### 다층 맵 전환

```mermaid
sequenceDiagram
    participant BT as Behavior Tree
    participant Map as Floor Map Switcher
    participant Nav as Nav2
    participant Loc as Global Localization

    BT->>Map: SwitchFloor floor=3
    Map->>Nav: /map_server/load_map floor_3
    Nav->>Nav: costmap 갱신
    Map->>Nav: TF odom 리셋
    Map->>Loc: ReLocalize 트리거
    Loc->>Loc: SALAD + LightGlue + PnP
    Loc-->>Nav: 초기 포즈 설정
    Nav-->>BT: 네비게이션 재개
```

### building.yaml (다층 맵 + 엘레베이터)

```yaml
building:
  name: "ABC 오피스"
  floors:
    - id: 1
      name: "1층 로비"
      map_file: "maps/floor_1/occupancy.yaml"
      semantic_file: "maps/floor_1/semantic.json"
      pois:
        - {name: "정문", x: 2.0, y: 1.0, type: "entrance"}
        - {name: "엘레베이터_A", x: 10.0, y: 5.0, type: "elevator"}
        - {name: "택배 보관소", x: 3.0, y: 8.0, type: "pickup"}
    - id: 2
      name: "2층 사무실"
      map_file: "maps/floor_2/occupancy.yaml"
      pois:
        - {name: "엘레베이터_A", x: 10.0, y: 5.0, type: "elevator"}
        - {name: "201호", x: 15.0, y: 3.0, type: "delivery"}
    - id: 3
      name: "3층 사무실"
      map_file: "maps/floor_3/occupancy.yaml"
      pois:
        - {name: "엘레베이터_A", x: 10.0, y: 5.0, type: "elevator"}
        - {name: "302호", x: 20.0, y: 7.0, type: "delivery"}
  elevators:
    - id: "elevator_A"
      floors: [1, 2, 3]
      button_panel: {height_from_ground: 1.1, layout: "vertical"}
      approach_pose:
        floor_1: {x: 9.5, y: 5.0, yaw: 0.0}
        floor_2: {x: 9.5, y: 5.0, yaw: 0.0}
        floor_3: {x: 9.5, y: 5.0, yaw: 0.0}
```

---

## 8. Manipulation (LeRobot + MoveIt2)

### 8.1 LeRobot 통합 전략

| 항목 | LeRobot 활용 | 직접 구현 |
|------|:---:|:---:|
| SO-100 모터 드라이버 | ✅ | — |
| 텔레오퍼레이션 (데모 수집) | ✅ | — |
| ACT / Diffusion Policy 학습 | ✅ | — |
| 학습된 정책 배포 | ✅ | — |
| MoveIt2 팔 경로 계획 | — | ✅ |
| Behavior Tree 통합 | — | ✅ |
| 엘레베이터 버튼 인식 | — | ✅ |
| ROS2 노드 래핑 | — | ✅ |

### LeRobot 데이터 흐름
```
1. 텔레오퍼 데모 수집 (리더-팔로워) → HuggingFace Dataset 포맷
2. 정책 학습 (GPU): lerobot train --policy=act --dataset=택배잡기_v1
3. 정책 배포 (Robot): lerobot deploy → ROS2 action server로 래핑
```

### 역할 분담
```
접근 (Approach):  MoveIt2 — 충돌 회피 경로 계획
잡기 (Grasp):     LeRobot ACT — 학습된 섬세한 grasping 정책
누르기 (Press):   MoveIt2 — 정확한 위치 + force control
배치 (Place):     LeRobot ACT — 부드러운 놓기
```

### 8.2 택배 잡기 파이프라인

```mermaid
graph LR
    subgraph Det["Detection"]
        D1["YOLO-World"] --> D2["SAM 2"] --> D3["DA3 Depth"]
    end
    subgraph Plan["Planning"]
        P1["Grasp Pose\nEstimation"] --> P2[충돌 체크]
    end
    subgraph Exec["Execution"]
        E1["MoveIt2\n접근"] --> E2["LeRobot ACT\n잡기"] --> E3["비전 확인"]
    end
    D3 --> P1
    P2 --> E1
```

### 잡기 대상 & 한계

| 대상 | 크기 | 무게 | SO-100 가능? |
|------|------|------|:---:|
| 소형 봉투 | 20x15x3cm | ~100g | ✅ |
| 소형 박스 | 15x10x8cm | ~200g | ✅ |
| 중형 박스 | 25x20x15cm | ~300g | ⚠️ 한계 |
| 대형 박스 | 40x30x20cm | >500g | ❌ 트레이 필요 |

### 8.3 엘레베이터 버튼 누르기

#### 듀얼 모드

| 모드 | 방식 | 구현 | 우선순위 |
|------|------|------|---------|
| **물리 모드** | 팔로 직접 누르기 | Vision + MoveIt2 | **기본** |
| API 모드 | 컨트롤러 API 호출 | Open-RMF Lift Adapter | 보조 |

#### 파이프라인

```mermaid
graph TD
    A[엘레베이터 앞 도착] --> B["버튼 패널 인식\nYOLO-World"]
    B --> C["타겟 버튼 3D 좌표\nDA3 Depth"]
    C --> D["MoveIt2\n팔 경로 계획"]
    D --> E["End-effector 버튼 앞 5cm"]
    E --> F["누르기 힘 제어"]
    F --> G["LED 변화 감지 확인"]
    G -->|성공| H[완료]
    G -->|실패| D
```

### 8.4 배달 전체 흐름 (Behavior Tree)

```xml
<!-- delivery_task.xml -->
<root main_tree_to_execute="DeliveryTask">
  <BehaviorTree ID="DeliveryTask">
    <Sequence>
      <SubTree ID="PackagePickup"/>     <!-- 택배 잡기 -->
      <Fallback>
        <Condition ID="SameFloor"/>
        <SubTree ID="ElevatorRide"/>    <!-- 엘레베이터 -->
      </Fallback>
      <SubTree ID="PackageDropoff"/>    <!-- 배달 -->
    </Sequence>
  </BehaviorTree>
</root>
```

```mermaid
sequenceDiagram
    participant Web as Admin Web
    participant BT as Behavior Tree
    participant Nav as Nav2
    participant Elev as Elevator
    participant Arm as LeRobot/MoveIt2

    Web->>BT: 배달 작업 생성

    rect rgb(59, 130, 246, 0.1)
        Note over BT,Arm: Phase 1 - 택배 잡기
        BT->>Nav: NavigateToPose 택배위치
        BT->>Arm: LeRobot ACT GraspObject
    end

    rect rgb(234, 179, 8, 0.1)
        Note over BT,Arm: Phase 2 - 엘레베이터
        BT->>Nav: NavigateToPose 엘레베이터
        BT->>Arm: PressCallButton MoveIt2
        BT->>Nav: EnterElevator
        BT->>Arm: PressFloorButton 3F
        BT->>Nav: WaitAndExit
        BT->>Nav: SwitchFloorMap + ReLocalize
    end

    rect rgb(34, 197, 94, 0.1)
        Note over BT,Arm: Phase 3 - 배달
        BT->>Nav: NavigateToPose 302호
        BT->>Arm: PlaceObject
    end

    BT-->>Web: 완료 알림
```

---

## 9. Admin Web Dashboard

### 아키텍처: React + FastAPI + PostgreSQL + rosbridge

```mermaid
graph LR
    subgraph FE["Frontend - React"]
        DASH[Dashboard]
        MAP_E[Map Editor]
        TASK[Task Manager]
        MONITOR[Robot Monitor]
    end
    subgraph BE["Backend - FastAPI"]
        REST_API[REST API]
        WS_HUB[WebSocket Hub]
        ROS_C[ROS Client]
    end
    subgraph DATA["Data"]
        PG[(PostgreSQL)]
        RD[(Redis)]
    end
    FE --> REST_API
    MONITOR --> WS_HUB
    REST_API --> PG
    WS_HUB --> RD
    ROS_C <--> NAV_S[Nav2]
```

### 주요 페이지

| 페이지 | 핵심 기능 | ROS2 연동 |
|--------|---------|----------|
| **Dashboard** | 로봇 상태 총괄, 활성 작업, 알림 | `/robot/status` sub |
| **Map Editor** | 층별 맵 업로드/편집, POI 등록, Nav2 로드 | `/map_server/load_map` srv |
| **Task Manager** | 배달 작업 생성/큐/실시간 추적 | `/delivery/create_task` srv |
| **Robot Monitor** | 카메라 피드, 배터리, 위치, 원격 제어 | WebSocket 스트림 |
| **Elevator Control** | 상태 모니터, 수동 호출 | `/elevator/status` sub |
| **Semantic Browser** | 물체 DB 검색, 3D 위치 확인 | `/semantic_map/query` srv |
| **Model Manager** | AI 모델 교체, 성능 모니터 | models.yaml 수정 |

### 맵 관리 흐름

```mermaid
sequenceDiagram
    participant Admin as Admin Web
    participant API as FastAPI
    participant DB as PostgreSQL
    participant ROS as Map Server
    participant Nav as Nav2

    Admin->>API: POST /api/maps/upload
    API->>DB: 메타데이터 저장
    API-->>Admin: 업로드 완료
    Admin->>API: POST /api/maps/activate floor=1
    API->>ROS: /map_server/load_map
    ROS->>Nav: costmap 갱신
    API-->>Admin: 활성화 완료
```

### API 엔드포인트

```
# Maps
GET/POST   /api/maps                # 맵 CRUD
POST       /api/maps/activate       # Nav2 로드
POST       /api/maps/{id}/pois      # POI 추가

# Tasks
GET/POST   /api/tasks               # 배달 작업 CRUD
PATCH      /api/tasks/{id}/cancel   # 취소
GET        /api/tasks/stats         # 통계

# Robot
GET        /api/robot/status        # 현재 상태
POST       /api/robot/cmd_vel       # 원격 제어

# Elevator
GET        /api/elevator/status     # 상태
POST       /api/elevator/call       # 수동 호출

# Semantic
GET        /api/semantic/search?q=  # 물체 검색

# Models
GET/PUT    /api/models/{type}       # 모델 교체
POST       /api/models/{type}/restart # 노드 재시작
```

### DB 스키마

```python
class FloorMap(Base):
    id, name, floor_number, map_file_path, is_active, pois: List[POI]

class POI(Base):
    id, floor_map_id, name, x, y, poi_type  # "delivery"|"elevator"|"pickup"

class DeliveryTask(Base):
    id, from_floor, from_poi_id, to_floor, to_poi_id
    item_description, status, created_at, completed_at

class SemanticObject(Base):
    id, label, position_x/y/z, floor, confidence
    clip_feature, image_patch_path, last_seen
```

---

## 10. 시뮬레이션 환경 (Sim Server)

### Unity + MuJoCo 환경

| 요소 | 설명 |
|------|------|
| 1F 로비 | 정문, 택배 보관소, 엘레베이터 입구 |
| 엘레베이터 | 문 열림/닫힘, 층 이동, 버튼 패널 |
| 2F~3F | 복도, 사무실, 배달 지점 |
| 택배 | 다양한 크기/형태/무게 (MuJoCo 물리) |
| 동적 요소 | 사람 NPC, 문 열림/닫힘 |

### 센서 시뮬

| 센서 | 토픽 | Hz | 비고 |
|------|------|:---:|------|
| RGB Camera | `/sim/camera/rgb` | 30 | Unity Camera |
| Depth (GT) | `/sim/camera/depth` | 30 | DA3 검증용 |
| LiDAR | `/sim/scan` | 10 | Unity Raycast |
| IMU | `/sim/imu` | 100 | MuJoCo sensor |
| GT Pose | `/sim/ground_truth/pose` | 30 | pose 검증용 |

### 택배 프리셋

```yaml
packages:
  - {name: "small_envelope", size: [0.20, 0.15, 0.03], mass: 0.05}
  - {name: "small_box",      size: [0.15, 0.10, 0.08], mass: 0.15}
  - {name: "medium_box",     size: [0.25, 0.20, 0.15], mass: 0.25}
  - {name: "large_box",      size: [0.40, 0.30, 0.20], mass: 0.50}  # 트레이 필요
```

---

## 11. 전체 디렉토리 구조

```
delivery_robot_ws/
├── src/
│   ├── core/                          # ★ 공통 추상화 계층
│   │   ├── interfaces/                # ABC: UnifiedSLAMBase, ObjectDetectorBase, ...
│   │   ├── factory.py                 # ModelFactory (YAML → 동적 로드)
│   │   ├── datatypes.py               # UnifiedResult 등 공통 데이터
│   │   └── utils/                     # ros_helpers, tf_utils, image_utils
│   │
│   ├── models/                        # ★ AI 모델 어댑터 (교체 가능)
│   │   ├── slam/                      # da3, mastr_slam, vggt, dpv_slam
│   │   ├── detection/                 # yolo_world, grounded_sam2, florence2
│   │   ├── segmentation/             # sam2
│   │   ├── localization/             # salad, lightglue, anyloc
│   │   ├── reconstruction/           # vggt_recon
│   │   └── manipulation/            # lerobot_act, lerobot_diffusion, heuristic
│   │
│   ├── nodes/                         # ★ ROS2 노드 (모델 독립적)
│   │   ├── perception_node.py         # DA3 통합 (depth+pose+cloud)
│   │   ├── object_detection_node.py   # YOLO-World
│   │   ├── semantic_mapping_node.py   # GSAM2 + CLIP → DB
│   │   ├── global_localization_node.py# SALAD + LightGlue → PnP
│   │   ├── map_builder_node.py        # 3D cloud → 2D occupancy
│   │   ├── grasp_planner_node.py      # LeRobot ACT action server
│   │   └── elevator_interaction_node.py
│   │
│   ├── robot/                         # Robot Server 전용
│   │   ├── delivery_robot_description/  # URDF (bambot.urdf.xacro)
│   │   ├── delivery_robot_hardware/     # ros2_control / LeRobot 브릿지
│   │   ├── delivery_robot_nav/          # Nav2 config + BTs + maps/
│   │   │   ├── config/ (nav2, mppi, costmap, amcl)
│   │   │   ├── maps/ (floor_1/, floor_2/, floor_3/)
│   │   │   ├── behavior_trees/ (delivery_task, elevator_ride, pickup, dropoff)
│   │   │   └── launch/
│   │   ├── delivery_robot_ekf/          # EKF config
│   │   ├── delivery_robot_drivers/      # 카메라, LiDAR, IMU
│   │   └── delivery_robot_moveit/       # MoveIt2 (SRDF, kinematics, controllers)
│   │
│   ├── elevator/                      # ★ 엘레베이터 전용
│   │   ├── elevator_manager_node.py   # 상태 머신
│   │   ├── button_detector.py         # YOLO-World 버튼 인식
│   │   ├── button_presser.py          # MoveIt2 누르기
│   │   ├── lift_adapter.py            # Open-RMF (API 모드)
│   │   └── floor_map_switcher.py      # 층 전환
│   │
│   ├── web_bridge/                    # Admin Web ↔ ROS2
│   ├── sim/                           # Sim Server 전용
│   └── msgs/                          # 커스텀 msg/srv
│
├── config/                            # ★ 전역 설정
│   ├── models.yaml                    # AI 모델 선택 (핵심!)
│   ├── building.yaml                  # 건물 구조 (층/엘레베이터/POI)
│   ├── servers.yaml                   # 서버 주소/포트
│   └── robot.yaml                     # 로봇 파라미터
│
├── admin_web/                         # ★ Admin Web
│   ├── frontend/ (React + TypeScript)
│   └── backend/ (FastAPI + PostgreSQL)
│
├── training/                          # 학습 (GPU Server)
│   ├── lerobot/                       # ★ LeRobot 데모 기반
│   │   ├── collect_demos.py           # 텔레오퍼 데모 수집
│   │   ├── train_grasp_act.py         # ACT 학습
│   │   ├── train_button_press.py      # 버튼 누르기 ACT
│   │   └── datasets/                  # HuggingFace 포맷
│   └── rl_augmentation/               # MuJoCo MJX 보조 데이터
│
├── docker/                            # 서버별 Docker
├── docs/                              # 설계 문서
└── tests/                             # unit / integration
```

---

## 12. 구현 로드맵 (~16주)

| Phase | 기간 | 내용 |
|-------|------|------|
| **1. 기반** | 2주 | core/ 인터페이스, ModelFactory, ROS2 ws, Docker, DDS 테스트, config 스키마 확정 |
| **2. 시뮬** | 2주 | Unity 다층 환경, MuJoCo 물리, 센서 시뮬, 엘레베이터 시뮬, 택배 오브젝트 |
| **3. Perception** | 3주 | DA3 어댑터, MASt3R-SLAM 백업, YOLO-World, GSAM2, SALAD+LightGlue, 맵 생성 파이프라인 |
| **4. Nav + 다층** | 2주 | Nav2+MPPI, EKF 퓨전, 다층 맵 전환, Global Localization, AMCL fallback |
| **5. 매니퓰레이션** | 3주 | MoveIt2 설정, LeRobot ACT 데모 수집/학습, 버튼 인식/누르기, E2E 시뮬 테스트 |
| **6. Admin Web** | 2주 | FastAPI+React, rosbridge, 맵 CRUD→Nav2 로드, 작업 생성→BT 실행 |
| **7. 배포** | 2주 | HW 셋업, 실환경 매핑, 실제 테스트 (택배/엘레베이터/배달), 벤치마크 |

---

## 13. 검증 계획

### 시뮬레이션

| 지표 | 목표 |
|------|------|
| DA3 Depth AbsRel | < 0.05 |
| DA3 Pose ATE | < 5cm |
| 맵 Occupancy IoU | > 0.85 |
| 물체 탐지 P/R | P>0.9 R>0.8 |
| 시멘틱 3D 위치 오차 | < 20cm |
| Relocalization 성공률 | > 95% |
| 택배 Grasping 성공률 | > 85% |
| 버튼 누르기 성공률 | > 90% |
| E2E 다층 배달 성공률 | > 75% |

### 실제 로봇
- DA3 실내 매핑 → 네비게이션 가능한 맵 생성
- Kidnapped robot → 30초 내 relocalization
- 동적 환경 (사람) 네비게이션 → 충돌 없이 도달
- 택배 잡기 (봉투, 소형 박스) → 3/3 성공
- 실제 엘레베이터 → 호출→탑승→층선택→하차
- 3개 층 연속 배달 → 성공률 >66%
- Admin Web 원격 운영 → 정상 동작

---

## 14. Open Questions

> [!IMPORTANT]
> 1. **엘레베이터 API 접근 가능?** — API 가능하면 안정성↑, 아니면 물리 모드 전용
> 2. **택배 크기/무게** — SO-100 payload ~300g, 초과 시 트레이/카트 방식
> 3. **LeKiwi 구동 방식** — 옴니 3륜 유지? differential?
> 4. **LiDAR** — 2D RPLIDAR A1(~$100) vs 3D Livox(~$400)?
> 5. **GPU Server 스펙** — RTX 3090/4090/A100?
> 6. **ROS2 버전** — Humble(LTS) vs Jazzy?
> 7. **Admin Web 스택** — React+FastAPI OK?
> 8. **건물 층 수 / 엘레베이터 개수**
