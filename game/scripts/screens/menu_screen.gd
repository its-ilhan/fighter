extends "res://scripts/screens/screen.gd"
## A page with a list to move through by keyboard, gamepad or mouse.
## Each item is a dictionary:
##   label   what it says
##   go      runs when chosen (optional)
##   value   returns the text on the right, for settings (optional)
##   change  runs with -1 or 1 for left and right (optional)
## With the mouse, "<" and ">" next to a value step back and forward.

var items: Array[Dictionary] = []
var index := 0
var list_top := 150.0
var row_height := 20.0
var list_middle := 320.0
var row_width := 260.0


func on_action(action: String, _player: int) -> void:
	if items.is_empty():
		return
	match action:
		"up", "down":
			index = posmod(index + (1 if action == "down" else -1), items.size())
			Sound.play("move")
		"left", "right":
			if items[index].has("change"):
				items[index]["change"].call(1 if action == "right" else -1)
				Sound.play("move")
		"ok":
			_choose()
		"back":
			Sound.play("back")
			go_back()


func go_back() -> void:
	app.pop()


func _choose(step := 1) -> void:
	var item := items[index]
	if item.has("go"):
		Sound.play("choose")
		item["go"].call()
	elif item.has("change"):
		item["change"].call(step)
		Sound.play("move")


func _row(i: int) -> Rect2:
	return Rect2(list_middle - row_width / 2, list_top + i * row_height, row_width, row_height)


func on_event(event: InputEvent) -> bool:
	if event is InputEventMouseMotion or (event is InputEventMouseButton and event.pressed):
		for i in items.size():
			if _row(i).has_point(mouse_at(event)):
				if i != index:
					index = i
					Sound.play("move")
				if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
					_choose(_side_of_value(i, mouse_at(event).x))
				return true
	return false


## -1 on the "<" side of a value, 1 anywhere else.
func _side_of_value(i: int, x: float) -> int:
	if not items[i].has("value") or not items[i].has("change"):
		return 1
	var width: float = (str(items[i]["value"].call()).length() + 4) * 8.0
	var from_right := _row(i).end.x - 10 - x
	return -1 if from_right > width / 2 and from_right < width + 12 else 1


func draw_items() -> void:
	for i in items.size():
		var row := _row(i)
		var chosen := i == index
		var y := row.position.y + row_height / 2 + 5
		if chosen:
			draw_rect(Rect2(row.position, row.size - Vector2(0, 2)), Color(Ui.GOLD, 0.16))
			draw_rect(Rect2(row.position, Vector2(3, row.size.y - 2)), Ui.GOLD)
		var color := Ui.GOLD if chosen else Ui.CREAM
		if items[i].has("value"):
			Ui.text(self, items[i]["label"], Vector2(row.position.x + 14, y), color)
			var value: String = items[i]["value"].call()
			if chosen and items[i].has("change"):
				value = "< %s >" % value
			Ui.right(self, value, row.end.x - 10, y, color)
		else:
			Ui.center(self, items[i]["label"], y, color, 8, list_middle)
