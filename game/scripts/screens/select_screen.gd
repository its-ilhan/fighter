extends "res://scripts/screens/screen.gd"
## Who fights? After this comes the location. The screen is split in two. With two players, each chooses in their own
## half, at the same time. Alone, you choose for yourself first and then for the other side.

const Cpu := preload("res://scripts/cpu/cpu_player.gd")
const PhotoHelper := preload("res://scripts/avatars/photo_helper.gd")
const PlayerSide := preload("res://scripts/screens/player_side.gd")

var config := {}
var again := false             # coming from a match, so "keep" the same avatar is possible
var picks := [0, 1]            # colours
var sides: Array[PlayerSide] = [PlayerSide.new(), PlayerSide.new()]
var helper := PhotoHelper.new()
var leaving := 0


func _ready() -> void:
	back_label = "MENU"
	picks = config.get("colours", [0, 1]).duplicate()
	add_child(helper)
	for player in 2:
		var side := sides[player]
		side.app = app
		side.screen = self
		side.helper = helper
		side.player = player
		side.role = _role(player)
		side.is_person = player == 0 or _two_players()
		side.before = config["fighters"][player] if again else ""
		side.changed.connect(_on_changed)
		side.left.connect(_on_left.bind(player))
		add_child(side)
		side.position = Vector2(320 * player, 0)
	_on_changed()


func _two_players() -> bool:
	return config["mode"] == "versus"


func _role(player: int) -> String:
	if player == 0:
		return "PLAYER 1" if _two_players() else "YOU"
	return {"versus": "PLAYER 2", "cpu": "COMPUTER", "training": "PARTNER", "online": "OPPONENT"}[config["mode"]]


func change_colour(step: int, player: int) -> void:
	picks[player] = posmod(picks[player] + step, Ui.COLOURS.size())
	if picks[player] == picks[1 - player]:
		picks[player] = posmod(picks[player] + step, Ui.COLOURS.size())


func _on_changed() -> void:
	if config["mode"] == "online":
		sides[1].waiting_for = "COMES OVER THE INTERNET"
		leaving = 24 if sides[0].is_ready else 0
		return
	if not _two_players():
		sides[1].waiting_for = "" if sides[0].is_ready else "CHOOSE YOUR OWN FIGHTER FIRST"
	leaving = 24 if sides[0].is_ready and sides[1].is_ready else 0


## Back on a player's first page.
func _on_left(player: int) -> void:
	if player == 1 and not _two_players():
		sides[0].on_action("back", 0)
	else:
		app.open("title")


## Alone, the keys and buttons go to the side that is choosing.
func _who(player: int) -> int:
	if _two_players():
		return player
	return 1 if sides[0].is_ready and config["mode"] != "online" else 0


# --- Controls -----------------------------------------------------------------

func mouse_leave() -> void:
	Sound.play("back")
	app.open("title")


func mouse_back(event: InputEvent) -> bool:
	if event is not InputEventMouse or leaving > 0:
		return false
	var over := back_rect().grow(3).has_point(event.position)
	for side in sides:
		side.back_lit = false
	if over or event.position.y < 34:
		return super(event)
	back_lit = false
	return sides[int(event.position.x >= 320)].mouse_back(event)


func on_event(event: InputEvent) -> bool:
	if leaving > 0:
		return true
	if event is InputEventMouse:
		return sides[int(event.position.x >= 320)].on_event(event)
	for side in sides:
		if side.is_typing():
			return side.on_event(event)      # the keyboard belongs to whoever is typing
	if event is InputEventKey and event.pressed and not event.echo:
		for player in 2:
			if event.physical_keycode == Settings.keys[player][5]:       # heavy punch: back
				on_action("back", player)
				return true
	return false


func on_action(action: String, player: int) -> void:
	if leaving == 0:
		sides[_who(player)].on_action(action, player)


func _physics_process(delta: float) -> void:
	super(delta)
	if leaving > 0:
		leaving -= 1
		if leaving == 0:
			config["colours"] = picks
			config["fighters"] = [sides[0].fighter, sides[1].fighter]
			if config["mode"] == "online":
				app.start_online(sides[0].fighter, picks[0])
				return
			app.open("stage", {"config": config})


func _draw() -> void:
	Ui.backdrop(self)
	draw_rect(Rect2(319, 34, 2, 296), Color("56536f"))
	Ui.center(self, "WHO FIGHTS?", 26, Ui.GOLD, 16)
	if config["mode"] == "cpu":
		Ui.right(self, "LEVEL: " + Cpu.LEVEL_NAMES[config["level"]], 632, 22, Ui.GREY)
	var keys := Settings.keys
	if _two_players():
		for player in 2:
			var move := "ARROWS" if player == 1 and keys[1].slice(0, 4) == Settings.DEFAULT_KEYS[1].slice(0, 4) else \
				"".join([0, 2, 1, 3].map(func(i: int) -> String: return Settings.key_name(keys[player][i])))
			Ui.center(self, "%s: MOVE  %s: OK  %s: BACK" % [move, Settings.key_name(keys[player][4]), Settings.key_name(keys[player][5])],
				346, Ui.GREY, 8, 160 + 320 * player)
	else:
		Ui.center(self, "ARROWS OR MOUSE: MOVE    ENTER: OK    ESC: BACK", 346, Ui.GREY)
