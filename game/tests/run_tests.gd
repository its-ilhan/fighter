extends SceneTree
## Checks the fighting rules without opening the game. Run it from the game folder:
##   godot --headless --path . --script res://tests/run_tests.gd

const MatchSim := preload("res://scripts/core/match_sim.gd")
const Fighter := preload("res://scripts/core/fighter.gd")
const FighterData := preload("res://scripts/core/fighter_data.gd")
const Replay := preload("res://scripts/core/replay.gd")
const Bits := preload("res://scripts/core/input_bits.gd")
const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const FighterSkin := preload("res://scripts/view/fighter_skin.gd")
const FighterView := preload("res://scripts/view/fighter_view.gd")
const FinisherView := preload("res://scripts/view/finisher_view.gd")
const Stages := preload("res://scripts/view/stages.gd")
const Sound := preload("res://scripts/app/sound.gd")
const Settings := preload("res://scripts/app/settings.gd")
const Lang := preload("res://scripts/app/lang.gd")
const Ui := preload("res://scripts/app/ui.gd")
const Online := preload("res://scripts/online/online.gd")
const S := Fighter.State
const PX := 256

var data: FighterData
var passed := 0
var failed := 0


func _initialize() -> void:
	data = FighterData.new()
	check(data.load_fighter(), "fighter and move files load: %s" % [data.errors])
	if failed == 0:
		test_files_match()
		test_every_move_hits()
		test_frame_timing()
		test_blocking()
		test_combo()
		test_motion_and_buffer()
		test_special_moves()
		test_trade_and_mirror()
		test_corner_and_sides()
		test_rounds()
		test_save_covers_everything()
		test_running()
		test_throws()
		test_energy_balls()
		test_training()
		test_random_matches()
		test_finishers()
		test_locations()
		test_sounds()
		test_language()
		test_saved_fighters()
		test_sent_fighters()
		await test_mouse()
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

func test_files_match() -> void:
	var sprites: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://art/mannequin/frames.json"))["frames"]
	var missing := []
	for frame_name in data.frame_names:
		if not sprites.has(frame_name):
			missing.append(frame_name)
	check(missing.is_empty() and sprites.size() == data.frame_names.size(), "all %d frames have a picture and hitboxes %s" % [sprites.size(), missing])
	var silent := []
	for move in data.moves:
		var frame_id: int = move["timeline"][move["startup"]]
		if data.frame_hit[frame_id].is_empty() and not move["shoots"] and not move["id"] in ["throw", "taunt"]:
			silent.append(move["id"])
	check(silent.is_empty(), "every attack has a red box when it hits %s" % [silent])
	const Settings := preload("res://scripts/app/settings.gd")
	Settings.set_key(0, 4, KEY_K)
	check(Settings.keys[0][4] == KEY_K and Settings.keys[1][4] == KEY_F, "taking a key that is in use swaps the two")
	Settings.reset_controls()
	check(Settings.keys[0][4] == KEY_F and Settings.keys[1][4] == KEY_K, "controls can be reset")


