extends "res://scripts/screens/menu_screen.gd"
## Makes a new fighter from one photo: by phone through a code on the screen, or with
## the laptop's own camera. Then asks "Is this you?", where small things can be changed.

const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const PhotoHelper := preload("res://scripts/avatars/photo_helper.gd")
const COUNTDOWN := 8
const SHOWS := ["idle", "idle", "heavy_1", "kick_2", "win"]

enum Page { CHOOSE, SETUP, STARTING, CODE, CAMERA, CHECK, MAKING, PROBLEM }

var page := Page.CHOOSE
var helper: PhotoHelper
var run := 0               # goes up when starting again, so old answers are ignored
var camera := false
var links: Array = []
var codes: Array = []
var link := 0
var state := {}
var problem := ""
var picture: ImageTexture
var counting := 0          # ticks left before the camera takes the photo
var checking := false
var camera_note := ""
var skin: FighterSkin
var shown := 0             # the version of the preview on the screen
var changing := false
var typed := ""
var typing := false


func _ready() -> void:
	row_width = 300
	row_height = 22
	_choose_page()


func _exit_tree() -> void:
	run += 1


func _choose_page() -> void:
	_stop()
	page = Page.CHOOSE
	index = 0
	list_middle = 320
	list_top = 190
	row_height = 22
	items = [
		{"label": "USE A PHONE", "go": _start.bind(false)},
		{"label": "USE THIS LAPTOP'S CAMERA", "go": _start.bind(true)},
		{"label": "BACK", "go": go_back},
	]


func _stop() -> void:
	run += 1
	counting = 0
	checking = false
	changing = false
	typing = false
	shown = 0
	picture = null
	state = {}
	if helper != null:
		helper.queue_free()
		helper = null


func go_back() -> void:
	if page == Page.CHOOSE:
		app.pop()
	else:
		_choose_page()


# --- Working with the helper --------------------------------------------------

func _start(use_camera: bool) -> void:
	_stop()
	camera = use_camera
	items = []
	if PhotoHelper.check() != PhotoHelper.Setup.READY:
		page = Page.SETUP
		return
	page = Page.STARTING
	var mine := run
	helper = PhotoHelper.new()
	add_child(helper)
	var started: bool = await helper.start(use_camera)
	if mine != run:
		return
	if not started:
		_fail("THE PHOTO HELPER DID NOT START.\nRUN setup_avatars.bat AGAIN.")
		return
	var reply: Dictionary = await helper.ask("start?source=" + ("webcam" if camera else "phone"), {})
	if mine != run:
		return
	if reply["status"] != 200:
		_fail("THE PHOTO HELPER DID NOT ANSWER.")
		return
	links = reply["data"]["links"]
	codes = reply["data"]["codes"]
	link = 0
	typed = ""
	camera_note = ""
	page = Page.CAMERA if camera else Page.CODE
	if camera:
		_watch_camera(mine)
	_watch_state(mine)


## Asks how things are going, a few times a second.
func _watch_state(mine: int) -> void:
	var misses := 0
	while mine == run:
		var reply: Dictionary = await helper.ask("state")
		if mine != run:
			return
		if reply["status"] != 200:
			misses += 1
			if misses > 5:
				_fail("THE PHOTO HELPER STOPPED.")
				return
		else:
			misses = 0
			state = reply["data"]
			if state["stage"] == "ready":
				_save()
				return
			if state["stage"] == "failed":
				_fail("THAT DID NOT WORK.\nTRY AGAIN WITH A NEW PHOTO.")
				return
			if state["stage"] == "making":
				page = Page.MAKING
			elif state["version"] > shown:
				_show_preview()
			if state.get("camera_error", "") != "" and page == Page.CAMERA:
				_fail(state["camera_error"].to_upper())
				return
		await get_tree().create_timer(0.25).timeout


func _watch_camera(mine: int) -> void:
	while mine == run and page == Page.CAMERA:
		var reply: Dictionary = await helper.ask("webcam.jpg")
		if mine != run:
			return
		if reply["status"] == 200:
			var image := Image.new()
			if image.load_jpg_from_buffer(reply["bytes"]) == OK:
				if picture == null or picture.get_size() != Vector2(image.get_size()):
					picture = ImageTexture.create_from_image(image)
				else:
					picture.update(image)
		await get_tree().create_timer(0.05).timeout


