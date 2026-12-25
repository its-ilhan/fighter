extends "res://scripts/screens/screen.gd"
## Where do you fight? Comes after both players are ready. The whole page shows the chosen
## location, with both fighters already standing in it. Clicking a location only shows it: the
## fight starts with the button under the pictures.

const Stages := preload("res://scripts/view/stages.gd")
const StageView := preload("res://scripts/view/stage_view.gd")
const FighterView := preload("res://scripts/view/fighter_view.gd")
const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const RANDOM := "random"
const CARD := Vector2(120, 56)
const GAP := 12
const BUTTON := Rect2(240, 321, 160, 19)
const WAIT := 20              # ticks before a key counts, for players who press OK too often
const GROUND := 246

var config := {}
var choices: Array = Stages.ORDER + [RANDOM]
var chosen := 0
var view := StageView.new()
var leaving := 0
var over := -1                # the picture under the mouse
var over_button := false
var online := false           # both players choose, and one of the two is picked
var voted := false


func _ready() -> void:
	online = config["mode"] == "online"
	if online:
		back_label = "LEAVE"
	chosen = maxi(0, choices.find(Settings.stage))
	view.show_behind_parent = true
	add_child(view)
	view.z_index = 0
	view.front.visible = false
	_show()


func _show() -> void:
	# "Random" keeps changing, so everybody sees what could come.
	view.id = choices[chosen] if choices[chosen] != RANDOM else Stages.ORDER[clock / 40 % Stages.ORDER.size()]


func _card(i: int) -> Rect2:
	var wide := choices.size() * (CARD.x + GAP) - GAP
	return Rect2(Vector2(320 - wide / 2 + i * (CARD.x + GAP), 259), CARD)


func _move_to(i: int) -> void:
	if i != chosen:
		chosen = posmod(i, choices.size())
		Sound.play("move")
		_show()


func _choose() -> void:
	Sound.play("choose")
	Settings.stage = choices[chosen]
	Settings.save_file()
	if online:
		voted = true
		app.online.vote(choices[chosen] if choices[chosen] != RANDOM else Stages.ORDER.pick_random())
		return
	config["stage"] = choices[chosen] if choices[chosen] != RANDOM else Stages.ORDER.pick_random()
	view.id = config["stage"]
	view.cheer(2.0)
	leaving = 26


## Online: both have chosen.
func _picked() -> void:
	config = app.online.next_config.duplicate()
	chosen = choices.find(config["stage"])
	view.id = config["stage"]
	view.cheer(2.0)
	Sound.play("choose")
	leaving = 80


func on_action(action: String, _player: int) -> void:
	if leaving > 0 or (voted and action != "back"):
		return
	match action:
		"left", "up":
			_move_to(posmod(chosen - 1, choices.size()))
		"right", "down":
			_move_to(posmod(chosen + 1, choices.size()))
		"ok", "start":
			if clock > WAIT:
				_choose()
		"back":
			Sound.play("back")
			if online:
				app.open("title")
			elif app.pages.size() > 1:
				app.pop()
			else:
				app.start_select(config)


func on_event(event: InputEvent) -> bool:
	if leaving > 0:
		return true
	if event is InputEventKey and event.pressed and not event.echo:
		for player in 2:
			if event.physical_keycode == Settings.keys[player][5]:       # heavy punch: back
				on_action("back", player)
				return true
	if event is InputEventMouse and not voted:
		var place := mouse_at(event)
		var pressed: bool = event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT
		over_button = BUTTON.grow(2).has_point(place)
		over = -1
		for i in choices.size():
			if _card(i).has_point(place):
				over = i
		if pressed and over >= 0:
			_move_to(over)
		elif pressed and over_button:
			_choose()
		return over >= 0 or over_button
	return false


func _physics_process(delta: float) -> void:
	super(delta)
	if choices[chosen] == RANDOM and leaving == 0:
		_show()
	view.camera = sin(clock / 150.0) * 60
	view.position = Vector2(320 - view.camera, GROUND)
	view.advance(delta)
	if online and leaving == 0 and app.online != null and not app.online.next_config.is_empty():
		_picked()
	if leaving > 0:
		leaving -= 1
		if leaving == 0:
			app.open("versus", {"config": config})


func _draw() -> void:
	var names: Array = app.names_for(config)
	for player in 2:
		var at := Vector2(320 + (-92 if player == 0 else 92), GROUND)
		var facing := 1 if player == 0 else -1
		var pose := "win_%d" % (clock / 14 % 2) if leaving > 0 else idle_frame(player * 16)
		FighterView.draw_shadow(self, at.x)
		AvatarStore.skin(config["fighters"][player]).draw(self, pose, at, facing, Ui.COLOURS[config["colours"][player]], app.light_for(config, player))
		var wide := Ui.width(names[player]) + 8
		draw_rect(Rect2(at.x - wide / 2, at.y - 125, wide, 14), Color(0.05, 0.03, 0.1, 0.62))
		Ui.center(self, names[player], at.y - 114, Ui.COLOURS[config["colours"][player]].lightened(0.3), 8, at.x)
	draw_rect(Rect2(0, 0, 640, 68), Color(Ui.PANEL, 0.72))
	Ui.center(self, "CHOOSE A LOCATION" if not online or leaving == 0 else "YOU FIGHT HERE:", 21, Ui.CREAM)
	if online and leaving == 0 and app.online != null:
		var news: String = "%s IS CHOOSING..." if voted else "%s HAS CHOSEN" if app.online.their_vote != "" else ""
		if news != "":
			news = news % app.online.who()
			draw_rect(Rect2(312 - Ui.width(news) / 2, 74, Ui.width(news) + 16, 20), Color(Ui.PANEL, 0.82))
			Ui.center(self, news, 88, Ui.GOLD)
	var random: bool = choices[chosen] == RANDOM and leaving == 0
	Ui.center(self, "RANDOM" if random else view.stage["name"], 44, Ui.GOLD, 16)
	Ui.center(self, "A SURPRISE" if random else view.stage["about"], 61, Ui.GREY)
	draw_rect(Rect2(0, 252, 640, 108), Color(Ui.PANEL, 0.78))
	for i in choices.size():
		var card := _card(i)
		var lit := i == chosen
		draw_rect(card, Ui.PANEL)
		if choices[i] == RANDOM:
			Ui.center(self, "?", card.end.y - 11, Ui.GOLD if lit else Ui.GREY, 32, card.get_center().x)
		else:
			draw_texture_rect_region(Stages.small(choices[i]), card.grow(-2), Rect2(12, 12, 296, 133), Color.WHITE if lit else Color(0.8, 0.78, 0.86) if i == over else Color(0.62, 0.6, 0.68))
		draw_rect(card, Ui.GOLD if lit else Ui.CREAM if i == over else Color("56536f"), false, 3.0 if lit else 2.0)
	var sure := leaving > 0 or voted
	draw_rect(BUTTON, Ui.GREEN if sure else Ui.GOLD if over_button else Color("3a3110"))
	draw_rect(BUTTON, Ui.GREEN if sure else Ui.GOLD, false, 2.0)
	Ui.center(self, "FIGHT HERE", BUTTON.position.y + 14, Color.WHITE if sure or over_button else Ui.GOLD)
	Ui.center(self, "BOTH OF YOU CHOOSE. ONE OF THE TWO IS PICKED." if online else "LEFT / RIGHT OR CLICK: LOOK    OK: FIGHT HERE    ESC: BACK", 354, Ui.GREY)
