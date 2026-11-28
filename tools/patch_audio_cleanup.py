# -*- coding: utf-8 -*-
"""v3.1.1-чистка (построчная, CRLF-независимая): тесты без старых файлов,
манифест.layers на v3, фолбэк sfx.gd, удаление старых wav с диска.
Запуск: python -I tools/patch_audio_cleanup.py
"""
import io
import json
import os

GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 1) test_sfx: строка стемов и блок raid_drums — по подстрокам
p = os.path.join(GAME, "tests", "test_sfx.gd")
s = io.open(p, encoding="utf-8", newline="").read()
old_a = '"mus_city_autumn_v3", "mus_city_winter_v3", "mus_boss_layer", "mus_victory"]:'
new_a = '"mus_city_autumn_v3", "mus_city_winter_v3", "mus_battle_v3"]:'
assert s.count(old_a) == 1, "stems=%d" % s.count(old_a)
s = s.replace(old_a, new_a)
old_b = 'var raid_drums: bool = _wav_ok("res://assets/audio/music/mus_raid_drums.wav")'
assert s.count(old_b) == 1, "raid=%d" % s.count(old_b)
i = s.index(old_b)
# блок raid_drums: 3 строки от i до строки с _check(raid_drums...)
j = s.index('_check(raid_drums, "слой тревоги (барабаны) на месте")')
j = s.index("\n", j) + 1
eol = "\r\n" if "\r\n" in s else "\n"
s = s[:i] + '_check(_wav_ok("res://assets/audio/amb/amb_raid.wav"),' + eol \
    + '\t\t\t"амбиент тревоги на месте (слои сняты — барабаны в mus_battle_v3)")' \
    + eol + s[j:]
io.open(p, "w", encoding="utf-8", newline="").write(s)
print("ok: test_sfx почищен")

# 2) манифест: layers-список -> 13 v3
p = os.path.join(GAME, "data", "music.json")
d = json.load(io.open(p, encoding="utf-8"))
d["layers"] = ["mus_menu_v3", "mus_city_spring_v3", "mus_city_summer_v3",
               "mus_city_autumn_v3", "mus_city_winter_v3", "mus_battle_v3",
               "mus_world_v3", "mus_dungeon_base_v3", "mus_dungeon_dark_v3",
               "mus_boss_v3", "mus_festival_v3", "mus_city_night_v3",
               "mus_city_day_v3"]
io.open(p, "w", encoding="utf-8", newline="").write(
    json.dumps(d, ensure_ascii=False, indent=2) + chr(10))
print("ok: manifest.layers = 13 v3")

# 3) sfx.gd: фолбэк-строка
p = os.path.join(GAME, "scripts", "sfx.gd")
s = io.open(p, encoding="utf-8", newline="").read()
old_c = 'get("music", "mus_city_day"))'
assert s.count(old_c) == 1, "fallback=%d" % s.count(old_c)
io.open(p, "w", encoding="utf-8", newline="").write(
    s.replace(old_c, 'get("music", "mus_city_day_v3"))'))
print("ok: sfx.gd фолбэк v3")

# 4) старые wav + .import с диска
OLD = ["mus_menu", "mus_city_day", "mus_city_night", "mus_festival", "mus_world",
       "mus_dungeon_base", "mus_dungeon_dark", "mus_city_layer", "mus_festival_layer",
       "mus_world_layer", "mus_raid_drums", "mus_boss_layer", "mus_dungeon_magic",
       "mus_victory"]
n = 0
for name in OLD:
    for ext in (".wav", ".wav.import"):
        fp = os.path.join(GAME, "assets", "audio", "music", name + ext)
        if os.path.exists(fp):
            os.remove(fp)
            n += 1
rest = [f for f in os.listdir(os.path.join(GAME, "assets", "audio", "music"))
        if f.endswith(".wav")]
print("ok: удалено %d файлов, осталось треков %d" % (n, len(rest)))
