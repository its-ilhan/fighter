extends RefCounted
## Reads one player's keyboard keys and gamepad and packs them into one number.

const Bits := preload("res://scripts/core/input_bits.gd")

## Keys go by their position on the board, so other layouts work the same way.
const KEYS := [
	{
		KEY_W: Bits.UP, KEY_S: Bits.DOWN, KEY_A: Bits.LEFT, KEY_D: Bits.RIGHT,
		KEY_F: Bits.LIGHT, KEY_G: Bits.HEAVY, KEY_V: Bits.KICK, KEY_B: Bits.BLOCK,
	},
	{
		KEY_UP: Bits.UP, KEY_DOWN: Bits.DOWN, KEY_LEFT: Bits.LEFT, KEY_RIGHT: Bits.RIGHT,
		KEY_K: Bits.LIGHT, KEY_L: Bits.HEAVY, KEY_COMMA: Bits.KICK, KEY_PERIOD: Bits.BLOCK,
	},
]

const PAD_BUTTONS := {
	JOY_BUTTON_DPAD_UP: Bits.UP, JOY_BUTTON_DPAD_DOWN: Bits.DOWN,
	JOY_BUTTON_DPAD_LEFT: Bits.LEFT, JOY_BUTTON_DPAD_RIGHT: Bits.RIGHT,
	JOY_BUTTON_X: Bits.LIGHT, JOY_BUTTON_Y: Bits.HEAVY,
	JOY_BUTTON_A: Bits.KICK, JOY_BUTTON_B: Bits.BLOCK,
	JOY_BUTTON_RIGHT_SHOULDER: Bits.BLOCK,
}
const STICK_DEADZONE := 0.5

var player: int
var tapped := 0  # presses since the last tick, so a very quick tap still counts


func _init(player_index: int) -> void:
	player = player_index


## With one gamepad it belongs to player 2, so player 1 can use the keyboard.
## With two, the first is player 1. The keyboard always works for both.
static func pad_for(player_index: int) -> int:
	var pads := Input.get_connected_joypads()
	if pads.size() >= 2:
		return pads[player_index]
	if pads.size() == 1 and player_index == 1:
		return pads[0]
	return -1


func notice(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		tapped |= KEYS[player].get(event.physical_keycode, 0)
	elif event is InputEventJoypadButton and event.pressed and event.device == pad_for(player):
		tapped |= PAD_BUTTONS.get(event.button_index, 0)


func read() -> int:
	var bits := tapped
	tapped = 0
	for key: int in KEYS[player]:
		if Input.is_physical_key_pressed(key):
			bits |= KEYS[player][key]
	var pad := pad_for(player)
	if pad >= 0:
		for button: int in PAD_BUTTONS:
			if Input.is_joy_button_pressed(pad, button):
				bits |= PAD_BUTTONS[button]
		var stick_x := Input.get_joy_axis(pad, JOY_AXIS_LEFT_X)
		var stick_y := Input.get_joy_axis(pad, JOY_AXIS_LEFT_Y)
		if stick_x < -STICK_DEADZONE:
			bits |= Bits.LEFT
		elif stick_x > STICK_DEADZONE:
			bits |= Bits.RIGHT
		if stick_y < -STICK_DEADZONE:
			bits |= Bits.UP
		elif stick_y > STICK_DEADZONE:
			bits |= Bits.DOWN
	return Bits.clean(bits)
