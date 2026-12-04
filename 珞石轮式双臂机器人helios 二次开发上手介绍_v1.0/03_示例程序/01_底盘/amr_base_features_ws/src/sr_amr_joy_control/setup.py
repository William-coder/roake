from glob import glob
from setuptools import find_packages, setup


package_name = "sr_amr_joy_control"

setup(
    name=package_name,
    version="1.0.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/launch", glob("launch/*.launch.py")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="lllong",
    maintainer_email="user@example.com",
    description="Fail-safe joystick teleoperation for StandardRobots AMR chassis.",
    license="BSD-3-Clause",
    entry_points={
        "console_scripts": [
            "joy_control_node = sr_amr_joy_control.joy_control_node:main",
        ],
    },
)
