extends "res://scripts/screens/screen.gd"
## The short "versus" page before a match.

const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const Stages := preload("res://scripts/view/stages.gd")
const LENGTH := 110

var config := {}


func _ready() -> void:
	back_label = ""
	Sound.play("bell")


func on_action(action: String, _player: int) -> void:
	if action in ["ok", "start"] and clock > 15 and config["mode"] != "online":
		clock = LENGTH


func on_event(event: InputEvent) -> bool:
	if event is InputEventMouseButton and event.pressed:
		on_action("ok", 0)
	return false


func _physics_process(delta: float) -> void:
	super(delta)
	if clock >= LENGTH:
		app.start_match(config)


func _draw() -> void:
	draw_texture_rect(Stages.small(config.get("stage", "")), Rect2(0, 0, 640, 360), false, Color(0.42, 0.38, 0.5))
	var slide := clampf(clock / 16.0, 0, 1)
	slide = 1.0 - (1.0 - slide) * (1.0 - slide)
	var names: Array = app.names_for(config)
	for player in 2:
		var color: Color = Ui.COLOURS[config["colours"][player]]
		var side := -1 if player == 0 else 1
		var shift := side * (1.0 - slide) * 330
		var points := PackedVector2Array([Vector2(0, 50), Vector2(350, 50), Vector2(290, 310), Vector2(0, 310)])
		if player == 1:
			points = PackedVector2Array([Vector2(354, 50), Vector2(640, 50), Vector2(640, 310), Vector2(294, 310)])
		for i in points.size():
			points[i].x += shift
		draw_colored_polygon(points, Color(color.darkened(0.62), 0.9))
		var middle := (150.0 if player == 0 else 490.0) + shift
		var skin := AvatarStore.skin(config["fighters"][player])
		var light: Color = app.light_for(config, player)
		if skin.portrait != null:
			draw_texture_rect(skin.portrait, Rect2(middle - 96, 118, 192 * (1 if player == 0 else -1), 192), false, light)
		else:
			skin.draw(self, "charge_0" if player == 0 else "block_high", Vector2(middle, 296), -side, color, light, 2.0)
		Ui.center(self, names[player], 336 if player == 0 else 34, color, 16, middle)
	if slide >= 1.0:
		Ui.center(self, "VS", 200, Ui.GOLD, 48)
		Ui.right(self, Stages.title(config.get("stage", "")), 632, 352, Ui.CREAM)
