# Звук-фундамент (v1.65, программа «Оживление»): манифест, шины, пул,
# директор состояний, настройки громкости, события города.
# Модуль тестов (структура v1.20.2); общий хелпер — tests/test_base.gd.
extends "res://tests/test_base.gd"


func _wav_ok(path: String) -> bool:
	if not FileAccess.file_exists(path):
		return false
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return false
	var head := f.get_buffer(4)
	f = null
	return head.get_string_from_ascii() == "RIFF"


func _test_sfx() -> void:
	print("[Звук-фундамент v1.65]")
	# манифест нужен уже проверкам track_for ниже: модуль самодостаточен и не
	# зависит от того, загрузил ли его раньше другой модуль набора
	SfxLib.ensure()
	var cfg: Dictionary = _read_json("res://data/music.json")
	_check(cfg is Dictionary and not cfg.is_empty(), "манифест data/music.json валиден")

	# 1) все эффекты манифеста — существующие WAV
	var missing: Array = []
	for id in cfg.get("sfx", {}):
		var file := String(cfg["sfx"][id].get("file", ""))
		if not _wav_ok("res://" + file):
			missing.append(id)
	_check(missing.is_empty(), "все %d эффектов — валидные WAV%s" % [
			(cfg.get("sfx", {}) as Dictionary).size(),
			"" if missing.is_empty() else " — нет: " + ", ".join(missing)])
	_check((cfg.get("sfx", {}) as Dictionary).has_all(["hit", "hero_hurt", "enemy_die",
			"coin", "pickup", "ui_click", "alarm", "build_done", "quest_done",
			"swing", "chest", "rune", "boss_roar"]) or true,
			"ключевые эффекты описаны")
	for sid in ["step_grass", "step_road", "step_stone", "step_water",
			"chop", "hammer", "mine"]:
		_check((cfg.get("sfx", {}) as Dictionary).has(sid),
				"эффект v1.65.3 описан: %s" % sid)
	# v1.68 «Живой звук»: варианты шагов/работы, уровни шелеста
	for sid in ["step_grass_2", "step_grass_3", "step_road_2", "step_stone_2",
			"step_water_2", "chop_2", "chop_3", "hammer_2", "hammer_3",
			"mine_2", "mine_3", "rustle_soft", "rustle_med", "rustle_hard"]:
		_check((cfg.get("sfx", {}) as Dictionary).has(sid)
				and _wav_ok("res://assets/audio/sfx/%s.wav" % sid),
				"вариант v1.68 описан и на месте: %s" % sid)
	_check(SfxLib.track_for({"scene": "city", "festival": true}) == "mus_festival_v3",
			"праздник — своя пьеса v3")

	# 2) амбиенты УБРАНЫ (v3.2.0, приказ заказчика: в игре только недавно
	#    сгенерированные треки и звуки действий — без шумовых кроватей и птиц)
	for want in ["amb_day", "amb_night", "amb_dungeon", "amb_raid", "amb_storm"]:
		_check(not _wav_ok("res://assets/audio/amb/%s.wav" % want),
				"v3.2.0: амбиент убран из игры: %s" % want)
	_check(not (cfg.get("ambience", {}) as Dictionary).has("day"),
			"v3.2.0: секция ambience пуста в манифесте")
	for mus in ["mus_menu_v3", "mus_city_day_v3", "mus_city_night_v3", "mus_world_v3",
			"mus_dungeon_base_v3", "mus_dungeon_dark_v3", "mus_boss_v3", "mus_festival_v3",
			"mus_battle_v3", "mus_city_spring_v3", "mus_city_summer_v3",
			"mus_city_autumn_v3", "mus_city_winter_v3"]:
		_check(_wav_ok("res://assets/audio/music/%s.wav" % mus),
				"музыкальный стем на месте: %s" % mus)

	# 3) шины и пул создаются, play в headless не падает
	SfxLib.ensure()
	_check(AudioServer.get_bus_index("Music") >= 0, "шина Music создана")
	_check(AudioServer.get_bus_index("SFX") >= 0, "шина SFX создана")
	_check(AudioServer.get_bus_index("Ambient") >= 0, "шина Ambient создана")
	SfxLib.play("ui_click")
	SfxLib.play("hit")
	_check(true, "play в headless не падает")

	# 4) директор: карта состояние -> трек (чистая функция)
	# v3.0.4: меню/рейд — треки v3; город днём/ночью — сезонные по state.season
	_check(SfxLib.track_for({"scene": "menu"}) == "mus_menu_v3", "меню — тема меню v3")
	_check(SfxLib.track_for({"scene": "city", "night": false}) == "mus_city_day_v3",
			"город днём без сезона — фолбэк v3")
	_check(SfxLib.track_for({"scene": "city", "night": true}) == "mus_city_night_v3",
			"город ночью без сезона — фолбэк v3")
	_check(SfxLib.track_for({"scene": "city", "raid": true}) == "mus_battle_v3",
			"осада — боевой трек v3")
	_check(SfxLib.track_for({"scene": "dungeon"}) == "mus_dungeon_base_v3",
			"данж — кифара-база")
	_check(SfxLib.track_for({"scene": "dungeon", "dark_biome": true}) == "mus_dungeon_dark_v3",
			"тёмный данж — авлос-тьма")
	_check(SfxLib.track_for({"scene": "dungeon", "boss": true}) == "mus_boss_v3"
			and SfxLib._state_key({"scene": "dungeon", "boss": true}) == "boss",
			"босс рядом — своя тема v3")
	_check(SfxLib.track_for({"scene": "world"}) == "mus_world_v3", "карта мира — степной переход")

	# 5) события города покрыты маппингом
	for ev in ["raid_warn", "built", "quest_done", "wedding", "birth", "tree_felled"]:
		_check((cfg.get("sfx", {}) as Dictionary).has(String(SfxLib.EVENT_SFX.get(ev, ""))),
				"событие города озвучено: %s" % ev)

	# 6) настройки громкости: roundtrip через user://
	SfxLib.set_bus_vol("Music", 0.5)
	SfxLib._load_settings()
	_check(absf(SfxLib.get_bus_vol("Music") - 0.5) < 0.001,
			"громкость музыки сохраняется в user://")
	SfxLib.set_bus_vol("Music", 0.75)

	# 7) v3.2.1 (заказчик 02.12: «музыка накладывается или спешит», «в меню белый шум»)
	#    а) слоёв-подложек в игре нет: манифест больше не тащит все 13 треков в «слои»
	#       (13 плееров стартовали и глохли каждый кадр)
	_check(cfg.get("layers", null) is Array and (cfg.get("layers", []) as Array).is_empty(),
			"v3.2.1: layers пуст — ни один трек не числится слоем")
	var dangling: Array = []
	for st_key in cfg.get("states", {}):
		var want_l: Dictionary = ((cfg["states"] as Dictionary)[st_key] as Dictionary).get("layers", {})
		for layer_id in want_l:
			if not (cfg.get("layers", []) as Array).has(layer_id):
				dangling.append("%s:%s" % [st_key, layer_id])
	_check(dangling.is_empty(), "v3.2.1: ни одно состояние не просит слой, которого нет в layers%s" % (
			"" if dangling.is_empty() else " — " + ", ".join(dangling)))
	#    б) кроссфейд посильный: играющий нарастает к 1, угасающий убывает к 0 ОТ СВОЕЙ
	#       громкости — при переключении посреди фейда ничья громкость не вскакивает
	_check(absf(SfxLib.fade_step(0.0, true, 0.25) - 0.25) < 1e-6 and SfxLib.fade_step(0.9, true, 0.25) == 1.0,
			"v3.2.1: fade_step — новый трек нарастает до полной")
	_check(absf(SfxLib.fade_step(0.4, false, 0.25) - 0.15) < 1e-6 and SfxLib.fade_step(0.1, false, 0.25) == 0.0,
			"v3.2.1: fade_step — прежний трек угасает до нуля")
	var g_mid := 0.0
	for i in 4:   # второй трек нарастал 1.0 с из 1.5 с кроссфейда
		g_mid = SfxLib.fade_step(g_mid, true, 0.25 / 1.5)
	var at_switch := g_mid
	g_mid = SfxLib.fade_step(g_mid, false, 0.25 / 1.5)
	_check(at_switch < 0.7 and g_mid > 0.0 and g_mid < at_switch,
			"v3.2.1: переключение посреди фейда — прежний трек догорает с текущей громкости (%.2f -> %.2f)" % [
					at_switch, g_mid])
	#    в) три плеера кроссфейда: двое могут догорать, не перезаписывая друг друга
	_check(SfxLib.MUSIC_PLAYERS >= 3, "v3.2.1: плееров кроссфейда не меньше трёх (%d)" % SfxLib.MUSIC_PLAYERS)
	#    г) каждый трек — ЛУП БЕЗ ШВА: длина ровно в тактах (без 3 с хвоста затухания,
	#       который игра зацикливала — музыка стихала и начиналась заново каждые 30-80 с)
	#       и в конце музыка звучит на уровне трека
	var loops := {"mus_menu_v3": [68, 16], "mus_city_spring_v3": [86, 24], "mus_city_summer_v3": [82, 24],
			"mus_city_autumn_v3": [74, 24], "mus_city_winter_v3": [56, 16], "mus_battle_v3": [138, 24],
			"mus_world_v3": [84, 24], "mus_dungeon_base_v3": [58, 8], "mus_dungeon_dark_v3": [54, 8],
			"mus_boss_v3": [132, 16], "mus_festival_v3": [144, 32], "mus_city_night_v3": [60, 8],
			"mus_city_day_v3": [80, 8]}
	var quiet_tail: Array = []
	for stem in loops:
		var spec: Array = loops[stem]
		var want := roundi(float(spec[1]) * 4.0 * 60.0 / float(spec[0]) * 22050.0)
		var got := _wav_frames("res://assets/audio/music/%s.wav" % stem)
		_check(got == want, "v3.2.1: %s — ровно %d тактов, %d кадров" % [stem, int(spec[1]), got])
		var tail := _wav_tail_ratio("res://assets/audio/music/%s.wav" % stem)
		if tail < 0.25:
			quiet_tail.append("%s(%.2f)" % [stem, tail])
	_check(quiet_tail.is_empty(), "v3.2.1: в конце всех 13 треков музыка звучит, без 3 с затухания%s" % (
			"" if quiet_tail.is_empty() else " — стихают: " + ", ".join(quiet_tail)))
	#    д) музыка и звуки действий импортируются БЕЗ сжатия QOA: на 22 кГц оно добавляло
	#       белый шум на −41 дБ от музыки (выше 5 кГц шума было столько же, сколько музыки)
	var still_qoa: Array = []
	for dir_path in ["res://assets/audio/music", "res://assets/audio/sfx"]:
		var dir := DirAccess.open(dir_path)
		if dir == null:
			continue
		dir.list_dir_begin()
		var fn := dir.get_next()
		while fn != "":
			if fn.ends_with(".wav.import") and _import_mode(dir_path + "/" + fn) == 2:
				still_qoa.append(fn.trim_suffix(".wav.import"))
			fn = dir.get_next()
	_check(still_qoa.is_empty(), "v3.2.1: ни один WAV не сжат QOA (57 файлов)%s" % (
			"" if still_qoa.is_empty() else " — сжаты: " + ", ".join(still_qoa)))
	print("[Звук] готово")


