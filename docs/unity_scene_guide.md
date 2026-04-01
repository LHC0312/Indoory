# Unity 씬 구성 가이드 — BamBot 실내 배달 로봇 시뮬레이션

> **프로젝트**: 실내 자율주행 배달 로봇 시뮬레이션 (ros_v4)
> **로봇**: BamBot (LeKiwi 옴니 3-wheel + SO-100 양팔)
> **스택**: Unity 2022 LTS + MuJoCo Unity Plugin + ROS-TCP-Connector + ROS2 Humble
> **작성일**: 2026-03-31
> **예상 총 구현 시간**: 약 40~60시간 (숙련 Unity 개발자 기준)

---

## 목차

1. [환경 요구사항](#1-환경-요구사항)
2. [프로젝트 초기 설정](#2-프로젝트-초기-설정)
3. [씬 계층 구조 (Hierarchy)](#3-씬-계층-구조-hierarchy)
4. [건물 모델링 가이드](#4-건물-모델링-가이드)
5. [로봇 GameObject 설정](#5-로봇-gameobject-설정)
6. [센서 시뮬레이션 구현](#6-센서-시뮬레이션-구현)
7. [엘레베이터 구현](#7-엘레베이터-구현)
8. [택배 오브젝트 구현](#8-택배-오브젝트-구현)
9. [ROS 컴포넌트 연결 체크리스트](#9-ros-컴포넌트-연결-체크리스트)
10. [테스트 절차](#10-테스트-절차)
11. [Nav2 맵과 동기화](#11-nav2-맵과-동기화)
12. [동적 요소 — 사람 NPC](#12-동적-요소--사람-npc)
13. [트러블슈팅](#13-트러블슈팅)

---

## 1. 환경 요구사항

**예상 소요 시간: 30분**

### 1.1 Unity 버전

| 항목 | 권장 사양 |
|------|----------|
| Unity Editor | **2022.3 LTS** (2022.3.20f1 이상) |
| Render Pipeline | **URP (Universal Render Pipeline)** — Depth Buffer 접근에 필수 |
| Scripting Backend | **Mono** (IL2CPP는 ROS-TCP-Connector와 호환 문제 발생 가능) |
| API Compatibility Level | **.NET Standard 2.1** |

> **주의**: Unity 6 (6000.x)는 MuJoCo Unity Plugin과 호환성이 검증되지 않았으므로 2022.3 LTS를 사용합니다.

### 1.2 필수 패키지

| 패키지 | 버전 | 출처 | 역할 |
|--------|------|------|------|
| ROS-TCP-Connector | **v0.7.0** | Unity Package Manager (git URL) | ROS2 ↔ Unity 브리지 |
| MuJoCo Unity Plugin | **3.x** | GitHub: google-deepmind/mujoco | 물리 시뮬레이션 |
| NavMesh Components | 내장 | Unity Registry | NPC 길 찾기 |
| Cinemachine | 2.x | Unity Registry | 카메라 (선택) |
| TextMeshPro | 내장 | Unity Registry | UI 텍스트 |

#### ROS-TCP-Connector 설치 URL
```
https://github.com/Unity-Technologies/ROS-TCP-Connector.git?path=/com.unity.robotics.ros-tcp-connector#v0.7.0
```

#### MuJoCo Unity Plugin 설치 URL
```
https://github.com/google-deepmind/mujoco.git?path=unity#3.2.3
```

### 1.3 ROS 측 환경

| 항목 | 버전 |
|------|------|
| OS | Ubuntu 22.04 |
| ROS | ROS2 Humble |
| ROS-TCP-Endpoint | v0.6.0 이상 |
| Python | 3.10 |

```bash
# ROS-TCP-Endpoint 설치 (Robot Server 또는 Sim Server에서)
cd ~/ros2_ws/src
git clone https://github.com/Unity-Technologies/ROS-TCP-Endpoint.git
cd ..
rosdep install --from-paths src --ignore-src -r -y
colcon build --packages-select ros_tcp_endpoint
source install/setup.bash
```

### 1.4 하드웨어 권장 사양 (Sim Server — 192.168.1.30)

| 항목 | 최소 | 권장 |
|------|------|------|
| CPU | 8코어 | 12코어 이상 |
| RAM | 16GB | 32GB |
| GPU | GTX 1080 | RTX 3080 이상 |
| 저장소 | 50GB 여유 | SSD 권장 |

---

## 2. 프로젝트 초기 설정

**예상 소요 시간: 1~2시간**

### 2.1 Unity 프로젝트 생성

1. Unity Hub → **New Project** → **3D (URP)** 템플릿 선택
2. 프로젝트 이름: `BamBotSim`
3. 저장 위치: `/home/haechan/ros_v4/sim/` (또는 Windows라면 적절한 경로)

### 2.2 URP 설정

`Edit → Project Settings → Graphics`에서 URP Asset이 설정되어 있는지 확인.

**URP Asset 설정 (Inspector)**:
- Depth Texture: **체크** (Depth Camera에 필수)
- Opaque Texture: **체크**
- MSAA: **None** (Depth shader와 충돌 방지)

### 2.3 패키지 설치 순서

```
Window → Package Manager → + → Add package from git URL
```

설치 순서를 반드시 지킬 것:
1. ROS-TCP-Connector (먼저 설치해야 메시지 타입 생성 가능)
2. MuJoCo Unity Plugin
3. NavMesh Components (Unity Registry에서)

### 2.4 ROS 메시지 타입 생성

ROS-TCP-Connector 설치 후, 필요한 메시지 타입을 C# 클래스로 생성합니다.

```
Robotics → Generate ROS Messages...
```

**ROS 패키지 경로** (`~/ros2_ws/src`에서 선택):
- `sensor_msgs` (Image, LaserScan, Imu, JointState, CameraInfo)
- `geometry_msgs` (Twist, PoseStamped, PoseArray)
- `std_msgs` (String, Bool)
- `nav_msgs` (Odometry — 선택)

생성된 파일은 `Assets/RosMessages/` 폴더에 저장됩니다.

### 2.5 ROS-TCP 연결 설정

```
Robotics → ROS Settings
```

**설정값** (`config/servers.yaml` 기준):

| 항목 | 값 |
|------|---|
| ROS IP Address | `192.168.1.10` (Robot Server) |
| ROS Port | `10000` |
| Protocol | ROS2 |
| Show HUD | **체크** (디버깅 중 연결 상태 확인) |

> **팁**: 로컬 테스트 시 `127.0.0.1`로 변경. IP는 스크립트에서도 런타임에 변경 가능합니다.

`ROSConnectionPrefab`을 씬에 드래그하거나, 아래 코드로 런타임 설정:

```csharp
// Assets/Scripts/ROS/ROSManager.cs
using Unity.Robotics.ROSTCPConnector;
using UnityEngine;

public class ROSManager : MonoBehaviour
{
    [Header("ROS Connection")]
    [SerializeField] private string rosIP = "192.168.1.10";
    [SerializeField] private int rosPort = 10000;

    void Awake()
    {
        var connector = ROSConnection.GetOrCreateInstance();
        connector.RosIPAddress = rosIP;
        connector.RosPort = rosPort;
        Debug.Log($"[ROSManager] Connecting to {rosIP}:{rosPort}");
    }
}
```

### 2.6 레이어 및 태그 설정

`Edit → Project Settings → Tags and Layers`에 다음 항목 추가:

**Tags**:
- `Robot`
- `Package` (택배)
- `Elevator`
- `NPC`
- `DeliveryPoint`
- `ElevatorButton`

**Layers**:
- Layer 8: `Robot`
- Layer 9: `Package`
- Layer 10: `Building`
- Layer 11: `NPC`
- Layer 12: `Sensor` (센서 전용, 카메라 컬링 마스크용)

### 2.7 Physics 설정

`Edit → Project Settings → Physics`:

| 항목 | 값 | 이유 |
|------|---|------|
| Default Solver Iterations | **10** | 관절 안정성 |
| Default Solver Velocity Iterations | **10** | 관절 안정성 |
| Gravity | Y: **-9.81** | 기본값 유지 |
| Default Contact Offset | **0.01** | 정밀 충돌 |
| Queries Hit Backfaces | **체크** | LiDAR Raycast |

---

## 3. 씬 계층 구조 (Hierarchy)

**예상 소요 시간: 30분 (구조 설계)**

아래 계층 구조를 기준으로 씬을 구성합니다. 들여쓰기가 자식 관계를 나타냅니다.

```
Scene: BamBotSim
│
├── [Managers]                          ← 씬 매니저 모음 (Empty GameObject)
│   ├── ROSManager                      ← ROSConnection 설정
│   ├── SimulationManager               ← 전체 시뮬 상태 관리
│   ├── PackageManager                  ← 택배 Spawn/Remove 관리
│   └── ElevatorManager                 ← 엘레베이터 상태 관리
│
├── [Lighting]                          ← 조명
│   ├── DirectionalLight
│   ├── AmbientLight_1F
│   ├── AmbientLight_2F
│   └── AmbientLight_3F
│
├── [Building]                          ← 건물 전체
│   ├── Floor_1                         ← 1층 로비
│   │   ├── Structure                   ← 벽, 바닥, 천장 (Static)
│   │   │   ├── Walls
│   │   │   ├── Floor
│   │   │   ├── Ceiling
│   │   │   └── Doors
│   │   ├── Furniture                   ← 가구 (Static)
│   │   │   ├── ReceptionDesk
│   │   │   ├── PackageStorage          ← 택배 보관소 (x=3, y=8)
│   │   │   └── ChargingStation         ← 충전소 (x=1, y=1.5)
│   │   ├── POI_Markers                 ← 네비게이션 마커 (Gizmo용)
│   │   │   ├── POI_Entrance            ← (x=2, y=1)
│   │   │   ├── POI_PackagePickup       ← (x=3, y=8)
│   │   │   └── POI_ElevatorA_1F        ← (x=10, y=5)
│   │   └── NavMesh_1F                  ← NavMesh Surface
│   │
│   ├── Floor_2                         ← 2층 사무실
│   │   ├── Structure
│   │   ├── Offices
│   │   │   ├── Office_201              ← 배달지점 (x=15, y=3)
│   │   │   ├── Office_202              ← (x=18, y=3)
│   │   │   └── MeetingRoom_2A          ← (x=12, y=10)
│   │   ├── POI_Markers
│   │   │   ├── POI_ElevatorA_2F        ← (x=10, y=5)
│   │   │   └── POI_Room201
│   │   └── NavMesh_2F
│   │
│   ├── Floor_3                         ← 3층 사무실
│   │   ├── Structure
│   │   ├── Offices
│   │   │   ├── Office_301              ← (x=14, y=3)
│   │   │   ├── Office_302              ← 배달지점 (x=20, y=7)
│   │   │   └── ExecutiveSuite          ← (x=22, y=12)
│   │   ├── POI_Markers
│   │   │   ├── POI_ElevatorA_3F        ← (x=10, y=5)
│   │   │   └── POI_Room302
│   │   └── NavMesh_3F
│   │
│   └── Elevator_A                      ← 엘레베이터 A
│       ├── ElevatorCabin               ← 실제 이동하는 캐빈
│       │   ├── CabinWalls
│       │   ├── CabinFloor
│       │   ├── DoorLeft                ← Animator 제어
│       │   ├── DoorRight               ← Animator 제어
│       │   └── InteriorPanel           ← 내부 버튼 패널
│       ├── ButtonPanel_1F              ← 외부 호출 버튼 (높이 1.1m)
│       ├── ButtonPanel_2F
│       └── ButtonPanel_3F
│
├── [Robot]                             ← BamBot
│   ├── BamBot_Root                     ← Rigidbody / ArticulationBody 루트
│   │   ├── Base                        ← LeKiwi 베이스
│   │   │   ├── Wheel_Front             ← 앞 바퀴
│   │   │   ├── Wheel_BackLeft          ← 왼쪽 뒷바퀴
│   │   │   └── Wheel_BackRight         ← 오른쪽 뒷바퀴
│   │   ├── LeftArm                     ← SO-100 왼팔 (6DOF)
│   │   │   ├── LeftArm_Link1
│   │   │   ├── LeftArm_Link2
│   │   │   ├── LeftArm_Link3
│   │   │   ├── LeftArm_Link4
│   │   │   ├── LeftArm_Link5
│   │   │   ├── LeftArm_Link6
│   │   │   └── LeftArm_EE             ← End Effector
│   │   ├── RightArm                    ← SO-100 오른팔 (6DOF)
│   │   │   └── [동일 구조]
│   │   └── SensorRig                  ← 센서 마운트
│   │       ├── RGB_Camera             ← Camera 컴포넌트
│   │       ├── Depth_Camera           ← 두 번째 카메라 (depth shader)
│   │       ├── LiDAR                  ← Raycast 기반
│   │       └── IMU                    ← 가속도/자이로 시뮬
│   │
│   └── ROS_Scripts                    ← 빈 GameObject (ROS 스크립트 모음)
│       ├── CmdVelSubscriber
│       ├── JointStateSubscriber
│       ├── ImagePublisher_RGB
│       ├── ImagePublisher_Depth
│       ├── CameraInfoPublisher
│       ├── LaserScanPublisher
│       ├── ImuPublisher
│       └── GroundTruthPosePublisher
│
├── [Packages]                          ← 런타임 Spawn될 택배들 (초기 비어있음)
│
├── [NPCs]                              ← 사람 NPC
│   ├── NPC_01
│   └── NPC_02
│
└── [Debug]                             ← 개발 중 디버깅 도구
    ├── ROSStatusHUD
    └── GroundTruthVisualizer
```

---

## 4. 건물 모델링 가이드

**예상 소요 시간: 8~12시간**

### 4.1 좌표계 규약

Unity와 ROS의 좌표계가 다르므로 반드시 일관된 규약을 정합니다.

| 항목 | Unity | ROS (REP-103) |
|------|-------|---------------|
| Forward | +Z | +X |
| Left | +X | +Y |
| Up | +Y | +Z |

**변환 규칙**: `config/building.yaml`의 `(x, y)` 좌표 → Unity `(x, 0, y)`로 매핑. 즉, Nav2 맵의 x축 = Unity X축, Nav2 맵의 y축 = Unity Z축.

> 이 규약을 씬 전체에 일관되게 적용하면 Nav2 맵과의 좌표 변환이 단순해집니다.

### 4.2 건물 전체 치수

`building.yaml`과 POI 좌표 기반 추정 치수:

| 층 | 가로 (X) | 세로 (Z) | 층고 (Y) | 설명 |
|----|----------|----------|----------|------|
| 1F | 25m | 15m | 3.5m | 로비 (넓은 오픈 공간) |
| 2F | 25m | 15m | 3.0m | 사무실 |
| 3F | 25m | 15m | 3.0m | 사무실 |
| 엘레베이터 | 2m | 2m | — | x=10, z=5 위치 |

### 4.3 1층 로비 레이아웃

```
Z(y)
^
15 |
   |
10 |                 [PackageStorage]
   |  [Charging]     x=3, z=8
8  |  x=1, z=1.5
   |
5  |                             [Elevator_A]
   |                              x=10, z=5
   |
1  | [Entrance]
   | x=2, z=1
0  +---------------------------------> X(x)
   0    2    4    6    8    10   12
```

**1층 GameObject 생성 순서:**

```
1. Floor_1/Structure/Floor
   - Scale: (25, 0.2, 15)
   - Position: (12.5, -0.1, 7.5)
   - Material: Lobby_Floor

2. Floor_1/Structure/Walls (4면)
   - 각 벽을 Cube로 생성
   - 벽 두께: 0.2m
   - Static: 체크 (Navigation Static 포함)

3. Floor_1/Structure/Ceiling
   - Scale: (25, 0.2, 15)
   - Position: (12.5, 3.5, 7.5)

4. Floor_1/Furniture/PackageStorage
   - 위치: (3, 0, 8)  ← 택배 보관소
   - 선반 구조물로 모델링
   - Collider 추가

5. Floor_1/Furniture/ChargingStation
   - 위치: (1, 0, 1.5)
```

### 4.4 2층 사무실 레이아웃

```
Z(y)
^
15 |
   |
10 |         [MeetingRoom_2A]
   |          x=12, z=10
   |
5  |                             [Elevator_A_2F]
   |                              x=10, z=5
3  |                    [201호]           [202호]
   |                    x=15, z=3         x=18, z=3
0  +---------------------------------> X(x)
```

**2층 배치 시 주의사항:**
- 2층 바닥 Y 위치: `3.5 + 0.2 = 3.7m` (1층고 + 바닥 두께)
- 엘레베이터 샤프트 구멍: `(10, 3.7, 5)` 위치에 2×2m 구멍

### 4.5 3층 사무실 레이아웃

```
Z(y)
^
15 |
   |
12 |                                 [ExecutiveSuite]
   |                                  x=22, z=12
7  |                           [302호]
   |                            x=20, z=7
5  |                             [Elevator_A_3F]
   |                              x=10, z=5
3  |             [301호]
   |              x=14, z=3
0  +---------------------------------> X(x)
```

**3층 배치:**
- 3층 바닥 Y 위치: `3.7 + 3.0 + 0.2 = 6.9m`

### 4.6 POI 마커 GameObject 생성

POI는 실제 물리 오브젝트 없이 위치 정보만 가집니다. Editor에서는 Gizmo로 표시합니다.

```csharp
// Assets/Scripts/Building/POIMarker.cs
using UnityEngine;

public class POIMarker : MonoBehaviour
{
    public enum POIType { Entrance, Elevator, Pickup, Delivery, Charging }

    [Header("POI Info")]
    public string poiName;
    public POIType poiType;
    public float yaw; // radians

    void OnDrawGizmos()
    {
        Color c = poiType switch
        {
            POIType.Elevator  => Color.yellow,
            POIType.Pickup    => Color.cyan,
            POIType.Delivery  => Color.green,
            POIType.Charging  => Color.blue,
            _                 => Color.white
        };
        Gizmos.color = c;
        Gizmos.DrawSphere(transform.position, 0.15f);
        Gizmos.DrawRay(transform.position,
            new Vector3(Mathf.Cos(yaw), 0, Mathf.Sin(yaw)) * 0.5f);

#if UNITY_EDITOR
        UnityEditor.Handles.Label(transform.position + Vector3.up * 0.3f, poiName);
#endif
    }
}
```

**POI 배치 예시** (1층):

| GameObject 이름 | Position (Unity X, Y, Z) | yaw | Type |
|----------------|--------------------------|-----|------|
| POI_Entrance | (2, 0, 1) | 0.0 | Entrance |
| POI_ElevatorA_1F | (10, 0, 5) | 1.5708 | Elevator |
| POI_PackagePickup | (3, 0, 8) | 0.0 | Pickup |
| POI_ChargingStation | (1, 0, 1.5) | 3.1416 | Charging |

### 4.7 Static Batching 설정

건물 구조물은 모두 Static으로 설정하여 렌더링 성능을 높입니다.

1. `[Building]` 최상위 GameObject 선택
2. Inspector → **Static** 드롭다운 → 모두 체크
3. `Window → AI → Navigation → Bake` 로 NavMesh 굽기

---

## 5. 로봇 GameObject 설정

**예상 소요 시간: 6~10시간**

### 5.1 물리 엔진 선택: Rigidbody vs ArticulationBody

| 방식 | 장점 | 단점 | 권장 상황 |
|------|------|------|----------|
| **Rigidbody** | 설정 단순, MuJoCo Plugin과 병용 용이 | 관절 정확도 낮음 | 베이스 이동, 빠른 프로토타입 |
| **ArticulationBody** | 관절 물리 정확, 안정적 | 설정 복잡 | 팔 매니퓰레이터 정확 시뮬 |

**권장 구성**: 베이스는 Rigidbody, 팔은 ArticulationBody.

> MuJoCo Plugin을 사용하는 경우, MuJoCo가 물리를 담당하므로 Unity의 Rigidbody는 `Is Kinematic = true`로 설정하고 MuJoCo 결과를 Transform에 복사하는 방식을 사용합니다.

### 5.2 베이스 (LeKiwi 옴니 3-wheel) 설정

**BamBot_Root 설정:**

```
GameObject: BamBot_Root
Components:
  - Rigidbody
    - Mass: 5.0 kg
    - Drag: 0.5
    - Angular Drag: 1.0
    - Constraints: Freeze Rotation X, Z  ← 좌우/전후 기울어짐 방지
  - CapsuleCollider
    - Height: 1.0m
    - Radius: 0.3m
    - Center: (0, 0.5, 0)
  - Tag: "Robot"
  - Layer: Robot (8)
```

**바퀴 컨트롤러 스크립트:**

```csharp
// Assets/Scripts/Robot/OmniWheelController.cs
using UnityEngine;
using RosMessageTypes.Geometry;

/// <summary>
/// LeKiwi 옴니 3-wheel 베이스 컨트롤러.
/// /cmd_vel (geometry_msgs/Twist) 구독 → Rigidbody velocity 적용.
/// </summary>
public class OmniWheelController : MonoBehaviour
{
    [Header("Robot Parameters (config/robot.yaml)")]
    [SerializeField] private float maxLinearVel  = 0.5f;   // m/s
    [SerializeField] private float maxAngularVel = 1.9f;   // rad/s
    [SerializeField] private float maxAccel      = 1.0f;   // m/s^2

    [Header("Wheel Transforms")]
    [SerializeField] private Transform wheelFront;
    [SerializeField] private Transform wheelBackLeft;
    [SerializeField] private Transform wheelBackRight;

    [SerializeField] private float wheelRadius = 0.05f;    // meters

    private Rigidbody _rb;
    private Vector3   _targetLinearVel;
    private float     _targetAngularVel;
    private Vector3   _currentLinearVel;
    private float     _currentAngularVel;

    void Awake()
    {
        _rb = GetComponent<Rigidbody>();
    }

    /// <summary>
    /// ROS /cmd_vel 구독자에서 호출됩니다.
    /// </summary>
    public void SetTargetVelocity(TwistMsg twist)
    {
        // ROS 좌표계 (x=forward, y=left) → Unity (z=forward, x=left)
        _targetLinearVel = new Vector3(
            -(float)twist.linear.y,   // ROS y → Unity -X
             0,
            (float)twist.linear.x    // ROS x → Unity  Z
        );
        _targetAngularVel = -(float)twist.angular.z; // ROS CCW+ → Unity CW+

        // 속도 클램프
        _targetLinearVel  = Vector3.ClampMagnitude(_targetLinearVel, maxLinearVel);
        _targetAngularVel = Mathf.Clamp(_targetAngularVel, -maxAngularVel, maxAngularVel);
    }

    void FixedUpdate()
    {
        float dt = Time.fixedDeltaTime;

        // 가속도 제한 적용 (부드러운 이동)
        _currentLinearVel = Vector3.MoveTowards(
            _currentLinearVel, _targetLinearVel, maxAccel * dt);
        _currentAngularVel = Mathf.MoveTowards(
            _currentAngularVel, _targetAngularVel, maxAccel * dt * 2f);

        // 월드 좌표계로 변환하여 적용
        Vector3 worldLinear = transform.TransformDirection(_currentLinearVel);
        _rb.velocity        = worldLinear;
        _rb.angularVelocity = new Vector3(0, _currentAngularVel, 0);

        // 바퀴 비주얼 회전 (역운동학 근사)
        AnimateWheels(dt);
    }

    private void AnimateWheels(float dt)
    {
        float speed = _currentLinearVel.magnitude;
        float wheelRotSpeed = speed / wheelRadius * Mathf.Rad2Deg;

        if (wheelFront != null)
            wheelFront.Rotate(Vector3.right, wheelRotSpeed * dt, Space.Self);
        if (wheelBackLeft != null)
            wheelBackLeft.Rotate(Vector3.right, wheelRotSpeed * dt, Space.Self);
        if (wheelBackRight != null)
            wheelBackRight.Rotate(Vector3.right, wheelRotSpeed * dt, Space.Self);
    }
}
```

### 5.3 팔 (SO-100 6DOF) ArticulationBody 설정

SO-100 각 링크에 ArticulationBody를 추가합니다.

**LeftArm_Link1 설정 예시:**
```
GameObject: LeftArm_Link1
Parent: LeftArm (ArticulationBody Root)
Components:
  - ArticulationBody
    - Joint Type: Revolute
    - Axis: (0, 1, 0)  ← 회전축 (관절마다 다름)
    - Drive:
      - Stiffness: 100000
      - Damping: 1000
      - Force Limit: 100
      - Target: 0 (초기 각도)
  - MeshCollider (또는 BoxCollider)
```

**팔 관절 컨트롤러:**

```csharp
// Assets/Scripts/Robot/ArmJointController.cs
using System.Collections.Generic;
using UnityEngine;
using RosMessageTypes.Sensor;
using Unity.Robotics.ROSTCPConnector;

/// <summary>
/// /joint_states 구독 → SO-100 팔 ArticulationBody 구동.
/// </summary>
public class ArmJointController : MonoBehaviour
{
    [Header("Joint ArticulationBodies (Link1 ~ Link6)")]
    [SerializeField] private ArticulationBody[] leftArmJoints;   // 6개
    [SerializeField] private ArticulationBody[] rightArmJoints;  // 6개

    [Header("ROS")]
    [SerializeField] private string jointStateTopic = "/joint_states";

    private ROSConnection _ros;

    void Start()
    {
        _ros = ROSConnection.GetOrCreateInstance();
        _ros.Subscribe<JointStateMsg>(jointStateTopic, OnJointState);
    }

    private void OnJointState(JointStateMsg msg)
    {
        // joint name 규약: left_arm_joint_1 ~ 6, right_arm_joint_1 ~ 6
        for (int i = 0; i < msg.name.Length; i++)
        {
            string jointName = msg.name[i];
            float  position  = (float)msg.position[i];

            if (jointName.StartsWith("left_arm_joint_"))
            {
                int idx = int.Parse(jointName.Split('_')[3]) - 1;
                if (idx >= 0 && idx < leftArmJoints.Length)
                    SetJointTarget(leftArmJoints[idx], position);
            }
            else if (jointName.StartsWith("right_arm_joint_"))
            {
                int idx = int.Parse(jointName.Split('_')[3]) - 1;
                if (idx >= 0 && idx < rightArmJoints.Length)
                    SetJointTarget(rightArmJoints[idx], position);
            }
        }
    }

    private void SetJointTarget(ArticulationBody joint, float targetRad)
    {
        var drive = joint.xDrive;
        drive.target = targetRad * Mathf.Rad2Deg; // ArticulationBody는 degree 사용
        joint.xDrive = drive;
    }
}
```

### 5.4 /cmd_vel 구독자

```csharp
// Assets/Scripts/ROS/CmdVelSubscriber.cs
using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Geometry;

public class CmdVelSubscriber : MonoBehaviour
{
    [SerializeField] private string topic = "/cmd_vel";
    [SerializeField] private OmniWheelController wheelController;

    void Start()
    {
        ROSConnection.GetOrCreateInstance()
            .Subscribe<TwistMsg>(topic, OnCmdVel);
    }

    private void OnCmdVel(TwistMsg msg)
    {
        // 메인 스레드에서 실행되도록 큐에 추가
        UnityMainThreadDispatcher.Instance.Enqueue(() =>
            wheelController.SetTargetVelocity(msg));
    }
}
```

> **주의**: ROS 콜백은 별도 스레드에서 호출됩니다. Unity API (Transform, Rigidbody 등)는 메인 스레드에서만 호출 가능합니다. `UnityMainThreadDispatcher` 에셋을 반드시 사용하세요 (GitHub: PimDeWitte/UnityMainThreadDispatcher).

---

## 6. 센서 시뮬레이션 구현

**예상 소요 시간: 10~15시간**

### 6.1 RGB Camera

**설정:**

```
GameObject: RGB_Camera
Parent: SensorRig
Position: (0, 0.8, 0.15)  ← 로봇 전면 상단
Components:
  - Camera
    - Clear Flags: Solid Color
    - Culling Mask: Everything except "Sensor" layer
    - Field of View: 60
    - Near Clip: 0.01
    - Far Clip: 20
    - Target Texture: RenderTexture (1920x1080, ARGB32)
  - ImagePublisher (아래 스크립트)
```

```csharp
// Assets/Scripts/Sensors/ImagePublisher.cs
using System;
using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Sensor;
using RosMessageTypes.Std;

/// <summary>
/// Camera RenderTexture → sensor_msgs/Image 변환 후 발행.
/// /sim/camera/rgb (30Hz)
/// </summary>
public class ImagePublisher : MonoBehaviour
{
    [Header("ROS")]
    [SerializeField] private string topic          = "/sim/camera/rgb";
    [SerializeField] private string frameId        = "camera_optical_frame";
    [SerializeField] private float  publishRateHz  = 30f;

    [Header("Camera")]
    [SerializeField] private Camera targetCamera;
    [SerializeField] private int    width  = 1920;
    [SerializeField] private int    height = 1080;

    private ROSConnection  _ros;
    private RenderTexture  _renderTexture;
    private Texture2D      _texture2D;
    private float          _publishInterval;
    private float          _timer;
    private uint           _seqId;

    void Start()
    {
        _ros             = ROSConnection.GetOrCreateInstance();
        _publishInterval = 1f / publishRateHz;

        _renderTexture = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32);
        _texture2D     = new Texture2D(width, height, TextureFormat.RGB24, false);

        if (targetCamera == null) targetCamera = GetComponent<Camera>();
        targetCamera.targetTexture = _renderTexture;

        _ros.RegisterPublisher<ImageMsg>(topic);
    }

    void Update()
    {
        _timer += Time.deltaTime;
        if (_timer < _publishInterval) return;
        _timer -= _publishInterval;

        PublishImage();
    }

    private void PublishImage()
    {
        RenderTexture prev = RenderTexture.active;
        RenderTexture.active = _renderTexture;

        _texture2D.ReadPixels(new Rect(0, 0, width, height), 0, 0);
        _texture2D.Apply();

        RenderTexture.active = prev;

        byte[] rawBytes = _texture2D.GetRawTextureData();

        var msg = new ImageMsg
        {
            header = new HeaderMsg
            {
                seq      = _seqId++,
                stamp    = new RosMessageTypes.BuiltinInterfaces.TimeMsg(
                               (int)Time.time,
                               (uint)((Time.time % 1f) * 1e9f)),
                frame_id = frameId
            },
            height   = (uint)height,
            width    = (uint)width,
            encoding = "rgb8",
            is_bigendian = 0,
            step     = (uint)(width * 3),
            data     = rawBytes
        };

        _ros.Publish(topic, msg);
    }

    void OnDestroy()
    {
        if (_renderTexture != null) _renderTexture.Release();
    }
}
```

### 6.2 Depth Camera

URP의 Depth Buffer를 활용합니다.

**Depth Shader 생성** (`Assets/Shaders/DepthCapture.shader`):

```hlsl
Shader "Custom/DepthCapture"
{
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        Pass
        {
            HLSLPROGRAM
            #pragma vertex   vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"

            struct Attributes { float4 positionOS : POSITION; float2 uv : TEXCOORD0; };
            struct Varyings   { float4 positionHCS : SV_POSITION; float2 uv : TEXCOORD0; };

            Varyings vert(Attributes input)
            {
                Varyings o;
                o.positionHCS = TransformObjectToHClip(input.positionOS.xyz);
                o.uv          = input.uv;
                return o;
            }

            float4 frag(Varyings input) : SV_Target
            {
                float2 screenUV = input.positionHCS.xy / _ScaledScreenParams.xy;
                float  depth    = SampleSceneDepth(screenUV);
                float  linear01 = Linear01Depth(depth, _ZBufferParams);
                // 최대 거리 20m 기준 미터 단위로 인코딩
                float  meters   = linear01 * 20.0;
                return float4(meters, meters, meters, 1.0);
            }
            ENDHLSL
        }
    }
}
```

**Depth Camera 스크립트:**

```csharp
// Assets/Scripts/Sensors/DepthImagePublisher.cs
using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Sensor;
using RosMessageTypes.Std;

/// <summary>
/// Depth Buffer → 32FC1 인코딩 sensor_msgs/Image 발행.
/// /sim/camera/depth (30Hz)
/// </summary>
public class DepthImagePublisher : MonoBehaviour
{
    [SerializeField] private string topic         = "/sim/camera/depth";
    [SerializeField] private string frameId       = "camera_optical_frame";
    [SerializeField] private float  publishRateHz = 30f;
    [SerializeField] private Camera depthCamera;
    [SerializeField] private int    width  = 640;  // Depth는 해상도를 낮춰 성능 절약
    [SerializeField] private int    height = 480;
    [SerializeField] private float  maxDepth = 20f;

    private ROSConnection _ros;
    private RenderTexture _rt;
    private Texture2D     _tex;
    private float         _interval;
    private float         _timer;
    private uint          _seqId;

    void Start()
    {
        _ros      = ROSConnection.GetOrCreateInstance();
        _interval = 1f / publishRateHz;

        // Depth 전용 RenderTexture: RFloat 포맷
        _rt  = new RenderTexture(width, height, 24, RenderTextureFormat.RFloat);
        _tex = new Texture2D(width, height, TextureFormat.RFloat, false);

        if (depthCamera == null) depthCamera = GetComponent<Camera>();
        depthCamera.targetTexture  = _rt;
        depthCamera.depthTextureMode = DepthTextureMode.Depth;

        _ros.RegisterPublisher<ImageMsg>(topic);
    }

    void Update()
    {
        _timer += Time.deltaTime;
        if (_timer < _interval) return;
        _timer -= _interval;

        RenderTexture prev = RenderTexture.active;
        RenderTexture.active = _rt;
        _tex.ReadPixels(new Rect(0, 0, width, height), 0, 0);
        _tex.Apply();
        RenderTexture.active = prev;

        // RFloat → byte[] (4 bytes per pixel, little-endian float)
        byte[] raw = _tex.GetRawTextureData();

        var msg = new ImageMsg
        {
            header = new HeaderMsg
            {
                seq      = _seqId++,
                stamp    = GetTimeMsg(),
                frame_id = frameId
            },
            height       = (uint)height,
            width        = (uint)width,
            encoding     = "32FC1",
            is_bigendian = 0,
            step         = (uint)(width * 4),
            data         = raw
        };
        _ros.Publish(topic, msg);
    }

    private RosMessageTypes.BuiltinInterfaces.TimeMsg GetTimeMsg()
    {
        double t = Time.timeAsDouble;
        return new RosMessageTypes.BuiltinInterfaces.TimeMsg(
            (int)t, (uint)((t % 1.0) * 1e9));
    }

    void OnDestroy() { if (_rt != null) _rt.Release(); }
}
```

### 6.3 CameraInfo Publisher

```csharp
// Assets/Scripts/Sensors/CameraInfoPublisher.cs
using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Sensor;
using RosMessageTypes.Std;

/// <summary>
/// /sim/camera/camera_info (1Hz) 발행.
/// </summary>
public class CameraInfoPublisher : MonoBehaviour
{
    [SerializeField] private string topic    = "/sim/camera/camera_info";
    [SerializeField] private string frameId  = "camera_optical_frame";
    [SerializeField] private Camera srcCamera;
    [SerializeField] private int    width    = 1920;
    [SerializeField] private int    height   = 1080;

    private ROSConnection _ros;
    private float _timer;
    private uint  _seqId;

    void Start()
    {
        _ros = ROSConnection.GetOrCreateInstance();
        if (srcCamera == null) srcCamera = GetComponentInParent<Camera>();
        _ros.RegisterPublisher<CameraInfoMsg>(topic);
    }

    void Update()
    {
        _timer += Time.deltaTime;
        if (_timer < 1f) return;
        _timer -= 1f;
        Publish();
    }

    private void Publish()
    {
        // Unity Camera FOV → Focal length 변환
        float fovRad = srcCamera.fieldOfView * Mathf.Deg2Rad;
        float fy     = (height / 2f) / Mathf.Tan(fovRad / 2f);
        float fx     = fy; // 정사각형 픽셀 가정
        float cx     = width  / 2f;
        float cy     = height / 2f;

        var msg = new CameraInfoMsg
        {
            header = new HeaderMsg { seq = _seqId++, frame_id = frameId },
            width  = (uint)width,
            height = (uint)height,
            distortion_model = "plumb_bob",
            d = new double[] { 0, 0, 0, 0, 0 },      // 왜곡 없음 (시뮬)
            k = new double[]                           // 내부 행렬 K (3x3, row-major)
            {
                fx, 0, cx,
                0, fy, cy,
                0,  0,  1
            },
            r = new double[] { 1,0,0, 0,1,0, 0,0,1 }, // 단위 행렬
            p = new double[]                           // 프로젝션 행렬 P (3x4)
            {
                fx, 0, cx, 0,
                0, fy, cy, 0,
                0,  0,  1, 0
            }
        };
        _ros.Publish(topic, msg);
    }
}
```

### 6.4 LiDAR (Raycast 기반 LaserScan)

RPLIDAR A2 스펙 기준 (`config/robot.yaml`: range_max=12m, hz=10):

```csharp
// Assets/Scripts/Sensors/LaserScanPublisher.cs
using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Sensor;
using RosMessageTypes.Std;

/// <summary>
/// 2D LiDAR 시뮬레이션 (RPLIDAR A2 기준).
/// 360도 Raycast → sensor_msgs/LaserScan → /sim/scan (10Hz)
/// </summary>
public class LaserScanPublisher : MonoBehaviour
{
    [Header("ROS")]
    [SerializeField] private string topic       = "/sim/scan";
    [SerializeField] private string frameId     = "lidar_link";
    [SerializeField] private float  publishHz   = 10f;

    [Header("LiDAR Parameters (RPLIDAR A2)")]
    [SerializeField] private float angleMin     = 0f;          // rad
    [SerializeField] private float angleMax     = 2 * Mathf.PI; // rad (360도)
    [SerializeField] private int   numSamples   = 360;         // 1도 간격
    [SerializeField] private float rangeMin     = 0.15f;       // m
    [SerializeField] private float rangeMax     = 12.0f;       // m
    [SerializeField] private LayerMask hitLayers = Physics.DefaultRaycastLayers;

    [Header("Noise")]
    [SerializeField] private bool  addNoise  = true;
    [SerializeField] private float noiseStd  = 0.02f; // m

    private ROSConnection _ros;
    private float _interval;
    private float _timer;
    private uint  _seqId;

    void Start()
    {
        _ros      = ROSConnection.GetOrCreateInstance();
        _interval = 1f / publishHz;
        _ros.RegisterPublisher<LaserScanMsg>(topic);
    }

    void Update()
    {
        _timer += Time.deltaTime;
        if (_timer < _interval) return;
        _timer -= _interval;
        Scan();
    }

    private void Scan()
    {
        float[] ranges      = new float[numSamples];
        float[] intensities = new float[numSamples];
        float   angleStep   = (angleMax - angleMin) / numSamples;

        for (int i = 0; i < numSamples; i++)
        {
            // ROS 각도: CCW+ 기준. Unity는 CW+이므로 부호 반전.
            float   rosAngle   = angleMin + i * angleStep;
            float   unityAngle = -rosAngle * Mathf.Rad2Deg;
            Vector3 dir        = Quaternion.Euler(0, unityAngle, 0) * transform.forward;

            if (Physics.Raycast(transform.position, dir, out RaycastHit hit, rangeMax, hitLayers))
            {
                float r = hit.distance;
                if (addNoise) r += Random.Range(-noiseStd, noiseStd);
                ranges[i]      = Mathf.Clamp(r, rangeMin, rangeMax);
                intensities[i] = 1.0f;
            }
            else
            {
                ranges[i]      = float.PositiveInfinity;
                intensities[i] = 0f;
            }
        }

        var msg = new LaserScanMsg
        {
            header = new HeaderMsg
            {
                seq = _seqId++, stamp = GetTimeMsg(), frame_id = frameId
            },
            angle_min       = angleMin,
            angle_max       = angleMax,
            angle_increment = angleStep,
            time_increment  = 0f,
            scan_time       = _interval,
            range_min       = rangeMin,
            range_max       = rangeMax,
            ranges          = ranges,
            intensities     = intensities
        };
        _ros.Publish(topic, msg);
    }

    private RosMessageTypes.BuiltinInterfaces.TimeMsg GetTimeMsg()
    {
        double t = Time.timeAsDouble;
        return new RosMessageTypes.BuiltinInterfaces.TimeMsg(
            (int)t, (uint)((t % 1.0) * 1e9));
    }

    void OnDrawGizmosSelected()
    {
        Gizmos.color = Color.green;
        int   n      = 36; // Gizmo는 36개만 표시
        float step   = 360f / n;
        for (int i = 0; i < n; i++)
        {
            Vector3 dir = Quaternion.Euler(0, i * step, 0) * transform.forward;
            Gizmos.DrawRay(transform.position, dir * rangeMax);
        }
    }
}
```

### 6.5 IMU Publisher

```csharp
// Assets/Scripts/Sensors/ImuPublisher.cs
using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Sensor;
using RosMessageTypes.Geometry;
using RosMessageTypes.Std;

/// <summary>
/// Rigidbody velocity 미분 → sensor_msgs/Imu → /sim/imu (100Hz)
/// BNO055 기준 노이즈 모델 포함.
/// </summary>
public class ImuPublisher : MonoBehaviour
{
    [SerializeField] private string  topic      = "/sim/imu";
    [SerializeField] private string  frameId    = "imu_link";
    [SerializeField] private float   publishHz  = 100f;
    [SerializeField] private Rigidbody robotRb;

    [Header("Noise (BNO055 기준)")]
    [SerializeField] private float accelNoise  = 0.01f;   // m/s^2
    [SerializeField] private float gyroNoise   = 0.001f;  // rad/s

    private ROSConnection _ros;
    private Vector3 _prevVelocity;
    private float   _interval;
    private float   _timer;
    private uint    _seqId;

    void Start()
    {
        _ros      = ROSConnection.GetOrCreateInstance();
        _interval = 1f / publishHz;
        if (robotRb == null) robotRb = GetComponentInParent<Rigidbody>();
        _ros.RegisterPublisher<ImuMsg>(topic);
    }

    void FixedUpdate()
    {
        _timer += Time.fixedDeltaTime;
        if (_timer < _interval) return;
        _timer -= _interval;
        Publish();
    }

    private void Publish()
    {
        float dt = _interval;

        // Unity 가속도 계산
        Vector3 unityAccel = (robotRb.velocity - _prevVelocity) / dt;
        _prevVelocity      = robotRb.velocity;

        // 중력 보정 (REP-103: IMU는 중력 포함)
        unityAccel -= Physics.gravity;

        // Unity → ROS 좌표 변환
        // Unity (right=+X, up=+Y, forward=+Z) → ROS (forward=+X, left=+Y, up=+Z)
        Vector3 rosAccel = new Vector3(
             unityAccel.z,   // Unity Z → ROS X
            -unityAccel.x,   // Unity -X → ROS Y
             unityAccel.y    // Unity Y → ROS Z
        );
        Vector3 rosAngVel = new Vector3(
             robotRb.angularVelocity.z,
            -robotRb.angularVelocity.x,
             robotRb.angularVelocity.y
        );

        // 노이즈 추가
        rosAccel  += Random.insideUnitSphere * accelNoise;
        rosAngVel += Random.insideUnitSphere * gyroNoise;

        // 방향 (Quaternion)
        Quaternion unityRot = transform.rotation;
        // Unity → ROS Quaternion 변환
        QuaternionMsg rosQuat = new QuaternionMsg(
             unityRot.z,
            -unityRot.x,
             unityRot.y,
             unityRot.w
        );

        var msg = new ImuMsg
        {
            header = new HeaderMsg
            {
                seq = _seqId++, stamp = GetTimeMsg(), frame_id = frameId
            },
            orientation                = rosQuat,
            orientation_covariance     = new double[9],  // 0 = 알 수 없음
            angular_velocity = new Vector3Msg(rosAngVel.x, rosAngVel.y, rosAngVel.z),
            angular_velocity_covariance = new double[9],
            linear_acceleration = new Vector3Msg(rosAccel.x, rosAccel.y, rosAccel.z),
            linear_acceleration_covariance = new double[9]
        };
        _ros.Publish(topic, msg);
    }

    private RosMessageTypes.BuiltinInterfaces.TimeMsg GetTimeMsg()
    {
        double t = Time.timeAsDouble;
        return new RosMessageTypes.BuiltinInterfaces.TimeMsg(
            (int)t, (uint)((t % 1.0) * 1e9));
    }
}
```

### 6.6 Ground Truth Pose Publisher

```csharp
// Assets/Scripts/Sensors/GroundTruthPosePublisher.cs
using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Geometry;
using RosMessageTypes.Std;

/// <summary>
/// 로봇 Transform → geometry_msgs/PoseStamped → /sim/ground_truth/pose (30Hz)
/// Nav2 초기화, 정확도 평가에 사용.
/// </summary>
public class GroundTruthPosePublisher : MonoBehaviour
{
    [SerializeField] private string topic      = "/sim/ground_truth/pose";
    [SerializeField] private string frameId    = "map";
    [SerializeField] private float  publishHz  = 30f;

    private ROSConnection _ros;
    private float _interval;
    private float _timer;
    private uint  _seqId;

    // 건물 원점 오프셋 (Unity 월드 → ROS 맵 좌표)
    // Unity (0,0,0) = ROS map (0,0,0) 이면 0. 맞지 않으면 조정.
    [SerializeField] private Vector3 originOffset = Vector3.zero;

    void Start()
    {
        _ros      = ROSConnection.GetOrCreateInstance();
        _interval = 1f / publishHz;
        _ros.RegisterPublisher<PoseStampedMsg>(topic);
    }

    void Update()
    {
        _timer += Time.deltaTime;
        if (_timer < _interval) return;
        _timer -= _interval;
        Publish();
    }

    private void Publish()
    {
        Vector3    pos = transform.position - originOffset;
        Quaternion rot = transform.rotation;

        // Unity → ROS 좌표 변환
        // Position: (X=right, Y=up, Z=forward) → (X=forward, Y=left, Z=up)
        PointMsg rosPos = new PointMsg(pos.z, -pos.x, pos.y);

        // Quaternion 변환
        QuaternionMsg rosRot = new QuaternionMsg(rot.z, -rot.x, rot.y, rot.w);

        var msg = new PoseStampedMsg
        {
            header = new HeaderMsg
            {
                seq = _seqId++, stamp = GetTimeMsg(), frame_id = frameId
            },
            pose = new PoseMsg { position = rosPos, orientation = rosRot }
        };
        _ros.Publish(topic, msg);
    }

    private RosMessageTypes.BuiltinInterfaces.TimeMsg GetTimeMsg()
    {
        double t = Time.timeAsDouble;
        return new RosMessageTypes.BuiltinInterfaces.TimeMsg(
            (int)t, (uint)((t % 1.0) * 1e9));
    }
}
```

### 6.7 Package Poses Publisher

씬에 스폰된 모든 택배의 위치를 발행합니다.

```csharp
// Assets/Scripts/Sensors/PackagePosesPublisher.cs
using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Geometry;
using RosMessageTypes.Std;
using System.Collections.Generic;

/// <summary>
/// 스폰된 택배 전체 위치 → geometry_msgs/PoseArray → /sim/package_poses (10Hz)
/// </summary>
public class PackagePosesPublisher : MonoBehaviour
{
    [SerializeField] private string topic     = "/sim/package_poses";
    [SerializeField] private string frameId   = "map";
    [SerializeField] private float  publishHz = 10f;

    private ROSConnection _ros;
    private float _interval, _timer;
    private uint  _seqId;

    void Start()
    {
        _ros      = ROSConnection.GetOrCreateInstance();
        _interval = 1f / publishHz;
        _ros.RegisterPublisher<PoseArrayMsg>(topic);
    }

    void Update()
    {
        _timer += Time.deltaTime;
        if (_timer < _interval) return;
        _timer -= _interval;
        Publish();
    }

    private void Publish()
    {
        var packages = GameObject.FindGameObjectsWithTag("Package");
        var poses    = new List<PoseMsg>();

        foreach (var pkg in packages)
        {
            Vector3    p = pkg.transform.position;
            Quaternion r = pkg.transform.rotation;
            poses.Add(new PoseMsg
            {
                position    = new PointMsg(p.z, -p.x, p.y),
                orientation = new QuaternionMsg(r.z, -r.x, r.y, r.w)
            });
        }

        var msg = new PoseArrayMsg
        {
            header = new HeaderMsg { seq = _seqId++, stamp = GetTimeMsg(), frame_id = frameId },
            poses  = poses.ToArray()
        };
        _ros.Publish(topic, msg);
    }

    private RosMessageTypes.BuiltinInterfaces.TimeMsg GetTimeMsg()
    {
        double t = Time.timeAsDouble;
        return new RosMessageTypes.BuiltinInterfaces.TimeMsg(
            (int)t, (uint)((t % 1.0) * 1e9));
    }
}
```

---

## 7. 엘레베이터 구현

**예상 소요 시간: 6~8시간**

### 7.1 씬 구성

```
Elevator_A
├── ElevatorCabin                      ← Y축으로 이동하는 오브젝트
│   ├── CabinFloor  (2×2m)
│   ├── CabinWalls  (3면 — 뒤, 좌, 우)
│   ├── DoorLeft                       ← Animator 제어 (X축 슬라이드)
│   ├── DoorRight                      ← Animator 제어 (X축 슬라이드)
│   ├── InteriorPanel                  ← 내부 버튼 패널
│   │   ├── Button_1F  (Text: "1")
│   │   ├── Button_2F  (Text: "2")
│   │   └── Button_3F  (Text: "3")
│   └── ElevatorController             ← 스크립트 컴포넌트
├── Shaft                              ← 엘레베이터 샤프트 (Static)
├── ButtonPanel_1F                     ← 1층 외부 버튼 (높이 1.1m, x=9.3, z=5)
├── ButtonPanel_2F
└── ButtonPanel_3F
```

**버튼 패널 설정** (`building.yaml` 기준):
- 버튼 패널 높이: `1.1m` (바닥에서 버튼 중심까지)
- 버튼 간격: `0.08m` (수직 배열)
- 접근 위치: 각 층에서 `x=9.3, z=5`

### 7.2 Animator 설정

`ElevatorDoor.controller` Animator Controller:

```
States:
  - Idle_Closed  (기본값)
  - Opening      → Idle_Open
  - Idle_Open
  - Closing      → Idle_Closed

Transitions:
  Idle_Closed → Opening  : Trigger "Open"
  Opening     → Idle_Open: (자동, 클립 종료 시)
  Idle_Open   → Closing  : Trigger "Close"
  Closing     → Idle_Closed: (자동)
```

**DoorLeft Animation Clip (Opening)**:
- 길이: 1.5초
- `localPosition.x`: 0 → -0.65 (door_width/2 = 1.2/2 = 0.6m + 여유)

**DoorRight Animation Clip (Opening)**:
- `localPosition.x`: 0 → +0.65

### 7.3 엘레베이터 컨트롤러 스크립트

```csharp
// Assets/Scripts/Elevator/ElevatorController.cs
using System;
using System.Collections;
using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Std;

/// <summary>
/// 엘레베이터 A 컨트롤러.
/// 구독: /sim/elevator/door_cmd (Bool) — 문 열림/닫힘
/// 구독: /elevator/call_floor (String) — 이동 층
/// 발행: /sim/elevator/status (String) — 현재 상태
/// </summary>
public class ElevatorController : MonoBehaviour
{
    [Header("Topics")]
    [SerializeField] private string doorCmdTopic   = "/sim/elevator/door_cmd";
    [SerializeField] private string callFloorTopic = "/elevator/call_floor";
    [SerializeField] private string statusTopic    = "/sim/elevator/status";

    [Header("Floor Positions (Y in Unity)")]
    [SerializeField] private float[] floorYPositions = { 0f, 3.7f, 6.9f }; // 1F, 2F, 3F

    [Header("Movement")]
    [SerializeField] private float travelTimePerFloor = 5.0f;   // building.yaml 기준
    [SerializeField] private Transform cabinTransform;
    [SerializeField] private Animator  doorAnimator;

    [Header("Button Panels")]
    [SerializeField] private ElevatorButtonPanel[] externalPanels; // 3개 (1F~3F)
    [SerializeField] private ElevatorButtonPanel   internalPanel;

    public enum ElevatorState { Idle, Moving, DoorOpen }

    private ElevatorState _state        = ElevatorState.Idle;
    private int           _currentFloor = 0; // 0-indexed
    private ROSConnection _ros;

    void Start()
    {
        _ros = ROSConnection.GetOrCreateInstance();

        _ros.Subscribe<BoolMsg>  (doorCmdTopic,   OnDoorCmd);
        _ros.Subscribe<StringMsg>(callFloorTopic, OnCallFloor);
        _ros.RegisterPublisher<StringMsg>(statusTopic);

        // 초기 위치 (1층)
        if (cabinTransform != null)
            cabinTransform.localPosition = new Vector3(0, floorYPositions[0], 0);
    }

    // /sim/elevator/door_cmd: true = 열기, false = 닫기
    private void OnDoorCmd(BoolMsg msg)
    {
        UnityMainThreadDispatcher.Instance.Enqueue(() =>
        {
            if (msg.data) OpenDoor();
            else          CloseDoor();
        });
    }

    // /elevator/call_floor: "1", "2", "3"
    private void OnCallFloor(StringMsg msg)
    {
        if (!int.TryParse(msg.data, out int floor)) return;
        int targetFloorIdx = Mathf.Clamp(floor - 1, 0, floorYPositions.Length - 1);
        UnityMainThreadDispatcher.Instance.Enqueue(() =>
            StartCoroutine(MoveToFloor(targetFloorIdx)));
    }

    private IEnumerator MoveToFloor(int targetFloorIdx)
    {
        if (_state == ElevatorState.Moving) yield break;
        if (targetFloorIdx == _currentFloor) yield break;

        // 1. 문 닫기
        CloseDoor();
        yield return new WaitForSeconds(2f);

        // 2. 이동
        _state = ElevatorState.Moving;
        PublishStatus("moving");

        int   floorDiff   = Mathf.Abs(targetFloorIdx - _currentFloor);
        float travelTime  = floorDiff * travelTimePerFloor;
        float targetY     = floorYPositions[targetFloorIdx];
        float startY      = cabinTransform.localPosition.y;
        float elapsed     = 0f;

        while (elapsed < travelTime)
        {
            elapsed += Time.deltaTime;
            float t  = Mathf.SmoothStep(0, 1, elapsed / travelTime);
            cabinTransform.localPosition = new Vector3(
                cabinTransform.localPosition.x,
                Mathf.Lerp(startY, targetY, t),
                cabinTransform.localPosition.z);
            yield return null;
        }

        cabinTransform.localPosition = new Vector3(
            cabinTransform.localPosition.x, targetY, cabinTransform.localPosition.z);

        _currentFloor = targetFloorIdx;
        _state        = ElevatorState.Idle;
        PublishStatus($"arrived_{targetFloorIdx + 1}");

        // 3. 도착 후 자동으로 문 열기
        yield return new WaitForSeconds(0.5f);
        OpenDoor();
    }

    public void OpenDoor()
    {
        if (_state == ElevatorState.Moving) return;
        doorAnimator.SetTrigger("Open");
        _state = ElevatorState.DoorOpen;
        PublishStatus("door_open");
    }

    public void CloseDoor()
    {
        doorAnimator.SetTrigger("Close");
        _state = ElevatorState.Idle;
        PublishStatus("door_closed");
    }

    private void PublishStatus(string status)
    {
        _ros.Publish(statusTopic, new StringMsg($"{{\"floor\":{_currentFloor + 1},\"status\":\"{status}\"}}"));
    }
}
```

### 7.4 버튼 패널 스크립트

```csharp
// Assets/Scripts/Elevator/ElevatorButtonPanel.cs
using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Std;

/// <summary>
/// 엘레베이터 버튼 패널.
/// 버튼 클릭 또는 로봇 팔 충돌 감지 → /elevator/call_floor 발행.
/// building.yaml: 버튼 높이 1.1m, 수직 배열, 간격 0.08m
/// </summary>
public class ElevatorButtonPanel : MonoBehaviour
{
    [SerializeField] private int         panelFloor = 1;     // 이 패널이 있는 층
    [SerializeField] private bool        isInternal = false; // 외부/내부 패널 구분
    [SerializeField] private GameObject  button1F, button2F, button3F;

    private ROSConnection _ros;

    void Start()
    {
        _ros = ROSConnection.GetOrCreateInstance();
        PositionButtons();
    }

    /// <summary>
    /// building.yaml 기준으로 버튼 위치 자동 설정.
    /// height_from_ground: 1.1m, button_spacing: 0.08m, layout: vertical
    /// </summary>
    private void PositionButtons()
    {
        float baseHeight = 1.1f;
        float spacing    = 0.08f;
        GameObject[] btns = { button1F, button2F, button3F };

        for (int i = 0; i < btns.Length; i++)
        {
            if (btns[i] == null) continue;
            // 수직 배열: 1층 버튼이 가장 아래
            btns[i].transform.localPosition = new Vector3(0, baseHeight + i * spacing, 0);
        }
    }

    /// <summary>
    /// 버튼 앞면에 BoxCollider를 두고 OnTriggerEnter로 팔 접촉 감지.
    /// </summary>
    public void PressButton(int targetFloor)
    {
        Debug.Log($"[ElevatorPanel] Floor {panelFloor} → Call floor {targetFloor}");
        _ros.Publish("/elevator/call_floor", new StringMsg(targetFloor.ToString()));

        // 버튼 시각 피드백 (발광)
        StartCoroutine(ButtonFeedback(targetFloor));
    }

    private System.Collections.IEnumerator ButtonFeedback(int floor)
    {
        GameObject btn = floor switch { 1 => button1F, 2 => button2F, 3 => button3F, _ => null };
        if (btn == null) yield break;

        var renderer = btn.GetComponent<Renderer>();
        if (renderer == null) yield break;

        Color orig = renderer.material.color;
        renderer.material.color = Color.yellow;
        yield return new WaitForSeconds(0.5f);
        renderer.material.color = orig;
    }
}
```

---

## 8. 택배 오브젝트 구현

**예상 소요 시간: 4~6시간**

### 8.1 Prefab 구성

각 택배 타입별 Prefab을 `Assets/Prefabs/Packages/`에 생성합니다.

**small_envelope Prefab 예시:**

```
GameObject: Package_SmallEnvelope
Components:
  - Rigidbody
    - Mass: 0.05 kg (50g)
    - Drag: 0.1
    - Angular Drag: 0.5
  - BoxCollider
    - Size: (0.20, 0.03, 0.15)   ← width × height × depth
  - MeshRenderer
    - Material: Package_Envelope
  - PackageObject (아래 스크립트)
  - Tag: "Package"
  - Layer: Package (9)
```

**전체 택배 치수 표:**

| 이름 | Size (X×Y×Z) | Mass | Rigidbody Mass |
|------|-------------|------|----------------|
| small_envelope | 0.20×0.03×0.15 | 50g | 0.05 |
| small_box | 0.15×0.08×0.10 | 150g | 0.15 |
| medium_box | 0.25×0.15×0.20 | 250g | 0.25 |
| large_box | 0.40×0.20×0.30 | 500g | 0.50 |

### 8.2 PackageObject 스크립트

```csharp
// Assets/Scripts/Package/PackageObject.cs
using UnityEngine;

public class PackageObject : MonoBehaviour
{
    public string packageId;
    public string packageType;
    public string destinationRoom;
    public bool   isPickedUp = false;

    private Rigidbody _rb;

    void Awake()
    {
        _rb = GetComponent<Rigidbody>();
    }

    public void PickUp(Transform attachPoint)
    {
        isPickedUp           = true;
        _rb.isKinematic      = true;
        transform.SetParent(attachPoint);
        transform.localPosition = Vector3.zero;
        transform.localRotation = Quaternion.identity;
    }

    public void Drop()
    {
        isPickedUp           = false;
        _rb.isKinematic      = false;
        transform.SetParent(null);
    }
}
```

### 8.3 PackageManager — Spawn/Remove

```csharp
// Assets/Scripts/Package/PackageManager.cs
using System;
using System.Collections.Generic;
using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Std;

/// <summary>
/// /sim/spawn_package_cmd (String, JSON) → Instantiate
/// /sim/remove_package_cmd (String, package_id) → Destroy
///
/// JSON 포맷 예시:
/// {
///   "id": "pkg_001",
///   "type": "medium_box",
///   "position": {"x": 3.0, "y": 0.0, "z": 8.0},
///   "destination": "201호"
/// }
/// </summary>
public class PackageManager : MonoBehaviour
{
    [Header("Prefabs")]
    [SerializeField] private GameObject prefabSmallEnvelope;
    [SerializeField] private GameObject prefabSmallBox;
    [SerializeField] private GameObject prefabMediumBox;
    [SerializeField] private GameObject prefabLargeBox;

    [Header("Parent Transform")]
    [SerializeField] private Transform packageContainer; // [Packages] GameObject

    private ROSConnection _ros;
    private Dictionary<string, GameObject> _packages = new();

    void Start()
    {
        _ros = ROSConnection.GetOrCreateInstance();
        _ros.Subscribe<StringMsg>("/sim/spawn_package_cmd",  OnSpawnCmd);
        _ros.Subscribe<StringMsg>("/sim/remove_package_cmd", OnRemoveCmd);
    }

    private void OnSpawnCmd(StringMsg msg)
    {
        UnityMainThreadDispatcher.Instance.Enqueue(() =>
        {
            try   { SpawnPackage(msg.data); }
            catch (Exception e) { Debug.LogError($"[PackageManager] Spawn error: {e.Message}"); }
        });
    }

    private void SpawnPackage(string json)
    {
        var data = JsonUtility.FromJson<SpawnPackageData>(json);
        if (data == null || string.IsNullOrEmpty(data.id))
        {
            Debug.LogWarning("[PackageManager] Invalid spawn JSON");
            return;
        }

        if (_packages.ContainsKey(data.id))
        {
            Debug.LogWarning($"[PackageManager] Package {data.id} already exists");
            return;
        }

        GameObject prefab = data.type switch
        {
            "small_envelope" => prefabSmallEnvelope,
            "small_box"      => prefabSmallBox,
            "medium_box"     => prefabMediumBox,
            "large_box"      => prefabLargeBox,
            _                => prefabMediumBox
        };

        if (prefab == null)
        {
            Debug.LogError($"[PackageManager] No prefab for type: {data.type}");
            return;
        }

        // ROS 좌표 (x=forward, y=left) → Unity (x=right, z=forward)
        Vector3 unityPos = new Vector3(-data.position.y, data.position.z, data.position.x);

        GameObject obj = Instantiate(prefab, unityPos, Quaternion.identity, packageContainer);
        obj.name = $"Package_{data.id}";

        var pkg         = obj.GetComponent<PackageObject>();
        pkg.packageId   = data.id;
        pkg.packageType = data.type;
        pkg.destinationRoom = data.destination;

        _packages[data.id] = obj;
        Debug.Log($"[PackageManager] Spawned {data.type} (id={data.id}) at {unityPos}");
    }

    private void OnRemoveCmd(StringMsg msg)
    {
        UnityMainThreadDispatcher.Instance.Enqueue(() =>
        {
            string id = msg.data.Trim();
            if (_packages.TryGetValue(id, out GameObject obj))
            {
                Destroy(obj);
                _packages.Remove(id);
                Debug.Log($"[PackageManager] Removed package {id}");
            }
            else
            {
                Debug.LogWarning($"[PackageManager] Package {id} not found");
            }
        });
    }

    [Serializable]
    private class SpawnPackageData
    {
        public string id;
        public string type;
        public RosPosition position;
        public string destination;
    }

    [Serializable]
    private class RosPosition
    {
        public float x, y, z;
    }
}
```

### 8.4 패키지 Spawn 테스트 명령

```bash
# ROS2에서 택배 스폰 테스트
ros2 topic pub --once /sim/spawn_package_cmd std_msgs/String \
  '{"data": "{\"id\":\"pkg_001\",\"type\":\"medium_box\",\"position\":{\"x\":3.0,\"y\":0.0,\"z\":8.0},\"destination\":\"201호\"}"}'

# 택배 제거
ros2 topic pub --once /sim/remove_package_cmd std_msgs/String '{"data": "pkg_001"}'
```

---

## 9. ROS 컴포넌트 연결 체크리스트

**예상 소요 시간: 1시간 (연결 확인 포함)**

### 9.1 GameObject별 필수 스크립트

| GameObject | 필수 컴포넌트 | 설정값 |
|------------|------------|--------|
| `[Managers]/ROSManager` | `ROSManager` | IP=192.168.1.10, Port=10000 |
| `[Managers]/PackageManager` | `PackageManager` | 4개 Prefab 연결 |
| `[Managers]/ElevatorManager` | `ElevatorController` | floorYPositions 설정 |
| `BamBot_Root` | `Rigidbody`, `OmniWheelController` | mass=5, constraints 설정 |
| `BamBot_Root/ROS_Scripts/CmdVelSubscriber` | `CmdVelSubscriber` | wheelController 연결 |
| `BamBot_Root/ROS_Scripts/JointStateSubscriber` | `ArmJointController` | 12개 관절 연결 |
| `SensorRig/RGB_Camera` | `Camera`, `ImagePublisher` | topic=/sim/camera/rgb, 30Hz |
| `SensorRig/RGB_Camera` | `CameraInfoPublisher` | topic=/sim/camera/camera_info, 1Hz |
| `SensorRig/Depth_Camera` | `Camera`, `DepthImagePublisher` | topic=/sim/camera/depth, 30Hz |
| `SensorRig/LiDAR` | `LaserScanPublisher` | topic=/sim/scan, 10Hz, range=12m |
| `SensorRig/IMU` | `ImuPublisher` | topic=/sim/imu, 100Hz |
| `BamBot_Root` | `GroundTruthPosePublisher` | topic=/sim/ground_truth/pose, 30Hz |
| `[Managers]/PackageManager` | `PackagePosesPublisher` | topic=/sim/package_poses, 10Hz |
| `Elevator_A/ElevatorCabin` | `ElevatorController` | doorCmdTopic=/sim/elevator/door_cmd |
| `ButtonPanel_1F` | `ElevatorButtonPanel` | panelFloor=1 |

### 9.2 발행 토픽 체크리스트

Unity → ROS:

- [ ] `/sim/camera/rgb` — ImagePublisher on RGB_Camera (30Hz)
- [ ] `/sim/camera/depth` — DepthImagePublisher on Depth_Camera (30Hz)
- [ ] `/sim/camera/camera_info` — CameraInfoPublisher on RGB_Camera (1Hz)
- [ ] `/sim/scan` — LaserScanPublisher on LiDAR (10Hz)
- [ ] `/sim/imu` — ImuPublisher on IMU (100Hz)
- [ ] `/sim/ground_truth/pose` — GroundTruthPosePublisher on BamBot_Root (30Hz)
- [ ] `/sim/package_poses` — PackagePosesPublisher on PackageManager (10Hz)
- [ ] `/sim/elevator/status` — ElevatorController on ElevatorCabin

### 9.3 구독 토픽 체크리스트

ROS → Unity:

- [ ] `/cmd_vel` — CmdVelSubscriber → OmniWheelController (20Hz)
- [ ] `/joint_states` — ArmJointController (실시간)
- [ ] `/sim/spawn_package_cmd` — PackageManager (이벤트)
- [ ] `/sim/remove_package_cmd` — PackageManager (이벤트)
- [ ] `/sim/elevator/door_cmd` — ElevatorController (이벤트)
- [ ] `/elevator/call_floor` — ElevatorController (이벤트)

---

## 10. 테스트 절차

**예상 소요 시간: 2~3시간 (초기 연결 포함)**

### 10.1 단계별 테스트 절차

#### Step 1: ROS-TCP-Endpoint 실행 (Robot Server 또는 로컬)

```bash
# Robot Server (192.168.1.10) 또는 로컬 테스트 시 127.0.0.1
source ~/ros2_ws/install/setup.bash
export ROS_DOMAIN_ID=42

ros2 run ros_tcp_endpoint default_server_endpoint \
  --ros-args -p ROS_IP:=192.168.1.10 -p ROS_TCP_PORT:=10000
```

#### Step 2: Unity Play Mode 진입

1. Unity Editor에서 `BamBotSim` 씬 열기
2. `[Managers]/ROSManager` 선택 → ROS IP/Port 확인
3. **Play** 버튼 클릭
4. Game View 우측 상단에 `ROS Connected` 표시 확인 (Show HUD 체크 시)

#### Step 3: 연결 상태 확인

```bash
# ROS2 토픽 목록 확인 (연결 성공 시 /sim/* 토픽이 나타남)
ros2 topic list | grep sim
```

예상 출력:
```
/sim/camera/camera_info
/sim/camera/depth
/sim/camera/rgb
/sim/ground_truth/pose
/sim/imu
/sim/package_poses
/sim/scan
/sim/elevator/status
```

#### Step 4: 각 토픽 데이터 확인

```bash
# Ground Truth Pose (빠른 확인용)
ros2 topic echo /sim/ground_truth/pose --once

# LiDAR (주파수 확인)
ros2 topic hz /sim/scan

# IMU (100Hz 확인)
ros2 topic hz /sim/imu

# RGB Camera (이미지 크기 확인)
ros2 topic echo /sim/camera/rgb --no-arr --once
```

#### Step 5: /cmd_vel 제어 테스트

```bash
# 전진 0.2 m/s
ros2 topic pub /cmd_vel geometry_msgs/Twist \
  '{"linear": {"x": 0.2, "y": 0.0, "z": 0.0}, "angular": {"x": 0.0, "y": 0.0, "z": 0.0}}' \
  --rate 20

# 회전 테스트
ros2 topic pub /cmd_vel geometry_msgs/Twist \
  '{"linear": {"x": 0.0}, "angular": {"z": 0.5}}' --rate 20

# 정지
ros2 topic pub --once /cmd_vel geometry_msgs/Twist '{}'
```

#### Step 6: 엘레베이터 테스트

```bash
# 2층으로 호출
ros2 topic pub --once /elevator/call_floor std_msgs/String '{"data": "2"}'

# 문 열기
ros2 topic pub --once /sim/elevator/door_cmd std_msgs/Bool '{"data": true}'

# 상태 확인
ros2 topic echo /sim/elevator/status
```

#### Step 7: 택배 스폰/제거 테스트

```bash
# 택배 스폰
ros2 topic pub --once /sim/spawn_package_cmd std_msgs/String \
  '{"data":"{\"id\":\"test_001\",\"type\":\"medium_box\",\"position\":{\"x\":3.0,\"y\":0.0,\"z\":8.0},\"destination\":\"201호\"}"}'

# 택배 위치 확인
ros2 topic echo /sim/package_poses --once

# 택배 제거
ros2 topic pub --once /sim/remove_package_cmd std_msgs/String '{"data": "test_001"}'
```

#### Step 8: rviz2로 종합 확인

```bash
# 새 터미널
ros2 run rviz2 rviz2
```

rviz2 설정:
- Fixed Frame: `map`
- Add → `Image` → Topic: `/sim/camera/rgb`
- Add → `LaserScan` → Topic: `/sim/scan`
- Add → `PoseStamped` → Topic: `/sim/ground_truth/pose`
- Add → `Imu` → Topic: `/sim/imu`

---

## 11. Nav2 맵과 동기화

**예상 소요 시간: 3~4시간**

### 11.1 좌표계 맞추기

**핵심 원칙**: `config/building.yaml`의 `(x, y)` = Nav2 맵 좌표 = Unity `(x, 0, z)`.

| Nav2 맵 | Unity |
|---------|-------|
| x (→) | X (→) |
| y (↑) | Z (↑) |
| 높이 없음 | Y (↑) — 층별로 오프셋 |

**검증 방법**:

1. `POI_ElevatorA_1F` GameObject 위치: `(10, 0, 5)` 확인
2. Nav2 맵 `floor_1/occupancy.yaml`에서 엘레베이터 셀 좌표 확인
3. 두 좌표가 일치하면 동기화 성공

### 11.2 ROS 맵 파일에서 건물 치수 확인

```bash
# Nav2 occupancy map 메타데이터 확인
cat ~/ros_v4/src/robot/delivery_robot_nav/maps/floor_1/occupancy.yaml
```

예상 출력:
```yaml
image: occupancy.pgm
resolution: 0.05       # 5cm per pixel
origin: [0.0, 0.0, 0.0]
negate: 0
occupied_thresh: 0.65
free_thresh: 0.196
```

Unity 건물 벽의 위치가 이 맵의 점유 셀과 일치하는지 확인합니다.

### 11.3 Unity 씬에서 맵 Export

Unity 씬의 건물을 기반으로 Nav2가 사용할 2D occupancy map을 생성하는 유틸리티:

```csharp
// Assets/Scripts/Utils/OccupancyMapExporter.cs
using UnityEngine;
using System.IO;

/// <summary>
/// Unity 씬의 특정 층을 위에서 내려다보며 Raycast로
/// occupancy grid map (.pgm + .yaml)을 생성합니다.
/// Editor 전용 도구 (메뉴: Tools → Export Occupancy Map).
/// </summary>
public class OccupancyMapExporter : MonoBehaviour
{
    [Header("Map Settings")]
    [SerializeField] private float resolution = 0.05f;  // m/pixel
    [SerializeField] private float mapWidth   = 25f;    // meters
    [SerializeField] private float mapHeight  = 15f;    // meters
    [SerializeField] private float raycastHeightY = 1.0f; // 어느 높이에서 수직 Raycast

    [SerializeField] private string outputDir = "Assets/Maps";
    [SerializeField] private int    floorId   = 1;

    [Header("Layers to include")]
    [SerializeField] private LayerMask obstacleLayers;

    [ContextMenu("Export Occupancy Map")]
    public void Export()
    {
        int pixW = Mathf.RoundToInt(mapWidth  / resolution);
        int pixH = Mathf.RoundToInt(mapHeight / resolution);
        byte[] pixels = new byte[pixW * pixH];

        for (int px = 0; px < pixW; px++)
        {
            for (int py = 0; py < pixH; py++)
            {
                float worldX = px * resolution;
                float worldZ = py * resolution;
                Vector3 origin = new Vector3(worldX, raycastHeightY, worldZ);

                // 수직 아래로 Raycast
                bool hit = Physics.Raycast(origin, Vector3.down, 2f, obstacleLayers);

                // PGM: 0=occupied(검정), 255=free(흰색)
                pixels[py * pixW + px] = hit ? (byte)0 : (byte)255;
            }
        }

        // PGM 파일 저장
        if (!Directory.Exists(outputDir))
            Directory.CreateDirectory(outputDir);

        string pgmPath  = $"{outputDir}/floor_{floorId}_occupancy.pgm";
        string yamlPath = $"{outputDir}/floor_{floorId}_occupancy.yaml";

        // PGM P5 (binary) 포맷
        using (var fs = new FileStream(pgmPath, FileMode.Create))
        using (var bw = new BinaryWriter(fs))
        {
            string header = $"P5\n{pixW} {pixH}\n255\n";
            bw.Write(System.Text.Encoding.ASCII.GetBytes(header));
            bw.Write(pixels);
        }

        // YAML 메타데이터
        string yaml = $@"image: floor_{floorId}_occupancy.pgm
resolution: {resolution}
origin: [0.0, 0.0, 0.0]
negate: 0
occupied_thresh: 0.65
free_thresh: 0.196
";
        File.WriteAllText(yamlPath, yaml);

        Debug.Log($"[OccupancyMapExporter] Exported {pixW}x{pixH} map to {pgmPath}");
    }
}
```

사용 방법:
1. 씬에 빈 GameObject 생성 → `OccupancyMapExporter` 컴포넌트 추가
2. `obstacleLayers`: `Building` 레이어 선택
3. `floorId` = 1 설정 후 Inspector 우클릭 → **Export Occupancy Map**
4. 생성된 `.pgm`, `.yaml`을 `src/robot/delivery_robot_nav/maps/floor_1/`로 복사

### 11.4 Nav2 맵 검증

```bash
# 생성된 맵 ROS2에서 확인
ros2 run nav2_map_server map_server --ros-args -p yaml_filename:=floor_1_occupancy.yaml
ros2 run rviz2 rviz2
# rviz2에서 Map 토픽 추가: /map
```

---

## 12. 동적 요소 — 사람 NPC

**예상 소요 시간: 3~4시간**

### 12.1 NavMesh 설정

각 층별 NavMesh Surface를 별도로 구워야 합니다 (층간 이동 없음).

```
Floor_1/NavMesh_1F 에 NavMesh Surface 컴포넌트 추가:
  - Agent Type: Humanoid
  - Collect Objects: Volume
  - Include Layers: Building
  - Geometry: Render Meshes

Window → AI → Navigation → Bake (각 층마다)
```

### 12.2 NPC 스크립트

```csharp
// Assets/Scripts/NPC/NPCWanderer.cs
using UnityEngine;
using UnityEngine.AI;
using System.Collections;

/// <summary>
/// 사무실 NPC. NavMesh 위에서 랜덤 waypoint를 순회하며 이동.
/// 로봇과 충돌 시 잠시 멈추는 행동 포함.
/// </summary>
[RequireComponent(typeof(NavMeshAgent))]
[RequireComponent(typeof(Animator))]
public class NPCWanderer : MonoBehaviour
{
    [Header("Waypoints")]
    [SerializeField] private Transform[] waypoints;  // 순찰 지점들
    [SerializeField] private float       waypointRadius = 0.5f;
    [SerializeField] private float       waitTimeMin    = 2f;
    [SerializeField] private float       waitTimeMax    = 8f;

    [Header("Movement")]
    [SerializeField] private float moveSpeed   = 1.2f; // m/s (사람 보행 속도)
    [SerializeField] private float turnSpeed   = 120f;

    private NavMeshAgent _agent;
    private Animator     _animator;
    private bool         _isWaiting = false;
    private int          _currentWaypoint = 0;

    static readonly int ANIM_SPEED = Animator.StringToHash("Speed");

    void Start()
    {
        _agent              = GetComponent<NavMeshAgent>();
        _animator           = GetComponent<Animator>();
        _agent.speed        = moveSpeed;
        _agent.angularSpeed = turnSpeed;

        if (waypoints.Length > 0)
            StartCoroutine(WaypointLoop());
    }

    void Update()
    {
        float speed = _agent.velocity.magnitude;
        _animator.SetFloat(ANIM_SPEED, speed);
    }

    private IEnumerator WaypointLoop()
    {
        while (true)
        {
            if (!_isWaiting)
            {
                Transform target = waypoints[_currentWaypoint];
                _agent.SetDestination(target.position);

                // 목적지 도착 대기
                yield return new WaitUntil(() =>
                    !_agent.pathPending &&
                    _agent.remainingDistance < waypointRadius);

                // 잠시 대기
                _isWaiting = true;
                float waitTime = Random.Range(waitTimeMin, waitTimeMax);
                yield return new WaitForSeconds(waitTime);
                _isWaiting = false;

                // 다음 waypoint
                _currentWaypoint = (_currentWaypoint + 1) % waypoints.Length;
            }
            yield return null;
        }
    }

    // 로봇과 충돌 시 잠시 멈춤
    void OnTriggerEnter(Collider other)
    {
        if (other.CompareTag("Robot"))
            StartCoroutine(AvoidRobot());
    }

    private IEnumerator AvoidRobot()
    {
        _agent.isStopped = true;
        yield return new WaitForSeconds(2f);
        _agent.isStopped = false;
    }
}
```

### 12.3 NPC 배치

| NPC | 층 | 초기 위치 | waypoints |
|----|----|---------|----|
| NPC_01 | 2F | (14, 3.7, 5) | 2층 복도 4~6개 지점 |
| NPC_02 | 3F | (15, 6.9, 6) | 3층 복도 4~6개 지점 |

NPC Trigger Collider (충돌 감지용):
- `SphereCollider`, Radius=1.0m, `Is Trigger=true`

---

## 13. 트러블슈팅

### 13.1 ROS-TCP 연결 안 됨

**증상**: Unity Play 후 Game View에 `ROS Disconnected` 표시

**해결책**:
```bash
# 1. ROS-TCP-Endpoint 실행 여부 확인
ps aux | grep ros_tcp_endpoint

# 2. 포트 리스닝 확인
netstat -tlnp | grep 10000

# 3. 방화벽 확인
sudo ufw status
sudo ufw allow 10000/tcp

# 4. Unity ROS Settings IP 확인
# Robotics → ROS Settings → ROS IP = 실제 ROS 서버 IP

# 5. ROS_DOMAIN_ID 일치 여부 확인 (config/servers.yaml: domain_id=42)
echo $ROS_DOMAIN_ID   # 42여야 함
export ROS_DOMAIN_ID=42
```

### 13.2 좌표계 불일치 (로봇이 반대 방향으로 이동)

**증상**: `/cmd_vel`로 전진 명령 시 로봇이 뒤로 이동

**원인**: Unity ↔ ROS 좌표 변환 오류

**해결책**: `OmniWheelController.cs`의 좌표 변환 부호 확인:
```csharp
// ROS x(forward) → Unity Z(forward) 확인
_targetLinearVel = new Vector3(
    -(float)twist.linear.y,  // 이 부호가 맞는지 확인
    0,
    (float)twist.linear.x   // 이 부호가 맞는지 확인
);
```

**디버깅**: `GroundTruthPosePublisher` 데이터와 실제 Transform을 비교:
```bash
ros2 topic echo /sim/ground_truth/pose --once
```

### 13.3 Camera 이미지가 까만 화면

**증상**: `/sim/camera/rgb` echo 시 데이터가 0으로 가득 참

**해결책**:
1. `Camera.targetTexture`에 RenderTexture가 할당되어 있는지 확인
2. Camera의 `Culling Mask`가 아무것도 제외하지 않는지 확인
3. URP에서 Camera Stack이 올바른지 확인 (`Base Camera` + `Overlay` 구조)
4. `ReadPixels` 전에 `RenderTexture.active`가 올바로 설정되었는지 확인

```csharp
// 디버깅: 첫 번째 픽셀 색상 출력
Color firstPixel = _texture2D.GetPixel(0, 0);
Debug.Log($"First pixel: {firstPixel}");
```

### 13.4 LiDAR 데이터가 모두 Infinity

**증상**: `ros2 topic echo /sim/scan` 시 ranges가 모두 `inf`

**해결책**:
1. `LaserScanPublisher`의 `hitLayers`에 `Building` 레이어가 포함되어 있는지 확인
2. 건물 오브젝트가 해당 레이어에 설정되어 있는지 확인
3. Raycast 방향이 올바른지 확인 (`transform.forward` 기준)
4. `Physics.Raycast`의 `maxDistance`가 건물 크기보다 큰지 확인 (12m)

```csharp
// 디버깅: 첫 번째 ray를 에디터에서 시각화
Debug.DrawRay(transform.position, transform.forward * 12f, Color.red, 0.1f);
```

### 13.5 ArticulationBody 관절이 떨림

**증상**: 팔 관절이 목표 각도에서 진동함

**해결책** (`Project Settings → Physics`):
- Default Solver Iterations: **20**으로 증가
- Default Solver Velocity Iterations: **20**으로 증가

각 `ArticulationBody` Drive 설정:
```
Stiffness: 50000  (너무 높으면 불안정)
Damping:   5000   (너무 낮으면 진동)
Force Limit: 500
```

### 13.6 Rigidbody 스레드 오류

**증상**: `SetPositionAndRotation can only be called from the main thread.`

**해결책**: `UnityMainThreadDispatcher` 사용을 모든 ROS 콜백에 적용합니다.

```bash
# UnityMainThreadDispatcher 패키지 설치
# Package Manager → Add from git URL:
# https://github.com/PimDeWitte/UnityMainThreadDispatcher.git
```

모든 ROS Subscribe 콜백에 래핑:
```csharp
_ros.Subscribe<TwistMsg>("/cmd_vel", msg =>
    UnityMainThreadDispatcher.Instance.Enqueue(() => HandleCmdVel(msg)));
```

### 13.7 엘레베이터 문이 열리지 않음

**증상**: `/sim/elevator/door_cmd` 발행 시 문이 움직이지 않음

**해결책**:
1. `doorAnimator` 참조가 연결되어 있는지 확인
2. Animator Controller에 `Open`, `Close` Trigger 파라미터가 있는지 확인
3. `UnityMainThreadDispatcher.Instance.Enqueue` 래핑 확인
4. Animation Clip이 `Loop`가 아닌지 확인 (Opening/Closing은 한 번만 재생)

### 13.8 NavMesh NPC가 이동하지 않음

**증상**: NPC가 목적지 설정 후 제자리에서 멈춤

**해결책**:
1. 각 층의 NavMesh Surface가 구워져 있는지 확인 (`Window → AI → Navigation → Bake`)
2. NPC의 초기 위치가 NavMesh 위에 있는지 확인 (OffMeshLink 필요할 수 있음)
3. Waypoint Transform들이 NavMesh 위에 있는지 확인
4. `NavMeshAgent.isOnNavMesh` 런타임 확인:
```csharp
Debug.Log($"[NPC] isOnNavMesh: {GetComponent<NavMeshAgent>().isOnNavMesh}");
```

### 13.9 MuJoCo Plugin 충돌

**증상**: `DllNotFoundException: mujoco` 오류

**해결책**:
1. MuJoCo 공식 라이브러리(`.dll`/`.so`)가 `Assets/Plugins/` 폴더에 있는지 확인
2. Windows: `mujoco.dll` → `Assets/Plugins/x86_64/`
3. Linux: `libmujoco.so` → `Assets/Plugins/Linux/x86_64/`
4. Unity 재시작 후 재시도

### 13.10 성능 이슈 (FPS 저하)

**증상**: Play 중 FPS가 10 미만으로 떨어짐

**해결책**:

| 원인 | 해결책 |
|------|--------|
| Camera RenderTexture 해상도 높음 | RGB를 1280×720으로, Depth를 640×480으로 낮춤 |
| LiDAR 샘플 수 과다 | numSamples를 180으로 낮춤 (2도 간격) |
| IMU 발행 빈도 과다 | `FixedUpdate` 대신 `Update` + 빈도 제한 |
| 택배가 많아 FindGameObjectsWithTag 느림 | PackageManager에서 List로 관리 |
| Static Batching 미설정 | 건물 Structure를 모두 Static으로 설정 |

```csharp
// PackagePosesPublisher를 FindGameObjectsWithTag 대신 캐시 방식으로 개선
// PackageManager가 패키지 목록을 직접 관리하고 공유
public static List<PackageObject> ActivePackages = new List<PackageObject>();
```

---

## 부록 A. 파일 구조

```
Assets/
├── Prefabs/
│   ├── Packages/
│   │   ├── Package_SmallEnvelope.prefab
│   │   ├── Package_SmallBox.prefab
│   │   ├── Package_MediumBox.prefab
│   │   └── Package_LargeBox.prefab
│   └── NPC/
│       └── NPC_Wanderer.prefab
├── Scripts/
│   ├── ROS/
│   │   ├── ROSManager.cs
│   │   └── CmdVelSubscriber.cs
│   ├── Robot/
│   │   ├── OmniWheelController.cs
│   │   └── ArmJointController.cs
│   ├── Sensors/
│   │   ├── ImagePublisher.cs
│   │   ├── DepthImagePublisher.cs
│   │   ├── CameraInfoPublisher.cs
│   │   ├── LaserScanPublisher.cs
│   │   ├── ImuPublisher.cs
│   │   ├── GroundTruthPosePublisher.cs
│   │   └── PackagePosesPublisher.cs
│   ├── Elevator/
│   │   ├── ElevatorController.cs
│   │   └── ElevatorButtonPanel.cs
│   ├── Package/
│   │   ├── PackageObject.cs
│   │   └── PackageManager.cs
│   ├── Building/
│   │   └── POIMarker.cs
│   ├── NPC/
│   │   └── NPCWanderer.cs
│   └── Utils/
│       └── OccupancyMapExporter.cs
├── Shaders/
│   └── DepthCapture.shader
├── Materials/
│   ├── Building/
│   └── Packages/
├── Animations/
│   └── Elevator/
│       ├── ElevatorDoor.controller
│       ├── DoorOpening.anim
│       └── DoorClosing.anim
├── RosMessages/          ← 자동 생성 (Generate ROS Messages)
│   ├── sensor_msgs/
│   ├── geometry_msgs/
│   ├── std_msgs/
│   └── nav_msgs/
└── Maps/                 ← OccupancyMapExporter 출력
    ├── floor_1_occupancy.pgm
    ├── floor_1_occupancy.yaml
    ├── floor_2_occupancy.pgm
    └── floor_3_occupancy.pgm
```

## 부록 B. 예상 총 작업 시간

| 단계 | 작업 | 예상 시간 |
|------|------|----------|
| 1 | 환경 요구사항 확인 및 설치 | 0.5h |
| 2 | 프로젝트 초기 설정 | 1~2h |
| 3 | 씬 계층 구조 생성 | 0.5h |
| 4 | 건물 모델링 (3개 층) | 8~12h |
| 5 | 로봇 GameObject 설정 | 6~10h |
| 6 | 센서 시뮬레이션 구현 | 10~15h |
| 7 | 엘레베이터 구현 | 6~8h |
| 8 | 택배 오브젝트 구현 | 4~6h |
| 9 | ROS 컴포넌트 연결 | 1h |
| 10 | 테스트 및 디버깅 | 2~3h |
| 11 | Nav2 맵 동기화 | 3~4h |
| 12 | NPC 구현 | 3~4h |
| **합계** | | **45~66시간** |

> 3D 모델 에셋(로봇, 가구)이 준비되어 있으면 모델링 시간이 크게 줄어듭니다.
> 건물 구조를 기본 Cube로 프로토타입하면 1/3 시간으로 단축 가능합니다.

## 부록 C. 참고 자료

| 자료 | URL |
|------|-----|
| ROS-TCP-Connector 공식 문서 | https://github.com/Unity-Technologies/ROS-TCP-Connector |
| ROS-TCP-Endpoint | https://github.com/Unity-Technologies/ROS-TCP-Endpoint |
| MuJoCo Unity Plugin | https://github.com/google-deepmind/mujoco/tree/main/unity |
| UnityMainThreadDispatcher | https://github.com/PimDeWitte/UnityMainThreadDispatcher |
| Nav2 공식 문서 | https://navigation.ros.org |
| ROS2 Humble 문서 | https://docs.ros.org/en/humble |
| config/building.yaml | `/home/haechan/ros_v4/config/building.yaml` |
| config/robot.yaml | `/home/haechan/ros_v4/config/robot.yaml` |
| config/servers.yaml | `/home/haechan/ros_v4/config/servers.yaml` |
