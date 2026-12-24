extends RefCounted
## The computer opponent. It presses the same buttons a person would, and it only
## sees the other fighter a moment late, the way a person's reactions work. The
## easy, medium and hard levels are the numbers in LEVELS.

const MatchSim := preload("res://scripts/core/match_sim.gd")
const Fighter := preload("res://scripts/core/fighter.gd")
const Bits := preload("res://scripts/core/input_bits.gd")
const S := Fighter.State
const PX := 256

const LEVEL_NAMES := ["EASY", "MEDIUM", "HARD"]
## react: ticks before it notices something (60 = 1 second)
## pause: longest wait between decisions, in ticks
## block, punish, combo, special, anti_air: chance to do it, 0 to 100
const LEVELS := [
	{"react": 19, "pause": 20, "block": 60, "punish": 42, "combo": 15, "special": 8, "anti_air": 15, "attack": 60},
	{"react": 14, "pause": 11, "block": 81, "punish": 74, "combo": 60, "special": 18, "anti_air": 60, "attack": 72},
	{"react": 12, "pause": 7, "block": 90, "punish": 90, "combo": 88, "special": 24, "anti_air": 80, "attack": 76},
]

# Relative directions, turned into left or right when they are pressed.
const FORWARD := 1 << 20
const BACK := 1 << 21
const L := Bits.LIGHT
const H := Bits.HEAVY
const K := Bits.KICK
const D := Bits.DOWN
const U := Bits.UP

const CHARGE := [[D, 3], [D | FORWARD, 2], [FORWARD, 1], [FORWARD | H, 2]]
const BALL := [[D, 3], [D | FORWARD, 2], [FORWARD, 1], [FORWARD | L, 2]]
const SLAM := [[D, 3], [D | BACK, 2], [BACK, 1], [BACK | H, 2]]

var me: int
var level: Dictionary
var rng := RandomNumberGenerator.new()
var memory: Array[Dictionary] = []   # what the opponent looked like, newest first
var plan: Array = []                 # [controls, ticks] still to press
var plan_is_move := false            # an attack in progress shouldn't be interrupted
var wait := 0
var judged_attack := -1              # the attack it already decided to block or not
var guard := 0                       # controls held while guarding
var guard_ticks := 0
var rest := 0                        # controls held while waiting: nothing, or a guard
var hit_back := false                # just blocked something, so it's their turn to be hit
var follow_up := false               # wants to continue into a combo if the hit lands


func _init(player_index: int, level_index: int, random_seed := 0) -> void:
	me = player_index
	level = LEVELS[level_index]
	if random_seed == 0:
		rng.randomize()
	else:
		rng.seed = random_seed


func chance(percent: int) -> bool:
	return rng.randi_range(1, 100) <= percent


## The controls to press this tick.
func read(sim: MatchSim) -> int:
	var mine := sim.fighters[me]
	var other := sim.fighters[1 - me]
	_remember(sim, other)
	if sim.phase == MatchSim.Phase.FINISH and sim.match_winner == me:
		# Looks at the dizzy loser for a second, and then picks something.
		return [L, H, K][rng.randi_range(0, 2)] if sim.phase_ticks < MatchSim.FINISH_TICKS - 60 and chance(4) else 0
	if sim.phase != MatchSim.Phase.FIGHT:
		plan.clear()
		return 0
	var seen: Dictionary = memory[mini(level["react"], memory.size() - 1)]
	var bits := _decide(sim, mine, seen)
	if bits & FORWARD:
		bits = bits & ~FORWARD | (Bits.RIGHT if mine.facing > 0 else Bits.LEFT)
	if bits & BACK:
		bits = bits & ~BACK | (Bits.LEFT if mine.facing > 0 else Bits.RIGHT)
	return bits


