extends "res://scripts/screens/menu_screen.gd"
## Makes a short upright video of the last knockout, ready for a phone. The replay is played
## once more in a hidden picture, and every second screen update is saved. Then
## pipeline/make_clip.py adds the sound and turns the pictures into an .mp4 file.

const MATCH := preload("res://scenes/match.tscn")
const PhotoHelper := preload("res://scripts/avatars/photo_helper.gd")
const AvatarStore := preload("res://scripts/avatars/avatar_store.gd")
const Stages := preload("res://scripts/view/stages.gd")
const MatchSim := preload("res://scripts/core/match_sim.gd")
const Fighter := preload("res://scripts/core/fighter.gd")
const FinisherView := preload("res://scripts/view/finisher_view.gd")
const FOLDER := "user://clip"
const SIZE := Vector2i(720, 1280)
const GAME := Rect2i(0, 250, 720, 760)       # where the fight is in the picture
const FPS := 30
const BEFORE := 170                          # ticks before the knockout
const LONGEST := 560                         # pictures

enum Page { SETUP, WORKING, DONE, FAILED }

var config := {}
var winner := 0
var replay: RefCounted
var ko_tick := 0
var page := Page.WORKING
var poster := SubViewport.new()
var paper := Control.new()
var room := SubViewport.new()
var game: Node2D
var pictures := 0
var expected := 1
var sounds := []
var saving: Array[int] = []
var packing := false
var pid := -1
var video := ""
var problem := ""
var best: Texture2D              # one good moment, to show at the end
var stopped := false


static func python_ready() -> bool:
	if OS.has_feature("template"):
		return PhotoHelper.check() == PhotoHelper.Setup.READY
	var package := "Lib/site-packages" if OS.get_name() == "Windows" else "lib/python3.12/site-packages"
	return PhotoHelper.check() == PhotoHelper.Setup.READY and \
		DirAccess.dir_exists_absolute(PhotoHelper.root().path_join("pipeline/.venv").path_join(package).path_join("imageio_ffmpeg"))


func _ready() -> void:
	list_middle = 420
	list_top = 226
	row_width = 260
	if not python_ready():
		page = Page.SETUP
		items = [{"label": "TRY AGAIN", "go": func() -> void:
			if python_ready():
				_begin()}, {"label": "BACK", "go": go_back}]
		return
	_begin()


func _begin() -> void:
	page = Page.WORKING
	items = []
	_clean()
	DirAccess.make_dir_recursive_absolute(FOLDER)
	poster.size = SIZE
	poster.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(poster)
	room.size = GAME.size
	room.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	poster.add_child(room)
	room.canvas_transform = Transform2D(0.0, Vector2(2, 2), 0.0, Vector2(-140, 24) * 2)
	FighterSkin.sharpen(paper)
	paper.size = SIZE
	poster.add_child(paper)
	paper.draw.connect(_draw_paper)
	game = MATCH.instantiate()
	game.app = app
	game.config = config
	game.replay = replay
	game.by_hand = true
	game.half_view = 180.0
	game.watched = 1 - winner
	Sound.tape = []
	room.add_child(game)
	game.hud.visible = false
	_film()


func go_back() -> void:
	stopped = true
	if pid > 0:
		OS.kill(pid)
	app.pop()


func _exit_tree() -> void:
	stopped = true
	Sound.tape = null
	for task in saving:
		WorkerThreadPool.wait_for_task_completion(task)
	saving.clear()
	_clean()


func _clean() -> void:
	if not DirAccess.dir_exists_absolute(FOLDER):
		return
	for file in DirAccess.get_files_at(FOLDER):
		DirAccess.remove_absolute(FOLDER.path_join(file))


# --- Filming --------------------------------------------------------------------------

func _film() -> void:
	var from := maxi(0, ko_tick - BEFORE)
	while game.replay_tick < from:
		game.skip(mini(300, from - game.replay_tick))
		await get_tree().process_frame
		if stopped:
			return
	game.arrive()
	var sim: MatchSim = game.sim
	var after := 0                 # screen updates since the knockout
	var last := -1                 # screen updates that are left
	expected = 390
	while last != 0 and pictures < LONGEST:
		for half in 2:
			Sound.tape = []
			game.step()
			for sound_name: String in Sound.tape:
				sounds.append([(pictures * 2 + half) / 60.0, sound_name])
			if game.replay_tick >= ko_tick:
				after += 1
			last -= 1 if last > 0 else 0
		if last < 0:
			last = _what_next(sim, after)
		paper.queue_redraw()
		await RenderingServer.frame_post_draw
		if stopped:
			return
		var image := poster.get_texture().get_image()
		if after in [60, 61] or game.finisher.time in [80, 81]:
			best = ImageTexture.create_from_image(image)
		_save(image)
	expected = pictures
	_pack()


