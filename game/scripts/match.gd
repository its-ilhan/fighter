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
const Settings := preload("res://scripts/app/settings.gd")
const Stages := preload("res://scripts/view/stages.gd")
const StageView := preload("res://scripts/view/stage_view.gd")
const FighterView := preload("res://scripts/view/fighter_view.gd")
const Effects := preload("res://scripts/view/effects.gd")
const FinisherView := preload("res://scripts/view/finisher_view.gd")
const Rollback := preload("res://scripts/online/rollback.gd")

## What player 2 does in training.
const PARTNERS := ["STANDS", "CROUCHES", "BLOCKS STANDING", "BLOCKS CROUCHING", "JUMPS",
	"FIGHTS: EASY", "FIGHTS: MEDIUM", "FIGHTS: HARD", "PLAYER 2'S KEYS"]
const PARTNER_INPUT := [0, Bits.DOWN, Bits.BLOCK, Bits.BLOCK | Bits.DOWN, Bits.UP]

const GROUND_Y := 268
const SCREEN := Vector2i(640, 360)
const RESULTS_DELAY := 170
## A knockout: this many screen updates in slow motion, and how fast time goes then.
const SLOW_TICKS := 108
const SLOW_SPEED := 0.3
const CLOSE_UP := 1.32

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
var by_hand := false           # step() is called by the video maker instead
var half_view := 320.0         # half of what the camera sees. A video is narrower
var watched := -1              # the fighter that has to stay in the picture of a video
var ko_tick := -1              # the last knockout, for the video
var slow := 0                  # slow motion that is left
var time_part := 0.0           # in slow motion: how far it is to the next tick
var zoom := 1.0
var online: Node               # online.gd, when the other player is on another computer
var fight: Rollback            # keeps both computers in step
var me := 0                    # online: which fighter is mine
var late := 0                  # screen updates without news from the other player
var alone_ticks := 0           # since they left
var unseen: Array[Dictionary] = []

@onready var world: Node2D = $World
@onready var stage: StageView = $World/Stage
@onready var fighter_views: Array[FighterView] = [$World/Fighter1, $World/Fighter2]
@onready var finisher: FinisherView = $World/Finisher
@onready var effects: Effects = $World/Effects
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
	if config["mode"] == "online" and replay == null and not by_hand:
		online = app.online
		online.start_fight(sim)
		fight = online.fight
		me = online.me()
		effects.online = true
		pause_menu.refresh()
	boxes.sim = sim
	stage.id = config.get("stage", Stages.ORDER[0])
	effects.ground = stage.stage["ground"]
	effects.shaking = Settings.shake
	finisher.sim = sim
	finisher.views = fighter_views
	finisher.stage_view = stage
	finisher.effects = effects
	for view in fighter_views:
		view.on_tick()
		view.on_tick()
	Sound.music(stage.stage["music"])
	_move_camera()


func _physics_process(_delta: float) -> void:
	if sim == null or by_hand:
		return
	if paused:
		for player: PlayerInput in players:
			player.tapped = 0
		if online == null:
			return
	if online != null:
		if online.state == online.State.GONE and fight.final_tick < 0:
			_left_alone()
			return
		if fight.broken:
			online.stop("THE TWO GAMES WERE NOT THE SAME")
	step()
	if online != null:
		online.send_controls()


## The other player is gone in the middle of the fight.
func _left_alone() -> void:
	alone_ticks += 1
	hud.waiting = ""
	stage.advance(1 / 60.0)
	if alone_ticks >= RESULTS_DELAY:
		_show_results()


## One screen update. Slow motion only changes how often the match moves on, never the
## match itself.
func step() -> void:
	var speed := 1.0
	if slow > 0:
		slow -= 1
		speed = lerpf(1.0, SLOW_SPEED, clampf(slow / 28.0, 0.0, 1.0))
	zoom = lerpf(zoom, CLOSE_UP if slow > 26 else 1.0, 0.11 if slow > 26 else 0.07)
	time_part += speed
	effects.calm_down()
	stage.advance(speed / 60.0)
	if speed == 1.0 or time_part >= 1.0:
		time_part = 0.0 if speed == 1.0 else time_part - 1.0
		_advance()
	for view in fighter_views:
		view.part = time_part if slow > 0 else 1.0
	_move_camera()
	if sim.phase == MatchSim.Phase.MATCH_END:
		over_ticks += 1
		if over_ticks >= RESULTS_DELAY:
			_show_results()


func _advance() -> void:
	if fight != null:
		_advance_online()
		return
	var inputs := [players[0].read(), players[1].read()]
	if replay != null:
		inputs = [0, 0]
		if replay_tick < replay.size():
			inputs = [replay.inputs_1[replay_tick], replay.inputs_2[replay_tick]]
		elif sim.phase != MatchSim.Phase.MATCH_END:
			_show_results()
			return
		replay_tick += 1
	elif cpu != null:
		inputs[1] = cpu.read(sim)
	elif config["mode"] == "training" and partner < PARTNER_INPUT.size():
		inputs[1] = PARTNER_INPUT[partner]
	var match_over := sim.phase == MatchSim.Phase.MATCH_END
	sim.tick(inputs[0], inputs[1])
	if replay == null and not match_over and not sim.training:
		recording.record(inputs[0], inputs[1], sim.checksum())
	_count(sim.events)
	_show_tick(inputs)