func _remember(sim: MatchSim, other: Fighter) -> void:
	var move_level := ""
	var left := 0
	if other.state == S.ATTACK:
		var info := other.data.moves[other.move]
		move_level = other.data.LEVELS[info["level"]]
		left = info["total"] - other.state_frame
	memory.push_front({"x": other.x, "y": other.y, "state": other.state, "move": other.move,
		"level": move_level, "left": left, "started": sim.frame - other.state_frame,
		"ball": other.ball_on == 1, "ball_x": other.ball_x, "ball_dir": other.ball_dir,
		"active": other.state == S.ATTACK and left > other.data.moves[other.move]["recovery"] if other.move >= 0 else false})
	if memory.size() > 40:
		memory.pop_back()


func _decide(sim: MatchSim, mine: Fighter, seen: Dictionary) -> int:
	var gap: int = absi(seen["x"] - mine.x) / PX
	if mine.state == S.HELD:
		# Try to break the throw, if quick enough.
		return L | H if chance(level["punish"] / 6) else 0
	if follow_up and mine.state == S.ATTACK and mine.move_hit != 0:
		_continue_combo(mine)
	if mine.state == S.BLOCKSTUN and not hit_back:
		hit_back = true
		guard_ticks = mini(guard_ticks, 4)
	elif mine.state == S.HITSTUN or mine.state == S.LAUNCHED:
		hit_back = false
		plan.clear()
		plan_is_move = false
	if hit_back and mine.is_neutral():
		# The block is over. A quick attack often beats whatever comes next.
		hit_back = false
		if chance(level["punish"]):
			guard_ticks = 0
			_hit_back(gap)
			return _next_step()
	if guard_ticks > 0 and not plan_is_move:
		guard_ticks -= 1
		if seen["state"] == S.ATTACK and seen["active"]:
			guard_ticks = maxi(guard_ticks, 3)
		return guard
	if not plan_is_move or plan.is_empty():
		if _notice_danger(sim, mine, seen, gap):
			return guard if guard_ticks > 0 else _next_step()
	if not plan.is_empty():
		return _next_step()
	plan_is_move = false
	if not (mine.is_neutral() or mine.state == S.RUN):
		return 0
	if wait > 0:
		wait -= 1
		return rest
	_choose(mine, seen, gap)
	return _next_step()


func _next_step() -> int:
	if plan.is_empty():
		return 0
	var step: Array = plan[0]
	if step[1] <= 1:
		plan.pop_front()
	else:
		plan[0] = [step[0], step[1] - 1]
	return step[0]


func _do(steps: Array, is_move := true) -> void:
	plan = steps.duplicate()
	plan_is_move = is_move
	follow_up = false
	wait = rng.randi_range(0, level["pause"])
	rest = 0
	if chance(level["block"]):
		rest = Bits.BLOCK | D if chance(35) else Bits.BLOCK


## Blocking, jumping over energy balls and hitting back at someone in the air.
func _notice_danger(_sim: MatchSim, mine: Fighter, seen: Dictionary, gap: int) -> bool:
	if not (mine.is_neutral() or mine.state == S.RUN or mine.state == S.BLOCKSTUN):
		return false
	if seen["ball"]:
		var ball_gap: int = (mine.x - seen["ball_x"]) * seen["ball_dir"] / PX - level["react"] * 4
		if ball_gap > -40 and ball_gap < 90 and judged_attack != -2:
			judged_attack = -2
			if chance(level["block"]):
				if ball_gap > 30 and chance(40):
					_do([[U | FORWARD, 3]], true)
				else:
					guard = Bits.BLOCK
					guard_ticks = 40
				return true
	elif judged_attack == -2:
		judged_attack = -1
	if seen["state"] == S.ATTACK and seen["started"] != judged_attack and gap < 125:
		judged_attack = seen["started"]
		if chance(level["block"]):
			guard = Bits.BLOCK
			# Lows have to be blocked crouching, jump kicks standing.
			if seen["level"] == "low" or (seen["level"] == "mid" and chance(25)):
				guard |= D
			guard_ticks = 14
			return true
	if seen["y"] > 50 * PX and gap < 85 and seen["state"] == S.JUMP and seen["started"] != judged_attack:
		judged_attack = seen["started"]
		if chance(level["anti_air"]):
			_do([[D, 1], [D | H, 3]])
			return true
	return false


