from setuptools import find_packages, setup
import os
from glob import glob

package_name = 'delivery_robot_sim'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'),
            glob('launch/*.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Delivery Robot Team',
    maintainer_email='dev@delivery-robot.local',
    description='Sim Server ROS2 nodes',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'sensor_bridge_node  = delivery_robot_sim.sensor_bridge_node:main',
            'elevator_sim_node   = delivery_robot_sim.elevator_sim_node:main',
            'package_sim_node    = delivery_robot_sim.package_sim_node:main',
        ],
    },
)
