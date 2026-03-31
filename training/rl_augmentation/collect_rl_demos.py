#!/usr/bin/env python3
"""
collect_rl_demos.py — RL 정책 → LeRobot HuggingFace Dataset 변환

학습된 SAC 정책을 실행하여 성공 에피소드를 수집,
LeRobot Dataset 포맷으로 저장.
이후 텔레오퍼 데모와 혼합하여 ACT 학습.

사용법:
    python collect_rl_demos.py \\
        --policy checkpoints/grasp/sac_grasp_final.pth \\
        --task grasp \\
        --n_episodes 500 \\
        --output datasets/rl_grasp_v1
"""
import argparse
import logging
from pathlib import Path
import numpy as np

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--policy", required=True, help="SAC 체크포인트 경로")
    parser.add_argument("--task", choices=["grasp", "press"], default="grasp")
    parser.add_argument("--n_episodes", type=int, default=500)
    parser.add_argument("--output", default="training/rl_augmentation/datasets/rl_grasp_v1")
    parser.add_argument("--min_reward", type=float, default=5.0, help="성공 에피소드 최소 reward")
    parser.add_argument("--seed", type=int, default=0)
    return parser.parse_args()


class RLDemoCollector:
    """
    RL 정책으로 데모 수집 → LeRobot Dataset 포맷 저장.

    LeRobot Dataset 구조:
        episodes/
            episode_000000/
                observation.state  — joint_pos (6,)
                observation.images.top — (H, W, 3) uint8
                action             — joint_target (6,)
                reward             — float
                done               — bool
    """

    def __init__(self, policy, env, output_dir: Path, min_reward: float = 5.0):
        self.policy = policy
        self.env = env
        self.output_dir = output_dir
        self.min_reward = min_reward
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def collect(self, n_episodes: int, seed: int = 0) -> int:
        """
        Returns: 저장된 성공 에피소드 수
        """
        saved = 0
        total = 0

        for ep in range(n_episodes * 3):  # 성공 필터링하므로 3배 시도
            if saved >= n_episodes:
                break

            obs_dict = self.env.reset(seed=seed + ep)
            obs = self._flatten_obs(obs_dict)

            trajectory = []
            episode_reward = 0.0

            for t in range(self.env.config.max_episode_steps):
                action = self.policy.act(obs, deterministic=True)
                step = self.env.step(action)

                trajectory.append({
                    "obs": obs_dict,
                    "action": action,
                    "reward": step.reward,
                    "done": step.done,
                })
                episode_reward += step.reward
                obs_dict = step.obs
                obs = self._flatten_obs(obs_dict)

                if step.done or step.truncated:
                    break

            total += 1
            # 성공 에피소드만 저장
            if episode_reward >= self.min_reward:
                self._save_episode(trajectory, saved)
                saved += 1
                if saved % 50 == 0:
                    logger.info(f"[Collect] {saved}/{n_episodes} 저장 (총 {total} 에피소드)")

        logger.info(f"[Collect] 완료: {saved} 성공 / {total} 전체 (성공률={saved/max(total,1)*100:.1f}%)")
        return saved

    def _save_episode(self, trajectory: list, episode_idx: int) -> None:
        ep_dir = self.output_dir / f"episode_{episode_idx:06d}"
        ep_dir.mkdir(exist_ok=True)

        joint_pos_list = []
        action_list = []
        rgb_list = []
        reward_list = []

        for step in trajectory:
            obs = step["obs"]
            joint_pos_list.append(obs.get("joint_pos", np.zeros(6)))
            action_list.append(step["action"])
            rgb_list.append(obs.get("rgb", np.zeros((240, 320, 3), dtype=np.uint8)))
            reward_list.append(step["reward"])

        np.save(ep_dir / "observation.state.npy", np.array(joint_pos_list))
        np.save(ep_dir / "action.npy", np.array(action_list))
        np.save(ep_dir / "reward.npy", np.array(reward_list))

        # RGB는 압축 저장
        import cv2
        for i, frame in enumerate(rgb_list):
            cv2.imwrite(str(ep_dir / f"frame_{i:04d}.jpg"), frame)

    def _flatten_obs(self, obs_dict: dict) -> np.ndarray:
        parts = []
        for key in ["joint_pos", "joint_vel", "ee_pose", "target_pos"]:
            if key in obs_dict:
                parts.append(obs_dict[key].flatten())
        flat = np.concatenate(parts) if parts else np.zeros(32)
        target_dim = 32
        if len(flat) < target_dim:
            flat = np.pad(flat, (0, target_dim - len(flat)))
        return flat[:target_dim].astype(np.float32)


def main():
    args = parse_args()
    output_dir = Path(args.output)

    from envs import GraspEnv, PressEnv, EnvConfig
    env_cfg = EnvConfig(seed=args.seed)
    env = GraspEnv(env_cfg) if args.task == "grasp" else PressEnv(env_cfg)

    from policies.sac_policy import SACPolicy, SACConfig
    policy = SACPolicy(SACConfig())
    policy.build()
    policy.load(args.policy)

    collector = RLDemoCollector(policy, env, output_dir, args.min_reward)
    n_saved = collector.collect(args.n_episodes, args.seed)

    logger.info(f"[Collect] LeRobot Dataset 저장 완료: {output_dir} ({n_saved} episodes)")
    logger.info("다음 단계: lerobot train --policy=act --dataset=<rl+teleop 혼합 데이터셋>")


if __name__ == "__main__":
    main()
