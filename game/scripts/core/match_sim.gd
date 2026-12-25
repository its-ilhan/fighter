extends RefCounted
## The whole match: two fighters, hits, walls, rounds and the timer.
## Call tick() 60 times a second with both players' controls. The same controls
## always give exactly the same match, which replays and online play depend on.

const Fighter := preload("res://scripts/core/fighter.gd")
const FighterData := preload("res://scripts/core/fighter_data.gd")
const Bits := preload("res://scripts/core/input_bits.gd")

## FINISH: the loser of the match stands there, dizzy, and the winner may choose a
## finisher. FINISHER: it is playing.
enum Phase { INTRO, FIGHT, ROUND_END, MATCH_END, FINISH, FINISHER }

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
const FINISH_TICKS := 360           # time to choose a finisher
const FINISHERS := 3                # light: the place itself, heavy: the pot, kick: the bat
const FINISHER_TICKS := [270, 240, 250]
const FINISHER_GAP := 74 * SUB      # how far from the loser the winner stands

var data: FighterData
var fighters: Array[Fighter] = []
## What happened this tick, for the screen only. Not part of the saved state.
var events: Array[Dictionary] = []
## Practice: no timer, nobody can be knocked out, health comes back.
var training := false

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
var finish_held := 0      # the winner's buttons, to notice a new press
var finisher := -1        # which one was chosen
var finisher_ticks := 0   # 0 while the winner walks to the right place


func _init(fighter_data: FighterData, is_training := false) -> void:
	data = fighter_data
	training = is_training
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
			if training:
				_refill_health()
			else:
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
		Phase.FINISH:
			_finish(input_1, input_2)
		Phase.FINISHER:
			_play_finisher()


func _step(input_1: int, input_2: int) -> void:
	var a := fighters[0]
	var b := fighters[1]
	a.read_input(input_1)
	b.read_input(input_2)
	_check_throw_escape(a, b)
	_check_throw_escape(b, a)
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
	_carry_thrown(0)
	_carry_thrown(1)
	_move_ball(a)
	_move_ball(b)


func _refill_health() -> void:
	var full: int = data.stats["health"]
	for f in fighters:
		if f.is_neutral() and f.state_frame > 20:
			f.health = mini(full, f.health + 25)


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


# --- Throws and energy balls --------------------------------------------------

## A held fighter breaks free by pressing throw quickly.
func _check_throw_escape(victim: Fighter, thrower: Fighter) -> void:
	if victim.state != Fighter.State.HELD or thrower.state_frame > Fighter.THROW_ESCAPE:
		return
	if victim.wanted == data.move_ids["throw"] and victim.wanted_age <= 4:
		_break_throw(victim, thrower)


func _break_throw(a: Fighter, b: Fighter) -> void:
	for f: Fighter in [a, b]:
		f.y = 0
		f.move = -1
		f.stun = 16
		f.push_vx = -f.facing * 5 * SUB
		f.clear_buffer()
		f.set_state(Fighter.State.BLOCKSTUN)
	events.append({"type": "escape", "x": (a.x + b.x) / 2, "y": 70 * SUB})


## Keeps the victim in the thrower's hands, then lets go.
func _carry_thrown(who: int) -> void:
	var thrower := fighters[who]
	var victim := fighters[1 - who]
	if thrower.state != Fighter.State.THROWING or victim.state != Fighter.State.HELD:
		return
	var reach := 34 * SUB
	victim.x = thrower.x + thrower.facing * reach
	if absi(victim.x) > WALL:
		victim.x = clampi(victim.x, -WALL, WALL)
		thrower.x = victim.x - thrower.facing * reach
	victim.y = mini(thrower.state_frame, 14) * SUB
	if thrower.state_frame <= Fighter.THROW_HOLD:
		return
	var info := data.moves[data.move_ids["throw"]]
	var damage := 0
	if phase == Phase.FIGHT:
		damage = _limit_damage(victim, info["damage"])
		victim.combo = 1
		events.append({"type": "hit", "attacker": who, "damage": damage, "combo": 1,
			"move": info["name"], "knockdown": true, "has_advantage": false, "advantage": 0,
			"heavy": true, "x": victim.x, "y": 60 * SUB})
	victim.health -= damage
	victim.vx = thrower.facing * info["launch_x"]
	victim.vy = info["launch_y"]
	victim.juggle = data.stats["max_juggle"]   # no free hits after a throw
	victim.set_state(Fighter.State.LAUNCHED)


func _move_ball(f: Fighter) -> void:
	if f.ball_on == 0:
		return
	f.ball_x += f.ball_dir * data.moves[data.move_ids["energy_ball"]]["ball_speed"]
	if absi(f.ball_x) > STAGE_HALF:
		f.ball_on = 0


