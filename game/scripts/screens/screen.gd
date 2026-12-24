extends Control
## Base for every page. The app sends it menu actions. Every page has a button at the
## top left to go back with the mouse, and the right mouse button does the same.

const Ui := preload("res://scripts/app/ui.gd")
const Sound := preload("res://scripts/app/sound.gd")
const Settings := preload("res://scripts/app/settings.gd")
const FighterSkin := preload("res://scripts/view/fighter_skin.gd")

var app: Node      # main.gd
var clock := 0     # ticks since the screen opened
var back_label := "BACK"          # "" for no button
var back_place := Rect2(8, 8, 0, 18)
var back_lit := false
var back_button := Control.new()


func _init() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	FighterSkin.sharpen(self)
	back_button.mouse_filter = Control.MOUSE_FILTER_IGNORE
	back_button.draw.connect(_draw_back)
	add_child(back_button, false, Node.INTERNAL_MODE_BACK)     # stays in front


func _physics_process(_delta: float) -> void:
	clock += 1
	queue_redraw()
	back_button.queue_redraw()


## Called for each menu action: up, down, left, right, ok, back or start.
func on_action(_action: String, _player: int) -> void:
	pass


## Called for every raw event first. Return true to stop it becoming an action.
func on_event(_event: InputEvent) -> bool:
	return false


## Where the mouse is on this page.
func mouse_at(event: InputEventMouse) -> Vector2:
	return event.position - global_position


## The button at the top left, and the right mouse button. Comes before everything else.
func mouse_back(event: InputEvent) -> bool:
	if back_label == "" or event is not InputEventMouse:
		return false
	back_lit = back_rect().grow(3).has_point(mouse_at(event))
	if event is InputEventMouseButton and event.pressed:
		if (back_lit and event.button_index == MOUSE_BUTTON_LEFT) or event.button_index in [MOUSE_BUTTON_RIGHT, MOUSE_BUTTON_XBUTTON1]:
			mouse_leave()
			return true
	return back_lit


func mouse_leave() -> void:
	on_action("back", 0)


func back_rect() -> Rect2:
	return Rect2(back_place.position, Vector2(Ui.width("< " + back_label) + 12, back_place.size.y))


func _draw_back() -> void:
	if back_label == "":
		return
	var place := back_rect()
	var color := Ui.GOLD if back_lit else Ui.CREAM
	Ui.panel(back_button, place, Ui.GOLD if back_lit else Color("56536f"))
	Ui.text(back_button, "< " + back_label, place.position + Vector2(6, 13), color)


func idle_frame(offset := 0) -> String:
	return "idle_%d" % ((clock + offset) / 9 % 4)
