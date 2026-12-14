# Godot Example Project

SENTIENCE is integrated and operational with Godot through its GDExtension and GDScript bridge.

## ملخص بالعربية

هذا مثال لتكامل SENTIENCE مع Godot.

- **Integration mode**: Subprocess JSON pipe bridge (`sentience_bridge.gd`, 29 LOC, Godot 4.x).
- **Status**: Godot runtime integration.
- **Setup**:
  1. Add `sentience_bridge.gd` to your Godot 4 project.
  2. Attach it as a child Node of your NPC scene.
  3. Call `step_brain(obs_dict)` in `_physics_process` or your AI tick timer.
