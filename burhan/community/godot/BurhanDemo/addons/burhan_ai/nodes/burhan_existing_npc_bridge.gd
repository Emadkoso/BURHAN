@tool
class_name BurhanExistingNpcBridge
extends Node

@export var existing_npc: Node2D
@export var observation_source: Node
@export var action_executor: Node
@export var seed_value: int = 0
@export var max_energy: float = 100.0
@export var lite_mode: bool = false
@export var tick_interval: float = 0.15

var _adapter: Object
var _timer: float = 0.0

func _ready() -> void:
	if Engine.is_editor_hint():
		return
	if not is_instance_valid(existing_npc):
		push_error("Attach this bridge to an existing NPC; it never creates or moves one.")
		return
	if not is_instance_valid(observation_source) or not observation_source.has_method("capture_burhan_observation"):
		push_error("Observation source must implement capture_burhan_observation().")
		return
	if not is_instance_valid(action_executor) or not action_executor.has_method("request_burhan_action"):
		push_error("Action executor must implement request_burhan_action().")
		return
	if not ClassDB.class_exists("BurhanNpcAdapter"):
		push_warning("BURHAN GDExtension unavailable; the existing NPC remains operational.")
		return

	_adapter = ClassDB.instantiate("BurhanNpcAdapter")
	if _adapter == null:
		push_warning("BURHAN GDExtension did not create its adapter class; retaining game control.")
		return
	var status: int = _adapter.initialize(seed_value, max_energy, lite_mode)
	if status != 0:
		push_warning("BURHAN initialization failed (%d); retaining game control." % status)
		_adapter = null

func _process(delta: float) -> void:
	if _adapter == null:
		return
	_timer += delta
	if _timer < maxf(0.01, tick_interval):
		return
	_timer = 0.0

	var observation: Dictionary = observation_source.capture_burhan_observation()
	var status: int = _adapter.observe(observation)
	if status != 0:
		push_warning("BURHAN observation rejected (%d)." % status)
		return
	var decision: Dictionary = _adapter.decide()
	status = int(decision.get("status", 4))
	if status != 0:
		push_warning("BURHAN decision failed (%d)." % status)
		return

	if bool(decision.get("has_superseded_decision", false)):
		var old_high: int = int(decision["supersedes_high"])
		var old_low: int = int(decision["supersedes_low"])
		status = _adapter.request_cancel(old_high, old_low)
		if status == 0:
			if action_executor.has_method("cancel_burhan_action"):
				action_executor.cancel_burhan_action(old_high, old_low)
			else:
				push_warning("Executor cannot interrupt a superseded action.")

	var initial_status: int = int(action_executor.request_burhan_action(decision))
	if initial_status < 0 or initial_status > 4:
		push_error("Game executor returned an invalid BURHAN feedback status.")
		initial_status = 4
	status = _adapter.report_feedback(
		int(decision["decision_high"]), int(decision["decision_low"]), initial_status)
	if status != 0:
		push_warning("BURHAN initial execution feedback rejected (%d)." % status)

func report_execution_result(decision_high: int, decision_low: int, result_status: int) -> int:
	if _adapter == null:
		return 4
	if result_status < 1 or result_status > 4:
		return 1
	return _adapter.report_feedback(decision_high, decision_low, result_status)

func save_cognitive_state() -> Dictionary:
	if _adapter == null:
		return {"status": 4, "state": PackedByteArray()}
	return _adapter.save_state()

func restore_cognitive_state(state: Dictionary) -> int:
	if _adapter == null and ClassDB.class_exists("BurhanNpcAdapter"):
		_adapter = ClassDB.instantiate("BurhanNpcAdapter")
	if _adapter == null:
		return 4
	return _adapter.restore_state(state)

func detach() -> void:
	if _adapter != null:
		_adapter.close()
		_adapter = null

func _exit_tree() -> void:
	detach()
