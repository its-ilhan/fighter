extends RefCounted
## One player's controls for one tick, packed into a single whole number.
## Small and exact, so it can be recorded for replays and later sent online.

const UP := 1
const DOWN := 2
const LEFT := 4
const RIGHT := 8
const LIGHT := 16
const HEAVY := 32
const KICK := 64
const BLOCK := 128
const TAUNT := 256


## Opposite directions cancel out, so a keyboard can't do what a stick can't.
static func clean(bits: int) -> int:
	if bits & LEFT and bits & RIGHT:
		bits &= ~(LEFT | RIGHT)
	if bits & UP and bits & DOWN:
		bits &= ~(UP | DOWN)
	return bits


## Direction as a number-pad digit, seen from the fighter's own side:
## 6 = forward, 4 = back, 2 = down, 8 = up, 3 = down-forward, 5 = nothing.
static func numpad(bits: int, facing: int) -> int:
	var h := 0
	if bits & RIGHT:
		h += 1
	if bits & LEFT:
		h -= 1
	h *= facing
	var v := 0
	if bits & UP:
		v += 1
	if bits & DOWN:
		v -= 1
	return 5 + h + 3 * v
