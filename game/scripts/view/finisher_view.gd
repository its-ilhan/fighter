extends Node2D
## The funny endings. The match only counts the time (see _play_finisher in match_sim.gd).
## Where everybody is at each moment is worked out here from that time, so a replay always
## looks the same.
##
## Light punch uses the location: a giant kite, the river or a rickshaw. Heavy punch drops a
## biryani pot. Kick is a cricket shot.

const MatchSim := preload("res://scripts/core/match_sim.gd")
const FighterSkin := preload("res://scripts/view/fighter_skin.gd")
const FighterView := preload("res://scripts/view/fighter_view.gd")
const Effects := preload("res://scripts/view/effects.gd")
const StageView := preload("res://scripts/view/stage_view.gd")
const Stages := preload("res://scripts/view/stages.gd")
const Sound := preload("res://scripts/app/sound.gd")
const SUB := 256.0

const TITLES := {"kite": "KITE EXPRESS", "splash": "OVERBOARD!", "rickshaw": "FREE RIDE", "pot": "BIRYANI TIME", "bat": "SIX!"}
## Sounds by tick.
const NOISES := {
	"kite": {8: "whistle", 74: "boing", 92: "slide_up", 120: "cheer"},
	"splash": {26: "whoosh", 38: "hit_heavy", 40: "slide_up", 96: "splash", 112: "whoosh", 158: "plop", 176: "horn", 120: "cheer"},
	"rickshaw": {6: "rickshaw_bell", 40: "rickshaw_bell", 76: "boing", 116: "land", 122: "cheer", 128: "rickshaw_bell", 168: "rickshaw_bell"},
	"pot": {12: "whistle", 34: "slide_down", 72: "clang", 92: "cheer", 122: "pot_small", 142: "pot_small", 162: "pot_small", 182: "pot_small", 212: "clang"},
	"bat": {20: "whoosh", 44: "bat", 48: "slide_up", 60: "cheer", 122: "ting", 172: "slide_down", 204: "slam"},
}

var sim: MatchSim
var views: Array                # both fighter views
var stage_view: StageView
var effects: Effects
var kind := ""                  # which ending, "" while there is none
var time := 0
var home := Vector2.ZERO        # where the loser stood
var way := 1                    # from the winner to the loser


func _ready() -> void:
	FighterSkin.sharpen(self)
	z_index = 3


static func kinds(stage_id: String) -> Array:
	return [Stages.stage(stage_id)["finisher"], "pot", "bat"]


func on_tick() -> void:
	if sim.finisher < 0 or (sim.phase == MatchSim.Phase.FINISHER and sim.finisher_ticks == 0):
		return
	var winner: FighterView = views[sim.match_winner]
	var loser: FighterView = views[1 - sim.match_winner]
	time += 1
	if kind == "":
		kind = kinds(stage_view.id)[sim.finisher]
		home = loser.now
		way = winner.fighter.facing
		loser.away = true
		stage_view.behind = _draw_behind
	winner.pose = _winner_pose()
	z_index = -1 if kind == "rickshaw" and time < 116 else 3       # it comes from behind
	if NOISES[kind].has(time):
		Sound.play(NOISES[kind][time])
	_make_effects(winner.now)
	queue_redraw()


## 0 before "from", 1 after "to", and smoothly in between.
func _part(from: float, to: float, smooth := true) -> float:
	var part := clampf((time - from) / (to - from), 0.0, 1.0)
	return smoothstep(0.0, 1.0, part) if smooth else part


