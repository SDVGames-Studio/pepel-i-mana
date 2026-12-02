extends Node2D
## Всплывающая надпись у места добычи — «+1 Еда   +1 Шкура» (v3.2.3). Город с
## v2.6.4 живёт без верхних тостов, и охота проходила молча: зверь исчезал,
## еда приходила в пул, а на экране не появлялось ничего («убил зайца —
## ничего не дали»). Рисуется в пространстве мира, как имена жителей, но
## размер на экране не зависит от зума камеры. Живёт LIFE секунд:
## поднимается, во второй половине жизни тает и исчезает.

const LIFE := 1.6
const RISE := 34.0          # пикселей экрана за жизнь
const FADE_FROM := 0.5      # доля жизни, с которой начинает таять
const SIZE := 20

var text := ""
var color := Color("#ffe9a0")
var _t := 0.0


func _init(pos: Vector2, what: String, tint := Color("#ffe9a0")) -> void:
	position = pos
	text = what
	color = tint
	z_index = 900


func _process(delta: float) -> void:
	_t += delta
	if _t >= LIFE:
		queue_free()
		return
	# зум камеры меняет масштаб мира — надпись держим одного экранного размера
	var vp := get_viewport()
	if vp != null:
		var z: float = vp.get_canvas_transform().get_scale().x
		if z > 0.01:
			scale = Vector2.ONE / z
	position.y -= RISE * scale.x * delta / LIFE
	var k := _t / LIFE
	modulate.a = 1.0 if k < FADE_FROM else maxf(0.0, 1.0 - (k - FADE_FROM) / (1.0 - FADE_FROM))


func _draw() -> void:
	var font: Font = ThemeDB.fallback_font
	var w := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, SIZE).x
	var at := Vector2(-w * 0.5, 0.0)
	draw_string_outline(font, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, SIZE, 4,
			Color(0.05, 0.04, 0.02, 0.9))
	draw_string(font, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, SIZE, color)