func test_every_move_hits() -> void:
	var D := Bits.DOWN
	var cases := {
		"Light Punch": [[Bits.LIGHT, 0, 1]], "Heavy Punch": [[Bits.HEAVY, 0, 1]],
		"Kick": [[Bits.KICK, 0, 1]], "Crouch Punch": [[D | Bits.LIGHT, 0, 1]],
		"Uppercut": [[D | Bits.HEAVY, 0, 1]], "Sweep": [[D | Bits.KICK, 0, 1]],
		"Jump Kick": [[Bits.UP, 0, 5], [0, 0, 20], [Bits.KICK, 0, 1]],
		"Charge": [[D, 0, 3], [D | Bits.RIGHT, 0, 3], [Bits.RIGHT | Bits.HEAVY, 0, 1]],
		"Energy Ball": [[D, 0, 3], [D | Bits.RIGHT, 0, 3], [Bits.RIGHT | Bits.LIGHT, 0, 1]],
		"Ground Slam": [[D, 0, 3], [D | Bits.LEFT, 0, 3], [Bits.LEFT | Bits.HEAVY, 0, 1]],
		"Throw": [[Bits.LIGHT, 0, 2], [Bits.LIGHT | Bits.HEAVY, 0, 1]],
	}
	for wanted: String in cases:
		var sim := new_fight(48)
		var seen := play(sim, cases[wanted] + [[0, 0, 60]])
		seen = seen.filter(func(e: Dictionary) -> bool: return e["type"] != "grab")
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
	var guard := new_fight(200)
	var start := guard.fighters[0].x
	play(guard, [[B | Bits.RIGHT, 0, 30]])
	var forward := guard.fighters[0].x - start
	play(guard, [[B | Bits.LEFT, 0, 60]])
	check(forward == 30 * data.stats["walk_block"] and guard.fighters[0].x == start - forward,
		"standing block can walk slowly both ways")
	start = guard.fighters[0].x
	play(guard, [[B | D | Bits.RIGHT, 0, 30]])
	check(guard.fighters[0].x == start, "crouching block stays in place")
	var walking := play(new_fight(70), [[Bits.KICK, B | Bits.LEFT, 1], [0, B | Bits.LEFT, 40]])
	check(walking.size() == 1 and walking[0]["type"] == "block", "walking while blocking still blocks")
	var sim := new_fight(60)
	var ducked := play(sim, [[0, D, 5], [Bits.LIGHT, D, 1], [0, D, 30]])
	check(ducked.is_empty(), "crouching ducks under a light punch")


func test_combo() -> void:
	var sim := new_fight(48)
	var seen := play(sim, [[Bits.LIGHT, 0, 1], [0, 0, 5], [Bits.HEAVY, 0, 1], [Bits.DOWN, 0, 4],
		[Bits.DOWN | Bits.RIGHT, 0, 4], [Bits.RIGHT, 0, 4], [Bits.RIGHT | Bits.HEAVY, 0, 1], [0, 0, 60]])
	var hits := seen.map(func(e: Dictionary) -> int: return e.get("combo", 0))
	check(hits == [1, 2, 3], "light, heavy, charge is a 3-hit combo: %s" % [hits])


func test_motion_and_buffer() -> void:
	# Player 2 faces left, so forward is left.
	var sim := new_fight(100)
	play(sim, [[0, Bits.DOWN, 3], [0, Bits.DOWN | Bits.LEFT, 3], [0, Bits.LEFT | Bits.HEAVY, 1]])
	check(sim.fighters[1].move == data.move_ids["charge"], "the charge motion is mirrored for player 2")
	sim = new_fight(300)
	play(sim, [[Bits.LIGHT, 0, 1], [0, 0, 10], [Bits.KICK, 0, 1], [0, 0, 4]])
	check(sim.fighters[0].move == data.move_ids["kick"], "a button pressed slightly early still comes out")
	sim = new_fight(300)
	play(sim, [[Bits.LIGHT, 0, 60]])
	check(sim.fighters[0].state == S.IDLE, "holding a button attacks only once")


## Every way that people press "down, forward, button" on a keyboard, one tick at a time.
## d = down, f = forward (or back), b = the button, and how long each step lasts.
const WAYS := {
	"tapping one by one": [["d", 5], ["", 3], ["f", 5], ["", 3], ["b", 4]],
	"tapping slowly": [["d", 8], ["", 7], ["f", 8], ["", 6], ["b", 5]],
	"holding every key": [["d", 7], ["df", 7], ["dfb", 5]],
	"rolling": [["d", 6], ["df", 4], ["f", 5], ["fb", 5]],
	"rolling slowly": [["d", 13], ["df", 6], ["f", 8], ["fb", 5]],
	"a perfect roll": [["d", 3], ["df", 2], ["f", 1], ["fb", 4]],
	"no overlap": [["d", 6], ["f", 6], ["fb", 4]],
	"forward and button together": [["d", 8], ["dfb", 5]],
	"the button a bit early": [["d", 6], ["", 2], ["b", 3], ["fb", 4]],
	"the button early, down held": [["d", 6], ["db", 4], ["dfb", 4]],
	"while walking": [["f", 18], ["df", 5], ["f", 4], ["fb", 4]],
}