func _winner_pose() -> String:
	var wave := "win_2" if time / 40 % 2 == 0 else "win_%d" % (time / 14 % 2)
	match kind:
		"kite", "pot":
			if time < 60:
				return "taunt_%d" % mini(3, time / 9)
			return "idle_%d" % (time / 9 % 4) if time < 96 else wave
		"splash":
			if time < 60:
				return "idle_0" if time < 18 else "kick_0" if time < 28 else "kick_1" if time < 36 else "kick_2" if time < 50 else "kick_3"
			if time > 104 and time < 132:
				return "throw_1" if time < 114 else "throw_2"
			return "idle_%d" % (time / 9 % 4) if time < 104 else wave
		"rickshaw":
			return "idle_%d" % (time / 9 % 4) if time < 84 else "taunt_%d" % mini(3, (time - 84) / 8) if time < 130 else wave
		"bat":
			if time < 66:
				return "slam_0" if time < 14 else "heavy_0" if time < 38 else "heavy_1" if time < 54 else "heavy_2"
			return "idle_%d" % (time / 9 % 4) if time < 130 else wave
	return ""


func _make_effects(winner_at: Vector2) -> void:
	var x := home.x
	match kind:
		"splash":
			if time == 38:
				effects.show_picture("hit_heavy", home + Vector2(-10 * way, -66), 3)
				effects.add_shake(8)
		"rickshaw":
			if time == 76:
				effects.show_picture("hit_light", home + Vector2(-10 * way, -40), 3)
				effects.add_shake(5)
			if time > 20 and time < 210 and time % 11 == 0:
				effects.dust(_rickshaw_x() - 60 * way, 0.7)
		"pot":
			if time == 72:
				effects.add_shake(11)
				for i in 3:
					effects.dust(x + (i - 1) * 30, 1.6)
				effects.throw_pieces(46, home + Vector2(0, -8), [Color("fff4d8"), Color("ffe9b0"), Color("f8c860"), Color("b8602c")], 7.0,
					{"from": PI * 1.05, "to": PI * 1.95, "pull": 0.3})
			if time == 212:
				effects.add_shake(5)
				effects.dust(_pot_x(), 1.5)
		"bat":
			if time == 44:
				effects.show_picture("hit_ko", home + Vector2(-8 * way, -62), 2)
				effects.add_shake(11)
				effects.add_flash(0.6)
			if time == 122:
				effects.show_picture("twinkle", _sky_spot(), 5)
			if time == 204:
				effects.dust(home.x + 40 * way, 1.8)
				effects.add_shake(8)
	if time == 100 or time == 160:
		stage_view.cheer(4.0)


# --- Drawing --------------------------------------------------------------------------

func _loser(on: CanvasItem, frame: String, at: Vector2, zoom := 1.0, turn := 0.0, low := -500.0, high := 500.0, facing := 0) -> void:
	var view: FighterView = views[1 - sim.match_winner]
	view.skin.draw(on, frame, at, facing if facing != 0 else -way, view.tint, view.base_light, zoom, turn, low, high)


## Spins around the middle of the body instead of the feet.
func _spin(on: CanvasItem, frame: String, middle: Vector2, turn: float, zoom := 1.0) -> void:
	_loser(on, frame, middle + Vector2(0, 52 * zoom).rotated(turn), zoom, turn)


func _dizzy(x := 0.0) -> void:
	FighterView.draw_shadow(self, home.x + x)
	_loser(self, "hurt_%d" % (time / 26 % 2), home + Vector2(x, 0))
	FighterView.draw_stars(self, home + Vector2(x + 14 * way, -108), time)


func _draw() -> void:
	match kind:
		"kite":
			_draw_kite()
		"splash":
			if time < 38:
				_dizzy()
			elif time < 66:
				_fly_overboard(self)
			if time > 112 and time < 158:
				var part := _part(112, 158, false)
				var from: Vector2 = views[sim.match_winner].now + Vector2(44 * way, -50)
				Stages.draw(self, "props/life_ring", from.lerp(_water_spot(), part) + Vector2(0, -sin(part * PI) * 70), 0, Color.WHITE, part * 9.0,
					Vector2.ONE * (1.0 - part * 0.3))
		"rickshaw":
			_draw_rickshaw()
		"pot":
			_draw_pot()
		"bat":
			_draw_bat()


