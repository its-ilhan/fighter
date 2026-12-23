extends "res://scripts/screens/screen.gd"
## Pick each player's fighter and colour. Left and right change the fighter, up
## and down the colour.

const Cpu := preload("res://scripts/cpu/cpu_player.gd")
const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const COLUMNS := 4
const SHOWN_ROWS := 4
const CELL := 34
const GRID := Vector2(248, 74)

var config := {}
var roster: Array = [""]       # fighter ids, the mannequin first
var fighters := [0, 0]         # places in the roster
var picks := [0, 1]            # colours
var ready_players := [false, false]
var leaving := 0


func _ready() -> void:
	picks = config.get("colours", [0, 1]).duplicate()
	roster += AvatarStore.ids()
	for player in 2:
		fighters[player] = maxi(0, roster.find(config["fighters"][player]))


## Against the computer, player 1 picks for both, one after the other.
func _who(player: int) -> int:
	if config["mode"] == "versus":
		return player
	return 1 if ready_players[0] else 0


func on_action(action: String, player: int) -> void:
	if leaving > 0:
		return
	var who := _who(player)
	match action:
		"left", "right":
			if not ready_players[who] and roster.size() > 1:
				fighters[who] = posmod(fighters[who] + (1 if action == "right" else -1), roster.size())
				Sound.play("move")
		"up", "down":
			if not ready_players[who]:
				var step := 1 if action == "down" else -1
				picks[who] = posmod(picks[who] + step, Ui.COLOURS.size())
				if picks[who] == picks[1 - who]:
					picks[who] = posmod(picks[who] + step, Ui.COLOURS.size())
				Sound.play("move")
		"ok", "start":
			if not ready_players[who]:
				ready_players[who] = true
				Sound.play("choose")
				if ready_players[0] and ready_players[1]:
					leaving = 24
		"back":
			Sound.play("back")
			if config["mode"] == "versus" and ready_players[who]:
				ready_players[who] = false
			elif config["mode"] != "versus" and ready_players[0]:
				ready_players = [false, false]
			else:
				app.open("title")


func _physics_process(delta: float) -> void:
	super(delta)
	if leaving > 0:
		leaving -= 1
		if leaving == 0:
			config["colours"] = picks
			config["fighters"] = _chosen()
			app.open("versus", {"config": config})


func _chosen() -> Array:
	return [roster[fighters[0]], roster[fighters[1]]]


func _role(player: int) -> String:
	if player == 0:
		return "PLAYER 1"
	return {"versus": "PLAYER 2", "cpu": "COMPUTER", "training": "PARTNER"}[config["mode"]]


## False for the computer's side until player 1 is ready.
func _is_choosing(player: int) -> bool:
	return config["mode"] == "versus" or _who(0) == player or ready_players[player]


func _draw() -> void:
	Ui.backdrop(self, 250)
	Ui.center(self, "CHOOSE YOUR FIGHTER", 36, Ui.GOLD, 16)
	for player in 2:
		var middle := 124.0 if player == 0 else 516.0
		var color: Color = Ui.COLOURS[picks[player]]
		var id: String = roster[fighters[player]]
		var light: Color = app.light_for({"fighters": _chosen()}, player)
		if not _is_choosing(player):
			light = light.darkened(0.55)
		draw_rect(Rect2(middle - 48, 250, 96, 5), Color(0, 0, 0, 0.35))
		var frame := "win_%d" % (clock / 14 % 2) if ready_players[player] else idle_frame(player * 16)
		AvatarStore.skin(id).draw(self, frame, Vector2(middle, 253), 1 if player == 0 else -1, color, light, 1.75)
		Ui.center(self, _role(player), 270, color, 8, middle)
		if ready_players[player]:
			Ui.center(self, AvatarStore.name_of(id), 286, Ui.CREAM, 8, middle)
			Ui.center(self, "READY!", 300, Ui.GREEN, 8, middle)
		elif _is_choosing(player):
			Ui.center(self, "< %s >" % AvatarStore.name_of(id), 286, Ui.CREAM, 8, middle)
			draw_rect(Rect2(middle - 44, 292, 10, 10), color)
			Ui.text(self, Ui.COLOUR_NAMES[picks[player]], Vector2(middle - 28, 301), Ui.GREY)
	_draw_roster()
	if config["mode"] == "versus":
		var keys := Settings.keys
		Ui.center(self, "%s/%s: FIGHTER  %s/%s: COLOUR" % [Settings.key_name(keys[0][2]), Settings.key_name(keys[0][3]),
			Settings.key_name(keys[0][0]), Settings.key_name(keys[0][1])], 320, Ui.GREY, 8, 160)
		Ui.center(self, "%s: READY" % Settings.key_name(keys[0][4]), 332, Ui.GREY, 8, 160)
		Ui.center(self, "LEFT/RIGHT: FIGHTER  UP/DOWN: COLOUR", 320, Ui.GREY, 8, 480)
		Ui.center(self, "%s: READY" % Settings.key_name(keys[1][4]), 332, Ui.GREY, 8, 480)
	else:
		if config["mode"] == "cpu":
			Ui.center(self, "LEVEL: " + Cpu.LEVEL_NAMES[config["level"]], 56, Ui.CREAM)
		Ui.center(self, "LEFT/RIGHT: FIGHTER    UP/DOWN: COLOUR    ENTER: READY", 326, Ui.GREY)
	Ui.center(self, "ESC: BACK", 350, Ui.GREY)


func _draw_roster() -> void:
	if roster.size() == 1:
		Ui.center(self, "WANT TO BE", 140, Ui.CREAM)
		Ui.center(self, "IN THE GAME?", 154, Ui.CREAM)
		Ui.center(self, "MAIN MENU,", 178, Ui.GOLD)
		Ui.center(self, "THEN FIGHTERS", 192, Ui.GOLD)
		return
	# Scrolls with whoever is choosing.
	var lead: int = fighters[_who(0)] / COLUMNS
	var first := clampi(lead - 1, 0, maxi(0, (roster.size() - 1) / COLUMNS - SHOWN_ROWS + 1))
	for i in roster.size():
		var row := i / COLUMNS - first
		if row < 0 or row >= SHOWN_ROWS:
			continue
		var cell := Rect2(GRID + Vector2(i % COLUMNS * (CELL + 2), row * (CELL + 6)), Vector2(CELL, CELL))
		draw_rect(cell, Ui.PANEL)
		AvatarStore.skin(roster[i]).draw_face(self, cell.position + Vector2(3, 3), Ui.GREY)
		draw_rect(cell, Color("56536f"), false, 1.0)
		for player in 2:
			if fighters[player] == i and _is_choosing(player):
				# Both players can be on the same fighter, so each marks two sides.
				var color: Color = Ui.COLOURS[picks[player]]
				var corner := cell.position if player == 0 else cell.end
				var inward := 1 if player == 0 else -1
				draw_line(corner, corner + Vector2(CELL * inward, 0), color, 3.0)
				draw_line(corner, corner + Vector2(0, CELL * inward), color, 3.0)
