# -*- coding: utf-8 -*-
"""v3.2.0 доки: версии в трёх местах, README, CHANGELOG, СЛЕДУЮЩИЙ-ШАГ.
Запуск: python -I tools/patch_v320_docs.py
"""
import io
import json
import os
import shutil

GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VER, OLD = "3.2.0", "3.1.9"


def rd(p):
    with io.open(p, "r", encoding="utf-8", newline="") as f:
        return f.read()


def wr(p, s):
    assert len(s) > (20 if os.path.basename(p) == "version.json" else 50)
    with io.open(p, "w", encoding="utf-8", newline="") as f:
        f.write(s)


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
anchor = "## v3.1.9 — «Старые звуки убраны» (2026-11-30)"
assert s.count(anchor) == 1
block = nl.join([
    "## v3.2.0 — «Только новое: амбиенты и птицы убраны, фейд музыки починен» (2026-11-30)",
    "",
    "Фидбек: «зачем ты включил белый шум и птиц. убери всё старое, оставь",
    "только то, что мы генерировали недавно».",
    "",
    "- **Амбиентный слой удалён из игры целиком** (в v3.1.9 он был не убран,",
    "  а ПЕРЕРИСОВАН — шумовые кровати + птицы/сверчки — что заказчик не",
    "  просил): плеер и `_amb_tick` в sfx.gd, назначения в sfx_director.gd,",
    "  секция `ambience` манифеста, 5 лупов `assets/audio/amb/*.wav` и",
    "  генератор `tools/make_amb_v2.py`. Шина Ambient оставлена пустой",
    "  (совместимость сохранённых настроек громкости);",
    "- **Птицы (`chirp`) удалены из весны, лета, осени** — тот же «птицы».",
    "  Барабанные щелчки `tick`/хлопки `crack` в бою, боссе и празднике",
    "  оставлены: это ритм принятых боевых треков (60 мс), не фон;",
    "- **В игре остались только недавно сгенерированные**: 13 треков",
    "  (make_music_v3) и 44 звука действий (make_sfx_v3);",
    "- **Найден и починен давний баг кроссфейда музыки**: директор обнулял",
    "  таймер ДО вызова и передавал `0.0` как delta — кроссфейд не двигался",
    "  никогда, музыка оставалась на стартовых −36 дБ (маскировал громкий",
    "  амбиент на −3 дБ). Теперь фейд и слои тикают каждый кадр",
    "  (`SfxLib.smooth_tick`), выбор трека — по-прежнему раз в 0.4 с",
    "  (`director_tick(state)`);",
    "- **Проверка числом**: в меню играющих плееров 2 → 1 (только музыка);",
    "  `fade_t` был 0.0000 за 240 кадров → растёт равномерно до 1.0,",
    "  громкость −36.5 → −2.5 дБ (= linear_to_db(0.75)); вызовов старых",
    "  инструментов (pluck/drone/thump/chirp) в треках — 0, файлов",
    "  амбиентов — 0; test_sfx теперь ОХРАНЯЕТ отсутствие амбиентов.",
    "",
    ""])
wr(p, s.replace(anchor, block + anchor, 1))
print("ok: CHANGELOG v3.2.0")

p = os.path.join(GAME, "СЛЕДУЮЩИЙ-ШАГ.md")
s = rd(p)
nl = "\r\n" if "\r\n" in s else "\n"
old = ("  Версии синхронизированы: version.json/README/exe-метаданные = 3.1.8." + nl)
assert s.count(old) == 1, s.count(old)
new = (old +
       "- СДЕЛАНО 2026-11-30, ждёт приёмки: **v3.1.9 + v3.2.0** — заказчик поймал" + nl +
       "  «бум уб пш пш» в меню: под KS-мелодией сидели старые аддитивные" + nl +
       "  drone/thump/pluck/pad (заменены натуральными аналогами ролей);" + nl +
       "  затем приказ «оставь только недавно сгенерированное» — амбиентный" + nl +
       "  слой (шум+птицы) и птицы в треках УДАЛЕНЫ целиком; починен давний" + nl +
       "  баг кроссфейда (директор передавал delta=0 — музыка стояла на −36 дБ)." + nl +
       "  В игре: 13 треков + 44 SFX, ничего другого. Версии = 3.2.0." + nl)
wr(p, s.replace(old, new))
print("ok: СЛЕДУЮЩИЙ-ШАГ")

# превью на прослушку: только изменившиеся 3 трека; амбиенты из папки убрать
prev = os.path.join(GAME, "build", "audio_preview")
for label, name in (("02_город_весна", "mus_city_spring_v3"),
                    ("03_город_лето", "mus_city_summer_v3"),
                    ("04_город_осень", "mus_city_autumn_v3")):
    shutil.copy(os.path.join(GAME, "assets", "audio", "music", name + ".wav"),
                os.path.join(prev, label + ".wav"))
n = 0
for f in os.listdir(prev):
    if f.startswith("amb_") and f.endswith(".wav"):
        os.remove(os.path.join(prev, f))
        n += 1
print("ok: превью 02/03/04 обновлены; амбиентов удалено из папки прослушки:", n)
