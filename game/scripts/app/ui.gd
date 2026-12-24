extends RefCounted
## Colours and text helpers shared by every screen.

const Settings := preload("res://scripts/app/settings.gd")
const Lang := preload("res://scripts/app/lang.gd")
const FONT := preload("res://fonts/PressStart2P-Regular.ttf")
const BANGLA := preload("res://fonts/BalooDa2-Bold.ttf")
const BANGLA_LATIN := preload("res://fonts/BalooDa2-Bold-Latin.ttf")
const BANGLA_SIZES := {8: 12, 16: 21, 24: 31, 32: 42, 48: 60, 64: 82}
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


static var _bangla: FontVariation


## The English letters are square blocks. Bangla needs a rounder and slightly bigger font.
static func _font() -> Font:
	if not Settings.bangla:
		return FONT
	if _bangla == null:
		_bangla = FontVariation.new()
		_bangla.base_font = BANGLA
		_bangla.fallbacks = [BANGLA_LATIN]          # names can have English letters
	return _bangla


static func _size(font_size: int) -> int:
	return BANGLA_SIZES.get(font_size, font_size) if Settings.bangla else font_size


## How wide the words will be, in the chosen language.
static func width(words: String, font_size := 8) -> float:
	return ceilf(_font().get_string_size(Lang.t(words), HORIZONTAL_ALIGNMENT_LEFT, -1, _size(font_size)).x)


static func text(on: CanvasItem, words: String, at: Vector2, color := CREAM, font_size := 8) -> void:
	_write(on, Lang.t(words), at, color, font_size)


static func _write(on: CanvasItem, words: String, at: Vector2, color: Color, font_size: int) -> void:
	var font := _font()
	var size := _size(font_size)
	var edge := Color(0.04, 0.02, 0.08, 0.85 * color.a)
	var thick := 2 * maxi(1, font_size / 8)
	on.draw_string_outline(font, at + Vector2(0, thick / 2.0), words, HORIZONTAL_ALIGNMENT_LEFT, -1, size, thick, edge)
	on.draw_string(font, at, words, HORIZONTAL_ALIGNMENT_LEFT, -1, size, color)


static func center(on: CanvasItem, words: String, y: float, color := CREAM, font_size := 8, middle := 320.0) -> void:
	_write(on, Lang.t(words), Vector2(floorf(middle - width(words, font_size) / 2), y), color, font_size)


static func right(on: CanvasItem, words: String, edge: float, y: float, color := CREAM, font_size := 8) -> void:
	_write(on, Lang.t(words), Vector2(edge - width(words, font_size), y), color, font_size)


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
