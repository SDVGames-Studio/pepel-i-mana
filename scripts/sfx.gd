class_name SfxLib
extends Object
## Звук (v1.65, программа «Оживление» аспект 1 — ЗВУК-ФУНДАМЕНТ).
## Вся логика — СТАТИКА: вызовы SfxLib.play(...) безопасны в любом
## контексте (в headless-тестах автозагрузок нет — пул создаётся лениво
## под текущий SceneTree, headless-драйвер аудио молчит).
## Шины: Master / Music / SFX / UI / Ambient (Ambient пуста — амбиент-лупы
## убраны в v3.2.0, шина оставлена для совместимости настроек);
## громкости — user://audio_settings.json.
## Музыкальный директор (состояния/переходы/слои) — data/music.json +
## SfxLib.director_tick(state) — выбор трека (редкий тик) и SfxLib.smooth_tick(delta)
## — кроссфейд/слои каждый кадр; зовёт sfx_director.gd (автозагрузка).
## v3.2.1 (заказчик 02.12: «музыка накладывается или спешит»): кроссфейд ведётся
## ПОСИЛЬНО для каждого плеера — при частых переключениях угасающий трек догорает с
## текущей громкости, а не вскакивает обратно на полную; слой, которого ни одно
## состояние не просит, не заводится (13 плееров стартовали и глохли каждый кадр);
## loop_end округляется до целого числа кадров.

const MANIFEST := "res://data/music.json"
const SETTINGS := "user://audio_settings.json"

static var _cfg: Dictionary = {}
static var _ready := false
static var _streams: Dictionary = {}      # путь -> AudioStreamWAV
static var _sfx_pool: Array = []
const MUSIC_PLAYERS := 3                  # v3.2.1: три плеера кроссфейда — при частых переключениях прежние треки догорают каждый сам
static var _music_players: Array = []     # AudioStreamPlayer-ы кроссфейда
static var _music_active: AudioStreamPlayer = null
static var _music_track := ""
static var _last_state: Dictionary = {}   # v3.2.0: состояние последнего director_tick — для smooth_tick
static var _gain: Dictionary = {}         # v3.2.1: плеер -> его ход фейда 0..1 (1 = полная громкость)
static var _layers: Dictionary = {}       # id слоя -> AudioStreamPlayer
static var _layer_target: Dictionary = {}
static var _vol := {"Master": 1.0, "Music": 0.75, "SFX": 0.9, "UI": 0.8, "Ambient": 0.7}

## События города -> звук (роутер city_events.gd зовёт event()).
const EVENT_SFX := {
	"raid_warn": "alarm", "raid_start": "alarm", "raid_breached": "alarm",
	"built": "build_done", "quest_done": "quest_done", "wedding": "wedding",
	"birth": "birth", "tree_felled": "tree_fall", "morning_plan": "bell_day",
	"raid_repelled": "fanfare", "found_day": "wedding", "legend_joined": "fanfare",
	"hive_destroyed": "fanfare", "necro_revealed": "rune",
}


static func ensure() -> void:
	if _ready:
		return
	# шины
	for bus in ["Music", "SFX", "UI", "Ambient"]:
		if AudioServer.get_bus_index(bus) == -1:
			AudioServer.add_bus()
			AudioServer.set_bus_name(AudioServer.bus_count - 1, bus)
			AudioServer.set_bus_send(AudioServer.bus_count - 1, "Master")
	# манифест
	var f := FileAccess.open(MANIFEST, FileAccess.READ)
	if f != null:
		var parsed: Variant = JSON.parse_string(f.get_as_text())
		_cfg = parsed if parsed is Dictionary else {}
	f = null
	_load_settings()
	_apply_volumes()
	# игроки лениво под текущий root (headless: dummy-драйвер молчит)
	var root := _root()
	if root == null:
		return   # _ready остаётся false — ensure() повторится на следующем вызове
	# v1.65.1 фикс: во время _ready автозагрузки root занят setup детей —
	# прямой add_child ПРОВАЛИВАЕТСЯ ("Parent node is busy"), игроки
	# оставались вне дерева и всё молчало. Только call_deferred.
	for i in 10:
		var p := AudioStreamPlayer.new()
		p.bus = "SFX"
		root.call_deferred("add_child", p)
		_sfx_pool.append(p)
	_music_players.clear()
	for i in MUSIC_PLAYERS:
		var mp := _mk_player(root, "Music")
		mp.volume_db = -60.0
		_music_players.append(mp)
		_gain[mp] = 0.0
	_music_active = _music_players[0]
	# v1.65.1 фикс: «layers» в манифесте — МАССИВ id (было .keys() на массиве —
	# крэш ensure() посреди инициализации = полная тишина в игре)
	for layer_id in _cfg.get("layers", []):
		var lp := _mk_player(root, "Music")
		lp.volume_db = -60.0
		_layers[String(layer_id)] = lp
		_layer_target[String(layer_id)] = 0.0
	_ready = true


