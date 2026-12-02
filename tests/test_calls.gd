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
