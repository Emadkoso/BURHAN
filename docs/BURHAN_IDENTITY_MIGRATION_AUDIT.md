# BURHAN identity migration audit

## Decision
The active product identity is **BURHAN**. The old `sentience` package/import namespace is not a supported compatibility surface. Do not add an import shim.

## Audit baseline
Audited the complete Git tree at `0df862d6187e8a717bc5f32b2426ae632a6fa3c7` (522 tracked blobs). The path scan found 147 blob paths containing `Sentience`, `sentience`, or `SENTIENCE`. This includes Unity, Godot, Unreal, native ABI source, workflows, app examples, tests, and benchmarks.

Examples of active legacy identifiers found:
- Unity package folder and assembly definitions: `SentienceCognitiveAI`, `Sentience.CognitiveAI.*`
- Unity C# types and filenames: `SentienceAgent`, `SentienceExistingNpcBridge`, `SentienceAdapterInterop`
- Native library names: `sentience_core.dll`, `libsentience_core.so`, `libsentience_core.dylib`
- Godot addon and Unreal plugin folders / class names
- App and benchmark paths such as `apps/sentience_gpt` and `benchmarks/.../sentience.py`

## Protected names and historical material
Do not rename internal component identities: Al-Mizan, Tabayyun, Isnad, Al-Mudarra'a, Raqib, Covenant ABI, Truth Verifier, Provenance Kernel, Safety Gate, and Seedling Protocol.
Keep the SENTIENCE v1.5.2 release record as historical history. Preserve third-party attribution, license text, and Unity .meta GUID values.

## Required migration sequence
1. Rename active package, source, namespace, assembly, plugin, demo, workflow, test, benchmark, and runtime-library identifiers to BURHAN.
2. Update every reference, build output, package manifest, import string, P/Invoke library name, CI artifact path, and documentation link.
3. Preserve Unity .meta GUIDs and serialized references; validate scenes and prefabs by GUID after moves.
4. Add tests proving `from burhan import NPCBrain` succeeds and `import sentience` fails, plus Unity/native/Godot/Unreal identifier checks.
5. Run repository-wide case-insensitive searches for the legacy identity. Only historical release notes and necessary third-party/legal attribution may remain.
6. Keep the migration separate from PR #204. Do not publish a release or itch.io ZIP until the owner confirms physical NPC movement in Unity 2021.3.45f1 on Windows.

## Current status
This file records the audit and acceptance gates; it does **not** claim that the rename has been implemented or that the migration is complete.