func test_special_moves() -> void:
	for want: Array in [["energy_ball", 1, Bits.LIGHT], ["charge", 1, Bits.HEAVY], ["ground_slam", -1, Bits.LIGHT], ["ground_slam", -1, Bits.HEAVY]]:
		var wrong := []
		for way: String in WAYS:
			for who in 2:
				for side in [1, -1]:
					var sim := new_fight(300)
					sim.fighters[0].x *= side if who == 0 else -side
					sim.fighters[1].x *= side if who == 0 else -side
					sim.tick(0, 0)
					var ahead: int = Bits.RIGHT if side * want[1] > 0 else Bits.LEFT
					var came := ""
					for step: Array in WAYS[way] + [["", 12]]:
						var bits: int = (Bits.DOWN if "d" in step[0] else 0) | (ahead if "f" in step[0] else 0) | (want[2] if "b" in step[0] else 0)
						for i: int in step[1]:
							sim.tick(bits if who == 0 else 0, bits if who == 1 else 0)
							if sim.fighters[who].move >= 0:
								came = data.moves[sim.fighters[who].move]["id"]
					if came != want[0]:
						wrong.append("%s (player %d, side %d): %s" % [way, who + 1, side, came])
		check(wrong.is_empty(), "%s with %s works in all %d ways of pressing: %s" % [want[0], "light" if want[2] == Bits.LIGHT else "heavy", WAYS.size(), wrong])
	# And the plain moves have to stay what they are.
	var plain := {"crouch_punch": [[Bits.DOWN, 12], [Bits.DOWN | Bits.LIGHT, 3]], "uppercut": [[Bits.DOWN, 3], [Bits.DOWN | Bits.HEAVY, 3]],
		"light_punch": [[Bits.RIGHT, 20], [Bits.RIGHT | Bits.LIGHT, 3]], "heavy_punch": [[Bits.LEFT, 20], [Bits.LEFT | Bits.HEAVY, 3]],
		"sweep": [[Bits.DOWN, 3], [Bits.DOWN | Bits.KICK, 3]], "kick": [[Bits.KICK, 3]]}
	plain["crouch_punch "] = [[Bits.RIGHT, 20], [Bits.RIGHT | Bits.DOWN, 3], [Bits.RIGHT | Bits.DOWN | Bits.LIGHT, 3]]
	plain["light_punch "] = [[Bits.DOWN, 20], [0, 24], [Bits.RIGHT, 4], [Bits.RIGHT | Bits.LIGHT, 3]]
	plain["throw"] = [[Bits.LIGHT | Bits.HEAVY, 2]]
	plain["taunt"] = [[Bits.TAUNT, 2]]
	plain["jump_kick"] = [[Bits.UP, 12], [Bits.KICK, 2]]
	var wrong := []
	for id: String in plain:
		var sim := new_fight(300)
		play(sim, plain[id].map(func(step: Array) -> Array: return [step[0], 0, step[1]]) + [[0, 0, 4]])
		var came: String = data.moves[sim.fighters[0].move]["id"] if sim.fighters[0].move >= 0 else ""
		if came != id.strip_edges():
			wrong.append("%s gave %s" % [id, came])
	check(wrong.is_empty(), "the other moves are never mistaken for a special move: %s" % [wrong])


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


func test_running() -> void:
	var R := Bits.RIGHT
	var sim := new_fight(300)
	play(sim, [[R, 0, 3], [0, 0, 3], [R, 0, 10]])
	check(sim.fighters[0].state == S.RUN, "double-tap forward runs")
	play(sim, [[R | Bits.KICK, 0, 1]])
	check(sim.fighters[0].move == data.move_ids["kick"], "a run can go straight into an attack")
	sim = new_fight(300)
	play(sim, [[R, 0, 3], [0, 0, 20], [R, 0, 10]])
	check(sim.fighters[0].state == S.WALK_F, "two slow taps only walk")


