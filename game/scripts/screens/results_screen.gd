extends "res://scripts/screens/menu_screen.gd"
## After a match: who won, how it went, and what to do next.

const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const StageView := preload("res://scripts/view/stage_view.gd")

var config := {}
var winner := 0
var stats: Array = []
var replay: RefCounted
var ko_tick := -1             # when the last knockout was, -1 for none
var left := false             # online: the other player went away during the fight
var view := StageView.new()


func _ready() -> void:
	back_label = "MENU"
	list_top = 234
	row_height = 17
	view.id = config.get("stage", app.menu_stage())
	view.show_behind_parent = true
	add_child(view)
	view.z_index = 0
	view.front.visible = false
	view.scale = Vector2(1.45, 1.45)
	view.position = Vector2(320, 217)
	view.cheer(4.0)
	items = [
		{"label": "REMATCH", "go": func() -> void: app.start_match(config)},
		{"label": "CHANGE FIGHTERS", "go": func() -> void: app.start_select(config)},
		{"label": "CHANGE LOCATION", "go": func() -> void: app.push("stage", {"config": config.duplicate()})},
		{"label": "WATCH REPLAY", "go": func() -> void: app.watch_replay(config, replay, self)},
		{"label": "SAVE KO VIDEO", "go": func() -> void: app.push("clip", {"config": config, "winner": winner, "replay": replay, "ko_tick": ko_tick})},
		{"label": "MAIN MENU", "go": func() -> void: app.open("title")},
	]
	if config["mode"] == "online":
		items[0] = {"label": "REMATCH", "go": _ask_again}
		items = items.filter(func(item: Dictionary) -> bool: return not item["label"] in ["CHANGE FIGHTERS", "CHANGE LOCATION"])
		list_top = 246
		_show_online()
	if ko_tick < 0:
		items = items.filter(func(item: Dictionary) -> bool: return item["label"] != "SAVE KO VIDEO")


func go_back() -> void:
	app.open("title")


## Both have to want a rematch. Then both choose a location again.
func _ask_again() -> void:
	if app.online != null and not app.online.again:
		app.online.want_again()


func _show_online() -> void:
	var here: bool = app.online != null and app.online.state == app.online.State.TOGETHER
	if not here and items[0]["label"] != "FIND SOMEBODY ELSE":
		items[0] = {"label": "FIND SOMEBODY ELSE", "go": func() -> void: app.start_select({"mode": "online"})}
	elif here and app.online.again:
		items[0]["label"] = "WAITING FOR %s" % app.online.who()


func _physics_process(delta: float) -> void:
	super(delta)
	view.advance(delta)
	if config["mode"] == "online":
		_show_online()
		if app.online != null and app.online.rematch:
			app.open("stage", {"config": config})


func _draw() -> void:
	draw_rect(Rect2(0, 0, 640, 360), Color(Ui.NIGHT, 0.38))
	draw_rect(Rect2(190, list_top - 4, 260, 8 + items.size() * row_height), Color(Ui.PANEL, 0.82))
	var names: Array = app.names_for(config)
	var color: Color = Ui.COLOURS[config["colours"][winner]]
	Ui.center(self, names[winner] + " WINS!", 44, color, 24)
	var pose := "win_2" if clock < 40 else "win_%d" % (clock / 14 % 2)
	AvatarStore.skin(config["fighters"][winner]).draw(self, pose, Vector2(92, 217), 1, color, app.light_for(config, winner), 1.4)
	AvatarStore.skin(config["fighters"][1 - winner]).draw(self, "get_up_0", Vector2(556, 217), -1,
		Ui.COLOURS[config["colours"][1 - winner]], app.light_for(config, 1 - winner), 1.4)
	Ui.panel(self, Rect2(170, 64, 300, 138))
	Ui.right(self, names[0], 334, 84, Ui.COLOURS[config["colours"][0]])
	Ui.right(self, names[1], 456, 84, Ui.COLOURS[config["colours"][1]])
	var rows := [["ROUNDS", "rounds"], ["HITS", "hits"], ["BLOCKED", "blocks"], ["BEST COMBO", "combo"], ["DAMAGE", "damage"]]
	for i in rows.size():
		var y := 106 + i * 18
		Ui.text(self, rows[i][0], Vector2(182, y), Ui.GREY)
		for player in 2:
			var better: bool = stats[player][rows[i][1]] > stats[1 - player][rows[i][1]]
			Ui.right(self, str(stats[player][rows[i][1]]), 334 if player == 0 else 456, y, Ui.GOLD if better else Ui.CREAM)
	var news := ""
	if app.online != null:
		news = app.online.problem if app.online.problem != "" or not app.online.they_again else "%s WANTS A REMATCH!" % app.online.who()
	if news != "":
		draw_rect(Rect2(312 - Ui.width(news) / 2, 208, Ui.width(news) + 16, 20), Color(Ui.PANEL, 0.88))
		Ui.center(self, news, 222, Ui.GREEN if app.online.problem == "" else Ui.RED)
	draw_items()
