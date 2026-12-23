#!/usr/bin/env python3
"""Install a platform-specific BURHAN standalone bundle without third-party installer code."""
from __future__ import annotations
import argparse
import importlib.metadata
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

NATIVE_BY_PLATFORM = {
    "linux": "libsentience_core.so",
    "win32": "sentience_core.dll",
    "darwin": "libsentience_core.dylib",
}

def main() -> int:
    parser = argparse.ArgumentParser(description="Install BURHAN and its bundled native core.")
    parser.add_argument("--bundle-dir", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    bundle = args.bundle_dir.resolve()
    native_name = NATIVE_BY_PLATFORM.get(sys.platform)
    if native_name is None:
        raise SystemExit(f"Unsupported platform: {sys.platform}")
    wheels = sorted(bundle.glob("burhan-*.whl"))
    if len(wheels) != 1:
        raise SystemExit(f"Expected exactly one burhan wheel in {bundle}; found {len(wheels)}.")
    native_source = bundle / "native" / native_name
    if not native_source.is_file():
        raise SystemExit(f"Missing platform native library: {native_source}")
    subprocess.check_call([
        sys.executable, "-m", "pip", "install", "--no-deps",
        "--force-reinstall", str(wheels[0])
    ])
    distribution = importlib.metadata.distribution("burhan")
    package_dir = Path(distribution.locate_file("burhan")).resolve()
    if not (package_dir / "__init__.py").is_file():
        raise SystemExit(f"Installed BURHAN package directory was not found: {package_dir}")
    native_dir = package_dir / "_native"
    native_dir.mkdir(parents=True, exist_ok=True)
    native_target = native_dir / native_name
    shutil.copy2(native_source, native_target)
    probe = (
        "import burhan; "
        "assert burhan.is_native_available(), 'BURHAN native library failed to load'; "
        "print('BURHAN', burhan.__version__, '| native core: available')"
    )
    with tempfile.TemporaryDirectory(prefix="burhan-install-check-") as temporary:
        subprocess.check_call([sys.executable, "-I", "-c", probe], cwd=temporary)
    print(f"Native library installed: {native_target}")
    print("BURHAN standalone installation: PASS")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