static func _mk_player(root: Node, bus: String) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	p.bus = bus
	root.call_deferred("add_child", p)   # v1.65.1: deferred (root busy при старте)
	return p


static func _root() -> Node:
	var ml := Engine.get_main_loop()
	if ml is SceneTree:
		return (ml as SceneTree).root
	return null


# --- эффекты -----------------------------------------------------------------

static func play(id: String, vol := 1.0) -> void:
	ensure()
	var sfx_list: Dictionary = _cfg.get("sfx", {})
	var def: Dictionary = sfx_list.get(id, {})
	var file := String(def.get("file", "assets/audio/sfx/%s.wav" % id))
	var stream := _stream(file, false)
	if stream == null or _root() == null:
		return
	var p: AudioStreamPlayer = null
	for cand in _sfx_pool:
		if not (cand as AudioStreamPlayer).playing and (cand as AudioStreamPlayer).is_inside_tree():
			p = cand
			break
	if p == null or not p.is_inside_tree():
		return   # v1.65.3: headless/deferred — молча пропускаем
	p.volume_db = linear_to_db(clampf(float(def.get("vol", 1.0)) * vol * _vol.get("SFX", 0.9), 0.0, 1.0))
	p.pitch_scale = float(def.get("pitch", 1.0)) * (1.0 + randf_range(-0.04, 0.04))
	p.play()


## Звук городского события по его типу (неизвестные — молча).
static func event(ev_type: String) -> void:
	if EVENT_SFX.has(ev_type):
		play(String(EVENT_SFX[ev_type]))


# --- музыка: директор --------------------------------------------------------

## state: {"scene": "menu"|"city"|"dungeon"|"world", "night": bool,
## "raid": bool, "boss": bool, "dark_biome": bool, "busy": bool,
## "festival": bool}
## Выбор трека: мгновенное решение по состоянию (вызывается реже — раз в 0.4с).
static func director_tick(state: Dictionary) -> void:
	ensure()
	if _cfg.is_empty() or _root() == null:
		return
	var track := track_for(state)
	if track != _music_track:
		_switch_music(track)
	_last_state = state


## Плавные процессы — КАЖДЫЙ КАДР: кроссфейд музыки и громкости слоёв.
## v3.2.0: раньше их тикал director_tick с delta, которую директор
## обнулял ДО вызова (всегда 0.0) — кроссфейд не двигался никогда.
static func smooth_tick(delta: float) -> void:
	if _cfg.is_empty():
		return
	_fade_tick(delta)
	_layers_tick(_last_state, delta)


## Карта состояние -> трек (чистая функция — тестируется headless).
## Ключ состояния выводится из scene/флагов (_state_key), приоритеты
## (boss > raid > ...) расписаны в data/music.json -> priority.
static func track_for(state: Dictionary) -> String:
	var key := _state_key(state)
	var states: Dictionary = _cfg.get("states", {})
	var prio: Dictionary = _cfg.get("priority", {})
	var best := "city_day"
	var best_p := -1
	for cand in ["menu", "boss", "raid", "dungeon_dark", "dungeon", "world",
			"city_festival", "city_night", "city_day"]:
		if cand != key:
			continue
		var p := int(prio.get(cand, 0))
		if p > best_p:
			best_p = p
			best = cand
	var out := String((states.get(best, {}) as Dictionary).get("music", "mus_city_day_v3"))
	# v3.0.4: сезонные треки города — states.<ключ>.seasons.<сезон>
	if best == "city_day" or best == "city_night":
		var seasons: Dictionary = (states.get(best, {}) as Dictionary).get("seasons", {})
		var ssn := String(state.get("season", ""))
		if (seasons as Dictionary).has(ssn):
			out = String((seasons as Dictionary)[ssn])
	return out


