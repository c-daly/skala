from setuptools import setup

setup(
    name="skala_body",
    version="0.1.0",
    packages=["skala_body"],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/skala_body"]),
        ("share/skala_body", ["package.xml"]),
    ],
    install_requires=["setuptools"],
    description="Common Skala body-session endpoint",
    maintainer="Skala project",
    maintainer_email="skala@example.invalid",
    license="LicenseRef-Unspecified",
)
