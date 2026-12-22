extends Node2D
## Runs a match: reads the controls 60 times a second, moves the match forward
## one tick, and lets the view scripts draw the result.

const MatchSim := preload("res://scripts/core/match_sim.gd")
const FighterData := preload("res://scripts/core/fighter_data.gd")
const Replay := preload("res://scripts/core/replay.gd")
const PlayerInput := preload("res://scripts/input/player_input.gd")
const Bits := preload("res://scripts/core/input_bits.gd")

## Practice settings for player 2, for testing without a second person.
const DUMMY_NAMES := ["HUMAN", "STANDS", "CROUCHES", "BLOCKS HIGH", "BLOCKS LOW", "JUMPS"]
const DUMMY_INPUT := [0, 0, Bits.DOWN, Bits.BLOCK, Bits.BLOCK | Bits.DOWN, Bits.UP]

const GROUND_Y := 268
const SCREEN := Vector2i(640, 360)

var data: FighterData
var sim: MatchSim
var recording: Replay
var players := [PlayerInput.new(0), PlayerInput.new(1)]
var paused := false
var stepping := false  # paused, moving one frame at a time
var debug := false
var dummy := 0
var replaying := false
var replay_tick := 0
var replay_result := ""
var replay_ok := false
var load_errors := ""

@onready var world: Node2D = $World
@onready var fighter_views: Array[Node2D] = [$World/Fighter1, $World/Fighter2]
@onready var boxes: Node2D = $World/Boxes
@onready var hud: Control = $Screen/Hud


func _ready() -> void:
	hud.game = self
	fighter_views[0].band = hud.P1_COLOR
	fighter_views[1].band = hud.P2_COLOR
	boxes.visible = debug
	_fit_window()
	new_match()


## Opens the window at the biggest whole-number size that fits the screen.
func _fit_window() -> void:
	if DisplayServer.get_name() == "headless" or Engine.is_embedded_in_editor():
		return
	var usable := DisplayServer.screen_get_usable_rect()
	var scale_up := mini((usable.size.x - 40) / SCREEN.x, (usable.size.y - 80) / SCREEN.y)
	var window := get_window()
	window.size = SCREEN * maxi(1, scale_up)
	window.position = usable.position + (usable.size - window.size) / 2


## Reads the move files again, so edits show up on the next match.
func new_match() -> void:
	data = FighterData.new()
	if not data.load_fighter():
		load_errors = "\n".join(data.errors)
		push_error(load_errors)
		return
	load_errors = ""
	recording = Replay.new()
	replaying = false
	replay_result = ""
	_start_sim()


func _start_sim() -> void:
	sim = MatchSim.new(data)
	for i in 2:
		fighter_views[i].fighter = sim.fighters[i]
	boxes.sim = sim
	hud.reset()
	paused = false
	_move_camera()


func _physics_process(_delta: float) -> void:
	if sim == null or load_errors != "":
		return
	if not paused:
		stepping = false
		_advance()
	else:
		for player: PlayerInput in players:
			player.tapped = 0


func _advance() -> void:
	var inputs := [players[0].read(), players[1].read()]
	if replaying:
		if replay_tick >= recording.size():
			# The match is now exactly where it was, so play can carry on.
			replaying = false
			paused = sim.phase != MatchSim.Phase.MATCH_END
			return
		inputs = [recording.inputs_1[replay_tick], recording.inputs_2[replay_tick]]
		replay_tick += 1
	elif dummy > 0:
		inputs[1] = DUMMY_INPUT[dummy]
	var match_over := sim.phase == MatchSim.Phase.MATCH_END
	sim.tick(inputs[0], inputs[1])
	if not replaying and not match_over:
		recording.record(inputs[0], inputs[1], sim.checksum())
	if not replaying and not match_over:
		replay_result = ""
	hud.on_tick(sim, inputs)
	_move_camera()


func _move_camera() -> void:
	var middle := (sim.fighters[0].x + sim.fighters[1].x) / 2 / MatchSim.SUB
	world.position = Vector2(SCREEN.x / 2 - clampi(middle, -160, 160), GROUND_Y)


## Runs the recording again from the start, compares every tick, then shows it.
func start_replay() -> void:
	if recording.size() == 0 or replaying:
		return
	var bad_tick := recording.find_mismatch(data)
	replay_ok = bad_tick == -1
	if replay_ok:
		replay_result = "REPLAY OK: %d OF %d TICKS IDENTICAL" % [recording.size(), recording.size()]
	else:
		replay_result = "REPLAY DIFFERS AT TICK %d" % bad_tick
	print(replay_result)
	replaying = true
	replay_tick = 0
	_start_sim()


func _input(event: InputEvent) -> void:
	for player: PlayerInput in players:
		player.notice(event)
	if event is InputEventJoypadButton and event.pressed and event.button_index == JOY_BUTTON_START:
		_toggle_pause_or_rematch()
	if not (event is InputEventKey and event.pressed) or sim == null:
		return
	var menu_open := paused or sim.phase == MatchSim.Phase.MATCH_END
	match event.physical_keycode:
		KEY_SPACE:
			if paused and sim.phase != MatchSim.Phase.MATCH_END:
				stepping = true
				debug = true
				boxes.visible = true
				_advance()
			return
	if event.echo:
		return
	match event.physical_keycode:
		KEY_ESCAPE:
			paused = not paused
		KEY_TAB:
			debug = not debug
			boxes.visible = debug
		KEY_ENTER, KEY_KP_ENTER:
			if menu_open or load_errors != "":
				new_match()
		KEY_R:
			if menu_open:
				start_replay()
		KEY_M:
			if paused:
				dummy = (dummy + 1) % DUMMY_NAMES.size()
		KEY_F11:
			var window := get_window()
			var is_full := window.mode == Window.MODE_FULLSCREEN
			window.mode = Window.MODE_WINDOWED if is_full else Window.MODE_FULLSCREEN


func _toggle_pause_or_rematch() -> void:
	if sim != null and sim.phase == MatchSim.Phase.MATCH_END:
		new_match()
	else:
		paused = not paused
