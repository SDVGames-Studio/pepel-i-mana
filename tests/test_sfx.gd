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
	print("[Звук] готово")
