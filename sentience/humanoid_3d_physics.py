"""Optional MuJoCo-backed 3-D humanoid physics sandbox.

This is an offline physics experiment only. It exposes no actuator, hardware,
network, ROS, or real-time control interface. The model is intentionally a
simple articulated test body, not a validated human biomechanics model.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from typing import Dict, Tuple


@dataclass(frozen=True)
class Humanoid3DConfig:
    timestep: float = 0.002
    max_steps_per_call: int = 10000
    initial_pelvis_height: float = 1.0
    gravity: float = -9.81

    def __post_init__(self) -> None:
        for name in ("timestep", "initial_pelvis_height"):
            value = float(getattr(self, name))
            if not math.isfinite(value) or value <= 0:
                raise ValueError(name + " must be finite and positive")
        if not math.isfinite(float(self.gravity)) or self.gravity >= 0:
            raise ValueError("gravity must be finite and negative")
        if (isinstance(self.max_steps_per_call, bool)
                or not isinstance(self.max_steps_per_call, int)
                or self.max_steps_per_call < 1):
            raise ValueError("max_steps_per_call must be a positive integer")


def _model_xml(config: Humanoid3DConfig) -> str:
    """Build a compact articulated humanoid with contact geometry and a floor."""
    h = config.initial_pelvis_height
    return f"""<mujoco model="sentience_humanoid_3d_sandbox">
  <compiler angle="radian" inertiafromgeom="true"/>
  <option timestep="{config.timestep:.9g}" gravity="0 0 {config.gravity:.9g}"
          integrator="implicitfast" cone="elliptic"/>
  <default>
    <joint damping="2.0" armature="0.01" limited="true"/>
    <geom density="650" friction="1.0 0.01 0.001" condim="4"
          solref="0.01 1" solimp="0.9 0.95 0.001"/>
  </default>
  <worldbody>
    <light pos="0 -3 5" dir="0 0 -1"/>
    <geom name="floor" type="plane" pos="0 0 0" size="5 5 0.1"
          rgba="0.7 0.7 0.7 1"/>
    <body name="pelvis" pos="0 0 {h:.6g}">
      <freejoint name="root_free"/>
      <geom name="pelvis_geom" type="box" size="0.14 0.11 0.10"/>
      <body name="torso" pos="0 0 0.16">
        <joint name="waist" type="hinge" axis="1 0 0" range="-0.55 0.55"/>
        <geom name="torso_geom" type="capsule" fromto="0 0 0 0 0 0.40" size="0.12"/>
        <body name="neck" pos="0 0 0.40">
          <joint name="neck_pitch" type="hinge" axis="0 1 0" range="-0.5 0.5"/>
          <geom name="neck_geom" type="capsule" fromto="0 0 0 0 0 0.10" size="0.055"/>
          <body name="head" pos="0 0 0.13">
            <geom name="head_geom" type="ellipsoid" size="0.105 0.09 0.12"/>
          </body>
        </body>
        <body name="left_upper_arm" pos="0 0.13 0.34">
          <joint name="left_shoulder" type="hinge" axis="1 0 0" range="-1.8 1.8"/>
          <geom name="left_upper_arm_geom" type="capsule" fromto="0 0 0 0 0.22 0" size="0.055"/>
          <body name="left_forearm" pos="0 0.22 0">
            <joint name="left_elbow" type="hinge" axis="1 0 0" range="0 2.4"/>
            <geom name="left_forearm_geom" type="capsule" fromto="0 0 0 0 0.20 0" size="0.045"/>
          </body>
        </body>
        <body name="right_upper_arm" pos="0 -0.13 0.34">
          <joint name="right_shoulder" type="hinge" axis="1 0 0" range="-1.8 1.8"/>
          <geom name="right_upper_arm_geom" type="capsule" fromto="0 0 0 0 -0.22 0" size="0.055"/>
          <body name="right_forearm" pos="0 -0.22 0">
            <joint name="right_elbow" type="hinge" axis="1 0 0" range="0 2.4"/>
            <geom name="right_forearm_geom" type="capsule" fromto="0 0 0 0 -0.20 0" size="0.045"/>
          </body>
        </body>
      </body>
      <body name="left_thigh" pos="0 0.085 -0.08">
        <joint name="left_hip" type="hinge" axis="1 0 0" range="-1.2 1.2"/>
        <geom name="left_thigh_geom" type="capsule" fromto="0 0 0 0 0 -0.34" size="0.075"/>
        <body name="left_shin" pos="0 0 -0.34">
          <joint name="left_knee" type="hinge" axis="1 0 0" range="0 2.3"/>
          <geom name="left_shin_geom" type="capsule" fromto="0 0 0 0 0 -0.33" size="0.060"/>
          <body name="left_foot" pos="0 0.06 -0.33">
            <joint name="left_ankle" type="hinge" axis="1 0 0" range="-0.7 0.7"/>
            <geom name="left_foot_geom" type="box" pos="0 0.04 -0.025" size="0.07 0.14 0.04"/>
          </body>
        </body>
      </body>
      <body name="right_thigh" pos="0 -0.085 -0.08">
        <joint name="right_hip" type="hinge" axis="1 0 0" range="-1.2 1.2"/>
        <geom name="right_thigh_geom" type="capsule" fromto="0 0 0 0 0 -0.34" size="0.075"/>
        <body name="right_shin" pos="0 0 -0.34">
          <joint name="right_knee" type="hinge" axis="1 0 0" range="0 2.3"/>
          <geom name="right_shin_geom" type="capsule" fromto="0 0 0 0 0 -0.33" size="0.060"/>
          <body name="right_foot" pos="0 -0.06 -0.33">
            <joint name="right_ankle" type="hinge" axis="1 0 0" range="-0.7 0.7"/>
            <geom name="right_foot_geom" type="box" pos="0 -0.04 -0.025" size="0.07 0.14 0.04"/>
          </body>
        </body>
      </body>
    </body>
  </worldbody>