func _limit_damage(victim: Fighter, damage: int) -> int:
	return mini(damage, victim.health - 1) if training else mini(damage, victim.health)


# --- Hits -------------------------------------------------------------------

## Both fighters are checked before anything is applied, so neither player has
## an advantage and two hits on the same tick trade.
func _check_hits() -> void:
	var a := fighters[0]
	var b := fighters[1]
	var a_hits := _touching(a.hitboxes(), b.hurtboxes())
	var b_hits := _touching(b.hitboxes(), a.hurtboxes())
	var a_throws := _throw_connects(a, b) and not b_hits
	var b_throws := _throw_connects(b, a) and not a_hits
	# Two balls destroy each other.
	if a.ball_on and b.ball_on and _overlap(a.ballbox(), b.ballbox()):
		events.append({"type": "clash", "x": (a.ball_x + b.ball_x) / 2, "y": a.ball_y})
		a.ball_on = 0
		b.ball_on = 0
	var a_ball := a.ball_on == 1 and not a_hits and _touching([a.ballbox()], b.hurtboxes())
	var b_ball := b.ball_on == 1 and not b_hits and _touching([b.ballbox()], a.hurtboxes())
	var a_move := a.move
	var b_move := b.move
	var a_frame := a.state_frame
	var b_frame := b.state_frame
	var a_facing := a.facing
	var b_facing := b.facing
	if a_throws and b_throws:
		_break_throw(a, b)
	elif a_throws:
		_start_throw(a, b)
	elif b_throws:
		_start_throw(b, a)
	if a_hits:
		_apply_hit(0, a_move, a_facing, a_frame, b_hits or b_ball)
	if b_hits:
		_apply_hit(1, b_move, b_facing, b_frame, a_hits or a_ball)
	if a_ball:
		_apply_ball(0)
	if b_ball:
		_apply_ball(1)


func _touching(hits: Array, hurts: Array) -> bool:
	for hit: Array in hits:
		for hurt: Array in hurts:
			if _overlap(hit, hurt):
				return true
	return false


func _throw_connects(attacker: Fighter, victim: Fighter) -> bool:
	if attacker.state != Fighter.State.ATTACK or attacker.move != data.move_ids["throw"]:
		return false
	var info := data.moves[attacker.move]
	if attacker.state_frame <= info["startup"] or attacker.state_frame > info["startup"] + info["active"]:
		return false
	var gap := (victim.x - attacker.x) * attacker.facing
	return victim.can_be_thrown() and gap >= 0 and gap <= info["reach"]


func _start_throw(thrower: Fighter, victim: Fighter) -> void:
	thrower.set_state(Fighter.State.THROWING)
	thrower.move = -1
	thrower.vx = 0
	thrower.push_vx = 0
	victim.set_state(Fighter.State.HELD)
	victim.move = -1
	victim.low = 0
	victim.vx = 0
	victim.push_vx = 0
	victim.facing = -thrower.facing
	events.append({"type": "grab", "x": victim.x, "y": 70 * SUB})


func _apply_ball(who: int) -> void:
	var owner := fighters[who]
	_apply_hit(who, data.move_ids["energy_ball"], owner.ball_dir, 0, false, true)
	owner.ball_on = 0


func _apply_hit(who: int, move_id: int, facing: int, move_frame: int, traded: bool, by_ball := false) -> void:
	var attacker := fighters[who]
	var victim := fighters[1 - who]
	var info := data.moves[move_id]
	var away := facing
	if victim.x != attacker.x and not by_ball:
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
		victim.vx = 0
		victim.set_state(Fighter.State.BLOCKSTUN)
	else:
		# Long combos do less damage and stun for less time.
		var scale := maxi(40, 100 - 10 * victim.combo)
		damage = _limit_damage(victim, info["damage"] * scale / 100)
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
	victim.health -= damage
	victim.hitstop = maxi(victim.hitstop, info["hitstop"])
	if not by_ball:
		if not traded:
			attacker.move_hit = 2 if blocked else 1
		attacker.hitstop = maxi(attacker.hitstop, info["hitstop"])
	# In the corner the attacker slides back instead of the victim.
	if not by_ball and absi(victim.x) >= WALL and signi(victim.x) == away and not attacker.is_airborne():
		attacker.push_vx = -away * push
		victim.push_vx = 0
	else:
		victim.push_vx = away * push

	var knocked_down: bool = victim.state == Fighter.State.LAUNCHED
	var spot_x := attacker.ball_x
	var spot_y := attacker.ball_y
	if not by_ball:
		var box := attacker.place_box(data.frame_hit[info["timeline"][move_frame - 1]][0])
		spot_x = box[0] + (box[2] if facing > 0 else 0)
		spot_y = box[1] + box[3] / 2
	events.append({"type": "block" if blocked else "hit", "attacker": who, "damage": damage,
		"combo": victim.combo, "move": info["name"], "knockdown": knocked_down,
		"has_advantage": info["stance"] != "air" and not knocked_down and not by_ball,
		"advantage": stun - recovery_left, "heavy": info["damage"] >= 80, "x": spot_x, "y": spot_y})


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
	if by_ko and round_winner != 2 and maxi(wins_1, wins_2) >= WINS_NEEDED:
		# The match is decided, but not over yet.
		match_winner = round_winner
		phase = Phase.FINISH
		phase_ticks = FINISH_TICKS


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


