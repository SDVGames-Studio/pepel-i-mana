extends "res://tests/test_base.gd"
## Фермы (v3.2.5, заказчик 02.12: «я писал, чтобы ферма не строилась впритык к полю
## другой фермы — а тут ферма стоит вблизи поля, и её нижнее поле не сеется»).
##  - правило отступа от чужого поля (для игрока и самостроя);
##  - самострой фермы — по максимуму свободной земли (скан v3.0 для фермы
##    ниоткуда не звался, ферма шла «в район» к прежней);
##  - без семян на новое поле староста ферму не закладывает, а город пишет
##    письмо «грядки пустуют» (в сейве заказчика: 43 вспаханные грядки, семян 0).

const LOC_KEYS := ["city.placement_farm_gap", "city.hover_field_no_seeds", "city.farm_no_seeds_letter"]


func _rect_gap_to_cells(t: Vector2i, w: int, cells: Array) -> int:
	var best := 1 << 30
	for c: Vector2i in cells:
		var dx := maxi(maxi(t.x - c.x, c.x - (t.x + w - 1)), 0)
		var dy := maxi(maxi(t.y - c.y, c.y - (t.y + w - 1)), 0)
		best = mini(best, maxi(dx, dy))
	return best


func _test_farm_place() -> void:
	print("[v3.2.5: фермы — отступ, выхлоп, семена]")
	var loc: Variant = tree.root.get_node_or_null("Loc")
	if loc != null and (loc._strings as Dictionary).is_empty():
		loc.load_locale(String(loc.LOCALE))
	for k in LOC_KEYS:
		_check(not String(Loc.t(k)).is_empty() and String(Loc.t(k)) != k, "v3.2.5: локализация %s" % k)
	var sim = _make_sim()
	var farm1: Dictionary = _build_now(sim, "farm")
	var field: Dictionary = {}
	for z in sim.zones:
		if int(z.get("farm", -1)) == int(farm1["id"]):
			field = z
			break
	_check(not field.is_empty(), "у первой фермы распахано поле (%d клеток)" % (field["cells"] as Array).size())
	var w: int = sim.bld_w_of_type("farm")
	var cells: Array = field["cells"]
	var gap_cfg := int(sim.cfg.get("farming", {}).get("farm_field_gap", 2))
	# а) отступ: клетка вплотную к чужому полю — нельзя; с нужным отступом — можно
	var flush: Vector2i = Vector2i(-999, -999)
	var far: Vector2i = Vector2i(-999, -999)
	var center: Vector2i = sim.map.spawn_tile
	for dy in range(-12, 13):
		for dx in range(-12, 13):
			var t: Vector2i = center + Vector2i(dx, dy)
			if not sim.is_buildable_rect("farm", t):
				continue
			var g := _rect_gap_to_cells(t, w, cells)
			if g == 1 and flush.x == -999:
				flush = t
			if g >= gap_cfg + 1 and far.x == -999:
				far = t
	_check(flush.x != -999, "v3.2.5: нашлась площадка вплотную к чужому полю")
	if flush.x != -999:
		_check(sim.placement_block("farm", flush) == "city.placement_farm_gap",
				"v3.2.5: ферму не ставят впритык к чужому полю (%s)" % sim.placement_block("farm", flush))
		_check(not sim.place_building("farm", flush), "v3.2.5: стройка впритык к полю не заложена")
	_check(far.x != -999 and sim.placement_block("farm", far) == "",
			"v3.2.5: с отступом %d клетки ферму ставить можно" % gap_cfg)
	# б) семена: стартовых 16 не хватает на второе поле — самострой ферму не ищет
	_check(sim._seeds_short_for_new_farm(), "v3.2.5: 16 семян на новое поле при 40 грядках — мало")
	_check(sim._find_autobuild_tile("farm") == Vector2i(-1, -1),
			"v3.2.5: без семян самострой не закладывает ферму")
	sim._no_seeds_warn_day = -100
	# поле вспахано, ничем не засеяно, семян нет (как в сейве заказчика)
	var fill_work := float(sim.cfg.get("zones", {}).get("fill_work", 4.0))
	var n: int = (field["progress"] as Array).size()
	var crops: Array = field.get("crops", [])
	while crops.size() < n:
		crops.append({})
	field["crops"] = crops
	for i in n:
		(field["progress"] as Array)[i] = fill_work
		crops[i] = {}
	sim.res["seeds"] = 0.0
	var bare_before: int = int(sim.bare_field_cells())
	_check(bare_before == n, "v3.2.5: пустых вспаханных грядок %d из %d" % [bare_before, n])
	# письмо «нет семян» — раз в день (событие симуляции; город показывает письмом)
	var ev_n0: int = (sim.events as Array).size()
	sim._warn_no_seeds(bare_before)
	sim._warn_no_seeds(bare_before)
	var seeds_events := 0
	for i in range(ev_n0, (sim.events as Array).size()):
		if String((sim.events as Array)[i].get("type", "")) == "farm_no_seeds":
			seeds_events += 1
	_check(seeds_events == 1,
			"v3.2.5: событие «грядки пустуют — нет семян» выходит один раз в день (%d)" % seeds_events)
	_check(bool((load("res://scripts/notice_feed.gd") as Script).get_script_constant_map()["LETTER_KINDS"].has("farm_no_seeds")),
			"v3.2.5: «нет семян» — письмо (тип зарегистрирован в панели)")
	# в) с семенами: место находится, с отступом и по максимуму свободной земли
	sim.res["seeds"] = 200.0
	var t0 := Time.get_ticks_msec()
	var t: Vector2i = sim._find_autobuild_tile("farm")
	var took := Time.get_ticks_msec() - t0
	_check(t != Vector2i(-1, -1) and sim.is_buildable_rect("farm", t) and sim.placement_block("farm", t) == "",
			"v3.2.5: с семенами самострой находит площадку для второй фермы")
	if t != Vector2i(-1, -1):
		var g2 := _rect_gap_to_cells(t, w, cells)
		_check(g2 >= gap_cfg + 1, "v3.2.5: вторая ферма отстоит от чужого поля на %d клеток (нужно ≥ %d)" % [g2, gap_cfg + 1])
		_check(sim._free_farmland(t, w, sim._zone_cell_set()) >= int(sim.cfg.get("farming", {}).get("min_farmland", 8)),
				"v3.2.5: у площадки второй фермы достаточно свободной земли")
	_check(took < 300, "v3.2.5: поиск площадки быстрый (%d мс)" % took)
	_check(sim.place_building("farm", t), "v3.2.5: вторая ферма заложена")
	# г) первая ферма — максимум свободной земли: сверка с перебором всех годных
	#    площадок в радиусе поиска (у площади могут стоять деревья — «все 49»
	#    на случайной земле не гарантировано, гарантирован максимум)
	var sim2 = _make_sim()
	sim2.res["seeds"] = 200.0
	var t1: Vector2i = sim2._find_farm_tile()
	var zset2: Dictionary = sim2._zone_cell_set()
	var w2: int = sim2.bld_w_of_type("farm")
	var cap := int(sim2.cfg.get("farming", {}).get("farm_search_radius", 24))
	var c2: Vector2i = sim2.map.spawn_tile
	var ref_best := -1
	for dy in range(-cap, cap + 1):
		for dx in range(-cap, cap + 1):
			var pt: Vector2i = c2 + Vector2i(dx, dy)
			if not sim2.is_buildable_rect("farm", pt):
				continue
			if sim2.placement_block("farm", pt) != "" or not sim2.placement_gap_ok("farm", pt):
				continue
			ref_best = maxi(ref_best, int(sim2._free_farmland(pt, w2, zset2)))
	var got := -1
	if t1 != Vector2i(-1, -1):
		got = int(sim2._free_farmland(t1, w2, zset2))
	_check(t1 != Vector2i(-1, -1) and got == ref_best and got >= int(sim2.cfg.get("farming", {}).get("min_farmland", 8)),
			"v3.2.5: первая ферма встаёт на максимум свободной земли (%d клеток, лучший вариант %d)" % [got, ref_best])
