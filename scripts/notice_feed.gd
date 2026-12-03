extends CanvasLayer
## Донесения (v1.53 → v1.54): крупные события города — «письма» в правом
## верхнем углу (штурмы, бури, улей, лес, некромант, торговцы, беженцы…).
## v1.54 (правка «не занимать много места»): письмо показывается
## развёрнутым 6 секунд, затем само сворачивается в ЗАКЛАДКУ у правого края —
## клик разворачивает снова. ✕ закрывает совсем. Старейшие вытесняются.
## v3.2.4 (заказчик 02.12: «почему сбоку не висят важные заметки, а куда-то
## пропадают»): закладка — читаемая строка с именем группы («Угроза», «Добыча»);
## с v1.54 это была плоская кнопка без текста, у которой фон не рисуется —
## письмо через 6 с «исчезало». Лимит 5 → 8. ГЛАВНОЕ: вытеснение шестого письма
## крутилось вечно (queue_free убирает узел лишь в конце кадра) — игра
## зависала намертво. Стройка — тоже письмо (тип build прежде не был письмом).

const MAX_LETTERS := 8
const MAX_OPEN := 3          # v3.2.4: сколько писем может стоять раскрытыми одновременно
const OPEN_SECONDS := 6.0   # сколько письмо живёт развёрнутым до закладки

## Тип события -> группа (заголовок письма и цвет полоски). Тестовый контракт.
const LETTER_KINDS := {
	"raid_warn": "threat", "raid_start": "threat", "raid_breached": "threat",
	"raid_repelled": "threat", "raid_panic": "threat", "razed": "threat",
	"twisted_attack": "threat", "twisted_fell": "threat",
	"storm_warn": "storm", "storm_start": "storm", "storm_end": "storm",
	"storm_strike": "storm", "dark_storm": "storm", "eruption": "storm",
	"hive_built": "hive", "hive_grew": "hive", "hive_wave": "hive",
	"hive_destroyed": "hive", "dungeon_calm": "hive",
	"forest_warn": "forest", "forest_boss": "forest",
	"necro_revealed": "necro", "undead_rising": "necro",
	"caravan_arrived": "trade", "caravan_left": "trade",
	"caravan_returned": "trade", "caravan_lost": "trade",
	"wanderer": "people", "refugee": "people", "legend_joined": "people",
	"hero_fell": "people", "champion_arrived": "people", "champion_fell": "threat",
	"tavern_request": "people",
	"winter_soon": "world",
	"region_raid": "region", "region_sabotage": "region", "region_war": "region",
	"region_migrants": "region", "region_gift": "region",
	"region_capital": "region", "region_capital_hold": "region",
	"region_lost_capital": "region",
	"caravan_in": "region", "caravan_out": "region", "ally_raid": "region",
	"loot_deposit": "loot",   # v3.2.3: сдача добычи в пул города (тост в городе молчит с v2.6.4)
	"build": "build",         # v3.2.4: стройка начата/готова (upsert из city_events молчал с v2.6.2)
	"rock_leveled": "build",  # v3.2.5: первый раскол скалы — кучка камня и шахта на пустой породе
	"farm_no_seeds": "people",   # v3.2.5: грядки вспаханы, семян нет (заказчик: «поле не сеется»)
}

const GROUP_COLORS := {
	"threat": Color("#c05a3a"),
	"storm": Color("#6a8ab0"),
	"hive": Color("#8a6ab0"),
	"forest": Color("#5a8a4a"),
	"necro": Color("#7a5a9a"),
	"trade": Color("#b89a4a"),
	"people": Color("#5a9a8a"),
	"world": Color("#8a94a0"),
	"region": Color("#b09a5a"),
	"loot": Color("#a8865a"),
	"build": Color("#7a9a5a"),
}

var _box: VBoxContainer = null
var pan_cb := Callable()   # v2.6.2: клик по письму -> показать место (камера)


func _ready() -> void:
	layer = 40
	visible = true
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)
	_box = VBoxContainer.new()
	_box.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	_box.anchor_left = 1.0
	_box.anchor_right = 1.0
	_box.offset_left = -330.0
	_box.offset_right = -10.0
	_box.offset_top = 44.0
	_box.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_box.add_theme_constant_override("separation", 6)
	_box.mouse_filter = Control.MOUSE_FILTER_PASS
	root.add_child(_box)


