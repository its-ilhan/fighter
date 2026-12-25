extends "res://scripts/screens/menu_screen.gd"
## Finding somebody to fight on another computer: a friend with a code, or anybody.

const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const EpicLine := preload("res://scripts/online/epic_line.gd")
const Online := preload("res://scripts/online/online.gd")
const PhotoHelper := preload("res://scripts/avatars/photo_helper.gd")
const PlayerInput := preload("res://scripts/input/player_input.gd")

enum Page { START, CODE, TYPE, LOOKING, MEET }
const MIDDLE := 440.0
const FEET := Vector2(124, 288)
const BOX := Vector2(44, 52)

var fighter := ""
var colour := 0
var problem := ""             # why the last try ended
var page := Page.START
var typed := ""
var ready_ticks := 0
var copied := 0


func _ready() -> void:
	list_middle = MIDDLE
	_start_page()


func _start_page() -> void:
	page = Page.START
	app.leave_online()
	back_label = "BACK"
	list_top = 96
	row_height = 54
	row_width = 340
	index = 0
	var wifi := "" if EpicLine.can_play() else "SAME WI-FI ONLY, FOR NOW"
	items = [
		{"label": "PLAY A FRIEND", "note": "GET A CODE FOR YOUR FRIEND" if wifi == "" else wifi, "go": _code_page},
		{"label": "TYPE A CODE", "note": "YOUR FRIEND HAS ONE", "go": _type_page},
		{"label": "QUICK MATCH", "note": "FIGHT ANYBODY WHO IS ONLINE" if wifi == "" else "NOT SET UP YET", "go": _quick_page, "off": wifi != ""},
	]


func _code_page() -> void:
	page = Page.CODE
	problem = ""
	back_label = "STOP"
	app.new_online(fighter, colour)
	app.online.make_code()
	list_top = 236
	row_height = 20
	row_width = 300
	index = 0
	items = [{"label": "COPY THE CODE", "go": _copy}]
	if OS.get_name() == "Windows" and PhotoHelper.check() == PhotoHelper.Setup.READY:
		items.append({"label": "SAME WI-FI BUT NOTHING HAPPENS?", "go": PhotoHelper.allow_phones})


func _copy() -> void:
	DisplayServer.clipboard_set(app.online.code)
	copied = 90


func _type_page() -> void:
	page = Page.TYPE
	problem = ""
	typed = ""
	back_label = "BACK"
	items = []


func _quick_page() -> void:
	if not EpicLine.can_play():
		return
	page = Page.LOOKING
	problem = ""
	back_label = "STOP"
	items = []
	app.new_online(fighter, colour)
	app.online.find_anybody()


func _look_for_code() -> void:
	page = Page.LOOKING
	back_label = "STOP"
	app.new_online(fighter, colour)
	app.online.enter_code(typed)


func go_back() -> void:
	if page == Page.START:
		app.start_select({"mode": "online", "fighters": [fighter, ""], "colours": [colour, (colour + 1) % 8]})
	else:
		problem = ""
		_start_page()


# --- Controls -----------------------------------------------------------------

func on_event(event: InputEvent) -> bool:
	if page != Page.TYPE or event is not InputEventKey or not event.pressed:
		return super(event)
	if event.keycode == KEY_BACKSPACE:
		typed = typed.left(-1)
		return true
	if event.keycode == KEY_V and event.is_command_or_control_pressed():
		for letter in DisplayServer.clipboard_get().to_upper().left(40):
			_type(letter)
		return true
	if event.keycode == KEY_ESCAPE:
		return false
	_type(char(event.unicode).to_upper() if event.unicode > 32 else "")
	return true


func _type(letter: String) -> void:
	if letter == "" or not letter in Online.LETTERS or typed.length() >= Online.CODE_LENGTH:
		return
	typed += letter
	Sound.play("move")
	if typed.length() == Online.CODE_LENGTH:
		Sound.play("choose")
		_look_for_code()


func on_action(action: String, player: int) -> void:
	if page == Page.TYPE and action in ["up", "down", "left", "right", "ok"]:
		_type_with_pad(action)
	else:
		super(action, player)
	if action == "back" and items.is_empty():
		Sound.play("back")
		go_back()


## With a controller: up and down change the letter, right takes it, left removes it.
var pad_letter := 0


func _type_with_pad(action: String) -> void:
	match action:
		"up", "down":
			pad_letter = posmod(pad_letter + (1 if action == "down" else -1), Online.LETTERS.length())
			Sound.play("move")
		"left":
			typed = typed.left(-1)
		"right", "ok":
			_type(Online.LETTERS[pad_letter])


func _choose(step := 1) -> void:
	if not items[index].get("off", false):
		super(step)


# --- Time -----------------------------------------------------------------------

func _physics_process(delta: float) -> void:
	super(delta)
	copied = maxi(0, copied - 1)
	var online: Online = app.online
	if online == null or page == Page.START:
		return
	if online.state == online.State.GONE:
		problem = online.problem
		Sound.play("back")
		_start_page()
	elif page != Page.MEET and online.state != online.State.FINDING:
		page = Page.MEET
		back_label = "LEAVE"
		items = []
		Sound.play("bell")
		DisplayServer.window_request_attention()
	elif page == Page.MEET and online.state == online.State.TOGETHER:
		ready_ticks += 1
		if ready_ticks > 100:
			app.open("stage", {"config": online.config_for()})


