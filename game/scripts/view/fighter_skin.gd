extends RefCounted
## The pictures for one fighter: a sheet with every frame, and where each frame
## sits. The mannequin has a second sheet for the parts in the player's colour.
## A fighter made from photos has the same frames, plus pictures of the face.

const FACE_SIZE := 28

static var _mannequin: RefCounted
static var _sharp: ShaderMaterial

var body: Texture2D
var colour: Texture2D
var portrait: Texture2D   # head and shoulders, only for fighters made from photos
var face: Texture2D
var frames := {}
var fine := 1.0            # sprite pixels per game pixel


static func mannequin() -> RefCounted:
	if _mannequin == null:
		_mannequin = load("res://scripts/view/fighter_skin.gd").new()
		_mannequin.open("res://art/mannequin")
	return _mannequin


## Draws pictures sharply at any size: pixels stay square, and where a pixel of the
## screen covers two of them it mixes both instead of making some wider than others.
static func sharpen(on: CanvasItem) -> void:
	if _sharp == null:
		_sharp = ShaderMaterial.new()
		_sharp.shader = Shader.new()
		_sharp.shader.code = """shader_type canvas_item;
varying vec4 tint;
void vertex() { tint = COLOR; }
void fragment() {
	vec2 at = UV / TEXTURE_PIXEL_SIZE;
	vec2 seam = floor(at + 0.5);
	at = seam + clamp((at - seam) / max(fwidth(at), vec2(0.0001)), -0.5, 0.5);
	COLOR = tint * texture(TEXTURE, at * TEXTURE_PIXEL_SIZE);
}"""
	on.material = _sharp
	on.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR


## Reads a fighter's folder. Returns false if something is missing.
func open(folder: String) -> bool:
	body = _picture(folder + "/body")
	colour = _picture(folder + "/colour")
	portrait = _picture(folder + "/portrait")
	face = _picture(folder + "/face")
	var raw: Variant = JSON.parse_string(FileAccess.get_file_as_string(folder + "/frames.json"))
	if body == null or raw is not Dictionary:
		return false
	var places: Dictionary = raw.get("frames", raw)
	fine = float(raw["fine"]) if raw.has("frames") else 1.0
	for frame_name: String in places:
		var r: Array = places[frame_name]["rect"]
		var o: Array = places[frame_name]["offset"]
		frames[frame_name] = [Rect2(r[0], r[1], r[2], r[3]), Vector2(o[0], o[1])]
	return frames.has("idle_0")


func _picture(path: String) -> Texture2D:
	if path.begins_with("res://"):
		return load(path + ".png") if ResourceLoader.exists(path + ".png") else null
	path += ".png" if FileAccess.file_exists(path + ".png") else ".webp"
	if not FileAccess.file_exists(path):
		return null
	var image := Image.load_from_file(path)
	return ImageTexture.create_from_image(image) if image != null else null


## Draws one frame. "at" is the point on the ground under the fighter. "turn" spins it
## around that point. Only what is between the two heights above the ground is drawn.
func draw(on: CanvasItem, frame_name: String, at: Vector2, facing: int, tint: Color, light := Color.WHITE, zoom := 1.0,
		turn := 0.0, low := -500.0, high := 500.0) -> void:
	if not frames.has(frame_name):
		return
	var frame: Array = frames[frame_name]
	var from: Rect2 = frame[0]
	var place := Rect2(frame[1], from.size)
	var top := maxf(place.position.y, -high * fine)
	var bottom := minf(place.end.y, -low * fine)
	if bottom <= top:
		return
	from = Rect2(from.position + Vector2(0, top - place.position.y), Vector2(from.size.x, bottom - top))
	place = Rect2(place.position.x, top, place.size.x, bottom - top)
	on.draw_set_transform(at, turn, Vector2(zoom * facing, zoom) / fine)
	on.draw_texture_rect_region(body, place, from, light)
	if colour != null:
		on.draw_texture_rect_region(colour, place, from, tint * light)
	on.draw_set_transform(Vector2.ZERO)


## Draws the small face with its top left corner at "at". The mannequin's is cut
## from its sprite.
func draw_face(on: CanvasItem, at: Vector2, tint: Color, light := Color.WHITE) -> void:
	var size := Vector2(FACE_SIZE, FACE_SIZE)
	if face != null:
		on.draw_texture_rect(face, Rect2(at, size), false, light)
		return
	var frame: Array = frames["idle_0"]
	var head := Rect2(frame[0].position + Vector2(10 - FACE_SIZE / 2.0, -101) * fine - frame[1], size * fine)
	on.draw_texture_rect_region(body, Rect2(at, size), head, light)
	if colour != null:
		on.draw_texture_rect_region(colour, Rect2(at, size), head, tint * light)
