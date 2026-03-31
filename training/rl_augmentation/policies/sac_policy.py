"""
sac_policy.py — Soft Actor-Critic (SAC) 정책

SO-100 팔 매니퓰레이션용 SAC.
학습된 정책은:
1. config/models.yaml의 rl_sac 모델로 직접 배포
2. LeRobot ACT 학습 데이터 augmentation용 궤적 생성

JAX/Flax 기반 (MuJoCo MJX와 호환).
"""
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple
import numpy as np


@dataclass
class SACConfig:
    obs_dim: int = 32               # 관측 차원 (flatten)
    action_dim: int = 6             # SO-100 조인트 수
    hidden_dim: int = 256
    num_critics: int = 2            # SAC twin critics
    gamma: float = 0.99
    tau: float = 0.005              # target network soft update
    alpha: float = 0.2              # entropy coefficient (auto-tune 가능)
    auto_alpha: bool = True         # entropy 자동 조정
    lr_actor: float = 3e-4
    lr_critic: float = 3e-4
    lr_alpha: float = 3e-4
    batch_size: int = 256
    buffer_size: int = 1_000_000
    warmup_steps: int = 10_000
    update_freq: int = 1            # 스텝마다 업데이트
    grad_clip: float = 1.0
    device: str = "cuda"


class ReplayBuffer:
    """경험 재플레이 버퍼."""

    def __init__(self, obs_dim: int, action_dim: int, max_size: int = 1_000_000):
        self.max_size = max_size
        self.ptr = 0
        self.size = 0

        self.obs = np.zeros((max_size, obs_dim), dtype=np.float32)
        self.next_obs = np.zeros((max_size, obs_dim), dtype=np.float32)
        self.actions = np.zeros((max_size, action_dim), dtype=np.float32)
        self.rewards = np.zeros((max_size, 1), dtype=np.float32)
        self.dones = np.zeros((max_size, 1), dtype=np.float32)

    def add(self, obs, action, reward, next_obs, done):
        self.obs[self.ptr] = obs
        self.actions[self.ptr] = action
        self.rewards[self.ptr] = reward
        self.next_obs[self.ptr] = next_obs
        self.dones[self.ptr] = done
        self.ptr = (self.ptr + 1) % self.max_size
        self.size = min(self.size + 1, self.max_size)

    def sample(self, batch_size: int) -> Dict[str, np.ndarray]:
        idx = np.random.randint(0, self.size, batch_size)
        return {
            "obs": self.obs[idx],
            "actions": self.actions[idx],
            "rewards": self.rewards[idx],
            "next_obs": self.next_obs[idx],
            "dones": self.dones[idx],
        }


class SACPolicy:
    """
    SAC 학습 및 추론 클래스.

    주요 메서드:
        train(env, total_steps): RL 학습
        act(obs): 추론 (LeRobot 배포용)
        save(path): 정책 저장
        load(path): 정책 로드
    """

    def __init__(self, config: Optional[SACConfig] = None):
        self.config = config or SACConfig()
        self._actor = None
        self._critics = None
        self._target_critics = None
        self._log_alpha = None

    def build(self) -> None:
        """네트워크 초기화. PyTorch 또는 JAX."""
        try:
            import torch
            import torch.nn as nn
            self._build_pytorch()
        except ImportError:
            try:
                import jax
                self._build_jax()
            except ImportError:
                raise ImportError("PyTorch 또는 JAX 필요")

    def _build_pytorch(self) -> None:
        import torch
        import torch.nn as nn

        cfg = self.config
        hidden = cfg.hidden_dim

        class MLP(nn.Module):
            def __init__(self, in_dim, out_dim):
                super().__init__()
                self.net = nn.Sequential(
                    nn.Linear(in_dim, hidden), nn.ReLU(),
                    nn.Linear(hidden, hidden), nn.ReLU(),
                    nn.Linear(hidden, out_dim),
                )
            def forward(self, x):
                return self.net(x)

        # Actor: obs → (mean, log_std) → tanh squashed action
        class SACActor(nn.Module):
            def __init__(self, obs_dim, action_dim):
                super().__init__()
                self.net = MLP(obs_dim, hidden)
                self.mean_layer = nn.Linear(hidden, action_dim)
                self.log_std_layer = nn.Linear(hidden, action_dim)
                self.LOG_STD_MIN = -20
                self.LOG_STD_MAX = 2

            def forward(self, obs):
                h = self.net.net[:-1](obs)  # hidden
                h = torch.relu(h[-2](h[-3](h[-4](obs))))
                # Simplified
                feat = self.net(obs)
                return feat

            def sample(self, obs):
                feat = self.net(obs)
                mean = self.mean_layer(feat)
                log_std = self.log_std_layer(feat).clamp(self.LOG_STD_MIN, self.LOG_STD_MAX)
                std = log_std.exp()
                dist = torch.distributions.Normal(mean, std)
                x = dist.rsample()
                action = torch.tanh(x)
                log_prob = dist.log_prob(x) - torch.log(1 - action.pow(2) + 1e-6)
                return action, log_prob.sum(-1, keepdim=True)

        self._actor = SACActor(cfg.obs_dim, cfg.action_dim)
        self._critics = nn.ModuleList([
            MLP(cfg.obs_dim + cfg.action_dim, 1)
            for _ in range(cfg.num_critics)
        ])
        device = cfg.device if cfg.device != "cuda" or __import__("torch").cuda.is_available() else "cpu"
        self._device = device
        self._actor = self._actor.to(device)
        self._critics = self._critics.to(device)

    def _build_jax(self) -> None:
        """JAX/Flax 구현 (MJX와 직접 연동 시 사용)."""
        # Phase 5에서 MJX vmapped 학습과 함께 구현
        pass

    def act(self, obs: np.ndarray, deterministic: bool = False) -> np.ndarray:
        """
        추론 (배포 시).
        Args:
            obs: (obs_dim,) flatten observation
        Returns:
            action: (action_dim,) [-1, 1]
        """
        if self._actor is None:
            return np.zeros(self.config.action_dim, dtype=np.float32)

        import torch
        with torch.no_grad():
            obs_t = torch.FloatTensor(obs).unsqueeze(0).to(self._device)
            action, _ = self._actor.sample(obs_t)
            if deterministic:
                # mean action
                feat = self._actor.net(obs_t)
                action = torch.tanh(self._actor.mean_layer(feat))
        return action.squeeze(0).cpu().numpy()

    def save(self, path: str) -> None:
        import torch
        torch.save({
            "actor": self._actor.state_dict() if self._actor else None,
            "critics": self._critics.state_dict() if self._critics else None,
            "config": self.config.__dict__,
        }, path)

    def load(self, path: str) -> None:
        import torch
        ckpt = torch.load(path, map_location=self.config.device)
        if self._actor is None:
            self.build()
        if ckpt["actor"]:
            self._actor.load_state_dict(ckpt["actor"])
        if ckpt["critics"]:
            self._critics.load_state_dict(ckpt["critics"])
