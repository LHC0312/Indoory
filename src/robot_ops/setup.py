from setuptools import setup

package_name = "delivery_robot_ops"

setup(
    name=package_name,
    version="0.1.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", [f"resource/{package_name}"]),
        (f"share/{package_name}", ["package.xml"]),
    ],
    install_requires=["setuptools", "PyYAML"],
    zip_safe=True,
    maintainer="Delivery Robot Team",
    maintainer_email="dev@delivery-robot.local",
    description="Robot server operational helpers.",
    license="Apache-2.0",
    entry_points={
        "console_scripts": [
            "floor_map_switcher_node = delivery_robot_ops.floor_map_switcher_node:main",
        ],
    },
)
