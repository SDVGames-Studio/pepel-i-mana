extends RefCounted
## Добыча, которая не снаряжение (v3.2.3): мясо, шкура, перо, рыба, руны,
## части зверей. Такая ноша лежит в Game.inventory, но ни в одном рюкзаке
## не показывалась — «убил зайца, ничего не дали». Одно место для города,
## данжа и тестов: имя предмета, какие стопки показывать, что уйдёт в пул.

static var _pool_map: Dictionary = {}   # id -> ключ пула города (city.json → loot_to_pool)
static var _loot_loc: Dictionary = {}   # id -> ключ локализации (loot.json → items)
static var _loaded := false


static func _ensure() -> void:
	if _loaded:
		return
	_loaded = true
	var city: Variant = _read("res://data/city.json")
	if city is Dictionary:
		_pool_map = (city as Dictionary).get("loot_to_pool", {})
	var loot: Variant = _read("res://data/loot.json")
	if loot is Dictionary:
		for it in (loot as Dictionary).get("items", []):
			_loot_loc[String(it["id"])] = String(it.get("loc", ""))


static func _read(path: String) -> Variant:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return null
	var parsed: Variant = JSON.parse_string(f.get_as_text())
	f = null
	return parsed


## Уйдёт ли предмет в пул города при возврате (мясо/рыба -> еда, крошка -> камень).
static func goes_to_pool(item_id: String) -> bool:
	_ensure()
	return _pool_map.has(item_id)


## Имя предмета: каталог -> loot.json -> сам id.
static func name_of(item_id: String) -> String:
	var item: Dictionary = Game.item_def(item_id)
	if not item.is_empty():
		return Loc.t(String(item.get("loc", item_id)))
	_ensure()
	var key := String(_loot_loc.get(item_id, ""))
	return Loc.t(key) if key != "" else item_id


## Стопки рюкзака, которых нет в каталоге снаряжения (их и прятали).
static func stacks(inventory: Array) -> Array:
	var out: Array = []
	for stack in inventory:
		var item_id := String(stack["id"])
		if not Game.item_def(item_id).is_empty():
			continue
		out.append(stack)
	return out


## Строка рюкзака: «Мясо ×2 → в пул города».
static func line(stack: Dictionary) -> String:
	var item_id := String(stack["id"])
	return "%s ×%d%s" % [name_of(item_id), int(stack["count"]),
			Loc.t("eq.to_pool") if goes_to_pool(item_id) else ""]


## Текст всплывающей надписи у места добычи: «+1 Еда   +1 Шкура».
## food_key — ключ ресурса, в который уходят его id (мясо и рыба — еда).
static func gain_text(drops: Array, food_ids: Array, food_key: String) -> String:
	var food := 0
	var parts := PackedStringArray()
	for d in drops:
		var n := int(d["count"])
		if food_ids.has(String(d["id"])):
			food += n
		else:
			parts.append("+%d %s" % [n, name_of(String(d["id"]))])
	if food > 0:
		parts.insert(0, "+%d %s" % [food, Loc.t(food_key)])
	return "   ".join(parts)
