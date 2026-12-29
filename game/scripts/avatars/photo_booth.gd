extends "res://scripts/screens/menu_screen.gd"
## Makes a fighter from one photo: asks if it is for a man or a woman, then takes the photo
## with the laptop's camera, a phone or a photo file. Then asks "Is this you?", where small
## things can be changed. It is half a screen wide, so that two players can each use one at
## the same time.

signal finished(id: String)     # the new avatar
signal closed                   # the player went back

const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const PhotoHelper := preload("res://scripts/avatars/photo_helper.gd")
const COUNTDOWN := 8
const MIDDLE := 160.0
const SHOWS := ["idle", "idle", "win", "block_high"]     # nothing wide: the list is next to it
const Lang := preload("res://scripts/app/lang.gd")
const WAYS := {"webcam": "LAPTOP CAMERA", "phone": "PHONE", "file": "PHOTO FROM THIS PC"}

const SEXES := ["male", "female"]
const PICTURES := {"male": preload("res://art/who/male.png"), "female": preload("res://art/who/female.png")}

enum Page { WHO, SOURCE, SETUP, STARTING, ALLOW, CODE, HELP, CAMERA, FILE, LOOKING, CHECK, MAKING, PROBLEM }

var slot := 0
var helper: PhotoHelper
var other: Callable        # returns the other player's booth, or null
var ask_to_save := true    # false in the gallery, where everything is saved
var default_name := "FIGHTER"

var page := Page.WHO
var sex := "male"
var run := 0               # goes up when starting again, so old answers are ignored
var source := "webcam"
var links: Array = []
var codes: Array = []
var link := 0
var state := {}
var problem := ""
var note := ""             # what was wrong with the last photo
var picture: ImageTexture
var counting := 0          # ticks left before the camera takes the photo
var skin: FighterSkin
var shown := 0             # the version of the preview on the screen
var changing := false
var saving := true
var typed := ""
var typing := false


func _ready() -> void:
	back_place.position = Vector2(8, 40)
	who_page()


func _exit_tree() -> void:
	run += 1


## The first question: the face, hair and build are drawn differently.
func who_page() -> void:
	_reset()
	page = Page.WHO
	if PhotoHelper.check() == PhotoHelper.Setup.READY:
		helper.ensure()              # gets going while the player is choosing
	_list(0)
	for choice: String in SEXES:
		items.append({"label": choice.to_upper(), "go": func() -> void:
			sex = choice
			source_page()})
	index = SEXES.find(sex)


func source_page() -> void:
	_reset()
	page = Page.SOURCE
	_list(196, 24, 230)
	for way: String in WAYS:
		if way != "file" or DisplayServer.has_feature(DisplayServer.FEATURE_NATIVE_DIALOG_FILE):
			items.append({"label": WAYS[way], "go": _start.bind(way)})


func _list(top: float, height := 20.0, width := 270.0, middle := MIDDLE) -> void:
	index = 0
	items = []
	list_top = top
	row_height = height
	row_width = width
	list_middle = middle


## Stops whatever this booth was doing.
func _reset(forget := true) -> void:
	run += 1
	if uses_camera():
		_camera_off()
	if forget and helper.port > 0:
		helper.ask("drop?slot=%d" % slot, {})
	counting = 0
	changing = false
	typing = false
	shown = 0
	note = ""
	picture = null
	state = {}


func uses_camera() -> bool:
	return source == "webcam" and page in [Page.STARTING, Page.CAMERA, Page.LOOKING]


## Turns the laptop's camera off, unless the other player still needs it.
func _camera_off() -> void:
	if helper.port > 0 and (_other() == null or not _other().uses_camera()):
		helper.ask("webcam_off", {})


func _other() -> Node:
	return other.call() if other.is_valid() else null


func go_back() -> void:
	match page:
		Page.WHO:
			_reset()
			closed.emit()
		Page.SOURCE:
			who_page()
		Page.HELP:
			_code_page()
		_:
			source_page()


# --- Working with the helper --------------------------------------------------

