extends "res://tests/test_base.gd"
## Удар героя в городе (v3.2.5, заказчик 02.12: «персонаж не может уничтожать
## мутантов, по ним урон не проходит»). С v2.5 (25.11) клик ЛКМ в городе звал
## try_attack() ради замаха (он ставил перезарядку), а следом city_attack() — тот
## видел свежую перезарядку и выходил: урона не было ни ближнему бою, ни луку.
## Проверено настоящим кликом в окне (_scratch/animals/e2e_hero_hit.gd):
## старый код — 50 → 50, новый — 50 → 47 и дугой, и выстрелом.

const HeroScript := preload("res://scripts/hero.gd")


func _mutant(sim: Object, pos: Vector2) -> Dictionary:
	var def := {}
	for d: Dictionary in _read_json("res://data/enemies.json"):
		if String(d["id"]) == "mutant":
			def = d
	var hp := 50
	var r := {"id": 900000 + (sim.raiders as Array).size(), "type": "mutant", "p": def,
			"hp": hp, "max_hp": hp, "pos": pos, "target": Vector2i(-1, -1),
			"path": PackedVector2Array(), "atk_cd": 0.0, "mode": "hold"}
	(sim.raiders as Array).append(r)
	return r


func _test_hero_city_hit() -> void:
	print("[v3.2.5: удар героя в городе]")
	# а) страж по исходнику: город бьёт через ОДИН вход
	var ci: String = (load("res://scripts/city_input.gd") as Script).source_code.replace("\r\n", "\n")
	var hs: String = (HeroScript as Script).source_code.replace("\r\n", "\n")
	_check(ci.find("hero.try_attack(sim)") >= 0,
			"v3.2.5: клик в городе зовёт try_attack(sim) — замах и урон одним вызовом")
	_check(ci.find("city_attack(") < 0 and hs.find("func city_attack(") < 0,
			"v3.2.5: city_attack убран (видел свежую перезарядку и уходил без урона)")
	var a := hs.find("func try_attack(sim = null) -> void:")
	var b := hs.find("\n\n", a + 1)   # тело функции — до первой пустой строки
	var body := hs.substr(a, b - a) if a >= 0 and b > a else ""
	_check(body.find("_strike_city.bind(sim") >= 0 and body.find("sim.hero_shoot(") >= 0,
			"v3.2.5: try_attack(sim) ранит и дугой, и выстрелом")
	# б) поведением: сама дуга и выстрел в симуляции (то, что зовёт замах)
	var sim = _make_sim()
	var origin: Vector2 = (sim.map as Object).tile_center_px(Vector2i(40, 30))
	var front := _mutant(sim, origin + Vector2(24, 0))
	var back := _mutant(sim, origin + Vector2(-60, 0))
	var hits: int = int(sim.hero_slash(origin, Vector2.RIGHT, 60.0, 90.0, 3))
	_check(hits == 1 and int(front["hp"]) == 47 and int(back["hp"]) == 50,
			"v3.2.5: дуга героя ранит мутанта спереди (50 → %d), сзади — мимо" % int(front["hp"]))
	var shot: int = int(sim.hero_shoot(origin, Vector2.RIGHT, 200.0, 2))
	_check(shot == 1 and int(front["hp"]) == 45 and int(back["hp"]) == 50,
			"v3.2.5: выстрел героя ранит ближайшего в конусе (%d → %d)" % [47, int(front["hp"])])
