extends Node2D
## Draws one fighter and its energy ball. It reads the match but never changes it.

const Fighter := preload("res://scripts/core/fighter.gd")
const FighterSkin := preload("res://scripts/view/fighter_skin.gd")
const S := Fighter.State
const SUB := 256.0

var fighter: Fighter
var skin: FighterSkin
var tint := Color.RED
var base_light := Color.WHITE
var clock := 0


func _ready() -> void:
	FighterSkin.sharpen(self)


func _process(_delta: float) -> void:
	queue_redraw()


func _draw() -> void:
	if fighter == null or skin == null:
		return
	clock += 1
	var at := Vector2(roundi(fighter.x / SUB), -roundi(fighter.y / SUB))
	var light := base_light
	if fighter.hitstop > 0:
		if fighter.state == S.HITSTUN or fighter.state == S.LAUNCHED:
			light = Color(1.7, 1.5, 1.5)
		elif fighter.state == S.BLOCKSTUN:
			light = Color(0.9, 1.2, 1.7)
	# Whoever is attacking is drawn in front, so the fist or foot stays visible.
	z_index = 1 if fighter.state == S.ATTACK or fighter.state == S.THROWING else 0
	draw_rect(Rect2(at.x - 22, -1, 44, 3), Color(0, 0, 0, 0.35))
	skin.draw(self, fighter.data.frame_names[fighter.frame_id()], at, fighter.facing, tint, light)
	if fighter.ball_on == 1:
		_draw_ball()
	if fighter.state == S.ATTACK and fighter.data.moves[fighter.move]["id"] == "ground_slam":
		_draw_shockwave(at)


## Stones fly up as far as the ground slam reaches, so its range can be seen.
func _draw_shockwave(at: Vector2) -> void:
	var info: Dictionary = fighter.data.moves[fighter.move]
	var age: int = fighter.state_frame - info["startup"] - 1
	if age < 0 or age > 13:
		return
	var box: Array = fighter.data.frame_hit[info["timeline"][info["startup"]]][0]
	var height := sin((age + 2) / 16.0 * PI)
	for i in 9:
		var x: float = (box[0] + box[2] * i / 8.0) / SUB * fighter.facing
		var up: float = (14 + i * 7 % 13) * height
		var spike := PackedVector2Array([at + Vector2(x - 6, 0), at + Vector2(x + (i % 3 - 1) * 3, -up), at + Vector2(x + 6, 0)])
		draw_colored_polygon(spike, Color("8d7f6a") if i % 2 == 0 else Color("b5a68c"))
		draw_rect(Rect2((at + Vector2(x + (i % 3 - 1) * 7, -up * 1.7 - 4)).round(), Vector2(3, 3)), Color("8d7f6a"))


func _draw_ball() -> void:
	var at := Vector2(roundi(fighter.ball_x / SUB), -roundi(fighter.ball_y / SUB))
	for i in 3:
		var back := at - Vector2(fighter.ball_dir * (9 + i * 7), (clock / 3 + i) % 3 - 1)
		var size := 9 - i * 2
		draw_rect(Rect2(back - Vector2(size, size) / 2, Vector2(size, size)), Color(tint, 0.6 - i * 0.17))
	draw_circle(at, 11, tint.darkened(0.25))
	draw_circle(at, 8 + clock / 4 % 2, tint.lightened(0.35))
	draw_circle(at + Vector2(fighter.ball_dir * 2, -2), 4, Color.WHITE)
