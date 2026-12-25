extends Node
## Starts the Python photo helper (backend/server.py) and talks to it. It runs only while
## somebody can take a photo, and closes by itself if the game stops.

const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const NEW_FOLDER := "user://avatars_new"
const START_SECONDS := 25.0
const HELLO_SECONDS := 10.0      # it closes when it hears nothing for a while

enum Setup { READY, NOT_INSTALLED, NO_PROJECT }

var pid := -1
var port := 0
var key := ""
var starting := false
var quiet := 0.0


## The finished game has its helper programs in a folder next to it. While working on the
## game they are in the project.
static func root() -> String:
	if OS.has_feature("template"):
		return OS.get_executable_path().get_base_dir().path_join("avatar_maker")
	return ProjectSettings.globalize_path("res://").path_join("..").simplify_path()


static func python() -> String:
	if OS.has_feature("template"):
		return root().path_join("python/pythonw.exe" if OS.get_name() == "Windows" else "python/bin/python3")
	if OS.get_name() == "Windows":
		return root().path_join("pipeline/.venv/Scripts/pythonw.exe")   # pythonw opens no black window
	return root().path_join("pipeline/.venv/bin/python")


static func check() -> Setup:
	if not FileAccess.file_exists(root().path_join("backend/server.py")):
		return Setup.NO_PROJECT
	if OS.has_feature("template"):
		return Setup.READY if FileAccess.file_exists(python()) else Setup.NO_PROJECT
	if not FileAccess.file_exists(python()) or not FileAccess.file_exists(root().path_join("pipeline/models/silueta.onnx")):
		return Setup.NOT_INSTALLED
	return Setup.READY


static func allow_phones() -> void:
	OS.shell_open(root().path_join("allow_phones.bat"))


func _process(delta: float) -> void:
	if port > 0:
		quiet += delta
		if quiet > HELLO_SECONDS:
			quiet = 0.0
			ask("hello")


## Starts the helper if it isn't running. Returns false if it doesn't answer in time.
func ensure() -> bool:
	while starting:
		await get_tree().process_frame
	if port == 0:
		starting = true
		await _start()
		starting = false
	return port > 0


func _start() -> void:
	key = Crypto.new().generate_random_bytes(16).hex_encode()
	var out := ProjectSettings.globalize_path(NEW_FOLDER)
	DirAccess.make_dir_recursive_absolute(out)
	for folder in DirAccess.get_directories_at(NEW_FOLDER):
		AvatarStore.remove_folder(NEW_FOLDER.path_join(folder))
	# -E and -s: settings of other Python programs on this computer don't matter.
	var words := ["-E", "-s", root().path_join("backend/server.py"), "--out", out, "--key", key]
	pid = OS.create_process(python(), words)
	if pid < 0:
		return
	var note := NEW_FOLDER.path_join("port_%s.txt" % key.left(8))
	var give_up := Time.get_ticks_msec() + START_SECONDS * 1000
	while Time.get_ticks_msec() < give_up:
		await get_tree().create_timer(0.1).timeout
		var text := FileAccess.get_file_as_string(note) if FileAccess.file_exists(note) else ""
		if text.is_valid_int():
			port = text.to_int()
			return


## Sends one request. The answer holds "status" (0 = no answer), "data" for JSON
## and "bytes" for pictures.
func ask(path: String, body: Variant = null, seconds := 10.0) -> Dictionary:
	var request := HTTPRequest.new()
	request.timeout = seconds
	add_child(request)
	var method := HTTPClient.METHOD_GET if body == null else HTTPClient.METHOD_POST
	var sent := request.request("http://127.0.0.1:%d/game/%s" % [port, path], ["X-Key: " + key], method,
		"" if body == null else JSON.stringify(body))
	if sent != OK:
		request.queue_free()
		return {"status": 0, "data": {}, "bytes": PackedByteArray()}
	var reply: Array = await request.request_completed
	request.queue_free()
	var bytes: PackedByteArray = reply[3]
	var data: Variant = {}
	if not path.contains(".jpg"):
		data = JSON.parse_string(bytes.get_string_from_utf8())
	return {"status": reply[1], "data": data if data is Dictionary else {}, "bytes": bytes}


## Asks the helper to stop, without waiting for it.
func close() -> void:
	if port > 0:
		var client := HTTPClient.new()
		client.connect_to_host("127.0.0.1", port)
		var give_up := Time.get_ticks_msec() + 300
		while client.get_status() in [HTTPClient.STATUS_CONNECTING, HTTPClient.STATUS_RESOLVING] and Time.get_ticks_msec() < give_up:
			client.poll()
			OS.delay_msec(2)
		if client.get_status() == HTTPClient.STATUS_CONNECTED:
			client.request(HTTPClient.METHOD_POST, "/game/quit", ["X-Key: " + key, "Content-Length: 0"])
			while client.get_status() == HTTPClient.STATUS_REQUESTING and Time.get_ticks_msec() < give_up:
				client.poll()
				OS.delay_msec(2)
	elif pid > 0:
		OS.kill(pid)
	port = 0
	pid = -1


func _exit_tree() -> void:
	close()
