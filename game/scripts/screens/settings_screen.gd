extends "res://scripts/screens/menu_screen.gd"
## Sound and screen settings. Changes are saved straight away.


func _ready() -> void:
	list_top = 74
	row_width = 360
	row_height = 22
	items = [
		{"label": "VOLUME", "value": func() -> String: return str(Settings.volume), "change": _volume},
		{"label": "SOUND EFFECTS", "value": func() -> String: return str(Settings.effects), "change": _effects},
		{"label": "MUSIC", "value": func() -> String: return str(Settings.music), "change": _music},
		{"label": "LANGUAGE", "value": func() -> String: return "BANGLA" if Settings.bangla else "ENGLISH", "change": _language},
		{"label": "SCREEN SHAKE AND FLASHES", "value": func() -> String: return "ON" if Settings.shake else "OFF", "change": _shake},
		{"label": "FULL SCREEN", "value": func() -> String: return "ON" if Settings.full_screen else "OFF", "change": _full_screen},
		{"label": "WINDOW SIZE", "value": _size_text, "change": _window_size},
		{"label": "SMOOTH SCREEN (V-SYNC)", "value": func() -> String: return "ON" if Settings.vsync else "OFF", "change": _vsync},
		{"label": "PICTURE", "value": func() -> String: return "FOR SLOW LAPTOPS" if Settings.fast else "SHARP", "change": _picture},
		{"label": "CHANGE CONTROLS", "go": func() -> void: app.push("controls")},
		{"label": "BACK", "go": go_back},
	]


func _volume(step: int) -> void:
	Settings.volume = clampi(Settings.volume + step, 0, 10)
	_apply_sound()


func _effects(step: int) -> void:
	Settings.effects = clampi(Settings.effects + step, 0, 10)
	_apply_sound()


func _music(step: int) -> void:
	Settings.music = clampi(Settings.music + step, 0, 10)
	Sound.apply_volume()
	Settings.save_file()


func _language(_step: int) -> void:
	Settings.bangla = not Settings.bangla
	Settings.save_file()


func _shake(_step: int) -> void:
	Settings.shake = not Settings.shake
	Settings.save_file()
	app.on_settings_changed()


func _apply_sound() -> void:
	Sound.apply_volume()
	Sound.play("hit_light")
	Settings.save_file()


func _full_screen(_step: int) -> void:
	Settings.full_screen = not Settings.full_screen
	_apply_screen()


func _size_text() -> String:
	if Settings.window_scale == 0:
		return "FIT SCREEN"
	return "%d X %d" % [640 * Settings.window_scale, 360 * Settings.window_scale]


func _window_size(step: int) -> void:
	Settings.window_scale = posmod(Settings.window_scale + step, app.biggest_scale() + 1)
	_apply_screen()


func _vsync(_step: int) -> void:
	Settings.vsync = not Settings.vsync
	_apply_screen()


func _picture(_step: int) -> void:
	Settings.fast = not Settings.fast
	_apply_screen()


func _apply_screen() -> void:
	app.apply_screen()
	Settings.save_file()


func _draw() -> void:
	Ui.backdrop(self)
	Ui.center(self, "SETTINGS", 52, Ui.GOLD, 24)
	draw_items()
	if app.is_embedded():
		Ui.center(self, "SCREEN OPTIONS WORK WHEN THE GAME HAS ITS OWN WINDOW", 330, Ui.GREY)
	Ui.center(self, "LEFT / RIGHT: CHANGE    ESC: BACK", 346, Ui.GREY)
