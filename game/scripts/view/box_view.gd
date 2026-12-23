extends Node2D
## Debug view of the invisible boxes that decide every hit.
## Green = can be hit, red = the attack, yellow = body that blocks movement.

const MatchSim := preload("res://scripts/core/match_sim.gd")
const SUB := 256.0

var sim: MatchSim


func _process(_delta: float) -> void:
	if visible:
		queue_redraw()


func _draw() -> void:
	if sim == null:
		return
	for fighter in sim.fighters:
		var push := fighter.pushbox()
		if not push.is_empty():
			_box(push, Color("ffd23e"), 0.0)
		for box: Array in fighter.hurtboxes():
			_box(box, Color("3ddc84"), 0.18)
		for box: Array in fighter.hitboxes():
			_box(box, Color("ff3b3b"), 0.45)
		if fighter.ball_on == 1:
			_box(fighter.ballbox(), Color("ff3b3b"), 0.45)
		var feet := Vector2(fighter.x / SUB, -fighter.y / SUB)
		draw_line(feet - Vector2(5, 0), feet + Vector2(5, 0), Color.WHITE)
		draw_line(feet - Vector2(0, 5), feet + Vector2(0, 5), Color.WHITE)


func _box(box: Array, color: Color, fill: float) -> void:
	var rect := Rect2(roundf(box[0] / SUB), -roundf((box[1] + box[3]) / SUB),
		roundf(box[2] / SUB), roundf(box[3] / SUB))
	if fill > 0.0:
		draw_rect(rect, Color(color, fill))
	draw_rect(rect, color, false, 1.0)
