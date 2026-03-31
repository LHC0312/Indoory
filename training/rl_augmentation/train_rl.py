#!/usr/bin/env python3
"""
train_rl.py — RL augmentation 학습 메인

사용법:
    python train_rl.py --task grasp --steps 1_000_000 --seed 42
    python train_rl.py --task press --steps 500_000

학습 완료 후:
    collect_rl_demos.py로 HF Dataset 변환
    → LeRobot ACT 학습 데이터에 혼합
"""
import argparse
import logging
import time
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", choices=["grasp", "press"], default="grasp")
    parser.add_argument("--steps", type=int, default=1_000_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--save_dir", default="training/rl_augmentation/checkpoints")
    parser.add_argument("--log_interval", type=int, default=1000)
    parser.add_argument("--eval_interval", type=int, default=10_000)
    parser.add_argument("--num_envs", type=int, default=256)
    return parser.parse_args()


def train(args):
    save_dir = Path(args.save_dir) / args.task
    save_dir.mkdir(parents=True, exist_ok=True)

    # 환경 생성
    from envs import GraspEnv, PressEnv, EnvConfig
    env_cfg = EnvConfig(num_envs=args.num_envs, seed=args.seed)
    env = GraspEnv(env_cfg) if args.task == "grasp" else PressEnv(env_cfg)

    try:
        env.setup()
    except ImportError as e:
        logger.warning(f"MJX 미설치, 단일 환경 모드로 진행: {e}")

    # SAC 정책
    from policies.sac_policy import SACPolicy, SACConfig
    sac_cfg = SACConfig(
        obs_dim=32,             # TODO: 실제 obs flatten 차원
        action_dim=6,
        device=args.device,
    )
    policy = SACPolicy(sac_cfg)
    policy.build()

    from policies.sac_policy import ReplayBuffer
    buffer = ReplayBuffer(sac_cfg.obs_dim, sac_cfg.action_dim, sac_cfg.buffer_size)

    logger.info(f"[RL] 학습 시작: task={args.task} steps={args.steps:,}")

    obs_dict = env.reset(seed=args.seed)
    obs = _flatten_obs(obs_dict)

    total_reward = 0.0
    episode_rewards = []
    t_start = time.time()

    for step in range(1, args.steps + 1):
        # 탐색
        if step < sac_cfg.warmup_steps:
            action = _random_action(sac_cfg.action_dim)
        else:
            action = policy.act(obs)

        step_result = env.step(action)
        next_obs = _flatten_obs(step_result.obs)
        total_reward += step_result.reward
        buffer.add(obs, action, step_result.reward, next_obs, float(step_result.done))

        obs = next_obs
        if step_result.done or step_result.truncated:
            episode_rewards.append(total_reward)
            total_reward = 0.0
            obs_dict = env.reset()
            obs = _flatten_obs(obs_dict)

        # SAC 업데이트
        if step >= sac_cfg.warmup_steps and buffer.size >= sac_cfg.batch_size:
            # batch = buffer.sample(sac_cfg.batch_size)
            # _update_sac(policy, batch)  # TODO: 실제 업데이트 구현
            pass

        # 로그
        if step % args.log_interval == 0 and episode_rewards:
            elapsed = time.time() - t_start
            mean_r = sum(episode_rewards[-10:]) / min(len(episode_rewards), 10)
            logger.info(
                f"[RL] step={step:,} mean_reward(10ep)={mean_r:.3f} "
                f"episodes={len(episode_rewards)} elapsed={elapsed:.0f}s"
            )

        # 체크포인트
        if step % args.eval_interval == 0:
            ckpt_path = save_dir / f"sac_{args.task}_step{step}.pth"
            policy.save(str(ckpt_path))
            logger.info(f"[RL] 체크포인트 저장: {ckpt_path}")

    # 최종 저장
    final_path = save_dir / f"sac_{args.task}_final.pth"
    policy.save(str(final_path))
    logger.info(f"[RL] 학습 완료. 최종 저장: {final_path}")


def _flatten_obs(obs_dict: dict) -> "np.ndarray":
    import numpy as np
    parts = []
    for key in sorted(obs_dict.keys()):
        v = obs_dict[key]
        if v.dtype in (np.uint8,):
            # RGB는 flatten하지 않고 평균
            parts.append(v.mean(axis=(0, 1)) if v.ndim == 3 else v.flatten())
        else:
            parts.append(v.flatten())
    flat = np.concatenate(parts)
    # 고정 크기 맞추기 (패딩)
    target_dim = 32
    if len(flat) < target_dim:
        flat = np.pad(flat, (0, target_dim - len(flat)))
    return flat[:target_dim].astype(np.float32)


def _random_action(action_dim: int) -> "np.ndarray":
    import numpy as np
    return np.random.uniform(-1, 1, action_dim).astype(np.float32)


if __name__ == "__main__":
    args = parse_args()
    train(args)