func _start(way: String, sure := false) -> void:
	_reset(false)
	source = way
	items = []
	clock = 0
	if PhotoHelper.check() != PhotoHelper.Setup.READY:
		page = Page.SETUP
		_list(270)
		items = [{"label": "TRY AGAIN", "go": _start.bind(way)}]
		return
	var mine := run
	page = Page.STARTING
	if way == "file":
		page = Page.FILE
		var heading := "Choose a photo of player %d" % (slot + 1) if ask_to_save else "Choose a photo"
		if DisplayServer.file_dialog_show(heading, "", "", false, DisplayServer.FILE_DIALOG_MODE_OPEN_FILE,
				["*.jpg,*.jpeg,*.png,*.webp,*.bmp;Photos"], _file_chosen.bind(mine)) != OK:
			_fail("THE WINDOW TO CHOOSE A PHOTO DID NOT OPEN.")
		return
	if not await _helper_ready(mine):
		return
	if way == "phone" and not sure:
		var reply: Dictionary = await helper.ask("allowed")
		if mine != run:
			return
		if not reply["data"].get("allowed", true):
			_allow_page(mine)
			return
	if not await _begin(mine):
		return
	if way == "webcam":
		page = Page.CAMERA
		_watch_camera(mine)
	else:
		_code_page()
	_watch_state(mine)


func _helper_ready(mine: int) -> bool:
	var ready_now: bool = await helper.ensure()
	if mine != run:
		return false
	if not ready_now:
		_fail("THE PHOTO HELPER DID NOT START. RUN setup_avatars.bat AGAIN.")
	return ready_now


func _begin(mine: int) -> bool:
	var reply: Dictionary = await helper.ask("start?slot=%d&source=%s&sex=%s" % [slot, source, sex], {})
	if mine != run:
		return false
	if reply["status"] != 200:
		_fail("THE PHOTO HELPER DID NOT ANSWER.")
		return false
	links = reply["data"]["links"]
	codes = reply["data"]["codes"]
	link = 0
	return true


func _file_chosen(good: bool, paths: PackedStringArray, _filter: int, mine: int) -> void:
	if mine != run:
		return
	if not good or paths.is_empty():
		source_page()
		return
	page = Page.LOOKING
	if not await _helper_ready(mine) or not await _begin(mine):
		return
	_watch_state(mine)
	_look("file", {"path": paths[0]})


## Phones can only get in after Windows has been told, once.
func _allow_page(mine: int) -> void:
	page = Page.ALLOW
	_list(196, 24)
	items = [
		{"label": "ALLOW PHONES", "go": PhotoHelper.allow_phones},
		{"label": "TRY WITHOUT IT", "go": _start.bind("phone", true)},
	]
	while mine == run and page == Page.ALLOW:
		await get_tree().create_timer(1.0).timeout
		if mine != run or page != Page.ALLOW:
			return
		var reply: Dictionary = await helper.ask("allowed")
		if mine == run and page == Page.ALLOW and reply["data"].get("allowed", false):
			Sound.play("ko")
			_start("phone", true)


func _code_page() -> void:
	page = Page.CODE
	_list(303, 18, 220)
	items = [{"label": "PAGE DOESN'T OPEN?", "go": _help_page}]


func _help_page() -> void:
	page = Page.HELP
	_list(216)
	items = [{"label": "ALLOW PHONES IN WINDOWS", "go": PhotoHelper.allow_phones}]
	if links.size() > 1:
		items.append({"label": "TRY ANOTHER CODE", "go": func() -> void:
			link = (link + 1) % links.size()
			_code_page()})
	items.append({"label": "USE THE LAPTOP CAMERA", "go": _start.bind("webcam")})
	items.append({"label": "BACK TO THE CODE", "go": _code_page})


## Asks how things are going, a few times a second.
func _watch_state(mine: int) -> void:
	var misses := 0
	while mine == run:
		var reply: Dictionary = await helper.ask("state?slot=%d" % slot)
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
				_store()
				return
			if state["stage"] == "failed":
				_fail("THAT DID NOT WORK. TRY AGAIN WITH A NEW PHOTO.")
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
		var reply: Dictionary = await helper.ask("webcam.jpg?slot=%d" % slot)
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


