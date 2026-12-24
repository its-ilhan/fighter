extends "res://scripts/screens/screen.gd"
## A new avatar for the gallery, made in one photo booth.

const PhotoHelper := preload("res://scripts/avatars/photo_helper.gd")
const PhotoBooth := preload("res://scripts/avatars/photo_booth.gd")

var helper := PhotoHelper.new()
var booth := PhotoBooth.new()


func _ready() -> void:
	back_label = ""                 # the booth has its own
	add_child(helper)
	booth.app = app
	booth.helper = helper
	booth.ask_to_save = false
	booth.finished.connect(func(id: String) -> void:
		app.use_fighter(id)
		app.open("fighters", {"start_with": id}))
	booth.closed.connect(func() -> void: app.pop())
	add_child(booth)
	booth.position = Vector2(160, 0)


func mouse_back(event: InputEvent) -> bool:
	return booth.mouse_back(event)


func on_event(event: InputEvent) -> bool:
	return booth.on_event(event)


func on_action(action: String, player: int) -> void:
	booth.on_action(action, player)


func _draw() -> void:
	Ui.backdrop(self)
	Ui.panel(self, Rect2(160, 32, 320, 296), Color("56536f"))
	Ui.center(self, "NEW AVATAR", 24, Ui.GOLD, 16)
	Ui.center(self, "UP / DOWN: MOVE    ENTER: CHOOSE    ESC: BACK", 346, Ui.GREY)