static func _switch_music(track: String) -> void:
	if track == _music_track:
		return
	if _music_active == null or not _music_active.is_inside_tree():
		return   # v1.65.1: игроки добавляются deferred — вернёмся на след. тик
	_music_track = track
	var stream := _stream("assets/audio/music/%s.wav" % track, true)
	if stream == null:
		return
	# кроссфейд: новый трек — в свободный плеер, с нуля; прежний догорает со СВОЕЙ
	# текущей громкости (v3.2.1). Свободнее всех — остановленный, иначе самый тихий.
	var idle: AudioStreamPlayer = null
	for p in _music_players:
		if p == _music_active:
			continue
		if idle == null or (not p.playing and idle.playing) \
				or (p.playing == idle.playing and float(_gain.get(p, 0.0)) < float(_gain.get(idle, 0.0))):
			idle = p
	if idle == null:
		return
	idle.stop()
	idle.stream = stream
	idle.volume_db = -60.0
	idle.play()
	_music_active = idle
	_gain[idle] = 0.0
	_fade_tick(0.0)
	# угасающие глушатся по завершении фейда (в _fade_tick)


## Чистая математика кроссфейда (тестируется headless): за шаг step играющий
## трек нарастает к 1, угасающий убывает к 0 — от СВОЕЙ текущей громкости, поэтому
## при переключении посреди фейда ничья громкость не вскакивает.
static func fade_step(gain: float, active: bool, step: float) -> float:
	return minf(1.0, gain + step) if active else maxf(0.0, gain - step)


static func _fade_tick(delta: float) -> void:
	var cross: float = maxf(0.1, float(_cfg.get("crossfade", 1.5)))
	var step := delta / cross
	for p in _music_players:
		var g: float = fade_step(float(_gain.get(p, 0.0)), p == _music_active, step)
		_gain[p] = g
		if p != _music_active and g <= 0.0 and p.playing:
			p.stop()
		p.volume_db = linear_to_db(maxf(g * _vol.get("Music", 0.75), 0.0001))


static func _layers_tick(state: Dictionary, delta: float) -> void:
	# музыкальные слои состояния (busy/festival/boss/dark) + слои-таргеты
	var states: Dictionary = _cfg.get("states", {})
	var key := _state_key(state)
	var want: Dictionary = (states.get(key, {}) as Dictionary).get("layers", {})
	if bool(state.get("boss", false)) and key.begins_with("dungeon"):
		want = (states.get("boss", {}) as Dictionary).get("layers", {})
	for id in _layers:
		var target: float = float(_layer_target.get(id, 0.0))
		if want.has(id):
			target = maxf(target, 0.85)
		var p: AudioStreamPlayer = _layers[id]
		if not p.is_inside_tree():
			continue   # v1.65.1: deferred ещё не отработал
		if not p.playing:
			if target <= 0.0:
				continue   # v3.2.1: слой, которого ни одно состояние не просит, не заводим
			var stream := _stream("assets/audio/music/%s.wav" % id, true)
			if stream == null:
				continue
			p.stream = stream
			p.volume_db = -60.0
			p.play()
		var linear := clampf(db_to_linear(p.volume_db), 0.0, 1.0)
		linear = lerpf(linear, target, clampf(delta * 1.2, 0.0, 1.0))
		p.volume_db = linear_to_db(maxf(linear, 0.0001))
		if linear < 0.02 and target == 0.0:
			p.stop()
			p.volume_db = -60.0


static func _state_key(state: Dictionary) -> String:
	var scene := String(state.get("scene", "city"))
	if bool(state.get("boss", false)):
		return "boss"
	if bool(state.get("raid", false)):
		return "raid"
	if scene == "dungeon":
		return "dungeon_dark" if bool(state.get("dark_biome", false)) else "dungeon"
	if scene == "world":
		return "world"
	if scene == "menu":
		return "menu"
	if bool(state.get("festival", false)):
		return "city_festival"
	if bool(state.get("night", false)):
		return "city_night"
	return "city_day"


# --- потоки ------------------------------------------------------------------