# --- The end of the match ------------------------------------------------------

## The loser gets up once more, dizzy. The winner can walk about, and the next new
## press of an attack button starts a finisher.
func _finish(input_1: int, input_2: int) -> void:
	var winner := fighters[match_winner]
	var loser := fighters[1 - match_winner]
	var bits := input_1 if match_winner == 0 else input_2
	var pressed := bits & ~finish_held
	finish_held = bits
	var walk := bits & (Bits.LEFT | Bits.RIGHT | Bits.UP | Bits.DOWN | Bits.BLOCK)
	_step(walk if match_winner == 0 else 0, walk if match_winner == 1 else 0)
	if loser.state == Fighter.State.KO:
		if loser.state_frame > 40:
			loser.set_state(Fighter.State.GETUP)
	elif loser.state == Fighter.State.GETUP:
		if loser.state_frame >= data.stats["getup_frames"]:
			loser.set_state(Fighter.State.DIZZY)
			loser.facing = 1 if winner.x > loser.x else -1
			events.append({"type": "finish"})
	elif loser.state == Fighter.State.DIZZY:
		phase_ticks -= 1
		if phase_ticks <= 0:
			_fall_down(loser)
			phase = Phase.MATCH_END
		elif winner.is_neutral():
			for button: int in FINISHERS:
				if pressed & [Bits.LIGHT, Bits.HEAVY, Bits.KICK][button]:
					_start_finisher(button)
					return


func _fall_down(loser: Fighter) -> void:
	loser.set_state(Fighter.State.LAUNCHED)
	loser.vx = -loser.facing * SUB
	loser.vy = 3 * SUB


func _start_finisher(which: int) -> void:
	finisher = which
	finisher_ticks = 0
	phase = Phase.FINISHER
	for f in fighters:
		f.ball_on = 0
		f.vx = 0
		f.push_vx = 0
		f.low = 0
	fighters[match_winner].set_state(Fighter.State.RUN)
	events.append({"type": "finisher", "which": which})


## Only the time is kept here. What it looks like is up to finisher_view.gd.
func _play_finisher() -> void:
	var winner := fighters[match_winner]
	var loser := fighters[1 - match_winner]
	winner.state_frame += 1
	loser.state_frame += 1
	if finisher_ticks > 0:
		finisher_ticks += 1
		if finisher_ticks > FINISHER_TICKS[finisher]:
			phase = Phase.MATCH_END
			winner.set_state(Fighter.State.WIN)
		return
	# The winner runs to the right place first.
	var side := 1 if winner.x > loser.x else -1
	var target := loser.x + side * FINISHER_GAP
	if absi(target) > WALL:
		target = loser.x - side * FINISHER_GAP
	if winner.x != target:
		var step := clampi(target - winner.x, -7 * SUB, 7 * SUB)
		winner.x += step
		winner.facing = signi(step)
		return
	winner.facing = 1 if loser.x > winner.x else -1
	loser.facing = -winner.facing
	winner.set_state(Fighter.State.IDLE)
	loser.set_state(Fighter.State.DIZZY)
	finisher_ticks = 1


# --- Saving, loading and comparing ------------------------------------------

const SAVED_PHASE := 1     # where the phase is in the list below


func save() -> PackedInt64Array:
	var out := PackedInt64Array([frame, phase, phase_ticks, time_left, round_number,
		wins_1, wins_2, round_winner, match_winner, finish_held, finisher, finisher_ticks])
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
	finish_held = s[9]
	finisher = s[10]
	finisher_ticks = s[11]
	var size := (s.size() - 12) / 2
	fighters[0].restore(s.slice(12, 12 + size))
	fighters[1].restore(s.slice(12 + size))


## One number that stands for the whole match state. If two matches ever differ,
## even by one unit of position, this number differs too.
func checksum() -> int:
	return sum_of(save())


static func sum_of(state: PackedInt64Array) -> int:
	var sum := 2166136261
	for value in state:
		sum = ((sum ^ (value & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
	return sum