func test_throws() -> void:
	var both := Bits.LIGHT | Bits.HEAVY
	var sim := new_fight(44)
	var seen := play(sim, [[both, Bits.BLOCK, 1], [0, Bits.BLOCK, 80]])
	check(sim.fighters[1].health == 880, "a throw beats blocking")
	sim = new_fight(44)
	seen = play(sim, [[both, 0, 1], [0, 0, 8], [0, both, 1], [0, 0, 60]])
	check(seen.any(func(e: Dictionary) -> bool: return e["type"] == "escape") and sim.fighters[1].health == 1000,
		"pressing throw in time breaks free")
	sim = new_fight(44)
	seen = play(sim, [[both, both, 1], [0, 0, 60]])
	check(seen.size() == 1 and seen[0]["type"] == "escape", "two throws at once cancel out")
	sim = new_fight(44)
	play(sim, [[both, Bits.UP, 1], [0, Bits.UP, 60]])
	check(sim.fighters[1].health == 1000, "jumping avoids a throw")
	sim = new_fight(44)
	sim.fighters[1].health = 100
	play(sim, [[both, 0, 1], [0, 0, 120]])
	check(sim.round_winner == 0 and sim.fighters[1].state == S.KO, "a throw can win the round")


func test_energy_balls() -> void:
	var D := Bits.DOWN
	var R := Bits.RIGHT
	var L := Bits.LEFT
	var shoot := [[D, 0, 3], [D | R, 0, 3], [R | Bits.LIGHT, 0, 1]]
	var sim := new_fight(300)
	play(sim, shoot + [[0, 0, 120]])
	check(sim.fighters[1].health == 930 and sim.fighters[0].ball_on == 0, "an energy ball hits from far away")
	sim = new_fight(300)
	play(sim, shoot + [[0, Bits.BLOCK, 120]])
	check(sim.fighters[1].health == 988, "blocking it takes only chip damage")
	sim = new_fight(300)
	play(sim, shoot + [[0, 0, 44], [0, Bits.UP, 1], [0, 0, 90]])
	check(sim.fighters[1].health == 1000, "it can be jumped over")
	sim = new_fight(300)
	var seen := play(sim, [[D, D, 3], [D | R, D | L, 3], [R | Bits.LIGHT, L | Bits.LIGHT, 1], [0, 0, 120]])
	check(seen.size() == 1 and seen[0]["type"] == "clash", "two energy balls destroy each other")
	sim = new_fight(400)
	play(sim, shoot + [[0, 0, 40]] + shoot + [[0, 0, 2]])
	check(sim.fighters[0].move != data.move_ids["energy_ball"], "only one energy ball at a time")


func test_training() -> void:
	var sim := MatchSim.new(data, true)
	while sim.phase == MatchSim.Phase.INTRO:
		sim.tick(0, 0)
	sim.fighters[0].x = -24 * PX
	sim.fighters[1].x = 24 * PX
	sim.fighters[1].health = 50
	play(sim, [[Bits.KICK, 0, 1], [0, 0, 20]])
	check(sim.fighters[1].health == 1 and sim.phase == MatchSim.Phase.FIGHT, "training: nobody is knocked out")
	play(sim, [[0, 0, 200]])
	check(sim.fighters[1].health == 1000 and sim.time_left == 99 * 60, "training: health comes back, no timer")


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
	check(complete and ints >= 30, "every fighter value is saved (%d values)" % ints)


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
		var planned := [[], []]
		while sim.phase != MatchSim.Phase.MATCH_END and replay.size() < 40000:
			for p in 2:
				if not planned[p].is_empty():
					bits[p] = planned[p].pop_front()
				elif rng.randi() % 90 == 0:
					# Roll a special move.
					var ahead := Bits.RIGHT if sim.fighters[p].facing > 0 else Bits.LEFT
					if rng.randi() % 3 == 0:
						ahead ^= Bits.LEFT | Bits.RIGHT
					var button := Bits.LIGHT if rng.randi() % 2 == 0 else Bits.HEAVY
					planned[p] = [Bits.DOWN, Bits.DOWN, Bits.DOWN | ahead, Bits.DOWN | ahead, ahead, ahead | button]
				elif rng.randi() % 7 == 0:
					bits[p] = rng.randi() & 511
					if rng.randi() % 4 != 0:
						bits[p] &= ~Bits.TAUNT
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
			sane = sane and (sim.fighters[0].state == S.THROWING) == (sim.fighters[1].state == S.HELD or sim.fighters[0].state_frame > Fighter.THROW_HOLD and sim.fighters[0].state == S.THROWING)
			sane = sane and absi(sim.fighters[0].x - sim.fighters[1].x) <= MatchSim.MAX_APART
		if sim.phase == MatchSim.Phase.MATCH_END:
			finished += 1
		ticks += replay.size()
		replays_ok = replays_ok and replay.find_mismatch(data) == -1
	check(replays_ok, "REPLAY TEST: 12 random matches replay identically (%d ticks)" % ticks)
	check(rewind_ok, "rewinding 10 ticks and replaying them gives the same match")
	check(sane, "nobody leaves the stage or gets stuck")
	check(finished == 12, "all 12 matches reached a winner")
	check(used.size() == data.moves.size() - 1, "every attack landed at least once (%d)" % used.size())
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


