extends Control
## Base for every full-screen page. The app sends it menu actions.

const Ui := preload("res://scripts/app/ui.gd")
const Sound := preload("res://scripts/app/sound.gd")
const Settings := preload("res://scripts/app/settings.gd")
const FighterSkin := preload("res://scripts/view/fighter_skin.gd")

var app: Node      # main.gd
var clock := 0     # ticks since the screen opened


func _init() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	FighterSkin.sharpen(self)


func _physics_process(_delta: float) -> void:
	clock += 1
	queue_redraw()


## Called for each menu action: up, down, left, right, ok, back or start.
func on_action(_action: String, _player: int) -> void:
	pass


## Called for every raw event first. Return true to stop it becoming an action.
func on_event(_event: InputEvent) -> bool:
	return false


func idle_frame(offset := 0) -> String:
	return "idle_%d" % ((clock + offset) / 9 % 4)
