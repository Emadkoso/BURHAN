# Unity cloud test workflow

SENTIENCE runs its Unity demo through GitHub Actions and GameCI. The workflow
uses the Unity version recorded in
`examples/unity/SentienceDemo/ProjectSettings/ProjectVersion.txt` and runs
the Unity Test Framework in both Edit Mode and Play Mode.

## One-time repository configuration

1. Obtain and activate a Unity license through the normal Unity account flow.
2. In the GitHub repository, open **Settings → Secrets and variables → Actions**.
3. Create a repository secret named `UNITY_LICENSE` containing the activated
   Unity license file contents. Do not put license contents in commits, issues,
   pull requests, or chat messages.
4. Run the **SENTIENCE Unity Editor Tests** workflow from the Actions tab, or
   push a change under the Unity demo, bridge, or native adapter paths.

The workflow performs a license preflight. If `UNITY_LICENSE` is absent, the
Unity test job is skipped with a notice rather than reporting a false test
failure. Configure the secret and rerun to execute the tests.

## What is tested

- Unity Editor import and C# compilation for the demo project.
- Edit Mode and Play Mode test discovery/execution through Unity Test Framework.
- Native interop tests after building the Linux x86_64 adapter in CI.
- Test reports are uploaded as a GitHub Actions artifact for 30 days.

The current test suite contains Edit Mode tests. The workflow requests both
modes, but a successful run does not imply that Play Mode has meaningful
coverage until Play Mode test cases are added.

This workflow validates the Unity 2021.3.45f1 demo in a Linux CI environment.
It does not establish compatibility with every Unity version, operating
system, player target, or production game integration. The workflow does not
merge pull requests automatically.