## Является ли тип события «письменным» (для тестов и city.gd).
static func is_letter(type: String) -> bool:
	return LETTER_KINDS.has(type)


## Группа письма по типу события (для тестов).
static func group_of(type: String) -> String:
	return String(LETTER_KINDS.get(type, ""))


## Узел донесения: развёрнутое письмо + его закладка (v1.54).
## Возвращает {panel, tab}; таймер сворачивания ставит push().
func _make_letter(group: String, col: Color, text: String, target_px = null, uid := "") -> Dictionary:
	var panel := PanelContainer.new()
	var st := StyleBoxFlat.new()
	st.bg_color = Color("#f4e9cf").darkened(0.05)
	st.border_color = col
	st.set_border_width_all(1)
	st.border_width_left = 4
	st.set_corner_radius_all(3)
	st.content_margin_left = 8
	st.content_margin_right = 6
	st.content_margin_top = 5
	st.content_margin_bottom = 5
	panel.add_theme_stylebox_override("panel", st)
	if uid != "":
		panel.set_meta(&"uid", uid)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 6)
	panel.add_child(row)
	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 2)
	row.add_child(vbox)
	var head := Label.new()
	head.text = Loc.t("letter." + group)   # v3.2.4: без «✉» — глифа в шрифте нет, рисовался квадрат
	head.add_theme_font_size_override("font_size", 15)
	head.add_theme_color_override("font_color", col.darkened(0.35))
	vbox.add_child(head)
	var body := Label.new()
	body.text = text
	body.add_theme_font_size_override("font_size", 14)
	body.add_theme_color_override("font_color", Color("#3a3226"))
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	body.custom_minimum_size = Vector2(260, 0)
	vbox.add_child(body)
	panel.set_meta(&"body", body)   # v3.2.4: текст письма доступен всегда — его меняет upsert()
	if target_px != null and target_px != Vector2.INF:
		panel.set_meta(&"target", target_px)
		panel.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
		panel.tooltip_text = Loc.t("letter.click_pan")
		panel.gui_input.connect(func(ev: InputEvent) -> void:
			if ev is InputEventMouseButton and ev.pressed 					and ev.button_index == MOUSE_BUTTON_LEFT and pan_cb.is_valid():
				pan_cb.call(panel.get_meta(&"target")))
	var close := Button.new()
	close.text = "X"   # v3.2.4: был «✕» — глифа в шрифте нет, кнопка закрытия была невидимой
	close.flat = true
	close.focus_mode = Control.FOCUS_NONE
	close.custom_minimum_size = Vector2(24, 24)
	close.add_theme_color_override("font_color", Color("#3a3226"))   # тёмным по «бумаге»
	close.add_theme_color_override("font_hover_color", Color("#7a1e12"))
	close.pressed.connect(func() -> void:
		var t: Control = panel.get_meta(&"tab")
		t.queue_free()
		panel.queue_free())
	row.add_child(close)
	# Закладка (v3.2.4): строка с именем группы — «Угроза», «Добыча» — цветом
	# группы, прижата к правому краю; клик разворачивает письмо снова, в
	# подсказке — весь текст. С v1.54 это была ПЛОСКАЯ кнопка без текста
	# (flat: фон в спокойном состоянии не рисуется) — письмо сворачивалось
	# в невидимую точку, и игрок не мог ни увидеть его, ни закрыть.
	var tab := Button.new()
	tab.flat = false
	tab.text = Loc.t("letter." + group)
	tab.tooltip_text = text
	tab.focus_mode = Control.FOCUS_NONE
	tab.custom_minimum_size = Vector2(0.0, 24.0)
	tab.size_flags_horizontal = Control.SIZE_SHRINK_END
	tab.add_theme_font_size_override("font_size", 13)
	tab.add_theme_color_override("font_color", Color("#1c160e"))
	var tst := StyleBoxFlat.new()
	tst.bg_color = col.lightened(0.18)
	tst.set_corner_radius_all(3)
	tst.content_margin_left = 9.0
	tst.content_margin_right = 9.0
	tst.content_margin_top = 2.0
	tst.content_margin_bottom = 2.0
	tab.add_theme_stylebox_override("normal", tst)
	var tst_hover := (tst as StyleBoxFlat).duplicate()
	tst_hover.bg_color = (tst.bg_color as Color).lightened(0.2)
	var tst_pressed := (tst as StyleBoxFlat).duplicate()
	tst_pressed.bg_color = (tst.bg_color as Color).darkened(0.2)
	tab.add_theme_stylebox_override("hover", tst_hover)
	tab.add_theme_stylebox_override("pressed", tst_pressed)
	tab.add_theme_stylebox_override("focus", tst)
	tab.visible = false
	tab.pressed.connect(func() -> void:
		_expand_letter(panel))
	panel.set_meta(&"tab", tab)
	return {"panel": panel, "tab": tab}