## Decides where to cut. Returns how many screen updates are left, or -1 if that isn't
## known yet. Nobody wants to watch the winner think about a finisher.
func _what_next(sim: MatchSim, after: int) -> int:
	if after == 0:
		return -1
	if sim.phase == MatchSim.Phase.FINISH and sim.fighters[1 - sim.match_winner].state == Fighter.State.DIZZY and after > 200:
		while sim.phase == MatchSim.Phase.FINISH or (sim.phase == MatchSim.Phase.FINISHER and sim.finisher_ticks == 0):
			if not game.skip(1):
				break
		game.arrive()
		if sim.phase != MatchSim.Phase.FINISHER:
			return 60
	elif sim.phase == MatchSim.Phase.MATCH_END:
		return 80
	elif sim.phase == MatchSim.Phase.ROUND_END and after > 210:
		return 40
	return -1


func _save(image: Image) -> void:
	pictures += 1
	var path := ProjectSettings.globalize_path(FOLDER.path_join("%05d.jpg" % (pictures - 1)))
	saving.append(WorkerThreadPool.add_task(func() -> void: image.save_jpg(path, 0.93)))
	if saving.size() > 5:
		WorkerThreadPool.wait_for_task_completion(saving.pop_front())


func _pack() -> void:
	packing = true
	for task in saving:
		WorkerThreadPool.wait_for_task_completion(task)
	saving.clear()
	Sound.tape = null
	poster.queue_free()
	var folder := ProjectSettings.globalize_path(FOLDER)
	var file := FileAccess.open(FOLDER.path_join("clip.json"), FileAccess.WRITE)
	file.store_string(JSON.stringify({"fps": FPS, "pictures": pictures, "sounds": sounds, "music": Stages.stage(config.get("stage", ""))["music"]}))
	file.close()
	var time := Time.get_datetime_string_from_system(false, true).replace(":", "-")
	var place := OS.get_system_dir(OS.SYSTEM_DIR_MOVIES)
	if place == "":
		place = OS.get_user_data_dir()
	video = place.path_join("Fighter").path_join("KO %s.mp4" % time)
	pid = OS.create_process(PhotoHelper.python(), ["-E", "-s", PhotoHelper.root().path_join("pipeline/make_clip.py"), folder, video])
	var note := FOLDER.path_join("result.txt")
	var give_up := Time.get_ticks_msec() + 180000
	while pid > 0 and Time.get_ticks_msec() < give_up and not FileAccess.file_exists(note) and OS.is_process_running(pid):
		await get_tree().create_timer(0.2).timeout
		if stopped:
			return
	await get_tree().create_timer(0.2).timeout
	pid = -1
	var answer := FileAccess.get_file_as_string(note) if FileAccess.file_exists(note) else "NO ANSWER"
	_clean()
	if answer == "ok":
		page = Page.DONE
		Sound.play("choose")
		items = [{"label": "OPEN THE FOLDER", "go": func() -> void: OS.shell_show_in_file_manager(video)}, {"label": "BACK", "go": go_back}]
	else:
		page = Page.FAILED
		problem = answer
		push_error("The video could not be made: " + answer)
		items = [{"label": "BACK", "go": go_back}]


# --- The picture --------------------------------------------------------------------------

