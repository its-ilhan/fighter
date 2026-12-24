extends "res://scripts/screens/screen.gd"
## Every move and how to do it, with your last fighter showing the chosen one.

const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const FighterData := preload("res://scripts/core/fighter_data.gd")
const TIPS := {
	"light_punch": "QUICK. COMBOS INTO ALMOST ANYTHING", "heavy_punch": "SLOWER, HURTS MORE",
	"kick": "GOOD REACH", "crouch_punch": "QUICK, FROM A CROUCH", "uppercut": "HITS JUMPING OPPONENTS",
	"sweep": "MUST BE BLOCKED CROUCHING", "jump_kick": "MUST BE BLOCKED STANDING",
	"charge": "RUSHES FORWARD AND KNOCKS DOWN", "ground_slam": "SLOW. MUST BE BLOCKED CROUCHING",
	"energy_ball": "HITS FROM FAR AWAY. ONE AT A TIME", "throw": "BEATS BLOCKING. PRESS IT TOO TO ESCAPE",
	"taunt": "JUST FOR SHOW",
}

## The keys of every move, in order. More than one in a step means together.
const KEYS := {
	"light_punch": [["light"]], "heavy_punch": [["heavy"]], "kick": [["kick"]], "crouch_punch": [["down", "light"]],
	"uppercut": [["down", "heavy"]], "sweep": [["down", "kick"]], "jump_kick": [["up"], ["kick"]],
	"charge": [["down"], ["forward"], ["heavy"]], "ground_slam": [["down"], ["back"], ["light"]],
	"energy_ball": [["down"], ["forward"], ["light"]], "throw": [["light", "heavy"]], "taunt": [["taunt"]],
}

var data := FighterData.new()
var index := 0
var play_clock := 0


func _ready() -> void:
	data.load_fighter()


func on_action(action: String, _player: int) -> void:
	if action in ["up", "down"]:
		index = posmod(index + (1 if action == "down" else -1), data.moves.size())
		play_clock = 0
		Sound.play("move")
	elif action in ["back", "ok", "start"]:
		Sound.play("back")
		app.pop()


func on_event(event: InputEvent) -> bool:
	if event is InputEventMouseButton and event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
		on_action("up" if event.button_index == MOUSE_BUTTON_WHEEL_UP else "down", 0)
		return true
	if event is InputEventMouse:
		for i in data.moves.size():
			if i != index and Rect2(20, 54 + i * 17, 410, 17).has_point(mouse_at(event)):
				index = i
				play_clock = 0
				Sound.play("move")
	return false


func _physics_process(delta: float) -> void:
	super(delta)
	play_clock += 1


func _draw() -> void:
	Ui.backdrop(self)
	Ui.center(self, "MOVES", 36, Ui.GOLD, 24)
	for i in data.moves.size():
		var y := 66 + i * 17
		var color := Ui.GOLD if i == index else Ui.CREAM
		if i == index:
			draw_rect(Rect2(20, y - 12, 410, 16), Color(Ui.GOLD, 0.16))
		Ui.text(self, data.moves[i]["name"].to_upper(), Vector2(28, y), color)
		Ui.text(self, _short(data.moves[i]["input"]), Vector2(148, y), color if i == index else Ui.GREY)
	Ui.panel(self, Rect2(444, 52, 176, 210))
	var move: Dictionary = data.moves[index]
	var timeline: Array = move["timeline"]
	# Half speed, with a pause, so it is easy to see.
	var t := play_clock / 2 % (timeline.size() + 25)
	var frame: String = data.frame_names[timeline[t]] if t < timeline.size() else "idle_0"
	AvatarStore.skin(Settings.fighters[0]).draw(self, frame, Vector2(514, 246), 1, Ui.COLOURS[0], Color.WHITE, 1.4)
	if move["damage"] > 0:
		Ui.text(self, "DAMAGE %d" % move["damage"], Vector2(454, 70), Ui.GREY)
	Ui.center(self, TIPS.get(move["id"], ""), 276, Ui.GREEN)
	for player in 2:
		Ui.center(self, "PLAYER %d: %s" % [player + 1, _keys(move["id"], player)], 294, Ui.COLOURS[player].lightened(0.25), 8, 176 + 288 * player)
	Ui.center(self, "FORWARD = TOWARDS THE OTHER FIGHTER, BACK = AWAY", 310, Ui.CREAM)
	Ui.center(self, "COMBO: LIGHT, THEN HEAVY, THEN CHARGE    RUN: TAP FORWARD TWICE", 325, Ui.CREAM)
	Ui.center(self, "UP / DOWN OR MOUSE: LOOK    ESC: BACK", 346, Ui.GREY)


func _short(how: String) -> String:
	return how.to_upper()


## With the player's own keys, as if player 1 is on the left and player 2 on the right.
func _keys(id: String, player: int) -> String:
	var steps := []
	for step: Array in KEYS.get(id, []):
		steps.append(" + ".join(step.map(func(action: String) -> String:
			if action in ["forward", "back"]:
				action = "right" if (action == "forward") == (player == 0) else "left"
			return Settings.key_name(Settings.keys[player][Settings.ACTIONS.find(action)]))))
	return ", ".join(steps)