## Развернуть письмо из закладки: показать панель, спрятать закладку,
## таймер сворачивания заново.
func _expand_letter(panel: PanelContainer) -> void:
	var tab: Control = panel.get_meta(&"tab")
	tab.visible = false
	panel.visible = true
	_arm_collapse(panel)


## Запустить таймер: письмо само свернётся в закладку через OPEN_SECONDS.
func _arm_collapse(panel: PanelContainer) -> void:
	var tw := panel.create_tween()
	tw.tween_interval(OPEN_SECONDS)
	tw.tween_callback(_fold.bind(panel))


## Свернуть письмо в закладку-строку (по таймеру; из тестов — напрямую).
func _fold(panel: PanelContainer) -> void:
	if not is_instance_valid(panel) or not panel.visible:
		return
	var tab: Control = panel.get_meta(&"tab")
	panel.visible = false
	tab.visible = true


## Обновляемое письмо (v2.6.2): то же письмо меняет текст. v3.2.4: письмо,
## успевшее свернуться, разворачивается снова (его увидели), а новое письмо
## запоминает uid — прежде upsert каждый раз создавал новое письмо.
func upsert(uid: String, ev_type: String, text: String, target_px) -> void:
	for ch in _box.get_children():
		if ch is PanelContainer and ch.has_meta(&"uid") and str(ch.get_meta(&"uid")) == uid:
			var b: Label = ch.get_meta(&"body")
			b.text = text
			if target_px != null:
				ch.set_meta(&"target", target_px)
			_expand_letter(ch)
			return
	push(ev_type, text, target_px, uid)


func push(ev_type: String, text: String, target_px = null, uid := "") -> void:
	if _box == null or not is_letter(ev_type):
		return
	var group := group_of(ev_type)
	var col: Color = GROUP_COLORS.get(group, Color.GRAY)
	var made := _make_letter(group, col, text, target_px, uid)
	var panel: PanelContainer = made["panel"]
	var tab: Control = made["tab"]
	_box.add_child(panel)
	_box.add_child(tab)
	# лимит: старейшие письма вытесняются новыми. v3.2.4: узел сначала УДАЛЯЕТСЯ
	# из контейнера и лишь потом освобождается. queue_free() убирает узел только
	# в конце кадра, поэтому прежний цикл «пока детей больше лимита — queue_free»
	# с шестым письмом крутился вечно: главный поток зависал намертво (заказчик
	# 30.11: «зависла при нападении мутантов» — рейд приносит пачку писем).
	while _box.get_child_count() > MAX_LETTERS * 2:
		var old: Node = _box.get_child(0)
		_box.remove_child(old)
		old.queue_free()
	_arm_collapse(panel)
	# v3.2.4: одновременно раскрыто не больше MAX_OPEN писем — пачка событий
	# (возврат в город, рейд) не закрывает пол-экрана; остальные сразу закладками
	var open: Array = []
	for ch in _box.get_children():
		if ch is PanelContainer and ch.visible:
			open.append(ch)
	while open.size() > MAX_OPEN:
		_fold(open.pop_at(0))
	# лёгкое проявление письма
	var tw := panel.create_tween()
	panel.modulate.a = 0.0
	tw.tween_property(panel, "modulate:a", 1.0, 0.25)
