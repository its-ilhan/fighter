extends RefCounted
## The pictures for one fighter: a sheet with every frame, and where each frame
## sits. The mannequin has a second sheet for the parts in the player's colour.
## A player's avatar will simply be another skin with the same frame names.

static var _mannequin: RefCounted

var body: Texture2D
var colour: Texture2D
var frames := {}


static func mannequin() -> RefCounted:
	if _mannequin == null:
		_mannequin = load("res://scripts/view/fighter_skin.gd").new()
		_mannequin.open("res://art/mannequin")
	return _mannequin


func open(folder: String) -> void:
	body = load(folder + "/body.png")
	if ResourceLoader.exists(folder + "/colour.png"):
		colour = load(folder + "/colour.png")
	var raw: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(folder + "/frames.json"))
	for frame_name: String in raw:
		var r: Array = raw[frame_name]["rect"]
		var o: Array = raw[frame_name]["offset"]
		frames[frame_name] = [Rect2(r[0], r[1], r[2], r[3]), Vector2(o[0], o[1])]


## Draws one frame. "at" is the point on the ground under the fighter.
func draw(on: CanvasItem, frame_name: String, at: Vector2, facing: int, tint: Color, light := Color.WHITE, zoom := 1.0) -> void:
	if not frames.has(frame_name):
		return
	var frame: Array = frames[frame_name]
	on.draw_set_transform(at, 0.0, Vector2(zoom * facing, zoom))
	var place := Rect2(frame[1], frame[0].size)
	on.draw_texture_rect_region(body, place, frame[0], light)
	if colour != null:
		on.draw_texture_rect_region(colour, place, frame[0], tint * light)
	on.draw_set_transform(Vector2.ZERO)