# --- Drawing ----------------------------------------------------------------------

func _draw() -> void:
	Ui.backdrop(self)
	Ui.center(self, "ONLINE", 30, Ui.GOLD, 16)
	_draw_fighter(FEET.x, fighter, colour, 1, AvatarStore.name_of(fighter) if fighter != "" else "YOU")
	match page:
		Page.START:
			_draw_cards()
		Page.CODE:
			_draw_code()
		Page.TYPE:
			_draw_typing()
		Page.LOOKING:
			Ui.center(self, "LOOKING FOR SOMEBODY" if typed == "" else "LOOKING FOR %s" % typed, 160, Ui.CREAM, 8, MIDDLE)
			_draw_dots(184)
			if typed == "" and app.online != null and app.online.seconds > 20:
				Ui.center(self, "NOBODY YET. LEAVE THIS OPEN,", 226, Ui.GREY, 8, MIDDLE)
				Ui.center(self, "OR PLAY A FRIEND WITH A CODE.", 242, Ui.GREY, 8, MIDDLE)
		Page.MEET:
			_draw_other()
	if problem != "":
		Ui.center(self, problem, 62, Ui.RED, 8)
	Ui.center(self, "ONLY YOUR AVATAR AND ITS NAME ARE SENT, NEVER YOUR PHOTO", 346, Ui.GREY)


func _draw_fighter(x: float, id: String, tint: int, facing: int, title: String) -> void:
	draw_rect(Rect2(x - 40, FEET.y - 4, 80, 8), Color(0, 0, 0, 0.35))
	var pose := "win_%d" % (clock / 14 % 2) if ready_ticks > 0 else idle_frame(int(x))
	AvatarStore.skin(id).draw(self, pose, Vector2(x, FEET.y), facing, Ui.COLOURS[tint], Color.WHITE, 1.7)
	Ui.center(self, title, FEET.y + 22, Ui.COLOURS[tint].lightened(0.25), 8, x)


func _draw_cards() -> void:
	for i in items.size():
		var card := _row(i).grow_individual(0, 0, 0, -8)
		var off: bool = items[i].get("off", false)
		var lit := i == index and not off
		draw_rect(card, Color("2b2a40") if lit else Ui.PANEL)
		draw_rect(card, Ui.GOLD if lit else Color("56536f"), false, 2.0)
		Ui.text(self, items[i]["label"], card.position + Vector2(16, 20), Ui.GREY if off else Ui.GOLD if lit else Ui.CREAM)
		Ui.text(self, items[i]["note"], card.position + Vector2(16, 36), Ui.GREY)


func _draw_boxes(letters: String, y: float) -> void:
	var wide := Online.CODE_LENGTH * (BOX.x + 10) - 10
	for i in Online.CODE_LENGTH:
		var place := Rect2(Vector2(MIDDLE - wide / 2 + i * (BOX.x + 10), y), BOX)
		draw_rect(place, Ui.PANEL)
		draw_rect(place, Ui.GOLD if i < letters.length() or i == typed.length() else Color("56536f"), false, 2.0)
		if i < letters.length():
			Ui.center(self, letters[i], y + 40, Ui.GOLD, 32, place.get_center().x + 1)


func _draw_dots(y: float) -> void:
	for i in 3:
		draw_rect(Rect2(MIDDLE - 17 + i * 14, y, 6, 6), Ui.GOLD if clock / 16 % 4 > i else Color("56536f"))


func _draw_code() -> void:
	if app.online == null:
		return
	Ui.center(self, "GIVE THIS CODE TO YOUR FRIEND", 106, Ui.CREAM, 8, MIDDLE)
	_draw_boxes(app.online.code, 120)
	Ui.center(self, "COPIED!" if copied > 0 else "WAITING FOR YOUR FRIEND", 194, Ui.GREEN if copied > 0 else Ui.GREY, 8, MIDDLE)
	_draw_dots(206)
	draw_items()
	if app.online.problem != "":
		Ui.center(self, app.online.problem, 300, Ui.RED, 8, MIDDLE)


func _draw_typing() -> void:
	Ui.center(self, "TYPE YOUR FRIEND'S CODE", 106, Ui.CREAM, 8, MIDDLE)
	_draw_boxes(typed, 120)
	if not PlayerInput.pads().is_empty():
		Ui.center(self, "CONTROLLER: UP / DOWN  %s" % Online.LETTERS[pad_letter], 200, Ui.GREY, 8, MIDDLE)


func _draw_other() -> void:
	var online: Online = app.online
	if online == null:
		return
	Ui.center(self, "VS", 200, Ui.GOLD, 48)
	if online.state == online.State.TOGETHER:
		_draw_fighter(640 - FEET.x, online.their_fighter, online.their_colour, -1, online.who() if online.their_name != "" else "OPPONENT")
	else:
		Ui.center(self, "HERE COMES" if online.their_name == "" else online.their_name, 190, Ui.CREAM, 8, 640 - FEET.x)
		draw_rect(Rect2(640 - FEET.x - 60, 200, 120, 8), Ui.PANEL)
		draw_rect(Rect2(640 - FEET.x - 60, 200, 120 * online.share, 8), Ui.GOLD)
