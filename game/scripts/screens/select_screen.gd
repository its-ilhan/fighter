extends "res://scripts/screens/screen.gd"
## Pick each fighter's colour. Avatars will be chosen here in Step 3.

const Cpu := preload("res://scripts/cpu/cpu_player.gd")

var config := {}
var picks := [0, 1]
var ready_players := [false, false]
var leaving := 0


func _ready() -> void:
	picks = config.get("colours", [0, 1]).duplicate()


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
		"left", "right", "up", "down":
			if not ready_players[who]:
				var step := 1 if action in ["right", "down"] else -1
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
			app.open("versus", {"config": config})


func _name(player: int) -> String:
	if player == 0:
		return "PLAYER 1"
	return {"versus": "PLAYER 2", "cpu": "COMPUTER", "training": "PARTNER"}[config["mode"]]


func _draw() -> void:
	Ui.backdrop(self, 250)
	Ui.center(self, "CHOOSE YOUR FIGHTER", 36, Ui.GOLD, 16)
	var skin := FighterSkin.mannequin()
	for player in 2:
		var middle := 130.0 if player == 0 else 510.0
		var color: Color = Ui.COLOURS[picks[player]]
		draw_rect(Rect2(middle - 48, 250, 96, 5), Color(0, 0, 0, 0.35))
		var frame := "win_%d" % (clock / 14 % 2) if ready_players[player] else idle_frame(player * 16)
		skin.draw(self, frame, Vector2(middle, 253), 1 if player == 0 else -1, color, Color.WHITE, 1.75)
		Ui.center(self, _name(player), 276, color, 8, middle)
		var line: String = Ui.COLOUR_NAMES[picks[player]]
		if ready_players[player]:
			line = "READY!"
		elif config["mode"] != "versus" and _who(0) != player:
			line = ""
		else:
			line = "< %s >" % line
		Ui.center(self, line, 292, Ui.GREEN if ready_players[player] else Ui.CREAM, 8, middle)
	for i in Ui.COLOURS.size():
		var at := Vector2(320 - 46 + i % 4 * 24, 140 + i / 4 * 34)
		draw_rect(Rect2(at, Vector2(20, 20)), Ui.COLOURS[i])
		for player in 2:
			if picks[player] == i and (config["mode"] == "versus" or ready_players[0] or player == 0):
				draw_rect(Rect2(at - Vector2(2, 2), Vector2(24, 24)), Ui.CREAM, false, 2.0)
				Ui.text(self, "1" if player == 0 else ("2" if config["mode"] == "versus" else "C"), at + Vector2(6, 14), Ui.PANEL)
	if config["mode"] == "versus":
		var keys := Settings.keys
		Ui.center(self, "%s / %s: COLOUR   %s: READY" % [Settings.key_name(keys[0][2]), Settings.key_name(keys[0][3]), Settings.key_name(keys[0][4])], 318, Ui.GREY, 8, 150)
		Ui.center(self, "LEFT / RIGHT: COLOUR   %s: READY" % Settings.key_name(keys[1][4]), 318, Ui.GREY, 8, 480)
	else:
		if config["mode"] == "cpu":
			Ui.center(self, "LEVEL: " + Cpu.LEVEL_NAMES[config["level"]], 58, Ui.CREAM)
		Ui.center(self, "LEFT / RIGHT: COLOUR    ENTER: READY", 318, Ui.GREY)
	Ui.center(self, "ESC: BACK", 346, Ui.GREY)
