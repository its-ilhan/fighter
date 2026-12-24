extends RefCounted
## One fighter: position, health, what it is doing, and its state machine.
## No drawing and no Godot physics in here, only whole numbers.

const Bits := preload("res://scripts/core/input_bits.gd")
const FighterData := preload("res://scripts/core/fighter_data.gd")

enum State { IDLE, WALK_F, WALK_B, CROUCH, BLOCK, RUN, PREJUMP, JUMP, LAND, ATTACK,
	BLOCKSTUN, HITSTUN, LAUNCHED, THROWING, HELD, DOWN, GETUP, KO, WIN, DIZZY }

const HISTORY := 48
const EARLY := 6             # ticks an attack button may come before the last direction
const NOT_PRESSED := 99
const THROW_HOLD := 16      # ticks the victim is held before being thrown
const THROW_END := 36
const THROW_ESCAPE := 10    # ticks the victim has to break free
const SAFE_TICKS := 8       # no throws right after getting up or recovering

var data: FighterData

# --- Everything below is the fighter's full state. It is all saved by save().
var x := 0
var y := 0            # height above the ground
var vx := 0
var vy := 0
var push_vx := 0      # sliding back after a hit or a block
var facing := 1       # 1 = looking right, -1 = looking left
var health := 0
var state: int = State.IDLE
var state_frame := 1  # 1 on the first tick of a state
var move := -1        # which move, while attacking
var move_hit := 0     # 0 = not connected yet, 1 = hit, 2 = blocked
var low := 0          # 1 while crouching
var stun := 0
var hitstop := 0
var combo := 0        # hits taken in the current combo
var juggle := 0
var air_used := 0
var jump_dir := 0
var held := 0
var wanted := -1               # the move meant by the last button press
var wanted_age := NOT_PRESSED  # ticks since that press
var last_button := 0           # the last light or heavy press, and the ticks since then
var button_age := NOT_PRESSED
var tap_dir := 0               # last left or right tap, for double-tap to run
var tap_age := NOT_PRESSED
var run_age := NOT_PRESSED     # ticks since a double tap
var safe := 0                  # ticks left in which throws don't work on this fighter
var ball_on := 0               # the energy ball, if one is flying
var ball_x := 0
var ball_y := 0
var ball_dir := 1
var history := PackedInt32Array()
var history_pos := 0


func _init(fighter_data: FighterData) -> void:
	data = fighter_data
	history.resize(HISTORY)


func reset(start_x: int, start_facing: int) -> void:
	x = start_x
	y = 0
	vx = 0
	vy = 0
	push_vx = 0
	facing = start_facing
	health = data.stats["health"]
	state = State.IDLE
	state_frame = 1
	move = -1
	move_hit = 0
	low = 0
	stun = 0
	hitstop = 0
	combo = 0
	juggle = 0
	air_used = 0
	jump_dir = 0
	tap_dir = 0
	safe = 0
	ball_on = 0
	ball_x = 0
	ball_y = 0
	ball_dir = 1
	history.fill(0)
	history_pos = 0
	clear_buffer()


# --- Input ------------------------------------------------------------------

## Stores this tick's controls. Runs even during hitstop, so presses aren't lost.
func read_input(bits: int) -> void:
	bits = Bits.clean(bits)
	var pressed := bits & ~held
	held = bits
	history_pos = (history_pos + 1) % HISTORY
	history[history_pos] = bits
	tap_age = mini(tap_age + 1, NOT_PRESSED)
	run_age = mini(run_age + 1, NOT_PRESSED)
	if hitstop == 0:
		wanted_age = mini(wanted_age + 1, NOT_PRESSED)
	if pressed & (Bits.LIGHT | Bits.HEAVY | Bits.KICK | Bits.TAUNT):
		wanted = _meant_move(pressed)
		wanted_age = 0
	button_age = mini(button_age + 1, NOT_PRESSED)
	if pressed & (Bits.LIGHT | Bits.HEAVY):
		last_button = pressed & (Bits.LIGHT | Bits.HEAVY)
		button_age = 0
	elif pressed & (Bits.LEFT | Bits.RIGHT) and button_age <= EARLY:
		# On a keyboard the button often comes a moment before the last direction.
		# Down has to be older than the button: "heavy, down, forward, heavy" is a combo.
		var late := _special(last_button) if _was_down(button_age + 1) else -1
		if late >= 0:
			wanted = late
			wanted_age = 0
			button_age = NOT_PRESSED
	for direction: int in [1, -1]:
		if pressed & (Bits.RIGHT if direction == 1 else Bits.LEFT):
			if tap_dir == direction and tap_age <= data.stats["tap_frames"]:
				run_age = 0
			tap_dir = direction
			tap_age = 0


