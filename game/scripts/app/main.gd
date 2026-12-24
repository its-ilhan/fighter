extends Node
## The app: shows one page at a time (menus or the match), sends it the controls,
## and looks after the window, sound and gamepads.

const Settings := preload("res://scripts/app/settings.gd")
const Sound := preload("res://scripts/app/sound.gd")
const Ui := preload("res://scripts/app/ui.gd")
const MenuInput := preload("res://scripts/input/menu_input.gd")
const PlayerInput := preload("res://scripts/input/player_input.gd")
const Cpu := preload("res://scripts/cpu/cpu_player.gd")
const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const Stages := preload("res://scripts/view/stages.gd")
const MATCH := preload("res://scenes/match.tscn")
const SCREENS := {
	"title": preload("res://scripts/screens/title_screen.gd"),
	"select": preload("res://scripts/screens/select_screen.gd"),
	"stage": preload("res://scripts/screens/stage_screen.gd"),
	"versus": preload("res://scripts/screens/versus_screen.gd"),
	"clip": preload("res://scripts/screens/clip_screen.gd"),
	"results": preload("res://scripts/screens/results_screen.gd"),
	"settings": preload("res://scripts/screens/settings_screen.gd"),
	"controls": preload("res://scripts/screens/controls_screen.gd"),
	"moves": preload("res://scripts/screens/moves_screen.gd"),
	"fighters": preload("res://scripts/screens/fighters_screen.gd"),
	"maker": preload("res://scripts/screens/maker_screen.gd"),
}
const SIZE := Vector2i(640, 360)

var pages: Array[Node] = []   # the last one is on top and gets the controls
var layer := CanvasLayer.new()
var toast_layer := CanvasLayer.new()
var toast := Control.new()
var toast_text := ""
var toast_time := 0
var last_colours := [0, 1]


func _ready() -> void:
	Settings.load_file()
	AvatarStore.forget_guests()
	add_child(Sound.new())
	add_child(layer)
	toast_layer.layer = 10
	add_child(toast_layer)
	toast.mouse_filter = Control.MOUSE_FILTER_IGNORE
	toast_layer.add_child(toast)
	toast.draw.connect(_draw_toast)
	Input.joy_connection_changed.connect(_on_pad_changed)
	apply_screen()
	open("title")


## Settings can be opened over a paused match.
func on_settings_changed() -> void:
	if not pages.is_empty() and "effects" in pages[0]:
		pages[0].effects.shaking = Settings.shake


## The location behind the menus: the last one that was used.
func menu_stage() -> String:
	return Settings.stage if Settings.stage in Stages.ORDER else Stages.ORDER[0]


# --- Pages ------------------------------------------------------------------

## Closes everything and shows one page. "values" are set on it first.
func open(screen: String, values := {}) -> void:
	_close_all()
	Sound.music("menu")
	push(screen, values)


## Shows a page on top of the current one, for example settings over a match.
func push(screen: String, values := {}) -> void:
	var page: Control = SCREENS[screen].new()
	page.app = self
	for key: String in values:
		page.set(key, values[key])
	pages.append(page)
	layer.add_child(page)


func pop() -> void:
	if pages.size() > 1:
		pages.pop_back().queue_free()


func top() -> Node:
	return pages.back()


func _close_all() -> void:
	for page in pages:
		page.queue_free()
	pages.clear()


func _exit_tree() -> void:
	AvatarStore.forget_guests()


func quit() -> void:
	get_tree().quit()


# --- Matches ----------------------------------------------------------------
# A match is described by a small dictionary:
#   mode     "versus", "cpu" or "training"
#   level    0 to 2, against the computer
#   colours  one colour number for each player
#   fighters one fighter id for each player, "" is the mannequin
#   stage    the location, see art/stages/stages.json

func start_select(config: Dictionary) -> void:
	var again := config.has("fighters")
	var next := config.duplicate()
	next["colours"] = next.get("colours", last_colours)
	next["fighters"] = next.get("fighters", Settings.fighters).map(
		func(id: String) -> String: return id if AvatarStore.exists(id) else "")
	PlayerInput.solo = next["mode"] != "versus"
	open("select", {"config": next, "again": again})


