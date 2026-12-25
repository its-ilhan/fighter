extends Node2D
## Sparks, dust, flying pieces, screen shake and flashes. Only for the eye: it reads what
## happened in the match and never changes it.

const MatchSim := preload("res://scripts/core/match_sim.gd")
const Fighter := preload("res://scripts/core/fighter.gd")
const FighterSkin := preload("res://scripts/view/fighter_skin.gd")
const Stages := preload("res://scripts/view/stages.gd")
const S := Fighter.State
const SUB := 256.0
const DUST := {"stone": Color("e6cdb0"), "steel": Color("bcd2d0")}

var shaking := true          # the setting: screen shake and flashes
var shake := 0.0
var flash := 0.0
var flash_colour := Color.WHITE
var ground := "stone"
var pictures: Array[Dictionary] = []     # one strip of frames, played once
var pieces: Array[Dictionary] = []       # small things that fly and fall
var rng := RandomNumberGenerator.new()
var online := false
var _seen := [[-1, -1, 0], [-1, -1, 0]]  # each fighter's state, move and frame at the last tick
var _from := [0, 0]


func _ready() -> void:
	FighterSkin.sharpen(self)
	z_index = 6
	rng.seed = 5


# --- What other scripts ask for -------------------------------------------------

func show_picture(image: String, at: Vector2, ticks_each := 2, more := {}) -> void:
	var one := {"image": "props/" + image, "at": at, "each": ticks_each, "age": 0, "light": Color.WHITE, "turn": 0.0, "grow": Vector2.ONE}
	one.merge(more, true)
	pictures.append(one)


func throw_pieces(count: int, at: Vector2, colours: Array, speed := 4.0, more := {}) -> void:
	for i in count:
		var angle: float = rng.randf_range(more.get("from", 0.0), more.get("to", TAU))
		var fast := rng.randf_range(0.35, 1.0) * speed
		pieces.append({"at": at, "go": Vector2(cos(angle), sin(angle)) * fast, "life": rng.randi_range(14, 30), "age": 0,
			"pull": more.get("pull", 0.22), "size": rng.randi_range(1, more.get("size", 3)), "colour": colours[rng.randi_range(0, colours.size() - 1)]})


func dust(x: float, size := 1.0) -> void:
	show_picture("dust", Vector2(x, 1), 3, {"light": Color(DUST.get(ground, Color.WHITE), 0.85), "grow": Vector2(size, size)})


func add_shake(amount: float) -> void:
	if shaking:
		shake = maxf(shake, amount)


func add_flash(amount: float, colour := Color.WHITE) -> void:
	if shaking:
		flash = amount
		flash_colour = colour


func shake_offset() -> Vector2:
	if shake < 0.6:
		return Vector2.ZERO
	return Vector2(rng.randf_range(-1, 1), rng.randf_range(-0.8, 0.8)) * shake


# --- What happened in the match ---------------------------------------------------

func on_tick(sim: MatchSim) -> void:
	_grow_older()
	_follow(sim)
	for event in sim.events:
		var at := Vector2(event.get("x", 0) / SUB, -event.get("y", 0) / SUB)
		match event["type"]:
			"hit":
				_hit(sim, event, at)
			"block":
				var toward: int = sim.fighters[event["attacker"]].facing
				show_picture("guard", at + Vector2(4 * toward, 0), 2, {"grow": Vector2(toward, 1)})
				throw_pieces(5, at, [Color("bfe4ff"), Color("7ac0ff")], 3.0)
				add_shake(1.2)
			"grab", "escape":
				show_picture("hit_light", at, 2)
			"clash":
				show_picture("hit_ball", at, 2)
				add_shake(4)
			"ko":
				_knock_out(sim)
	for i in 2:
		_dust_of(sim.fighters[i], i)


## Online, the other fighter can jump a few frames ahead or back when their keys arrive.
## This finds out which frames are new, so nothing is missed or happens twice.
func _follow(sim: MatchSim) -> void:
	for i in 2:
		var f := sim.fighters[i]
		var was: Array = _seen[i]
		var same: bool = was[0] == f.state and was[1] == f.move
		_from[i] = 0
		if same and (f.state_frame >= was[2] or (online and f.state_frame > was[2] - 5)):
			_from[i] = was[2]
		_seen[i] = [f.state, f.move, f.state_frame]


