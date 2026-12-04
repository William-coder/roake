from setuptools import find_namespace_packages, setup

setup(
  name='protobuf_vendor',
  version='6.33.2',
  packages=find_namespace_packages(include=['google', 'google.*']),
  package_data={'google._upb': ['*.so']},
  data_files=[
    ('share/ament_index/resource_index/packages', ['resource/protobuf_vendor']),
    ('share/protobuf_vendor', ['package.xml']),
  ],
  install_requires=['setuptools'],
  zip_safe=False,
  maintainer='lllong',
  maintainer_email='demo@example.com',
  description='Workspace-local protobuf runtime for sros_sdk_py.',
  license='BSD-3-Clause',
)
