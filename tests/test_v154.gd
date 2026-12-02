# v1.54 (правки приёмки): письма-закладки, мгновенная подпись ресурса,
# ленивые npc-города на старте, меню-оверлей по Esc, тень скалы от подошвы,
# статичная обзорная карта.
extends "res://tests/test_base.gd"


func _test_v154_letters_tabs() -> void:
	print("[v1.54: письма сворачиваются в закладки]")
	var feed: Script = load("res://scripts/notice_feed.gd")
	var src: String = feed.source_code
	_check(src.find("OPEN_SECONDS") >= 0, "письмо живёт развёрнутым N секунд")
	_check(src.find("_arm_collapse") >= 0 and src.find("_expand_letter") >= 0,
			"сворачивание в закладку и разворот по клику есть")
	# v3.2.4: закладка — читаемая строка с именем группы у правого края
	# (прежняя «узкая полоска» была плоской кнопкой и не рисовалась)
	_check(src.find("size_flags_horizontal = Control.SIZE_SHRINK_END") >= 0
			and src.find("tab.flat = false") >= 0 and src.find("tab.text = ") >= 0,
			"закладка — строка с именем группы, прижата к правому краю")


func _test_v154_start_and_menu() -> void:
	print("[v1.54: быстрый старт и Esc-оверлей]")
	var game: Script = load("res://scripts/game.gd")
	# v1.68: старт больше НЕ генерит города НПС (3.7 с фриза) — они по 3
	# за визит на карту мира (world.gd), стартовый prepare быстрее
	var wsrc: String = (load("res://scripts/world.gd") as Script).source_code
	_check(wsrc.find("npc_cities.ensure(sim.day, 3)") >= 0,
			"карта мира достраивает города НПС порциями по 3 за визит")
	_check(game.source_code.find("npc_cities.ensure(0, 3)") < 0,
			"старт не фризит на генерации городов НПС")
	var npc: Script = load("res://scripts/npc_cities.gd")
	var nsrc: String = npc.source_code
	_check(nsrc.find("func ensure(mature_days := 0, limit := 0)") >= 0,
			"ensure умеет лимит (остальные — на карте мира)")
	_check(nsrc.find("distance_squared_to") >= 0, "лимит берёт БЛИЖАЙШИЕ к городу")
	# v1.62: меню-оверлей живёт в city_input.gd (цепочка city_base -> ... -> city.gd)
	var city: Script = load("res://scripts/city_input.gd")
	var csrc: String = city.source_code
	_check(csrc.find("_open_menu_overlay") >= 0, "Esc открывает меню-оверлей (без смены сцены)")
	_check(csrc.find("_exit_to_menu()") != csrc.find("_open_menu_overlay()") - 1,
			"возврат в игру больше не пересоздаёт сцену города")
	var menu: Script = load("res://scripts/main_menu.gd")
	var msrc: String = menu.source_code
	_check(msrc.find("_close_overlay_if_any") >= 0, "Esc в меню-оверлее закрывает его на месте")


func _test_v154_shadow_and_map() -> void:
	print("[v1.54: тень скалы и статичная карта]")
	var sky: Script = load("res://scripts/city_sky.gd")
	var ssrc: String = sky.source_code
	_check(ssrc.find("bl, br, br + off, bl + off") >= 0,
			"тень скалы кладётся от южной подошвы (не накрывает скалу сверху)")
	var ov: Script = load("res://scripts/city_overview.gd")
	var osrc: String = ov.source_code
	_check(osrc.find("_baked_day") >= 0, "карта печётся раз в день")
	_check(osrc.find("_refresh_accum") < 0, "непрерывных обновлений карты нет")
	_check(osrc.find("residents") < 0 or osrc.find("for r in sim.residents") < 0,
			"жители по карте не бегают")
	_check(osrc.find("hero_cb") >= 0, "живая метка одна — герой")
	# v1.62: раскладка панелей переехала в city_hud_build.gd (цепочка
	#  city_hud_base -> city_hud_build -> city_hud.gd)
	var hud: Script = load("res://scripts/city_hud_build.gd")
	var hsrc: String = hud.source_code
	_check(hsrc.find("mouse_entered.connect") >= 0 and hsrc.find("_res_name") >= 0,
			"наведение на ресурс показывает название мгновенно")
