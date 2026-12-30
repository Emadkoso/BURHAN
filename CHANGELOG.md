## Unreleased — Unity package commercial readiness audit

- Reconcile the component inventory against all 69 tracked package files: 35 non-.meta files and 34 Unity metadata files; record the owner's ownership attestation without extending it to Unity or third-party components.
- Separate the first-release platform scope: managed NPCBrain targets Windows x86_64 and Linux x86_64 pending Unity qualification; the packaged native bridge remains Linux x86_64 only.
- Compile and run the existing C ABI consumer against the actual packaged Linux shared library and current C ABI header, separately from the native source build and source-linked consumer test.
- Preserve LICENSE, NOTICE, and copyright headers unchanged; record the stale LICENSE/THIRD_PARTY.txt path and absent Windows DLL reference as owner/legal decisions.
- Keep Unity Editor clean-install and Windows/Linux player qualification as explicit manual release gates.

## Unreleased — Unity package commercial readiness audit (initial)

- Add a provisional package component/dependency inventory without asserting unverified ownership or changing any license.
- Record the impossible `LICENSE/THIRD_PARTY.txt` path: package-root `LICENSE` is a regular file, so the nested path cannot exist alongside it. Keep legal text unchanged pending owner/legal approval.
- Add static UPM manifest/package checks and a Linux x86_64 packaged-native load/ABI smoke test, plus a CMake native-source consumer test workflow.
- Record the actual native platform scope: Linux x86_64 binary present; Windows/macOS native bridge binaries absent from the package tree.
- No Unity Editor clean-install/player build, license change, GitHub Release, pricing, or merge is performed by this audit.
