BURHAN Unity SDK 2.0.0 — QUICK START

Compatibility: Unity 2021.3 LTS. The Grid Demo project declares
Unity 2021.3.45f1. Open it with that editor version.

CONTENTS
- UPM/com.entity8.sentience-cognitive-ai: installable Unity package.
- Examples/SentienceDemo: Grid demonstration project.
- Examples/SentienceNavMesh3DLatestDemo: NavMesh integration demo.
- LICENSE.txt and LICENSE/THIRD_PARTY.txt: license and component
  boundaries. Keep these notices with redistributed components.

INSTALL THE PACKAGE
1. Open your Unity project.
2. Use Window > Package Manager.
3. Select the + menu > Add package from disk.
4. Select UPM/com.entity8.sentience-cognitive-ai/package.json.
5. Review Samples in Package Manager and import the existing-NPC
   NavMesh sample if needed.

LEGACY NAMING
Older repository folders and namespaces may still use the name
"Sentience". This is historical naming for the BURHAN package and
does not indicate a different product.

TEST STATUS — VERIFIED MANUAL EDITOR SCOPE
The Grid Demo scene:
  Examples/SentienceDemo/Assets/Scenes/SentienceDemo.unity
was manually opened and run successfully in Unity Editor
2021.3.45f1 on Windows using the managed C# execution path.
The observed successful run confirms the managed demo path for this
specific Unity Editor version and operating system.

NOT YET VERIFIED
The following are not covered by that manual test and must not be
treated as passed:
- Native DLL loading or native adapter execution on Windows.
- Native execution paths and NavMesh-based execution/integration.
- Windows Standalone Player builds or runtime behavior.
- Other Unity editor versions or other operating systems.
- Clean-machine installation and execution of every packaged target.

Automated native-library builds or package assembly do not, by
themselves, establish successful native loading, NavMesh execution,
or standalone-player acceptance.

The included demos are reference projects. Back up your project
before integration and verify behavior in your target game.
