# -*- coding: utf-8 -*-
"""v3.1.9 доки: версия, README, CHANGELOG. Запуск: python -I tools/patch_v319_docs.py
"""
import io
import json
import os
import shutil

GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def rd(p):
    with io.open(p, "r", encoding="utf-8", newline="") as f:
        return f.read()


def wr(p, s):
    assert len(s) > (20 if os.path.basename(p) == "version.json" else 50)
    with io.open(p, "w", encoding="utf-8", newline="") as f:
        f.write(s)


VER, OLD = "3.1.9", "3.1.8"

p = os.path.join(GAME, "data", "version.json")
d = json.loads(rd(p))
assert d["version"] == OLD, d["version"]
d["version"] = VER
wr(p, json.dumps(d, ensure_ascii=False, indent=2) + "\n")
print("ok: version.json", VER)

p = os.path.join(GAME, "README.md")
s = rd(p)
assert s.count("# Пепел и Благодать — v" + OLD) == 1
wr(p, s.replace("# Пепел и Благодать — v" + OLD, "# Пепел и Благодать — v" + VER))
print("ok: README", VER)

p = os.path.join(GAME, "export_presets.cfg")
s = rd(p)
assert s.count('="' + OLD + '.0"') == 4, s.count('="' + OLD + '.0"')
wr(p, s.replace('="' + OLD + '.0"', '="' + VER + '.0"'))
print("ok: export_presets.cfg ->", VER + ".0")

p = os.path.join(GAME, "CHANGELOG_E2.md")
s = rd(p)
nl = "\r\n" if "\r\n" in s else "\n"
anchor = "## ПРИНЯТО 2026-11-30: v2.8.0 – v3.1.8 целиком"
assert s.count(anchor) == 1
block = nl.join([
    "## v3.1.9 — «Старые звуки убраны» (2026-11-30)",
    "",
    "Фидбек: «ты не убрал звуки старые. в начале меню есть бум уб пш пш».",
    "",
    "**Диагноз** (по коду и анализу спектра, не на слух): на KS-балалайку был",
    "переведён только мелодический голос, а под ним в меню/весне/лете/осене",
    "продолжали играть три СТАРЫХ аддитивных инструмента генератора «денди»:",
    "`drone()` (сумма низких синусов = «бум уб»), `thump()` (синус с падением",
    "питча = «пш пш»), `pluck()` (перебор arp_bar и «колокол» меню). Плюс все",
    "5 амбиентов остались от генератора 14.11 (`amb_raid` = hit_low 55/75 Гц",
    "+ wood_click 900 Гц — буквально тот самый «бум уб пш пш»).",
    "",
    "**Фикс — натуральные аналоги тех же ролей:**",
    "",
    "- `drone` → `gudok()` — гудок: KS по низкой струне с очень медленным",
    "  спадом + деревянный корпус + дыхание мехов + мягкая атака (тон, не удар);",
    "- `thump` → `thump2()` — настоящая мембрана (тело + обод + щелчок кожи);",
    "- `pluck` → `ks_pluck()` (балалайка-прима) в переборе и `bell2()` в меню;",
    "- `pad_voice` → струнный хор: три KS-струны внахлёст с расстройкой в центы",
    "  (вместо суммы синусов);",
    "- **Амбиенты v2** (`tools/make_amb_v2.py`): день — ветер в листве, птицы",
    "  (глиссандо-свисты), ворон, шелест травы; ночь — сверчки, сова, вода;",
    "  данж — капель с эхом, гул воздуха, шорох; гроза — дождь, ветер, дальний",
    "  гром; тревога — натуральный бубён + погремушка (без синт-ударов).",
    "",
    "**Проверка числом:** первые 6 с меню — резких нарастаний низа (<120 Гц)",
    "было 29, стало 0; пик низа 0.38 → 0.14. Низких ударов в амбиентах",
    "день/ночь/данж: 0. Старых инструментов в треках: 0 вызовов.",
    "Швы лупов: перекрытие 200 мс с удалением (данж 0.12 → 0.015).",
    "",
    "Инструменты диагностики: `tools/diag_menu_audio.gd` (какие плееры играют",
    "в меню), анализ спектра первых секунд.",
    "",
    ""])
wr(p, s.replace(anchor, block + anchor, 1))
print("ok: CHANGELOG v3.1.9")

# превью для перепрослушки
pairs = [("01_меню", "mus_menu_v3"), ("02_город_весна", "mus_city_spring_v3"),
         ("03_город_лето", "mus_city_summer_v3"), ("04_город_осень", "mus_city_autumn_v3")]
prev = os.path.join(GAME, "build", "audio_preview")
os.makedirs(prev, exist_ok=True)
for label, name in pairs:
    shutil.copy(os.path.join(GAME, "assets", "audio", "music", name + ".wav"),
                os.path.join(prev, label + ".wav"))
for name in ("amb_day", "amb_night", "amb_dungeon", "amb_storm", "amb_raid"):
    shutil.copy(os.path.join(GAME, "assets", "audio", "amb", name + ".wav"),
                os.path.join(prev, name + ".wav"))
print("ok: превью (4 трека + 5 амбиентов) обновлены")
