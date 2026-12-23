extends SceneTree
## Plays the computer levels against each other and against a button masher, to
## check that hard is really harder than medium, and medium than easy:
##   godot --headless --path . --script res://tests/cpu_matches.gd

const MatchSim := preload("res://scripts/core/match_sim.gd")
const FighterData := preload("res://scripts/core/fighter_data.gd")
const Cpu := preload("res://scripts/cpu/cpu_player.gd")
const Bits := preload("res://scripts/core/input_bits.gd")

const MATCHES := 30


## Walks forward and presses random attack buttons, like a brand new player.
class Masher:
	var me: int
	var rng := RandomNumberGenerator.new()
	var bits := 0

	func _init(player_index: int, random_seed: int) -> void:
		me = player_index
		rng.seed = random_seed

	func read(sim: MatchSim) -> int:
		if rng.randi() % 11 == 0:
			var ahead := Bits.RIGHT if sim.fighters[me].facing > 0 else Bits.LEFT
			bits = [0, ahead, ahead, ahead | Bits.UP, Bits.DOWN][rng.randi() % 5]
			bits |= [0, Bits.LIGHT, Bits.HEAVY, Bits.KICK, Bits.KICK, Bits.BLOCK][rng.randi() % 6]
		return bits


func _initialize() -> void:
	var data := FighterData.new()
	data.load_fighter()
	var good := true
	for pair: Array in [[-1, 0], [-1, 1], [-1, 2], [0, 1], [1, 2], [0, 2]]:
		var wins := [0, 0]
		var seconds := 0
		var moves := {}
		for n in MATCHES:
			var swap := n % 2
			var sim := MatchSim.new(data)
			var players := []
			for side in 2:
				var kind: int = pair[side ^ swap]
				players.append(Masher.new(side, 50 + n) if kind < 0 else Cpu.new(side, kind, 900 + n * 7 + side))
			while sim.phase != MatchSim.Phase.MATCH_END and sim.frame < 60000:
				var first: int = players[0].read(sim)
				sim.tick(first, players[1].read(sim))
				for event in sim.events:
					if event.get("attacker", -1) == 1 ^ swap and event["type"] == "hit":
						moves[event["move"]] = moves.get(event["move"], 0) + 1
			wins[sim.match_winner ^ swap] += 1
			seconds += sim.frame / 60
		var names := ["MASHER", "EASY", "MEDIUM", "HARD"]
		print("%s %d - %d %s   (%d s per match)  %s" % [names[pair[0] + 1], wins[0], wins[1], names[pair[1] + 1], seconds / MATCHES, moves])
		if pair[0] >= 0:
			good = good and wins[1] > wins[0] * 2
	print("levels are in the right order" if good else "LEVELS ARE NOT IN ORDER")
	quit(0 if good else 1)
