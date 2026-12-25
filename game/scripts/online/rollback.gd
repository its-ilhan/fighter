extends RefCounted
## Keeps the same match running on two computers. Only the controls are sent.
##
## Each computer plays on without waiting: until the other player's controls arrive, it
## guesses that they are still pressing the same keys. When a guess turns out wrong, it goes
## back to that tick and plays the few ticks since then again, before anything is drawn.
## Nothing in here knows about networks or screens.

const MatchSim := preload("res://scripts/core/match_sim.gd")
const Replay := preload("res://scripts/core/replay.gd")

const FURTHEST := 9        # ticks it plays ahead of what it knows
const KEEP := 24           # ticks of the past that are kept
const CHECK_EVERY := 30    # ticks between two comparisons
## These change the pace of the match on screen, so they wait until they are certain.
const CERTAIN := ["ko", "time", "finish", "finisher"]

var sim: MatchSim
var me := 0
var delay := 2             # ticks between pressing a key and seeing it. Hides most of the lag
var tick := 0              # the next tick to play
var mine := PackedInt32Array()      # my controls for each tick
var theirs := PackedInt32Array()    # the other player's, as far as they are known
var events: Array[Dictionary] = []  # what is new since the last step, for the screen
var certain: Array[Dictionary] = []  # what is certain since the last step, for counting
var certain_phase := 0
var final_tick := -1       # the tick in which the match ended, once that is certain
var waiting := false       # the last step had to wait for the other computer
var broken := false        # the two matches are not the same any more: should never happen
var rollbacks := 0         # for the tests
var longest := 0
var waits := 0

var _states: Array = []         # the match as it was before each of the last ticks
var _guesses := PackedInt32Array()   # what was used for the other player in each tick
var _shown: Array = []          # the events of each of the last ticks that were shown
var _happened: Array = []       # the events of each of the last ticks, as they are known now
var _settled := 0               # ticks before this one can't change any more
var _my_checks := {}            # tick -> checksum
var _their_checks := {}
var _their_tick := 0
var _their_lead := 0.0
var _lead := 0.0
var _held_back := 0


func _init(match_sim: MatchSim, my_player: int, input_delay := 2) -> void:
	sim = match_sim
	me = my_player
	delay = input_delay
	_states.resize(KEEP)
	_shown.resize(KEEP)
	_happened.resize(KEEP)
	mine.resize(delay)           # nobody presses anything in the first ticks
	mine.fill(0)


## Plays one tick, if possible. "bits" are my controls right now.
func step(bits: int) -> bool:
	events.clear()
	certain.clear()
	waiting = false
	if final_tick >= 0:
		sim.tick(0, 0)               # only the winner's dance is left. Nobody controls that
		return true
	_correct()
	waiting = tick - theirs.size() >= FURTHEST
	if waiting:
		waits += 1
		_settle()
		return false
	if _held_back <= 0 and _too_early():
		_held_back = 12
		waiting = true
		_settle()
		return false
	_held_back -= 1
	if mine.size() <= tick + delay:
		mine.append(bits)
	_play(tick)
	tick += 1
	_settle()
	return true


## The match runs slightly faster on one computer than on the other. The one that is ahead
## waits for one tick now and then, so both have the same lag.
func _too_early() -> bool:
	return (_lead - _their_lead) / 2.0 > 0.9


func _their_input(at: int) -> int:
	if at < theirs.size():
		return theirs[at]
	return theirs[theirs.size() - 1] if not theirs.is_empty() else 0


func _play(at: int) -> void:
	_states[at % KEEP] = sim.save()
	var other := _their_input(at)
	if _guesses.size() <= at:
		_guesses.resize(at + 1)
		_shown[at % KEEP] = []
	_guesses[at] = other
	sim.tick(mine[at] if me == 0 else other, other if me == 0 else mine[at])
	_happened[at % KEEP] = sim.events.duplicate(true)
	for event: Dictionary in sim.events:
		var sign := _sign(event)
		if not event["type"] in CERTAIN and not _was_shown(sign, at):
			_shown[at % KEEP].append(sign)
			events.append(event.duplicate())


