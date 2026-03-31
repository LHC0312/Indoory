"""
grasp_env.py — 택배 잡기 MuJoCo MJX 환경

목표: SO-100 팔로 다양한 택배 박스 잡기 성공률 최대화.
성공 기준: 물체를 들어올려 목표 높이 이상 유지.

도메인 랜덤화:
- 물체 위치: ±15cm 범위
- 물체 크기: 소형 봉투~중형 박스
- 마찰계수: 0.3~1.5
- 카메라 노이즈: gaussian + dropout
- 조명: 밝기 ±30%
"""
import numpy as np
from typing import Dict, Optional
from .base_env import BaseManipEnv, EnvConfig, StepResult

# 택배 프리셋 (v4 plans의 packages 섹션)
PACKAGE_PRESETS = [
    {"name": "small_envelope", "size": [0.20, 0.15, 0.03], "mass": 0.05},
    {"name": "small_box",      "size": [0.15, 0.10, 0.08], "mass": 0.15},
    {"name": "medium_box",     "size": [0.25, 0.20, 0.15], "mass": 0.25},
]


class GraspEnv(BaseManipEnv):
    """
    택배 잡기 환경.

    Action space: (6,) — SO-100 조인트 목표 각도 (라디안)
    Observation:
        rgb: (240, 320, 3)
        depth: (240, 320)
        joint_pos: (6,)
        ee_pose: (7,)
        target_pos: (3,)
        target_size: (3,)
    """

    MJCF_PATH = "training/rl_augmentation/assets/so100_grasp.xml"

    def __init__(self, config: Optional[EnvConfig] = None):
        super().__init__(config or EnvConfig())
        self._package_preset = None
        self._target_height = 0.15     # 들어올릴 목표 높이 (m)
        self._grasp_success = False

    def _load_model(self) -> None:
        """MJCF 모델 로드. MJX로 GPU 배치 준비."""
        try:
            import mujoco
            # model = mujoco.MjModel.from_xml_path(self.MJCF_PATH)
            # self._mjx_model = self._mjx.put_model(model)
            pass  # XML 파일 생성 후 활성화
        except Exception as e:
            # 모델 파일 없으면 경고만 (Phase 5에서 완성)
            import logging
            logging.getLogger(__name__).warning(f"GraspEnv MJCF 로드 실패 (정상): {e}")

    def reset(self, seed: Optional[int] = None) -> Dict[str, np.ndarray]:
        rng = np.random.default_rng(seed)
        self._step_count = 0
        self._grasp_success = False

        # 도메인 랜덤화
        preset_idx = rng.integers(0, len(PACKAGE_PRESETS))
        self._package_preset = PACKAGE_PRESETS[preset_idx].copy()

        if self.config.rand_object_size:
            scale = rng.uniform(0.85, 1.15)
            self._package_preset["size"] = [s * scale for s in self._package_preset["size"]]

        # 물체 위치 랜덤화 (테이블 위 ±15cm)
        self._target_pos = np.array([
            0.35 + rng.uniform(-0.15, 0.15),  # x: 팔 앞
            0.0  + rng.uniform(-0.15, 0.15),  # y: 좌우
            0.02,                              # z: 테이블 위
        ])

        return self._get_obs()

    def _get_obs(self) -> Dict[str, np.ndarray]:
        # TODO: MJX 렌더링 및 실제 상태 반환
        # 현재는 플레이스홀더
        H, W = 240, 320
        obs = {
            "rgb": np.zeros((H, W, 3), dtype=np.uint8),
            "depth": np.zeros((H, W), dtype=np.float32),
            "joint_pos": np.zeros(6, dtype=np.float32),
            "joint_vel": np.zeros(6, dtype=np.float32),
            "ee_pose": np.array([0.35, 0.0, 0.3, 0, 0, 0, 1], dtype=np.float32),
            "target_pos": getattr(self, "_target_pos", np.zeros(3, dtype=np.float32)),
            "target_size": np.array(
                getattr(self, "_package_preset", PACKAGE_PRESETS[0])["size"],
                dtype=np.float32
            ),
        }
        return obs

    def _compute_reward(self, obs: Dict[str, np.ndarray], action: np.ndarray) -> float:
        """
        Reward shaping (sparse + dense 혼합):
        - Dense: ee_to_object 거리 감소 → 양수
        - Dense: object_height 증가 → 양수
        - Sparse: 성공 시 +10
        - Sparse: 물체 떨어뜨리면 -5
        """
        ee_pos = obs["ee_pose"][:3]
        target_pos = obs["target_pos"]
        obj_height = target_pos[2]

        dist = float(np.linalg.norm(ee_pos - target_pos))
        r_approach = -dist * 1.0                            # 가까울수록 좋음

        height_above_table = max(0.0, obj_height - 0.02)
        r_lift = height_above_table * 5.0                  # 들어올릴수록 좋음

        r_success = 0.0
        if obj_height > self._target_height and not self._grasp_success:
            r_success = 10.0
            self._grasp_success = True

        r_action = -np.sum(np.abs(action)) * 0.01          # 에너지 페널티

        return r_approach + r_lift + r_success + r_action

    def _is_done(self, obs: Dict[str, np.ndarray]) -> bool:
        return self._grasp_success


class PressEnv(BaseManipEnv):
    """
    엘레베이터 버튼 누르기 환경.

    Action: (6,) SO-100 조인트 목표 + (1,) 누르기 힘
    Observation: rgb, depth, joint_pos, ee_pose, button_pos
    """

    def __init__(self, config: Optional[EnvConfig] = None):
        super().__init__(config or EnvConfig())
        self._button_pos = np.array([0.3, 0.0, 1.1])  # 기본 버튼 위치
        self._press_success = False
        self._press_force_threshold = 2.0  # N

    def _load_model(self) -> None:
        pass  # Phase 5에서 구현

    def reset(self, seed: Optional[int] = None) -> Dict[str, np.ndarray]:
        rng = np.random.default_rng(seed)
        self._step_count = 0
        self._press_success = False

        # 버튼 위치 랜덤화 (버튼 패널 상 ±3cm)
        self._button_pos = np.array([
            0.3 + rng.uniform(-0.05, 0.05),
            0.0 + rng.uniform(-0.03, 0.03),
            1.1 + rng.uniform(-0.03, 0.05),   # 높이 변화
        ])
        return self._get_obs()

    def _get_obs(self) -> Dict[str, np.ndarray]:
        H, W = 240, 320
        return {
            "rgb": np.zeros((H, W, 3), dtype=np.uint8),
            "depth": np.zeros((H, W), dtype=np.float32),
            "joint_pos": np.zeros(6, dtype=np.float32),
            "joint_vel": np.zeros(6, dtype=np.float32),
            "ee_pose": np.array([0.0, 0.0, 0.8, 0, 0, 0, 1], dtype=np.float32),
            "button_pos": self._button_pos.copy(),
            "button_pressed": np.array([float(self._press_success)]),
        }

    def _compute_reward(self, obs: Dict[str, np.ndarray], action: np.ndarray) -> float:
        ee_pos = obs["ee_pose"][:3]
        btn_pos = obs["button_pos"]
        dist = float(np.linalg.norm(ee_pos - btn_pos))

        r_approach = -dist * 2.0
        r_success = 10.0 if self._press_success else 0.0
        r_action = -np.sum(np.abs(action)) * 0.005

        return r_approach + r_success + r_action

    def _is_done(self, obs: Dict[str, np.ndarray]) -> bool:
        return self._press_success
