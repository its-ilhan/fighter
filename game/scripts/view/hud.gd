extends Control
## Health bars, timer, messages and the debug text.

const MatchSim := preload("res://scripts/core/match_sim.gd")
const Fighter := preload("res://scripts/core/fighter.gd")
const Bits := preload("res://scripts/core/input_bits.gd")
const Ui := preload("res://scripts/app/ui.gd")
const Settings := preload("res://scripts/app/settings.gd")
const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const FinisherView := preload("res://scripts/view/finisher_view.gd")
const PlayerInput := preload("res://scripts/input/player_input.gd")

const CREAM := Ui.CREAM
const GOLD := Ui.GOLD
const GREY := Ui.GREY
const RED := Ui.RED
const BAR := 250.0
const PAUSE_BUTTON := Rect2(312, 44, 16, 14)     # for the mouse
const STATE_NAMES := ["IDLE", "WALK FWD", "WALK BACK", "CROUCH", "BLOCK", "RUN", "PREJUMP", "JUMP",
	"LAND", "ATTACK", "BLOCKSTUN", "HITSTUN", "LAUNCHED", "THROWING", "HELD", "DOWN", "GETUP", "KO", "WIN", "DIZZY"]

var game: Node:   # match.gd
	set(value):
		game = value
		names = value.app.names_for(value.config)
var names: Array = ["", ""]
var trail := [1.0, 1.0]     # the slow red part of each health bar
var combo_text := ["", ""]
var combo_time := [0, 0]
var last_hit := ""
var move_name := ["", ""]      # in training: what was just done, and for how long to show it
var move_time := [0, 0]
var input_log := [[], []]
var waiting := ""              # online: who we are waiting for


func _ready() -> void:
	preload("res://scripts/view/fighter_skin.gd").sharpen(self)


func _process(_delta: float) -> void:
	queue_redraw()


## Called by the match once per tick.
func on_tick(sim: MatchSim, inputs: Array) -> void:
	for i in 2:
		var fighter := sim.fighters[i]
		var fill := fighter.health / float(sim.data.stats["health"])
		if fill > trail[i]:
			trail[i] = fill
		elif fighter.combo == 0 or fighter.health == 0:
			trail[i] = maxf(fill, trail[i] - 0.012)
		combo_time[i] = maxi(0, combo_time[i] - 1)
		move_time[i] = maxi(0, move_time[i] - 1)
		if sim.training and fighter.state == Fighter.State.ATTACK and fighter.state_frame == 1:
			move_name[i] = fighter.data.moves[fighter.move]["name"].to_upper()
			move_time[i] = 80
		var log_i: Array = input_log[i]
		if log_i.is_empty() or log_i[0][0] != inputs[i]:
			log_i.push_front([inputs[i], 1])
			if log_i.size() > 11:
				log_i.pop_back()
		else:
			log_i[0][1] = mini(log_i[0][1] + 1, 99)
	for event in sim.events:
		if event["type"] == "hit":
			var who: int = event["attacker"]
			if event["combo"] >= 2:
				combo_text[who] = "%d HITS" % event["combo"]
				combo_time[who] = 70
		if event["type"] == "escape":
			combo_text = ["THROW ESCAPED", ""]
			combo_time = [70, 0]
		if event["type"] == "hit" or event["type"] == "block":
			var advantage := ""
			if event["knockdown"]:
				advantage = "  KNOCKDOWN"
			elif event["has_advantage"]:
				advantage = "  %+d FRAMES" % event["advantage"]
			last_hit = "P%d %s %s  DMG %d%s" % [event["attacker"] + 1, event["move"].to_upper(),
				event["type"].to_upper(), event["damage"], advantage]


# --- Drawing ----------------------------------------------------------------

func _text(words: String, at: Vector2, color := CREAM, font_size := 8) -> void:
	Ui.text(self, words, at, color, font_size)


func _center(words: String, y: float, color := CREAM, font_size := 8) -> void:
	Ui.center(self, words, y, color, font_size)


func _right(words: String, edge: float, y: float, color := CREAM, font_size := 8) -> void:
	Ui.right(self, words, edge, y, color, font_size)