func start_match(config: Dictionary, replay: RefCounted = null, results: Dictionary = {}) -> void:
	_close_all()
	last_colours = config["colours"]
	for player in 2:
		# The title page shows the last fighters, but not somebody who isn't saved.
		if not AvatarStore.is_guest(config["fighters"][player]):
			Settings.fighters[player] = config["fighters"][player]
	Settings.save_file()
	PlayerInput.solo = config["mode"] != "versus"
	var game := MATCH.instantiate()
	game.app = self
	game.config = config
	game.replay = replay
	game.results = results
	pages.append(game)
	add_child(game)
	move_child(game, 0)


func watch_replay(config: Dictionary, replay: RefCounted, results: Node) -> void:
	start_match(config, replay, {"config": config, "winner": results.winner, "stats": results.stats, "replay": replay, "ko_tick": results.ko_tick})


## Fighters made from photos go by their own names.
func names_for(config: Dictionary) -> Array:
	var names := ["PLAYER 1", "PLAYER 2"]
	if config["mode"] == "cpu":
		names[1] = "CPU " + Cpu.LEVEL_NAMES[config["level"]]
	elif config["mode"] == "training":
		names[1] = "PARTNER"
	var fighters: Array = config["fighters"]
	for player in 2:
		if fighters[player] != "" and AvatarStore.exists(fighters[player]):
			names[player] = AvatarStore.name_of(fighters[player])
			if player == 1 and config["mode"] == "cpu":
				names[1] = "CPU " + names[1]
	if names[0] == names[1]:
		names[1] += " 2"
	return names


## When both players are the same person, player 2 is a little bluer.
func light_for(config: Dictionary, player: int) -> Color:
	var fighters: Array = config["fighters"]
	return Color(0.70, 0.80, 1.15) if player == 1 and fighters[1] != "" and fighters[0] == fighters[1] else Color.WHITE


## A new fighter becomes player 1's choice.
func use_fighter(id: String) -> void:
	Settings.fighters[0] = id
	Settings.save_file()


func forget_fighter(id: String) -> void:
	for player in 2:
		if Settings.fighters[player] == id:
			Settings.fighters[player] = ""
	Settings.save_file()


# --- Controls ---------------------------------------------------------------

func _input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.physical_keycode == KEY_F11:
		Settings.full_screen = not Settings.full_screen
		apply_screen()
		Settings.save_file()
		return
	if pages.is_empty():
		return
	if (top().has_method("mouse_back") and top().mouse_back(event)) or top().on_event(event):
		return
	var action := MenuInput.read(event)
	if action[0] != "":
		top().on_action(action[0], action[1])


func _on_pad_changed(device: int, connected: bool) -> void:
	var owner_text := ""
	for player in 2:
		if PlayerInput.pad_for(player) == device:
			owner_text = ": PLAYER %d" % (player + 1)
	show_toast("CONTROLLER %s%s" % ["CONNECTED" if connected else "UNPLUGGED", owner_text if connected else ""])
	if not connected and not pages.is_empty() and pages[0].has_method("on_pad_lost"):
		pages[0].on_pad_lost()


func show_toast(words: String) -> void:
	toast_text = words
	toast_time = 180


func _physics_process(_delta: float) -> void:
	if toast_time > 0:
		toast_time -= 1
		toast.queue_redraw()


func _draw_toast() -> void:
	if toast_time <= 0:
		return
	var width := Ui.width(toast_text) + 28
	Ui.panel(toast, Rect2(320 - width / 2, 6, width, 22), Ui.GOLD)
	Ui.center(toast, toast_text, 21, Ui.GOLD)


# --- Window -----------------------------------------------------------------

## True when the game runs inside the Godot editor's own window.
func is_embedded() -> bool:
	return Engine.is_embedded_in_editor()


func biggest_scale() -> int:
	var usable := DisplayServer.screen_get_usable_rect()
	return maxi(1, mini((usable.size.x - 20) / SIZE.x, (usable.size.y - 40) / SIZE.y))


func apply_screen() -> void:
	if DisplayServer.get_name() == "headless":
		return
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if Settings.vsync else DisplayServer.VSYNC_DISABLED)
	if is_embedded():
		return
	var window := get_window()
	if Settings.full_screen:
		window.mode = Window.MODE_FULLSCREEN
		return
	window.mode = Window.MODE_WINDOWED
	var usable := DisplayServer.screen_get_usable_rect()
	var size := biggest_scale() if Settings.window_scale == 0 else mini(Settings.window_scale, biggest_scale())
	window.size = SIZE * size
	window.position = usable.position + (usable.size - window.size) / 2
