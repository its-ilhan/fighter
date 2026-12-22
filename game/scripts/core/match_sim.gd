extends RefCounted
## The whole match: two fighters, hits, walls, rounds and the timer.
## Call tick() 60 times a second with both players' controls. The same controls
## always give exactly the same match, which replays and online play depend on.

const Fighter := preload("res://scripts/core/fighter.gd")
const FighterData := preload("res://scripts/core/fighter_data.gd")

enum Phase { INTRO, FIGHT, ROUND_END, MATCH_END }

const SUB := FighterData.SUB
const TICKS_PER_SECOND := 60
const STAGE_HALF := 480 * SUB       # the stage is 960 pixels wide
const WALL := STAGE_HALF - 40 * SUB
const START_X := 100 * SUB
const MAX_APART := 580 * SUB        # keeps both fighters on screen
const MAX_SEPARATE := 6 * SUB       # overlapping fighters slide apart this fast
const ROUND_SECONDS := 99
const INTRO_TICKS := 110
const ROUND_END_TICKS := 170
const WINS_NEEDED := 2

var data: FighterData
var fighters: Array[Fighter] = []
## What happened this tick, for the screen only. Not part of the saved state.
var events: Array[Dictionary] = []

# --- Saved state
var frame := 0
var phase: int = Phase.INTRO
var phase_ticks := INTRO_TICKS
var time_left := ROUND_SECONDS * TICKS_PER_SECOND
var round_number := 1
var wins_1 := 0
var wins_2 := 0
var round_winner := -1   # 0 = player 1, 1 = player 2, 2 = draw, -1 = not decided
var match_winner := -1


func _init(fighter_data: FighterData) -> void:
	data = fighter_data
	fighters = [Fighter.new(data), Fighter.new(data)]
	_reset_round()


func _reset_round() -> void:
	fighters[0].reset(-START_X, 1)
	fighters[1].reset(START_X, -1)
	phase = Phase.INTRO
	phase_ticks = INTRO_TICKS
	time_left = ROUND_SECONDS * TICKS_PER_SECOND
	round_winner = -1


func tick(input_1: int, input_2: int) -> void:
	events.clear()
	frame += 1
	match phase:
		Phase.INTRO:
			fighters[0].read_input(input_1)
			fighters[1].read_input(input_2)
			phase_ticks -= 1
			if phase_ticks <= 0:
				phase = Phase.FIGHT
				fighters[0].clear_buffer()
				fighters[1].clear_buffer()
		Phase.FIGHT:
			_step(input_1, input_2)
			_check_hits()
			time_left -= 1
			_check_round_over()
		Phase.ROUND_END:
			_step(0, 0)
			_pose_winner()
			phase_ticks -= 1
			if phase_ticks <= 0:
				_after_round()
		Phase.MATCH_END:
			_step(0, 0)
			_pose_winner()


func _step(input_1: int, input_2: int) -> void:
	var a := fighters[0]
	var b := fighters[1]
	a.read_input(input_1)
	b.read_input(input_2)
	var a_frozen := a.hitstop > 0
	var b_frozen := b.hitstop > 0
	var a_old := a.x
	var b_old := b.x
	if a_frozen:
		a.hitstop -= 1
	else:
		a.update(b_old)
	if b_frozen:
		b.hitstop -= 1
	else:
		b.update(a_old)
	if not a_frozen:
		a.move_body()
	if not b_frozen:
		b.move_body()
	_keep_in_stage(a)
	_keep_in_stage(b)
	_keep_together(a, b, a_old, b_old)
	_push_apart(a, b)


func _keep_in_stage(f: Fighter) -> void:
	f.x = clampi(f.x, -WALL, WALL)


