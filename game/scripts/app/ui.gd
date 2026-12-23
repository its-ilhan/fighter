extends RefCounted
## Colours and text helpers shared by every screen.

const FONT := preload("res://fonts/PressStart2P-Regular.ttf")
const CREAM := Color("f3ead2")
const GOLD := Color("f5b731")
const GREY := Color("a5a3b8")
const RED := Color("e5484d")
const GREEN := Color("3ddc84")
const NIGHT := Color("1b1a2b")
const PANEL := Color("14131f")

const COLOURS := [Color("e5484d"), Color("3e8bff"), Color("3fbf6b"), Color("f5c542"),
	Color("a566ff"), Color("ff8a3d"), Color("ff6fb0"), Color("35c6c6")]
const COLOUR_NAMES := ["RED", "BLUE", "GREEN", "YELLOW", "PURPLE", "ORANGE", "PINK", "TEAL"]


static func text(on: CanvasItem, words: String, at: Vector2, color := CREAM, font_size := 8) -> void:
	on.draw_string(FONT, at + Vector2(1, 1) * (font_size / 8), words, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, Color(0, 0, 0, 0.8 * color.a))
	on.draw_string(FONT, at, words, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, color)


static func center(on: CanvasItem, words: String, y: float, color := CREAM, font_size := 8, middle := 320.0) -> void:
	text(on, words, Vector2(floorf(middle - words.length() * font_size / 2.0), y), color, font_size)


static func right(on: CanvasItem, words: String, edge: float, y: float, color := CREAM, font_size := 8) -> void:
	text(on, words, Vector2(edge - words.length() * font_size, y), color, font_size)


static func panel(on: CanvasItem, rect: Rect2, edge := CREAM) -> void:
	on.draw_rect(rect, PANEL)
	on.draw_rect(rect, edge, false, 2.0)


## The plain backdrop behind every menu.
static func backdrop(on: CanvasItem, floor_y := 0.0) -> void:
	on.draw_rect(Rect2(0, 0, 640, 360), NIGHT)
	for i in range(0, 640, 40):
		on.draw_line(Vector2(i, 0), Vector2(i, 360), Color("222138"))
	for i in range(0, 360, 40):
		on.draw_line(Vector2(0, i), Vector2(640, i), Color("222138"))
	if floor_y > 0:
		on.draw_rect(Rect2(0, floor_y, 640, 360 - floor_y), Color("2c2839"))
		on.draw_rect(Rect2(0, floor_y, 640, 2), Color("6d6480"))
