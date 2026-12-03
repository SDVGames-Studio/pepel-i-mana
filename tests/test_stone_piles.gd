extends "res://tests/test_base.gd"
## Кучки камня (v3.2.5, заказчик 02.12: «при добыче камня так же появлялись кучки,
## наверное 25 камня, и один квадрат скалы ломается; если её полностью сровнять,
## то наверх серого пола можно оставить шахту»). До этого удар кирки лил камень
## в общий пул молча (+2 за удар): на экране не появлялось ничего. Шахта на серой
## породе есть с v1.21 — здесь проверено, что она реально ставится у раскола.


func _clear_meadow(sim: Object) -> Vector2i:
	var m = sim.map
	for dy in range(3, m.h - 5):
		for dx in range(3, m.w - 5):
			var t: Vector2i = Vector2i(dx, dy)
			if t.distance_to(m.spawn_tile) < 12.0:
				continue
			var ok := true
			for dy2 in range(-2, 4):
				for dx2 in range(-2, 4):
					var ct: Vector2i = t + Vector2i(dx2, dy2)
					if int(m.grid[ct.y][ct.x]) != m.TILE_GRASS or not m.is_walkable(ct) \
							or not sim.building_at(ct).is_empty():
						ok = false
			if ok:
				return t
	return Vector2i(-1, -1)


func _make_rock(sim: Object, t: Vector2i) -> void:
	var m = sim.map
	m.grid[t.y][t.x] = m.TILE_ROCK
	m.rock_hp[t] = sim._rock_max_hp(t)
	m.refresh_tile_solid(t)