## Player 1 needs one more round, and player 2 has almost no health left.
func _last_hit(x := 0) -> MatchSim:
	var sim := new_fight(48)
	sim.wins_1 = 1
	sim.fighters[1].health = 5
	sim.fighters[0].x += x * PX
	sim.fighters[1].x += x * PX
	play(sim, [[Bits.KICK, 0, 1], [0, 0, 30]])
	return sim


func test_finishers() -> void:
	var sim := _last_hit()
	check(sim.phase == MatchSim.Phase.FINISH and sim.match_winner == 0 and sim.wins_1 == 2, "the last knockout gives time for a finisher")
	var seen := play(sim, [[0, 0, 130]])
	check(sim.fighters[1].state == S.DIZZY and seen.any(func(e: Dictionary) -> bool: return e["type"] == "finish"), "the loser gets up, dizzy")
	play(sim, [[0, Bits.LIGHT, 1], [0, 0, 2]])
	check(sim.phase == MatchSim.Phase.FINISH, "the loser can't press anything")
	var good := true
	for x: int in [0, 380, -400]:
		for button in 3:
			sim = _last_hit(x)
			var bits: int = [Bits.LIGHT, Bits.HEAVY, Bits.KICK][button]
			# Holding the button from before doesn't count, a new press does.
			play(sim, [[bits, 0, 140]])
			good = good and sim.phase == MatchSim.Phase.FINISH and sim.fighters[1].state == S.DIZZY
			play(sim, [[Bits.LEFT, 0, 40], [0, 0, 1], [bits, 0, 1]])
			good = good and sim.phase == MatchSim.Phase.FINISHER and sim.finisher == button
			var walk := 0
			while sim.finisher_ticks == 0 and walk < 200:
				sim.tick(0, 0)
				walk += 1
			good = good and absi(sim.fighters[0].x - sim.fighters[1].x) == MatchSim.FINISHER_GAP and _rewind_matches(sim, [0, 0])
			good = good and sim.fighters[0].facing == signi(sim.fighters[1].x - sim.fighters[0].x)
			play(sim, [[0, 0, MatchSim.FINISHER_TICKS[button] + 5]])
			good = good and sim.phase == MatchSim.Phase.MATCH_END and sim.fighters[0].state == S.WIN
	check(good, "all three finishers play from any place, also next to a wall")
	sim = _last_hit()
	play(sim, [[0, 0, 130 + MatchSim.FINISH_TICKS + 60]])
	check(sim.phase == MatchSim.Phase.MATCH_END and sim.finisher == -1 and sim.fighters[1].state == S.KO, "without a choice the loser just falls over")
	sim = new_fight(300)
	sim.wins_2 = 1
	sim.fighters[0].health = 500
	sim.time_left = 3
	play(sim, [[0, 0, 200]])
	check(sim.phase == MatchSim.Phase.MATCH_END and sim.match_winner == 1, "winning by time has no finisher")
	sim = new_fight(48)
	sim.fighters[1].health = 5
	play(sim, [[Bits.KICK, 0, 1], [0, 0, 40]])
	check(sim.phase == MatchSim.Phase.ROUND_END, "the first round has no finisher")


