import math

from sentience.humanoid_daily_life_sim import (
    DailyTask,
    Furniture,
    HouseholdObject,
    HumanoidConfig,
    HumanoidDailyLifeSimulator,
    Room,
    SimulatedPerson,
    make_daily_household_scenario,
)


def _small_pick_place_world():
    return HumanoidDailyLifeSimulator(
        [Room("home", 0, 0, 10, 10)],
        [],
        [HouseholdObject("cup", 3, 1, target=(4, 1))],
        [],
        [
            DailyTask("navigate", "table", (3, 1)),
            DailyTask("pick", "cup"),
            DailyTask("place", "cup", (4, 1)),
        ],
        start=(1, 1),
    )


def test_humanoid_exposes_full_body_kinematic_landmarks():
    sim = _small_pick_place_world()
    joints = sim._joint_state()
    assert set(joints) == set(sim.JOINTS)
    assert all(len(point) == 2 and all(math.isfinite(v) for v in point)
               for point in joints.values())


def test_pick_and_place_task_lifecycle_completes():
    report = _small_pick_place_world().run()
    assert report.completed_tasks == (
        "navigate:table", "pick:cup", "place:cup"
    )
    assert report.failed_tasks == ()
    assert report.steps > 0
    assert len(report.final_digest) == 64


def test_household_day_replays_deterministically():
    first = make_daily_household_scenario().run()
    second = make_daily_household_scenario().run()
    assert first == second
    assert len(first.final_digest) == 64


def test_stale_perception_fails_closed_before_task_execution():
    sim = make_daily_household_scenario(sensor_age_steps=1)
    report = sim.run()
    assert report.safety_stops
    assert report.safety_stops[0] == "stale_perception"
    assert report.completed_tasks == ()


def test_unavailable_object_is_reported_not_fabricated():
    sim = make_daily_household_scenario(blocked_objects=("mug",))
    report = sim.run()
    assert "pick:mug" in report.failed_tasks
    assert "pick:mug" not in report.completed_tasks


def test_person_motion_and_personal_space_are_part_of_world_state():
    sim = HumanoidDailyLifeSimulator(
        [Room("home", 0, 0, 8, 8)], [],
        [HouseholdObject("book", 6, 6)],
        [SimulatedPerson("resident", 2, 1, vx=0.1)],
        [DailyTask("navigate", "corner", (6, 1))],
        start=(1, 1),
    )
    initial_x = sim.people[0].x
    sim.step()
    assert sim.people[0].x > initial_x
    assert sim.adapter.latest_observation is not None


def test_furniture_clearance_blocks_motion():
    sim = HumanoidDailyLifeSimulator(
        [Room("home", 0, 0, 8, 8)],
        [Furniture("cabinet", 2, 1, 0.5)],
        [HouseholdObject("item", 6, 6)], [],
        [DailyTask("navigate", "cabinet", (4, 1))],
        start=(1, 1),
    )
    report = sim.run()
    assert "furniture_obstacle" in report.safety_stops


def test_joint_and_world_parameters_reject_non_finite_values():
    try:
        HumanoidConfig(max_speed=float("nan"))
    except ValueError:
        pass
    else:
        raise AssertionError("non-finite speed was accepted")
