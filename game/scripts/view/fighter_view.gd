extends Node2D
## Draws one fighter and its energy ball. It reads the match but never changes it.

const Fighter := preload("res://scripts/core/fighter.gd")
const FighterSkin := preload("res://scripts/view/fighter_skin.gd")
const Stages := preload("res://scripts/view/stages.gd")
const S := Fighter.State
const SUB := 256.0

var fighter: Fighter
var skin: FighterSkin
var tint := Color.RED
var base_light := Color.WHITE
var clock := 0
var before := Vector2.ZERO     # where the fighter was one tick ago
var now := Vector2.ZERO
var part := 1.0                # slow motion shows places between two ticks
var away := false              # a finisher draws this fighter itself
var pose := ""                 # shown instead of the fighter's own stance


func _ready() -> void:
	FighterSkin.sharpen(self)


func _process(_delta: float) -> void:
	queue_redraw()


## Called once per tick, after the match has moved on.
func on_tick() -> void:
	before = now
	now = Vector2(fighter.x / SUB, -fighter.y / SUB)
	if before.distance_to(now) > 60:
		before = now             # a new round


func place() -> Vector2:
	return before.lerp(now, part).round()


func _draw() -> void:
	if fighter == null or skin == null or away:
		return
	clock += 1
	var at := place()
	var light := base_light
	if fighter.hitstop > 0:
		if fighter.state == S.HITSTUN or fighter.state == S.LAUNCHED:
			light = Color(1.7, 1.5, 1.5)
		elif fighter.state == S.BLOCKSTUN:
			light = Color(0.9, 1.2, 1.7)
	# Whoever is attacking is drawn in front, so the fist or foot stays visible.
	z_index = 1 if fighter.state == S.ATTACK or fighter.state == S.THROWING else 0
	draw_shadow(self, at.x, 1.0 - clampf(-at.y / 260.0, 0.0, 0.6))
	skin.draw(self, pose if pose != "" else fighter.data.frame_names[fighter.frame_id()], at, fighter.facing, tint, light)
	if fighter.state == S.DIZZY:
		draw_stars(self, at + Vector2(-14 * fighter.facing, -108), clock)
	if fighter.ball_on == 1:
		_draw_ball()
	if fighter.state == S.ATTACK and fighter.data.moves[fighter.move]["id"] == "ground_slam":
		_draw_shockwave(at)


static func draw_shadow(on: CanvasItem, x: float, size := 1.0) -> void:
	for i in 3:
		var wide := roundf((26 - i * 5) * size)
		on.draw_rect(Rect2(x - wide, -2 + i * 0.5, wide * 2, 5 - i), Color(0.05, 0.02, 0.1, 0.17))


static func draw_stars(on: CanvasItem, middle: Vector2, time: int) -> void:
	for i in 3:
		var angle := time * 0.09 + i * TAU / 3
		Stages.draw(on, "props/star", (middle + Vector2(cos(angle) * 17, sin(angle) * 5)).round(), 0, Color.WHITE if sin(angle) > -0.3 else Color(0.8, 0.75, 0.8))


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