func _draw() -> void:
	if game == null:
		return
	if game.load_errors != "":
		_center("COULD NOT START", 120, RED, 16)
		draw_multiline_string(Ui.FONT, Vector2(40, 160), game.load_errors, HORIZONTAL_ALIGNMENT_LEFT, 560, 8)
		return
	var sim: MatchSim = game.sim
	if game.effects.flash > 0:
		draw_rect(Rect2(0, 0, 640, 360), Color(game.effects.flash_colour, game.effects.flash))
	# A finisher gets the whole screen.
	if sim.phase != MatchSim.Phase.FINISHER:
		_draw_bars(sim)
	# The debug text uses the same part of the screen.
	if Settings.show_moves and not game.debug and game.replay == null and sim.phase < MatchSim.Phase.MATCH_END:
		_draw_controls(284)
	_draw_messages(sim)
	if sim.phase == MatchSim.Phase.FINISHER:
		return
	draw_rect(PAUSE_BUTTON, Color(0, 0, 0, 0.45))
	draw_rect(Rect2(PAUSE_BUTTON.position + Vector2(4, 3), Vector2(3, 8)), Color(CREAM, 0.8))
	draw_rect(Rect2(PAUSE_BUTTON.position + Vector2(9, 3), Vector2(3, 8)), Color(CREAM, 0.8))
	if game.debug:
		_draw_debug(sim)
	if game.online != null:
		_draw_online(sim)
	if game.replay != null and not game.stepping:
		_center("REPLAY    ESC: LEAVE", 62, GOLD)
	if game.stepping:
		_center("PAUSED   SPACE: NEXT FRAME   ESC: PLAY", 62, GOLD)


## Which fighter is mine, how good the connection is, and trouble with it.
func _draw_online(sim: MatchSim) -> void:
	if sim.phase == MatchSim.Phase.INTRO and sim.round_number == 1:
		var at: Vector2 = game.on_screen(game.me) - Vector2(0, 116 - absf(sin(sim.frame * 0.1)) * 4)
		var color: Color = Ui.COLOURS[game.config["colours"][game.me]].lightened(0.25)
		_center_at("YOU", at.y - 11, color, at.x)
		draw_colored_polygon(PackedVector2Array([at + Vector2(-7, -9), at + Vector2(7, -9), at]), color)
	var ping: float = game.online.ping
	if ping > 0.0 and sim.phase <= MatchSim.Phase.ROUND_END:
		_center("%d MS" % roundi(ping), 72, GREY if ping < 180 else RED)
	if game.alone_ticks > 0:
		draw_rect(Rect2(0, 128, 640, 56), Color(0, 0, 0, 0.7))
		_center(game.online.problem, 150, CREAM)
		_center("YOU WIN!", 176, GOLD, 16)
	elif waiting != "":
		draw_rect(Rect2(0, 140, 640, 30), Color(0, 0, 0, 0.7))
		_center(waiting, 160, GOLD)


func _draw_bars(sim: MatchSim) -> void:
	for i in 2:
		var left := 24.0 if i == 0 else 640 - 24 - BAR
		var fill := sim.fighters[i].health / float(sim.data.stats["health"])
		draw_rect(Rect2(left - 2, 16, BAR + 4, 16), CREAM)
		draw_rect(Rect2(left, 18, BAR, 12), Color("2b1820"))
		# Bars empty towards the outside of the screen.
		var red := roundf(BAR * trail[i])
		var full := roundf(BAR * fill)
		draw_rect(Rect2(left + BAR - red if i == 0 else left, 18, red, 12), Color("c2413a"))
		draw_rect(Rect2(left + BAR - full if i == 0 else left, 18, full, 12), GOLD if fill > 0.25 else Color("ff7a3d"))
		var wins := sim.wins_1 if i == 0 else sim.wins_2
		for n in MatchSim.WINS_NEEDED:
			var x := 24 + BAR - 10 - n * 14 if i == 0 else 640 - 24 - BAR + n * 14
			if sim.training:
				break
			draw_rect(Rect2(x, 36, 10, 10), CREAM)
			draw_rect(Rect2(x + 2, 38, 6, 6), GOLD if n < wins else Color("2b1820"))
	for i in 2:
		var color: Color = Ui.COLOURS[game.config["colours"][i]]
		var corner := Vector2(22 if i == 0 else 588, 36)
		draw_rect(Rect2(corner, Vector2(30, 30)), Color("2b2a40"))
		AvatarStore.skin(game.config["fighters"][i]).draw_face(self, corner + Vector2(1, 1), color, game.app.light_for(game.config, i))
		draw_rect(Rect2(corner, Vector2(30, 30)), color, false, 2.0)
	var wide := [Ui.width(names[0]), Ui.width(names[1])]
	draw_rect(Rect2(55, 36, wide[0] + 6, 14), Color(0.05, 0.03, 0.1, 0.62))
	draw_rect(Rect2(579 - wide[1], 36, wide[1] + 6, 14), Color(0.05, 0.03, 0.1, 0.62))
	_text(names[0], Vector2(58, 47), Ui.COLOURS[game.config["colours"][0]].lightened(0.25))
	_right(names[1], 582, 47, Ui.COLOURS[game.config["colours"][1]].lightened(0.25))
	if sim.training:
		_center("TRAINING", 30, GREY)
	else:
		var seconds := ceili(sim.time_left / 60.0)
		_center("%02d" % seconds, 34, CREAM if seconds > 10 else RED, 16)


