extends Node2D
## Draws a location. The ground line is y = 0 and the stage is centred on x = 0.
## It never changes the match: it only knows where the camera is and how much time passed.

const Stages := preload("res://scripts/view/stages.gd")
const FighterSkin := preload("res://scripts/view/fighter_skin.gd")

var id := "rooftop":
	set(value):
		id = value
		stage = Stages.stage(value)
		queue_redraw()
var stage: Dictionary = Stages.stage("rooftop")
var camera := 0.0             # the x that is in the middle of the screen
var half_view := 320.0        # half of the width that can be seen
var clock := 0.0
var excited := 0.0            # seconds that the crowd keeps cheering
var quiet := false            # nothing passes behind a finisher
var front := Node2D.new()     # what passes between the fighters and the screen
var behind := Callable()      # draws something between the far things and the ground


func _ready() -> void:
	FighterSkin.sharpen(self)
	FighterSkin.sharpen(front)
	z_index = -5
	front.z_index = 12
	front.z_as_relative = false
	add_child(front)
	front.draw.connect(_draw_items.bind(front, true))


func advance(delta: float) -> void:
	clock += delta
	excited = maxf(0.0, excited - delta)
	queue_redraw()
	front.queue_redraw()


func cheer(seconds: float) -> void:
	excited = maxf(excited, seconds)


func _draw() -> void:
	_draw_items(self, false)


func _draw_items(on: Node2D, only_front: bool) -> void:
	for item: Dictionary in stage["items"]:
		if item.get("front", false) != only_front or (quiet and item.get("quiet", false)):
			continue
		var depth: float = item["depth"]
		var shift := Vector2(camera * (1.0 - depth), 0)
		# On a boat it is the river that goes up and down.
		if stage.has("rock") and depth < 0.96 and depth > 0.0:
			shift.y = sin(clock / stage["rock"][1] * TAU) * stage["rock"][0]
		if behind.is_valid() and depth == 1.0 and str(item.get("image", "")).begins_with("stages/"):
			behind.call(on)
		if item.has("effect"):
			_draw_effect(on, item, shift)
		else:
			_draw_thing(on, item, shift)


func _half(at: Vector2) -> Vector2:
	return (at * 2).round() / 2


func _draw_thing(on: Node2D, item: Dictionary, shift: Vector2) -> void:
	var phase: float = item.get("phase", 0.0)
	var time := clock + phase
	var at := Vector2.ZERO
	if item.has("at"):
		at = Vector2(item["at"][0], item["at"][1])
	var flip: bool = item.get("flip", false)
	var turn := 0.0
	var frame := 0
	if item.has("go"):
		var trip: Dictionary = item["go"]
		var all: float = trip["seconds"] + trip.get("wait", 0.0)
		var part := fmod(clock + phase * all, all) / float(trip["seconds"])
		if part > 1.0:
			return
		at = Vector2(trip["from"][0], trip["from"][1]).lerp(Vector2(trip["to"][0], trip["to"][1]), part)
	if item.has("circle"):
		var angle: float = time / item["circle"][2] * TAU
		at += Vector2(cos(angle) * item["circle"][0], sin(angle) * item["circle"][1])
		flip = sin(angle) > 0
	if item.has("path"):
		var angle: float = time / item["path"][2] * TAU
		at += Vector2(sin(angle) * item["path"][0], sin(angle * 2) * item["path"][1])
	if item.has("sway"):
		turn = deg_to_rad(item["sway"][0]) * sin(time / item["sway"][1] * TAU)
	if item.has("bob"):
		at.y += sin(time / item["bob"][1] * TAU) * item["bob"][0]
	if item.has("fps"):
		frame = int(time * item["fps"]) % Stages.frames(item["image"])
	if item.get("crowd", false):
		if excited > 0:
			frame = 2 + int(time * 5) % 2
			at.y -= absf(sin(time * 8)) * 5
		else:
			frame = int(time * 1.1) % 2
	if item.has("string"):
		_draw_string(on, at + shift, Vector2(item["string"][0], item["string"][1]) + shift)
	Stages.draw(on, item["image"], _half(at + shift), frame, Color(item.get("light", "ffffff")), turn, Vector2(-1 if flip else 1, 1) * item.get("grow", 1.0))


## The string of a kite hangs a little.
func _draw_string(on: Node2D, from: Vector2, to: Vector2) -> void:
	var points := PackedVector2Array()
	for i in 17:
		var part := i / 16.0
		points.append(from.lerp(to, part) + Vector2(0, sin(part * PI) * 16))
	on.draw_polyline(points, Color(1, 0.95, 0.9, 0.45), 0.5)


func _draw_effect(on: Node2D, item: Dictionary, shift: Vector2) -> void:
	if item["effect"] == "glitter":
		var area: Array = item["area"]
		var colours: Array = item["colours"]
		for i in int(item["count"]):
			# Each spark lives for a moment, and then comes back somewhere else.
			var life := 0.8 + (i * 37 % 10) * 0.13
			var turn := int((clock + i * 0.31) / life)
			var age := fmod(clock + i * 0.31, life) / life
			var spot := hash(turn * 131 + i * 7919)
			var x: float = area[0] + spot % int(area[2])
			var y: float = area[1] + (spot / 4096) % int(area[3])
			var wide := (4.0 + (spot / 64) % 9) * sin(age * PI)
			on.draw_rect(Rect2(_half(Vector2(x - wide / 2, y) + shift), Vector2(wide, 0.5)), Color(colours[i % colours.size()]))
		return
	var steam: bool = item["effect"] == "steam"
	var at := Vector2(item["at"][0], item["at"][1]) + shift
	var life := 2.4 if steam else 6.3
	var rise := 26.0 if steam else 56.0
	for i in 7:
		var age := fmod(clock + item.get("phase", 0.0) + i * life / 7, life) / life
		var spot := at + Vector2(age * rise * 0.5 + sin(clock * 0.9 + i * 2) * 3 * age, -age * rise)
		var frame := int(1 + age * (4 if steam else 9))
		Stages.draw(on, "props/disc", _half(spot), frame, Color(Color(item["colour"]), (0.42 if steam else 0.55) * (1.0 - age)))
