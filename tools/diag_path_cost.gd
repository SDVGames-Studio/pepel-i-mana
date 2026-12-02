extends SceneTree
## Проверка гипотезы зависания 30.11: охотник (hunt_ally) ищет путь к улью
## ПО СЕТКЕ МУТАНТОВ (path_px(..., true)). Если путь закрыт (стены/ворота),
## A* обязан обойти всю карту, прежде чем вернуть «пути нет». Охотник
## стоит и ПОВТОРЯЕТ поиск каждые 0.5 с — 3 охотника × полный обход.
## Здесь измеряется цена: (а) путь есть, (б) пути нет — на карте города.
## Запуск: PEPEL_TEST_MAPS=1 godot --headless --path . --script res://tools/diag_path_cost.gd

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
	print("карта: %d x %d тайлов" % [map.w, map.h])
	map.ensure_astar()
	# (а) путь есть: от края к центру
	var far := Vector2i(3, map.h - 4)
	var mid: Vector2i = map.spawn_tile
	var n := 30
	var t0 := Time.get_ticks_usec()
	for i in n:
		map.path_px(map.tile_center_px(far), mid, true)
	var ok_ms := float(Time.get_ticks_usec() - t0) / 1000.0 / n
	# (б) пути НЕТ: изолируем клетку — делаем её сплошной для мутантов
	var goal: Vector2i = map.spawn_tile + Vector2i(20, 0)
	for dy in range(-1, 2):
		for dx in range(-1, 2):
			var t: Vector2i = goal + Vector2i(dx, dy)
			if map.in_bounds(t):
				map.refresh_tile_solid(t)
	var t1 := Time.get_ticks_usec()
	var got := 0
	for i in n:
		if not map.path_px(map.tile_center_px(far), goal, true).is_empty():
			got += 1
	var bad_ms := float(Time.get_ticks_usec() - t1) / 1000.0 / n
	print("путь ЕСТЬ  : %.2f мс за поиск" % ok_ms)
	print("путь к дальней цели: %.2f мс за поиск (%d из %d нашли)" % [bad_ms, got, n])
	# (в) честный «пути нет»: цель на воде
	var water := Vector2i(-1, -1)
	for y in map.h:
		for x in map.w:
			if int(map.grid[y][x]) == map.TILE_WATER:
				water = Vector2i(x, y)
				break
		if water.x >= 0:
			break
	if water.x >= 0:
		t1 = Time.get_ticks_usec()
		for i in n:
			map.path_px(map.tile_center_px(far), water, true)
		print("цель НЕпроходима: %.3f мс (path_px выходит сразу по is_walkable)" % (
				float(Time.get_ticks_usec() - t1) / 1000.0 / n))
	quit(0)
