# SENTIENCE Godot 4 Native GDExtension Bridge

SENTIENCE is integrated and operational with Godot 4.3+ through this GDExtension bridge.

## ملخص بالعربية

هذا جسر SENTIENCE لتكامل Godot 4.3+ وتشغيله مع المشروع.

Godot 4.3+ GDExtension wrapping the versioned Universal NPC Adapter ABI.

- `SentienceNpcAdapter` exposes Observe, Decide, Cancel, Feedback, Save, and
  Restore through a registered `RefCounted` class.
- `SentienceExistingNpcBridge.gd` attaches as a child of an existing NPC and
  delegates actions to a game-owned executor. It never writes transforms.
- Build with CMake and a matching godot-cpp checkout; see
  `../SentienceDemo/README.md`.