func clear_buffer() -> void:
	wanted = -1
	wanted_age = NOT_PRESSED
	button_age = NOT_PRESSED
	tap_age = NOT_PRESSED
	run_age = NOT_PRESSED


## The move a button press means, decided at the moment it is pressed.
func _meant_move(pressed: int) -> int:
	var crouching := held & Bits.DOWN
	if pressed & (Bits.LIGHT | Bits.HEAVY):
		if held & Bits.LIGHT and held & Bits.HEAVY:
			return data.move_ids["throw"]
		var special := _special(pressed)
		if special >= 0:
			return special
	if pressed & Bits.HEAVY:
		return data.move_ids["uppercut" if crouching else "heavy_punch"]
	if pressed & Bits.KICK:
		return data.move_ids["sweep" if crouching else "kick"]
	if pressed & Bits.LIGHT:
		return data.move_ids["crouch_punch" if crouching else "light_punch"]
	return data.move_ids["taunt"]


## The last move asked for, if the press is still fresh enough to count, or -1.
## This is the input buffer: pressing slightly too early still works.
func buffered_move() -> int:
	return wanted if wanted_age <= data.stats["buffer_frames"] else -1


## True if down was pressed shortly before the tick that is this old.
func _was_down(age: int) -> bool:
	for i in range(age, mini(age + _motion_ticks(), HISTORY)):
		if _down(i):
			return true
	return false


func _motion_ticks() -> int:
	return mini(data.stats["motion_frames"], HISTORY / 2 - 2)


## The special move for a light or heavy press after these directions, or -1.
func _special(button: int) -> int:
	match motion():
		1:
			if button & Bits.HEAVY:
				return data.move_ids["charge"]
			if ball_on == 0:                # one ball at a time: until then it's a punch
				return data.move_ids["energy_ball"]
		-1:
			return data.move_ids["ground_slam"]
	return -1


## 1 after "down, forward", -1 after "down, back", 0 after anything else. Rolling from one
## key to the next works, and so does tapping them one by one: only the order counts, and
## that there isn't too long between them.
func motion() -> int:
	var steps := _motion_ticks()
	for i in steps:
		var side := _side(i)
		# The moment that forward or back was pressed, or was left when down was let go.
		if side == 0 or (side == _side(i + 1) and not (_down(i + 1) and not _down(i))):
			continue
		for j in range(i + 1, i + 1 + steps):
			if _down(j):
				return side * facing
		return 0
	return 0


func _past(age: int) -> int:
	return history[posmod(history_pos - age, HISTORY)]


func _side(age: int) -> int:
	var bits := _past(age)
	return 1 if bits & Bits.RIGHT else (-1 if bits & Bits.LEFT else 0)


func _down(age: int) -> bool:
	return _past(age) & Bits.DOWN != 0


# --- State machine ----------------------------------------------------------

func set_state(new_state: int) -> void:
	state = new_state
	state_frame = 1


func is_airborne() -> bool:
	return y > 0 and state != State.HELD or state == State.JUMP or state == State.LAUNCHED


func is_neutral() -> bool:
	return state <= State.BLOCK


func can_be_hit() -> bool:
	if state == State.LAUNCHED:
		return juggle < data.stats["max_juggle"]
	return state < State.LAUNCHED


func can_be_thrown() -> bool:
	return safe == 0 and not is_airborne() and state <= State.ATTACK and state != State.PREJUMP


func update(other_x: int) -> void:
	state_frame += 1
	safe = maxi(0, safe - 1)
	match state:
		State.IDLE, State.WALK_F, State.WALK_B, State.CROUCH, State.BLOCK, State.RUN:
			_neutral(other_x)
		State.PREJUMP:
			if state_frame > data.stats["prejump_frames"]:
				set_state(State.JUMP)
				vy = data.stats["jump_speed"]
				vx = jump_dir * data.stats["jump_travel"]
				air_used = 0
		State.JUMP:
			var next := buffered_move()
			if air_used == 0 and next >= 0 and next != data.move_ids["taunt"]:
				air_used = 1
				_start_move(data.move_ids["jump_kick"])
		State.LAND:
			if state_frame > data.stats["land_frames"]:
				_neutral(other_x)
		State.ATTACK:
			_attack(other_x)
		State.BLOCKSTUN:
			low = 1 if held & Bits.DOWN else 0
			stun -= 1
			if stun <= 0:
				safe = SAFE_TICKS
				_neutral(other_x)
		State.HITSTUN:
			stun -= 1
			if stun <= 0:
				safe = SAFE_TICKS
				_neutral(other_x)
		State.THROWING:
			if state_frame > THROW_END:
				_neutral(other_x)
		State.DOWN:
			if state_frame > data.stats["down_frames"]:
				set_state(State.GETUP)
		State.GETUP:
			if state_frame > data.stats["getup_frames"]:
				safe = SAFE_TICKS
				_neutral(other_x)


