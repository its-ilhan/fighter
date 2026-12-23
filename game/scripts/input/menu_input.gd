extends RefCounted
## Turns key presses and gamepad buttons into menu actions.

const Settings := preload("res://scripts/app/settings.gd")
const PlayerInput := preload("res://scripts/input/player_input.gd")

static var stick := {}  # which way each stick was last pushed


## Returns [action, player]. The action is "up", "down", "left", "right", "ok",
## "back", "start" or "" for nothing.
static func read(event: InputEvent) -> Array:
	if event is InputEventKey and event.pressed:
		var key: int = event.physical_keycode
		if key == KEY_ESCAPE or key == KEY_BACKSPACE:
			return ["" if event.echo else "back", 0]
		if key == KEY_ENTER or key == KEY_KP_ENTER:
			return ["" if event.echo else "ok", 0]
		for player in 2:
			var action: int = Settings.keys[player].find(key)
			if action >= 0 and action < 4:
				return [Settings.ACTIONS[action], player]
			if action == 4 and not event.echo:
				return ["ok", player]
	elif event is InputEventJoypadButton and event.pressed:
		const BUTTONS := {JOY_BUTTON_A: "ok", JOY_BUTTON_B: "back", JOY_BUTTON_START: "start",
			JOY_BUTTON_DPAD_UP: "up", JOY_BUTTON_DPAD_DOWN: "down",
			JOY_BUTTON_DPAD_LEFT: "left", JOY_BUTTON_DPAD_RIGHT: "right"}
		return [BUTTONS.get(event.button_index, ""), _owner(event.device)]
	elif event is InputEventJoypadMotion and event.axis in [JOY_AXIS_LEFT_X, JOY_AXIS_LEFT_Y]:
		var id := "%d/%d" % [event.device, event.axis]
		var push := 0
		if absf(event.axis_value) > 0.6:
			push = signi(int(event.axis_value * 10))
		elif absf(event.axis_value) > 0.3:
			return ["", 0]
		if push != stick.get(id, 0):
			stick[id] = push
			if push != 0:
				var names := ["left", "right"] if event.axis == JOY_AXIS_LEFT_X else ["up", "down"]
				return [names[0 if push < 0 else 1], _owner(event.device)]
	return ["", 0]


static func _owner(device: int) -> int:
	return 1 if PlayerInput.pad_for(1) == device else 0
