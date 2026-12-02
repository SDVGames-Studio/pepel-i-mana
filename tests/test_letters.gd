extends "res://tests/test_base.gd"
## Письма справа (v3.2.4, заказчик 02.12: «почему сбоку не висят важные заметки,
## а куда-то пропадают»). Стражи:
##  - шестое письмо БОЛЬШЕ НЕ ВЕШАЕТ игру (while + queue_free без remove_child
##    крутился вечно — вероятная причина «зависла при рейде с охотниками»);
##  - закладка после сворачивания ВИДИМА (строка с именем группы), клик
##    разворачивает письмо снова;
##  - лимит писем; стройка — письмо; в заголовках нет глифа «✉», которого
##    нет в шрифте (рисовался квадрат).

const NoticeFeed := preload("res://scripts/notice_feed.gd")


func _panels(feed: Variant) -> Array:
	var out: Array = []
	for ch in feed._box.get_children():
		if ch is PanelContainer:
			out.append(ch)
	return out


func _test_letters() -> void:
	print("[v3.2.4: письма справа]")
	var loc: Variant = tree.root.get_node_or_null("Loc")
	if loc != null and (loc._strings as Dictionary).is_empty():
		loc.load_locale(String(loc.LOCALE))
	# а) страж по исходнику: вытеснение обязано сначала удалить узел из контейнера
	#    (строки привожу к LF: в рабочей копии на Windows возможен CRLF)
	var src: String = (NoticeFeed as Script).source_code.replace("\r\n", "\n")
	var safe: bool = src.find("_box.remove_child(old)") >= 0 \
			and src.find("_box.remove_child(old)\n\t\told.queue_free()") >= 0 \
			and src.find("while _box.get_child_count() > MAX_LETTERS * 2:\n\t\tvar old1") < 0
	_check(safe, "v3.2.4: вытеснение писем удаляет узел из контейнера ДО освобождения (иначе — вечный цикл)")
	# б) поведением: пачка писем за один кадр не вешает (прогоняем только при
	#    исправном исходнике — иначе тест сам завис бы, как игра)
	var feed: Variant = NoticeFeed.new()
	tree.root.add_child(feed)
	feed._ready()   # в раннере без кадров _ready не вызывается сам
	var t0 := Time.get_ticks_msec()
	if safe:
		for i in 14:
			feed.push("winter_soon", "Зима у порога %d" % i)
	var ms := Time.get_ticks_msec() - t0
	_check(safe and ms < 2000, "v3.2.4: 14 писем за один кадр — без зависания (%d мс)" % ms)
	_check(_panels(feed).size() == int(feed.MAX_LETTERS), "v3.2.4: писем не больше лимита (%d)" % _panels(feed).size())
	_check(int(feed.MAX_LETTERS) >= 8, "v3.2.4: лимит писем не меньше 8 (%d)" % int(feed.MAX_LETTERS))
	var open_n := 0
	for p in _panels(feed):
		if p.visible:
			open_n += 1
	var tab_n := 0
	for ch in feed._box.get_children():
		if ch is Button and ch.visible:
			tab_n += 1
	_check(open_n == int(feed.MAX_OPEN) and tab_n == int(feed.MAX_LETTERS) - open_n,
			"v3.2.4: при пачке раскрыто не больше %d писем, остальные — закладками (раскрыто %d, закладок %d)" % [
					int(feed.MAX_OPEN), open_n, tab_n])
	# в) закладка видна и читаема
	tree.root.remove_child(feed)
	feed.free()
	feed = NoticeFeed.new()
	tree.root.add_child(feed)
	feed._ready()
	feed.push("raid_warn", "Штурм через 2 дня")
	feed.push("loot_deposit", "В пул города: Еда ×3")
	var first: PanelContainer = _panels(feed)[0]
	var tab: Button = first.get_meta(&"tab")
	_check(first.visible and not tab.visible, "v3.2.4: новое письмо развёрнуто")
	feed._fold(first)
	_check(not first.visible and tab.visible, "v3.2.4: письмо сворачивается в закладку")
	_check(not tab.flat and tab.text == Loc.t("letter.threat"),
			"v3.2.4: закладка ВИДИМА — строка «%s» с фоном (была плоская кнопка без текста)" % tab.text)
	_check(tab.tooltip_text == "Штурм через 2 дня", "v3.2.4: в подсказке закладки — текст письма")
	feed._expand_letter(first)
	_check(first.visible and not tab.visible, "v3.2.4: клик по закладке разворачивает письмо")
	var glyph_ok := true
	var close_ok := true
	for ch in feed._box.get_children():
		if ch is PanelContainer:
			var close: Button = (ch.get_child(0) as Node).get_child((ch.get_child(0) as Node).get_child_count() - 1)
			close_ok = close_ok and close is Button and close.text == "X"
	for text in _labels_text(feed._box).split(" | "):
		if text.find("✉") >= 0 or text.find("✕") >= 0:
			glyph_ok = false
	_check(glyph_ok and close_ok, "v3.2.4: ни «✉» в заголовках, ни «✕» на кнопке закрытия (глифов нет в шрифте)")
	# г) стройка — письмо; повторное обновление не плодит письма
	_check(bool(NoticeFeed.is_letter("build")) and not String(Loc.t("letter.build")).is_empty(),
			"v3.2.4: стройка — письмо (тип build зарегистрирован, заголовок «%s»)" % Loc.t("letter.build"))
	feed.upsert("b7", "build", "Дом — идёт", Vector2(100, 100))
	feed._fold(_panels(feed)[_panels(feed).size() - 1])
	feed.upsert("b7", "build", "Дом — построено!", Vector2(100, 100))
	var builds := 0
	var shown := false
	for ch in _panels(feed):
		if ch.has_meta(&"uid") and str(ch.get_meta(&"uid")) == "b7":
			builds += 1
			shown = ch.visible and String((ch.get_meta(&"body") as Label).text) == "Дом — построено!"
	_check(builds == 1 and shown, "v3.2.4: «построено» обновляет то же письмо и разворачивает его")
	tree.root.remove_child(feed)
	feed.free()


## Все тексты Label под узлом — одной строкой.
func _labels_text(node: Node) -> String:
	var out: Array = []
	var stack: Array = [node]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		if n is Label:
			out.append(String((n as Label).text))
		stack.append_array(n.get_children())
	return " | ".join(out)
