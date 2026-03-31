# RL Augmentation — MuJoCo MJX 기반 보조 학습

## 전략

v4에서 LeRobot ACT가 primary이지만, **RL로 생성한 합성 데이터**로 ACT 학습을 증강.

### 왜 RL augmentation인가?
- ACT는 텔레오퍼 데모 10~30개만으로 학습 가능하지만, 다양한 물체 형태/위치에 취약
- MuJoCo MJX (JAX 기반 GPU 가속) → 수천 개 sim trajectory 생성 → ACT 학습 데이터 풀 확대
- Sim-to-real gap은 DA3 depth + domain randomization으로 완화

### 학습 파이프라인

```
1. MuJoCo MJX 환경 구성 (envs/grasp_env.py, envs/press_env.py)
2. SAC/TD3 RL 학습 (policies/sac_policy.py)
   - Reward shaping (rewards/grasp_reward.py)
   - Domain randomization (물체 위치/크기/마찰, 조명, 카메라 노이즈)
3. RL 궤적 → LeRobot HuggingFace Dataset 포맷 변환
4. 텔레오퍼 데모 + RL 궤적 혼합 → ACT 학습
5. lerobot_act.params.rl_augmented: true 로 배포
```

### 파일 구조
```
rl_augmentation/
├── envs/
│   ├── grasp_env.py        # 택배 잡기 MJX 환경
│   ├── press_env.py        # 버튼 누르기 MJX 환경
│   └── base_env.py         # 공통 base
├── policies/
│   ├── sac_policy.py       # SAC (Soft Actor-Critic)
│   ├── td3_policy.py       # TD3 (Twin Delayed DDPG)
│   └── networks.py         # Actor/Critic 네트워크
├── rewards/
│   ├── grasp_reward.py     # 잡기 reward shaping
│   └── press_reward.py     # 버튼 누르기 reward
├── train_rl.py             # 학습 메인
├── collect_rl_demos.py     # RL → HF Dataset 변환
└── configs/
    ├── sac_grasp.yaml
    └── sac_press.yaml
```