## Free to act: turn to the opponent, then block, attack, jump, crouch or walk.
func _neutral(other_x: int) -> void:
	combo = 0
	juggle = 0
	stun = 0
	vx = 0
	move = -1
	low = 0
	if other_x != x:
		facing = 1 if other_x > x else -1

	var forward := 0
	if held & Bits.RIGHT:
		forward = facing
	elif held & Bits.LEFT:
		forward = -facing

	if held & Bits.BLOCK:
		low = 1 if held & Bits.DOWN else 0
		# Standing guard can shuffle slowly. Crouching guard stays put.
		if low == 0:
			vx = forward * facing * data.stats["walk_block"]
		_keep_state(State.BLOCK)
		return
	var next := buffered_move()
	if next >= 0 and not (data.moves[next]["shoots"] and ball_on == 1):
		_start_move(next)
		return
	if held & Bits.UP:
		jump_dir = forward * facing
		set_state(State.PREJUMP)
	elif held & Bits.DOWN:
		low = 1
		_keep_state(State.CROUCH)
	elif forward > 0:
		# Double-tap forward runs for as long as forward is held.
		if state == State.RUN or (run_age <= 5 and tap_dir == facing):
			vx = facing * data.stats["run"]
			_keep_state(State.RUN)
		else:
			vx = facing * data.stats["walk_forward"]
			_keep_state(State.WALK_F)
	elif forward < 0:
		vx = -facing * data.stats["walk_back"]
		_keep_state(State.WALK_B)
	else:
		_keep_state(State.IDLE)


func _keep_state(new_state: int) -> void:
	if state != new_state:
		set_state(new_state)


func _start_move(id: int) -> void:
	set_state(State.ATTACK)
	move = id
	move_hit = 0
	low = 1 if data.moves[id]["stance"] == "crouch" else 0
	if data.moves[id]["stance"] != "air":
		vx = 0
	wanted = -1
	wanted_age = NOT_PRESSED
	if data.moves[id]["special"]:
		history.fill(held)            # the same directions don't count twice


func _attack(other_x: int) -> void:
	var info := data.moves[move]
	var next := buffered_move()
	# Light and heavy are never pressed on exactly the same tick, so the first
	# few ticks of a punch can still turn into a throw.
	if next == data.move_ids["throw"] and state_frame <= 4 and info["stance"] != "air" and move != next:
		_start_move(next)
		return
	# The same goes for special moves, when the button came a little early.
	if next >= 0 and data.moves[next]["special"] and state_frame <= EARLY + 2 and info["button"]:
		_start_move(next)
		return
	# A move that connected can be cancelled into certain other moves: a combo.
	if move_hit != 0 and next in info["cancel"] and not (data.moves[next]["shoots"] and ball_on == 1):
		_start_move(next)
		return
	if state_frame > info["total"]:
		if info["stance"] == "air":
			move = -1
			set_state(State.JUMP)
		else:
			_neutral(other_x)
		return
	if info["stance"] != "air":
		var sliding: bool = state_frame >= info["slide_from"] and state_frame <= info["slide_to"]
		vx = facing * info["slide_speed"] if sliding else 0
	if info["shoots"] and state_frame == info["startup"] + 1:
		ball_on = 1
		ball_dir = facing
		ball_x = x + facing * info["ball_start"][0]
		ball_y = info["ball_start"][1]


## Moves the fighter by its speed. Walls are handled by the match.
func move_body() -> void:
	x += vx + push_vx
	var friction: int = data.stats["friction"]
	if push_vx > 0:
		push_vx = maxi(0, push_vx - friction)
	elif push_vx < 0:
		push_vx = mini(0, push_vx + friction)
	if not is_airborne():
		return
	y += vy
	vy -= data.stats["gravity"]
	if y <= 0 and vy < 0:
		y = 0
		vy = 0
		vx = 0
		move = -1
		if state == State.LAUNCHED:
			set_state(State.KO if health <= 0 else State.DOWN)
		else:
			set_state(State.LAND)


