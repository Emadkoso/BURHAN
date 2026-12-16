# Compiled Unity commercial package builder

This builder creates a **candidate artifact only** for the first product offer:
SENTIENCE NPC Brain for Unity.

## Exact inputs

1. `UNITY_RUNTIME_DLL`: `Sentience.CognitiveAI.Runtime.dll` produced by importing
   the package in the declared Unity 2021.3 LTS Editor from the exact source commit.
   The portable .NET build is not a substitute for Unity Editor compilation.
2. `SBOM_FILE`: CycloneDX JSON or SPDX JSON containing both binary filenames and their exact SHA-256 hashes. Build the native library first, then generate this SBOM for the compiled Unity DLL and rebuilt native library.
3. `SOURCE_COMMIT`: exact 40-character Git commit SHA.

The script rebuilds `libsentience_core.so` from the checked-out C++ source,
checks that it is ELF64 Linux x86_64, and verifies that the SBOM contains the exact
SHA-256 hashes of both the Unity DLL and native library. It does not reuse the
historical Unity-bundled native library.

## Build

```sh
UNITY_RUNTIME_DLL=/absolute/path/Sentience.CognitiveAI.Runtime.dll \
SBOM_FILE=/absolute/path/SBOM.json \
SOURCE_COMMIT=<40-character-commit> \
sh scripts/build_unity_commercial_package.sh
```

Output:
- `dist/sentience-unity-<version>-linux-x86_64.zip`
- matching `.sha256` checksum
- package-local `FILES.txt` and `SHA256SUMS.txt`
- `BUILD_INFO.json` identifying source commit and target platform

The archive is intentionally narrow: compiled runtime DLL, rebuilt Linux x86_64
native library, package metadata, notices, README, and SBOM. It excludes source
and debug/object files. This is an assembly gate, not proof that the artifact has
passed Unity Editor, Play Mode, player-build, legal, or customer acceptance.
No public release is created by this script.

## Current limitation

The repository's portable C# CI target compiles only the portable core, native
interop, and integration contracts. It does not compile the full Unity-facing
assembly in Unity Editor. Until a Unity 2021.3 Editor build produces the required
DLL and an SBOM is generated for the exact deliverables, this script must fail
closed and no commercial ZIP can be produced.