## Starts the timer. When both players stand ready, one press starts both timers.
func start_timer(for_both := true) -> void:
	if page != Page.CAMERA or picture == null or counting > 0:
		return
	counting = COUNTDOWN * 60
	note = ""
	if for_both and _other() != null:
		_other().start_timer(false)


## Sends the photo to be looked at.
func _look(path: String, body := {}) -> void:
	var mine := run
	page = Page.LOOKING
	var reply: Dictionary = await helper.ask("%s?slot=%d" % [path, slot], body, 90.0)
	if mine != run or reply["data"].get("ok", false):
		return
	Sound.play("back")
	note = str(reply["data"].get("message", "That didn't work.")).to_upper()
	if path == "shoot":
		page = Page.CAMERA
		_watch_camera(mine)
	else:
		_fail(note)


## Shows the newest preview: after a photo, and after every change.
func _show_preview() -> void:
	var fresh := FighterSkin.new()
	if not fresh.open(state["folder"]):
		return                # just being replaced by a newer one
	skin = fresh
	shown = state["version"]
	sex = str(state["choices"]["sex"]).to_lower()
	if page == Page.CHECK:
		_check_list()
		return
	page = Page.CHECK
	if source == "webcam":
		_camera_off()
	clock = 0
	picture = null
	Sound.play("ko")
	if typed == "":
		typed = state["name"]
	_list(0)
	_check_list()


## Everything that can be changed. Stays on the same line when the list changes.
func _check_list() -> void:
	var line: String = items[index]["label"] if index < items.size() else ""
	_list(92, 14, 192, 218)
	if ask_to_save:
		items = [
			{"label": "SAVE AND PLAY", "go": _finish.bind(true)},
			{"label": "PLAY, DON'T SAVE", "go": _finish.bind(false)},
		]
	else:
		items = [{"label": "SAVE", "go": _finish.bind(true)}]
	items.append_array([
		{"label": "NAME", "value": _name_text, "go": func() -> void: typing = true},
	])
	for row: Array in [["I AM", "sex"], ["HAIR", "hair"], ["HAT", "hat"], ["GLASSES", "glasses"], ["BEARD", "beard"], ["SKIN TONE", "skin"], ["SHIRT", "length"], ["COLOUR", "top"],
			["LEGS", "legs"], ["COLOUR ", "bottom"], ["FEET", "feet"]]:
		if state["choices"].has(row[1]):
			items.append({"label": row[0], "value": _choice.bind(row[1]), "change": _change.bind(row[1])})
	items.append({"label": "NEW PHOTO", "go": _start.bind(source)})
	for i in items.size():
		if items[i]["label"] == line:
			index = i


func _name_text() -> String:
	if typing:
		return typed + ("_" if clock / 20 % 2 == 0 else " ")
	return typed if typed != "" else default_name


func _choice(what: String) -> String:
	var value: Variant = state.get("choices", {}).get(what, "")
	return str(int(value)) if value is float else str(value)


func _change(step: int, what: String) -> void:
	if changing:
		return
	changing = true
	var mine := run
	var reply: Dictionary = await helper.ask("change?slot=%d&what=%s&step=%d" % [slot, what, step], {}, 30.0)
	if mine != run:
		return
	changing = false
	if reply["status"] == 200 and page == Page.CHECK:
		state = reply["data"]
		_show_preview()


func _finish(save: bool) -> void:
	if changing:
		return
	saving = save
	page = Page.MAKING
	items = []
	await helper.ask("finish?slot=%d" % slot, {"name": typed.strip_edges()})


func _store() -> void:
	var words := typed.strip_edges()
	var id := AvatarStore.add(state["folder"], words if words != "" else default_name, saving)
	if id == "":
		_fail("THE AVATAR COULD NOT BE SAVED.")
		return
	run += 1
	finished.emit(id)


