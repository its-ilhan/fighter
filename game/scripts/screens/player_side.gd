extends "res://scripts/screens/menu_screen.gd"
## One player's half of the "who fights?" page: take a photo, pick a saved avatar, or
## play without one. Then a colour, and ready.

signal changed      # ready, or not ready any more
signal left         # the player went back from the first page

const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const PhotoHelper := preload("res://scripts/avatars/photo_helper.gd")
const PhotoBooth := preload("res://scripts/avatars/photo_booth.gd")
const MIDDLE := 160.0
const COLUMNS := 3
const SHOWN_ROWS := 4
const CELL := 44
const GRID := Vector2(162, 62)

enum Page { START, SAVED, PHOTO, READY }

var player := 0
var role := "PLAYER 1"
var is_person := true          # false for the computer: it needs no colour page
var waiting_for := ""          # set while it isn't this side's turn
var before := ""               # the avatar from the last match
var screen: Node               # select_screen.gd
var helper: PhotoHelper

var page := Page.START
var is_ready := false
var fighter := ""
var saved: Array = []
var chosen := 0
var first_row := 0
var booth: PhotoBooth


func _ready() -> void:
	back_place.position = Vector2(8, 40)
	saved = AvatarStore.ids()
	_start_page()


func _start_page() -> void:
	page = Page.START
	is_ready = false
	back_label = ""
	row_height = 54
	row_width = 272
	list_middle = MIDDLE
	index = 0
	items = [
		{"label": "TAKE MY PHOTO" if is_person else "TAKE A PHOTO", "note": "BECOME A FIGHTER" if is_person else "FIGHT AGAINST A FRIEND", "icon": "camera", "go": _photo_page},
		{"label": "SAVED AVATARS", "note": "%d TO CHOOSE FROM" % saved.size() if saved.size() > 0 else "NONE YET", "icon": saved.back() if saved.size() > 0 else null,
			"go": _saved_page},
		{"label": "NO AVATAR", "note": "THE PLAIN FIGHTER", "icon": "", "go": func() -> void: _take("", not is_person)},
	]
	if before != "" and AvatarStore.exists(before):
		items.push_front({"label": "KEEP " + AvatarStore.name_of(before), "note": "SAME AS LAST TIME", "icon": before,
			"go": func() -> void: _take(before, not is_person)})
	elif not is_person or screen.again:
		index = 2                   # no avatar, like the last time
	list_top = 64 + (4 - items.size()) * 22


func _photo_page() -> void:
	page = Page.PHOTO
	back_label = ""
	booth = PhotoBooth.new()
	booth.app = app
	booth.slot = player
	booth.helper = helper
	booth.default_name = role
	booth.other = func() -> Node: return screen.sides[1 - player].booth
	booth.finished.connect(func(id: String) -> void:
		_close_booth()
		saved = AvatarStore.ids()
		_take(id, true))
	booth.closed.connect(func() -> void:
		_close_booth()
		_start_page())
	add_child(booth)


func _close_booth() -> void:
	booth.queue_free()
	booth = null


func _saved_page() -> void:
	if saved.is_empty():
		return
	page = Page.SAVED
	back_label = "BACK"
	items = []
	chosen = maxi(0, saved.find(Settings.fighters[player]))
	_scroll()


## This is who fights. With "now" there is nothing left to choose.
func _take(id: String, now: bool) -> void:
	fighter = id
	_ready_page(now)


func _ready_page(now: bool) -> void:
	page = Page.READY
	is_ready = now
	back_label = "BACK"
	list_top = 278
	row_height = 18
	row_width = 230
	index = 0
	if is_ready:
		items = [{"label": "CHANGE", "go": _not_ready}]
	else:
		items = [
			{"label": "READY", "go": func() -> void:
				_ready_page(true)},
			{"label": "COLOUR", "value": func() -> String: return Ui.COLOUR_NAMES[screen.picks[player]], "change": screen.change_colour.bind(player)},
		]
	changed.emit()


func _not_ready() -> void:
	if is_person:
		_ready_page(false)
	else:
		_start_page()
		changed.emit()


func is_typing() -> bool:
	return booth != null and booth.typing


# --- Controls -----------------------------------------------------------------

func mouse_back(event: InputEvent) -> bool:
	return booth.mouse_back(event) if booth != null else super(event)


func on_event(event: InputEvent) -> bool:
	if waiting_for != "":
		return false
	if booth != null:
		return booth.on_event(event)
	if page != Page.SAVED or event is not InputEventMouse:
		return super(event)
	var button: int = event.button_index if event is InputEventMouseButton and event.pressed else MOUSE_BUTTON_NONE
	if button in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
		on_action("up" if button == MOUSE_BUTTON_WHEEL_UP else "down", player)
		return true
	for i in saved.size():
		if _cell(i).has_point(mouse_at(event)):
			if chosen != i:
				chosen = i
				Sound.play("move")
			if button == MOUSE_BUTTON_LEFT:
				on_action("ok", player)
			return true
	return false


