# BURHAN Godot 4 Native GDExtension Bridge

BURHAN is integrated and operational with Godot 4.3+ through this GDExtension bridge.

## ملخص بالعربية

هذا جسر BURHAN لتكامل Godot 4.3+ وتشغيله مع المشروع.

Godot 4.3+ GDExtension wrapping the versioned Universal NPC Adapter ABI.

- `BurhanNpcAdapter` exposes Observe, Decide, Cancel, Feedback, Save, and
  Restore through a registered `RefCounted` class.
- `BurhanExistingNpcBridge.gd` attaches as a child of an existing NPC and
  delegates actions to a game-owned executor. It never writes transforms.
- Build with CMake and a matching godot-cpp checkout; see
  `../BurhanDemo/README.md`.