## Drawn behind the ground and the railing.
func _draw_behind(on: CanvasItem) -> void:
	if kind != "splash" or time < 66:
		return
	if time < 97:
		_fly_overboard(on)
	elif time < 124:
		Stages.draw(on, "props/splash", _water_spot() + Vector2(0, 6), (time - 97) / 3)
	if time > 128:
		var up := sin(time * 0.07) * 1.5
		var spot := _water_spot() + Vector2(0, up)
		var frame := "win_%d" % (time / 10 % 2)
		_loser(on, frame, spot + Vector2(0, 66 * 0.8), 0.8, sin(time * 0.05) * 0.06, 66, 500, -way)
		on.draw_rect(Rect2(spot + Vector2(-20, 0), Vector2(40, 1)), Color("9aa8e0"))
		on.draw_rect(Rect2(spot + Vector2(-12 - absf(up) * 2, 3), Vector2(24 + absf(up) * 4, 0.5)), Color("5a6ab0"))
	if time >= 158:
		Stages.draw(on, "props/life_ring", _water_spot() + Vector2(0, sin(time * 0.07) * 1.5 - 1), 0, Color.WHITE, 0.0, Vector2(1.6, 0.5))


func _in_view(x: float) -> float:
	return clampf(x, stage_view.camera - stage_view.half_view + 50, stage_view.camera + stage_view.half_view - 50)


func _water_spot() -> Vector2:
	return Vector2(_in_view(home.x + 84 * way), -42)


func _fly_overboard(on: CanvasItem) -> void:
	var part := _part(38, 97, false)
	var middle := (home + Vector2(0, -52)).lerp(_water_spot(), part) + Vector2(0, -sin(part * PI) * 112)
	_spin(on, "fall_0" if part < 0.5 else "fall_1", middle, part * 9.5 * way, 1.0 - part * 0.4)


# The kite comes down, the loser holds on, and off they go to the sunset.
func _draw_kite() -> void:
	var off := _part(92, 236)
	var grip := Vector2(home.x, -212)
	var from := Vector2(home.x - 260 * way, -420)
	var goal := Vector2(stage_view.camera + 40 * way, -196)
	var at := from.lerp(grip, _part(12, 70))
	if time > 92:
		at = grip.lerp(goal, off) + Vector2(sin(time * 0.05) * 26 * off * (1.0 - off * 0.4), -sin(off * PI) * 26)
	var zoom := lerpf(1.0, 0.13, off)
	var turn := sin(time * 0.08) * 0.14
	if time < 92:
		var pull := -4.0 * absf(sin((time - 70) * 0.5)) if time > 70 else 0.0
		_dizzy() if time < 72 else _loser(self, "win_1", home + Vector2(0, pull))
	else:
		_loser(self, "win_%d" % (time / 9 % 2), at + Vector2(0, 208 * zoom).rotated(turn), zoom, turn)
		FighterView.draw_shadow(self, home.x, 1.0 - _part(92, 130))
	Stages.draw(self, "props/big_kite", at, 0, Color.WHITE, turn, Vector2.ONE * zoom)


func _rickshaw_x() -> float:
	var bump := home.x - 84 * way
	if time < 76:
		return lerpf(home.x - 560 * way, bump, _part(8, 76, false))
	if time < 118:
		return lerpf(bump, home.x + 46 * way, _part(76, 118, false))
	return home.x + 46 * way + 760 * way * pow(_part(126, 212, false), 1.6)


# It arrives behind the winner, the loser lands on the seat, and it rides away.
func _draw_rickshaw() -> void:
	var x := _rickshaw_x()
	var frame := time / 6 % 4 if time < 118 or time > 126 else 0
	var seat := Vector2(x - 47 * way, -20)
	if time < 76:
		_dizzy()
	FighterView.draw_shadow(self, x + 60 * way)
	FighterView.draw_shadow(self, x - 46 * way)
	Stages.draw(self, "props/rickshaw", Vector2(roundf(x), 2), frame, Color.WHITE, 0.0, Vector2(way, 1))
	if time >= 76 and time < 116:
		var part := _part(76, 116, false)
		_spin(self, "fall_0", (home + Vector2(0, -52)).lerp(seat + Vector2(0, -44), part) + Vector2(0, -sin(part * PI) * 130), part * TAU * way, 1.0)
	elif time >= 116:
		_loser(self, "crouch" if time < 126 or time / 12 % 2 == 0 else "squat", seat, 0.92, 0.0, 22, 500, way)
		Stages.draw(self, "props/seat_front", Vector2(roundf(x), 2), 0, Color.WHITE, 0.0, Vector2(way, 1))


