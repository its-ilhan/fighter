extends SceneTree
## Checks the fighting rules without opening the game. Run it from the game folder:
##   godot --headless --path . --script res://tests/run_tests.gd

const MatchSim := preload("res://scripts/core/match_sim.gd")
const Fighter := preload("res://scripts/core/fighter.gd")
const FighterData := preload("res://scripts/core/fighter_data.gd")
const Replay := preload("res://scripts/core/replay.gd")
const Bits := preload("res://scripts/core/input_bits.gd")
const S := Fighter.State
const PX := 256

var data: FighterData
var passed := 0
var failed := 0


func _initialize() -> void:
	data = FighterData.new()
	check(data.load_fighter(), "fighter and move files load: %s" % [data.errors])
	if failed == 0:
		test_every_move_hits()
		test_frame_timing()
		test_blocking()
		test_combo()
		test_motion_and_buffer()
		test_trade_and_mirror()
		test_corner_and_sides()
		test_rounds()
		test_save_covers_everything()
		test_random_matches()
	print("\n%d checks passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


func check(ok: bool, what: String) -> void:
	if ok:
		passed += 1
		print("  ok    ", what)
	else:
		failed += 1
		printerr("  FAIL  ", what)


# --- Helpers

func new_fight(apart := 60) -> MatchSim:
	var sim := MatchSim.new(data)
	while sim.phase == MatchSim.Phase.INTRO:
		sim.tick(0, 0)
	sim.fighters[0].x = -apart * PX / 2
	sim.fighters[1].x = apart * PX / 2
	return sim


## Plays a list of [player 1 controls, player 2 controls, ticks]; returns events.
func play(sim: MatchSim, script: Array) -> Array:
	var seen := []
	for step: Array in script:
		for i in step[2]:
			sim.tick(step[0], step[1])
			for event in sim.events:
				var copy := event.duplicate()
				copy["frame"] = sim.frame
				seen.append(copy)
	return seen


# --- Tests

func test_every_move_hits() -> void:
	var D := Bits.DOWN
	var cases := {
		"Light Punch": [[Bits.LIGHT, 0, 1]], "Heavy Punch": [[Bits.HEAVY, 0, 1]],
		"Kick": [[Bits.KICK, 0, 1]], "Crouch Punch": [[D | Bits.LIGHT, 0, 1]],
		"Uppercut": [[D | Bits.HEAVY, 0, 1]], "Sweep": [[D | Bits.KICK, 0, 1]],
		"Jump Kick": [[Bits.UP, 0, 5], [0, 0, 20], [Bits.KICK, 0, 1]],
		"Lunge Punch": [[D, 0, 3], [D | Bits.RIGHT, 0, 3], [Bits.RIGHT | Bits.HEAVY, 0, 1]],
	}
	for wanted: String in cases:
		var sim := new_fight(48)
		var seen := play(sim, cases[wanted] + [[0, 0, 60]])
		var good: bool = seen.size() == 1 and seen[0]["type"] == "hit" and seen[0]["move"] == wanted
		var id: int = data.moves.find_custom(func(m: Dictionary) -> bool: return m["name"] == wanted)
		good = good and sim.fighters[1].health == 1000 - data.moves[id]["damage"]
		check(good, "%s hits once for %d damage" % [wanted, data.moves[id]["damage"]])
		play(sim, [[0, 0, 120]])
		check(sim.fighters[0].state == S.IDLE and sim.fighters[1].state == S.IDLE,
			"%s: both fighters return to standing" % wanted)


func test_frame_timing() -> void:
	for id: String in ["light_punch", "heavy_punch", "kick"]:
		var move: Dictionary = data.moves[data.move_ids[id]]
		var button: int = {"light_punch": Bits.LIGHT, "heavy_punch": Bits.HEAVY, "kick": Bits.KICK}[id]
		var sim := new_fight(48)
		var start := sim.frame
		var seen := play(sim, [[button, 0, 1], [0, 0, 40]])
		check(seen[0]["frame"] - start == move["startup"] + 1, "%s hits on tick %d" % [id, move["startup"] + 1])
		# Measure who can act first and compare with the number the game shows.
		sim = new_fight(48)
		play(sim, [[button, 0, 1]])
		var free := [0, 0]
		for i in 80:
			sim.tick(0, 0)
			for p in 2:
				var busy := not sim.fighters[p].is_neutral()
				if busy:
					free[p] = sim.frame + 1
		check(free[0] - free[1] == -seen[0]["advantage"], "%s: shown advantage %+d is real" % [id, seen[0]["advantage"]])


func test_blocking() -> void:
	var B := Bits.BLOCK
	var D := Bits.DOWN
	var jump := [[Bits.UP, 0, 5], [0, 0, 20], [Bits.KICK, 0, 1], [0, 0, 40]]
	var cases := [
		["standing block stops a kick", [[Bits.KICK, B, 1], [0, B, 40]], "block"],
		["standing block loses to a sweep", [[D | Bits.KICK, B, 1], [0, B, 40]], "hit"],
		["crouching block stops a sweep", [[D | Bits.KICK, B | D, 1], [0, B | D, 40]], "block"],
		["crouching block loses to a jump kick", jump.map(func(s: Array) -> Array: return [s[0], B | D, s[2]]), "hit"],
		["standing block stops a jump kick", jump.map(func(s: Array) -> Array: return [s[0], B, s[2]]), "block"],
	]
	for case: Array in cases:
		var seen := play(new_fight(48), case[1])
		check(seen.size() == 1 and seen[0]["type"] == case[2], case[0])
	var sim := new_fight(60)
	var ducked := play(sim, [[0, D, 5], [Bits.LIGHT, D, 1], [0, D, 30]])
	check(ducked.is_empty(), "crouching ducks under a light punch")


func test_combo() -> void:
	var sim := new_fight(48)
	var seen := play(sim, [[Bits.LIGHT, 0, 1], [0, 0, 5], [Bits.HEAVY, 0, 1], [Bits.DOWN, 0, 4],
		[Bits.DOWN | Bits.RIGHT, 0, 4], [Bits.RIGHT, 0, 4], [Bits.RIGHT | Bits.HEAVY, 0, 1], [0, 0, 60]])
	var hits := seen.map(func(e: Dictionary) -> int: return e.get("combo", 0))
	check(hits == [1, 2, 3], "light, heavy, lunge is a 3-hit combo: %s" % [hits])


func test_motion_and_buffer() -> void:
	# Player 2 faces left, so forward is left.
	var sim := new_fight(100)
	play(sim, [[0, Bits.DOWN, 3], [0, Bits.DOWN | Bits.LEFT, 3], [0, Bits.LEFT | Bits.LIGHT, 1]])
	check(sim.fighters[1].move == data.move_ids["lunge_punch"], "the lunge motion is mirrored for player 2")
	sim = new_fight(300)
	play(sim, [[Bits.LIGHT, 0, 1], [0, 0, 10], [Bits.KICK, 0, 1], [0, 0, 4]])
	check(sim.fighters[0].move == data.move_ids["kick"], "a button pressed slightly early still comes out")
	sim = new_fight(300)
	play(sim, [[Bits.LIGHT, 0, 60]])
	check(sim.fighters[0].state == S.IDLE, "holding a button attacks only once")


func test_trade_and_mirror() -> void:
	var seen := play(new_fight(48), [[Bits.KICK, Bits.KICK, 1], [0, 0, 20]])
	check(seen.size() == 2, "two kicks on the same tick hit each other")
	# Mirrored controls must give a perfectly mirrored match: no side is favoured.
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	var same := true
	for round_index in 6:
		var sim := MatchSim.new(data)
		var bits := 0
		for i in 2500:
			if rng.randi() % 5 == 0:
				bits = Bits.clean(rng.randi() & 255)
			var flipped := bits & ~(Bits.LEFT | Bits.RIGHT)
			if bits & Bits.LEFT:
				flipped |= Bits.RIGHT
			if bits & Bits.RIGHT:
				flipped |= Bits.LEFT
			sim.tick(bits, flipped)
			var a := sim.fighters[0]
			var b := sim.fighters[1]
			same = same and a.x == -b.x and a.y == b.y and a.health == b.health and a.state == b.state
	check(same, "both sides play exactly the same (15000 mirrored ticks)")


func test_corner_and_sides() -> void:
	var sim := new_fight(48)
	sim.fighters[1].x = MatchSim.WALL
	sim.fighters[0].x = MatchSim.WALL - 48 * PX
	var before := sim.fighters[0].x
	play(sim, [[Bits.KICK, 0, 1], [0, 0, 40]])
	check(sim.fighters[1].x == MatchSim.WALL and sim.fighters[0].x < before, "in the corner the attacker slides back")
	sim = new_fight(50)
	play(sim, [[Bits.UP | Bits.RIGHT, 0, 6], [Bits.RIGHT, 0, 40], [0, 0, 30]])
	check(sim.fighters[0].x > sim.fighters[1].x and sim.fighters[0].facing == -1 and sim.fighters[1].facing == 1,
		"after jumping over, both turn around")


func test_rounds() -> void:
	var sim := new_fight(48)
	var guard := 0
	while sim.phase != MatchSim.Phase.MATCH_END and guard < 20000:
		guard += 1
		var close := absi(sim.fighters[0].x - sim.fighters[1].x) < 70 * PX
		var bits := Bits.KICK if close and guard % 30 == 0 else (0 if close else Bits.RIGHT)
		sim.tick(bits, 0)
	check(sim.match_winner == 0 and sim.wins_1 == 2 and sim.wins_2 == 0, "winning two rounds wins the match")
	check(sim.fighters[0].state == S.WIN or sim.fighters[0].state == S.IDLE, "the winner is standing")
	sim = new_fight(300)
	play(sim, [[0, 0, 99 * 60]])
	check(sim.phase == MatchSim.Phase.ROUND_END and sim.round_winner == 2, "time up with equal health is a draw")
	sim = new_fight(48)
	play(sim, [[Bits.KICK, 0, 1], [0, 0, 99 * 60]])
	check(sim.round_winner == 0, "time up: more health wins")


## If someone adds a new variable but forgets to save it, this fails.
func test_save_covers_everything() -> void:
	var fighter := Fighter.new(data)
	var ints := 0
	for property in fighter.get_property_list():
		if property["usage"] & PROPERTY_USAGE_SCRIPT_VARIABLE and property["type"] == TYPE_INT:
			ints += 1
			fighter.set(property["name"], 1000 + ints)
	var other := Fighter.new(data)
	other.restore(fighter.save())
	var complete := true
	for property in fighter.get_property_list():
		if property["usage"] & PROPERTY_USAGE_SCRIPT_VARIABLE and property["type"] == TYPE_INT:
			complete = complete and other.get(property["name"]) == fighter.get(property["name"])
	check(complete and ints > 20, "every fighter value is saved (%d values)" % ints)


## Two random players mash buttons through whole matches. Checks replays,
## rewinding, and that nothing ever leaves the stage, gets stuck or loops.
func test_random_matches() -> void:
	var replays_ok := true
	var rewind_ok := true
	var sane := true
	var finished := 0
	var ticks := 0
	var longest_combo := 0
	var used := {}
	var began := Time.get_ticks_msec()
	for game in 12:
		var rng := RandomNumberGenerator.new()
		rng.seed = 100 + game
		var sim := MatchSim.new(data)
		var replay := Replay.new()
		var bits := [0, 0]
		var stuck := [0, 0]
		while sim.phase != MatchSim.Phase.MATCH_END and replay.size() < 40000:
			for p in 2:
				if rng.randi() % 7 == 0:
					bits[p] = rng.randi() & 255
					if rng.randi() % 3 != 0:
						bits[p] &= ~Bits.BLOCK
					# Walk towards the other fighter most of the time.
					if rng.randi() % 3 != 0:
						bits[p] &= ~(Bits.LEFT | Bits.RIGHT)
						bits[p] |= Bits.RIGHT if sim.fighters[p].x < sim.fighters[1 - p].x else Bits.LEFT
			if replay.size() % 400 == 200:
				rewind_ok = rewind_ok and _rewind_matches(sim, bits)
			sim.tick(bits[0], bits[1])
			replay.record(bits[0], bits[1], sim.checksum())
			for event in sim.events:
				longest_combo = maxi(longest_combo, event.get("combo", 0))
				if event.has("move"):
					used[event["move"]] = true
			for p in 2:
				var f := sim.fighters[p]
				stuck[p] = 0 if f.state <= S.BLOCK or f.state >= S.KO else stuck[p] + 1
				sane = sane and absi(f.x) <= MatchSim.WALL and f.y >= 0 and f.y < 260 * PX
				sane = sane and f.health >= 0 and f.health <= 1000 and stuck[p] < 900
			sane = sane and absi(sim.fighters[0].x - sim.fighters[1].x) <= MatchSim.MAX_APART
		if sim.phase == MatchSim.Phase.MATCH_END:
			finished += 1
		ticks += replay.size()
		replays_ok = replays_ok and replay.find_mismatch(data) == -1
	check(replays_ok, "REPLAY TEST: 12 random matches replay identically (%d ticks)" % ticks)
	check(rewind_ok, "rewinding 10 ticks and replaying them gives the same match")
	check(sane, "nobody leaves the stage or gets stuck")
	check(finished == 12, "all 12 matches reached a winner")
	check(used.size() == data.moves.size(), "all %d moves were used" % data.moves.size())
	check(longest_combo <= 8, "no endless combos (longest was %d hits)" % longest_combo)
	print("        speed: %.3f ms per tick" % ((Time.get_ticks_msec() - began) / (ticks * 2.0)))


func _rewind_matches(sim: MatchSim, bits: Array) -> bool:
	var saved := sim.save()
	for i in 10:
		sim.tick(bits[0], bits[1])
	var first := sim.checksum()
	sim.restore(saved)
	for i in 10:
		sim.tick(bits[0], bits[1])
	var second := sim.checksum()
	sim.restore(saved)
	return first == second and sim.save() == saved