func _take_photo() -> void:
	var mine := run
	checking = true
	Sound.play("bell")
	var reply: Dictionary = await helper.ask("shoot", {}, 60.0)
	if mine != run:
		return
	checking = false
	if not reply["data"].get("ok", false):
		camera_note = str(reply["data"].get("message", "NO PICTURE YET. TRY AGAIN.")).to_upper()
		Sound.play("back")


## Shows the newest preview: after a photo, and after every change.
func _show_preview() -> void:
	var fresh := FighterSkin.new()
	if not fresh.open(state["folder"]):
		return                # just being replaced by a newer one
	skin = fresh
	shown = state["version"]
	if page == Page.CHECK:
		return
	page = Page.CHECK
	clock = 0
	picture = null
	Sound.play("ko")
	index = 0
	list_middle = 470
	list_top = 170
	row_height = 18
	if typed == "":
		typed = state["name"]
	typing = typed == ""
	items = [
		{"label": "YES, SAVE", "go": _finish},
		{"label": "NAME", "value": func() -> String: return typed + ("_" if typing and clock / 20 % 2 == 0 else ""), "go": func() -> void: typing = true},
		{"label": "GLASSES", "value": _choice.bind("glasses"), "change": _change.bind("glasses")},
		{"label": "BEARD", "value": _choice.bind("beard"), "change": _change.bind("beard")},
		{"label": "SKIN TONE", "value": _choice.bind("skin"), "change": _change.bind("skin")},
		{"label": "TOP", "value": _choice.bind("top"), "change": _change.bind("top")},
		{"label": "TROUSERS", "value": _choice.bind("bottom"), "change": _change.bind("bottom")},
		{"label": "NEW PHOTO", "go": _start.bind(camera)},
	]


func _choice(what: String) -> String:
	var value: Variant = state.get("choices", {}).get(what, "")
	return str(int(value)) if value is float else str(value)


func _change(step: int, what: String) -> void:
	if changing:
		return
	changing = true
	var mine := run
	var reply: Dictionary = await helper.ask("change?what=%s&step=%d" % [what, step], {}, 30.0)
	if mine != run:
		return
	changing = false
	if reply["status"] == 200 and page == Page.CHECK:
		state = reply["data"]
		_show_preview()


func _finish() -> void:
	if changing:
		return
	page = Page.MAKING
	items = []
	await helper.ask("finish", {"name": typed.strip_edges()})


func _save() -> void:
	var id := AvatarStore.add(state["folder"], typed.strip_edges())
	if id == "":
		_fail("THE FIGHTER COULD NOT BE SAVED.")
		return
	_stop()
	app.use_fighter(id)
	app.open("fighters", {"start_with": id})


func _fail(words: String) -> void:
	_stop()
	problem = words
	page = Page.PROBLEM
	index = 0
	list_middle = 320
	list_top = 230
	row_height = 22
	items = [{"label": "TRY AGAIN", "go": _start.bind(camera)}, {"label": "BACK", "go": _choose_page}]


# --- Controls -----------------------------------------------------------------

func on_event(event: InputEvent) -> bool:
	if not typing:
		return super(event)
	if event is InputEventKey and event.pressed:
		match event.keycode:
			KEY_ENTER, KEY_KP_ENTER, KEY_ESCAPE:
				typing = false
				Sound.play("choose")
			KEY_BACKSPACE:
				typed = typed.left(-1)
			_:
				if event.unicode >= 32:
					typed = AvatarStore.clean_name(typed + char(event.unicode))
	elif event is InputEventJoypadButton and event.pressed:
		typing = false
	return true


func on_action(action: String, player: int) -> void:
	if action == "back":
		Sound.play("back")
		go_back()
	elif page == Page.CODE and action in ["left", "right"]:
		link = posmod(link + (1 if action == "right" else -1), links.size())
		Sound.play("move")
	elif page == Page.CAMERA and action in ["ok", "start"] and not checking and counting == 0 and picture != null:
		counting = COUNTDOWN * 60
		camera_note = ""
	elif page == Page.CHECK and changing:
		pass
	elif page == Page.SETUP and action in ["ok", "start"]:
		_start(camera)
	else:
		super(action, player)


func _physics_process(delta: float) -> void:
	super(delta)
	if counting > 0:
		counting -= 1
		if counting == 0:
			_take_photo()
		elif counting % 60 == 0:
			Sound.play("move")


# --- Drawing ------------------------------------------------------------------

