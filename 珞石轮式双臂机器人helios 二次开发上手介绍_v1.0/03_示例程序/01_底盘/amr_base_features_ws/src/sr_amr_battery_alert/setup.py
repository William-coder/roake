import os
from glob import glob

from setuptools import find_packages, setup

package_name = 'sr_amr_battery_alert'

setup(
  name=package_name,
  version='1.0.0',
  packages=find_packages(exclude=['test']),
  data_files=[
    ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
    ('share/' + package_name, ['package.xml']),
    (
      os.path.join('share', package_name, 'launch'),
      glob(os.path.join('launch', '*launch.[pxy]*')),
    ),
    (
      os.path.join('share', package_name, 'sounds'),
      glob(os.path.join('sounds', '*.wav')),
    ),
  ],
  install_requires=['setuptools'],
  zip_safe=True,
  maintainer='zhangxiao',
  maintainer_email='zhangxiao@standard-robots.com',
  description='Low battery voice alert for StandardRobots AMR',
  license='BSD-3-Clause',
  entry_points={
    'console_scripts': [
      'battery_alert_node = sr_amr_battery_alert.battery_alert_node:main',
    ],
  },
)