func _fail(words: String) -> void:
	_reset()
	problem = words
	page = Page.PROBLEM
	_list(230, 22)
	items = [{"label": "TRY AGAIN", "go": _start.bind(source)}, {"label": "ANOTHER WAY", "go": source_page}]


# --- Controls -----------------------------------------------------------------

func on_event(event: InputEvent) -> bool:
	if page == Page.CAMERA and event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		start_timer()
		return true
	if typing and event is InputEventMouseButton and event.pressed:
		typing = false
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
	if action == "start":
		action = "ok"
	if action == "back":
		Sound.play("back")
		if typing:
			typing = false
		else:
			go_back()
	elif page == Page.CAMERA:
		if action == "ok":
			start_timer()
	elif page == Page.WHO and action in ["left", "right"]:
		super("up" if action == "left" else "down", player)
	elif page != Page.CHECK or not changing:
		super(action, player)


func _physics_process(delta: float) -> void:
	super(delta)
	if counting > 0:
		counting -= 1
		if counting == 0:
			Sound.play("bell")
			_look("shoot")
		elif counting % 60 == 0:
			Sound.play("move")


# --- Drawing ------------------------------------------------------------------

func _dots(speed := 20) -> String:
	return ".".repeat(clock / speed % 4)


func _draw() -> void:
	match page:
		Page.WHO:
			_draw_who()
			return
		Page.SOURCE:
			Ui.center(self, "TAKE MY PHOTO", 92, Ui.GOLD, 16, MIDDLE)
			_lines(["ONE PHOTO, WHOLE BODY, FACING YOU.", "YOU GET THE CLOTHES YOU WEAR NOW.", "", "THE PHOTO ITSELF IS NEVER KEPT."], 118)
		Page.SETUP:
			_draw_setup()
		Page.STARTING:
			Ui.center(self, "STARTING" + _dots(), 180, Ui.CREAM, 8, MIDDLE)
			if clock > 300:
				_lines(["THE FIRST TIME CAN TAKE", "A LITTLE LONGER"], 204, Ui.GREY)
		Page.ALLOW:
			Ui.center(self, "ALLOW PHONES", 92, Ui.GOLD, 16, MIDDLE)
			_lines(["WINDOWS KEEPS PHONES OUT UNTIL YOU", "ALLOW THEM. THIS IS NEEDED ONCE.", "", "PRESS THE BUTTON, THEN CLICK YES", "WHEN WINDOWS ASKS."], 114)
		Page.CODE:
			_draw_code()
		Page.HELP:
			Ui.center(self, "PAGE DOESN'T OPEN?", 84, Ui.GOLD, 16, MIDDLE)
			_lines(["1. IS THE PHONE ON THE SAME WI-FI", "AS THIS LAPTOP, NOT MOBILE DATA?", "", "2. ALLOW PHONES IN WINDOWS BELOW.", "", "3. SOME WI-FI KEEPS DEVICES APART.",
				"TURN ON MOBILE HOTSPOT IN WINDOWS", "AND PUT THE PHONE ON THAT."], 104)
		Page.CAMERA:
			_draw_camera()
		Page.FILE:
			_lines(["CHOOSE A PHOTO IN THE", "WINDOW THAT OPENED"], 170)
		Page.LOOKING:
			Ui.center(self, "DRAWING YOU" + _dots(), 180, Ui.GOLD, 16, MIDDLE)
		Page.MAKING:
			_draw_making()
		Page.CHECK:
			_draw_check()
		Page.PROBLEM:
			_draw_wrapped(problem, 140)
	draw_items()


func _row(i: int) -> Rect2:
	if page == Page.WHO:
		return Rect2(24 + i * 140, 116, 132, 146)
	return super(i)


