extends SceneTree
## Диагностика «что звучит в меню»: открывает главную сцену меню, ждёт
## раскрутку директора (он тикает раз в 0.4с) и печатает ВСЕ играющие
## AudioStreamPlayer-ы: шина, файл, громкость. Запуск ОКОННО:
##   godot --path . --script res://tools/diag_menu_audio.gd

var _frames := 0


func _initialize() -> void:
	process_frame.connect(_on_frame)


func _dump(tag: String) -> void:
	print("=== %s (кадр %d) ===" % [tag, _frames])
	var n_playing := 0
	for p in _walk(root):
		if not p.playing:
			continue
		n_playing += 1
		var nm := "loop"
		if p.stream is AudioStreamWAV and (p.stream as AudioStreamWAV).resource_path != "":
			nm = (p.stream as AudioStreamWAV).resource_path.get_file()
		print("  bus=%-8s vol=%6.1f dB  len=%.1fs  %s" % [
				p.bus, p.volume_db, p.stream.get_length(), nm])
	print("  играющих: %d" % n_playing)


func _walk(node: Node) -> Array:
	var out: Array = []
	if node is AudioStreamPlayer:
		out.append(node)
	for c in node.get_children():
		out.append_array(_walk(c))
	return out


func _on_frame() -> void:
	_frames += 1
	if _frames == 1:
		var cs := load("res://scenes/main_menu.tscn")
		if cs == null:
			print("main_menu.tscn не найдена")
			quit(1)
			return
		change_scene_to_packed(cs)
	if _frames == 30 or _frames == 90 or _frames == 180:
		_dump("меню")
	if _frames >= 180:
		quit(0)
