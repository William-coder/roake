from glob import glob
from setuptools import find_packages, setup


package_name = "amr_modbus_bridge"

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
    zip_safe=False,
    maintainer="lllong",
    maintainer_email="user@example.com",
    description="Headless ROS2 TCP and Modbus bridge for StandardRobots AMR.",
    license="MIT",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "amr_modbus_server = amr_modbus_bridge.apps.server:main",
        ],
    },
)
