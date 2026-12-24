extends Node2D
## Runs a match: reads the controls 60 times a second, moves the match forward
## one tick, and lets the view scripts draw the result.

const MatchSim := preload("res://scripts/core/match_sim.gd")
const FighterData := preload("res://scripts/core/fighter_data.gd")
const Fighter := preload("res://scripts/core/fighter.gd")
const Replay := preload("res://scripts/core/replay.gd")
const PlayerInput := preload("res://scripts/input/player_input.gd")
const Bits := preload("res://scripts/core/input_bits.gd")
const Cpu := preload("res://scripts/cpu/cpu_player.gd")
const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const Sound := preload("res://scripts/app/sound.gd")
const Ui := preload("res://scripts/app/ui.gd")
const PauseMenu := preload("res://scripts/screens/pause_menu.gd")

## What player 2 does in training.
const PARTNERS := ["STANDS", "CROUCHES", "BLOCKS STANDING", "BLOCKS CROUCHING", "JUMPS",
	"FIGHTS: EASY", "FIGHTS: MEDIUM", "FIGHTS: HARD", "PLAYER 2'S KEYS"]
const PARTNER_INPUT := [0, Bits.DOWN, Bits.BLOCK, Bits.BLOCK | Bits.DOWN, Bits.UP]

const GROUND_Y := 268
const SCREEN := Vector2i(640, 360)
const RESULTS_DELAY := 170

var app: Node                  # main.gd
var config := {}
var replay: Replay             # set when watching a replay
var results := {}              # what to show again after the replay
var data: FighterData
var sim: MatchSim
var recording := Replay.new()
var players := [PlayerInput.new(0), PlayerInput.new(1)]
var cpu: Cpu
var partner := 0
var paused := false
var stepping := false          # paused, moving one frame at a time
var debug := false
var load_errors := ""
var replay_tick := 0
var over_ticks := 0
var stats: Array = []

@onready var world: Node2D = $World
@onready var fighter_views: Array[Node2D] = [$World/Fighter1, $World/Fighter2]
@onready var boxes: Node2D = $World/Boxes
@onready var hud: Control = $Screen/Hud
@onready var pause_menu: Control = $Screen/Pause


func _ready() -> void:
	data = FighterData.new()
	if not data.load_fighter():
		load_errors = "\n".join(data.errors)
		push_error(load_errors)
	hud.game = self
	pause_menu.game = self
	pause_menu.app = app
	pause_menu.refresh()
	pause_menu.visible = false
	boxes.visible = false
	boxes.z_index = 5
	if load_errors != "":
		return
	sim = MatchSim.new(data, config["mode"] == "training")
	recording.training = sim.training
	if config["mode"] == "cpu":
		cpu = Cpu.new(1, config["level"])
	for i in 2:
		fighter_views[i].fighter = sim.fighters[i]
		fighter_views[i].skin = AvatarStore.skin(config["fighters"][i])
		fighter_views[i].base_light = app.light_for(config, i)
		fighter_views[i].tint = Ui.COLOURS[config["colours"][i]]
		stats.append({"rounds": 0, "hits": 0, "blocks": 0, "combo": 0, "damage": 0})
	boxes.sim = sim
	_move_camera()


func _physics_process(_delta: float) -> void:
	if sim == null:
		return
	if paused:
		for player: PlayerInput in players:
			player.tapped = 0
		return
	_advance()
	if sim.phase == MatchSim.Phase.MATCH_END:
		over_ticks += 1
		if over_ticks >= RESULTS_DELAY:
			_show_results()


func _advance() -> void:
	var inputs := [players[0].read(), players[1].read()]
	if replay != null:
		if replay_tick >= replay.size():
			_show_results()
			return
		inputs = [replay.inputs_1[replay_tick], replay.inputs_2[replay_tick]]
		replay_tick += 1
	elif cpu != null:
		inputs[1] = cpu.read(sim)
	elif config["mode"] == "training" and partner < PARTNER_INPUT.size():
		inputs[1] = PARTNER_INPUT[partner]
	var match_over := sim.phase == MatchSim.Phase.MATCH_END
	sim.tick(inputs[0], inputs[1])
	if replay == null and not match_over and not sim.training:
		recording.record(inputs[0], inputs[1], sim.checksum())
	_count_and_play_sounds()
	hud.on_tick(sim, inputs)
	_move_camera()


