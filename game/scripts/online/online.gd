extends Node
## Everything between "I want to play online" and the fight: finding the other player,
## swapping fighters, choosing a location together, and noticing when somebody leaves.
## The pages only look at "state" and the values below. rollback.gd runs the fight itself.

const WifiLine := preload("res://scripts/online/wifi_line.gd")
const EpicLine := preload("res://scripts/online/epic_line.gd")
const Line := preload("res://scripts/online/line.gd")
const Rollback := preload("res://scripts/online/rollback.gd")
const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const FighterData := preload("res://scripts/core/fighter_data.gd")
const Stages := preload("res://scripts/view/stages.gd")
const Settings := preload("res://scripts/app/settings.gd")

## FINDING: looking or waiting. SWAPPING: connected, the fighters are on their way.
## TOGETHER: everything is there. GONE: it's over, "problem" says why.
enum State { FINDING, SWAPPING, TOGETHER, GONE }
enum Say { HELLO, PART, GOT, VOTE, START, FIGHT, AGAIN, BYE, PING, PONG }

const LETTERS := "ABCDEFGHJKLMNPQRSTUVWXYZ"     # no I or O: they look like numbers
const CODE_LENGTH := 4
const PART_SIZE := 1000
const PARTS_ON_WAY := 64
const QUIET_SECONDS := 9.0        # without a word: the other player is gone
const LOOK_SECONDS := 14.0

static var _rules := ""

var state := State.FINDING
var problem := ""
var code := ""
var looking := false              # for a friend's code, which shouldn't take long
var line: Line                    # the one that found somebody
var lines: Array[Line] = []       # while finding: every way that is being tried
var host := false                 # decides what has to be decided once, and stands on the left

var my_name := ""
var my_fighter := ""
var my_colour := 0
var their_name := ""
var their_fighter := ""
var their_colour := 1
var share := 0.0                  # how much of their fighter is here
var ping := 0.0                   # milliseconds, there and back

var my_vote := ""                 # the location I want for the next fight
var their_vote := ""
var next_config := {}             # set when both have voted: the fight can start
var again := false                # I want a rematch
var they_again := false
var rematch := false              # both do. Then both choose a location again

var fight: Rollback
var match_number := 0
var quiet := 0.0                  # seconds since the last word

var _packer: Thread
var _pack := PackedByteArray()    # my fighter, ready to send
var _packed := false
var _heard_hello := false
var _said_hello := false
var _sent := 0
var _confirmed := 0
var _coming := PackedByteArray()
var _coming_size := -1
var _known := 0                   # how many of my ticks the other side has
var seconds := 0.0              # spent looking
var _ping_clock := 0.0
var _since_controls := 0.0


func _init() -> void:
	name = "Online"
	process_physics_priority = -10     # before the fight, so it sees the newest messages


func use(fighter: String, colour: int) -> void:
	my_fighter = fighter
	my_colour = colour
	my_name = AvatarStore.name_of(fighter) if fighter != "" else ""
	_packer = Thread.new()
	_packer.start(AvatarStore.pack.bind(fighter))


func _exit_tree() -> void:
	_say(Say.BYE)
	state = State.GONE
	for way in lines + ([line] if line != null else []):
		way.close()
	if _packer != null:
		_packer.wait_to_finish()


# --- Finding somebody ---------------------------------------------------------------------

static func new_code() -> String:
	var out := ""
	for byte in Crypto.new().generate_random_bytes(CODE_LENGTH):
		out += LETTERS[byte % LETTERS.length()]
	return out


## Shows a code and waits for the friend who types it.
func make_code() -> void:
	code = new_code()
	_try([WifiLine.new(), EpicLine.new()], func(way: Line) -> void: way.host(code))


func enter_code(words: String) -> void:
	code = words
	_try([WifiLine.new(), EpicLine.new()], func(way: Line) -> void: way.join(code))
	looking = true


## Anybody who also wants to play. Only works over the internet.
func find_anybody() -> void:
	_try([EpicLine.new()], func(way: Line) -> void: way.quick())


func _try(ways: Array, start: Callable) -> void:
	state = State.FINDING
	seconds = 0.0
	for way: Line in ways:
		if way is EpicLine and not EpicLine.can_play():
			way.free()
			continue
		lines.append(way)
		add_child(way)
		way.opened.connect(_on_opened.bind(way))
		way.failed.connect(_on_failed.bind(way))
	for way: Line in lines.duplicate():
		start.call(way)