func _test_stone_piles() -> void:
	print("[v3.2.5: кучки камня]")
	var sim = _make_sim()
	var hw: Dictionary = sim.cfg.get("hero_work", {})
	var n_pile := int(hw.get("pile_stone", 0))
	_check(n_pile == 25, "v3.2.5: расколотый квадрат скалы — кучка из 25 камня (в конфиге %d)" % n_pile)
	_check(not hw.has("stone_per_hit"), "v3.2.5: камня «за удар» больше нет")
	var t: Vector2i = _clear_meadow(sim)
	_check(t != Vector2i(-1, -1), "нашли чистый луг под скалу")
	if t == Vector2i(-1, -1):
		return
	var m = sim.map
	((sim.cfg as Dictionary)["mountain"] as Dictionary)["ore_reveal"] = 0.0   # исход «камень»
	var rock: Vector2i = t
	var stand: Vector2i = t + Vector2i(1, 0)
	_make_rock(sim, rock)
	var px: Vector2 = m.tile_center_px(stand)
	var stone0 := float(sim.res["stone"])
	var hits := int(hw.get("mine_hits", 4))
	var res := ""
	for i in hits - 1:
		res = sim.hero_mine(px)
	_check(res == "hit", "первые удары только колют скалу (%s)" % res)
	_check(float(sim.res["stone"]) == stone0, "v3.2.5: за удар камень в пул не капает")
	_check((m.stone_piles as Dictionary).is_empty(), "v3.2.5: пока квадрат не расколот — кучки нет")
	res = sim.hero_mine(px)
	_check(res == "stone", "последний удар раскалывает квадрат (%s)" % res)
	_check(int(m.grid[rock.y][rock.x]) == m.TILE_DEADROCK, "на месте квадрата — серая пустая порода")
	_check(float(sim.res["stone"]) == stone0, "v3.2.5: камень лежит в кучке, а не в пуле")
	var piles: Array = (m.stone_piles as Dictionary).keys()
	_check(piles.size() == 1, "v3.2.5: на земле одна кучка (%d)" % piles.size())
	if piles.size() != 1:
		return
	var pt: Vector2i = piles[0]
	var off: Vector2i = (pt - rock).abs()
	_check(int(float((m.stone_piles[pt] as Dictionary).get("stone", 0.0))) == n_pile, "в кучке ровно 25 камня")
	_check(maxi(absi(off.x), absi(off.y)) == 1, "кучка лежит в соседней клетке от скалы")
	_check(pt != stand, "кучка не под героем — её видно")
	_check(m.is_walkable(pt), "кучка на проходимой клетке — герой по ней пройдёт")
	_check(not sim.is_buildable_tile(pt), "v3.2.5: на кучке не строят")
	# заказчик 03.12: «камень, как и дрова, персонаж не подбирает» — кучку уносит
	# прохожий со свободными руками, как бревно у лесопилки (v1.23)
	_check(not sim.has_method("hero_collect_piles"), "v3.2.5: герой кучку камня не подбирает (как бревно)")
	_check(float(sim.res["stone"]) == stone0, "пока кучку не унесли — камень лежит на земле")
	var passer: Dictionary = {}
	for r in sim.residents:
		if String(r["prof"]) not in ["elder", "guard"]:
			passer = r
			break
	_check(not passer.is_empty() and not sim._try_haul_stone(passer, 0.1),
			"прохожий вдали от кучки за ней не идёт")
	if not passer.is_empty():
		_teleport(sim, passer, pt)
		passer["state"] = "idle"
		passer["stone_haul_cd"] = 0.0
		_check(bool(sim._try_haul_stone(passer, 0.1)) and not (m.stone_piles as Dictionary).has(pt)
				and float(passer.get("carry", 0.0)) == float(n_pile),
				"v3.2.5: прохожий, стоя на кучке, поднял её целиком")
		_teleport(sim, passer, m.spawn_tile)   # донёс — у самого центра города
		for i in 800:
			if not bool(sim._stone_haul_work(passer, 0.2)) and float(passer.get("carry", 0.0)) <= 0.0:
				break
	_check(float(sim.res["stone"]) == stone0 + float(n_pile),
			"v3.2.5: прохожий донёс кучку до закромов — 25 камня в общем пуле")
	_check(not (m.stone_piles as Dictionary).has(pt), "унесённая кучка исчезает с земли")
	# шахта (с v1.21): на расколотом квадрате и рядом с ним ставится — заказчик предлагал именно это
	var mine_ok := false
	for dy in range(-2, 3):
		for dx in range(-2, 3):
			var mt: Vector2i = rock + Vector2i(dx, dy)
			if sim.is_buildable_rect("mine", mt) and sim.placement_block("mine", mt) == "":
				mine_ok = true
	_check(mine_ok, "v3.2.5: у расколотого квадрата ставится шахта")
	# второй квадрат: письмо «кучка и шахта» — только за первый раскол; кучка складывается сверху
	var rock2: Vector2i = t + Vector2i(2, 2)
	var stand2: Vector2i = t + Vector2i(1, 2)
	var stack_tile: Vector2i = t + Vector2i(2, 3)
	_make_rock(sim, rock2)
	(m.stone_piles as Dictionary)[stack_tile] = {"stone": 25.0}
	for i in hits:
		res = sim.hero_mine(m.tile_center_px(stand2))
	_check(res == "stone", "второй квадрат расколот (%s)" % res)
	_check((m.stone_piles as Dictionary).size() == 1 and (m.stone_piles as Dictionary).has(stack_tile),
			"v3.2.5: рядом лежала кучка — новый камень свалился сверху")
	_check(int(float((m.stone_piles[stack_tile] as Dictionary).get("stone", 0.0))) == n_pile * 2,
			"в кучке теперь 50 камня")
	var hero_evs: Array = []
	for ev in sim.events:
		if bool(ev.get("hero", false)) and String(ev.get("type", "")) in ["rock_gone", "ore_revealed"]:
			hero_evs.append(ev)
	_check(hero_evs.size() == 2 and bool(hero_evs[0].get("first", false))
			and not bool(hero_evs[1].get("first", false)),
			"v3.2.5: письмо «кучка и шахта» — только за первый раскол")
	_check(bool(sim.mine_hint_done), "флаг «письмо было» установлен")
	(m.stone_piles as Dictionary).erase(stack_tile)
	# глухие соседи: кучка падает под героя (иначе её некуда положить)
	var rock3: Vector2i = t + Vector2i(-2, 2)
	var stand3: Vector2i = t + Vector2i(-1, 2)
	_make_rock(sim, rock3)
	for dy in range(-1, 2):
		for dx in range(-1, 2):
			var nt: Vector2i = rock3 + Vector2i(dx, dy)
			if nt == stand3 or nt == rock3:
				continue
			m.grid[nt.y][nt.x] = m.TILE_DEADROCK
			m.rock_hp.erase(nt)
			m.refresh_tile_solid(nt)
	for i in hits:
		res = sim.hero_mine(m.tile_center_px(stand3))
	_check(res == "stone", "третий квадрат расколот (%s)" % res)
	_check((m.stone_piles as Dictionary).size() == 1 and (m.stone_piles as Dictionary).has(stand3),
			"v3.2.5: кругом глухая порода — кучка падает под героя")
	(m.stone_piles as Dictionary).erase(stand3)
	# носильщик: герой не забрал кучку — её уносят в закрома (одна ходка)
	(m.stone_piles as Dictionary)[pt] = {"stone": 10.0}
	var porter: Dictionary = {}
	for r in sim.residents:
		if String(r["prof"]) not in ["elder", "guard"]:
			porter = r
			break
	_check(not porter.is_empty(), "есть житель для роли носильщика")
	var stone1 := float(sim.res["stone"])
	var delivered := false
	if not porter.is_empty():
		porter["prof"] = "porter"
		porter["bld"] = null
		porter["site"] = null
		porter["state"] = "idle"
		porter["fatigue"] = 0.0
		porter["carry"] = 0.0
		_teleport(sim, porter, stand)
		for i in 1500:
			sim.tick(0.2)
			if not (m.stone_piles as Dictionary).has(pt) and float(sim.res["stone"]) >= stone1 + 5.0:
				delivered = true
				break
	_check(delivered and not (m.stone_piles as Dictionary).has(pt),
			"v3.2.5: носильщик унёс кучку с земли и принёс камень в закрома")
	# сейв: кучка и флаг письма переживают сохранение; сейв автотестов — не сейв игрока
	var SG: Script = load("res://scripts/save_game.gd")
	_check(String(SG.save_path()) != String(SG.SAVE_PATH),
			"v3.2.5: автотесты пишут сейв в отдельный файл, а не в сейв игрока (%s)" % String(SG.save_path()))
	var g1 := _make_game()
	g1.city_sim.map.stone_piles[Vector2i(3, 3)] = {"stone": 25.0}
	g1.city_sim.mine_hint_done = true
	_check(String(SG.save_game(g1, g1.city_sim.map.spawn_tile, -1, -1)) == "", "сейв с кучкой записан")
	var g2 := FakeGame.new()
	g2.skills = load("res://scripts/skills.gd").new()
	g2.skills.setup(_read_json("res://data/skills.json"))
	_check(String(SG.load_game(g2)) == "", "сейв с кучкой загружен")
	_check(g2.city_sim != null and g2.city_sim.map.stone_piles.has(Vector2i(3, 3))
			and bool(g2.city_sim.mine_hint_done), "v3.2.5: кучка камня и флаг письма переживают сейв")
	SG.clear_save()
	# вид и слова: кучка рисуется, надпись и письмо — в локализации
	for src in [["res://scripts/city_view_nature.gd", ["\"stone_pile\"", "func _draw_stone_pile"]],
			["res://scripts/city_sim_zones.gd", ["func _try_haul_stone", "func _stone_haul_work"]],
			["res://scripts/city_events.gd", ["_rock_broken_fx(ev)", "city.hover_stone_pile"]],
			["res://scripts/save_game_write.gd", ["\"stone_piles\"", "mine_hint_done"]],
			["res://scripts/save_game.gd", ["stone_piles", "mine_hint_done"]]]:
		var body := str((load(src[0]) as Script).source_code)
		for needle in src[1]:
			_check(body.find(String(needle)) >= 0, "v3.2.5: %s содержит %s" % [src[0].get_file(), needle])
	_check(str((load("res://scripts/city_base.gd") as Script).source_code).find("hero_collect_piles") < 0,
			"v3.2.5: город не подбирает кучку за героя")
	var loc: Variant = tree.root.get_node_or_null("Loc")
	if loc != null and (loc._strings as Dictionary).is_empty():
		loc.load_locale(String(loc.LOCALE))
	for k in ["city.pile_dropped", "city.pile_in_pool", "city.hover_stone_pile", "city.rock_leveled_letter"]:
		_check(not String(Loc.t(k)).is_empty() and String(Loc.t(k)) != k, "v3.2.5: локализация %s" % k)
	_check(bool((load("res://scripts/notice_feed.gd") as Script).get_script_constant_map()["LETTER_KINDS"].has("rock_leveled")),
			"v3.2.5: «кучка и шахта» — письмо (тип зарегистрирован в панели)")