func _draw_who() -> void:
	Ui.center(self, "MALE OR FEMALE?", 92, Ui.GOLD, 16, MIDDLE)
	for i in items.size():
		var card := _row(i)
		var lit := i == index
		draw_rect(card, Color("2b2a40") if lit else Ui.PANEL)
		draw_texture_rect_region(PICTURES[SEXES[i]], Rect2(card.position + Vector2(18, 16), Vector2(96, 96)), Rect2(0, 0, 192, 192))
		draw_rect(card, Ui.GOLD if lit else Color("56536f"), false, 2.0)
		Ui.center(self, items[i]["label"], card.position.y + 132, Ui.GOLD if lit else Ui.CREAM, 8, card.get_center().x)
	_lines(["THE PERSON IN THE PHOTO"], 288, Ui.GREY)


func _lines(words: Array, y: float, color := Ui.CREAM) -> void:
	for i in words.size():
		Ui.center(self, words[i], y + i * 13, color, 8, MIDDLE)


func _draw_wrapped(words: String, y: float, color := Ui.CREAM) -> void:
	var lines := [""]
	for word in Lang.t(words).split(" ", false):
		if lines[-1] != "" and Ui.width(lines[-1] + word) > 280:
			lines.append("")
		lines[-1] += word + " "
	_lines(lines.map(func(line: String) -> String: return line.strip_edges()), y, color)


func _draw_setup() -> void:
	if PhotoHelper.check() == PhotoHelper.Setup.NO_PROJECT:
		_lines(["THE FOLDER avatar_maker IS MISSING.", "UNZIP THE WHOLE GAME AGAIN."], 160)
		return
	_lines(["THE AVATAR MAKER IS NOT", "INSTALLED YET. OPEN THE PROJECT", "FOLDER AND DOUBLE-CLICK"], 130)
	Ui.center(self, "setup_avatars.bat", 196, Ui.GOLD, 16, MIDDLE)
	_lines(["IT DOWNLOADS ABOUT 290 MB, ONCE."], 226)


func _draw_code() -> void:
	var code: Array = codes[link]
	var dot := floorf(190.0 / (code.size() + 8))
	var size := dot * (code.size() + 8)
	var corner := Vector2(MIDDLE - size / 2, 62).round()
	draw_rect(Rect2(corner, Vector2(size, size)), Color.WHITE)
	for y in code.size():
		var row: String = code[y]
		for x in row.length():
			if row[x] == "1":
				draw_rect(Rect2(corner + Vector2(x + 4, y + 4) * dot, Vector2(dot, dot)), Color.BLACK)
	var phone: bool = state.get("phone", false)
	var words := "CARRY ON WITH THE PHONE" if phone else "SCAN ME WITH A PHONE"
	if state.get("stage", "") == "checking":
		words = "DRAWING YOU"
	elif state.get("problem", "") != "":
		words = "THE PHONE SAYS WHAT TO FIX"
	Ui.center(self, words + _dots(), 264, Ui.GREEN if phone else Ui.GOLD, 8, MIDDLE)
	Ui.center(self, "SAME WI-FI AS THIS LAPTOP", 278, Ui.GREY, 8, MIDDLE)
	Ui.center(self, str(links[link]).trim_prefix("http://"), 294, Ui.CREAM, 8, MIDDLE)


func _draw_camera() -> void:
	var view := Rect2(MIDDLE - 90, 60, 180, 240)
	var good: bool = state.get("good", false)
	var hint: String = state.get("hint", "")
	if picture != null:
		var size := picture.get_size() * (view.size.y / picture.get_size().y)
		if size.x > view.size.x:
			size *= view.size.x / size.x
		draw_rect(view, Color.BLACK)
		draw_texture_rect(picture, Rect2(view.get_center() - size / 2, size), false)
		if size.x < size.y:
			_draw_guide(view, Color(Ui.GREEN, 0.75) if good else Color(1, 1, 1, 0.35))
	else:
		draw_rect(view, Ui.PANEL)
		Ui.center(self, "OPENING CAMERA" + _dots(), 180, Ui.GREY, 8, MIDDLE)
	draw_rect(view.grow(1), Ui.GREEN if good else Ui.GOLD if counting > 0 else Ui.CREAM, false, 2.0)
	if picture != null and hint != "" and note == "":
		draw_rect(Rect2(MIDDLE - Ui.width(hint) / 2 - 6, view.end.y - 18, Ui.width(hint) + 12, 16), Color(0, 0, 0, 0.8))
		Ui.center(self, hint, view.end.y - 6, Ui.GREEN if good else Ui.GOLD, 8, MIDDLE)
	if counting > 0:
		Ui.center(self, str(ceili(counting / 60.0)), 200, Ui.GOLD, 48, MIDDLE)
	elif note != "":
		draw_rect(Rect2(8, 230, 304, 66), Color(0, 0, 0, 0.8))
		_draw_wrapped(note, 246, Ui.RED)
	if counting > 0 or picture == null:
		Ui.center(self, "STAND ANYWHERE, HEAD TO SHOES", 316, Ui.CREAM, 8, MIDDLE)
	else:
		Ui.center(self, "CLICK OR PRESS OK: %d SECOND TIMER" % COUNTDOWN, 316, Ui.GOLD, 8, MIDDLE)