func on_action(action: String, who: int) -> void:
	if waiting_for != "":
		return
	if booth != null:
		booth.on_action(action, who)
		return
	if action == "start":
		action = "ok"
	if action == "back":
		Sound.play("back")
		if page == Page.START:
			left.emit()
		elif page == Page.READY and is_ready:
			_not_ready()
		else:
			_start_page()
	elif page == Page.SAVED:
		var step: int = {"left": -1, "right": 1, "up": -COLUMNS, "down": COLUMNS}.get(action, 0)
		if step != 0 and chosen + step >= 0 and chosen + step < saved.size():
			chosen += step
			Sound.play("move")
			_scroll()
		elif action == "ok":
			Sound.play("choose")
			_take(saved[chosen], not is_person)
	else:
		super(action, who)


func _scroll() -> void:
	first_row = clampi(first_row, chosen / COLUMNS - SHOWN_ROWS + 1, chosen / COLUMNS)


func _cell(i: int) -> Rect2:
	var row := i / COLUMNS - first_row
	if row < 0 or row >= SHOWN_ROWS:
		return Rect2(-100, -100, 0, 0)
	return Rect2(GRID + Vector2(i % COLUMNS, row) * (CELL + 6), Vector2(CELL, CELL))


# --- Drawing ------------------------------------------------------------------

func _draw() -> void:
	var color: Color = Ui.COLOURS[screen.picks[player]]
	Ui.center(self, role, 52, color, 16, MIDDLE)
	match page:
		Page.START:
			if waiting_for == "":
				_draw_cards()
		Page.SAVED:
			_draw_saved(color)
		Page.READY:
			_draw_fighter(fighter, Vector2(MIDDLE, 246), 1.5, color)
			Ui.center(self, AvatarStore.name_of(fighter), 262, Ui.CREAM, 8, MIDDLE)
			if is_ready:
				Ui.center(self, "READY!", 74, Ui.GREEN, 16, MIDDLE)
			draw_items()
	if waiting_for != "":
		draw_rect(Rect2(0, 34, 320, 296), Color(Ui.NIGHT, 0.78))
		Ui.center(self, waiting_for, 180, Ui.CREAM, 8, MIDDLE)


func _draw_fighter(id: String, feet: Vector2, zoom: float, color: Color) -> void:
	var facing := 1 if player == 0 else -1
	var pose := "win_%d" % (clock / 14 % 2) if is_ready else idle_frame(player * 16)
	draw_rect(Rect2(feet - Vector2(24 * zoom, 3), Vector2(48 * zoom, 5)), Color(0, 0, 0, 0.35))
	var twins: bool = player == 1 and id != "" and screen.sides[0].fighter == id
	AvatarStore.skin(id).draw(self, pose, feet, facing, color, Color(0.70, 0.80, 1.15) if twins else Color.WHITE, zoom)


func _draw_cards() -> void:
	for i in items.size():
		var card := _row(i).grow_individual(0, 0, 0, -8)
		var lit := i == index
		draw_rect(card, Color("2b2a40") if lit else Ui.PANEL)
		draw_rect(card, Ui.GOLD if lit else Color("56536f"), false, 2.0)
		var corner := card.position + Vector2(9, 9)
		var icon: Variant = items[i]["icon"]
		if icon is String and icon == "camera":
			_draw_camera_icon(corner, Ui.GOLD if lit else Ui.CREAM)
		elif icon is String:
			AvatarStore.skin(icon).draw_face(self, corner, Ui.COLOURS[screen.picks[player]])
		var dim: bool = icon == null
		Ui.text(self, items[i]["label"], corner + Vector2(42, 12), Ui.GREY if dim else Ui.GOLD if lit else Ui.CREAM)
		Ui.text(self, items[i]["note"], corner + Vector2(42, 27), Ui.GREY)


func _draw_camera_icon(corner: Vector2, color: Color) -> void:
	draw_rect(Rect2(corner + Vector2(8, 3), Vector2(12, 5)), color)
	draw_rect(Rect2(corner + Vector2(0, 7), Vector2(28, 19)), color)
	draw_circle(corner + Vector2(14, 16), 7, Ui.PANEL)
	draw_circle(corner + Vector2(14, 16), 4, color)
	draw_rect(Rect2(corner + Vector2(23, 9), Vector2(3, 3)), Ui.PANEL)


func _draw_saved(color: Color) -> void:
	for i in saved.size():
		var cell := _cell(i)
		if cell.size.x == 0:
			continue
		draw_rect(cell, Ui.PANEL)
		draw_rect(cell, Ui.GOLD if i == chosen else Color("56536f"), false, 2.0)
		AvatarStore.skin(saved[i]).draw_face(self, cell.position + Vector2(8, 8), color)
	_draw_fighter(saved[chosen], Vector2(80, 246), 1.5, color)
	Ui.center(self, AvatarStore.name_of(saved[chosen]), 266, Ui.GOLD, 8, 80)
	Ui.center(self, "CLICK OR PRESS OK TO CHOOSE", 300, Ui.GREY, 8, MIDDLE)
