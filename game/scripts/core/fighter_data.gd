extends RefCounted
## Loads the template fighter, its moves and the boxes of every frame from the
## JSON files in res://data. The files use pixels and ticks. Everything is turned
## into whole numbers here, so the match itself never uses decimals.

## 1 pixel = 256 position units.
const SUB := 256
const LEVELS := ["high", "mid", "low", "overhead", "throw"]
## What light and heavy do without any other direction than down.
const PUNCHES := ["light_punch", "heavy_punch", "crouch_punch", "uppercut"]
const BOXES_PATH := "res://data/boxes.json"

var stats: Dictionary = {}
var moves: Array[Dictionary] = []
var move_ids: Dictionary = {}
## Every frame of the sprite sheet: its name, where it can be hit, where it hits.
var frame_names: PackedStringArray = []
var frame_ids: Dictionary = {}
var frame_hurt: Array[Array] = []
var frame_hit: Array[Array] = []
var errors: PackedStringArray = []


static func sub(pixels: Variant) -> int:
	return roundi(float(pixels) * SUB)


func load_fighter(path: String = "res://data/template_fighter.json") -> bool:
	_load_frames()
	var raw := _read(path)
	if raw.is_empty():
		return false
	var int_keys := ["health", "prejump_frames", "land_frames", "down_frames", "getup_frames",
		"buffer_frames", "motion_frames", "max_juggle", "tap_frames"]
	var px_keys := ["walk_forward", "walk_back", "walk_block", "run", "jump_speed", "jump_travel",
		"gravity", "friction"]
	for key: String in int_keys + px_keys:
		if not raw.has(key):
			errors.append("%s: missing '%s'" % [path, key])
			return false
		stats[key] = int(raw[key]) if key in int_keys else sub(raw[key])
	for key: String in ["stand", "crouch", "air"]:
		stats["push_" + key] = _box(raw["pushboxes"][key])
	for id: String in raw["moves"]:
		move_ids[id] = moves.size()
		moves.append(_load_move(id))
	# Cancels are written as move names; turn them into move numbers.
	for move in moves:
		var targets: Array[int] = []
		for id: String in move["cancel_names"]:
			if move_ids.has(id):
				targets.append(move_ids[id])
			else:
				errors.append("%s: unknown cancel '%s'" % [move["id"], id])
		move["cancel"] = targets
	return errors.is_empty()


## A short text that is different when any move, number or box is different. Two players
## online need the same one.
func fingerprint() -> String:
	return var_to_str([stats, moves, frame_names, frame_hurt, frame_hit]).md5_text()


func _load_frames() -> void:
	var raw := _read(BOXES_PATH)
	for frame: String in raw:
		frame_ids[frame] = frame_names.size()
		frame_names.append(frame)
		var hurt := []
		for box: Array in raw[frame]["hurt"]:
			hurt.append(_box(box))
		var hit := []
		for box: Array in raw[frame]["hit"]:
			hit.append(_box(box))
		frame_hurt.append(hurt)
		frame_hit.append(hit)


func frame(frame_name: String) -> int:
	if not frame_ids.has(frame_name):
		errors.append("No sprite frame called '%s' in boxes.json" % frame_name)
		return 0
	return frame_ids[frame_name]


func _load_move(id: String) -> Dictionary:
	var path := "res://data/moves/%s.json" % id
	var raw := _read(path)
	var move := {"id": id, "cancel_names": raw.get("cancel_into", [])}
	move["name"] = raw.get("name", id)
	move["input"] = raw.get("input", "")
	move["stance"] = raw.get("stance", "stand")
	for key: String in ["startup", "active", "recovery", "damage", "chip", "hitstun", "blockstun", "hitstop"]:
		move[key] = int(raw.get(key, 0))
	move["total"] = move["startup"] + move["active"] + move["recovery"]
	move["push_hit"] = sub(raw.get("push_hit", 0))
	move["push_block"] = sub(raw.get("push_block", 0))
	move["level"] = LEVELS.find(raw.get("level", "mid"))
	if move["level"] < 0 or move["startup"] < 1 or move["active"] < 1:
		errors.append("%s: check level, startup and active" % path)
	var launch: Array = raw.get("launch", [])
	move["launches"] = launch.size() == 2
	move["launch_x"] = sub(launch[0]) if launch.size() == 2 else 0
	move["launch_y"] = sub(launch[1]) if launch.size() == 2 else 0
	var slide: Array = raw.get("slide", [0, 0, 0])
	move["slide_from"] = int(slide[0])
	move["slide_to"] = int(slide[1])
	move["slide_speed"] = sub(slide[2])
	move["reach"] = sub(raw.get("reach", 0))
	move["special"] = raw.get("special", false)
	move["button"] = id in PUNCHES
	move["shoots"] = raw.has("ball")
	if raw.has("ball"):
		move["ball_speed"] = sub(raw["ball"]["speed"])
		move["ball_box"] = _box(raw["ball"]["box"])
		move["ball_start"] = _box(raw["ball"]["start"])
	# One sprite frame for every tick of the move, spread evenly over each part.
	var timeline: Array[int] = []
	for part: String in ["startup", "active", "recovery"]:
		var names: Array = raw.get("frames", {}).get(part, [])
		if names.is_empty():
			errors.append("%s: no frames for %s" % [path, part])
			names = ["idle_0"]
		for i: int in move[part]:
			timeline.append(frame(names[i * names.size() / move[part]]))
	move["timeline"] = timeline
	return move


## A box is [x, y, width, height] in pixels. x points forward from the middle of
## the fighter, y is the height of the box's bottom edge above the feet.
func _box(raw: Array) -> Array[int]:
	var out: Array[int] = []
	for value: Variant in raw:
		out.append(sub(value))
	return out


func _read(path: String) -> Dictionary:
	var text := FileAccess.get_file_as_string(path)
	var parsed: Variant = JSON.parse_string(text) if text != "" else null
	if parsed is Dictionary:
		return parsed
	errors.append("Can't read %s (is there a missing comma or bracket?)" % path)
	return {}
