extends "res://scripts/online/line.gd"
## Two computers on the same Wi-Fi, or two games on one computer. The one who looks for a
## code asks the whole network who is showing it, and the right computer answers.

const ASK_PORTS := [8750, 8751, 8752, 8753]
const PLAY_PORTS := [8754, 8755, 8756, 8757, 8758, 8759]
const ASK := "FIGHTER? %s"
const ANSWER := "FIGHTER! %s "

var peer: ENetMultiplayerPeer
var asker: PacketPeerUDP
var code := ""
var port := 0
var clock := 0.0
var other := 0


func host(new_code: String) -> void:
	hosting = true
	code = new_code
	for number: int in PLAY_PORTS:
		peer = ENetMultiplayerPeer.new()
		if peer.create_server(number, 1) == OK:
			port = number
			break
	if port == 0:
		failed.emit("")
		return
	_listen_to_peer()
	asker = PacketPeerUDP.new()
	for number: int in ASK_PORTS:
		if asker.bind(number) == OK:
			return
	asker = null


func join(new_code: String) -> void:
	code = new_code
	asker = PacketPeerUDP.new()
	asker.set_broadcast_enabled(true)
	if asker.bind(0) != OK:
		failed.emit("")
	clock = 1.0


func _listen_to_peer() -> void:
	peer.peer_connected.connect(func(id: int) -> void:
		if other != 0:
			return
		other = id
		asker = null
		if hosting:
			peer.refuse_new_connections = true
		opened.emit())
	peer.peer_disconnected.connect(func(id: int) -> void:
		if id == other:
			other = 0
			closed.emit())


func _physics_process(delta: float) -> void:
	if asker != null:
		_talk(delta)
	if peer == null or peer.get_connection_status() == MultiplayerPeer.CONNECTION_DISCONNECTED:
		return
	peer.poll()
	while peer != null and peer.get_available_packet_count() > 0:
		received.emit(peer.get_packet())


func _talk(delta: float) -> void:
	clock += delta
	if not hosting and peer == null and clock > 0.4:
		clock = 0.0
		for place in _everywhere():
			for number: int in ASK_PORTS:
				if asker.set_dest_address(place, number) == OK:
					asker.put_packet((ASK % code).to_utf8_buffer())
	while asker != null and asker.get_available_packet_count() > 0:
		var words := asker.get_packet().get_string_from_utf8()
		var from := asker.get_packet_ip()
		if hosting and words == ASK % code:
			asker.set_dest_address(from, asker.get_packet_port())
			asker.put_packet((ANSWER % code + str(port)).to_utf8_buffer())
		elif not hosting and peer == null and words.begins_with(ANSWER % code):
			var number := words.trim_prefix(ANSWER % code).to_int()
			if number in PLAY_PORTS:
				peer = ENetMultiplayerPeer.new()
				if peer.create_client(from, number) == OK:
					_listen_to_peer()
				else:
					peer = null


## This computer, and everybody on each network it is connected to.
func _everywhere() -> Array[String]:
	var out: Array[String] = ["127.0.0.1", "255.255.255.255"]
	for address in IP.get_local_addresses():
		if address.count(".") == 3 and not address.begins_with("127.") and not address.begins_with("169.254."):
			out.append(address.get_slice(".", 0) + "." + address.get_slice(".", 1) + "." + address.get_slice(".", 2) + ".255")
	return out


func send(bytes: PackedByteArray, sure := true) -> void:
	if other == 0:
		return
	peer.set_target_peer(other)
	peer.transfer_mode = MultiplayerPeer.TRANSFER_MODE_RELIABLE if sure else MultiplayerPeer.TRANSFER_MODE_UNRELIABLE
	peer.put_packet(bytes)


func close() -> void:
	asker = null
	if peer != null:
		if peer.get_connection_status() != MultiplayerPeer.CONNECTION_DISCONNECTED:
			peer.poll()                      # the last words
		if other != 0:
			peer.disconnect_peer(other)      # tells the other computer at once
		other = 0
		peer.close()
		peer = null
