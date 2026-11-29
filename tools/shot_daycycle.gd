extends SceneTree
## Снимок дня/ночи в 5 фазах + печать состояния света (диагностика).
## Запуск ОКОННО: godot --path . --script res://tools/shot_daycycle.gd

var _frames := 0
var _city: Node = null
var _phase := 0
const TIMES := [0.20, 0.35, 0.62, 0.80, 0.96]
const NAMES := ["utro", "polden", "vecher", "zakat", "noch"]


func _initialize() -> void:
	var game: Node = root.get_node_or_null("Game")
	if game == null:
		game = load("res://scripts/game.gd").new()
		game.name = "Game"
		root.add_child(game)
	var loc: Node = root.get_node_or_null("Loc")
	if loc == null:
		loc = load("res://scripts/loc.gd").new()
		loc.name = "Loc"
		root.add_child(loc)
	game.test_mode = true
	game.new_city()
	_city = load("res://scenes/city.tscn").instantiate()
	root.add_child(_city)
	process_frame.connect(_on_frame)


func _on_frame() -> void:
	_frames += 1
	var sim = _city.get("sim")
	if sim == null:
		return
	var dl := float(sim.cfg["day_length"])
	sim.time = dl * float(TIMES[_phase])
	if _frames % 60 == 0:
		var img: Image = root.get_texture().get_image()
		if img == null:
			print("img null")
		else:
			var out := "res://tools/shot_day_%s.png" % NAMES[_phase]
			img.save_png(out)
		var mod: Color = (_city.get("_modulate") as CanvasModulate).color
		var sky_sh: Node = _city.get("_sky_shadows")
		var skm = _city.get("SKY")
		var mood_i: int = skm.mood_of(int(sim.day_number()), String(sim.weather))
		var obj_n: int = (sky_sh.get("_objs") as Array).size() \
				if sky_sh.get("_objs") != null else -1
		var amb: Node = _city.get("_ambience")
		print("фаза %s: modulate=%s amb_night=%s mood=%d objs=%d alpha=%.2f visible=%s" % [
				NAMES[_phase], str(mod),
				str(amb.night if amb != null else -1.0),
				mood_i, obj_n, skm.shadow_alpha(mood_i),
				str((sky_sh as CanvasItem).visible)])
		_phase += 1
		if _phase >= TIMES.size():
			quit(0)
