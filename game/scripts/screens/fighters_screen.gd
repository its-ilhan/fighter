extends "res://scripts/screens/menu_screen.gd"
## The avatar gallery: everybody who was saved. Make a new one, rename or delete.

const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const COLUMNS := 6
const CELL := 48
const SHOWN_ROWS := 3
const GRID := Vector2(40, 96)

var fighters: Array = []
var chosen := 0            # 0 is "new", the fighters come after it
var row_offset := 0
var opened := ""           # the fighter whose menu is open
var typing := false
var typed := ""
var start_with := ""


func _ready() -> void:
	list_middle = 495
	row_width = 210
	list_top = 268
	row_height = 18
	refresh(start_with)


func refresh(id := "") -> void:
	fighters = AvatarStore.ids()
	chosen = clampi(fighters.find(id) + 1 if id != "" else chosen, 0, fighters.size())
	_close_menu()
	_scroll()


func _close_menu() -> void:
	opened = ""
	typing = false
	items = []


func _open_menu(id: String, start := 0) -> void:
	opened = id
	index = start
	items = [
		{"label": "RENAME", "go": _start_typing},
		{"label": "DELETE", "go": _ask_delete},
		{"label": "BACK", "go": _close_menu},
	]


func _ask_delete() -> void:
	index = 0
	items = [
		{"label": "KEEP " + AvatarStore.name_of(opened), "go": func() -> void: _open_menu(opened, 1)},
		{"label": "DELETE FOR GOOD", "go": _delete},
	]


func _delete() -> void:
	AvatarStore.delete(opened)
	app.forget_fighter(opened)
	refresh()


func _start_typing() -> void:
	typing = true
	typed = AvatarStore.name_of(opened)


func on_event(event: InputEvent) -> bool:
	if typing:
		if event is InputEventKey and event.pressed:
			match event.keycode:
				KEY_ENTER, KEY_KP_ENTER:
					AvatarStore.rename(opened, typed.strip_edges())
					Sound.play("choose")
					_open_menu(opened)
					typing = false
				KEY_ESCAPE:
					typing = false
				KEY_BACKSPACE:
					typed = typed.left(-1)
				_:
					typed = AvatarStore.clean_name(typed + char(event.unicode)) if event.unicode >= 32 else typed
		elif event is InputEventJoypadButton and event.pressed:
			typing = false
		return true
	if event is InputEventMouseButton and event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
		if opened == "":
			on_action("up" if event.button_index == MOUSE_BUTTON_WHEEL_UP else "down", 0)
		return true
	if opened != "" and super(event):
		return true
	if event is InputEventMouseMotion or (event is InputEventMouseButton and event.pressed):
		for i in fighters.size() + 1:
			if _cell(i).has_point(mouse_at(event)):
				if opened != "":
					if event is not InputEventMouseButton:
						return true
					_close_menu()
				if i != chosen:
					chosen = i
					Sound.play("move")
				if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
					on_action("ok", 0)
				return true
	return false


func on_action(action: String, player: int) -> void:
	if opened != "":
		if action == "back":
			Sound.play("back")
			_close_menu()
		else:
			super(action, player)
		return
	var step: int = {"left": -1, "right": 1, "up": -COLUMNS, "down": COLUMNS}.get(action, 0)
	if step != 0:
		var next := chosen + step
		if next >= 0 and next <= fighters.size():
			chosen = next
			Sound.play("move")
			_scroll()
	elif action in ["ok", "start"]:
		Sound.play("choose")
		if chosen == 0:
			app.push("maker")
		else:
			_open_menu(fighters[chosen - 1])
	elif action == "back":
		Sound.play("back")
		app.open("title")


func _scroll() -> void:
	row_offset = clampi(row_offset, chosen / COLUMNS - SHOWN_ROWS + 1, chosen / COLUMNS)


func _cell(i: int) -> Rect2:
	var row := i / COLUMNS - row_offset
	if row < 0 or row >= SHOWN_ROWS:
		return Rect2(-100, -100, 0, 0)
	return Rect2(GRID + Vector2(i % COLUMNS, row) * (CELL + 8), Vector2(CELL, CELL))


func _draw() -> void:
	Ui.backdrop(self, 250)
	Ui.center(self, "AVATARS", 48, Ui.GOLD, 24)
	for i in fighters.size() + 1:
		var cell := _cell(i)
		if cell.size.x == 0:
			continue
		draw_rect(cell, Ui.PANEL)
		draw_rect(cell, Ui.GOLD if i == chosen else Color("56536f"), false, 2.0)
		if i == 0:
			Ui.center(self, "+", cell.end.y - 10, Ui.GOLD, 24, cell.get_center().x)
		else:
			AvatarStore.skin(fighters[i - 1]).draw_face(self, cell.position + Vector2(10, 10), Ui.COLOURS[0])
	if chosen == 0:
		Ui.center(self, "NEW AVATAR", 176, Ui.GOLD, 16, list_middle)
		Ui.center(self, "MADE FROM ONE PHOTO", 200, Ui.CREAM, 8, list_middle)
	else:
		var id: String = fighters[chosen - 1]
		var skin := AvatarStore.skin(id)
		if skin.portrait != null:
			draw_texture_rect(skin.portrait, Rect2(list_middle - 98, 154, 96, 96), false)
		skin.draw(self, idle_frame(), Vector2(list_middle + 48, 253), 1, Ui.COLOURS[0], Color.WHITE, 1.3)
		var words := typed + ("_" if clock / 20 % 2 == 0 else " ") if typing else AvatarStore.name_of(id)
		Ui.center(self, words, 106, Ui.CREAM if typing else Ui.GOLD, 16, list_middle)
		if AvatarStore.is_old(id) and items.is_empty():
			Ui.center(self, "OLD STYLE. MAKE A NEW ONE WITH +", 272, Ui.GREY, 8, list_middle)
	draw_items()
	var hint := "ARROWS: MOVE    ENTER: CHOOSE    ESC: BACK"
	if typing:
		hint = "TYPE A NAME    ENTER: SAVE    ESC: CANCEL"
	Ui.center(self, hint, 346, Ui.GREY)
