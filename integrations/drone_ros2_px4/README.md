# SENTIENCE 3D Drone — Offline Harness and PX4 SITL Adapter

**Status: experimental integration scaffold. SITL only. Not certified for real aircraft.** Do not connect this package to a real vehicle. The ROS node does not arm by default (enable_sitl_setpoints=false).

## Current contents and limitations

- sentience_drone/: deterministic fixed-step 50 Hz 3D kinematic test harness with layered occupancy helper, simple trust-filter demonstration, braking-distance speed governor, wind perturbation and illustrative cubic-speed energy term.
- tests/test_drone_autonomy.py: five regression tests for the offline harness.
- sentience_px4_node.py: ROS 2 node scaffold publishing PX4 Offboard position setpoints in NED and consuming PX4 local-position plus obstacle-distance messages.
- gazebo_world/tunnel_collapse.sdf: static tunnel/blockage and landing-pad scene elements.

This is NOT a validated aerodynamic flight model. The offline model is kinematic and its energy constants are illustrative, not calibrated to an airframe. It does not prove flight stability, zero collisions in physical flight, 12–20 m/s safe cruise, or battery-return guarantees. The obstacle map and trust helper are test abstractions; the PX4 adapter is not a certified safety controller. The SDF world does not by itself spawn a PX4 vehicle or provide a complete Gazebo sensor bridge.

## A. Offline 50 Hz regression suite

From repository root:

```bash
python3 -m pip install -e . pytest
python3 -m pytest tests/test_drone_autonomy.py -v
```

Run the existing native C++17 tests separately:

```bash
make test
```

The native test command builds sentience/core/native/build/libsentience_core.so, runs the C adapter test, and runs the ASAN test. It does not run PX4/Gazebo.

## B. PX4 SITL + Gazebo (Ubuntu)

Use a dedicated Ubuntu 22.04/24.04 development machine with a PX4 release whose Gazebo and ROS 2 message versions are known to be compatible. Install ROS 2, Gazebo Harmonic (or the version required by the selected PX4 release), PX4 toolchain, and colcon following the official PX4 and ROS 2 installation guides. Build the matching px4_msgs branch for the same PX4 release; do not mix message versions.

1. Build native core and install this repository in the ROS environment:

```bash
make -C sentience/core/native
python3 -m pip install -e .
```

2. Build this adapter in a ROS 2 workspace:

```bash
mkdir -p ~/sentience_px4_ws/src
ln -s "$PWD/integrations/drone_ros2_px4" ~/sentience_px4_ws/src/sentience_drone_px4
cd ~/sentience_px4_ws
source /opt/ros/${ROS_DISTRO}/setup.bash
colcon build --symlink-install
source install/setup.bash
```

Ensure the Python process can import the repository package and load the native library. From repository root, set PYTHONPATH to the repository root; the native bridge locates the shared library under sentience/core/native/build/.

3. Copy the SDF into the PX4 Gazebo worlds directory, then launch the world and PX4 vehicle using the command conventions for your checked-out PX4 release. Typical PX4 SITL entry point:

```bash
cp integrations/drone_ros2_px4/gazebo_world/tunnel_collapse.sdf "$PX4_DIR/Tools/simulation/gz/worlds/"
cd "$PX4_DIR"
PX4_GZ_WORLD=tunnel_collapse make px4_sitl gz_x500
```

The world currently provides geometry only; configure/spawn a compatible vehicle with a Gazebo LiDAR or obstacle-distance publisher before expecting obstacle topics. Verify actual topics with ros2 topic list and ros2 topic echo.

4. In another terminal, start Micro XRCE-DDS Agent using the transport/port configured by your PX4 build (commonly):

```bash
MicroXRCEAgent udp4 -p 8888
```

5. Source ROS 2 and the workspace, set repository path, and start the adapter:

```bash
source /opt/ros/${ROS_DISTRO}/setup.bash
source ~/sentience_px4_ws/install/setup.bash
export PYTHONPATH="/path/to/Npc-brain-:${PYTHONPATH}"
ros2 run sentience_drone_px4 sentience_px4_node --ros-args -p enable_sitl_setpoints:=true
```

The node publishes no Offboard setpoints by default and never arms. Set enable_sitl_setpoints:=true only in an isolated SITL after verifying fresh position, obstacle and battery topics. Stale or invalid telemetry causes setpoints to be withheld. Validate topic compatibility, coordinate frames, obstacle sensor orientation, failsafe behavior, and setpoint tracking in SITL before any separate arming experiment. Do not set auto_arm_sitl=true until the complete SITL scenario, emergency stop, geofence, and failsafe have been independently reviewed.

### Important interface checks

- PX4 local position and trajectory setpoints use NED: north/east/down; altitude-up is negative z.
- Confirm /fmu/out/vehicle_local_position, /fmu/out/obstacle_distance, /fmu/in/offboard_control_mode, and /fmu/in/trajectory_setpoint exist for the selected PX4/px4_msgs version.
- The current node consumes the PX4 ObstacleDistance sector array, not raw XYZ point-cloud data. A Gazebo sensor bridge must convert LiDAR data into this message.
- The adapter maps the native 2D decision target into horizontal N/E setpoints. It does not yet implement full 3D native planning, true source-trust scoring in the flight loop, dynamic obstacle injection, battery telemetry integration, autonomous RTL/landing mode handoff, or a hardware-validated tilt/drag model.
- A successful ROS 2 launch is not proof of flight success. Only a recorded SITL run with telemetry, collision checks, and reproducible logs can establish simulator validation.

## C. Reproducible 60-second OBS capture

1. Open Gazebo in one window and QGroundControl telemetry/vehicle view in another.
2. Open OBS Studio; create a 1920×1080 scene with Gazebo on the left and QGroundControl on the right.
3. Add both windows as Window Capture sources; keep telemetry and mode indicators readable.
4. Start recording before arming in SITL. Capture takeoff, obstacle encounter/replan, target arrival, return, and landing if all occur within the test.
5. Stop after 60 seconds; save OBS log, PX4 ULog, ROS bag, git commit SHA, PX4 version, ROS distro, Gazebo version, and parameter file beside the video.
6. Do not edit out collisions, failsafes, mode changes, or unsuccessful attempts from engineering evidence.

## Evidence required before calling this validated

- CI pass for make test and all drone regression tests.
- Real PX4 SITL + Gazebo run with matching PX4/px4_msgs versions.
- ROS bag and ULog proving 50 Hz setpoint cadence, measured speed, collision-free route, battery state, RTL, and landing.
- Native C++ decision latency measured around NativeNPCBrain.step() on actual build and target hardware.
- Deterministic replay of same scenario with exact trajectory and setpoint-log hashes.
- Independent review of geofence, failsafe, sensor timeout, stale-data, emergency-stop, and offboard-loss behavior.
