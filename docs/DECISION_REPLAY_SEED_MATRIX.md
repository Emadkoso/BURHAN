# Native Decision Replay — fixed-seed matrix

## Purpose

Exercise the existing `liar-basic-v1` native checkpoint/restore continuation gate under a preregistered, fixed set of deterministic seeds. Each seed creates a separate control-vs-restored comparison for SENTIENCE and Thespis.

## Frozen seed set

`7, 19, 41, 73, 101`

The report retains every case, engine-native ordered trace, comparison status, and fingerprint. The CI job fails if any engine/seed comparison diverges.

## What this establishes

A PASS establishes exact native decision-trace continuation after JSON checkpoint/restore for the pinned engine versions, for the existing liar fixture and the listed seeds.

## What this does not establish

- It is not five different behavioral scenarios; it is one fixture replayed with five seeds.
- It does not establish liar-detection accuracy across a population of scenarios.
- It does not measure latency, memory, scalability, or integration effort.
- It does not establish that SENTIENCE is behaviorally superior to Thespis.
- Ghost remains outside native NPC decision replay because its host owns action selection.

A later scenario expansion must add independently specified fixtures (e.g. conflicting witnesses, partial observations, goal conflict, and stuck recovery) with explicit expected behavioral outcomes before execution. Do not count seeds as scenario diversity.
