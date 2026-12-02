extends SceneTree
## Воспроизведение зависания 30.11.2026 (дамп: день 10, рейд+улей+ищейка,
## 7 рейдеров, «белые шарики» = странствующие охотники hunt_ally).
## Отряд охотников СОЗДАЁТСЯ ПРИНУДИТЕЛЬНО (шанс 25% после отбитой волны
## в headless не выпадает — волны не отбиваются без героя). Прогоняется
## полный цикл: приход -> штурм улья -> улей рушится -> судьба охотников.
## Отчёт: роли рейдеров по дням, состояние улья/отряда, медленные тики.
## Запуск:
##   PEPEL_TEST_MAPS=1 PEPEL_HIVE_ON=1 godot --headless --path . --script res://tools/diag_freeze.gd

func _initialize() -> void:
	var game: Node = root.get_node_or_null("Game")
	if game == null:
		game = load("res://scripts/game.gd").new()
		game.name = "Game"
		root.add_child(game)
	game.test_mode = true
	game.new_city()
	var sim = game.city_sim
	sim.speed = 10.0
	var dt := 1.0 / 30.0
	var day_len := float(sim.cfg["day_length"])
	var total_days := 16
	var max_ticks := int(float(total_days) * day_len / (dt * sim.speed)) + 400
	var last_day := int(sim.day)
	var forced := false
	var worst_ms := 0.0
	var worst_tick := -1
	var slow := 0
	var t_all := Time.get_ticks_usec()
	var prev_roles := ""
	var prev_hive := true
	for i in max_ticks:
		# как только улей построился — принудительно зовём отряд охотников
		if not forced and not (sim.hive as Dictionary).is_empty() \
				and bool((sim.hive as Dictionary).get("active", false)):
			sim.hunter_squad = {"state": "come", "eta_day": int(sim.day) + 1,
					"edge": sim._edge_tile(), "left": 0.0}
			forced = true
			print(">>> отряд охотников вызван: день %d" % int(sim.day))
		var t_a := Time.get_ticks_usec()
		sim.tick(dt)
		var ms := float(Time.get_ticks_usec() - t_a) / 1000.0
		if ms > worst_ms:
			worst_ms = ms
			worst_tick = i
		if ms > 300.0:
			slow += 1
			if slow <= 3:
				print("МЕДЛЕННО: тик %d за %.0f мс | %s" % [i, ms, _state(sim)])
		if ms > 5000.0:
			print("СТОП: тик %d за %.0f мс — зависание | %s" % [i, ms, _state(sim)])
			break
		# печатать ИЗМЕНЕНИЯ состояния (роли/отряд/улей), а не каждый тик
		var sig := _roles(sim) + "|" + String((sim.hunter_squad as Dictionary).get("state", "-")) \
				+ "|" + str(bool((sim.hive as Dictionary).get("active", false)))
		if sig != prev_roles:
			print("изм.: %s" % _state(sim))
			prev_roles = sig
	var total_s := float(Time.get_ticks_usec() - t_all) / 1e6
	print("ИТОГ: тиков %d за %.1f с | макс тик %.1f мс (тик %d) | медленных >300мс: %d" % [
			max_ticks, total_s, worst_ms, worst_tick, slow])
	quit(0)


func _roles(sim) -> String:
	var roles := {}
	for r in (sim.raiders as Array):
		var role := String(r.get("role", "")) + ":" + String(r.get("ha_state", "")) if String(r.get("role", "")) == "hunt_ally" else String(r.get("role", ""))
		roles[role] = int(roles.get(role, 0)) + 1
	return str(roles)


func _state(sim) -> String:
	var hs: Dictionary = sim.hunter_squad
	return "день %d | рейд=%s улей=%s | роли %s | отряд %s | духов %d" % [
			int(sim.day), str(sim.raid_active),
			str(bool((sim.hive as Dictionary).get("active", false))),
			_roles(sim), String(hs.get("state", "-")), (sim.spirits as Array).size()]
