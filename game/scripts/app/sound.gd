extends Node
## Plays the short sounds. Several can overlap.

const Settings := preload("res://scripts/app/settings.gd")
const NAMES := ["hit_light", "hit_heavy", "block", "whoosh", "ball", "slam", "ko", "move", "choose", "back", "bell"]

static var current: Node

var sounds := {}
var voices: Array[AudioStreamPlayer] = []
var next_voice := 0


func _ready() -> void:
	current = self
	AudioServer.add_bus()
	AudioServer.set_bus_name(1, "Effects")
	for sound_name: String in NAMES:
		sounds[sound_name] = load("res://audio/%s.wav" % sound_name)
	for i in 10:
		var voice := AudioStreamPlayer.new()
		voice.bus = "Effects"
		add_child(voice)
		voices.append(voice)
	apply_volume()


static func apply_volume() -> void:
	AudioServer.set_bus_volume_db(0, linear_to_db(Settings.volume / 10.0))
	AudioServer.set_bus_volume_db(1, linear_to_db(Settings.effects / 10.0))


static func play(sound_name: String) -> void:
	if current == null or not current.sounds.has(sound_name):
		return
	var voice: AudioStreamPlayer = current.voices[current.next_voice]
	current.next_voice = (current.next_voice + 1) % current.voices.size()
	voice.stream = current.sounds[sound_name]
	voice.play()
