from setuptools import find_packages, setup

setup(
  name='transforms3d',
  version='0.4.2',
  packages=find_packages(exclude=['transforms3d.tests', 'transforms3d.tests.*']),
  data_files=[
    ('share/ament_index/resource_index/packages', ['resource/transforms3d_vendor']),
    ('share/transforms3d_vendor', ['package.xml']),
  ],
  install_requires=['setuptools', 'numpy'],
  zip_safe=True,
  maintainer='lllong',
  maintainer_email='demo@example.com',
  description='Workspace-local transforms3d runtime for sr_amr_control.',
  license='BSD-3-Clause',
)
