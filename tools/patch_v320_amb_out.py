# -*- coding: utf-8 -*-
"""v3.2.0 «убрать всё старое, оставить только сгенерированное недавно»
(заказчик 30.11: «зачем ты включил белый шум и птиц. убери всё старое,
оставь только то, что мы генерировали недавно»).

«Недавно сгенерированное» = 13 треков (make_music_v3) + 44 звука действий
(make_sfx_v3). АМБИЕНТЫ в это не входят — это другой слой (шумовые кровати
+ птицы/сверчки), заказчик его не принимал.

Убирается полностью:
  1) sfx.gd: плеер амбиента и _amb_tick() — удалены; шина Ambient и её
     ползунок остаются (пустая шина не звучит, настройки совместимы);
  2) sfx_director.gd: назначения st["amb"] — удалены;
  3) data/music.json: секция "ambience" — удалена;
  4) assets/audio/amb/*.wav (+ .import) — удалены с диска;
  5) tools/make_amb_v2.py — удалён (генератор невостребованного слоя);
  6) make_music_v3.py: chirp() птицы в весне/лете/осене — удалены
     (тот же «птицы», что заказчик отверг).
ОСТАВЛЕНО осознанно: tick()/crack() в бою/боссе/празднике — это
барабанные щелчки и хлопки РИТМА (60 мс), часть принятых боевых треков.
Запуск: python -I tools/patch_v320_amb_out.py
"""
import io
import json
import os

GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def rd(p):
    with io.open(p, "r", encoding="utf-8", newline="") as f:
        return f.read()


def wr(p, s):
    assert len(s) > 200
    with io.open(p, "w", encoding="utf-8", newline="") as f:
        f.write(s)


# ---------- 1) sfx.gd: убрать плеер и тик амбиента ----------
p = os.path.join(GAME, "scripts", "sfx.gd")
s = rd(p)
nl = "\r\n" if "\r\n" in s else "\n"


def cut_func(src, header, next_header):
    """Вырезать функцию от заголовка (с её док-комментарием выше) до
    следующего заголовка. Возвращает (новая_строка, вырезанный_текст)."""
    i = src.index(header)
    # забрать док-строки ## над функцией
    j = i
    lines_before = src[:i].rstrip(nl).split(nl)
    k = len(lines_before)
    while k > 0 and lines_before[k - 1].lstrip().startswith("##"):
        k -= 1
    i = len(nl.join(lines_before[:k])) + (nl if k > 0 else 0)
    e = src.index(next_header, i)
    return src[:i] + src[e:], src[i:e]


# статические vars амбиента
for line in ("static var _amb: AudioStreamPlayer = null" + nl,
             "static var _amb_id := \"\"" + nl):
    assert s.count(line) == 1, line
    s = s.replace(line, "")
# создание плеера
line = "\t_amb = _mk_player(root, \"Ambient\")" + nl
assert s.count(line) == 1, "mk_player amb"
s = s.replace(line, "")
# вызов в director_tick
line = "\t_amb_tick(state)" + nl
assert s.count(line) == 1, "_amb_tick call"
s = s.replace(line, "")
# сама функция _amb_tick (до комментария "тревога" — его тоже: raid_drums)
i0 = s.index("static func _amb_tick(")
i1 = s.index("static func _layers_tick(")
cut = s[i0:i1]
assert "raid_drums" in cut and "_amb.play()" in cut, "вырезаем не то"
# док-строки над функцией (если есть) — забрать вместе с ней
i_start = i0
while i_start > 0:
    prev_end = s.rfind(nl, 0, i_start - len(nl))     # конец предыдущей строки
    prev = s[prev_end + len(nl): i_start - len(nl)] if prev_end >= 0 else s[:i_start - len(nl)]
    if prev.lstrip().startswith("##"):
        i_start = prev_end + len(nl) if prev_end >= 0 else 0
    else:
        break
s = s[:i_start] + s[i1:]
# док state: убрать "amb" из описания
s = s.replace('## "festival": bool, "amb": "day"|"night"|"dungeon"|"storm"}',
              '## "festival": bool}')
# комментарий про шины дополнить
s = s.replace("## Шины: Master / Music / SFX / UI / Ambient; громкости — user://audio_settings.json.",
              "## Шины: Master / Music / SFX / UI / Ambient (Ambient пуста — амбиент-лупы\n"
              "## убраны в v3.2.0, шина оставлена для совместимости настроек);\n"
              "## громкости — user://audio_settings.json.")
# настоящая проверка: в sfx.gd не должно остаться ни одного упоминания амбиента
for token in ("_amb_tick", "_amb_id", "_amb ", "_amb.", "_amb =", '"Ambient"', "ambience"):
    left = s.count(token)
    print("   sfx.gd остатки %-12r: %d" % (token, left))
assert "_amb_tick" not in s and "_amb_id" not in s and "ambience" not in s, "амбиент остался в sfx.gd"
wr(p, s)
print("ok: sfx.gd — плеер и тик амбиента удалены; остатки '_amb':", len(re.findall(r"\b_amb\b", s)),
      "'_amb_id':", len(re.findall(r"\b_amb_id\b", s)), "'_amb_tick':", len(re.findall(r"_amb_tick", s)))

# ---------- 2) sfx_director.gd: убрать назначения amb ----------
p = os.path.join(GAME, "scripts", "sfx_director.gd")
s = rd(p)
nl = "\r\n" if "\r\n" in s else "\n"
for line in ('\t\t\tst["amb"] = "storm" if sim.storm_state != "" else ""' + nl,
             '\t\tst["amb"] = "dungeon"' + nl,
             '\t\tst["amb"] = "day"' + nl):
    c = s.count(line)
    assert c >= 1, line
    s = s.replace(line, "")
assert s.count('st["amb"]') == 0, "остатки amb в директоре"
# из стартового словаря ключ "amb" убрать
old = 'var st := {"scene": "menu", "amb": "", "night": false, "raid": false,'
assert s.count(old) == 1, "st init"
s = s.replace(old, 'var st := {"scene": "menu", "night": false, "raid": false,')
wr(p, s)
print("ok: sfx_director.gd — назначений amb нет")

# ---------- 3) манифест ----------
p = os.path.join(GAME, "data", "music.json")
d = json.loads(rd(p))
assert "ambience" in d
del d["ambience"]
wr(p, json.dumps(d, ensure_ascii=False, indent=2) + "\n")
print("ok: music.json — секция ambience удалена")

# ---------- 4) файлы амбиентов ----------
amb_dir = os.path.join(GAME, "assets", "audio", "amb")
n = 0
for f in os.listdir(amb_dir):
    if f.endswith(".wav") or f.endswith(".wav.import"):
        os.remove(os.path.join(amb_dir, f))
        n += 1
print("ok: удалено файлов амбиентов:", n, "| осталось:", os.listdir(amb_dir))

# ---------- 5) генератор амбиентов ----------
g = os.path.join(GAME, "tools", "make_amb_v2.py")
if os.path.exists(g):
    os.remove(g)
    print("ok: tools/make_amb_v2.py удалён")

# 6) птицы (chirp) в треках — отдельным шагом: tools/patch_v320_birds_out.py