func test_locations() -> void:
	var good := true
	for id: String in Stages.ORDER:
		var stage := Stages.stage(id)
		good = good and stage["items"].size() > 4 and Stages.small(id) != null and stage["music"] in Sound.MUSIC
		good = good and FinisherView.NOISES.has(stage["finisher"]) and FinisherView.TITLES.has(stage["finisher"])
	for image: String in Stages.open()["images"]:
		var info: Dictionary = Stages.open()["images"][image]
		var texture := Stages.texture(image)
		good = good and texture != null and texture.get_size() == Vector2(info["size"][0] * info["frames"], info["size"][1]) * 2
	check(good, "all %d locations have their pictures, music and finisher" % Stages.ORDER.size())


func test_sounds() -> void:
	var good := true
	for sound_name: String in Sound.NAMES:
		for i in Sound.NAMES[sound_name]:
			good = good and ResourceLoader.exists("res://audio/%s%s.wav" % [sound_name, "" if i == 0 else "_%d" % (i + 1)])
	for piece: String in Sound.MUSIC:
		good = good and ResourceLoader.exists("res://audio/music/%s.ogg" % piece)
	for kind: String in FinisherView.NOISES:
		for sound_name: String in FinisherView.NOISES[kind].values():
			good = good and Sound.NAMES.has(sound_name)
	check(good, "every sound and piece of music is there")


func test_language() -> void:
	Settings.bangla = true
	check(Lang.t("ROUND 2") == "রাউন্ড ২" and Lang.t("< FEMALE >") == "< মেয়ে >" and Lang.t("99") == "৯৯", "names and numbers inside a Bangla text")
	check(Lang.t("KARIM WINS!") == "KARIM জিতেছে!" and Lang.t("KARIM") == "KARIM", "a player's name stays as it is")
	var unknown := ""
	var words := " ".join(Lang.WORDS.values()) + " ".join(Lang.PATTERNS.map(func(p: Array) -> String: return p[1]))
	for letter in words:
		if not Ui.BANGLA.has_char(letter.unicode_at(0)) and not Ui.BANGLA_LATIN.has_char(letter.unicode_at(0)) and not letter in unknown:
			unknown += letter
	check(unknown == "", "the font has every letter: " + unknown)
	Settings.bangla = false
	check(Lang.t("ROUND 2") == "ROUND 2", "English stays English")


## Saves, renames and deletes a fighter, using the mannequin's own pictures.
func test_saved_fighters() -> void:
	var before := AvatarStore.ids()
	var from := ProjectSettings.globalize_path("user://avatars_test")
	DirAccess.make_dir_recursive_absolute(from)
	for file in ["body.png", "frames.json"]:
		DirAccess.copy_absolute(ProjectSettings.globalize_path("res://art/mannequin/" + file), from.path_join(file))
	var id := AvatarStore.add(from, "TESTER")
	check(id != "" and AvatarStore.ids().size() == before.size() + 1, "a new fighter is saved")
	check(AvatarStore.name_of(id) == "TESTER", "and has its name")
	check(AvatarStore.skin(id) != FighterSkin.mannequin() and AvatarStore.skin(id).frames.size() == FighterSkin.mannequin().frames.size(),
		"its pictures load, with every frame")
	AvatarStore.rename(id, AvatarStore.clean_name("new <name> 123456"))
	check(AvatarStore.name_of(id) == "NEW NAME 1", "renaming keeps ten letters the font has")
	AvatarStore.delete("../" + id)
	check(AvatarStore.exists(id), "only its own folder can be deleted")
	AvatarStore.delete(id)
	check(not AvatarStore.exists(id) and AvatarStore.ids() == before, "a deleted fighter is gone")
	check(AvatarStore.skin(id) == FighterSkin.mannequin(), "the mannequin stands in for a missing fighter")
	DirAccess.make_dir_recursive_absolute(from)
	for file in ["body.png", "frames.json"]:
		DirAccess.copy_absolute(ProjectSettings.globalize_path("res://art/mannequin/" + file), from.path_join(file))
	id = AvatarStore.add(from, "GUEST", false)
	check(AvatarStore.is_guest(id) and AvatarStore.skin(id) != FighterSkin.mannequin() and AvatarStore.name_of(id) == "GUEST", "somebody who isn't saved can still play")
	check(AvatarStore.ids() == before, "but is not in the gallery")
	AvatarStore.forget_guests()
	check(not AvatarStore.exists(id), "and is forgotten when the game closes")


