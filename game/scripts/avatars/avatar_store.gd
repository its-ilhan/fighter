extends RefCounted
## The fighters made from photos, saved in user://avatars. Each has its own folder:
##   body.png, frames.json   the same frames as the mannequin
##   portrait.png, face.png  a big and a small picture for the menus
##   info.json               the name, and when it was made
## An empty id means the mannequin. Avatars that somebody plays with but doesn't want to
## keep go in a folder of their own, which is emptied when the game starts and stops.

const FighterSkin := preload("res://scripts/view/fighter_skin.gd")
const FOLDER := "user://avatars"
const GUESTS := "user://avatars_guest"
const GUEST := "guest_"            # how the id of an unsaved one starts
const NAME_LENGTH := 10

static var _skins := {}


## The ids of all saved fighters, oldest first.
static func ids() -> Array:
	var found := []
	if not DirAccess.dir_exists_absolute(FOLDER):
		return found
	for id in DirAccess.get_directories_at(FOLDER):
		if FileAccess.file_exists("%s/%s/info.json" % [FOLDER, id]):
			found.append([int(_info(id).get("made", 0)), id])
	found.sort()
	return found.map(func(entry: Array) -> String: return entry[1])


static func is_guest(id: String) -> bool:
	return id.begins_with(GUEST)


static func _folder(id: String) -> String:
	return (GUESTS if is_guest(id) else FOLDER).path_join(id)


## The fighter's pictures. The mannequin stands in for one that is gone or damaged.
static func skin(id: String) -> FighterSkin:
	if id == "" or not exists(id):
		return FighterSkin.mannequin()
	if not _skins.has(id):
		var fresh := FighterSkin.new()
		if not fresh.open(_folder(id)):
			return FighterSkin.mannequin()
		_skins[id] = fresh
	return _skins[id]


static func exists(id: String) -> bool:
	return id == "" or FileAccess.file_exists(_folder(id) + "/info.json")


static func name_of(id: String) -> String:
	return "NO AVATAR" if id == "" else str(_info(id).get("name", "FIGHTER"))


## True for fighters from before they were drawn: cut out of two photos.
static func is_old(id: String) -> bool:
	return id != "" and int(_info(id).get("version", 1)) < 2


static func _info(id: String) -> Dictionary:
	var path := _folder(id) + "/info.json"
	if not FileAccess.file_exists(path):
		return {}
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	return data if data is Dictionary else {}


## Moves a finished fighter in from the photo helper's folder. Returns its id, or "".
static func add(from: String, fighter_name: String, keep := true) -> String:
	var id := "%s%d_%04d" % ["" if keep else GUEST, int(Time.get_unix_time_from_system()), randi() % 10000]
	DirAccess.make_dir_recursive_absolute(_folder(id).get_base_dir())
	var to := ProjectSettings.globalize_path(_folder(id))
	if DirAccess.rename_absolute(from, to) != OK:
		return ""
	rename(id, fighter_name)
	return id


static func rename(id: String, fighter_name: String) -> void:
	var info := _info(id)
	info["name"] = fighter_name if fighter_name != "" else "FIGHTER"
	var file := FileAccess.open(_folder(id) + "/info.json", FileAccess.WRITE)
	file.store_string(JSON.stringify(info))


static func delete(id: String) -> void:
	if id == "" or id.contains("/") or id.contains("\\") or id.contains(".."):
		return
	_skins.erase(id)
	remove_folder(_folder(id))


## Forgets everybody who chose not to be saved.
static func forget_guests() -> void:
	if DirAccess.dir_exists_absolute(GUESTS):
		for id in DirAccess.get_directories_at(GUESTS):
			delete(id)


## Removes a folder and the files in it.
static func remove_folder(folder: String) -> void:
	for file in DirAccess.get_files_at(folder):
		DirAccess.remove_absolute(folder.path_join(file))
	DirAccess.remove_absolute(folder)


## Keeps the letters that the game's font has.
static func clean_name(words: String) -> String:
	var out := ""
	for letter in words.to_upper():
		if (letter >= "A" and letter <= "Z") or (letter >= "0" and letter <= "9") or letter in [" ", "-", "."]:
			out += letter
	return out.left(NAME_LENGTH)
