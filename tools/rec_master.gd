extends SceneTree
## Запись того, что игра РЕАЛЬНО отправляет на звуковую карту (шина Master) — для
## жалоб вида «в игре звучит не так, как файл» (v3.2.1: так найдены белый шум
## сжатия QOA и 3 с затухания в лупе). Запуск (headless подходит — звук тихий,
##dummy-драйвер всё равно микширует):
##   godot --headless --path . --script res://tools/rec_master.gd
## Сцена — PEPEL_SCENE (по умолчанию главное меню), секунды — PEPEL_SECONDS
## (по умолчанию 20). Результат: user://rec_master.wav. Дальше вычесть из записи
## файл трека (эталон пересэмплировать на 44100 и выровнять корреляцией):
## остаток = шум, который добавили импорт/движок; как считалось — CHANGELOG_E2.md,
## раздел v3.2.1. Положение плеера в headless отстаёт от реального времени —
## выравнивать по корреляции, а не по секундомеру.

const SECONDS_DEFAULT := 20.0

var _rec: AudioEffectRecord
var _t0 := 0
var _frames := 0
var _state := 0     # 0 = ждём дерево, 1 = пишем, 2 = всё


func _initialize() -> void:
	for pair in [["Loc", "res://scripts/loc.gd"], ["Game", "res://scripts/game.gd"],
			["SfxDirector", "res://scripts/sfx_director.gd"]]:
		if root.get_node_or_null(NodePath(String(pair[0]))) == null:
			var n: Node = (load(String(pair[1])) as Script).new()
			n.name = String(pair[0])
			root.add_child(n)
	AudioServer.add_bus_effect(AudioServer.get_bus_index("Master"), _mk_recorder())
	Engine.max_fps = 60
	process_frame.connect(_on_frame)


func _mk_recorder() -> AudioEffectRecord:
	_rec = AudioEffectRecord.new()
	_rec.format = AudioStreamWAV.FORMAT_16_BITS
	return _rec


func _on_frame() -> void:
	if _state == 2:
		return
	_frames += 1
	if _state == 0:
		if _frames >= 3:
			var scene := OS.get_environment("PEPEL_SCENE")
			change_scene_to_packed(load(scene if scene != "" else "res://scenes/main_menu.tscn"))
			_rec.set_recording_active(true)
			_t0 = Time.get_ticks_usec()
			_state = 1
		return
	if float(Time.get_ticks_usec() - _t0) / 1000000.0 < _seconds():
		return
	_rec.set_recording_active(false)
	var wav := _rec.get_recording()
	var err := wav.save_to_wav("user://rec_master.wav")
	print("записано %.2f с -> %s (err=%d); играющих плееров музыки: %d, трек: %s" % [
			wav.get_length(), ProjectSettings.globalize_path("user://rec_master.wav"), err,
			SfxLib._music_players.filter(func(p: AudioStreamPlayer) -> bool: return p.playing).size(),
			SfxLib._music_track])
	_state = 2
	quit(0 if err == OK else 1)


func _seconds() -> float:
	var env := OS.get_environment("PEPEL_SECONDS")
	return float(env) if env != "" else SECONDS_DEFAULT