## An outline to show the idea. The picture follows the player, so nobody has to fit it.
func _draw_guide(view: Rect2, soft: Color) -> void:
	var x := view.get_center().x
	var y := view.position.y
	draw_arc(Vector2(x, y + 45), 13, 0, TAU, 24, soft, 1.0)
	var half := PackedVector2Array([Vector2(5, 44), Vector2(24, 52), Vector2(36, 118), Vector2(28, 122), Vector2(19, 78),
		Vector2(19, 128), Vector2(20, 224), Vector2(6, 224), Vector2(1, 136)])
	for side in [-1, 1]:
		var points := PackedVector2Array()
		for p in half:
			points.append(Vector2(x + p.x * side * 0.85, y + 17 + p.y * 0.93))
		draw_polyline(points, soft, 1.0)


func _draw_making() -> void:
	var share := clampf(state.get("share", 0.0), 0, 1)
	if skin != null:
		skin.draw(self, idle_frame(), Vector2(MIDDLE, 222), 1, Ui.COLOURS[0], Color.WHITE, 1.4)
	Ui.center(self, "MAKING YOUR FIGHTER", 246, Ui.CREAM, 8, MIDDLE)
	draw_rect(Rect2(50, 254, 220, 16), Ui.CREAM, false, 2.0)
	draw_rect(Rect2(54, 258, roundf(212 * share), 8), Ui.GOLD)
	Ui.center(self, "STANCE %d OF 72" % roundi(share * 72), 286, Ui.GREY, 8, MIDDLE)


func _draw_check() -> void:
	Ui.center(self, "IS THIS YOU?", 86, Ui.GOLD, 16, 218)
	var pose: String = SHOWS[clock / 60 % SHOWS.size()]
	if pose == "idle" or clock % 60 < 8:
		pose = idle_frame()
	elif pose == "win":
		pose = "win_%d" % (clock / 14 % 2)
	var light := Color(0.75, 0.75, 0.8) if changing else Color.WHITE
	draw_rect(Rect2(30, 291, 64, 5), Color(0, 0, 0, 0.35))
	skin.draw(self, pose, Vector2(62, 294), 1, Ui.COLOURS[0], light, 1.35)
	if skin.portrait != null:
		draw_rect(Rect2(14, 64, 68, 68), Ui.COLOURS[1].darkened(0.55))
		draw_texture_rect(skin.portrait, Rect2(16, 66, 64, 64), false, light)
		draw_rect(Rect2(14, 64, 68, 68), Ui.CREAM, false, 2.0)
	var guessed: Array = state.get("guessed", [])
	if typing:
		Ui.center(self, "TYPE A NAME, THEN PRESS ENTER", 312, Ui.GOLD, 8, MIDDLE)
	elif changing:
		Ui.center(self, "DRAWING" + _dots(10), 312, Ui.GOLD, 8, MIDDLE)
	elif guessed.size() > 0:
		Ui.center(self, "NOT IN THE PHOTO: " + ", ".join(guessed), 312, Ui.GREY, 8, MIDDLE)
