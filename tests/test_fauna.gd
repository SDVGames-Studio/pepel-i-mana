extends "res://tests/test_base.gd"
## Звери (v3.2.2, заказчик 02.12: «в каких-то нет лута, и они часто меняют
## один образ на другой — лиса/заяц, волк/ворона»). Стражи: кадры только своего
## вида и одной нарезки, охота на каждый вид даёт добычу, добыча без count
## не роняет игру, на карте мира бежит только тот, кто движется.
## v3.2.3 (заказчик 02.12: «убил зайца и ничего не дали»): добыча ВИДНА —
## надпись у места добычи в городе, раздел «Добыча» в рюкзаке, письмо о сдаче
## в пул (тосты в городе молчат с v2.6.4).

const FaunaScript := preload("res://scripts/world_fauna.gd")
const AssetsScript := preload("res://scripts/assets.gd")
const LootText := preload("res://scripts/loot_text.gd")
const LootPopup := preload("res://scripts/loot_popup.gd")
const NoticeFeed := preload("res://scripts/notice_feed.gd")


func _test_fauna_looks() -> void:
	print("[v3.2.2: звери — облик]")
	var f: Dictionary = _read_json("res://data/fauna.json")
	var foreign: Array = []     # вид: кадры чужого зверя
	var mixed: Array = []       # вид: смешаны основная и вторая нарезка
	var missing: Array = []     # кадр-файла нет
	var short: Array = []       # меньше 2 кадров стойки или 2 кадров бега
	for s in (f["species"] as Array):
		var id := String(s["id"])
		var art: Dictionary = s.get("art", {})
		var frames: Array = art.get("frames", [])
		var has_base := false
		var has_b := false
		for ref in frames:
			var r := String(ref)
			var core := r.trim_prefix("e:an_")            # «wolf_3» или «wolf_b_3»
			var is_b := core.begins_with(id + "_b_")
			var is_base := core.begins_with(id + "_") and not is_b
			var num := core.rsplit("_", true, 1)[1]
			if not (is_b or is_base) or not num.is_valid_int():
				foreign.append("%s→%s" % [id, r])
			has_b = has_b or is_b
			has_base = has_base or is_base
			if AssetsScript.sprite(r) == null:
				missing.append(r)
		if has_b and has_base:
			mixed.append(id)
		var idle_n := int(art.get("idle_n", 2))
		if idle_n < 2 or frames.size() - idle_n < 2:
			short.append("%s (%d кадров, стойка %d)" % [id, frames.size(), idle_n])
	_check(not (f["species"] as Array).is_empty() and foreign.is_empty(),
			"v3.2.2: у каждого вида только свои кадры%s" % (
				"" if foreign.is_empty() else " — чужие: " + ", ".join(foreign)))
	_check(mixed.is_empty(), "v3.2.2: основная и вторая нарезка не смешаны в одном виде%s" % (
		"" if mixed.is_empty() else " — смешаны: " + ", ".join(mixed)))
	_check(missing.is_empty(), "v3.2.2: все кадры зверей существуют на диске%s" % (
		"" if missing.is_empty() else " — нет: " + ", ".join(missing)))
	_check(short.is_empty(), "v3.2.2: у каждого вида есть стойка и бег (по 2 кадра)%s" % (
		"" if short.is_empty() else " — мало: " + ", ".join(short)))
	# вид, на который жаловался заказчик: заяц — заяц, лиса — лиса, птица — птица, волк — волк
	var first := {}
	for s2 in (f["species"] as Array):
		var fr: Array = ((s2.get("art", {}) as Dictionary).get("frames", []) as Array)
		first[String(s2["id"])] = String(fr[0]) if fr.size() > 0 else ""
	for id2 in ["hare", "fox", "bird", "wolf"]:
		_check(String(first.get(id2, "")) == "e:an_%s_1" % id2,
				"v3.2.2: %s открывается своим кадром (%s)" % [id2, String(first.get(id2, ""))])


