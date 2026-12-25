extends SceneTree
## Checks the online fights with a bad connection that only exists in this test.
##   godot --headless --path . --script res://tests/online_tests.gd

const MatchSim := preload("res://scripts/core/match_sim.gd")
const FighterData := preload("res://scripts/core/fighter_data.gd")
const Rollback := preload("res://scripts/online/rollback.gd")
const Cpu := preload("res://scripts/cpu/cpu_player.gd")

var data: FighterData
var passed := 0
var failed := 0


## Messages arrive late, in the wrong order, or not at all.
class Line:
	var on_way: Array = []       # [when, bytes]
	var rng := RandomNumberGenerator.new()
	var late := 3.0              # screen updates
	var jitter := 0.0
	var lost := 0                # percent
	var silent := false

	func send(now: int, bytes: PackedByteArray) -> void:
		if not silent and rng.randi_range(1, 100) > lost:
			on_way.append([now + late + rng.randf() * jitter, bytes])

	func take(now: int) -> Array:
		var here := on_way.filter(func(m: Array) -> bool: return m[0] <= now)
		on_way = on_way.filter(func(m: Array) -> bool: return m[0] > now)
		return here.map(func(m: Array) -> PackedByteArray: return m[1])


func _initialize() -> void:
	data = FighterData.new()
	data.load_fighter()
	# name, ticks on the way, jitter, lost %, how much later player 2 starts, speed of player 2
	_connection("same Wi-Fi", 0.4, 0.3, 0, 0, 1.0)
	_connection("same city, 40 ms", 1.2, 1.0, 1, 7, 1.0)
	_connection("another country, 120 ms", 3.6, 2.0, 2, 25, 1.0)
	_connection("bad Wi-Fi, 160 ms, 15% lost", 4.8, 6.0, 15, 3, 1.0)
	_connection("very far, 300 ms", 9.0, 2.0, 1, 12, 1.0)
	_connection("one laptop is 3% slower", 2.0, 1.0, 1, 0, 0.97)
	_pause()
	_cheat()
	print("\n%d checks passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


func check(ok: bool, what: String) -> void:
	if ok:
		passed += 1
		print("  ok    ", what)
	else:
		failed += 1
		print("  FAIL  ", what)


func _pair(delay: int) -> Array:
	return [Rollback.new(MatchSim.new(data), 0, delay), Rollback.new(MatchSim.new(data), 1, delay)]


func _connection(title: String, late: float, jitter: float, lost: int, later: int, speed: float) -> void:
	var same := true
	var over := true
	var shown_right := true
	var worst := 0
	var most := 0
	var held := 0
	var ticks := 0
	var gap := 0
	var ends := 0
	for game in 6:
		var delay := clampi(roundi(late / 2.0), 1, 4)
		var pair := _pair(delay)
		var lines := [Line.new(), Line.new()]
		var acks := [0, 0]
		var cpus := [Cpu.new(0, 1, 100 + game), Cpu.new(1, 2, 200 + game)]
		var counted := [[], []]
		var shown := [0, 0]
		var ready := [0.0, float(-later)]
		for i in 2:
			lines[i].late = late
			lines[i].jitter = jitter
			lines[i].lost = lost
			lines[i].rng.seed = 7 * game + i
		for now in 30000:
			for i in 2:
				ready[i] += speed if i == 1 else 1.0
				if ready[i] < 1.0:
					continue
				ready[i] -= 1.0
				var fight: Rollback = pair[i]
				for bytes: PackedByteArray in lines[1 - i].take(now):
					acks[i] = maxi(acks[i], fight.receive(bytes))
				fight.step(cpus[i].read(fight.sim))
				for event in fight.certain:
					if event["type"] in ["hit", "block", "ko", "time"]:
						counted[i].append([event["type"], event["tick"], event.get("damage", 0)])
				for event in fight.events:
					shown[i] += int(event["type"] == "hit")
				lines[i].send(now, fight.message(acks[i]))
				if game == 0 and now > 600 and pair[0].final_tick < 0 and pair[1].final_tick < 0:
					gap = maxi(gap, absi(pair[0].tick - pair[1].tick))
			if pair[0].final_tick >= 0 and pair[1].final_tick >= 0:
				break
		over = over and pair[0].final_tick > 0 and pair[0].final_tick == pair[1].final_tick
		same = same and not pair[0].broken and not pair[1].broken and counted[0] == counted[1]
		# The recording gives the same match again.
		var sims := []
		for i in 2:
			var replay: RefCounted = pair[i].to_replay()
			var sim := MatchSim.new(data)
			for at in replay.size():
				sim.tick(replay.inputs_1[at], replay.inputs_2[at])
			sims.append(sim.checksum())
			same = same and sim.phase == MatchSim.Phase.MATCH_END and sim.match_winner == pair[i].sim.match_winner
			var hits: int = counted[i].filter(func(e: Array) -> bool: return e[0] == "hit").size()
			shown_right = shown_right and absi(shown[i] - hits) <= maxi(4, hits / 5)
			worst = maxi(worst, pair[i].longest)
			most += pair[i].rollbacks
			held += pair[i].waits
		same = same and sims[0] == sims[1]
		ticks += pair[0].final_tick * 2
		ends += counted[0].filter(func(e: Array) -> bool: return e[0] == "ko" or e[0] == "time").size()
	check(over, "%s: both sides finish at the same tick (%d rounds)" % [title, ends])
	check(same, "%s: both sides had the same match" % title)
	check(shown_right, "%s: every hit is shown about once" % title)
	check(worst <= Rollback.FURTHEST + 1 and gap <= Rollback.FURTHEST + 1, "%s: goes back %d ticks at most, corrected %.1f times a second, waited %.1f%%" % [
		title, worst, most * 60.0 / ticks, held * 100.0 / ticks])


## The other side is gone for two seconds, and comes back.
func _pause() -> void:
	var pair := _pair(2)
	var lines := [Line.new(), Line.new()]
	var acks := [0, 0]
	var stopped := 0
	for now in 1500:
		lines[1].silent = now > 300 and now < 420
		for i in 2:
			for bytes: PackedByteArray in lines[1 - i].take(now):
				acks[i] = maxi(acks[i], pair[i].receive(bytes))
			pair[i].step((now / 40 % 2) * 8 if i == 0 else (now / 25 % 2) * 64)
			lines[i].send(now, pair[i].message(acks[i]))
		if now == 415:
			stopped = pair[0].tick
	check(stopped < 320 and pair[0].tick > 1200 and not pair[0].broken and not pair[1].broken, "a two second gap: waits, then goes on (tick %d)" % pair[0].tick)


## Nonsense from the other side must not do any harm, and a changed match is noticed.
func _cheat() -> void:
	var pair := _pair(2)
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	for i in 3000:
		var junk := PackedByteArray()
		junk.resize(rng.randi_range(0, 90))
		for k in junk.size():
			junk[k] = rng.randi() & 255
		pair[0].receive(junk)
	check(pair[0].theirs.size() < 200, "random bytes are ignored")
	pair = _pair(2)
	var acks := [0, 0]
	for now in 700:
		for i in 2:
			pair[i].step(0)
			acks[1 - i] = pair[1 - i].receive(pair[i].message(acks[i]))
		if now == 300:
			pair[1].sim.fighters[0].health -= 1
	check(pair[0].broken and pair[1].broken, "a match that isn't the same is noticed")