## Opens the real menus and uses only the mouse.
func test_sent_fighters() -> void:
	# A fighter with small pictures, the way the avatar maker saves it.
	var sheet := Image.create(2048, 1400, false, Image.FORMAT_RGBA8)
	sheet.fill_rect(Rect2i(10, 10, 300, 300), Color.RED)
	var folder := "user://avatars/test_sent"
	DirAccess.make_dir_recursive_absolute(folder)
	sheet.save_png(folder + "/body.png")
	Image.create(192, 192, false, Image.FORMAT_RGBA8).save_png(folder + "/portrait.png")
	Image.create(28, 28, false, Image.FORMAT_RGBA8).save_png(folder + "/face.png")
	var places := {}
	for frame: String in FighterSkin.mannequin().frames:
		places[frame] = {"rect": [10, 10, 90, 200], "offset": [-45, -198]}
	var write := func(frames: Dictionary) -> PackedByteArray:
		FileAccess.open(folder + "/frames.json", FileAccess.WRITE).store_string(JSON.stringify({"fine": 2, "frames": frames, "more": "x"}))
		return AvatarStore.pack("test_sent")
	FileAccess.open(folder + "/info.json", FileAccess.WRITE).store_string('{"name": "RITU", "version": 4}')
	var pack: PackedByteArray = write.call(places)
	var id := AvatarStore.unpack(pack, "Ritu <b>")
	check(AvatarStore.is_guest(id) and AvatarStore.name_of(id) == "RITU B" and pack.size() < 60000, "a fighter can be sent to another computer (%d kB)" % (pack.size() / 1000))
	var skin := AvatarStore.skin(id)
	check(skin.body.get_size() == Vector2(2048, 1400) and skin.frames.size() == places.size() and skin.face != null, "and looks the same there")
	check(not FileAccess.get_file_as_string("user://avatars_guest/%s/frames.json" % id).contains("more"), "only what belongs in the frame list is kept")
	# It can come from a stranger.
	var bad := {"cut off": pack.slice(0, pack.size() - 9), "empty": PackedByteArray(), "too much": pack + PackedByteArray([1, 2, 3])}
	var gone := places.duplicate()
	gone.erase("idle_0")
	bad["a frame is missing"] = write.call(gone)
	var outside := places.duplicate()
	outside["idle_0"] = {"rect": [2000, 0, 200, 200], "offset": [0, 0]}
	bad["a frame outside the picture"] = write.call(outside)
	var words := places.duplicate()
	words["idle_0"] = {"rect": "x", "offset": [0, 0]}
	bad["words instead of numbers"] = write.call(words)
	Image.create(8000, 60, false, Image.FORMAT_RGBA8).save_png(folder + "/body.png")
	bad["a giant picture"] = write.call(places)
	var refused := []
	for what: String in bad:
		if AvatarStore.unpack(bad[what], "X") != "":
			refused.append(what)
	var rng := RandomNumberGenerator.new()
	rng.seed = 3
	Engine.print_error_messages = false
	for i in 300:
		var broken := pack.duplicate()
		for k in 5:
			broken[rng.randi_range(0, 200 if i % 2 == 0 else broken.size() - 1)] = rng.randi() & 255
		var got := AvatarStore.unpack(broken, "X")
		if got != "" and AvatarStore.skin(got) == FighterSkin.mannequin():
			refused.append("damaged")
	Engine.print_error_messages = true
	check(refused.is_empty(), "broken fighters are refused: %s" % [refused])
	AvatarStore.delete("test_sent")
	AvatarStore.forget_guests()
	check(DirAccess.get_directories_at("user://avatars_guest").is_empty(), "sent fighters are forgotten when the game closes")
	var codes := {}
	for i in 200:
		codes[Online.new_code()] = true
	check(codes.size() > 195 and codes.keys().all(func(c: String) -> bool: return c.length() == 4 and not c.contains("I") and not c.contains("O")), "room codes are easy to read")
	check(not Online.EpicLine.can_play() or not Online.EpicLine.values().is_empty(), "without Epic's values, only the Wi-Fi is used")