func _test_fauna_loot() -> void:
	print("[v3.2.2: звери — добыча]")
	# а) добыча без падения: count может отсутствовать или быть одним числом
	#    (у медведя и лося его не было — охота на них падала ошибкой)
	var rng := RandomNumberGenerator.new()
	rng.seed = 3
	var no_count: Array = FaunaScript.roll_drops([{"id": "meat"}, {"id": "hide"}, {"id": "meat"}], rng)
	_check(no_count.size() == 3 and int(no_count[0]["count"]) == 1 and String(no_count[1]["id"]) == "hide",
			"v3.2.2: добыча без count — по одному, без ошибки")
	var single: Array = FaunaScript.roll_drops([{"id": "meat", "count": 3}], rng)
	_check(single.size() == 1 and int(single[0]["count"]) == 3, "v3.2.2: count одним числом")
	var in_range := true
	for i in 40:
		for d: Dictionary in FaunaScript.roll_drops([{"id": "meat", "count": [0, 2]}], rng):
			if int(d["count"]) < 1 or int(d["count"]) > 2:
				in_range = false
	_check(in_range, "v3.2.2: count [0, 2] — 0 не выдаётся, больше 2 не выпадает")
	# б) охота (E) на каждый вид карты мира: добыча есть, зверь исчез, без ошибки
	var f: Dictionary = _read_json("res://data/fauna.json")
	var wmap = load("res://scripts/world_map.gd").new()
	wmap.generate(11, _read_json("res://data/world.json"))
	var wf = FaunaScript.new()
	wf.setup(wmap, f, 7)
	var no_loot: Array = []
	var stayed: Array = []
	for s in (f["species"] as Array):
		var id := String(s["id"])
		var got := 0
		var tries := 0
		for i in 16:
			wf.fauna.clear()
			wf.fauna.append({"id": 1, "kind": id, "px": Vector2(10, 0), "tx": Vector2.ZERO, "wait": 1.0})
			var r: Dictionary = wf.interact(Vector2.ZERO)
			tries += 1
			if String(r.get("kind", "")) != id or (r.get("drops", []) as Array).is_empty():
				continue
			got += 1
			if not wf.fauna.is_empty():
				stayed.append(id)
		if got < tries:
			no_loot.append("%s (%d из %d)" % [id, got, tries])
	_check(not (f["species"] as Array).is_empty() and no_loot.is_empty(),
			"v3.2.2: охота на каждый из %d видов даёт добычу%s" % [
				(f["species"] as Array).size(),
				"" if no_loot.is_empty() else " — без добычи: " + ", ".join(no_loot)])
	_check(stayed.is_empty(), "v3.2.2: добытый зверь исчезает из мира%s" % (
		"" if stayed.is_empty() else " — остался: " + ", ".join(stayed)))
	# в) карта мира: бежит только тот, кто сдвинулся; спрайт повёрнут по ходу
	var hero_px: Vector2 = wmap.tile_center_px(wmap.city_tile)
	wf.fauna.clear()
	wf.fauna.append({"id": 51, "kind": "deer", "px": hero_px + Vector2(20, 0), "tx": Vector2.ZERO, "wait": 2.0})
	wf.fauna.append({"id": 52, "kind": "deer", "px": hero_px + Vector2(-20, 0), "tx": Vector2.ZERO, "wait": 2.0})
	wf.fauna.append({"id": 53, "kind": "boar", "px": hero_px + Vector2(420, 0), "tx": Vector2.ZERO, "wait": 9.0})
	wf.fauna.append({"id": 54, "kind": "fish", "px": hero_px + Vector2(0, 24), "tx": Vector2.ZERO, "wait": 9.0})
	wf.update(0.2, hero_px)
	var by_id := {}
	for a in wf.fauna:
		by_id[int(a["id"])] = a
	_check(bool(by_id[51].get("moving", false)), "v3.2.2: олень в радиусе страха бежит (moving)")
	_check(bool(by_id[51].get("flip", true)) == false, "v3.2.2: убегает вправо — спрайт не отражён")
	_check(bool(by_id[52].get("flip", false)), "v3.2.2: убегает влево — спрайт отражён")
	_check(not bool(by_id[53].get("moving", true)),
			"v3.2.2: зверь далеко от героя ждёт — стоит, а не бежит на месте")
	_check(not bool(by_id[54].get("moving", true)), "v3.2.2: рыба стоит на месте")
	# г) город: удар героя снимает зверя, добыча — по общему правилу (и медведя тоже)
	var sim: Object = _make_sim()
	var p: Vector2 = sim.map.tile_center_px(sim.map.spawn_tile)
	var city_bad: Array = []
	var city_kinds := ["deer", "boar", "bird", "hare", "fox", "wolf", "bear", "elk"]
	for kind in city_kinds:
		sim.animals.clear()
		sim.animals.append({"id": 9001, "kind": kind, "pos": p + Vector2(12, 0),
				"target": Vector2i(-1, -1), "path": PackedVector2Array(), "idle": 0.0})
		var kill: Dictionary = sim.hero_hit_animal(p, Vector2.RIGHT, 40.0, 90.0)
		if String(kill.get("kind", "")) != String(kind) or (kill.get("drops", []) as Array).is_empty() \
				or not sim.animals.is_empty():
			city_bad.append(kind)
	_check(city_bad.is_empty(), "v3.2.2: в городе удар по зверю даёт добычу и снимает зверя%s" % (
		"" if city_bad.is_empty() else " — не сработало: " + ", ".join(city_bad)))


## Сцена города БЕЗ _ready (не в дереве): методы охоты и сдачи добычи работают
## на подставной симуляции — без потоков-стражей и лишнего глобального состояния.
func _city_offscreen() -> Variant:
	var city: Variant = (load("res://scenes/city.tscn") as PackedScene).instantiate()
	city.sim = _make_sim()
	city.hud = load(String(city.HUD_SCRIPT)).new()   # toast() молчит — как в игре
	return city


## Все тексты Label под узлом — одной строкой (чтобы прочитать письмо).
func _labels_text(node: Node) -> String:
	var out: Array = []
	var stack: Array = [node]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		if n is Label:
			out.append(String((n as Label).text))
		stack.append_array(n.get_children())
	return " | ".join(out)


