import pytest

mujoco = pytest.importorskip("mujoco")

from sentience.humanoid_3d_physics import (  # noqa: E402
    Humanoid3DConfig,
    Humanoid3DPhysicsSimulator,
)


def test_model_contains_articulated_3d_humanoid_and_floor():
    sim = Humanoid3DPhysicsSimulator()
    state = sim.snapshot()
    assert sim.model.nq >= 19
    assert state["joint_count"] >= 12
    assert set(("pelvis", "torso", "head", "left_thigh", "right_thigh")) <= set(
        state["body_positions"]
    )


def test_physics_steps_are_finite_and_produce_contacts():
    sim = Humanoid3DPhysicsSimulator()
    state = sim.step(steps=1200)
    assert state["steps"] == 1200
    assert state["time"] == pytest.approx(2.4, abs=1e-9)
    assert state["contact_count"] > 0
    assert all(
        all(value == value and abs(value) < 1e6 for value in position)
        for position in state["body_positions"].values()
    )


def test_identical_runs_have_identical_same_build_digest():
    first = Humanoid3DPhysicsSimulator()
    second = Humanoid3DPhysicsSimulator()
    first.step(steps=250)
    second.step(steps=250)
    assert first.state_digest() == second.state_digest()


def test_step_budget_and_configuration_are_validated():
    sim = Humanoid3DPhysicsSimulator(Humanoid3DConfig(max_steps_per_call=4))
    with pytest.raises(ValueError):
        sim.step(steps=5)
    with pytest.raises(ValueError):
        sim.step(steps=0)
    with pytest.raises(ValueError):
        Humanoid3DConfig(timestep=float("nan"))