func test_mouse() -> void:
	var kept := FileAccess.get_file_as_bytes(Settings.PATH)      # the player's own settings
	var app: Node = load("res://scenes/main.tscn").instantiate()
	root.add_child(app)
	await process_frame
	_click(app, app.top()._row(0).get_center())
	check(app.top().get("sides") != null, "a click on 2 PLAYERS opens the split screen")
	var sides: Array = app.top().sides
	for player in 2:
		var side: Node = sides[player]
		_click(app, side.global_position + side._row(side.items.size() - 1).get_center())
		check(side.page == side.Page.READY and side.fighter == "", "player %d can click NO AVATAR" % (player + 1))
	var colour: int = app.top().picks[1]
	var row: Rect2 = sides[1]._row(1)
	_click(app, sides[1].global_position + Vector2(row.end.x - 14, row.get_center().y))
	check(app.top().picks[1] != colour, "> next to a value steps forward")
	var width: float = (sides[1].items[1]["value"].call().length() + 4) * 8.0
	_click(app, sides[1].global_position + Vector2(row.end.x - 6 - width, row.get_center().y))
	check(app.top().picks[1] == colour, "< steps back")
	_click(app, sides[0].global_position + sides[0].back_rect().get_center())
	check(sides[0].page == sides[0].Page.START and sides[1].page == sides[1].Page.READY, "BACK in one half leaves the other alone")
	for page in ["select", "fighters", "moves", "settings", "controls", "maker"]:
		app.open("title")
		app.push(page, {"config": {"mode": "versus", "fighters": ["", ""]}} if page == "select" else {})
		await process_frame
		var shown: Node = app.top()
		var from: Control = shown.booth if page == "maker" else shown
		_click(app, from.global_position + from.back_rect().get_center())
		check(app.top() != shown, "BACK works on the page: " + page)
	# After both players are ready comes the location.
	Settings.stage = "rooftop"
	app.open("stage", {"config": {"mode": "training", "fighters": ["", ""], "colours": [0, 1]}})
	await process_frame
	var place: Node = app.top()
	_click(app, place._card(1).get_center())
	check(place.view.id == "launch" and place.leaving == 0 and not place.config.has("stage"), "a click on a location only shows it")
	place.on_action("ok", 0)
	check(place.leaving == 0, "pressing OK too early doesn't start the fight")
	_click(app, place.BUTTON.get_center())
	check(place.config["stage"] == "launch" and Settings.stage == "launch" and place.leaving > 0, "FIGHT HERE confirms the location")
	app.open("stage", {"config": {"mode": "training", "fighters": ["", ""], "colours": [0, 1]}})
	await process_frame
	_click(app, app.top().back_rect().get_center())
	check(app.top().get("sides") != null and app.top().again, "BACK goes to the players, who can keep their fighters")
	app.start_match({"mode": "training", "fighters": ["", ""], "colours": [0, 1], "stage": "street"})
	await process_frame
	check(app.top().stage.id == "street", "the match is in the chosen location")
	app.free()
	if kept.is_empty():
		DirAccess.remove_absolute(Settings.PATH)
	else:
		FileAccess.open(Settings.PATH, FileAccess.WRITE).store_buffer(kept)


func _click(app: Node, place: Vector2) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = MOUSE_BUTTON_LEFT
	event.pressed = true
	event.position = place
	app._input(event)