func _draw_paper() -> void:
	var names: Array = app.names_for(config)
	paper.draw_texture_rect(Stages.small(config.get("stage", "")), Rect2(-778, 0, 2276, 1280), false, Color(0.34, 0.30, 0.42))
	for player in 2:
		var color: Color = Ui.COLOURS[config["colours"][player]]
		var box := Rect2(36 if player == 0 else 540, 36, 144, 144)
		var skin := AvatarStore.skin(config["fighters"][player])
		paper.draw_rect(box, color.darkened(0.55))
		if skin.portrait != null:
			paper.draw_texture_rect(skin.portrait, Rect2(box.position, Vector2(144 if player == 0 else -144, 144)), false, app.light_for(config, player))
		else:
			paper.draw_set_transform(box.position, 0.0, Vector2(5.1, 5.1))
			skin.draw_face(paper, Vector2.ZERO, color)
			paper.draw_set_transform(Vector2.ZERO)
		paper.draw_rect(box, color, false, 6.0)
		_fit(names[player], 222, color.lightened(0.15), 24, box.get_center().x if Ui.width(names[player], 24) < 200 else (190.0 if player == 0 else 530.0), 320)
	Ui.center(paper, "VS", 132, Ui.GOLD, 48, 360)
	paper.draw_texture_rect(room.get_texture(), Rect2(GAME), false)
	if game.effects.flash > 0:
		paper.draw_rect(Rect2(GAME), Color(game.effects.flash_colour, game.effects.flash))
	for y: float in [GAME.position.y - 6, GAME.end.y]:
		paper.draw_rect(Rect2(0, y, 720, 6), Ui.GOLD)
	var words: String = Stages.title(config.get("stage", ""))
	var font_size := 32
	var color := Ui.CREAM
	if game.replay_tick >= ko_tick:
		words = "K.O."
		font_size = 64
		color = Ui.RED
		if game.sim.phase == MatchSim.Phase.MATCH_END:
			words = names[winner] + " WINS!"
			font_size = 48
			color = Ui.GOLD
		elif game.finisher.kind != "":
			words = FinisherView.TITLES[game.finisher.kind]
			font_size = 48
			color = Ui.GOLD
	_fit(words, 1140, color, font_size, 360, 690)
	Ui.center(paper, "FIGHTER", 1236, Ui.GREY, 24, 360)


## Smaller letters when the words are too long.
func _fit(words: String, y: float, color: Color, font_size: int, middle: float, widest: float) -> void:
	while font_size > 16 and Ui.width(words, font_size) > widest:
		font_size -= 8
	Ui.center(paper, words, y, color, font_size, middle)


func _draw() -> void:
	Ui.backdrop(self)
	Ui.center(self, "SAVE KO VIDEO", 44, Ui.GOLD, 16)
	if page == Page.SETUP:
		list_middle = 320
		if PhotoHelper.check() == PhotoHelper.Setup.NO_PROJECT:
			Ui.center(self, "THE FOLDER avatar_maker IS MISSING.", 130)
			Ui.center(self, "UNZIP THE WHOLE GAME AGAIN.", 144)
		else:
			Ui.center(self, "THIS NEEDS ONE MORE DOWNLOAD.", 116)
			Ui.center(self, "OPEN THE PROJECT FOLDER", 134)
			Ui.center(self, "AND DOUBLE-CLICK", 148)
			Ui.center(self, "setup_avatars.bat", 178, Ui.GOLD, 16)
	var frame := Rect2(72, 64, 152, 270)
	if page != Page.SETUP:
		draw_rect(frame.grow(3), Ui.CREAM)
		draw_rect(frame, Ui.PANEL)
	match page:
		Page.WORKING:
			if not packing:
				draw_texture_rect(poster.get_texture(), frame, false)
			Ui.center(self, "PUTTING IT TOGETHER" if packing else "MAKING YOUR VIDEO", 150, Ui.CREAM, 8, list_middle)
			draw_rect(Rect2(list_middle - 110, 162, 220, 16), Ui.CREAM, false, 2.0)
			var share := minf(0.96, pictures / float(expected)) if not packing else 1.0
			draw_rect(Rect2(list_middle - 106, 166, roundf(212 * share), 8), Ui.GOLD)
			Ui.center(self, "ESC: STOP", 200, Ui.GREY, 8, list_middle)
		Page.DONE:
			_draw_done(frame)
			Ui.center(self, "VIDEO SAVED", 140, Ui.GREEN, 16, list_middle)
			Ui.center(self, "IT IS IN YOUR VIDEOS FOLDER", 164, Ui.CREAM, 8, list_middle)
			Ui.center(self, video.get_file(), 182, Ui.GREY, 8, list_middle)
		Page.FAILED:
			Ui.center(self, "THE VIDEO COULD NOT BE MADE", 150, Ui.RED, 8, list_middle)
			Ui.center(self, problem.left(44), 170, Ui.GREY, 8, list_middle)
	draw_items()


func _draw_done(frame: Rect2) -> void:
	if best != null:
		draw_texture_rect(best, frame, false)
	draw_circle(frame.get_center(), 24, Color(Ui.PANEL, 0.75))
	draw_colored_polygon(PackedVector2Array([frame.get_center() + Vector2(-8, -13), frame.get_center() + Vector2(15, 0), frame.get_center() + Vector2(-8, 13)]), Ui.GOLD)