## True in the tick in which this fighter gets to that frame of its state or move.
func reached(who: int, frame: int) -> bool:
	return frame > _from[who] and frame <= _seen[who][2]


func _hit(sim: MatchSim, event: Dictionary, at: Vector2) -> void:
	var away: int = sim.fighters[event["attacker"]].facing
	var ball: bool = event["move"] == sim.data.moves[sim.data.move_ids["energy_ball"]]["name"]
	var turn := rng.randf_range(-0.5, 0.5)
	if ball:
		show_picture("hit_ball", at, 2, {"turn": turn})
		throw_pieces(12, at, [Color("9ae0ff"), Color.WHITE, Color("5a7aff")], 5.0)
	elif event["heavy"]:
		show_picture("hit_heavy", at, 2, {"turn": turn, "grow": Vector2(away, 1)})
		throw_pieces(12, at, [Color("ffe14a"), Color("ff9a2c"), Color.WHITE], 6.0)
	else:
		show_picture("hit_light", at, 2, {"turn": turn, "grow": Vector2(away, 1)})
		throw_pieces(6, at, [Color("ffe14a"), Color.WHITE], 4.0)
	add_shake(5.0 if event["heavy"] or ball else 1.6)


func _knock_out(sim: MatchSim) -> void:
	for i in 2:
		var loser := sim.fighters[i]
		if loser.health > 0:
			continue
		var at := Vector2(loser.x / SUB, -loser.y / SUB - 62)
		show_picture("hit_ko", at, 3)
		throw_pieces(34, at, [Color("ffc83c"), Color("e5304a"), Color.WHITE], 8.0, {"size": 4})
	add_shake(9)
	add_flash(0.75)


func _dust_of(f: Fighter, who: int) -> void:
	var x := f.x / SUB
	if f.hitstop > 0:
		return
	match f.state:
		S.LAND:
			if reached(who, 1):
				dust(x, 0.9)
		S.JUMP:
			if reached(who, 1):
				dust(x, 0.8)
		S.DOWN, S.KO:
			if reached(who, 1):
				dust(x, 1.6)
				add_shake(3.5)
		S.RUN:
			if f.state_frame % 13 == 2:
				dust(x - f.facing * 12, 0.6)
		S.ATTACK:
			var info: Dictionary = f.data.moves[f.move]
			if info["id"] == "ground_slam" and reached(who, info["startup"] + 1):
				var box: Array = f.data.frame_hit[info["timeline"][info["startup"]]][0]
				for i in 4:
					dust(x + (box[0] + box[2] * i / 3.0) / SUB * f.facing, 1.2)
				add_shake(6)
			elif info["id"] == "charge" and f.state_frame % 7 == 3:
				dust(x - f.facing * 14, 0.8)


# --- Time and drawing ---------------------------------------------------------------

## Once per screen update, also in slow motion.
func calm_down() -> void:
	shake *= 0.87
	flash = maxf(0.0, flash - 0.075)


func _grow_older() -> void:
	for one in pictures:
		one["age"] += 1
	pictures = pictures.filter(func(one: Dictionary) -> bool: return one["age"] / one["each"] < Stages.frames(one["image"]))
	for one in pieces:
		one["age"] += 1
		one["at"] += one["go"]
		one["go"] = one["go"] * 0.96 + Vector2(0, one["pull"])
		if one["at"].y > 0 and one["go"].y > 0:
			one["at"].y = 0
			one["go"] *= Vector2(0.5, -0.4)
	pieces = pieces.filter(func(one: Dictionary) -> bool: return one["age"] < one["life"])
	queue_redraw()


func _draw() -> void:
	for one in pictures:
		Stages.draw(self, one["image"], one["at"], one["age"] / one["each"], one["light"], one["turn"], one["grow"])
	for one in pieces:
		var size: float = one["size"] * (1.0 if one["age"] < one["life"] * 0.6 else 0.6)
		draw_rect(Rect2((one["at"] * 2).round() / 2 - Vector2(size, size) / 2, Vector2(size, size)), one["colour"])