func _test_loot_visible() -> void:
	print("[v3.2.3: добыча видна]")
	# в тестовом раннере автозагрузка Loc ещё не загрузила строки — сравнивать
	# будем с настоящими словами («Еда»), а не с ключами
	var loc: Variant = tree.root.get_node_or_null("Loc")
	if loc != null and (loc._strings as Dictionary).is_empty():
		loc.load_locale(String(loc.LOCALE))
	# а) тексты добычи
	var food := Loc.t("res.food")
	var food_ids := ["meat", "fish_raw"]
	_check(food != "res.food", "v3.2.3: локализация в тесте загружена («%s»)" % food)
	_check(LootText.gain_text([{"id": "meat", "count": 1}], food_ids, "res.food") == "+1 " + food,
			"v3.2.3: заяц → надпись «+1 %s»" % food)
	_check(LootText.gain_text([{"id": "meat", "count": 2}, {"id": "hide", "count": 1}], food_ids, "res.food")
			== "+2 %s   +1 %s" % [food, Loc.t("item.hide")], "v3.2.3: олень → «+2 еда, +1 шкура»")
	_check(LootText.name_of("meat") == Loc.t("item.meat") and LootText.goes_to_pool("meat")
			and not LootText.goes_to_pool("hide"), "v3.2.3: мясо уйдёт в пул города, шкура — нет")
	var line_meat := LootText.line({"id": "meat", "count": 2})
	_check(line_meat.begins_with("%s ×2" % Loc.t("item.meat")) and line_meat.ends_with(Loc.t("eq.to_pool")),
			"v3.2.3: строка рюкзака — %s" % line_meat)
	# б) город: удар по зайцу — еда города +1 и надпись на месте зверя
	var city: Variant = _city_offscreen()
	var sim: Object = city.sim
	var p: Vector2 = sim.map.tile_center_px(sim.map.spawn_tile)
	sim.animals.append({"id": 9101, "kind": "hare", "pos": p + Vector2(12, 0),
			"target": Vector2i(-1, -1), "path": PackedVector2Array(), "idle": 0.0})
	var food_before := float(sim.res.get("food", 0.0))
	var kill: Dictionary = sim.hero_hit_animal(p, Vector2.RIGHT, 40.0, 90.0)
	_check(kill.has("pos") and (kill["pos"] as Vector2).distance_to(p + Vector2(12, 0)) < 0.01,
			"v3.2.3: удар по зверю возвращает место зверя")
	city._on_animal_killed(kill)
	var popped := ""
	for ch in city.get_children():
		if ch.get_script() == LootPopup:
			popped = String(ch.get("text"))
	_check(absf(float(sim.res.get("food", 0.0)) - food_before - 1.0) < 1e-6,
			"v3.2.3: заяц в городе — еда города +1 (было %.0f, стало %.0f)" % [
					food_before, float(sim.res.get("food", 0.0))])
	_check(popped == "+1 " + food, "v3.2.3: на месте зверя — надпись «+1 %s» (%s)" % [food, popped])
	# в) рюкзак (клавиша I): добыча показана отдельным разделом
	var saved_inv: Array = Game.inventory.duplicate()
	Game.inventory.clear()
	Game.add_item("meat", 2)
	Game.add_item("hide", 1)
	var line_hide := LootText.line({"id": "hide", "count": 1})
	var panel: Variant = load("res://scripts/equipment_panel.gd").new()
	tree.root.add_child(panel)
	panel._ready()   # дерево в раннере ещё не «готово» — _ready вызываем сами
	panel.toggle()
	var texts: Array = []
	for ch in panel._content.get_children():
		if ch is Label:
			texts.append(String(ch.text))
	tree.root.remove_child(panel)
	panel.free()
	_check(texts.has(Loc.t("eq.goods")), "v3.2.3: в рюкзаке есть раздел «%s»" % Loc.t("eq.goods"))
	_check(texts.has(line_meat) and texts.has(line_hide), "v3.2.3: рюкзак перечисляет мясо и шкуру")
	# г) сдача добычи в пул города — письмо в правую панель
	var feed: Variant = NoticeFeed.new()
	tree.root.add_child(feed)
	feed._ready()   # как у панели выше: _ready вручную
	city._notices = feed
	city._deposit_loot()
	var letter := _labels_text(feed._box)
	tree.root.remove_child(feed)
	feed.free()
	_check(letter.contains("%s ×2" % food) and bool(NoticeFeed.is_letter("loot_deposit")),
			"v3.2.3: сдача добычи приходит письмом — %s" % letter)
	_check(not String(Loc.t("letter.loot")).is_empty() and String(NoticeFeed.group_of("loot_deposit")) == "loot",
			"v3.2.3: у письма о добыче есть заголовок")
	_check(Game.inventory.size() == 1 and String(Game.inventory[0]["id"]) == "hide",
			"v3.2.3: мясо ушло в пул, шкура осталась в рюкзаке")
	city.hud.free()
	city.free()
	Game.inventory = saved_inv