## Stops fighters walking so far apart that the camera can't show both.
func _keep_together(a: Fighter, b: Fighter, a_old: int, b_old: int) -> void:
	var extra := absi(a.x - b.x) - MAX_APART
	if extra <= 0:
		return
	var side := 1 if a.x > b.x else -1
	var a_away := maxi(0, (a.x - a_old) * side)
	var b_away := maxi(0, (b_old - b.x) * side)
	if a_away > 0 and b_away > 0:
		var half := (extra + 1) / 2
		a.x -= side * half
		b.x += side * half
	elif a_away > 0:
		a.x -= side * extra
	else:
		b.x += side * extra


## Two bodies can't stand in the same place.
func _push_apart(a: Fighter, b: Fighter) -> void:
	var box_a := a.pushbox()
	var box_b := b.pushbox()
	if box_a.is_empty() or box_b.is_empty() or not _overlap(box_a, box_b):
		return
	var overlap: int = (box_a[2] + box_b[2]) / 2 - absi(a.x - b.x)
	var side := -a.facing
	if a.x != b.x:
		side = 1 if a.x > b.x else -1
	var each := mini((overlap + 1) / 2, MAX_SEPARATE)
	a.x += side * each
	b.x -= side * each
	# If one is against the wall, the other one gives way.
	var a_stuck := a.x - clampi(a.x, -WALL, WALL)
	var b_stuck := b.x - clampi(b.x, -WALL, WALL)
	a.x -= a_stuck
	b.x -= a_stuck
	b.x -= b_stuck
	a.x -= b_stuck


static func _overlap(p: Array, q: Array) -> bool:
	return p[0] < q[0] + q[2] and q[0] < p[0] + p[2] and p[1] < q[1] + q[3] and q[1] < p[1] + p[3]


# --- Hits -------------------------------------------------------------------

## Both fighters are checked before anything is applied, so neither player has
## an advantage and two hits on the same tick trade.
func _check_hits() -> void:
	var first := _touching(fighters[0], fighters[1])
	var second := _touching(fighters[1], fighters[0])
	var move_1 := fighters[0].move
	var move_2 := fighters[1].move
	var facing_1 := fighters[0].facing
	var facing_2 := fighters[1].facing
	var frame_1 := fighters[0].state_frame
	var frame_2 := fighters[1].state_frame
	if first:
		_apply_hit(0, move_1, facing_1, frame_1, second)
	if second:
		_apply_hit(1, move_2, facing_2, frame_2, first)


func _touching(attacker: Fighter, victim: Fighter) -> bool:
	for hit: Array in attacker.hitboxes():
		for hurt: Array in victim.hurtboxes():
			if _overlap(hit, hurt):
				return true
	return false


func _apply_hit(who: int, move_id: int, facing: int, move_frame: int, traded: bool) -> void:
	var attacker := fighters[who]
	var victim := fighters[1 - who]
	var info := data.moves[move_id]
	var away := facing
	if victim.x != attacker.x:
		away = 1 if victim.x > attacker.x else -1
	var blocked := _is_blocked(victim, info["level"])
	var recovery_left: int = info["total"] - move_frame + 1
	var stun := 0
	var push := 0
	var damage := 0

	if blocked:
		stun = info["blockstun"]
		push = info["push_block"]
		damage = mini(info["chip"], victim.health - 1)  # chip damage can't knock out
		victim.stun = stun
		victim.set_state(Fighter.State.BLOCKSTUN)
	else:
		# Long combos do less damage and stun for less time.
		var scale := maxi(40, 100 - 10 * victim.combo)
		damage = info["damage"] * scale / 100
		stun = maxi(1, info["hitstun"] - victim.combo)
		push = info["push_hit"]
		var was_launched := victim.state == Fighter.State.LAUNCHED
		var was_in_air := victim.is_airborne()
		victim.combo += 1
		victim.move = -1
		victim.facing = -away
		if info["launches"] or was_in_air or victim.health - damage <= 0:
			if was_launched:
				victim.juggle += 1
			victim.set_state(Fighter.State.LAUNCHED)
			victim.vx = away * (info["launch_x"] if info["launches"] else 2 * SUB)
			victim.vy = info["launch_y"] if info["launches"] else 5 * SUB
			victim.low = 0
			push = 0
		else:
			victim.stun = stun
			victim.vx = 0
			victim.set_state(Fighter.State.HITSTUN)
	victim.health = maxi(0, victim.health - damage)
	victim.hitstop = maxi(victim.hitstop, info["hitstop"])
	if not traded:
		attacker.move_hit = 2 if blocked else 1
	attacker.hitstop = maxi(attacker.hitstop, info["hitstop"])
	# In the corner the attacker slides back instead of the victim.
	if absi(victim.x) >= WALL and signi(victim.x) == away and not attacker.is_airborne():
		attacker.push_vx = -away * push
		victim.push_vx = 0
	else:
		victim.push_vx = away * push

	var box := attacker.place_box(info["hitbox"])
	var knocked_down: bool = victim.state == Fighter.State.LAUNCHED
	events.append({"type": "block" if blocked else "hit", "attacker": who, "damage": damage,
		"combo": victim.combo, "move": info["name"], "knockdown": knocked_down,
		"has_advantage": info["stance"] != "air" and not knocked_down,
		"advantage": stun - recovery_left, "x": box[0] + (box[2] if facing > 0 else 0),
		"y": box[1] + box[3] / 2})


