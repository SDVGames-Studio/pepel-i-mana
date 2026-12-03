# Раннер автотестов (структура v1.20.2): модули tests/test_*.gd идут
# в историческом порядке. Запуск: godot --headless --path . --script res://tests/run_all.gd
extends SceneTree


const BLOCKS := [
	["res://tests/test_core.gd", [
	"_test_loc",
	"_test_data",
	"_test_scripts",
	"_test_scenes",
	"_test_dungeon_gen",
	"_test_game_inventory",
	"_test_city_map",
	"_test_city_sim",
	"_test_people",
	"_test_magic",
	"_test_magic_sim",
	"_test_spell_damage",
]],
	["res://tests/test_threat.gd", [
	"_test_threat",
	"_test_forbidden_school",
	"_test_mutant_forest",
	"_test_defense",
	"_test_gathering",
]],
	["res://tests/test_nechist.gd", [
	"_test_nechist",
]],
	["res://tests/test_eras.gd", [
	"_test_m6",
	"_test_m7",
	"_test_m8",
	"_test_m9",
	"_test_m10",
]],
	["res://tests/test_life_a.gd", [
	"_test_wishlist",
	"_test_m12",
	"_test_m13",
	"_test_m14_save",
]],
	["res://tests/test_life_a2.gd", [
	"_test_m14_b",
	"_test_m14_c",
	"_test_m14_d",
]],
	["res://tests/test_life_a3.gd", [
	"_test_m14_e",
	"_test_m14_f",
]],
	["res://tests/test_life_b.gd", [
	"_test_m14_g",
	"_test_m14_h",
	"_test_m14_i",
	"_test_m14_j",
	"_test_m14_k",
	"_test_m14_l",
	"_test_fixes_v121",
	"_test_hero_work",
]],
	["res://tests/test_stage2.gd", [
	"_test_stage2_aspect1",
	"_test_stage2_aspect2",
	"_test_stage2_aspect3",
	"_test_stage2_entrance_recalc",
	"_test_stage2_aspect4",
	"_test_stage2_aspect5",
	"_test_stage2_aspect6",
]],
	["res://tests/test_v120.gd", [
		"_test_fixes_v1191",
		"_test_fixes_v120",
		"_test_fixes_v1201",
	]],
	["res://tests/test_v121.gd", [
		"_test_v121_balance",
		"_test_v121_trees",
		"_test_v121_quarry",
		"_test_v21_golem_commit",
		"_test_v121_district",
		"_test_v121_city_repair",
		"_test_v21_fps_counter",
	]],
	["res://tests/test_v1214.gd", [
		"_test_v1214_caches",
		"_test_v1215_pop_max",
	]],
	["res://tests/test_v122.gd", [
		"_test_v122_seasons",
		"_test_v122_legends",
		"_test_v122_encounters",
		"_test_v122_static_ground",
	]],
	["res://tests/test_v123.gd", [
		"_test_v123_attributes",
		"_test_v123_spar",
		"_test_v123_cemetery",
		"_test_v123_necro_night",
		"_test_v123_farm_fields",
		"_test_v123_log_haul",
	]],
	["res://tests/test_v124.gd", [
		"_test_v124_pools",
		"_test_v124_wis_call",
		"_test_v124_hero_stats",
		"_test_v124_enemy_stats",
		"_test_v124_cemetery_building",
		"_test_v124_dark_storm",
		"_test_v124_necro_stealth",
	]],
	["res://tests/test_v126.gd", [
		"_test_v126_gates",
		"_test_v126_raiders_walls",
		"_test_v126_cemetery",
		"_test_v126_fps",
	]],
	["res://tests/test_v127.gd", [
		"_test_v127_sun_arc",
		"_test_v127_sunsets",
		"_test_v127_moods",
		"_test_v127_daylight_colors",
		"_test_v127_shadow_alpha",
		"_test_v127_moon",
	]],

	["res://tests/test_fog.gd", [
	"_test_fog",
]],

	["res://tests/test_world2.gd", [
	"_test_world2_hydro",
	"_test_world2_regions",
	"_test_world2_fog_erase",
]],

	["res://tests/test_plateau.gd", [
	"_test_plateau_gen",
	"_test_plateau_combat",
	"_test_plateau_lift",
]],

	["res://tests/test_nature2.gd", [
	"_test_nature2_assets",
	"_test_nature2_water_cache",
	"_test_nature2_swamp_trees",
	"_test_nature2_rocks",
	"_test_nature2_tuning",
]],

	["res://tests/test_npc_cities.gd", [
	"_test_npc_cities_create",
	"_test_npc_cities_grow",
	"_test_npc_cities_throttle",
	"_test_npc_cities_cap",
	"_test_npc_cities_defense",
	"_test_npc_cities_siege",
	"_test_npc_cities_save",
	"_test_npc_cities_hydro",
]],

	["res://tests/test_hive.gd", [
	"_test_hive_levels",
	"_test_hive_tracks",
	"_test_hive_loot",
	"_test_hive_sim_integration",
	"_test_hive_save",
]],

	["res://tests/test_v149.gd", [
	"_test_v149_combat",
	"_test_v149_assets",
	"_test_v149_configs",
]],
	["res://tests/test_v150.gd", [
	"_test_v150_configs",
	"_test_v150_forests_ridges",
	"_test_v150_brigade",
]],
	["res://tests/test_v151.gd", [
	"_test_v151_overview",
	"_test_v151_city_found",
]],
	["res://tests/test_v153.gd", [
	"_test_v153_menu",
	"_test_v153_letters",
	"_test_v153_icons",
]],
	["res://tests/test_v154.gd", [
	"_test_v154_letters_tabs",
	"_test_v154_start_and_menu",
	"_test_v154_shadow_and_map",
]],
	["res://tests/test_v155.gd", [
	"_test_v155_soak",
	"_test_v155_rivalry",
	"_test_v155_save_migration",
]],
	["res://tests/test_v156.gd", [
	"_test_v156_pier_water",
	"_test_v156_region_resources",
	"_test_v156_bonuses_craftsman",
	"_test_v156_dragon_and_save",
]],

	["res://tests/test_v158.gd", [
	"_test_v158_crypt_pack_refs",
	"_test_v158_crypt_decor",
	"_test_v158_dragon_bones",
]],

	["res://tests/test_v159.gd", [
	"_test_v159_sawmill_not_near_fields",
	"_test_v159_vital_steal",
	"_test_v159_repair_without_builder",
	"_test_v159_refugees_to_tiny_city",
	"_test_v159_world_home_marker",
]],

	["res://tests/test_v160.gd", [
	"_test_v160_caravan_in",
	"_test_v160_caravan_out",
	"_test_v160_ally_raid",
	"_test_v160_trade_bonuses",
	"_test_v160_letters_region",
]],

	["res://tests/test_dungeon2.gd", [
	"_test_dungeon2_assets",
	"_test_dungeon2_spots",
	"_test_dungeon2_rune",
	"_test_dungeon2_config",
	"_test_dungeon2_lights_filter",
	"_test_dungeon2_fog_and_glow",
]],

	["res://tests/test_props.gd", [
	"_test_props",
]],

	["res://tests/test_races.gd", [
	"_test_races",
]],

	["res://tests/test_sfx.gd", [
	"_test_sfx",
]],

	["res://tests/test_magic_simple.gd", [
	"_test_magic_simple",
]],

	["res://tests/test_composer.gd", [
	"_test_composer_sheets",
	"_test_composer_save",
]],
	["res://tests/test_v189.gd", [
		"_test_diary_thoughts",
		"_test_bio",
		"_test_bio_facets",
		"_test_diary_matrix",
		"_test_goal_done",
		"_test_secrets",
		"_test_leaving",
]],
	["res://tests/test_v220.gd", [
		"_test_tracks",
		"_test_tracks_sampler",
		"_test_seeker_and_hive_waves",
		"_test_altar_and_spirit",
		"_test_camps_and_spies",
		"_test_hunt_squad",
		"_test_save_v22",
]],
	["res://tests/test_v210.gd", [
		"_test_defence_rush",
		"_test_tavern_request",
		"_test_champion",
		"_test_save_v21",
]],
	["res://tests/test_v200.gd", [
		"_test_loot_icons",
		"_test_trees_b",
		"_test_fauna_b",
		"_test_mill_variants",
		"_test_items_integrity",
		"_test_music_mute",
]],
	["res://tests/test_v250.gd", [
		"_test_animal_sizes",
		"_test_wolf_pack_and_shy",
		"_test_spirit_calm",
		"_test_lights_window",
]],
	["res://tests/test_v270.gd", [
		"_test_difficulty",
]],
	["res://tests/test_v280.gd", [
		"_test_catalog",
		"_test_world_gen",
		"_test_bake",
]],
	["res://tests/test_v290.gd", [
		"_test_strips",
		"_test_frames",
]],
	["res://tests/test_v300.gd", [
		"_test_no_build_on_trees_and_zones",
		"_test_scales",
]],
	["res://tests/test_v304.gd", [
		"_test_manifest_wiring",
		"_test_track_for",
	]],
	["res://tests/test_fauna.gd", [
		"_test_fauna_looks",
		"_test_fauna_loot",
		"_test_loot_visible",
	]],
	["res://tests/test_calls.gd", [
		"_test_game_calls",
		"_test_watchdog",
	]],
	["res://tests/test_letters.gd", [
		"_test_letters",
	]],
	["res://tests/test_combat_city.gd", [
		"_test_hero_city_hit",
	]],
	["res://tests/test_farms.gd", [
		"_test_farm_place",
	]],
	["res://tests/test_stone_piles.gd", [
		"_test_stone_piles",
	]],
]


func _initialize() -> void:
	OS.set_environment("PEPEL_TEST_MAPS", "1")   # v1.43: малые карты в CI
	# v3.2.5: сейв автотестов — отдельный файл (иначе набор стирает сейв игрока)
	OS.set_environment("PEPEL_TEST_SAVE", "user://saves/_autotest_save.json")
	var total := 0
	var oks := 0
	var mods := {}
	for b in BLOCKS:
		if not mods.has(b[0]):
			var script: Script = load(b[0])
			if script == null or not script.can_instantiate():
				print("FAIL: модуль не загрузился: " + b[0])
				quit(1)
				return
			mods[b[0]] = script.new()
			mods[b[0]].tree = self
		for fname in b[1]:
			mods[b[0]].call(fname)
		total += int(mods[b[0]]._fails)
		oks += int(mods[b[0]]._oks)
	# страховка от «мгновенного зелёного»: ни одной проверки — это провал
	if oks < 100:
		print("FAIL: проверок слишком мало (%d) — раннер упал раньше тестов" % oks)
		quit(1)
		return
	if total == 0:
		print("OK: все тесты пройдены")
		quit(0)
	else:
		print("FAIL: упавших проверок: %d" % total)
		quit(1)