func _on_failed(why: String, way: Line) -> void:
	lines.erase(way)
	way.close()
	way.queue_free()
	# A friend can still show up over the Wi-Fi, so that keeps looking.
	if state == State.FINDING and lines.is_empty():
		_end(why if why != "" else "NO FIGHT WITH THIS CODE")
	elif why != "":
		problem = why


func _on_opened(way: Line) -> void:
	if line != null:
		return
	line = way
	host = way.hosting
	for other in lines:
		if other != way:
			other.close()
			other.queue_free()
	lines = []
	problem = ""
	quiet = 0.0
	state = State.SWAPPING
	line.received.connect(_on_received)
	line.closed.connect(_on_closed)


func _on_closed() -> void:
	_end("%s LEFT" % who())


## The other player's name, for messages.
func who() -> String:
	return their_name if their_name != "" else "THE OTHER PLAYER"


## Ends it for a reason, and tells the other side.
func stop(why: String) -> void:
	_say(Say.BYE)
	_end(why)


func leave() -> void:
	stop("")


func _end(why: String) -> void:
	if state == State.GONE:
		return
	state = State.GONE
	problem = why
	for way in lines:
		way.close()
		way.queue_free()
	lines = []
	if line == null:
		return
	# The last words need a moment to get out.
	var old := line
	line = null
	old.received.disconnect(_on_received)
	old.reparent(get_tree().root)
	get_tree().create_timer(0.5).timeout.connect(func() -> void:
		old.close()
		old.queue_free())


# --- Talking ------------------------------------------------------------------------------

func _say(what: Say, words: Variant = null, sure := true) -> void:
	if line == null:
		return
	var out := PackedByteArray([what])
	if words is PackedByteArray:
		out.append_array(words)
	elif words != null:
		out.append_array(JSON.stringify(words).to_utf8_buffer())
	line.send(out, sure)


func _physics_process(delta: float) -> void:
	seconds += delta
	if state == State.FINDING and looking and seconds > LOOK_SECONDS:
		_end("NO FIGHT WITH THIS CODE")
	if line == null:
		return
	quiet += delta
	if quiet > QUIET_SECONDS:
		_end("THE CONNECTION TO %s WAS LOST" % who())
		return
	if not _packed and _packer != null and not _packer.is_alive():
		_pack = _packer.wait_to_finish()
		_packer = null
		_packed = true
	if _packed and not _said_hello:
		_said_hello = true
		_say(Say.HELLO, {"version": Line.VERSION, "rules": rules(), "name": my_name, "colour": my_colour, "size": _pack.size()})
	if _heard_hello:
		_send_parts()
	# During the fight the match sends the controls itself. After it, the other side may
	# still be missing the last ones.
	_since_controls += delta
	if fight != null and _since_controls > 0.1:
		send_controls()
	_ping_clock += delta
	if _ping_clock > 0.25:
		_ping_clock = 0.0
		var now := PackedByteArray([0, 0, 0, 0])
		now.encode_u32(0, Time.get_ticks_msec() & 0xFFFFFFFF)
		_say(Say.PING, now, false)


## Two games with different moves can't play together.
static func rules() -> String:
	if _rules == "":
		var data := FighterData.new()
		data.load_fighter()
		_rules = data.fingerprint()
	return _rules


func _send_parts() -> void:
	while _sent * PART_SIZE < _pack.size() and _sent - _confirmed < PARTS_ON_WAY:
		_say(Say.PART, _pack.slice(_sent * PART_SIZE, (_sent + 1) * PART_SIZE))
		_sent += 1


func _on_received(bytes: PackedByteArray) -> void:
	if bytes.is_empty() or state == State.GONE:
		return
	quiet = 0.0
	var words := bytes.slice(1)
	match bytes[0]:
		Say.HELLO:
			_on_hello(_read(words))
		Say.PART:
			_on_part(words)
		Say.GOT:
			if words.size() == 4:
				_confirmed = maxi(_confirmed, words.decode_u32(0))
		Say.VOTE:
			var stage := str(_read(words).get("stage", ""))
			if stage in Stages.ORDER:
				their_vote = stage
				_decide()
		Say.START:
			if not host:
				_on_start(_read(words))
		Say.FIGHT:
			if fight != null and words.size() > 1 and words[0] == match_number & 255:
				_known = maxi(_known, fight.receive(words.slice(1)))
		Say.AGAIN:
			they_again = true
			_check_again()
		Say.BYE:
			_end("%s LEFT" % who())
		Say.PING:
			_say(Say.PONG, words.slice(0, 4), false)
		Say.PONG:
			if words.size() == 4:
				var took := (Time.get_ticks_msec() & 0xFFFFFFFF) - words.decode_u32(0)
				if took >= 0 and took < 5000:
					ping = lerpf(ping, took, 0.2) if ping > 0.0 else float(took)


