extends Node2D
## Draws one fighter as grey boxes. This is the only part that avatars will
## replace later: it reads the match but never changes it.

const Fighter := preload("res://scripts/core/fighter.gd")
const S := Fighter.State
const SUB := 256

const SKIN := Color("c9ccd6")
const BODY := Color("9a9eac")
const DARK := Color("6f7383")

var fighter: Fighter
var band := Color.RED
var tint := Color.WHITE


func _process(_delta: float) -> void:
	queue_redraw()


func _draw() -> void:
	if fighter == null:
		return
	position = Vector2(roundi(fighter.x / float(SUB)), -roundi(fighter.y / float(SUB)))
	tint = Color.WHITE
	if fighter.hitstop > 0:
		if fighter.state == S.HITSTUN or fighter.state == S.LAUNCHED:
			tint = Color(1.8, 1.5, 1.5)
		elif fighter.state == S.BLOCKSTUN:
			tint = Color(1.0, 1.3, 1.9)
	# Shadow stays on the ground.
	draw_rect(Rect2(-20, -position.y - 1, 40, 3), Color(0, 0, 0, 0.35))

	match fighter.state:
		S.LAUNCHED:
			_lying(12)
		S.DOWN, S.KO:
			_lying(0)
		S.GETUP, S.PREJUMP, S.LAND:
			_crouching(0)
		S.WALK_F, S.WALK_B:
			_standing(0, absi((fighter.state_frame / 5) % 4 - 2) * 4 - 4)
		S.IDLE:
			_standing(0 if (fighter.state_frame / 24) % 2 == 0 else -1, 0)
		S.WIN:
			_standing(0, 0)
			_limb(Vector2(-8, 74), Vector2(-14, 112))
			_limb(Vector2(8, 74), Vector2(14, 112))
		S.JUMP:
			_jumping()
		S.HITSTUN:
			if fighter.low == 1:
				_crouching(-6)
			else:
				_standing(-2, 0, -7)
		S.BLOCK, S.BLOCKSTUN:
			if fighter.low == 1:
				_crouching(0)
				_part(12, 30, 9, 30, SKIN)
			else:
				_standing(0, 0)
				_part(12, 52, 9, 38, SKIN)
		S.ATTACK:
			_attacking()
		_:
			if fighter.low == 1:
				_crouching(0)
			else:
				_standing(0, 0)


## Draws a box given in fighter space: x forward, y up from the feet.
func _part(left: float, bottom: float, width: float, height: float, color: Color) -> void:
	var x := left if fighter.facing > 0 else -left - width
	draw_rect(Rect2(x, -bottom - height, width, height), color * tint)


func _limb(from: Vector2, to: Vector2, color := SKIN) -> void:
	var flip := Vector2(fighter.facing, -1)
	draw_line(from * flip, to * flip, color * tint, 9.0)
	draw_rect(Rect2(to * flip - Vector2(6, 6), Vector2(12, 12)), color * tint)


func _head(x: float, y: float) -> void:
	_part(x, y, 18, 18, SKIN)
	_part(x, y + 10, 18, 4, band)
	_part(x + 13, y + 5, 3, 3, DARK)


func _standing(bob: float, stride: float, lean := 0.0) -> void:
	_part(-13 + stride, 0, 11, 46, DARK)
	_part(2 - stride, 0, 11, 46, DARK)
	_part(-14 + lean / 2, 44 + bob, 28, 36, BODY)
	_part(6 + lean / 2, 54 + bob, 14, 9, SKIN)
	_head(-9 + lean, 80 + bob)


func _crouching(lean: float) -> void:
	_part(-17, 0, 15, 20, DARK)
	_part(3, 0, 15, 20, DARK)
	_part(-15 + lean / 2, 16, 30, 30, BODY)
	_part(6 + lean / 2, 26, 14, 9, SKIN)
	_head(-8 + lean, 46)


func _jumping() -> void:
	_part(-14, 16, 12, 22, DARK)
	_part(2, 22, 12, 20, DARK)
	_part(-14, 36, 28, 34, BODY)
	_head(-9, 70)


func _lying(bottom: float) -> void:
	_part(12, bottom + 2, 34, 13, DARK)
	_part(-20, bottom + 1, 34, 20, BODY)
	_part(-38, bottom + 2, 18, 18, SKIN)
	_part(-31, bottom + 2, 4, 18, band)


## The arm or leg reaches out during startup, stays out while the attack can
## hit, and pulls back during recovery.
func _attacking() -> void:
	var info: Dictionary = fighter.data.moves[fighter.move]
	var frame := fighter.state_frame
	var reach := 1.0
	if frame <= info["startup"]:
		reach = 0.6 * frame / float(info["startup"] + 1)
	elif frame > info["startup"] + info["active"]:
		reach = maxf(0.15, 1.0 - (frame - info["startup"] - info["active"]) / float(info["recovery"]))
	if info["stance"] == "air":
		_jumping()
	elif info["stance"] == "crouch":
		_crouching(2)
	else:
		_standing(0, -3, 4)
	var limb: Array = info["limb"]
	var from := Vector2(limb[0], limb[1])
	var to := Vector2(limb[2], limb[3])
	var is_leg: bool = info["id"] in ["kick", "sweep", "jump_kick"]
	_limb(from, from.lerp(to, reach), DARK if is_leg else SKIN)
