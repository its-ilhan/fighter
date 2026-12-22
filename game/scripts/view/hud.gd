extends Control
## Health bars, timer, messages, the pause menu and the debug text.

const MatchSim := preload("res://scripts/core/match_sim.gd")
const Fighter := preload("res://scripts/core/fighter.gd")
const Bits := preload("res://scripts/core/input_bits.gd")
const FONT := preload("res://fonts/PressStart2P-Regular.ttf")

const P1_COLOR := Color("e5484d")
const P2_COLOR := Color("3e8bff")
const CREAM := Color("f3ead2")
const GOLD := Color("f5b731")
const GREY := Color("a5a3b8")
const BAR := 250.0
const STATE_NAMES := ["IDLE", "WALK FWD", "WALK BACK", "CROUCH", "BLOCK", "PREJUMP", "JUMP",
	"LAND", "ATTACK", "BLOCKSTUN", "HITSTUN", "LAUNCHED", "DOWN", "GETUP", "KO", "WIN"]

var game: Node   # match.gd
var trail := [1.0, 1.0]     # the slow red part of each health bar
var combo_text := ["", ""]
var combo_time := [0, 0]
var last_hit := ""
var input_log := [[], []]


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
		if event["type"] == "hit" or event["type"] == "block":
			var advantage := ""
			if event["knockdown"]:
				advantage = "  KNOCKDOWN"
			elif event["has_advantage"]:
				advantage = "  %+d FRAMES" % event["advantage"]
			last_hit = "P%d %s %s  DMG %d%s" % [event["attacker"] + 1, event["move"].to_upper(),
				event["type"].to_upper(), event["damage"], advantage]


func reset() -> void:
	trail = [1.0, 1.0]
	combo_time = [0, 0]
	last_hit = ""
	input_log = [[], []]


# --- Drawing ----------------------------------------------------------------

func _text(text: String, at: Vector2, color := CREAM, font_size := 8) -> void:
	draw_string(FONT, at + Vector2(1, 1) * (font_size / 8), text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, Color(0, 0, 0, 0.8))
	draw_string(FONT, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, color)


func _center(text: String, y: float, color := CREAM, font_size := 8) -> void:
	_text(text, Vector2(floorf(320 - text.length() * font_size / 2.0), y), color, font_size)


func _right(text: String, right: float, y: float, color := CREAM, font_size := 8) -> void:
	_text(text, Vector2(right - text.length() * font_size, y), color, font_size)


func _draw() -> void:
	if game == null:
		return
	if game.load_errors != "":
		_center("COULD NOT START", 120, P1_COLOR, 16)
		draw_multiline_string(FONT, Vector2(40, 160), game.load_errors, HORIZONTAL_ALIGNMENT_LEFT, 560, 8)
		return
	var sim: MatchSim = game.sim
	_draw_bars(sim)
	_draw_messages(sim)
	if game.debug:
		_draw_debug(sim)
	if game.replaying and not game.stepping:
		_center("REPLAY", 62, GOLD)
	if game.stepping:
		_center("PAUSED   SPACE: NEXT FRAME   ESC: PLAY", 62, GOLD)
	elif game.paused:
		_draw_pause()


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
			draw_rect(Rect2(x, 36, 10, 10), CREAM)
			draw_rect(Rect2(x + 2, 38, 6, 6), GOLD if n < wins else Color("2b1820"))
	_text("PLAYER 1", Vector2(24, 46), P1_COLOR)
	var name_2: String = "PLAYER 2" if game.dummy == 0 else "DUMMY: " + game.DUMMY_NAMES[game.dummy]
	_right(name_2, 616, 46, P2_COLOR)
	var seconds := ceili(sim.time_left / 60.0)
	_center("%02d" % seconds, 34, CREAM if seconds > 10 else P1_COLOR, 16)