## WAV из кэша; loop=true — дубликат с включённым зацикливанием.
static func _stream(path: String, loop: bool) -> AudioStreamWAV:
	var key := path + ("#loop" if loop else "")
	if _streams.has(key):
		return _streams[key]
	var stream: AudioStreamWAV = null
	if ResourceLoader.exists(path):
		var loaded: Variant = load(path)
		stream = loaded if loaded is AudioStreamWAV else null
	if stream != null and loop:
		stream = stream.duplicate()
		stream.loop_mode = AudioStreamWAV.LOOP_FORWARD
		stream.loop_begin = 0
		# v3.2.1: до целого кадра — int() на длине с дробью резал последний кадр трека
		stream.loop_end = roundi(stream.get_length() * stream.mix_rate)
	_streams[key] = stream
	return _streams[key]


# --- громкость и настройки ---------------------------------------------------

static func set_bus_vol(bus: String, linear: float) -> void:
	ensure()
	_vol[bus] = clampf(linear, 0.0, 1.0)
	var idx := AudioServer.get_bus_index(bus)
	if idx >= 0:
		AudioServer.set_bus_volume_db(idx, linear_to_db(maxf(0.0001, _vol[bus])))
	save_settings()
	# активная музыка перетюнется на следующем _fade_tick


static func get_bus_vol(bus: String) -> float:
	ensure()
	return float(_vol.get(bus, 1.0))


## Выключена ли музыка (тумблер v2.4.1, клавиша V / кнопка в паузе).
static var _music_muted := false


static func music_muted() -> bool:
	return _music_muted


## Музыка выкл/вкл: шина Music -> 0; предыдущая громкость лежит в
## _vol["Music_prev"] и переживает перезапуск (тот же audio_settings.json).
static func set_music_muted(m: bool) -> void:
	ensure()
	_music_muted = m
	if m:
		var cur := float(_vol.get("Music", 0.75))
		if cur > 0.05:
			_vol["Music_prev"] = cur
		_vol["Music"] = 0.0
	else:
		var prev := float(_vol.get("Music_prev", 0.75))
		if prev <= 0.05:
			prev = 0.75
		_vol["Music"] = prev
	save_settings()
	_apply_volumes()


## Тумблер: возвращает новое состояние (true — музыка выключена).
static func toggle_music_mute() -> bool:
	set_music_muted(not _music_muted)
	return _music_muted


## v2.5.4: универсальный тумблер шины (для кнопки «весь звук»).
## prev-громкость хранится в _vol["<bus>_prev"].
static func set_bus_muted(bus: String, m: bool) -> void:
	ensure()
	if m:
		var cur := float(_vol.get(bus, 1.0))
		if cur > 0.05:
			_vol[bus + "_prev"] = cur
		_vol[bus] = 0.0
	else:
		var prev := float(_vol.get(bus + "_prev", _vol.get(bus, 0.0)))
		if prev <= 0.05:
			prev = 0.8
		_vol[bus] = prev
	save_settings()
	_apply_volumes()


static func bus_muted(bus: String) -> bool:
	return float(_vol.get(bus, 1.0)) <= 0.05


## Тумблер шины: возвращает новое состояние (true — заглушена).
static func toggle_bus_mute(bus: String) -> bool:
	set_bus_muted(bus, not bus_muted(bus))
	return bus_muted(bus)


static func save_settings() -> void:
	var f := FileAccess.open(SETTINGS, FileAccess.WRITE)
	if f != null:
		f.store_string(JSON.stringify(_vol))
		f.flush()
		f = null


static func _load_settings() -> void:
	# v1.65.1 фикс: пустой/битый файл (прерывание записи) — молча дефолты
	if not FileAccess.file_exists(SETTINGS):
		return
	var f := FileAccess.open(SETTINGS, FileAccess.READ)
	if f == null:
		return
	var txt := f.get_as_text()
	f = null
	if txt.strip_edges() == "":
		return
	var parsed: Variant = JSON.parse_string(txt)
	if parsed is Dictionary:
		for k in (parsed as Dictionary):
			_vol[String(k)] = float(parsed[k])


static func _apply_volumes() -> void:
	for bus in _vol:
		var idx := AudioServer.get_bus_index(String(bus))
		if idx >= 0:
			AudioServer.set_bus_volume_db(idx, linear_to_db(maxf(0.0001, float(_vol[bus]))))
