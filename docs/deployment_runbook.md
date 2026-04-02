# Deployment Runbook

## Scope
- Robot Server bring-up
- GPU Server bring-up
- Admin Web bring-up
- Preflight checks
- Smoke test and benchmark checklist

## 1. Preflight
```bash
cd /home/haechan/ros_v4
./deploy/preflight_check.sh
```

확인 항목:
- `config/building.yaml` 존재
- 층별 occupancy map 존재
- `ROS_DOMAIN_ID` / `RMW_IMPLEMENTATION` 확인
- 워크스페이스 `install/` 존재 여부

## 2. Bring-up Order
1. Admin Web
2. GPU Server
3. Robot Server
4. Sim Server 또는 실로봇 센서

## 3. Robot Server
```bash
cd /home/haechan/ros_v4
USE_SIM_TIME=false INITIAL_FLOOR=1 ./deploy/start_robot_server.sh
```

## 4. GPU Server
```bash
cd /home/haechan/ros_v4
./deploy/start_gpu_server.sh
```

## 5. Admin Web
```bash
cd /home/haechan/ros_v4
./deploy/start_admin_web.sh
```

## 6. Smoke Test
```bash
cd /home/haechan/ros_v4
./deploy/benchmark_smoke.sh
```

최소 확인 항목:
- `/floor_map_switcher/switch`
- `/map_server/load_map`
- `/global_loc/localize`
- `/cmd_vel`
- `/scan`
- `/imu/data`
- `/perception/pose`

## 7. Floor Switch Test
```bash
source /opt/ros/jazzy/setup.bash
source /home/haechan/ros_v4/install/setup.bash
ros2 service call /floor_map_switcher/switch delivery_robot_msgs/srv/SwitchFloor \
  "{target_floor: 2, force_relocalize: false}"
```

## 8. Benchmark Checklist
기록 항목:
- Robot Server boot time
- GPU Server boot time
- Admin Web boot time
- `/cmd_vel` latency
- `/scan` topic rate
- `/imu/data` topic rate
- `/perception/pose` topic rate
- floor switch success/failure count
- relocalization confidence

## 9. systemd Installation
```bash
sudo cp deploy/systemd/*.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable robot-server.service
sudo systemctl enable gpu-server.service
sudo systemctl enable admin-web.service
```

## 10. Notes
- 실환경 테스트와 HW 셋업 자체는 이 저장소 바깥 작업이므로 런북과 스크립트만 저장소에 포함합니다.
- `robot` 사용자/경로는 실제 장비 환경에 맞게 systemd 파일에서 조정해야 합니다.