func _draw_messages(sim: MatchSim) -> void:
	for i in 2:
		if combo_time[i] > 0:
			if i == 0:
				_text(combo_text[i], Vector2(24, 92), GOLD, 16)
			else:
				_right(combo_text[i], 616, 92, GOLD, 16)
	match sim.phase:
		MatchSim.Phase.INTRO:
			if sim.phase_ticks > 40:
				_center("ROUND %d" % sim.round_number, 130, CREAM, 24)
			else:
				_center("FIGHT!", 130, GOLD, 32)
			if sim.round_number == 1 and not game.debug and not game.replaying:
				_draw_controls(284)
		MatchSim.Phase.ROUND_END:
			var by_time: bool = sim.time_left <= 0 and sim.fighters[0].health > 0 and sim.fighters[1].health > 0
			_center("TIME UP" if by_time else "K.O.", 120, P1_COLOR, 32)
			if sim.phase_ticks < 110:
				_center(["PLAYER 1 WINS THE ROUND", "PLAYER 2 WINS THE ROUND", "DRAW"][sim.round_winner], 146)
		MatchSim.Phase.MATCH_END:
			_center("PLAYER %d WINS!" % (sim.match_winner + 1), 120, GOLD, 24)
			if not game.paused:
				_center("ENTER: REMATCH    R: WATCH REPLAY", 150)
	if game.replay_result != "" and (game.replaying or sim.phase == MatchSim.Phase.MATCH_END or game.paused):
		_center(game.replay_result, 76, Color("3ddc84") if game.replay_ok else P1_COLOR)


func _draw_controls(y: float) -> void:
	draw_rect(Rect2(0, y - 13, 640, 100), Color(0, 0, 0, 0.8))
	_text("PLAYER 1", Vector2(24, y), P1_COLOR)
	_text("MOVE     W A S D", Vector2(24, y + 14))
	_text("LIGHT F     HEAVY G", Vector2(24, y + 26))
	_text("KICK  V     BLOCK B", Vector2(24, y + 38))
	_text("PLAYER 2", Vector2(352, y), P2_COLOR)
	_text("MOVE     ARROW KEYS", Vector2(352, y + 14))
	_text("LIGHT K     HEAVY L", Vector2(352, y + 26))
	_text("KICK  ,     BLOCK .", Vector2(352, y + 38))
	_center("DOWN + ATTACK: LOW MOVES   ROLL DOWN TO FORWARD + PUNCH: LUNGE", y + 53, GOLD)
	_center("ESC: PAUSE   TAB: DEBUG VIEW", y + 67, GREY)


func _draw_pause() -> void:
	draw_rect(Rect2(0, 0, 640, 360), Color(0, 0, 0, 0.55))
	draw_rect(Rect2(140, 66, 360, 204), Color("14131f"))
	draw_rect(Rect2(140, 66, 360, 204), CREAM, false, 2.0)
	_center("PAUSED", 96, GOLD, 16)
	var lines := [
		["ESC", "KEEP PLAYING"],
		["ENTER", "START A NEW MATCH"],
		["R", "CHECK AND WATCH REPLAY"],
		["M", "PLAYER 2: " + game.DUMMY_NAMES[game.dummy]],
		["TAB", "DEBUG VIEW " + ("ON" if game.debug else "OFF")],
		["SPACE", "STEP ONE FRAME"],
		["F11", "FULL SCREEN"],
	]
	for i in lines.size():
		_right(lines[i][0], 212, 122 + i * 16, GOLD)
		_text(lines[i][1], Vector2(228, 122 + i * 16))
	if game.replay_result != "":
		_center(game.replay_result, 254, Color("3ddc84") if game.replay_ok else P1_COLOR)
	_draw_controls(284)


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
	for button: Array in [[Bits.LIGHT, "L"], [Bits.HEAVY, "H"], [Bits.KICK, "K"], [Bits.BLOCK, "B"]]:
		if bits & button[0]:
			_text(button[1], Vector2(x, at.y), GOLD)
			x += 9
