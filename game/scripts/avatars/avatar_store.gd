extends RefCounted
## The fighters made from photos, saved in user://avatars. Each has its own folder:
##   body.png, frames.json   the same frames as the mannequin
##   portrait.png, face.png  a big and a small picture for the menus
##   info.json               the name, and when it was made
## The pictures of somebody you met online are .webp files, which are six times smaller.
## An empty id means the mannequin. Avatars that somebody plays with but doesn't want to
## keep go in a folder of their own, which is emptied when the game starts and stops.

const FighterSkin := preload("res://scripts/view/fighter_skin.gd")
const FOLDER := "user://avatars"
const GUESTS := "user://avatars_guest"
const GUEST := "guest_"            # how the id of an unsaved one starts
const NAME_LENGTH := 10
const PICTURES := {"body": 4096, "portrait": 512, "face": 128}    # and how big they can be
const BIGGEST_PACK := 3 * 1024 * 1024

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


# --- Sending a fighter to another computer ------------------------------------------------

## Everything the other player needs to draw this fighter: the frame list and the pictures.
## Takes a moment, so it runs beside the game. The photo isn't in here: nobody keeps it.
static func pack(id: String) -> PackedByteArray:
	var out := PackedByteArray()
	if id == "" or not exists(id):
		return out
	var parts := [FileAccess.get_file_as_bytes(_folder(id) + "/frames.json")]
	for picture: String in PICTURES:
		var image := Image.load_from_file(ProjectSettings.globalize_path("%s/%s.png" % [_folder(id), picture])) \
			if FileAccess.file_exists("%s/%s.png" % [_folder(id), picture]) else null
		if image != null:
			image.convert(Image.FORMAT_RGBA8)
		parts.append(image.save_webp_to_buffer(false) if image != null else PackedByteArray())
	for part: PackedByteArray in parts:
		var size := PackedByteArray([0, 0, 0, 0])
		size.encode_u32(0, part.size())
		out.append_array(size)
		out.append_array(part)
	return out


## Saves a fighter that came from another computer, until the game is closed. It can come
## from a stranger, so nothing in it is trusted. Returns the id, or "" if something is wrong.
static func unpack(bytes: PackedByteArray, fighter_name: String) -> String:
	var parts := []
	var at := 0
	while at + 4 <= bytes.size() and parts.size() <= PICTURES.size():
		var size := bytes.decode_u32(at)
		if size > bytes.size() - at - 4:
			return ""
		parts.append(bytes.slice(at + 4, at + 4 + size))
		at += 4 + size
	if parts.size() != PICTURES.size() + 1 or at != bytes.size():
		return ""
	var sizes := {}
	for i in PICTURES.size():
		var picture: String = PICTURES.keys()[i]
		sizes[picture] = _webp_size(parts[i + 1])
		if sizes[picture] == Vector2i.ZERO or maxi(sizes[picture].x, sizes[picture].y) > PICTURES[picture]:
			return ""
	var frames := _clean_frames(parts[0], sizes["body"])
	if frames.is_empty():
		return ""
	var id := "%sonline_%d_%04d" % [GUEST, int(Time.get_unix_time_from_system()), randi() % 10000]
	DirAccess.make_dir_recursive_absolute(_folder(id))
	for i in PICTURES.size():
		var picture: String = PICTURES.keys()[i]
		var image := Image.new()
		if image.load_webp_from_buffer(parts[i + 1]) != OK or image.get_size() != sizes[picture]:
			remove_folder(_folder(id))
			return ""
		FileAccess.open("%s/%s.webp" % [_folder(id), picture], FileAccess.WRITE).store_buffer(parts[i + 1])
	FileAccess.open(_folder(id) + "/frames.json", FileAccess.WRITE).store_string(JSON.stringify(frames))
	FileAccess.open(_folder(id) + "/info.json", FileAccess.WRITE).store_string(JSON.stringify({
		"name": clean_name(fighter_name) if clean_name(fighter_name).strip_edges() != "" else "FIGHTER", "made": 0, "version": 2}))
	return id


## Reads how big a picture is before opening it: a tiny file can hold a gigantic picture.
static func _webp_size(picture: PackedByteArray) -> Vector2i:
	if picture.size() < 25 or picture.slice(0, 4).get_string_from_ascii() != "RIFF" or picture.slice(8, 16).get_string_from_ascii() != "WEBPVP8L" \
			or picture[20] != 0x2F:
		return Vector2i.ZERO
	var bits := picture.decode_u32(21)
	return Vector2i((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)


## Copies only what belongs in a frame list, and only if every frame is there.
static func _clean_frames(text: PackedByteArray, sheet: Vector2i) -> Dictionary:
	var json := JSON.new()
	if text.size() > 100000 or json.parse(text.get_string_from_ascii()) != OK:
		return {}
	var raw: Variant = json.data
	if raw is not Dictionary or raw.get("frames") is not Dictionary:
		return {}
	var places := {}
	for frame: String in FighterSkin.mannequin().frames:
		var place: Variant = raw["frames"].get(frame)
		if place is not Dictionary:
			return {}
		var numbers := []
		for list: Array in [["rect", 4], ["offset", 2]]:
			var found: Variant = place.get(list[0])
			if found is not Array or found.size() != list[1] or not found.all(func(n: Variant) -> bool: return n is float and absf(n) <= 4096):
				return {}
			numbers.append(found.map(func(n: float) -> int: return int(n)))
		var rect: Array = numbers[0]
		if rect.min() < 0 or rect[0] + rect[2] > sheet.x or rect[1] + rect[3] > sheet.y:
			return {}
		places[frame] = {"rect": rect, "offset": numbers[1]}
	return {"fine": clampi(int(raw["fine"]) if raw.get("fine") is float else 2, 1, 4), "frames": places}
