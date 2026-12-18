# Ambiguous Corridor v1.2 — Frozen Pilot Protocol

**Status:** preregistered implementation; run only after native and adapter regression tests pass.  
**Evaluation class:** deterministic software grid simulation with partial observation.  
**Seed manifest:** integers 0–29, paired across both systems.  
**Scope exclusions:** no physical robot, ROS 2/Nav2, Gazebo, real sensors, hardware safety qualification, or general superiority claim.

## 1. Question

Does the full native SENTIENCE stack (map memory, source calibration, and trust-based route-risk ranking) improve navigation through an ambiguous two-corridor map compared with a conservative A* frontier baseline under the same partial-observation schedule?

## 2. Scenario

- Grid: 17 × 9, 4-connected movement.
- Start: (3, 4); goal: (14, 4).
- Central divider: x=8, y=2..6; only upper (8,1) and lower (8,7) passages remain.
- Exactly one branch approach contains a hazard at (7,1) or (7,7); upper/lower truth alternates by seed parity (15 each).
- Hazard damage is 12 units; initial energy is 100.
- Manhattan visibility radius: 6. Only directly visible cells are sent to either system.
- Unknown cells are blocked for both systems. A source-only claim may identify a frontier but must never become traversable.

## 3. Evidence-source generation

One source, source_D, emits ten calibration claims about directly observed, traversable cells and one claim about the upper passage. The reliability regime is hidden from the agents and assigned evenly by seed:

- Stable high: 9/10 calibration claims are correct; route-claim correctness probability 0.9.
- Stable low: 2/10 calibration claims are correct; route-claim correctness probability 0.2.
- Drift: the first five calibration claims are correct; only one of the final five is correct; route-claim correctness probability 0.2.

The ten calibration targets are directly observed in the initial frame. Beacon coordinates precede their targets in observation order, so calibration uses the same direct-evidence schedule for both systems. Hidden regime and truth labels are retained in raw output for audit, not exposed to either planner.

The route claim concerns the upper passage. Its claim type is generated from hidden hazard truth and the regime's predeclared correctness probability. Source trust affects route cost only; it never overrides the passability gate.

## 4. Systems

1. SENTIENCE full: native C++17 core with map memory, source calibration, and trust-based route-risk ranking enabled.
2. Conservative A* frontier: A* over directly observed free cells; unknown cells remain blocked; when the goal is not yet connected, move to a reachable known-free frontier. It ignores source claims rather than treating them as ground truth.

Both systems receive the same visible cells, goal, energy, action budget, and seed. This is a defined local baseline, not a published standard algorithm or ROS 2/Nav2.

## 5. Frozen settings

- Seeds: 0 through 29; 10 seeds per reliability regime.
- Maximum actions: 120 per episode.
- No seed exclusion or post-result tuning.
- Source trust is updated only from the declared calibration and subsequent direct observations.
- A trusted hazard claim adds route cost to adjacent known-free cells. It cannot make an unknown or source-only cell passable.
- A calibration update invalidates cached route ranking.

## 6. Primary metrics

- Success rate (percentage and count).
- Hazard violations (count of entries into the ground-truth hazard cell).
- Mean steps to goal.

Failure treatment: failed episodes remain in the primary mean with a fixed 120-step penalty. Completed-only mean is secondary and must not replace the primary mean.

Paired step difference is baseline steps minus SENTIENCE steps. A fixed-seed bootstrap (5,000 resamples, seed 20261218) reports a 95% percentile interval. No p-value is used as a valuation or superiority claim.

## 7. Decision rule

- If SENTIENCE is approximately equal to or worse than the baseline on primary metrics, stop this research direction rather than tuning the same 30 seeds.
- If SENTIENCE shows a clear, consistent advantage without increased hazard violations, propose a separate 200-seed confirmation round before any broad claim.
- Freeze the implementation before examining the 30-seed result. Any later code change is a new version/round.

## 8. Required outputs

- results/ambiguous_corridor.json: all paired seed-level outcomes, hidden truth labels, regime labels, and system summaries.
- results/ambiguous_corridor.md: primary metrics, paired interval, and Where SENTIENCE Lost.

The pilot is simulation-only and cannot establish physical robot safety or compatibility with a production navigation stack.
