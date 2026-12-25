extends "res://scripts/screens/menu_screen.gd"
## The first page: choose how to play.

const Cpu := preload("res://scripts/cpu/cpu_player.gd")
const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const StageView := preload("res://scripts/view/stage_view.gd")
const FighterView := preload("res://scripts/view/fighter_view.gd")

var view := StageView.new()


func _ready() -> void:
	list_top = 142
	row_height = 19
	row_width = 180
	_main_list()
	view.id = app.menu_stage()
	view.show_behind_parent = true
	add_child(view)
	view.z_index = 0
	view.front.visible = false
	view.scale = Vector2(1.2, 1.2)


func _physics_process(delta: float) -> void:
	super(delta)
	view.camera = sin(clock / 260.0) * 80
	view.position = Vector2(320 - view.camera * 1.2, 302)
	view.advance(delta)


func _main_list(start := 0) -> void:
	index = start
	back_label = ""
	items = [
		{"label": "2 PLAYERS", "go": func() -> void: app.start_select({"mode": "versus"})},
		{"label": "VS COMPUTER", "go": _level_list},
		{"label": "ONLINE", "go": func() -> void: app.start_select({"mode": "online"})},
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
	draw_rect(Rect2(0, 0, 640, 360), Color(Ui.NIGHT, 0.34))
	draw_rect(Rect2(214, 134, 212, 14 + items.size() * row_height), Color(Ui.PANEL, 0.82))
	draw_rect(Rect2(0, 332, 640, 28), Color(Ui.PANEL, 0.72))
	for x: float in [116.0, 524.0]:
		draw_set_transform(Vector2(x, 302), 0.0, Vector2(2, 2))
		FighterView.draw_shadow(self, 0)
		draw_set_transform(Vector2.ZERO)
	var config := {"fighters": Settings.fighters}
	for player in 2:
		AvatarStore.skin(Settings.fighters[player]).draw(self, idle_frame(player * 16), Vector2(116 if player == 0 else 524, 302),
			1 if player == 0 else -1, Ui.COLOURS[player], app.light_for(config, player), 2.0)
	Ui.center(self, "FIGHTER", 96, Ui.GOLD, 48)
	Ui.center(self, "CHOOSE A LEVEL" if items.size() == 4 else "ONE ON ONE", 124, Ui.CREAM)
	draw_items()
	Ui.center(self, "UP / DOWN: MOVE    ENTER: CHOOSE    ESC: BACK", 346, Ui.GREY)