func _hit_back(gap: int) -> void:
	if gap < 48 and chance(25):
		_do([[L | H, 2]])
	elif gap < 64:
		_do([[L, 2]])
		follow_up = chance(level["combo"])
	elif gap < 74:
		_do([[K, 2]])
	else:
		_do(CHARGE if chance(50) else [[FORWARD, 8]], chance(50))


func _continue_combo(mine: Fighter) -> void:
	follow_up = false
	if mine.move_hit == 2 and chance(60):
		return   # it was blocked: stop here most of the time
	var id: String = mine.data.moves[mine.move]["id"]
	if id == "light_punch":
		_do([[H, 2], [0, 2]] if chance(65) else [[K, 2]])
		follow_up = plan.size() == 2 and chance(level["combo"])
	elif id == "crouch_punch":
		_do([[D | K, 2]] if chance(50) else CHARGE)
	elif id == "heavy_punch":
		_do(CHARGE)


func _choose(mine: Fighter, seen: Dictionary, gap: int) -> void:
	if gap > 110:
		rest = 0
	var open: bool = seen["state"] == S.ATTACK and not seen["active"] and seen["left"] > level["react"] + 6
	if open and gap < 90 and chance(level["punish"]):
		_do([[L, 2]] if gap < 62 else CHARGE)
		follow_up = true
		return
	if not chance(level["attack"]):
		_move_about(gap)
		return
	if seen["state"] in [S.DOWN, S.GETUP]:
		_move_about(gap)
		return
	if gap > 230:
		if chance(level["special"]) and mine.ball_on == 0:
			_do(BALL)
		else:
			_do([[FORWARD, 3], [0, 2], [FORWARD, rng.randi_range(14, 34)]], false)
	elif gap > 88:
		var roll := rng.randi_range(1, 100)
		if roll <= level["special"]:
			_do(CHARGE if gap < 170 or mine.ball_on == 1 else BALL)
		elif roll <= level["special"] + 22 and gap < 170:
			# Jump in and kick on the way down.
			_do([[U | FORWARD, 5], [0, 22], [K, 2], [0, 12]])
		else:
			_do([[FORWARD, rng.randi_range(8, 24)]], false)
	else:
		_attack_close(seen, gap)


func _attack_close(seen: Dictionary, gap: int) -> void:
	var is_blocking: bool = seen["state"] in [S.BLOCK, S.BLOCKSTUN]
	var roll := rng.randi_range(1, 100)
	if gap < 48 and (roll <= 12 or is_blocking and chance(level["punish"])):
		_do([[L | H, 2]])
	elif is_blocking and chance(level["punish"] / 2):
		_do([[D, 1], [D | K, 2]] if gap < 72 else SLAM)
	elif roll <= 45 and gap < 66:
		_do([[L, 2]])
		follow_up = chance(level["combo"])
	elif roll <= 62:
		_do([[K, 2]])
	elif roll <= 72 and gap < 68:
		_do([[D, 1], [D | L, 2]])
		follow_up = chance(level["combo"])
	elif roll <= 82:
		_do([[D, 1], [D | K, 2]])
	elif roll <= 92:
		_do([[H, 2]])
		follow_up = chance(level["combo"])
	elif roll <= 96:
		_do(SLAM)
	else:
		_do([[BACK, rng.randi_range(8, 18)]], false)


func _move_about(gap: int) -> void:
	var roll := rng.randi_range(1, 100)
	if gap > 120 and roll < 60:
		_do([[FORWARD, rng.randi_range(8, 26)]], false)
	elif roll < 80:
		_do([[BACK, rng.randi_range(8, 20)]], false)
	elif roll < 88:
		_do([[D, rng.randi_range(8, 20)]], false)
	else:
		_do([[0, rng.randi_range(6, 24)]], false)
