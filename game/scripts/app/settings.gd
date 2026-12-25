extends RefCounted
## The player's settings and controls, kept in user://settings.cfg.

const Bits := preload("res://scripts/core/input_bits.gd")
const PATH := "user://settings.cfg"

const ACTIONS := ["up", "down", "left", "right", "light", "heavy", "kick", "block", "taunt"]
const ACTION_NAMES := ["UP / JUMP", "DOWN / CROUCH", "LEFT", "RIGHT", "LIGHT PUNCH", "HEAVY PUNCH",
	"KICK", "BLOCK", "TAUNT"]
const ACTION_BITS := [Bits.UP, Bits.DOWN, Bits.LEFT, Bits.RIGHT, Bits.LIGHT, Bits.HEAVY,
	Bits.KICK, Bits.BLOCK, Bits.TAUNT]

## Keys go by their position on the board, so other layouts work the same way.
const DEFAULT_KEYS := [
	[KEY_W, KEY_S, KEY_A, KEY_D, KEY_F, KEY_G, KEY_V, KEY_B, KEY_T],
	[KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT, KEY_K, KEY_L, KEY_COMMA, KEY_PERIOD, KEY_O],
]
const DEFAULT_BUTTONS := [JOY_BUTTON_DPAD_UP, JOY_BUTTON_DPAD_DOWN, JOY_BUTTON_DPAD_LEFT,
	JOY_BUTTON_DPAD_RIGHT, JOY_BUTTON_X, JOY_BUTTON_Y, JOY_BUTTON_A, JOY_BUTTON_B, JOY_BUTTON_LEFT_SHOULDER]
const FIXED_KEYS := [KEY_ESCAPE, KEY_ENTER, KEY_KP_ENTER, KEY_TAB, KEY_F11]

static var keys: Array[Array] = [DEFAULT_KEYS[0].duplicate(), DEFAULT_KEYS[1].duplicate()]
static var buttons: Array[Array] = [DEFAULT_BUTTONS.duplicate(), DEFAULT_BUTTONS.duplicate()]
static var volume := 8        # 0 to 10
static var effects := 8       # 0 to 10
static var music := 6         # 0 to 10
static var full_screen := false
static var window_scale := 0  # 0 = as big as fits
static var vsync := true
static var fast := false       # draws the picture small and makes it bigger, for slow laptops
static var show_moves := true  # the list of keys under the fight
static var shake := true       # screen shake and flashes
static var bangla := false     # the language
static var stage := "rooftop"  # the last location, or "random"
static var fighters: Array = ["", ""]  # who each player used last, "" is the mannequin


static func load_file() -> void:
	var file := ConfigFile.new()
	if file.load(PATH) != OK:
		return
	volume = clampi(int(file.get_value("sound", "volume", volume)), 0, 10)
	effects = clampi(int(file.get_value("sound", "effects", effects)), 0, 10)
	music = clampi(int(file.get_value("sound", "music", music)), 0, 10)
	shake = bool(file.get_value("screen", "shake", shake))
	bangla = bool(file.get_value("screen", "bangla", bangla))
	stage = str(file.get_value("fighters", "stage", stage))
	full_screen = bool(file.get_value("screen", "full_screen", full_screen))
	window_scale = clampi(int(file.get_value("screen", "window_scale", window_scale)), 0, 6)
	vsync = bool(file.get_value("screen", "vsync", vsync))
	fast = bool(file.get_value("screen", "fast", fast))
	show_moves = bool(file.get_value("screen", "show_moves", show_moves))
	for player in 2:
		fighters[player] = str(file.get_value("fighters", "player_%d" % (player + 1), ""))
		keys[player] = _read_list(file, "keys_%d" % (player + 1), DEFAULT_KEYS[player])
		buttons[player] = _read_list(file, "buttons_%d" % (player + 1), DEFAULT_BUTTONS)


static func _read_list(file: ConfigFile, section: String, defaults: Array) -> Array:
	var out := []
	for i in ACTIONS.size():
		out.append(int(file.get_value(section, ACTIONS[i], defaults[i])))
	return out


static func save_file() -> void:
	var file := ConfigFile.new()
	file.set_value("sound", "volume", volume)
	file.set_value("sound", "effects", effects)
	file.set_value("sound", "music", music)
	file.set_value("screen", "shake", shake)
	file.set_value("screen", "bangla", bangla)
	file.set_value("fighters", "stage", stage)
	file.set_value("screen", "full_screen", full_screen)
	file.set_value("screen", "window_scale", window_scale)
	file.set_value("screen", "vsync", vsync)
	file.set_value("screen", "fast", fast)
	file.set_value("screen", "show_moves", show_moves)
	for player in 2:
		file.set_value("fighters", "player_%d" % (player + 1), fighters[player])
		for i in ACTIONS.size():
			file.set_value("keys_%d" % (player + 1), ACTIONS[i], keys[player][i])
			file.set_value("buttons_%d" % (player + 1), ACTIONS[i], buttons[player][i])
	file.save(PATH)


static func reset_controls() -> void:
	for player in 2:
		keys[player] = DEFAULT_KEYS[player].duplicate()
		buttons[player] = DEFAULT_BUTTONS.duplicate()


## Gives a key to an action. If the key was already in use, the two swap, so no
## action is ever left without a key. Both players share one keyboard.
static func set_key(player: int, action: int, key: int) -> void:
	for p in 2:
		var used: int = keys[p].find(key)
		if used >= 0:
			keys[p][used] = keys[player][action]
	keys[player][action] = key


static func set_button(player: int, action: int, button: int) -> void:
	var used: int = buttons[player].find(button)
	if used >= 0:
		buttons[player][used] = buttons[player][action]
	buttons[player][action] = button


static func key_name(key: int) -> String:
	const SHORT := {KEY_COMMA: ",", KEY_PERIOD: ".", KEY_SLASH: "/", KEY_SEMICOLON: ";", KEY_APOSTROPHE: "'",
		KEY_BRACKETLEFT: "[", KEY_BRACKETRIGHT: "]", KEY_BACKSLASH: "\\", KEY_MINUS: "-", KEY_EQUAL: "=",
		KEY_QUOTELEFT: "`"}
	if SHORT.has(key):
		return SHORT[key]
	# Letters can sit elsewhere on other keyboard layouts, so show what is printed.
	if key >= KEY_A and key <= KEY_Z and DisplayServer.get_name() != "headless":
		var printed := DisplayServer.keyboard_get_keycode_from_physical(key)
		if printed >= KEY_A and printed <= KEY_Z:
			key = printed
	return OS.get_keycode_string(key).to_upper()


static func button_name(button: int) -> String:
	const NAMES := {JOY_BUTTON_A: "A", JOY_BUTTON_B: "B", JOY_BUTTON_X: "X", JOY_BUTTON_Y: "Y",
		JOY_BUTTON_LEFT_SHOULDER: "LB", JOY_BUTTON_RIGHT_SHOULDER: "RB", JOY_BUTTON_BACK: "BACK",
		JOY_BUTTON_LEFT_STICK: "L STICK", JOY_BUTTON_RIGHT_STICK: "R STICK",
		JOY_BUTTON_DPAD_UP: "D-UP", JOY_BUTTON_DPAD_DOWN: "D-DOWN",
		JOY_BUTTON_DPAD_LEFT: "D-LEFT", JOY_BUTTON_DPAD_RIGHT: "D-RIGHT"}
	return NAMES.get(button, "BTN %d" % button)
