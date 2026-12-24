extends RefCounted
## The locations: what they are called, their pictures and what moves in them.
## Everything comes from art/stages/stages.json, which tools/stages/build.py writes.

const FILE := "res://art/stages/stages.json"
const ORDER := ["rooftop", "launch", "street"]

static var book := {}
static var textures := {}


static func open() -> Dictionary:
	if book.is_empty():
		book = JSON.parse_string(FileAccess.get_file_as_string(FILE))
	return book


static func stage(id: String) -> Dictionary:
	return open()["stages"][id if id in ORDER else ORDER[0]]


static func title(id: String) -> String:
	return stage(id)["name"]


static func texture(image: String) -> Texture2D:
	if not textures.has(image):
		textures[image] = load("res://art/%s.png" % image)
	return textures[image]


static func small(id: String) -> Texture2D:
	return texture("stages/%s_small" % (id if id in ORDER else ORDER[0]))


## Draws one frame of a picture. "at" is where its own middle point goes.
static func draw(on: CanvasItem, image: String, at: Vector2, frame := 0, light := Color.WHITE, turn := 0.0, grow := Vector2.ONE) -> void:
	var info: Dictionary = open()["images"][image]
	var size := Vector2(info["size"][0], info["size"][1])
	var origin := Vector2(info["origin"][0], info["origin"][1])
	on.draw_set_transform(at, turn, grow)
	on.draw_texture_rect_region(texture(image), Rect2(-origin, size), Rect2(Vector2(size.x * 2 * frame, 0), size * 2), light)
	on.draw_set_transform(Vector2.ZERO)


static func frames(image: String) -> int:
	return open()["images"][image]["frames"]
