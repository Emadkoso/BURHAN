from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(
            package="sentience_drone_px4",
            executable="sentience_px4_node",
            name="sentience_px4_node",
            output="screen",
            parameters=[{
                "target_north_m": 100.0,
                "target_east_m": 0.0,
                "cruise_altitude_m": 12.0,
                "max_speed_mps": 15.0,
                "battery_reserve_fraction": 0.30,
                "enable_sitl_setpoints": False,
            }],
        )
    ])
