extends "res://scripts/online/line.gd"
## Over the internet, with Epic Online Services. It is free and players don't need an Epic
## account: Epic only gets a number for this computer. It needs the five values of the
## game's own page at dev.epicgames.com, in game/epic.cfg.
##
## The plugin in addons/ does the hard part. It is only started when somebody plays online.

const PLUGIN := "res://addons/epic-online-services-godot/"
const CONFIG := "res://epic.cfg"
const KEYS := ["product_id", "sandbox_id", "deployment_id", "client_id", "client_secret"]
const PARTS := {"EOSGRuntime": "runtime.gd", "HPlatform": "heos/hplatform.gd", "HAuth": "heos/hauth.gd", "HLobbies": "heos/hlobbies.gd",
	"HSessions": "heos/hsessions.gd", "HP2P": "heos/hp2p.gd", "HMultiplayer": "heos/hmultiplayer.gd"}

static var over_wifi := false      # for tests: everything the same, but without Epic

var play: Node                     # the plugin's HMultiplayer
var api: SceneMultiplayer          # carries the messages
var other := 0
var gone := false


## The values from epic.cfg. Empty if any of them is missing.
static func values() -> Dictionary:
	var file := ConfigFile.new()
	var out := {}
	if file.load(CONFIG) != OK:
		return {}
	for key: String in KEYS:
		out[key] = str(file.get_value("epic", key, "")).strip_edges()
		if out[key] == "":
			return {}
	return out


static func can_play() -> bool:
	return over_wifi or (ClassDB.class_exists("EOSGMultiplayerPeer") and not values().is_empty())


## Starts the plugin and logs in. The first time takes a few seconds.
func _start() -> bool:
	var root := get_tree().root
	for part: String in PARTS:
		if not root.has_node(part):
			var node: Node = load(PLUGIN + PARTS[part]).new()
			node.name = part
			root.add_child(node)
	play = root.get_node("HMultiplayer")
	# The last fight may still be closing.
	for i in 300:
		if not play.is_active() or gone:
			break
		await get_tree().process_frame
	play.transport = 0 if over_wifi else 1
	if over_wifi:
		play.enet_port = 8754
		return true
	var platform := root.get_node("HPlatform")
	var auth := root.get_node("HAuth")
	if not platform.is_ready():
		platform.flags = 2 | 4            # no Epic windows on top of the game
		var login: RefCounted = load(PLUGIN + "heos/hcredentials.gd").new()
		login.product_name = "Fighter"
		login.product_version = VERSION
		var mine := values()
		for key: String in KEYS:
			login.set(key, mine[key])
		if not await platform.setup_eos_async(login):
			failed.emit(_why(platform))
			return false
	if gone:
		return false
	if not auth.is_logged_in() and not await auth.login_anonymous_async("Fighter"):
		failed.emit(_why(auth))
		return false
	return not gone


## Tells "no internet" apart from "something is wrong at dev.epicgames.com".
func _why(part: Node) -> String:
	var code: String = load(PLUGIN + "eos.gd").result_str(part.last_result)
	if code.contains("NoConnection") or code.contains("TimedOut"):
		return "NO CONNECTION TO THE INTERNET"
	return "EPIC SAID NO: %s" % code


func _listen() -> void:
	play.peer_joined.connect(_on_joined)
	play.peer_left.connect(_on_left)
	play.ended.connect(_on_ended)
	api = get_tree().get_multiplayer()
	api.peer_packet.connect(_on_packet)


func host(code: String) -> void:
	if not await _start():
		return
	_listen()
	if not await play.host_async({"max_players": 2, "bucket_id": "friends", "attributes": {"code": code}}) and not gone:
		failed.emit(_why(play))


func join(code: String) -> void:
	if not await _start():
		return
	_listen()
	if over_wifi:
		if not await play.join_async("127.0.0.1") and not gone:
			failed.emit("")
		return
	var lobbies := get_tree().root.get_node("HLobbies")
	var found: Array = await lobbies.search_by_attribute_async({"bucket": "friends", "code": code})
	if gone:
		return
	if found.is_empty():
		failed.emit(_why(lobbies) if lobbies.last_result != 0 else "")
	elif not await play.join_async(found[0]) and not gone:
		failed.emit(_why(play))


## Joins somebody who is waiting, or waits for the next one.
func quick() -> void:
	if not await _start():
		return
	_listen()
	if not await play.quick_join_async({"max_players": 2, "bucket_id": "anybody-" + VERSION}) and not gone:
		failed.emit(_why(play))


func _on_joined(id: int) -> void:
	if other == 0:
		other = id
		hosting = play.is_host()
		opened.emit()


func _on_left(id: int) -> void:
	if id == other:
		other = 0
		closed.emit()


func _on_ended(_reason: int) -> void:
	if other != 0:
		other = 0
		closed.emit()


func _on_packet(id: int, bytes: PackedByteArray) -> void:
	if id == other:
		received.emit(bytes)


func send(bytes: PackedByteArray, sure := true) -> void:
	if other != 0:
		api.send_bytes(bytes, other,
			MultiplayerPeer.TRANSFER_MODE_RELIABLE if sure else MultiplayerPeer.TRANSFER_MODE_UNRELIABLE)


func close() -> void:
	gone = true
	other = 0
	if api == null or not is_instance_valid(play):
		return
	for pair: Array in [[play.peer_joined, _on_joined], [play.peer_left, _on_left], [play.ended, _on_ended], [api.peer_packet, _on_packet]]:
		if pair[0].is_connected(pair[1]):
			pair[0].disconnect(pair[1])
	if play.is_active() or play._starting:
		play.leave_async()