func _read(words: PackedByteArray) -> Dictionary:
	var json := JSON.new()
	if words.size() > 4000 or json.parse(words.get_string_from_ascii()) != OK or json.data is not Dictionary:
		return {}
	return json.data


func _on_hello(hello: Dictionary) -> void:
	if _heard_hello:
		return
	if hello.get("version") != Line.VERSION or hello.get("rules") != rules():
		_say(Say.HELLO, {"version": Line.VERSION, "rules": rules()})
		_end("NOT THE SAME VERSION OF THE GAME")
		return
	_heard_hello = true
	their_name = AvatarStore.clean_name(str(hello.get("name", ""))).strip_edges()
	their_colour = clampi(int(hello.get("colour", 0)), 0, 7) if hello.get("colour") is float else 1
	var size: Variant = hello.get("size")
	_coming_size = clampi(int(size), 0, AvatarStore.BIGGEST_PACK) if size is float else 0
	if _coming_size == 0:
		share = 1.0
		state = State.TOGETHER


func _on_part(part: PackedByteArray) -> void:
	if state != State.SWAPPING or _coming_size <= 0 or part.is_empty():
		return
	_coming.append_array(part)
	var count := PackedByteArray([0, 0, 0, 0])
	count.encode_u32(0, ceili(_coming.size() / float(PART_SIZE)))
	_say(Say.GOT, count)
	share = minf(1.0, _coming.size() / float(_coming_size))
	if _coming.size() >= _coming_size:
		# A fighter that can't be used becomes the plain one. The fight goes on.
		their_fighter = AvatarStore.unpack(_coming, their_name)
		_coming.clear()
		state = State.TOGETHER


# --- Before and after a fight ---------------------------------------------------------------

## The location I want. Of the two votes, one is picked at random.
func vote(stage: String) -> void:
	my_vote = stage
	_say(Say.VOTE, {"stage": stage})
	_decide()


func _decide() -> void:
	if not host or my_vote == "" or their_vote == "" or state != State.TOGETHER:
		return
	# Half of the way is hidden by showing the own keys a little later, the rest by rollback.
	var start := {"number": match_number + 1, "stage": [my_vote, their_vote].pick_random(), "delay": clampi(roundi(ping / 1000.0 * 60 / 4), 1, 4)}
	_say(Say.START, start)
	_on_start(start)


func _on_start(start: Dictionary) -> void:
	if state != State.TOGETHER or not str(start.get("stage", "")) in Stages.ORDER:
		return
	match_number = int(start.get("number", 0))
	my_vote = ""
	their_vote = ""
	again = false
	they_again = false
	rematch = false
	fight = null
	_known = 0
	next_config = config_for(start["stage"])
	next_config["delay"] = clampi(int(start.get("delay", 2)), 1, 4)


## A match, the way main.gd wants it. The one who made the code stands on the left.
func config_for(stage := "") -> Dictionary:
	var colours := [my_colour, their_colour]
	var fighters := [my_fighter, their_fighter]
	var names := [my_name, their_name]
	if not host:
		for list: Array in [colours, fighters, names]:
			list.reverse()
	if colours[0] == colours[1]:
		colours[1] = (colours[1] + 1) % 8
	for player in 2:
		if names[player] == "":
			names[player] = "PLAYER %d" % (player + 1)
	if names[0] == names[1]:
		names[1] += " 2"
	var out := {"mode": "online", "colours": colours, "fighters": fighters, "names": names}
	if stage != "":
		out["stage"] = stage
	return out


func me() -> int:
	return 0 if host else 1


func start_fight(sim: RefCounted) -> void:
	fight = Rollback.new(sim, me(), next_config.get("delay", 2))
	next_config = {}


## Once per screen update of the fight, after rollback has done its work.
func send_controls() -> void:
	_since_controls = 0.0
	if fight != null:
		var out := PackedByteArray([match_number & 255])
		out.append_array(fight.message(_known))
		_say(Say.FIGHT, out, false)


func want_again() -> void:
	again = true
	_say(Say.AGAIN)
	_check_again()


func _check_again() -> void:
	rematch = again and they_again
