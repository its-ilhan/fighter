extends "res://scripts/screens/menu_screen.gd"
## The menu over a paused match.

var game: Node2D   # match.gd


func _ready() -> void:
	back_label = ""        # "keep playing" is the first line
	list_top = 100
	row_height = 19


func refresh() -> void:
	if game.online != null:
		items = [
			{"label": "KEEP PLAYING", "go": func() -> void: game.set_paused(false)},
			{"label": "SHOW MOVES", "value": func() -> String: return "ON" if Settings.show_moves else "OFF", "change": _show_moves},
			{"label": "ALL MOVES", "go": func() -> void: app.push("moves")},
			{"label": "SETTINGS", "go": func() -> void: app.push("settings")},
			{"label": "LEAVE THE FIGHT", "go": func() -> void: app.open("title")},
		]
		return
	items = [
		{"label": "KEEP PLAYING", "go": func() -> void: game.set_paused(false)},
		{"label": "RESTART MATCH", "go": func() -> void: app.start_match(game.config)},
		{"label": "SHOW MOVES", "value": func() -> String: return "ON" if Settings.show_moves else "OFF", "change": _show_moves},
	]
	if game.config["mode"] == "training":
		items.append({"label": "PARTNER", "value": func() -> String: return game.PARTNERS[game.partner], "change": game.change_partner})
	items.append_array([
		{"label": "HITBOXES", "value": func() -> String: return "SHOWN" if game.debug else "HIDDEN", "change": func(_step: int) -> void: game.toggle_debug()},
		{"label": "ALL MOVES", "go": func() -> void: app.push("moves")},
		{"label": "SETTINGS", "go": func() -> void: app.push("settings")},
		{"label": "CHANGE FIGHTERS", "go": func() -> void: app.start_select(game.config)},
		{"label": "MAIN MENU", "go": func() -> void: app.open("title")},
	])


func _show_moves(_step: int) -> void:
	Settings.show_moves = not Settings.show_moves
	Settings.save_file()


func go_back() -> void:
	game.set_paused(false)


func on_action(action: String, player: int) -> void:
	if action == "start":
		game.set_paused(false)
	else:
		super(action, player)


func _draw() -> void:
	draw_rect(Rect2(0, 0, 640, 360), Color(0, 0, 0, 0.6 if game.online == null else 0.3))
	Ui.panel(self, Rect2(170, 58, 300, 64 + items.size() * row_height))
	Ui.center(self, "PAUSED" if game.online == null else "THE FIGHT GOES ON!", 86, Ui.GOLD, 16)
	draw_items()
