extends Node
## Plays the short sounds, several at once if needed, and the music.
## To use your own, put a file with the same name in the audio folder.

const Settings := preload("res://scripts/app/settings.gd")
## Sounds with a number have more than one version, so a punch doesn't sound the same twice.
const NAMES := {"hit_light": 3, "hit_heavy": 3, "block": 2, "whoosh": 2, "ball": 1, "slam": 1, "ko": 1, "move": 1, "choose": 1,
	"back": 1, "bell": 1, "land": 1, "fall": 1, "gong": 1, "cheer": 1, "whistle": 1, "boing": 1, "slide_up": 1, "slide_down": 1,
	"splash": 1, "plop": 1, "horn": 1, "rickshaw_bell": 1, "clang": 1, "pot_small": 1, "bat": 1, "ting": 1}
const SAME_PITCH := ["move", "choose", "back", "bell", "gong", "cheer", "horn", "rickshaw_bell", "ko", "whistle"]
const MUSIC := ["menu", "rooftop", "launch", "street"]

static var current: Node
## While a video is being made, sounds are written down here instead of played.
static var tape: Variant = null

var sounds := {}
var voices: Array[AudioStreamPlayer] = []
var next_voice := 0
var player := AudioStreamPlayer.new()
var fading := AudioStreamPlayer.new()
var playing := ""
var quiet := 0.0          # 1 while the match is paused


func _ready() -> void:
	current = self
	process_mode = Node.PROCESS_MODE_ALWAYS
	for bus in ["Effects", "Music"]:
		AudioServer.add_bus()
		AudioServer.set_bus_name(AudioServer.bus_count - 1, bus)
	for sound_name: String in NAMES:
		var versions := []
		for i in NAMES[sound_name]:
			versions.append(load("res://audio/%s%s.wav" % [sound_name, "" if i == 0 else "_%d" % (i + 1)]))
		sounds[sound_name] = versions
	for i in 14:
		var voice := AudioStreamPlayer.new()
		voice.bus = "Effects"
		add_child(voice)
		voices.append(voice)
	for one: AudioStreamPlayer in [player, fading]:
		one.bus = "Music"
		add_child(one)
	apply_volume()


static func apply_volume() -> void:
	AudioServer.set_bus_volume_db(0, linear_to_db(Settings.volume / 10.0))
	AudioServer.set_bus_volume_db(AudioServer.get_bus_index("Effects"), linear_to_db(Settings.effects / 10.0))
	AudioServer.set_bus_volume_db(AudioServer.get_bus_index("Music"), linear_to_db(Settings.music / 10.0))


static func play(sound_name: String) -> void:
	if tape != null:
		tape.append(sound_name)
		return
	if current == null or not current.sounds.has(sound_name):
		return
	var voice: AudioStreamPlayer = current.voices[current.next_voice]
	current.next_voice = (current.next_voice + 1) % current.voices.size()
	voice.stream = current.sounds[sound_name].pick_random()
	voice.pitch_scale = 1.0 if sound_name in SAME_PITCH else randf_range(0.94, 1.06)
	voice.play()


## Changes the music. The old piece fades away.
static func music(piece: String) -> void:
	if current == null or current.playing == piece or tape != null:
		return
	current.playing = piece
	var old: AudioStreamPlayer = current.player
	current.player = current.fading
	current.fading = old
	if piece in MUSIC:
		current.player.stream = load("res://audio/music/%s.ogg" % piece)
		current.player.stream.loop = true
		current.player.volume_db = 0.0
		current.player.play()


static func lower_music(value: bool) -> void:
	if current != null:
		current.quiet = 1.0 if value else 0.0


func _process(delta: float) -> void:
	if fading.playing:
		fading.volume_db -= delta * 45
		if fading.volume_db < -45:
			fading.stop()
	player.volume_db = move_toward(player.volume_db, -11.0 * quiet, delta * 40)
