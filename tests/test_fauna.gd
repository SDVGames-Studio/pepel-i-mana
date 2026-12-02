extends "res://tests/test_base.gd"
## Звери (v3.2.2, заказчик 02.12: «в каких-то нет лута, и они часто меняют
## один образ на другой — лиса/заяц, волк/ворона»). Стражи: кадры только своего
## вида и одной нарезки, охота на каждый вид даёт добычу, добыча без count
## не роняет игру, на карте мира бежит только тот, кто движется.

const FaunaScript := preload("res://scripts/world_fauna.gd")
const AssetsScript := preload("res://scripts/assets.gd")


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
