# Copyright (c) 2026 ENTITY 8 / BURHAN Research. Licensed under the Apache License, Version 2.0.
extends Node2D

const GRID_W: int = 15
const GRID_H: int = 15
const TILE_PX: float = 36.0
const VISION_RADIUS: int = 3
const GATE_FLIP_STEP: int = 12

var world: Dictionary = {} # Vector2i -> BurhanTypes.TileType
var gate_open: bool = true
var current_step: int = 0
var goal_coord := Vector2i(13, 13)
var npcs: Array[Dictionary] = []
var _accum: float = 0.0

func _ready() -> void:
	_build_world()
	_spawn_npcs()
	queue_redraw()

func _process(delta: float) -> void:
	_accum += delta
	if _accum >= 0.25:
		_accum = 0.0
		step_simulation()

func _build_world() -> void:
	world.clear()
	for x in range(GRID_W):
		for y in range(GRID_H):
			var border := x == 0 or y == 0 or x == GRID_W - 1 or y == GRID_H - 1
			world[Vector2i(x, y)] = BurhanTypes.TileType.WALL if border else BurhanTypes.TileType.EMPTY
	for y in range(1, 12):
		world[Vector2i(7, y)] = BurhanTypes.TileType.WALL
	world[Vector2i(7, 7)] = BurhanTypes.TileType.GATE
	world[Vector2i(4, 5)] = BurhanTypes.TileType.CACHE
	world[Vector2i(3, 10)] = BurhanTypes.TileType.KEY
	world[Vector2i(7, 12)] = BurhanTypes.TileType.DOOR
	world[goal_coord] = BurhanTypes.TileType.GOAL

func _spawn_npcs() -> void:
	npcs.clear()
	var defs := [
		{"id": "Guard_Alpha", "pos": Vector2i(2, 2), "color": Color.CYAN, "seed": 1},
		{"id": "Scout_Beta", "pos": Vector2i(2, 7), "color": Color.GREEN, "seed": 2},
		{"id": "Runner_Gamma", "pos": Vector2i(2, 12), "color": Color.YELLOW, "seed": 3},
	]
	for d in defs:
		npcs.append({
			"id": d["id"],
			"brain": BurhanNPCBrain.new(d["seed"], 120.0),
			"pos": d["pos"],
			"color": d["color"],
			"energy": 120.0,
			"has_key": false,
			"goal_reached": false,
			"last_event": "none",
			"last_damage": 0.0,
			"last_cmd": null,
		})

func step_simulation() -> void:
	if current_step == GATE_FLIP_STEP:
		gate_open = false
	for npc in npcs:
		if npc["goal_reached"] or npc["energy"] <= 0.0:
			continue
		var obs := _build_obs(npc)
		var brain: BurhanNPCBrain = npc["brain"]
		var cmd := brain.step(obs)
		npc["last_cmd"] = cmd
		_apply_cmd(npc, cmd)
	current_step += 1
	queue_redraw()

func _build_obs(npc: Dictionary) -> BurhanTypes.WorldObservation:
	var obs := BurhanTypes.WorldObservation.new()
	obs.step = current_step
	obs.position = npc["pos"]
	obs.energy = npc["energy"]
	obs.max_energy = 120.0
	obs.last_action_event = npc["last_event"]
	obs.last_damage = npc["last_damage"]
	obs.has_key = npc["has_key"]
	obs.goal_reached = npc["goal_reached"]
	for dx in range(-VISION_RADIUS, VISION_RADIUS + 1):
		for dy in range(-VISION_RADIUS, VISION_RADIUS + 1):
			var c: Vector2i = npc["pos"] + Vector2i(dx, dy)
			if not world.has(c):
				continue
			var cp := BurhanTypes.CellPerception.new()
			cp.x = c.x
			cp.y = c.y
			cp.tile_type = world[c]
			if cp.tile_type == BurhanTypes.TileType.GATE:
				cp.gate_open = 1 if gate_open else 0
			if c == Vector2i(3, 2):
				cp.tile_type = BurhanTypes.TileType.SIGN
				cp.sign_source = "lying_poster"
				cp.sign_claim = BurhanTypes.SignClaim.new("goal", 1, 13)
			elif c == Vector2i(3, 6):
				cp.tile_type = BurhanTypes.TileType.SIGN
				cp.sign_source = "honest_radio"
				cp.sign_claim = BurhanTypes.SignClaim.new("goal", goal_coord.x, goal_coord.y)
			obs.visible_cells.append(cp)
	return obs

func _apply_cmd(npc: Dictionary, cmd: BurhanTypes.NPCCommand) -> void:
	npc["last_damage"] = 0.0
	npc["energy"] = maxf(0.0, npc["energy"] - 1.0)
	if cmd.action == BurhanTypes.ActionType.INTERACT:
		var t: BurhanTypes.TileType = world.get(npc["pos"], BurhanTypes.TileType.EMPTY)
		if t == BurhanTypes.TileType.KEY:
			npc["has_key"] = true
			npc["last_event"] = "picked_key"
			world[npc["pos"]] = BurhanTypes.TileType.EMPTY
		elif t == BurhanTypes.TileType.CACHE:
			npc["energy"] = minf(120.0, npc["energy"] + 40.0)
			npc["last_event"] = "collected_cache"
			world[npc["pos"]] = BurhanTypes.TileType.EMPTY
		else:
			npc["last_event"] = "none"
		return
	if cmd.action == BurhanTypes.ActionType.WAIT:
		npc["last_event"] = "none"
		return
	var target: Vector2i = cmd.target if cmd.has_target else npc["pos"]
	var tt: BurhanTypes.TileType = world.get(target, BurhanTypes.TileType.WALL)
	if tt == BurhanTypes.TileType.WALL or (tt == BurhanTypes.TileType.GATE and not gate_open) or (tt == BurhanTypes.TileType.DOOR and not npc["has_key"]):
		npc["last_event"] = "blocked"
		return
	npc["pos"] = target
	if tt == BurhanTypes.TileType.DOOR and npc["has_key"]:
		world[target] = BurhanTypes.TileType.EMPTY
		npc["last_event"] = "unlocked_door"
	elif target == goal_coord:
		npc["goal_reached"] = true
		npc["last_event"] = "goal_reached"
	else:
		npc["last_event"] = "moved"

func _draw() -> void:
	var offset := Vector2(540, 24)
	for coord in world.keys():
		var rect := Rect2(offset + Vector2(coord.x, coord.y) * TILE_PX, Vector2(TILE_PX - 2, TILE_PX - 2))
		var t: BurhanTypes.TileType = world[coord]
		var col := Color(0.18, 0.2, 0.24)
		if t == BurhanTypes.TileType.WALL:
			col = Color(0.45, 0.45, 0.5)
		elif t == BurhanTypes.TileType.GOAL:
			col = Color(0.2, 0.85, 0.4)
		elif t == BurhanTypes.TileType.KEY:
			col = Color(0.95, 0.8, 0.2)
		elif t == BurhanTypes.TileType.CACHE:
			col = Color(0.2, 0.65, 0.95)
		elif t == BurhanTypes.TileType.GATE:
			col = Color(0.3, 0.9, 0.7) if gate_open else Color(0.9, 0.25, 0.25)
		draw_rect(rect, col)
	for npc in npcs:
		var center := offset + (Vector2(npc["pos"].x, npc["pos"].y) + Vector2(0.5, 0.5)) * TILE_PX
		draw_circle(center, TILE_PX * 0.35, npc["color"])