func _draw() -> void:
	Ui.backdrop(self)
	Ui.center(self, "IS THIS YOU?" if page == Page.CHECK else "NEW FIGHTER", 46, Ui.GOLD, 24)
	match page:
		Page.CHOOSE:
			_lines(["ONE PHOTO BECOMES A PIXEL FIGHTER,", "IN THE CLOTHES YOU ARE WEARING NOW.", "",
				"THE PHOTO STAYS ON THIS LAPTOP AND IS NEVER SAVED.", "ASK FIRST IF IT IS A PHOTO OF SOMEONE ELSE."], 90)
		Page.SETUP:
			_draw_setup()
		Page.STARTING:
			Ui.center(self, "STARTING" + ".".repeat(clock / 20 % 4), 180, Ui.CREAM)
			if clock > 300:
				Ui.center(self, "THE FIRST TIME CAN TAKE A LITTLE LONGER", 204, Ui.GREY)
		Page.CODE:
			_draw_code()
		Page.CAMERA:
			_draw_camera()
		Page.MAKING:
			_draw_making()
		Page.CHECK:
			_draw_check()
		Page.PROBLEM:
			_lines(problem.split("\n"), 130)
	draw_items()
	if page != Page.CHECK:
		Ui.center(self, "ESC: BACK", 346, Ui.GREY)


func _lines(words: Array, y: float, middle := 320.0, color := Ui.CREAM) -> void:
	for i in words.size():
		Ui.center(self, words[i], y + i * 15, color, 8, middle)


func _draw_setup() -> void:
	if PhotoHelper.check() == PhotoHelper.Setup.NO_PROJECT:
		_lines(["MAKING FIGHTERS ONLY WORKS", "FROM THE PROJECT FOLDER FOR NOW."], 160)
		return
	_lines(["THE AVATAR MAKER IS NOT INSTALLED YET.", "", "OPEN THE PROJECT FOLDER AND DOUBLE-CLICK"], 120)
	Ui.center(self, "setup_avatars.bat", 190, Ui.GOLD, 16)
	_lines(["IT DOWNLOADS ABOUT 250 MB, ONCE.", "", "THEN PRESS ENTER HERE."], 224)


func _draw_code() -> void:
	var code: Array = codes[link]
	var dot := floorf(196.0 / (code.size() + 8))
	var size := dot * (code.size() + 8)
	var corner := Vector2(150 - size / 2, 176 - size / 2).round()
	draw_rect(Rect2(corner, Vector2(size, size)), Color.WHITE)
	for y in code.size():
		var row: String = code[y]
		for x in row.length():
			if row[x] == "1":
				draw_rect(Rect2(corner + Vector2(x + 4, y + 4) * dot, Vector2(dot, dot)), Color.BLACK)
	var phone: bool = state.get("phone", false)
	var steps := [["1. SAME WI-FI AS THIS LAPTOP", false], ["2. SCAN WITH THE PHONE'S CAMERA", phone], ["3. TAKE ONE PHOTO, FACING YOU", false]]
	for i in steps.size():
		Ui.text(self, steps[i][0], Vector2(290, 104 + i * 24), Ui.GREEN if steps[i][1] else Ui.CREAM)
	var note := "CARRY ON WITH THE PHONE" if phone else "WAITING FOR THE PHONE"
	if state.get("stage", "") == "checking":
		note = "DRAWING YOU"
	elif state.get("problem", "") != "":
		note = "THE PHONE SAYS WHAT TO FIX"
	Ui.text(self, note + ".".repeat(clock / 20 % 4), Vector2(290, 194), Ui.GOLD)
	Ui.text(self, "PAGE DOES NOT OPEN? ALLOW PYTHON IN", Vector2(290, 236), Ui.GREY)
	Ui.text(self, "THE WINDOWS FIREWALL MESSAGE.", Vector2(290, 250), Ui.GREY)
	if links.size() > 1:
		Ui.text(self, "LEFT / RIGHT: TRY ADDRESS %d OF %d" % [link + 1, links.size()], Vector2(290, 268), Ui.GREY)
	Ui.center(self, str(links[link]).trim_prefix("http://"), 306, Ui.CREAM)


