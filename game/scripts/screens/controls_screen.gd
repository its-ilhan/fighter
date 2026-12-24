extends "res://scripts/screens/screen.gd"
## Choose which key or gamepad button does what. One row per action, one column
## for each player's keyboard and gamepad.

const COLUMNS := ["P1 KEYS", "P2 KEYS", "P1 PAD", "P2 PAD"]
const LEFT := 178.0
const WIDTH := 108.0
const TOP := 84.0
const HEIGHT := 19.0

var row := 0
var column := 0
var waiting := false   # waiting for the new key or button
var note := ""


func on_action(action: String, _player: int) -> void:
	var rows := Settings.ACTIONS.size() + 2
	match action:
		"up", "down":
			row = posmod(row + (1 if action == "down" else -1), rows)
			Sound.play("move")
		"left", "right":
			column = posmod(column + (1 if action == "right" else -1), 4)
			Sound.play("move")
		"ok":
			_choose()
		"back":
			Sound.play("back")
			app.pop()


func _choose() -> void:
	Sound.play("choose")
	note = ""
	if row < Settings.ACTIONS.size():
		waiting = true
	elif row == Settings.ACTIONS.size():
		Settings.reset_controls()
		Settings.save_file()
		note = "CONTROLS RESET"
	else:
		app.pop()


func mouse_leave() -> void:
	if waiting:
		waiting = false
		Sound.play("back")
	else:
		super()


func on_event(event: InputEvent) -> bool:
	if waiting:
		return _catch(event)
	if event is InputEventMouseMotion or (event is InputEventMouseButton and event.pressed):
		var cell := Vector2(floorf((event.position.x - LEFT) / WIDTH), floorf((event.position.y - TOP) / HEIGHT))
		if cell.y >= 0 and cell.y < Settings.ACTIONS.size() + 2 and event.position.x > 20:
			row = int(cell.y)
			if row < Settings.ACTIONS.size() and cell.x >= 0 and cell.x < 4:
				column = int(cell.x)
			if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
				_choose()
		return true
	return false


func _catch(event: InputEvent) -> bool:
	if event is InputEventKey and event.pressed and not event.echo:
		var key: int = event.physical_keycode
		if key == KEY_ESCAPE:
			waiting = false
			Sound.play("back")
		elif column < 2:
			if key in Settings.FIXED_KEYS:
				note = "THAT KEY IS USED BY THE MENUS"
			else:
				Settings.set_key(column, row, key)
				_done()
		return true
	if event is InputEventJoypadButton and event.pressed:
		if column >= 2 and event.button_index != JOY_BUTTON_START:
			Settings.set_button(column - 2, row, event.button_index)
			_done()
		return true
	return true


func _done() -> void:
	waiting = false
	note = "SAVED"
	Settings.save_file()
	Sound.play("choose")


func _draw() -> void:
	Ui.backdrop(self)
	Ui.center(self, "CONTROLS", 44, Ui.GOLD, 24)
	for i in 4:
		Ui.center(self, COLUMNS[i], TOP - 8, Ui.COLOURS[i % 2], 8, LEFT + WIDTH * (i + 0.5))
	for r in Settings.ACTIONS.size() + 2:
		var y := TOP + r * HEIGHT
		var here := r == row
		if r >= Settings.ACTIONS.size():
			var label: String = ["RESET ALL CONTROLS", "BACK"][r - Settings.ACTIONS.size()]
			Ui.text(self, label, Vector2(30, y + 13), Ui.GOLD if here else Ui.CREAM)
			continue
		if r % 2 == 0:
			draw_rect(Rect2(22, y, 596, HEIGHT), Color(1, 1, 1, 0.03))
		Ui.text(self, Settings.ACTION_NAMES[r], Vector2(30, y + 13), Ui.GOLD if here else Ui.CREAM)
		for c in 4:
			var words := Settings.key_name(Settings.keys[c][r]) if c < 2 else Settings.button_name(Settings.buttons[c - 2][r])
			var chosen := here and c == column
			var cell := Rect2(LEFT + c * WIDTH + 2, y + 1, WIDTH - 4, HEIGHT - 2)
			if chosen:
				draw_rect(cell, Color(Ui.GOLD, 0.2))
				draw_rect(cell, Ui.GOLD, false, 1.0)
				if waiting:
					words = "..." if clock / 15 % 2 == 0 else ""
			Ui.center(self, words, y + 13, Ui.GOLD if chosen else Ui.CREAM, 8, LEFT + WIDTH * (c + 0.5))
	var hint := "ENTER: CHANGE    ESC: BACK"
	if waiting:
		hint = "PRESS A %s FOR %s    ESC: CANCEL" % ["KEY" if column < 2 else "GAMEPAD BUTTON", Settings.ACTION_NAMES[row]]
	Ui.center(self, note, 318, Ui.GREEN)
	Ui.center(self, "THE LEFT STICK ALWAYS MOVES.  THROW = LIGHT + HEAVY TOGETHER", 332, Ui.GREY)
	Ui.center(self, hint, 350, Ui.GOLD if waiting else Ui.GREY)
