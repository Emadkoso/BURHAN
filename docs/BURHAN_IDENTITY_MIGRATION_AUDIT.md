# BURHAN identity migration — completion report

## Outcome

The repository's active product identity has been migrated to **BURHAN** on the dedicated branch `refactor/complete-burhan-identity-migration`.

The migration was applied across Python applications and tests, benchmarks, Unity, Godot, Unreal, native C/C++ API identifiers, library filenames, package metadata, build scripts, documentation, and GitHub Actions workflows.

## Verified repository structure

- The complete Git tree was scanned after the rename; no tracked file or directory path contains the retired product name.
- The public Python package remains `burhan`, with `from burhan import NPCBrain` as the canonical API.
- The legacy `sentience` import is deliberately unsupported; `tests/test_burhan_identity.py` contains a negative import test.
- Unity package identity is `com.entity8.burhan-cognitive-ai`; assemblies and namespaces use `Burhan.CognitiveAI`.
- Godot addon and Unreal plugin identifiers use BURHAN naming.
- Native C ABI declarations and source identifiers use `burhan_*` / `Burhan*`; native library filenames use `burhan_core`.
- All 38 Unity `.meta` files associated with renamed paths were verified byte-for-byte identical to their pre-migration blobs; their GUIDs are preserved.
- Al-Mizan, Tabayyun, Isnad, Al-Mudarra'a, Raqib, Covenant ABI, Truth Verifier, Provenance Kernel, Safety Gate, and Seedling Protocol remain unchanged as internal component identities.

## Deliberate historical exceptions

The release changelog retains old identifiers when describing historical SENTIENCE releases and earlier implementation states. The negative import test retains the retired import string solely to assert that it fails. These are not compatibility shims or active product identifiers.

## Validation and outstanding gates

- The automated migration job completed successfully and pushed the rename commit.\n- The bundled Unity Linux native plugin was rebuilt from the renamed native source; CMake build, CTest, and the 19-symbol BURHAN ABI export check passed.
- The final scan workflow was run to identify residual references; the remaining references were in historical changelog entries, the negative import test, and the audit record itself. Root and Unity notices were subsequently aligned to BURHAN.
- BURHAN CI passed on the final PR head, including Python 3.9/3.12, C# semantic-memory lifecycle, release-archive installation smoke test, and the broader research/Agent Brain regression jobs.\n- Linux and Windows native builds passed; the 19-symbol BURHAN ABI export check, C ABI consumer tests, Python ctypes tests, and Unity package assembly passed. The bundled Linux Unity plugin was rebuilt from the renamed native source.
- The live-model acceptance workflow remained skipped; no live LLM acceptance result is claimed.\n- Unity Editor / PlayMode and Windows Player physical movement still require owner verification in Unity 2021.3.45f1. This migration does not certify NPC runtime movement.
- PR #204 remains separate. No release, package publication, or itch.io ZIP is authorized by this migration.

## Legal boundary

This rename does not resolve the previously documented discrepancy between the repository-root MIT license, historical Apache-2.0 grants, and the Unity package's separate proprietary notice. No conclusion about commercial distribution rights is made here.
