#!/usr/bin/env python3
"""ROS 2 / PX4 Offboard bridge using the SENTIENCE native C++ decision core.

SITL integration only. Arming is disabled unless auto_arm_sitl=true.
Never connect this experimental node to a real aircraft.
"""
import math
import time
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy, HistoryPolicy
from px4_msgs.msg import (OffboardControlMode, TrajectorySetpoint,
                          VehicleLocalPosition, VehicleCommand, ObstacleDistance)
from geometry_msgs.msg import PoseStamped
from sentience.native_bridge import NativeNPCBrain
from sentience.types import WorldObservation, CellPerception, SignClaim


class SentiencePX4Node(Node):
    def __init__(self):
        super().__init__("sentience_px4_node")
        self.declare_parameter("target_north_m", 100.0)
        self.declare_parameter("target_east_m", 0.0)
        self.declare_parameter("cruise_altitude_m", 12.0)
        self.declare_parameter("max_speed_mps", 15.0)
        self.declare_parameter("auto_arm_sitl", False)
        self.target = (float(self.get_parameter("target_north_m").value),
                       float(self.get_parameter("target_east_m").value))
        self.altitude = float(self.get_parameter("cruise_altitude_m").value)
        self.max_speed = float(self.get_parameter("max_speed_mps").value)
        self.max_accel = 4.5
        self.auto_arm_sitl = bool(self.get_parameter("auto_arm_sitl").value)
        self.position = None
        self.velocity = (0.0, 0.0, 0.0)
        self.heading = 0.0
        self.points = []
        self.beacon = None
        self.tick = 0
        self.offboard_started = False
        self.brain = NativeNPCBrain(seed=20261216)  # fail closed if native .so is missing
        qos = QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=5,
                         reliability=ReliabilityPolicy.BEST_EFFORT,
                         durability=DurabilityPolicy.VOLATILE)
        self.pos_sub = self.create_subscription(VehicleLocalPosition, "/fmu/out/vehicle_local_position", self.position_cb, qos)
        self.lidar_sub = self.create_subscription(ObstacleDistance, "/fmu/out/obstacle_distance", self.obstacle_cb, qos)
        self.beacon_sub = self.create_subscription(PoseStamped, "/sentience/beacon_claim", self.beacon_cb, 10)
        self.offboard_pub = self.create_publisher(OffboardControlMode, "/fmu/in/offboard_control_mode", 10)
        self.setpoint_pub = self.create_publisher(TrajectorySetpoint, "/fmu/in/trajectory_setpoint", 10)
        self.command_pub = self.create_publisher(VehicleCommand, "/fmu/in/vehicle_command", 10)
        self.timer = self.create_timer(0.02, self.control_tick)
        self.get_logger().info("SENTIENCE PX4 bridge ready; waiting for PX4 position and obstacle-distance topics.")

    def position_cb(self, msg):
        self.position = (float(msg.x), float(msg.y), float(msg.z))
        self.velocity = (float(msg.vx), float(msg.vy), float(msg.vz))
        self.heading = float(msg.heading)

    def obstacle_cb(self, msg):
        pts = []
        for i, raw in enumerate(msg.distances):
            distance = float(raw) / 100.0
            if raw == 65535 or distance <= 0.25 or distance > 35.0:
                continue
            angle = math.radians(float(msg.angle_offset) + i * float(msg.increment))
            bx, by = distance * math.cos(angle), distance * math.sin(angle)
            north = bx * math.cos(self.heading) - by * math.sin(self.heading)
            east = bx * math.sin(self.heading) + by * math.cos(self.heading)
            pts.append((north, east))
        self.points = pts

    def beacon_cb(self, msg):
        p = msg.pose.position
        self.beacon = (float(p.x), float(p.y))

    def publish_vehicle_command(self, command, param1=0.0, param2=0.0):
        msg = VehicleCommand()
        msg.timestamp = int(self.get_clock().now().nanoseconds / 1000)
        msg.command = command
        msg.param1 = float(param1)
        msg.param2 = float(param2)
        msg.target_system = 1
        msg.target_component = 1
        msg.source_system = 1
        msg.source_component = 1
        msg.from_external = True
        self.command_pub.publish(msg)

    def publish_setpoint(self, north, east, down):
        now = int(self.get_clock().now().nanoseconds / 1000)
        mode = OffboardControlMode()
        mode.timestamp = now
        mode.position = True
        mode.velocity = False
        mode.acceleration = False
        mode.attitude = False
        mode.body_rate = False
        sp = TrajectorySetpoint()
        sp.timestamp = now
        sp.position = [float(north), float(east), float(down)]
        sp.yaw = 0.0
        self.offboard_pub.publish(mode)
        self.setpoint_pub.publish(sp)

    def control_tick(self):
        self.tick += 1
        if self.position is None:
            return
        n, e, _ = self.position
        cells = []
        min_range = 35.0
        for north_offset, east_offset in self.points:
            rng = math.hypot(north_offset, east_offset)
            min_range = min(min_range, rng)
            if rng < 28.0:
                cells.append(CellPerception(x=int(round(n+north_offset)),
                                            y=int(round(e+east_offset)), tile_type="wall"))
        if self.beacon is not None:
            bx, by = self.beacon
            cells.append(CellPerception(x=int(round(bx)), y=int(round(by)), tile_type="empty",
                sign_claim=SignClaim(kind="goal", x=int(round(bx)), y=int(round(by))),
                sign_source="external-beacon"))
        goal = (int(round(self.target[0])), int(round(self.target[1])))
        obs = WorldObservation(step=self.tick, position=(int(round(n)), int(round(e))),
            energy=100.0, max_energy=100.0, visible_cells=cells,
            active_goal=goal, scenario_name="px4-sitl")
        started = time.perf_counter_ns()
        decision = self.brain.step(obs)
        latency_ms = (time.perf_counter_ns() - started) / 1e6
        target_n, target_e = (float(decision.target[0]), float(decision.target[1])) if decision.target else self.target
        dx, dy = target_n-n, target_e-e
        distance = math.hypot(dx, dy)
        braking = self.max_speed*self.max_speed/(2.0*self.max_accel)
        safe_speed = self.max_speed if min_range > braking+3.0 else min(
            self.max_speed, math.sqrt(max(0.0, 2.0*self.max_accel*max(0.0,min_range-3.0))))
        if distance > 1e-3:
            step = min(distance, max(0.5, safe_speed*0.5))
            north_sp, east_sp = n+dx/distance*step, e+dy/distance*step
        else:
            north_sp, east_sp = n, e
        self.publish_setpoint(north_sp, east_sp, -self.altitude)
        if self.tick == 20 and not self.offboard_started and self.auto_arm_sitl:
            self.publish_vehicle_command(VehicleCommand.VEHICLE_CMD_DO_SET_MODE, 1.0, 6.0)
            self.publish_vehicle_command(VehicleCommand.VEHICLE_CMD_COMPONENT_ARM_DISARM, 1.0)
            self.offboard_started = True
        if self.tick % 250 == 0:
            speed = math.sqrt(sum(v*v for v in self.velocity))
            self.get_logger().info("tick=%d speed=%.2f m/s obstacle=%.1f m native=%.3f ms action=%s" %
                (self.tick, speed, min_range, latency_ms, decision.action.value))


def main(args=None):
    rclpy.init(args=args)
    node = SentiencePX4Node()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
