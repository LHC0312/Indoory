"""
base_env.py — MuJoCo MJX 기반 로봇 환경 베이스 클래스

MJX: JAX 기반 GPU 병렬 시뮬레이션.
수천 개 환경을 동시에 실행 → RL 데이터 수집 가속.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Tuple, Optional, Any
import numpy as np


@dataclass
class EnvConfig:
    """환경 공통 설정."""
    num_envs: int = 256             # 병렬 환경 수 (MJX GPU 병렬)
    max_episode_steps: int = 200
    dt: float = 0.002               # MuJoCo 시뮬 스텝 (0.002s = 500Hz)
    control_dt: float = 0.02        # 제어 주기 (50Hz)
    seed: int = 42

    # Domain Randomization
    domain_rand: bool = True
    rand_object_pos: bool = True    # 물체 위치 랜덤화
    rand_object_size: bool = True   # 물체 크기 랜덤화
    rand_friction: bool = True      # 마찰계수 랜덤화
    rand_lighting: bool = True      # 조명 랜덤화
    rand_camera_noise: bool = True  # 카메라 노이즈 랜덤화


@dataclass
class StepResult:
    obs: Dict[str, np.ndarray]
    reward: float
    done: bool
    truncated: bool
    info: Dict[str, Any] = field(default_factory=dict)


class BaseManipEnv(ABC):
    """
    SO-100 팔 매니퓰레이션 환경 베이스.
    MuJoCo MJX로 GPU 가속 병렬 시뮬레이션.
    """

    def __init__(self, config: EnvConfig):
        self.config = config
        self._step_count = 0
        self._episode_count = 0
        self._mjx_model = None
        self._mjx_data = None

    def setup(self) -> None:
        """MJX 모델 로드 및 초기화."""
        try:
            import mujoco
            import mujoco.mjx as mjx
            import jax
            import jax.numpy as jnp
        except ImportError as e:
            raise ImportError(
                f"MuJoCo MJX 또는 JAX 미설치: {e}\n"
                "pip install mujoco[extras] jax[cuda12]"
            ) from e

        self._mjx = mjx
        self._jax = jax
        self._jnp = jnp
        self._load_model()

    @abstractmethod
    def _load_model(self) -> None:
        """MJCF XML 모델 로드."""
        ...

    @abstractmethod
    def _get_obs(self) -> Dict[str, np.ndarray]:
        """
        관측값 반환.
        Returns:
            {
              "rgb": (H, W, 3) uint8 시뮬 렌더링,
              "depth": (H, W) float32 미터,
              "joint_pos": (6,) 현재 조인트 각도,
              "joint_vel": (6,) 조인트 각속도,
              "ee_pose": (7,) [x,y,z,qx,qy,qz,qw] end-effector,
              "target_pos": (3,) 물체 위치,
            }
        """
        ...

    @abstractmethod
    def _compute_reward(self, obs: Dict[str, np.ndarray], action: np.ndarray) -> float:
        """리워드 계산."""
        ...

    @abstractmethod
    def _is_done(self, obs: Dict[str, np.ndarray]) -> bool:
        """에피소드 종료 조건."""
        ...

    @abstractmethod
    def reset(self, seed: Optional[int] = None) -> Dict[str, np.ndarray]:
        """환경 리셋. 도메인 랜덤화 적용."""
        ...

    def step(self, action: np.ndarray) -> StepResult:
        """
        환경 스텝.
        Args:
            action: (6,) 조인트 토크 또는 포즈 delta
        """
        self._step_count += 1
        self._apply_action(action)
        obs = self._get_obs()
        reward = self._compute_reward(obs, action)
        done = self._is_done(obs)
        truncated = self._step_count >= self.config.max_episode_steps

        if done or truncated:
            self._episode_count += 1
            self._step_count = 0

        return StepResult(obs=obs, reward=reward, done=done, truncated=truncated)

    def _apply_action(self, action: np.ndarray) -> None:
        """액션 적용 (MJX forward step)."""
        pass  # 서브클래스 또는 MJX vmapped step에서 구현

    def _domain_randomize(self) -> None:
        """도메인 랜덤화 (에피소드 초기화 시 호출)."""
        if not self.config.domain_rand:
            return
        # 카메라 노이즈, 조명, 물체 속성 변경
        pass
