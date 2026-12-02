extends "res://tests/test_base.gd"
## Аудит вызовов (v3.2.3): всякий Game.<имя>( в scripts/*.gd должен существовать
## у автозагрузки. Повод: страж зависаний с v2.6.7 звал несуществующее
## Game.is_minimized() и на первом же настоящем застое умирал с ошибкой,
## не написав user://freeze_dump.log (заказчик: «зависла при рейде с охотниками»).


func _test_game_calls() -> void:
	print("[v3.2.3: аудит вызовов Game]")
	var re := RegEx.new()
	re.compile("Game[.]([A-Za-z_][A-Za-z0-9_]*)[(]")
	var where := {}
	_scan("res://scripts", re, where)
	var missing: Array = []
	for n in where:
		if not Game.has_method(String(n)):
			missing.append("%s (%s)" % [n, ", ".join(where[n])])
	_check(where.size() >= 30, "v3.2.3: аудит собрал вызовы Game (%d разных имён)" % where.size())
	_check(missing.is_empty(), "v3.2.3: ни один скрипт не зовёт несуществующий метод Game%s" % (
			"" if missing.is_empty() else " — нет метода: " + ", ".join(missing)))


func _scan(path: String, re: RegEx, where: Dictionary) -> void:
	var d := DirAccess.open(path)
	if d == null:
		return
	d.list_dir_begin()
	var fn := d.get_next()
	while fn != "":
		if fn.ends_with(".gd"):
			var f := FileAccess.open(path + "/" + fn, FileAccess.READ)
			if f != null:
				var txt := f.get_as_text()
				f = null
				for m in re.search_all(txt):
					var n := m.get_string(1)
					if not where.has(n):
						where[n] = []
					var files: Array = where[n]
					if files.size() < 3 and not files.has(fn):
						files.append(fn)
		elif d.current_is_dir() and not fn.begins_with("."):
			_scan(path + "/" + fn, re, where)
		fn = d.get_next()


func _test_watchdog() -> void:
	print("[v3.2.3: страж зависаний]")
	var city: Variant = (load("res://scenes/city.tscn") as PackedScene).instantiate()
	_check(not bool(city.is_game_minimized()),
			"v3.2.3: проверка «окно свёрнуто» у стража работает (headless — не свёрнуто)")
	city.free()
	# v3.2.4: поток стража останавливается, когда город уходит из дерева
	# (прежде жил дальше и трогал удалённый объект — на выходе из игры код 139).
	# В раннере узлы «вне дерева» (is_inside_tree() ложен даже у root), поэтому
	# _exit_tree вызываю так, как его вызывает движок при уходе узла из дерева.
	# (в рабочей копии на Windows строки могут быть CRLF — привожу к LF)
	var src: String = (load("res://scripts/city_base.gd") as Script).source_code.replace("\r\n", "\n")
	var a := src.find("func _exit_tree() -> void:")
	var b := src.find("\n\n", a + 1)   # тело функции — до первой пустой строки
	_check(a >= 0 and b > a and src.substr(a, b - a).find("_stop_watchdog()") >= 0,
			"v3.2.4: _exit_tree города останавливает стража")
	var live: Variant = (load("res://scenes/city.tscn") as PackedScene).instantiate()
	# v3.2.4: строка дампа — с числами. Прежде «%» схватывал лишь последний кусок суммы
	# строк, а в списке значений стоял «улей» без своего места (строка в %d) —
	# форматирование падало, и в файл уходил шаблон «…%d…»
	var report: String = live.freeze_report(6500000, _make_sim())
	_check(report.begins_with("ЗАВИСАНИЕ: пульс стоял 6500 мс | день ") and report.find("%") < 0
				and report.find("| улей=false |") >= 0,
			"v3.2.4: дамп зависания содержит числа, а не шаблон «%%d» (%s)" % report.strip_edges())
	live._wd_start()
	var th: Thread = live._wd_thread
	live._wd_start()   # повторный старт не должен плодить второй поток
	var same: bool = live._wd_thread == th
	OS.delay_msec(60)   # пусть поток успеет заснуть в своей порции (250 мс) — будим именно спящего
	var was_alive: bool = th.is_alive()
	var t0 := Time.get_ticks_msec()
	live._exit_tree()
	var took := Time.get_ticks_msec() - t0
	_check(same and was_alive and not th.is_alive() and live._wd_thread == null and took < 1000,
			"v3.2.4: поток стража один и останавливается, когда город уходит из дерева (%d мс)" % took)
	live.free()
