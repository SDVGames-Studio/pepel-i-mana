extends SceneTree
## Счётчик поисков пути за тик — подтвердить причину зависания 30.11.
## Сценарий дампа: улей + отряд охотников (hunt_ally) + искейка, ПОЛНАЯ
## карта (не PEPEL_TEST_MAPS!), скорость x10. path_px инструментирован
## счётчиком. Печатает тики с максимумом поисков и их суммарную цену.
## Запуск: PEPEL_HIVE_ON=1 godot --headless --path . --script res://tools/diag_path_tick.gd
## НЕ ЗАВЕРШЁН (передано в новый чат): счётчики _calls/_usec объявлены, но
## path_px в scripts/city_map.gd ещё НЕ инструментирован — скрипт напечатает
## НУЛИ по поискам. Чтобы довести: обернуть body path_px (+ время) через
## глобальный счётчик или добавить замер в city_sim_war._raider_move_to.

const HUNT_DAYS := 3   # после вызова отряда гоняем столько игровых дней

var _calls := 0
var _usec := 0


func _initialize() -> void:
	var game: Node = root.get_node_or_null("Game")
	if game == null:
		game = load("res://scripts/game.gd").new()
		game.name = "Game"
		root.add_child(game)
	game.test_mode = true
	game.new_city()
	var sim = game.city_sim
	var map = sim.map
	sim.speed = 10.0
	print("карта: %d x %d, скорость x%.0f" % [map.w, map.h, sim.speed])
	var dt := 1.0 / 30.0
	var forced := false
	var hunt_since := -1
	var worst_calls := 0
	var worst_usec := 0
	var worst_info := ""
	var total_calls := 0
	var total_usec := 0
	var ticks_measured := 0
	for i in 40000:
		if not forced and not (sim.hive as Dictionary).is_empty() \
				and bool((sim.hive as Dictionary).get("active", false)):
			sim.hunter_squad = {"state": "come", "eta_day": int(sim.day) + 1,
					"edge": sim._edge_tile(), "left": 0.0}
			forced = true
			hunt_since = i
			print(">>> отряд охотников вызван: день %d" % int(sim.day))
		_calls = 0
		_usec = 0
		var t_a := Time.get_ticks_usec()
		sim.tick(dt)
		var tick_us := Time.get_ticks_usec() - t_a
		if forced:
			ticks_measured += 1
			total_calls += _calls
			total_usec += _usec
			if _calls > worst_calls:
				worst_calls = _calls
				worst_usec = _usec
				worst_info = "тик %d: поисков %d, путь %.1f мс, весь тик %.1f мс | день %d роли %s" % [
						i, _calls, _usec / 1000.0, tick_us / 1000.0, int(sim.day), _roles(sim)]
		if forced and i - hunt_since > int(float(HUNT_DAYS) * float(sim.cfg["day_length"]) / (dt * sim.speed)):
			break
	print("ИТОГ за %d тиков: поисков пути %d (в среднем %.2f за тик), время пути %.1f мс суммарно (%.2f мс за тик)" % [
			ticks_measured, total_calls, float(total_calls) / maxf(1.0, float(ticks_measured)),
			total_usec / 1000.0, float(total_usec) / 1000.0 / maxf(1.0, float(ticks_measured))])
	print("ХУДШИЙ: %s" % worst_info)
	quit(0)


func _roles(sim) -> String:
	var roles := {}
	for r in (sim.raiders as Array):
		var role: String = String(r.get("role", ""))
		if role == "hunt_ally":
			role += ":" + String(r.get("ha_state", ""))
		roles[role] = int(roles.get(role, 0)) + 1
	return str(roles)
