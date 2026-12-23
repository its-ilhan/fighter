extends RefCounted
## Records both players' controls and a checksum for every tick of a match.
## Playing the controls back must give the same checksum on every tick.

const MatchSim := preload("res://scripts/core/match_sim.gd")
const FighterData := preload("res://scripts/core/fighter_data.gd")

var training := false
var inputs_1 := PackedInt32Array()
var inputs_2 := PackedInt32Array()
var checksums := PackedInt64Array()


func record(input_1: int, input_2: int, checksum: int) -> void:
	inputs_1.append(input_1)
	inputs_2.append(input_2)
	checksums.append(checksum)


func size() -> int:
	return checksums.size()


## Runs the whole recording again. Returns the first tick that differs, or -1 if
## every tick is identical.
func find_mismatch(data: FighterData) -> int:
	var sim := MatchSim.new(data, training)
	for i in size():
		sim.tick(inputs_1[i], inputs_2[i])
		if sim.checksum() != checksums[i]:
			return i
	return -1