## Online: rollback.gd plays the tick. What was shown doesn't happen twice, and what counts
## is only counted once it is certain.
func _advance_online() -> void:
	var moved := fight.step(0 if paused else players[0].read())
	unseen.append_array(fight.events)
	_count(fight.certain)
	late = 0 if moved else late + 1
	hud.waiting = "WAITING FOR %s" % online.who() if late > 40 else ""
	if not moved:
		return
	sim.events.assign(unseen)
	unseen.clear()
	_show_tick([0, 0])


func _show_tick(inputs: Array) -> void:
	for view in fighter_views:
		view.on_tick()
	effects.on_tick(sim)
	_play_sounds()
	finisher.on_tick()
	stage.quiet = sim.phase >= MatchSim.Phase.MATCH_END
	hud.on_tick(sim, inputs)


func _count(events: Array[Dictionary]) -> void:
	for event in events:
		if event["type"] == "hit":
			var mine: Dictionary = stats[event["attacker"]]
			mine["hits"] += 1
			mine["damage"] += event["damage"]
			mine["combo"] = maxi(mine["combo"], event["combo"])
		elif event["type"] == "block":
			stats[1 - event["attacker"]]["blocks"] += 1
	stats[0]["rounds"] = sim.wins_1
	stats[1]["rounds"] = sim.wins_2


func _play_sounds() -> void:
	for event in sim.events:
		match event["type"]:
			"hit":
				Sound.play("hit_heavy" if event["heavy"] else "hit_light")
				if event["heavy"] or event["combo"] >= 3:
					stage.cheer(1.1)
			"block":
				Sound.play("block")
			"grab", "escape", "clash":
				Sound.play("block")
			"ko":
				Sound.play("ko")
				Sound.play("cheer")
				stage.cheer(3.5)
				slow = SLOW_TICKS
				ko_tick = event.get("tick", recording.size())
				time_part = 0.0
			"time":
				Sound.play("bell")
			"finish":
				Sound.play("gong")
			"finisher":
				Sound.play("choose")
	if sim.phase == MatchSim.Phase.INTRO and sim.phase_ticks == 40:
		Sound.play("bell")
	for i in 2:
		var fighter := sim.fighters[i]
		if effects.reached(i, 1):
			if fighter.state == Fighter.State.LAND:
				Sound.play("land")
			elif fighter.state == Fighter.State.DOWN or fighter.state == Fighter.State.KO:
				Sound.play("fall")
		if fighter.state == Fighter.State.ATTACK:
			var info: Dictionary = data.moves[fighter.move]
			if effects.reached(i, info["startup"] - 1) and info["damage"] > 0 and not info["shoots"]:
				Sound.play("whoosh")
			if effects.reached(i, info["startup"] + 1):
				if info["shoots"]:
					Sound.play("ball")
				elif info["id"] == "ground_slam":
					Sound.play("slam")


func _show_results() -> void:
	if by_hand:
		return
	if replay != null:
		app.open("results", results)
	elif fight != null:
		var left := fight.final_tick < 0
		app.open("results", {"config": config, "winner": me if left else sim.match_winner, "stats": stats,
			"replay": fight.to_replay(), "ko_tick": ko_tick, "left": left})
	else:
		app.open("results", {"config": config, "winner": sim.match_winner, "stats": stats, "replay": recording, "ko_tick": ko_tick})


## Follows the middle between the two fighters. The ground stays where it is, also closer up.
func _move_camera() -> void:
	var middle := (fighter_views[0].place().x + fighter_views[1].place().x) / 2
	if watched >= 0:
		var spare := (half_view - 50.0) / zoom
		middle = clampf(middle, fighter_views[watched].place().x - spare, fighter_views[watched].place().x + spare)
	var room := 480.0 - half_view / zoom
	middle = clampf(middle, -room, room)
	stage.camera = middle
	stage.half_view = half_view
	world.scale = Vector2(zoom, zoom)
	world.position = (Vector2(SCREEN.x / 2 - middle * zoom, GROUND_Y + (zoom - 1.0) * 66) + effects.shake_offset()).round()


## Plays a part of the replay without showing it. Returns false at the end of it.
func skip(ticks: int) -> bool:
	for i in ticks:
		if replay_tick >= replay.size():
			return false
		sim.tick(replay.inputs_1[replay_tick], replay.inputs_2[replay_tick])
		replay_tick += 1
	return true


## After skip(): nothing may slide in from where it was before.
func arrive() -> void:
	for view in fighter_views:
		view.on_tick()
		view.on_tick()
	slow = 0
	zoom = 1.0
	_move_camera()


# --- Pausing and practice tools ----------------------------------------------

## True two thirds of the time, for words that blink.
func clock_blink() -> bool:
	return sim.frame / 14 % 3 != 0


func set_paused(value: bool) -> void:
	paused = value
	stepping = false
	pause_menu.visible = value
	pause_menu.index = 0
	Sound.lower_music(value and online == null)


func _exit_tree() -> void:
	if not by_hand:
		Sound.lower_music(false)


func toggle_debug() -> void:
	debug = not debug
	boxes.visible = debug


func change_partner(step: int) -> void:
	partner = posmod(partner + step, PARTNERS.size())
	cpu = Cpu.new(1, partner - 5) if partner >= 5 and partner <= 7 else null


## Where a fighter's feet are on the screen.
func on_screen(who: int) -> Vector2:
	return world.position + fighter_views[who].place() * zoom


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
		if event.physical_keycode == KEY_TAB and not event.echo and online == null:
			toggle_debug()
			return true
		if event.physical_keycode == KEY_SPACE and paused and online == null:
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
