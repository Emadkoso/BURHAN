#!/usr/bin/env sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
VERSION=$(sed -n 's/^version = "\([^"]*\)"$/\1/p' "$ROOT/pyproject.toml")
test -n "$VERSION"

# DLL must come from a real Unity 2021.3 Editor import/build of this exact revision.
UNITY_RUNTIME_DLL=${UNITY_RUNTIME_DLL:-"$ROOT/dist/unity-build/Sentience.CognitiveAI.Runtime.dll"}
SBOM_FILE=${SBOM_FILE:-"$ROOT/dist/unity-build/SBOM.json"}
SOURCE_COMMIT=${SOURCE_COMMIT:-$(git -C "$ROOT" rev-parse HEAD 2>/dev/null || true)}
python3 - "$SOURCE_COMMIT" <<'PY'
import re, sys
if not re.fullmatch(r"[0-9a-f]{40}", sys.argv[1]):
    raise SystemExit("SOURCE_COMMIT must be the exact 40-character lowercase Git SHA")
PY

test -s "$UNITY_RUNTIME_DLL" || {
  echo "Missing compiled Unity runtime DLL: $UNITY_RUNTIME_DLL" >&2
  echo "Build/import the package with the declared Unity Editor before packaging." >&2
  exit 2
}
# Rebuild native code; do not reuse the historical Unity-bundled .so.
make -C "$ROOT/sentience/core/native"
NATIVE_LIBRARY="$ROOT/sentience/core/native/build/libsentience_core.so"
test -s "$NATIVE_LIBRARY"
command -v readelf >/dev/null 2>&1 || { echo "readelf is required" >&2; exit 2; }
readelf -h "$NATIVE_LIBRARY" | grep -q 'Class:.*ELF64'
readelf -h "$NATIVE_LIBRARY" | grep -q 'Machine:.*Advanced Micro Devices X86-64'

test -s "$SBOM_FILE" || {
  echo "Missing JSON SBOM: $SBOM_FILE" >&2
  echo "Generate the SBOM after building the DLL and native library." >&2
  exit 2
}
python3 - "$SBOM_FILE" "$UNITY_RUNTIME_DLL" "$NATIVE_LIBRARY" <<'PY'
import hashlib, json, pathlib, sys
sbom_path, dll_path, native_path = map(pathlib.Path, sys.argv[1:])
sbom = json.loads(sbom_path.read_text(encoding="utf-8"))
if sbom.get("bomFormat") != "CycloneDX" and not str(sbom.get("spdxVersion", "")).startswith("SPDX-"):
    raise SystemExit("SBOM must be CycloneDX JSON or SPDX JSON")
serialized = json.dumps(sbom, sort_keys=True)
for artifact in (dll_path, native_path):
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    if artifact.name not in serialized or digest not in serialized:
        raise SystemExit(f"SBOM must include {artifact.name} and its exact SHA-256: {digest}")
PY

OUT="$ROOT/dist/commercial-unity"
PACKAGE="$OUT/package"
ARCHIVE="$ROOT/dist/sentience-unity-$VERSION-linux-x86_64.zip"
rm -rf "$OUT"
mkdir -p "$PACKAGE/Runtime/Plugins/x86_64"
cp "$UNITY_RUNTIME_DLL" "$PACKAGE/Runtime/Plugins/Sentience.CognitiveAI.Runtime.dll"
cp "$NATIVE_LIBRARY" "$PACKAGE/Runtime/Plugins/x86_64/libsentience_core.so"
cp "$ROOT/sentience/bridges/unity/SentienceCognitiveAI/LICENSE" "$PACKAGE/LICENSE"
cp "$ROOT/sentience/bridges/unity/SentienceCognitiveAI/NOTICE" "$PACKAGE/NOTICE"
cp "$SBOM_FILE" "$PACKAGE/SBOM.json"

python3 - "$ROOT" "$PACKAGE" "$VERSION" "$SOURCE_COMMIT" <<'PY'
import json, pathlib, sys
root = pathlib.Path(sys.argv[1])
package = pathlib.Path(sys.argv[2])
version, commit = sys.argv[3], sys.argv[4]
metadata = json.loads((root / "sentience/bridges/unity/SentienceCognitiveAI/package.json").read_text(encoding="utf-8"))
metadata["version"] = version
metadata.pop("samples", None)
metadata["description"] = "Compiled SENTIENCE NPC Brain runtime for Unity 2021.3 LTS; Linux x86_64 native runtime only."
(package / "package.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
(package / "README.md").write_text(
    "# SENTIENCE NPC Brain — compiled Unity package\n\n"
    f"Version: {version}\n\n"
    "Target: Unity 2021.3 LTS, Linux x86_64 native runtime.\n\n"
    "Install this folder as a local Unity Package Manager package. The game remains "
    "responsible for validating and executing all requested NPC actions.\n\n"
    "This package contains compiled runtime deliverables only. It does not include "
    "the Unity Editor source project, editor tooling, or source code. Other operating "
    "systems and CPU architectures are not included in this build.\n\n"
    "Unity Editor/Play Mode acceptance must be recorded separately for the exact "
    "release candidate before commercial delivery.\n",
    encoding="utf-8",
)
(package / "BUILD_INFO.json").write_text(json.dumps({
    "product": "SENTIENCE NPC Brain for Unity",
    "version": version,
    "source_commit": commit,
    "unity_target": "2021.3 LTS",
    "native_target": "Linux x86_64",
    "artifact_kind": "compiled-runtime-candidate",
    "unity_editor_acceptance": "not-established-by-package-assembly",
}, indent=2) + "\n", encoding="utf-8")
PY

BAD_FILE=$(find "$PACKAGE" -type f \( \
  -name '*.cs' -o -name '*.cpp' -o -name '*.c' -o -name '*.h' -o \
  -name '*.hpp' -o -name '*.py' -o -name '*.pdb' -o -name '*.mdb' -o \
  -name '*.o' -o -name '*.a' -o -name '*.obj' \
\) -print -quit)
test -z "$BAD_FILE" || { echo "Source/debug file is forbidden: $BAD_FILE" >&2; exit 2; }

(
  cd "$PACKAGE"
  find . -type f -print | LC_ALL=C sort > FILES.txt
  while IFS= read -r file; do sha256sum "$file"; done < FILES.txt > SHA256SUMS.txt
  sha256sum --check SHA256SUMS.txt
)
rm -f "$ARCHIVE"
command -v zip >/dev/null 2>&1 || { echo "zip is required" >&2; exit 2; }
(cd "$OUT" && zip -qr "$ARCHIVE" package)
sha256sum "$ARCHIVE" > "$ARCHIVE.sha256"
printf 'Compiled Unity package candidate: %s\n' "$ARCHIVE"
printf 'Archive checksum: %s\n' "$ARCHIVE.sha256"
