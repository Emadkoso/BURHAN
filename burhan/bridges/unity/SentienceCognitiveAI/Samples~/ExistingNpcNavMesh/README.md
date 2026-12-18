# Existing NPC + NavMesh sample

This sample connects an existing `NavMeshAgent` NPC to the SENTIENCE decision bridge.
It is intentionally a bounded reference integration, not a universal controller or a
claim of production certification.

## Scene setup

1. Install the SENTIENCE package in a Unity 2021.3 LTS project.
2. Import **SENTIENCE — Existing NPC NavMesh Integration** from Package Manager > Samples.
3. Bake a NavMesh for the walkable area. Ensure the NPC starts on the NavMesh.
4. Put blocking geometry on the configured obstacle layer and damaging geometry on the
   configured hazard layer. The sample uses 3D physics queries on the X/Z plane.
5. Add `SentienceExistingNpcBridge` and `ExistingNpcNavMeshAdapter` to the NPC.
6. Assign the same `ExistingNpcNavMeshAdapter` component to both the bridge's
   **Observation Source Component** and **Action Executor Component** fields.
7. Assign the bridge back to the adapter, assign a goal Transform, and configure the
   obstacle/hazard masks. Keep the grid origin aligned to world origin and set
   **Cell Size** to the spacing used by the level.
8. Run with the native SENTIENCE library available for the current Editor/player OS and
   architecture.

## Runtime contract

- The adapter captures a local grid around the NPC and converts it to the native
  observation ABI.
- SENTIENCE returns a bounded cardinal movement request.
- The adapter samples a nearby NavMesh point and asks the existing NavMeshAgent to move.
- A move is reported as **Accepted** first, then **Completed**, **Failed**, or
  **Interrupted** after the executor observes its actual outcome.
- Cancellation stops the NavMeshAgent and reports interruption.
- The game remains authoritative: physics, NavMesh, and the executor decide whether a
  requested action can be carried out.

## Important limitations

- This is a sample for grid-aligned, top-down X/Z scenes. It does not infer semantic
  doors, keys, cover, combat, animation, or arbitrary world geometry.
- The goal is represented as a single observed goal cell. The sample does not implement
  interaction logic or inventory.
- Physics probes and per-tick cell-array allocation are chosen for clarity, not crowd
  scale. Profile and replace them before using many NPCs.
- A partial/invalid NavMesh path is rejected; the cognitive layer must choose another
  action on a later observation.
- This sample requires the Unity AI Navigation module and a baked NavMesh.
- Validate in the exact Unity Editor version and built target. A portable .NET build does
  not verify Unity serialization, NavMesh behavior, native plugin loading, or player builds.

## Acceptance checklist

- [ ] Package imports into a clean Unity project without compiler errors.
- [ ] Bridge resolves both interfaces from the assigned component.
- [ ] A valid observation is sent and a decision is returned.
- [ ] An accepted move reaches its destination and reports terminal completion.
- [ ] A blocked/unreachable destination is rejected or reported failed.
- [ ] Disable/destroy during a move reports interruption and leaves no pending decision.
- [ ] Native plugin loads in the declared Editor and player target.
- [ ] No action bypasses game-side physics, navigation, or permission checks.
