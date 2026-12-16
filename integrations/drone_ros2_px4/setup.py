from setuptools import setup

package_name = "sentience_drone_px4"
setup(
    name=package_name,
    version="0.1.0",
    packages=[],
    py_modules=["sentience_px4_node", "px4_adapter_logic"],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/launch", ["launch/sentience_drone_sim.launch.py"]),
        ("share/" + package_name + "/gazebo_world", ["gazebo_world/tunnel_collapse.sdf"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    entry_points={"console_scripts": ["sentience_px4_node = sentience_px4_node:main"]},
)