# --- Which picture to show ---------------------------------------------------

## The sprite frame for right now. The hitboxes belong to the frame, so what you
## see is always what can hit and be hit.
func frame_id() -> int:
	return data.frame_ids[_frame_name()] if state != State.ATTACK else data.moves[move]["timeline"][state_frame - 1]


func _frame_name() -> String:
	var t := state_frame - 1
	match state:
		State.WALK_F:
			return "walk_%d" % (t / 5 % 8)
		State.WALK_B:
			return "walk_%d" % (7 - t / 6 % 8)
		State.RUN:
			return "run_%d" % (t / 5 % 4)
		State.CROUCH:
			return "squat" if t < 3 else "crouch"
		State.BLOCK:
			if low == 1:
				return "block_low"
			return "block_walk_%d" % (t / 8 % 4) if vx != 0 else "block_high"
		State.BLOCKSTUN:
			return "block_low" if low == 1 else "block_high"
		State.PREJUMP, State.LAND:
			return "squat"
		State.JUMP:
			if vy > 4 * FighterData.SUB:
				return "jump_0"
			return "jump_1" if vy > -5 * FighterData.SUB else "jump_2"
		State.HITSTUN:
			if low == 1:
				return "hurt_low"
			return "hurt_0" if t < 2 or stun < 6 else "hurt_1"
		State.LAUNCHED:
			return "fall_0" if vy > 0 else "fall_1"
		State.THROWING:
			return "throw_1" if t < THROW_HOLD else "throw_2"
		State.HELD:
			return "hurt_1"
		State.DOWN, State.KO:
			return "lying"
		State.GETUP:
			return "get_up_0" if t < 11 else "get_up_1"
		State.WIN:
			return "win_2" if t < 40 else "win_%d" % (t / 14 % 2)
		State.DIZZY:
			return "hurt_%d" % (t / 26 % 2)
	return "idle_%d" % (t / 9 % 4)


# --- Boxes: [left, bottom, width, height] in match coordinates ---------------

func place_box(box: Array[int]) -> Array[int]:
	var left := x + box[0] if facing > 0 else x - box[0] - box[2]
	return [left, y + box[1], box[2], box[3]]


func hurtboxes() -> Array:
	if not can_be_hit():
		return []
	return data.frame_hurt[frame_id()].map(place_box)


func hitboxes() -> Array:
	if state != State.ATTACK or move_hit != 0:
		return []
	var info := data.moves[move]
	if state_frame <= info["startup"] or state_frame > info["startup"] + info["active"]:
		return []
	return data.frame_hit[frame_id()].map(place_box)


func ballbox() -> Array:
	if ball_on == 0:
		return []
	var box: Array[int] = data.moves[data.move_ids["energy_ball"]]["ball_box"]
	return [ball_x + box[0], ball_y + box[1], box[2], box[3]]


func pushbox() -> Array:
	if state >= State.LAUNCHED:
		return []
	return place_box(data.stats["push_air" if is_airborne() else ("push_crouch" if low == 1 else "push_stand")])


# --- Saving and loading, used by replays now and online play later -----------

func save() -> PackedInt64Array:
	var out := PackedInt64Array([x, y, vx, vy, push_vx, facing, health, state, state_frame,
		move, move_hit, low, stun, hitstop, combo, juggle, air_used, jump_dir, held,
		wanted, wanted_age, tap_dir, tap_age, run_age, safe, ball_on, ball_x, ball_y, ball_dir,
		history_pos, last_button, button_age])
	for value in history:
		out.append(value)
	return out


func restore(s: PackedInt64Array) -> void:
	x = s[0]
	y = s[1]
	vx = s[2]
	vy = s[3]
	push_vx = s[4]
	facing = s[5]
	health = s[6]
	state = s[7]
	state_frame = s[8]
	move = s[9]
	move_hit = s[10]
	low = s[11]
	stun = s[12]
	hitstop = s[13]
	combo = s[14]
	juggle = s[15]
	air_used = s[16]
	jump_dir = s[17]
	held = s[18]
	wanted = s[19]
	wanted_age = s[20]
	tap_dir = s[21]
	tap_age = s[22]
	run_age = s[23]
	safe = s[24]
	ball_on = s[25]
	ball_x = s[26]
	ball_y = s[27]
	ball_dir = s[28]
	history_pos = s[29]
	last_button = s[30]
	button_age = s[31]
	for i in HISTORY:
		history[i] = s[32 + i]