</mujoco>"""


class Humanoid3DPhysicsSimulator:
    """A bounded MuJoCo articulated-body sandbox with no command/actuator API."""

    BODY_NAMES = (
        "pelvis", "torso", "neck", "head",
        "left_upper_arm", "left_forearm", "right_upper_arm", "right_forearm",
        "left_thigh", "left_shin", "left_foot",
        "right_thigh", "right_shin", "right_foot",
    )

    def __init__(self, config: Humanoid3DConfig = Humanoid3DConfig()) -> None:
        try:
            import mujoco
        except ImportError as exc:
            raise RuntimeError(
                "MuJoCo is optional; install SENTIENCE with the 'physics3d' extra"
            ) from exc
        self._mujoco = mujoco
        self.config = config
        self.model = mujoco.MjModel.from_xml_string(_model_xml(config))
        self.data = mujoco.MjData(self.model)
        self.steps = 0
        mujoco.mj_forward(self.model, self.data)

    def step(self, steps: int = 1) -> Dict[str, object]:
        """Advance the offline physics world by a bounded number of fixed steps."""
        if isinstance(steps, bool) or not isinstance(steps, int) or steps < 1:
            raise ValueError("steps must be a positive integer")
        if steps > self.config.max_steps_per_call:
            raise ValueError("steps exceeds max_steps_per_call")
        for _ in range(steps):
            self._mujoco.mj_step(self.model, self.data)
            self.steps += 1
        if not all(math.isfinite(float(v)) for v in self.data.qpos):
            raise RuntimeError("physics state contains non-finite position values")
        if not all(math.isfinite(float(v)) for v in self.data.qvel):
            raise RuntimeError("physics state contains non-finite velocity values")
        return self.snapshot()

    def snapshot(self) -> Dict[str, object]:
        """Return a compact, read-only-by-convention physics observation."""
        positions: Dict[str, Tuple[float, float, float]] = {}
        for name in self.BODY_NAMES:
            body_id = self._mujoco.mj_name2id(
                self.model, self._mujoco.mjtObj.mjOBJ_BODY, name
            )
            if body_id >= 0:
                positions[name] = tuple(float(v) for v in self.data.xpos[body_id])
        contacts = []
        for index in range(self.data.ncon):
            contact = self.data.contact[index]
            first = self._mujoco.mj_id2name(
                self.model, self._mujoco.mjtObj.mjOBJ_GEOM, contact.geom1
            )
            second = self._mujoco.mj_id2name(
                self.model, self._mujoco.mjtObj.mjOBJ_GEOM, contact.geom2
            )
            contacts.append((first or str(contact.geom1), second or str(contact.geom2)))
        return {
            "steps": self.steps,
            "time": float(self.data.time),
            "body_positions": positions,
            "joint_count": int(self.model.njnt),
            "contact_count": int(self.data.ncon),
            "contacts": tuple(contacts),
        }

    def state_digest(self) -> str:
        """Hash rounded generalized coordinates for same-build replay checks."""
        payload = {
            "time": round(float(self.data.time), 9),
            "qpos": [round(float(v), 9) for v in self.data.qpos],
            "qvel": [round(float(v), 9) for v in self.data.qvel],
            "steps": self.steps,
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()