func _draw_messages(sim: MatchSim) -> void:
	for i in 2:
		if move_time[i] > 0:
			if i == 0:
				_text(move_name[i], Vector2(24, 116), CREAM, 16)
			else:
				_right(move_name[i], 616, 116, CREAM, 16)
		if combo_time[i] > 0:
			if i == 0:
				_text(combo_text[i], Vector2(24, 92), GOLD, 16)
			else:
				_right(combo_text[i], 616, 92, GOLD, 16)
	# Online, a knockout is only shown once it is certain.
	if game.fight != null and sim.phase in [MatchSim.Phase.ROUND_END, MatchSim.Phase.FINISH] and game.fight.certain_phase == MatchSim.Phase.FIGHT:
		return
	match sim.phase:
		MatchSim.Phase.INTRO:
			if sim.phase_ticks > 40:
				_center("GET READY" if sim.training else "ROUND %d" % sim.round_number, 130, CREAM, 24)
			else:
				_center("FIGHT!", 130, GOLD, 32)
		MatchSim.Phase.ROUND_END:
			var by_time: bool = sim.time_left <= 0 and sim.fighters[0].health > 0 and sim.fighters[1].health > 0
			_center("TIME UP" if by_time else "K.O.", 120, RED, 32)
			if sim.phase_ticks < 110:
				var line: String = "DRAW" if sim.round_winner == 2 else names[sim.round_winner] + " WINS THE ROUND"
				_center(line, 146)
		MatchSim.Phase.FINISH:
			_draw_finish(sim)
		MatchSim.Phase.FINISHER:
			_draw_finisher_title()
		MatchSim.Phase.MATCH_END:
			_center(names[sim.match_winner] + " WINS!", 120, GOLD, 24)


## The end of the match: the winner may choose a finisher.
func _draw_finish(sim: MatchSim) -> void:
	var loser := sim.fighters[1 - sim.match_winner]
	if loser.state != Fighter.State.DIZZY:
		if sim.phase_ticks == MatchSim.FINISH_TICKS:
			_center("K.O.", 120, RED, 32)
		return
	if game.clock_blink():
		_center("FINISH IT!", 122, RED, 32)
	var left := sim.phase_ticks / float(MatchSim.FINISH_TICKS)
	draw_rect(Rect2(240, 130, 160, 4), Color(0, 0, 0, 0.6))
	draw_rect(Rect2(240 + 80 * (1 - left), 130, 160 * left, 4), GOLD)
	if game.replay != null or (sim.match_winner == 1 and game.cpu != null) or (game.fight != null and sim.match_winner != game.me):
		return
	var hands: int = sim.match_winner if game.fight == null else 0
	var kinds := FinisherView.kinds(game.stage.id)
	draw_rect(Rect2(0, 316, 640, 44), Color(0, 0, 0, 0.7))
	for i in 3:
		var middle := 110 + i * 210
		var button := Settings.key_name(Settings.keys[hands][4 + i])
		if PlayerInput.pad_for(hands) >= 0:
			button += " / " + Settings.button_name(Settings.buttons[hands][4 + i])
		_center_at(button, 334, GOLD, middle)
		_center_at(FinisherView.TITLES[kinds[i]], 349, CREAM, middle)


func _draw_finisher_title() -> void:
	var kind: String = game.finisher.kind
	if kind != "" and game.finisher.time > 56 and game.finisher.time < 200:
		_center(FinisherView.TITLES[kind], 338, GOLD, 48 if kind == "bat" else 32)


func _center_at(words: String, y: float, color: Color, middle: float) -> void:
	Ui.center(self, words, y, color, 8, middle)