func _draw_camera() -> void:
	var view := Rect2(40, 66, 180, 240)
	draw_rect(view.grow(2), Ui.CREAM, false, 2.0)
	if picture != null:
		var size := picture.get_size() * (view.size.y / picture.get_size().y)
		draw_texture_rect(picture, Rect2(view.get_center() - size / 2, size), false)
		_draw_guide(view)
	else:
		draw_rect(view, Ui.PANEL)
		Ui.center(self, "OPENING CAMERA", 190, Ui.GREY, 8, 130)
	Ui.text(self, "FACE THE CAMERA", Vector2(250, 92), Ui.GOLD)
	Ui.text(self, "ARMS A LITTLE AWAY FROM YOUR BODY", Vector2(250, 110))
	Ui.text(self, "STEP BACK UNTIL YOU FIT THE OUTLINE,", Vector2(250, 134), Ui.GREY)
	Ui.text(self, "FROM HAIR TO SHOES.", Vector2(250, 148), Ui.GREY)
	if counting > 0:
		Ui.center(self, str(ceili(counting / 60.0)), 230, Ui.GOLD, 48, 430)
	elif checking:
		Ui.center(self, "DRAWING YOU" + ".".repeat(clock / 20 % 4), 214, Ui.CREAM, 8, 430)
	else:
		if camera_note != "":
			draw_multiline_string(Ui.FONT, Vector2(250, 178), camera_note, HORIZONTAL_ALIGNMENT_LEFT, 370, 8, 5, Ui.RED)
		if picture != null:
			Ui.text(self, "ENTER: START THE %d SECOND TIMER" % COUNTDOWN, Vector2(250, 246), Ui.CREAM)


## A simple outline to stand in.
func _draw_guide(view: Rect2) -> void:
	var soft := Color(1, 1, 1, 0.55)
	var x := view.get_center().x
	var y := view.position.y
	draw_arc(Vector2(x, y + 30), 13, 0, TAU, 24, soft, 1.0)
	var half := PackedVector2Array([Vector2(5, 44), Vector2(24, 52), Vector2(36, 118), Vector2(28, 122), Vector2(19, 78),
		Vector2(19, 128), Vector2(20, 224), Vector2(6, 224), Vector2(1, 136)])
	for side in [-1, 1]:
		var points := PackedVector2Array()
		for p in half:
			points.append(Vector2(x + p.x * side, y + p.y))
		draw_polyline(points, soft, 1.0)


func _draw_making() -> void:
	var share: float = state.get("share", 0.0)
	Ui.center(self, "MAKING YOUR FIGHTER", 150, Ui.CREAM)
	draw_rect(Rect2(170, 168, 300, 20), Ui.CREAM, false, 2.0)
	draw_rect(Rect2(174, 172, roundf(292 * clampf(share, 0, 1)), 12), Ui.GOLD)
	Ui.center(self, "DRAWING %d OF 72 STANCES" % roundi(clampf(share, 0, 1) * 72), 214, Ui.GREY)


func _draw_check() -> void:
	draw_rect(Rect2(0, 292, 310, 68), Color("2c2839"))
	draw_rect(Rect2(0, 292, 310, 2), Color("6d6480"))
	draw_rect(Rect2(112, 292, 100, 5), Color(0, 0, 0, 0.35))
	var pose: String = SHOWS[clock / 60 % SHOWS.size()]
	if pose == "idle" or clock % 60 < 8:
		pose = idle_frame()
	elif pose == "win":
		pose = "win_%d" % (clock / 14 % 2)
	var light := Color(0.75, 0.75, 0.8) if changing else Color.WHITE
	skin.draw(self, pose, Vector2(150, 295), 1, Ui.COLOURS[0], light, 2.0)
	if skin.portrait != null:
		draw_rect(Rect2(420, 60, 100, 100), Ui.COLOURS[1].darkened(0.55))
		draw_texture_rect(skin.portrait, Rect2(422, 62, 96, 96), false, light)
	draw_rect(Rect2(420, 60, 100, 100), Ui.CREAM, false, 2.0)
	var guessed: Array = state.get("guessed", [])
	if typing:
		Ui.center(self, "TYPE A NAME, THEN PRESS ENTER", 338, Ui.GOLD, 8, 470)
	elif changing:
		Ui.center(self, "DRAWING" + ".".repeat(clock / 10 % 4), 338, Ui.GOLD, 8, 470)
	elif guessed.size() > 0:
		Ui.center(self, "NOT IN THE PHOTO: " + ", ".join(guessed), 338, Ui.GREY, 8, 470)
	else:
		Ui.center(self, "LEFT / RIGHT: CHANGE", 338, Ui.GREY, 8, 470)