## Standing block stops everything except lows. Crouching block stops everything
## except jump attacks.
func _is_blocked(victim: Fighter, level: int) -> bool:
	if victim.state != Fighter.State.BLOCK and victim.state != Fighter.State.BLOCKSTUN:
		return false
	match FighterData.LEVELS[level]:
		"low":
			return victim.low == 1
		"overhead":
			return victim.low == 0
	return true


# --- Rounds -----------------------------------------------------------------

func _check_round_over() -> void:
	var health_1 := fighters[0].health
	var health_2 := fighters[1].health
	var by_ko := health_1 <= 0 or health_2 <= 0
	if not by_ko and time_left > 0:
		return
	if health_1 == health_2:
		round_winner = 2
	else:
		round_winner = 0 if health_1 > health_2 else 1
	# A draw counts as a round for both players.
	if round_winner != 1:
		wins_1 += 1
	if round_winner != 0:
		wins_2 += 1
	phase = Phase.ROUND_END
	phase_ticks = ROUND_END_TICKS
	events.append({"type": "ko" if by_ko else "time"})


func _after_round() -> void:
	if wins_1 >= WINS_NEEDED and wins_2 >= WINS_NEEDED:
		# Both reached 2 on a draw: play one more round to decide it.
		wins_1 = WINS_NEEDED - 1
		wins_2 = WINS_NEEDED - 1
	elif wins_1 >= WINS_NEEDED or wins_2 >= WINS_NEEDED:
		match_winner = 0 if wins_1 > wins_2 else 1
		phase = Phase.MATCH_END
		return
	round_number += 1
	_reset_round()


func _pose_winner() -> void:
	if round_winner == 0 or round_winner == 1:
		var winner := fighters[round_winner]
		if winner.state == Fighter.State.IDLE:
			winner.set_state(Fighter.State.WIN)


# --- Saving, loading and comparing ------------------------------------------

func save() -> PackedInt64Array:
	var out := PackedInt64Array([frame, phase, phase_ticks, time_left, round_number,
		wins_1, wins_2, round_winner, match_winner])
	out.append_array(fighters[0].save())
	out.append_array(fighters[1].save())
	return out


func restore(s: PackedInt64Array) -> void:
	frame = s[0]
	phase = s[1]
	phase_ticks = s[2]
	time_left = s[3]
	round_number = s[4]
	wins_1 = s[5]
	wins_2 = s[6]
	round_winner = s[7]
	match_winner = s[8]
	var size := (s.size() - 9) / 2
	fighters[0].restore(s.slice(9, 9 + size))
	fighters[1].restore(s.slice(9 + size))


## One number that stands for the whole match state. If two matches ever differ,
## even by one unit of position, this number differs too.
func checksum() -> int:
	var sum := 2166136261
	for value in save():
		sum = ((sum ^ (value & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
	return sum
