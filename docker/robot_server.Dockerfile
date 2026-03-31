# Robot Server — Nav2, MoveIt2, EKF, LeRobot 배포 (Raspberry Pi 5)
FROM ros:humble-ros-base-jammy

ARG DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y \
    ros-humble-nav2-bringup \
    ros-humble-nav2-mppi-controller \
    ros-humble-moveit \
    ros-humble-robot-localization \
    ros-humble-behaviortree-cpp-v3 \
    ros-humble-rosbridge-server \
    ros-humble-cv-bridge \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

COPY docker/requirements/robot_server.txt /tmp/requirements.txt
RUN pip3 install --no-cache-dir -r /tmp/requirements.txt

WORKDIR /ros_v4
COPY . .
RUN /bin/bash -c "source /opt/ros/humble/setup.bash && \
    colcon build --cmake-args -DCMAKE_BUILD_TYPE=Release"

ENV ROS_DOMAIN_ID=42
RUN echo "source /opt/ros/humble/setup.bash" >> /root/.bashrc && \
    echo "source /ros_v4/install/setup.bash" >> /root/.bashrc

CMD ["/bin/bash", "-c", "source /opt/ros/humble/setup.bash && source install/setup.bash && ros2 launch src/robot/delivery_robot_nav/launch/bringup.launch.py"]
