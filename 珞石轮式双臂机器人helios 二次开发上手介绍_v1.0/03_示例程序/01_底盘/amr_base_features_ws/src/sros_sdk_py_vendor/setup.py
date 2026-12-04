from setuptools import find_packages, setup


setup(
    name="sros-sdk-py",
    version="1.4.1",
    packages=find_packages(exclude=["test"]),
    data_files=[
        (
            "share/ament_index/resource_index/packages",
            ["resource/sros_sdk_py_vendor"],
        ),
        ("share/sros_sdk_py_vendor", ["package.xml"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="demo",
    maintainer_email="demo@example.com",
    description="Workspace-local vendor package for the sros_sdk_py Python module.",
    license="BSD-3-Clause",
)
