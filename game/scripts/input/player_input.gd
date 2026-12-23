extends RefCounted
## Reads one player's keyboard keys and gamepad and packs them into one number.

const Bits := preload("res://scripts/core/input_bits.gd")
const Settings := preload("res://scripts/app/settings.gd")
const STICK_DEADZONE := 0.5

## True when only one person is playing, so a single gamepad belongs to them.
static var solo := false
## Pretend gamepads, for the automatic tests.
static var test_pads: Array[int] = []

var player: int
var tapped := 0  # presses since the last tick, so a very quick tap still counts


func _init(player_index: int) -> void:
	player = player_index


static func pads() -> Array[int]:
	return test_pads if not test_pads.is_empty() else Input.get_connected_joypads()


## With one gamepad and two people it belongs to player 2, so player 1 can use
## the keyboard. With two, the first is player 1. The keyboard always works.
static func pad_for(player_index: int) -> int:
	var connected := pads()
	if solo:
		return connected[0] if player_index == 0 and not connected.is_empty() else -1
	if connected.size() >= 2:
		return connected[player_index]
	if connected.size() == 1 and player_index == 1:
		return connected[0]
	return -1


func notice(event: InputEvent) -> void:
	var action := -1
	if event is InputEventKey and event.pressed and not event.echo:
		action = Settings.keys[player].find(event.physical_keycode)
	elif event is InputEventJoypadButton and event.pressed and event.device == pad_for(player):
		action = Settings.buttons[player].find(event.button_index)
	if action >= 0:
		tapped |= Settings.ACTION_BITS[action]


func read() -> int:
	var bits := tapped
	tapped = 0
	for action in Settings.ACTIONS.size():
		if Input.is_physical_key_pressed(Settings.keys[player][action]):
			bits |= Settings.ACTION_BITS[action]
	var pad := pad_for(player)
	if pad >= 0:
		for action in Settings.ACTIONS.size():
			if Input.is_joy_button_pressed(pad, Settings.buttons[player][action]):
				bits |= Settings.ACTION_BITS[action]
		# The right bumper also blocks, unless it has been given another job.
		if not JOY_BUTTON_RIGHT_SHOULDER in Settings.buttons[player]:
			if Input.is_joy_button_pressed(pad, JOY_BUTTON_RIGHT_SHOULDER):
				bits |= Bits.BLOCK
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