## Two events with the same sign are the same thing, also when it moved a little.
func _sign(event: Dictionary) -> String:
	return "%s %s %s" % [event["type"], event.get("attacker", ""), event.get("move", "")]


## After a wrong guess the same hit often happens again, a few ticks earlier or later.
func _was_shown(sign: String, at: int) -> bool:
	for near in range(maxi(0, at - 4), mini(at + 5, _guesses.size())):
		if sign in _shown[near % KEEP] and (near == at or tick > at):
			return true
	return false


## Looks for the first wrong guess, and plays again from there.
func _correct() -> void:
	var known := mini(theirs.size(), tick)
	for at in range(_settled, known):
		if _guesses[at] == theirs[at]:
			continue
		sim.restore(_states[at % KEEP])
		rollbacks += 1
		longest = maxi(longest, tick - at)
		for again in range(at, tick):
			_play(again)
		return


## Ticks for which both controls are known are final.
func _settle() -> void:
	var known := mini(theirs.size(), tick)
	while _settled < known and final_tick < 0:
		for event: Dictionary in _happened[_settled % KEEP]:
			certain.append(event)
			event["tick"] = _settled + 1
			if event["type"] in CERTAIN:
				events.append(event)
		_settled += 1
		var state: PackedInt64Array = _states[_settled % KEEP] if _settled < tick else sim.save()
		if _settled % CHECK_EVERY == 0:
			_my_checks[_settled] = MatchSim.sum_of(state)
			_compare(_settled)
		certain_phase = state[MatchSim.SAVED_PHASE]
		if certain_phase == MatchSim.Phase.MATCH_END:
			final_tick = _settled


func _compare(at: int) -> void:
	if _my_checks.has(at) and _their_checks.has(at):
		if _my_checks[at] != _their_checks[at]:
			broken = true
		for old: int in _my_checks.keys():
			if old < at:
				_my_checks.erase(old)
				_their_checks.erase(old)


# --- What goes over the line -------------------------------------------------------------
# Every message repeats all controls that the other side hasn't confirmed yet, so a lost
# message doesn't matter.

func message(known_by_them: int) -> PackedByteArray:
	var from := clampi(known_by_them, maxi(0, mine.size() - 60), mine.size())
	var count := mine.size() - from
	var checked := 0
	for at: int in _my_checks:
		checked = maxi(checked, at)
	var out := PackedByteArray()
	out.resize(23 + count * 2)
	out.encode_u32(0, from)
	out.encode_u8(4, count)
	out.encode_u32(5, theirs.size())
	out.encode_u32(9, tick)
	out.encode_s16(13, clampi(roundi(_lead * 16), -30000, 30000))
	out.encode_u32(15, checked)
	out.encode_u32(19, _my_checks.get(checked, 0))
	for i in count:
		out.encode_u16(23 + i * 2, mine[from + i])
	return out


## Takes in a message. Returns how many of my ticks the other side has, or -1 for nonsense.
func receive(data: PackedByteArray) -> int:
	if data.size() < 23 or data.size() != 23 + data.decode_u8(4) * 2:
		return -1
	var from := data.decode_u32(0)
	for i in data.decode_u8(4):
		if from + i == theirs.size() and theirs.size() < tick + 120:
			theirs.append(data.decode_u16(23 + i * 2) & 511)
	var their_tick := data.decode_u32(9)
	if their_tick >= _their_tick:
		_their_tick = their_tick
		_their_lead = data.decode_s16(13) / 16.0
		_lead = lerpf(_lead, tick - their_tick, 0.1)
		var checked := data.decode_u32(15)
		if checked > 0 and not _their_checks.has(checked):
			_their_checks[checked] = data.decode_u32(19)
			_compare(checked)
	return data.decode_u32(5)


## The whole match as a replay, for the results page and the video.
func to_replay() -> Replay:
	var replay := Replay.new()
	for at in final_tick if final_tick >= 0 else _settled:
		replay.record(mine[at] if me == 0 else theirs[at], theirs[at] if me == 0 else mine[at], 0)
	return replay