func _count_and_play_sounds() -> void:
	for event in sim.events:
		match event["type"]:
			"hit":
				var mine: Dictionary = stats[event["attacker"]]
				mine["hits"] += 1
				mine["damage"] += event["damage"]
				mine["combo"] = maxi(mine["combo"], event["combo"])
				Sound.play("hit_heavy" if event["heavy"] else "hit_light")
			"block":
				stats[1 - event["attacker"]]["blocks"] += 1
				Sound.play("block")
			"grab", "escape", "clash":
				Sound.play("block")
			"ko":
				Sound.play("ko")
			"time":
				Sound.play("bell")
	stats[0]["rounds"] = sim.wins_1
	stats[1]["rounds"] = sim.wins_2
	if sim.phase == MatchSim.Phase.INTRO and sim.phase_ticks == 40:
		Sound.play("bell")
	for fighter in sim.fighters:
		if fighter.state == Fighter.State.ATTACK and fighter.hitstop == 0:
			var info: Dictionary = data.moves[fighter.move]
			if fighter.state_frame == info["startup"] - 1 and info["damage"] > 0 and not info["shoots"]:
				Sound.play("whoosh")
			elif fighter.state_frame == info["startup"] + 1:
				if info["shoots"]:
					Sound.play("ball")
				elif info["id"] == "ground_slam":
					Sound.play("slam")


func _show_results() -> void:
	if replay != null:
		app.open("results", results)
	else:
		app.open("results", {"config": config, "winner": sim.match_winner, "stats": stats, "replay": recording})


func _move_camera() -> void:
	var middle := (sim.fighters[0].x + sim.fighters[1].x) / 2 / MatchSim.SUB
	world.position = Vector2(SCREEN.x / 2 - clampi(middle, -160, 160), GROUND_Y)


# --- Pausing and practice tools ----------------------------------------------

func set_paused(value: bool) -> void:
	paused = value
	stepping = false
	pause_menu.visible = value
	pause_menu.index = 0


func toggle_debug() -> void:
	debug = not debug
	boxes.visible = debug


func change_partner(step: int) -> void:
	partner = posmod(partner + step, PARTNERS.size())
	cpu = Cpu.new(1, partner - 5) if partner >= 5 and partner <= 7 else null


func on_pad_lost() -> void:
	if not paused and replay == null:
		set_paused(true)


func on_event(event: InputEvent) -> bool:
	if load_errors != "":
		return false
	if not paused:
		for player: PlayerInput in players:
			player.notice(event)
		if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
			if hud.PAUSE_BUTTON.grow(4).has_point(event.position):
				on_action("start", 0)
			elif over_ticks > 40:
				on_action("ok", 0)
			return true
	if event is InputEventKey and event.pressed:
		if event.physical_keycode == KEY_TAB and not event.echo:
			toggle_debug()
			return true
		if event.physical_keycode == KEY_SPACE and paused:
			# Moves one frame at a time, to look closely at a move.
			stepping = true
			pause_menu.visible = false
			_advance()
			return true
	return paused and not stepping and pause_menu.on_event(event)


func on_action(action: String, player: int) -> void:
	if load_errors != "":
		if action == "back":
			app.open("title")
	elif replay != null and not paused and action in ["back", "start"]:
		_show_results()
	elif stepping:
		if action in ["back", "start"]:
			set_paused(false)
	elif paused:
		pause_menu.on_action(action, player)
	elif action == "start" or (action == "back" and not _is_play_button()):
		if sim.phase != MatchSim.Phase.MATCH_END:
			set_paused(true)
	elif action == "ok" and over_ticks > 40:
		_show_results()


## The gamepad's B button means "back" in menus but blocks during a fight.
func _is_play_button() -> bool:
	return not Input.is_physical_key_pressed(KEY_ESCAPE)
