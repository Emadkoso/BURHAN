# Copyright (c) 2026 ENTITY 8 / BURHAN Research. Licensed under the Apache License, Version 2.0.
@tool
extends EditorPlugin

func _enter_tree() -> void:
	add_custom_type(
		"BurhanAgent2D",
		"Node2D",
		preload("res://addons/burhan_ai/nodes/burhan_agent_2d.gd"),
		null
	)
	add_custom_type(
		"BurhanExistingNpcBridge",
		"Node",
		preload("res://addons/burhan_ai/nodes/burhan_existing_npc_bridge.gd"),
		null
	)

func _exit_tree() -> void:
	remove_custom_type("BurhanAgent2D")
	remove_custom_type("BurhanExistingNpcBridge")