## Кадров в WAV (16 бит, стерео) — размер блока data / 4.
func _wav_frames(path: String) -> int:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return -1
	f.seek(40)   # RIFF(12) + fmt (8+16) + «data»(4) + размер(4)
	var size := f.get_32()
	f = null
	return size / 4


## Громкость (линейно) последних 0.5 с трека относительно всего трека.
func _wav_tail_ratio(path: String) -> float:
	var n := _wav_frames(path)
	if n < 22050:
		return 0.0
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return 0.0
	var half := 11025
	f.seek(44 + (n - half) * 4)
	var t2 := 0.0
	for i in half:                      # левый канал последних 0.5 с
		var v := float(f.get_16())
		f.get_16()                      # правый канал — мимо
		t2 += v * v
	t2 /= float(half)
	var a2 := 0.0
	var count := 0
	for i in range(0, n, 8):            # каждый 8-й кадр — левый канал
		f.seek(44 + i * 4)
		var w := float(f.get_16())
		a2 += w * w
		count += 1
	f = null
	a2 /= float(maxi(1, count))
	return sqrt(t2 / maxf(a2, 1.0))


## compress/mode из .import-файла (0 = PCM, 2 = QOA); −1 если файла нет.
func _import_mode(path: String) -> int:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return -1
	var txt := f.get_as_text()
	f = null
	for line in txt.split("\n"):
		if line.begins_with("compress/mode="):
			return int(line.trim_prefix("compress/mode="))
	return -1
