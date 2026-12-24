extends "res://scripts/screens/menu_screen.gd"
## The first page: choose how to play.

const Cpu := preload("res://scripts/cpu/cpu_player.gd")
const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")


func _ready() -> void:
	list_top = 148
	row_width = 180
	_main_list()


func _main_list(start := 0) -> void:
	index = start
	back_label = ""
	items = [
		{"label": "2 PLAYERS", "go": func() -> void: app.start_select({"mode": "versus"})},
		{"label": "VS COMPUTER", "go": _level_list},
		{"label": "TRAINING", "go": func() -> void: app.start_select({"mode": "training"})},
		{"label": "AVATARS", "go": func() -> void: app.open("fighters")},
		{"label": "MOVES", "go": func() -> void: app.push("moves")},
		{"label": "SETTINGS", "go": func() -> void: app.push("settings")},
		{"label": "QUIT", "go": func() -> void: app.quit()},
	]


func _level_list() -> void:
	items = []
	back_label = "BACK"
	for i in Cpu.LEVEL_NAMES.size():
		items.append({"label": Cpu.LEVEL_NAMES[i],
			"go": func() -> void: app.start_select({"mode": "cpu", "level": i})})
	items.append({"label": "BACK", "go": _main_list.bind(1)})
	index = 0


func go_back() -> void:
	if items.size() == 4:
		_main_list(1)


func _draw() -> void:
	Ui.backdrop(self, 300)
	draw_rect(Rect2(70, 299, 100, 5), Color(0, 0, 0, 0.35))
	draw_rect(Rect2(470, 299, 100, 5), Color(0, 0, 0, 0.35))
	var config := {"fighters": Settings.fighters}
	for player in 2:
		AvatarStore.skin(Settings.fighters[player]).draw(self, idle_frame(player * 16), Vector2(116 if player == 0 else 524, 302),
			1 if player == 0 else -1, Ui.COLOURS[player], app.light_for(config, player), 2.0)
	Ui.center(self, "FIGHTER", 96, Ui.GOLD, 48)
	Ui.center(self, "CHOOSE A LEVEL" if items.size() == 4 else "ONE ON ONE", 126, Ui.CREAM)
	draw_items()
	Ui.center(self, "UP / DOWN: MOVE    ENTER: CHOOSE    ESC: BACK", 346, Ui.GREY)
