extends RefCounted
## One fighter: position, health, what it is doing, and its state machine.
## No drawing and no Godot physics in here, only whole numbers.

const Bits := preload("res://scripts/core/input_bits.gd")
const FighterData := preload("res://scripts/core/fighter_data.gd")

enum State { IDLE, WALK_F, WALK_B, CROUCH, BLOCK, PREJUMP, JUMP, LAND, ATTACK,
	BLOCKSTUN, HITSTUN, LAUNCHED, DOWN, GETUP, KO, WIN }

const HISTORY := 24
const NOT_PRESSED := 99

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
var wanted := -1               # the ground move meant by the last button press
var wanted_age := NOT_PRESSED  # ticks since that press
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
	if hitstop == 0:
		wanted_age = mini(wanted_age + 1, NOT_PRESSED)
	if pressed & (Bits.LIGHT | Bits.HEAVY | Bits.KICK):
		wanted = _meant_move(pressed)
		wanted_age = 0


func clear_buffer() -> void:
	wanted = -1
	wanted_age = NOT_PRESSED


## The move a button press means, decided at the moment it is pressed.
func _meant_move(pressed: int) -> int:
	var crouching := held & Bits.DOWN
	if pressed & (Bits.LIGHT | Bits.HEAVY) and did_quarter_circle():
		return data.move_ids["lunge_punch"]
	if pressed & Bits.HEAVY:
		return data.move_ids["uppercut" if crouching else "heavy_punch"]
	if pressed & Bits.KICK:
		return data.move_ids["sweep" if crouching else "kick"]
	return data.move_ids["crouch_punch" if crouching else "light_punch"]


## The last move asked for, if the press is still fresh enough to count, or -1.
## This is the input buffer: pressing slightly too early still works.
func buffered_move() -> int:
	return wanted if wanted_age <= data.stats["buffer_frames"] else -1


## True if down, down-forward, forward was rolled in the last few ticks.
func did_quarter_circle() -> bool:
	const MOTION := [6, 3, 2]
	var found := 0
	for i in data.stats["motion_frames"]:
		var bits := history[posmod(history_pos - i, HISTORY)]
		if Bits.numpad(bits, facing) == MOTION[found]:
			found += 1
			if found == MOTION.size():
				return true
	return false


# --- State machine ----------------------------------------------------------

func set_state(new_state: int) -> void:
	state = new_state
	state_frame = 1


func is_airborne() -> bool:
	return y > 0 or state == State.JUMP or state == State.LAUNCHED


func is_neutral() -> bool:
	return state <= State.BLOCK


func can_be_hit() -> bool:
	if state == State.LAUNCHED:
		return juggle < data.stats["max_juggle"]
	return state < State.DOWN


func update(other_x: int) -> void:
	state_frame += 1
	match state:
		State.IDLE, State.WALK_F, State.WALK_B, State.CROUCH, State.BLOCK:
			_neutral(other_x)
		State.PREJUMP:
			if state_frame > data.stats["prejump_frames"]:
				set_state(State.JUMP)
				vy = data.stats["jump_speed"]
				vx = jump_dir * data.stats["jump_travel"]
				air_used = 0
		State.JUMP:
			if air_used == 0 and buffered_move() >= 0:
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
				_neutral(other_x)
		State.HITSTUN:
			stun -= 1
			if stun <= 0:
				_neutral(other_x)
		State.DOWN:
			if state_frame > data.stats["down_frames"]:
				set_state(State.GETUP)
		State.GETUP:
			if state_frame > data.stats["getup_frames"]:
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

	if held & Bits.BLOCK:
		low = 1 if held & Bits.DOWN else 0
		_keep_state(State.BLOCK)
		return
	var next := buffered_move()
	if next >= 0:
		_start_move(next)
		return
	var forward := 0
	if held & Bits.RIGHT:
		forward = facing
	elif held & Bits.LEFT:
		forward = -facing
	if held & Bits.UP:
		jump_dir = forward * facing
		set_state(State.PREJUMP)
	elif held & Bits.DOWN:
		low = 1
		_keep_state(State.CROUCH)
	elif forward > 0:
		vx = facing * data.stats["walk_forward"]
		_keep_state(State.WALK_F)
	elif forward < 0:
		vx = -facing * data.stats["walk_back"]
		_keep_state(State.WALK_B)
	else:
		_keep_state(State.IDLE)


func _keep_state(wanted: int) -> void:
	if state != wanted:
		set_state(wanted)


func _start_move(id: int) -> void:
	set_state(State.ATTACK)
	move = id
	move_hit = 0
	low = 1 if data.moves[id]["stance"] == "crouch" else 0
	if data.moves[id]["stance"] != "air":
		vx = 0
	clear_buffer()


func _attack(other_x: int) -> void:
	var info := data.moves[move]
	# A move that connected can be cancelled into certain other moves: a combo.
	if move_hit != 0 and not info["cancel"].is_empty():
		var next := buffered_move()
		if next in info["cancel"]:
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


# --- Boxes: [left, bottom, width, height] in match coordinates ---------------

func place_box(box: Array[int]) -> Array[int]:
	var left := x + box[0] if facing > 0 else x - box[0] - box[2]
	return [left, y + box[1], box[2], box[3]]


func _shape() -> String:
	if state == State.LAUNCHED:
		return "launched"
	if is_airborne():
		return "air"
	return "crouch" if low == 1 else "stand"


func hurtboxes() -> Array:
	if not can_be_hit():
		return []
	var boxes := [place_box(data.stats["hurt_" + _shape()])]
	# A stretched-out arm or leg can be hit too.
	if state == State.ATTACK:
		var info := data.moves[move]
		if state_frame > info["startup"] and info["limb_box"][2] > 0:
			boxes.append(place_box(info["limb_box"]))
	return boxes


func hitboxes() -> Array:
	if state != State.ATTACK or move_hit != 0:
		return []
	var info := data.moves[move]
	if state_frame <= info["startup"] or state_frame > info["startup"] + info["active"]:
		return []
	return [place_box(info["hitbox"])]


func pushbox() -> Array:
	if state == State.DOWN or state == State.KO or state == State.LAUNCHED:
		return []
	return place_box(data.stats["push_" + _shape()])


# --- Saving and loading, used by replays now and online play later -----------

func save() -> PackedInt64Array:
	var out := PackedInt64Array([x, y, vx, vy, push_vx, facing, health, state, state_frame,
		move, move_hit, low, stun, hitstop, combo, juggle, air_used, jump_dir, held,
		wanted, wanted_age, history_pos])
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
	history_pos = s[21]
	for i in HISTORY:
		history[i] = s[22 + i]