## The keys, under the fight. Can be turned off in the pause menu.
func _draw_controls(y: float) -> void:
	draw_rect(Rect2(0, y - 13, 640, 100), Color(0, 0, 0, 0.8))
	for i in 2:
		if i == 1 and game.config["mode"] != "versus":
			_text("DOWN, FORWARD, LIGHT: ENERGY BALL", Vector2(352, y), GREY)
			_text("DOWN + ATTACK: LOW MOVES", Vector2(352, y + 14), GREY)
			_text("LIGHT + HEAVY: THROW", Vector2(352, y + 26), GREY)
			_text("TAP FORWARD TWICE: RUN", Vector2(352, y + 38), GREY)
			break
		var x := 24.0 if i == 0 else 352.0
		var k: Array = Settings.keys[i].map(Settings.key_name)
		if game.online != null:
			_text("YOU", Vector2(x, y), Ui.COLOURS[game.config["colours"][game.me]])
		else:
			_text("PLAYER %d" % (i + 1), Vector2(x, y), Ui.COLOURS[game.config["colours"][i]])
		var arrows: bool = Settings.keys[i].slice(0, 4) == Settings.DEFAULT_KEYS[1].slice(0, 4)
		_text("MOVE   " + ("ARROW KEYS" if arrows else "%s %s %s %s" % [k[0], k[2], k[1], k[3]]), Vector2(x, y + 14))
		_text("LIGHT %s   HEAVY %s   TAUNT %s" % [k[4], k[5], k[8]], Vector2(x, y + 26))
		_text("KICK  %s   BLOCK %s" % [k[6], k[7]], Vector2(x, y + 38))
	_center("ESC: ALL MOVES AND SETTINGS" if game.online != null else "ESC: PAUSE, ALL MOVES AND SETTINGS", y + 60, GOLD)


func _draw_debug(sim: MatchSim) -> void:
	_center("TICK %d" % sim.frame, 354, GREY)
	if last_hit != "":
		_center(last_hit, 342, GOLD)
	for i in 2:
		var f := sim.fighters[i]
		var lines := PackedStringArray()
		var state_name: String = STATE_NAMES[f.state]
		if f.state == Fighter.State.ATTACK:
			var info: Dictionary = f.data.moves[f.move]
			var part := "STARTUP"
			if f.state_frame > info["startup"] + info["active"]:
				part = "RECOVERY"
			elif f.state_frame > info["startup"]:
				part = "ACTIVE"
			lines.append(info["name"].to_upper())
			lines.append("%s %d/%d" % [part, f.state_frame, info["total"]])
		else:
			lines.append(state_name)
			lines.append("FRAME %d" % f.state_frame)
		lines.append("HP %d" % f.health)
		lines.append("X %d Y %d" % [f.x / 256, f.y / 256])
		if f.stun > 0:
			lines.append("STUN %d" % f.stun)
		if f.hitstop > 0:
			lines.append("HITSTOP %d" % f.hitstop)
		for n in lines.size():
			if i == 0:
				_text(lines[n], Vector2(8, 280 + n * 11))
			else:
				_right(lines[n], 632, 280 + n * 11)
		for n in input_log[i].size():
			var entry: Array = input_log[i][n]
			var y: float = 112.0 + n * 13
			if i == 0:
				_text("%2d" % entry[1], Vector2(8, y), GREY)
				_draw_input(entry[0], Vector2(28, y))
			else:
				_text("%2d" % entry[1], Vector2(616, y), GREY)
				_draw_input(entry[0], Vector2(566, y))


func _draw_input(bits: int, at: Vector2) -> void:
	var direction := Vector2(
		int(bits & Bits.RIGHT != 0) - int(bits & Bits.LEFT != 0),
		int(bits & Bits.DOWN != 0) - int(bits & Bits.UP != 0))
	var middle := at + Vector2(4, -4)
	if direction == Vector2.ZERO:
		draw_rect(Rect2(middle - Vector2(1, 1), Vector2(2, 2)), GREY)
	else:
		var tip := middle + direction.normalized() * 5
		draw_line(middle - direction.normalized() * 4, tip, CREAM, 1.0)
		draw_rect(Rect2(tip - Vector2(1, 1), Vector2(3, 3)), CREAM)
	var x := at.x + 14
	for button: Array in [[Bits.LIGHT, "L"], [Bits.HEAVY, "H"], [Bits.KICK, "K"], [Bits.BLOCK, "B"], [Bits.TAUNT, "T"]]:
		if bits & button[0]:
			_text(button[1], Vector2(x, at.y), GOLD)
			x += 9