func _pot_x() -> float:
	return home.x + 74 * way * _part(116, 200, false)


# Lunch is served. After a moment the pot grows legs and walks away.
func _draw_pot() -> void:
	if time < 72:
		_dizzy()
		draw_rect(Rect2(home.x - 46 * _part(20, 70), 0, 92 * _part(20, 70), 3), Color(0, 0, 0, 0.4))
		if time > 40:
			var fall := _part(40, 72, false)
			Stages.draw(self, "props/pot", home + Vector2(0, lerpf(-420, 2, fall * fall)))
		return
	Stages.draw(self, "props/rice", home + Vector2(0, 7), 0, Color.WHITE, 0.0, Vector2.ONE * (0.6 + 0.4 * _part(72, 84)))
	var x := _pot_x()
	var lift := 26.0 * _part(108, 118) * (1.0 - _part(200, 212, false))
	var wobble := sin((time - 72) * 0.45) * 0.16 * (1.0 - _part(72, 108))
	if time > 116 and time < 206:
		wobble = sin(time * 0.31) * 0.07
	var squash := 1.0 + 0.25 * sin(_part(72, 82, false) * PI)
	FighterView.draw_shadow(self, x, 1.5)
	if lift > 1:
		_loser(self, "walk_%d" % (time / 5 % 8), Vector2(x, 0), 1.0, 0.0, 0, lift + 6, way)
	if time > 214:
		_loser(self, "lying", Vector2(x + 6 * way, 1), 1.0, 0.0, 0, 13)
	Stages.draw(self, "props/pot", Vector2(roundf(x), 2 - lift), 0, Color.WHITE, wobble, Vector2(squash, 2.0 - squash))
	if time > 76:
		FighterView.draw_stars(self, Vector2(x, -72 - lift), time)


func _sky_spot() -> Vector2:
	return Vector2(_in_view(home.x + 210 * way), -214)


# One clean hit, over the boundary.
func _draw_bat() -> void:
	var winner: Vector2 = views[sim.match_winner].now
	if time < 44:
		_dizzy()
	elif time < 122:
		var part := _part(44, 122, false)
		var middle := (home + Vector2(0, -52)).lerp(_sky_spot(), 1.0 - pow(1.0 - part, 1.7))
		_spin(self, "fall_0", middle, part * 26 * way, lerpf(1.0, 0.06, pow(part, 0.7)))
	elif time >= 172 and time < 204:
		var part := _part(172, 204, false)
		FighterView.draw_shadow(self, home.x + 40 * way, part)
		_spin(self, "fall_1", Vector2(home.x + 40 * way, lerpf(-420, -16, part * part)), part * 5 * way)
	elif time >= 204:
		var bounce := absf(sin(_part(204, 222, false) * PI)) * 8
		FighterView.draw_shadow(self, home.x + 40 * way)
		_loser(self, "lying", Vector2(home.x + 40 * way, -bounce))
		FighterView.draw_stars(self, Vector2(home.x + 40 * way, -34), time)
	if time < 130:
		# The bat, in the hand of each stance.
		var hold := [Vector2(-22, -88), -0.5]
		if time >= 14 and time < 38:
			hold = [Vector2(-21, -79), -1.1]
		elif time >= 38 and time < 54:
			hold = [Vector2(62, -74), lerpf(0.6, 1.9, _part(38, 46))]
		elif time >= 54 and time < 66:
			hold = [Vector2(48, -79), 0.4]
		elif time >= 66:
			hold = [Vector2(-8, -64), -0.9]
		Stages.draw(self, "props/bat", winner + Vector2(hold[0].x * way, hold[0].y), 0, Color.WHITE, hold[1] * way, Vector2(way, 1))
