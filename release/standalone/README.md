# BURHAN Standalone Core Bundles

These bundles provide a direct, platform-specific installation path for the
BURHAN Python package together with the compiled C++17 native core.

## Supported bundle targets

- Linux x86_64: libsentience_core.so
- Windows x86_64: sentience_core.dll

macOS is not included in this distribution workflow. Do not infer support for
other operating systems, CPU architectures, Python versions, or engine versions.

## Install

1. Download and extract the bundle for your operating system and architecture.
2. Use Python 3.9 or newer in a virtual environment.
3. Open a terminal in the extracted directory.
4. Run: python install.py

The installer installs the included BURHAN wheel, places the matching native
library in the installed package's burhan/_native/ directory, and runs an
isolated import/load smoke test. It does not require an API key or a paid model
provider. It does require a working Python installation and pip.

## Verify

    python -c "import burhan; print(burhan.__version__); print('native:', burhan.is_native_available())"
    python -c "from burhan.quickstart import run_demo; print(run_demo())"

The first command should report native availability. The quickstart should
report PASS (3/3) when the Python runtime checks pass.

## What is included

- The pure-Python burhan wheel.
- The platform-specific BURHAN C++17 shared library.
- The installer and this guide.
- Root license and third-party notices copied from the source tree.
- FILE_MANIFEST.txt and SHA256SUMS.txt for artifact integrity checks.

## Scope and limits

This is a platform-specific developer/evaluation distribution, not a claim that
every BURHAN subsystem is production-qualified. The native library is the
existing native NPC core; it does not compile every Python cognitive subsystem
into C++. Python remains the primary package interface.

Unity, Godot, Unreal, Agent Brain, NPC Brain, Robotics, and MCP are integration
surfaces or subsystems with their own requirements and acceptance tests. This
bundle does not automatically install those integrations.

The automated bundle workflow validates native C ABI tests, Python package
installation, native library loading, and the dependency-free quickstart. It
does not substitute for application-level, Unity Editor/PlayMode, robotics
hardware, security, performance, or commercial acceptance testing.

## Licensing

Keep all included license and third-party notice files with the bundle. The
root license applies only to project-owned material; individual components may
carry separate terms. This package is not a legal opinion or a grant of rights
beyond the applicable licenses. Review the repository rights audit before
redistribution or commercial use.
