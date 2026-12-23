extends Control
## Drag the hitboxes of any frame. Open tools/hitbox_editor.tscn in Godot and press
## F6. Changes are saved into data/boxes.json, which the game reads.

const Ui := preload("res://scripts/app/ui.gd")
const FighterSkin := preload("res://scripts/view/fighter_skin.gd")
const FighterData := preload("res://scripts/core/fighter_data.gd")
const PATH := "res://data/boxes.json"
const ZOOM := 2.0
const FEET := Vector2(330, 312)
const HANDLE := 5.0

var boxes := {}
var names: Array = []
var used_by := {}
var index := 0
var kind := "hurt"       # which list the chosen box is in
var chosen := -1
var grab := ""           # "move", or which edges are being dragged, such as "lt"
var grab_at := Vector2.ZERO
var start_box: Array = []
var copied: Dictionary = {}
var changed := false
var message := ""
var clock := 0


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	boxes = JSON.parse_string(FileAccess.get_file_as_string(PATH))
	names = boxes.keys()
	var data := FighterData.new()
	data.load_fighter()
	for move in data.moves:
		for frame_id: int in move["timeline"]:
			var frame_name := data.frame_names[frame_id]
			if not used_by.has(frame_name):
				used_by[frame_name] = []
			if not move["name"] in used_by[frame_name]:
				used_by[frame_name].append(move["name"])


func _process(_delta: float) -> void:
	clock += 1
	queue_redraw()


func _to_screen(box: Array) -> Rect2:
	return Rect2(FEET.x + box[0] * ZOOM, FEET.y - (box[1] + box[3]) * ZOOM, box[2] * ZOOM, box[3] * ZOOM)


func _input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		if event.pressed:
			_pick(event.position)
		else:
			grab = ""
	elif event is InputEventMouseMotion and grab != "" and chosen >= 0:
		_drag(((event.position - grab_at) / ZOOM).round())
	elif event is InputEventKey and event.pressed:
		_key(event)


func _pick(at: Vector2) -> void:
	chosen = -1
	# Red boxes are on top, so they are picked first.
	for list: String in ["hit", "hurt"]:
		var found: Array = boxes[names[index]][list]
		for i in range(found.size() - 1, -1, -1):
			var rect := _to_screen(found[i])
			if not rect.grow(HANDLE).has_point(at):
				continue
			kind = list
			chosen = i
			grab = ""
			if absf(at.x - rect.position.x) <= HANDLE:
				grab += "l"
			elif absf(at.x - rect.end.x) <= HANDLE:
				grab += "r"
			if absf(at.y - rect.position.y) <= HANDLE:
				grab += "t"
			elif absf(at.y - rect.end.y) <= HANDLE:
				grab += "b"
			if grab == "":
				grab = "move"
			grab_at = at
			start_box = found[i].duplicate()
			return


func _drag(by: Vector2) -> void:
	var b := start_box.duplicate()
	if grab == "move":
		b[0] += by.x
		b[1] -= by.y
	if "l" in grab and grab != "move":
		b[0] += minf(by.x, start_box[2] - 4)
		b[2] = start_box[2] - (b[0] - start_box[0])
	if "r" in grab and grab != "move":
		b[2] = maxf(4, start_box[2] + by.x)
	if "t" in grab and grab != "move":
		b[3] = maxf(4, start_box[3] - by.y)
	if "b" in grab and grab != "move":
		b[1] -= maxf(by.y, 4 - start_box[3])
		b[3] = start_box[3] + (start_box[1] - b[1])
	boxes[names[index]][kind][chosen] = b.map(func(v: float) -> int: return int(v))
	changed = true
	message = ""


func _key(event: InputEventKey) -> void:
	var frame: Dictionary = boxes[names[index]]
	match event.keycode:
		KEY_LEFT, KEY_UP:
			_go(-1)
		KEY_RIGHT, KEY_DOWN:
			_go(1)
		KEY_S:
			if event.ctrl_pressed:
				_save()
		KEY_G, KEY_R:
			kind = "hurt" if event.keycode == KEY_G else "hit"
			frame[kind].append([-10, 40, 20, 20])
			chosen = frame[kind].size() - 1
			changed = true
		KEY_DELETE:
			if chosen >= 0:
				frame[kind].remove_at(chosen)
				chosen = -1
				changed = true
		KEY_C:
			copied = frame.duplicate(true)
			message = "COPIED"
		KEY_V:
			if not copied.is_empty():
				boxes[names[index]] = copied.duplicate(true)
				chosen = -1
				changed = true


func _go(step: int) -> void:
	index = posmod(index + step, names.size())
	chosen = -1
	grab = ""


func _save() -> void:
	var lines := PackedStringArray()
	for frame_name: String in names:
		lines.append("\t%s: {\"hurt\": %s, \"hit\": %s}" % [JSON.stringify(frame_name), _list(boxes[frame_name]["hurt"]), _list(boxes[frame_name]["hit"])])
	var file := FileAccess.open(PATH, FileAccess.WRITE)
	if file == null:
		message = "COULD NOT SAVE"
		return
	file.store_string("{\n" + ",\n".join(lines) + "\n}\n")
	file.close()
	changed = false
	message = "SAVED"


func _list(all: Array) -> String:
	var out := PackedStringArray()
	for box: Array in all:
		out.append("[%d, %d, %d, %d]" % [box[0], box[1], box[2], box[3]])
	return "[" + ", ".join(out) + "]"


func _draw() -> void:
	Ui.backdrop(self, FEET.y)
	draw_line(Vector2(FEET.x, 40), FEET, Color(1, 1, 1, 0.12))
	var frame_name: String = names[index]
	FighterSkin.mannequin().draw(self, frame_name, FEET, 1, Ui.COLOURS[1], Color.WHITE, ZOOM)
	for list: String in ["hurt", "hit"]:
		var color := Color("3ddc84") if list == "hurt" else Color("ff3b3b")
		for i in boxes[frame_name][list].size():
			var rect := _to_screen(boxes[frame_name][list][i])
			var is_chosen: bool = list == kind and i == chosen
			draw_rect(rect, Color(color, 0.35 if is_chosen else 0.16))
			draw_rect(rect, Color.WHITE if is_chosen else color, false, 1.0)
	Ui.text(self, "HITBOX EDITOR", Vector2(12, 24), Ui.GOLD, 16)
	Ui.text(self, "FRAME %d OF %d" % [index + 1, names.size()], Vector2(12, 48), Ui.GREY)
	Ui.text(self, frame_name.to_upper(), Vector2(12, 62), Ui.CREAM)
	var y := 80
	for move_name: String in used_by.get(frame_name, []):
		Ui.text(self, move_name.to_upper(), Vector2(12, y), Ui.GREY)
		y += 12
	if chosen >= 0:
		Ui.text(self, _list([boxes[frame_name][kind][chosen]]), Vector2(12, 180), Ui.CREAM)
	var help := ["ARROWS: NEXT FRAME", "DRAG: MOVE OR RESIZE", "G: ADD GREEN (CAN BE HIT)", "R: ADD RED (ATTACK)",
		"DELETE: REMOVE", "C / V: COPY / PASTE", "CTRL+S: SAVE"]
	for i in help.size():
		Ui.text(self, help[i], Vector2(12, 212 + i * 13), Ui.GREY)
	Ui.right(self, "NOT SAVED YET" if changed else message, 628, 24, Ui.RED if changed else Ui.GREEN)
