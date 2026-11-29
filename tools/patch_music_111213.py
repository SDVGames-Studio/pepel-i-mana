# -*- coding: utf-8 -*-
"""v3.1.2 (фидбек: «11.12.13 песни плохо получились»): диагностика —
11 и 13 играли мелодию СТАРЫМ аддитивным pluck (тот самый «одна клавиша»),
ночь была пустой. Все три переписаны: мелодии — ks_pluck, фактура ровнее.
Принятые треки не тронуты (блоки последние, rng-порядок цел).
Запуск: python -I tools/patch_music_111213.py
"""
import io
import os

P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "tools", "make_music_v3.py")
s = io.open(P, encoding="utf-8", newline="").read()

i_start = s.index("# ---------------------------------------------------------------- праздник")
marker_end = 'print("ГОТОВО — 13 треков в assets/audio/music/")'
i_end = s.index(marker_end)

NEW = r'''# ---------------------------------------------------------------- праздник
# v3.1.2: мелодия KS (старый аддитив был «одной клавишей»), «ои-ой»
# аккордный подголосок тише и короче, риф живее.
BPM = 100
BAR = 4 * 60.0 / BPM
PROG = [
    ("C", [48, 52, 55]), ("F", [41, 48, 53]), ("G", [43, 47, 50]), ("C", [48, 52, 55]),
    ("Am", [45, 52, 57]), ("F", [41, 48, 53]), ("G", [43, 47, 50]), ("C", [48, 52, 55]),
]
BASS = {"C": 36, "F": 41, "G": 43, "Am": 33}
SCALE = [72, 74, 76, 79, 81, 84]
FEST = [
    (0.0, 0, 0.5, 0.36), (0.5, 1, 0.45, 0.3), (1.0, 2, 0.45, 0.34), (2.0, 3, 0.5, 0.36),
    (3.0, 2, 0.45, 0.3), (3.5, 1, 0.45, 0.28),
    (0.0, 2, 0.45, 0.34), (1.0, 3, 0.45, 0.3), (2.0, 4, 0.5, 0.36), (3.5, 3, 0.45, 0.28),
    (0.5, 3, 0.45, 0.3), (1.5, 2, 0.45, 0.3), (2.5, 1, 0.45, 0.3), (3.0, 0, 0.6, 0.36),
    (0.0, 4, 0.5, 0.36), (1.5, 3, 0.45, 0.3), (2.0, 2, 0.45, 0.3), (3.5, 2, 0.45, 0.28),
    (0.0, 5, 0.6, 0.38), (2.0, 4, 0.5, 0.32), (3.0, 3, 0.45, 0.3),
    (0.5, 2, 0.45, 0.3), (1.5, 3, 0.45, 0.3), (2.5, 4, 0.5, 0.36), (3.0, 5, 0.6, 0.38),
]
ev = []
total = 0.0
for cycle in range(3):
    for i, (root, chord) in enumerate(PROG):
        t0 = (cycle * len(PROG) + i) * BAR
        total = t0 + BAR
        ev.append((t0, ks_bass(midi2f(BASS[root]), BAR * 0.5, 0.55, damp=0.9965, pick=0.2), 0.0))
        ev.append((t0 + BAR / 2.0, ks_bass(midi2f(BASS[root] + 12), BAR * 0.45, 0.4,
                damp=0.9965, pick=0.2), 0.0))
        for b in range(2):
            ev.append((t0 + b * BAR / 2.0, thump2(0.24), 0.0))
        for b in range(8):
            if b % 2 == 1:
                ev.append((t0 + b * BAR / 8.0, tick(0.06), 0.4 if b < 4 else -0.4))
        # подголосок: короткий аккордный штрих на слабую долю, тихо
        for j, m in enumerate(chord):
            ev.append((t0 + BAR / 2.0 + 0.02 * j, ks_pluck(midi2f(m + 12), 0.25, 0.18,
                    damp=0.993, lp=4800, pick=0.15), -0.2 + 0.2 * j))
        k11 = (cycle * len(PROG) + i) % len(FEST)
        for off, ni, dur, vel in FEST[k11 * 4: k11 * 4 + 4]:
            sig = ks_pluck(midi2f(SCALE[ni]), dur, vel, damp=0.995, lp=6500, pick=0.3)
            tt = t0 + off * BAR / 4.0 + float(rng.uniform(-0.01, 0.01))
            ev.append((tt, sig, float(rng.uniform(-0.3, 0.3))))
render(os.path.join(MUS, "mus_festival_v3.wav"))

# ---------------------------------------------------------------- ночь города
# v3.1.2: ночь была пустой — добавлены второе держание, тихий перебор
# и эхо-высокая; темп и мягкость сохранены.
BPM = 60
BAR = 4 * 60.0 / BPM
PROG = [
    ("Am", [45, 52, 57]), ("F", [53, 57, 60]), ("C", [48, 52, 55]), ("G", [55, 59, 62]),
]
BASS = {"Am": 33, "F": 41, "C": 36, "G": 43}
SCALE = [69, 72, 76, 79, 81]
NIGHT_M = [
    (1.0, 0), (2.0, 2), (1.0, 4), (2.5, 3),
    (0.5, 1), (1.0, 4), (2.0, 5), (3.0, 2),
    (1.0, 2), (2.5, 3), (0.5, 4), (2.0, 1),
    (1.0, 4), (2.0, 5), (3.0, 3),
]
ev = []
total = 0.0
for cycle in range(2):
    for i, (root, chord) in enumerate(PROG):
        t0 = (cycle * len(PROG) + i) * BAR
        total = t0 + BAR
        ev.append((t0, ks_bass(midi2f(BASS[root]), BAR * 1.4, 0.55), 0.0))
        # держание: основной аккорд + терция сверху (второй голос)
        for j, m in enumerate(chord):
            ev.append((t0 + 0.09 * j, ks_pluck(midi2f(m), BAR * 1.7 - 0.09 * j, 0.26,
                    damp=0.9985, lp=2600, pick=0.45), -0.3 + 0.3 * j))
            ev.append((t0 + 0.15 + 0.09 * j, ks_pluck(midi2f(m + 12), BAR * 1.5 - 0.15 * j,
                    0.14, damp=0.998, lp=3600, pick=0.45), 0.35 - 0.25 * j))
        # тихий перебор половинными долями — ночь дышит
        arp_bar(ev, t0, chord, BAR, 0.08, wide=0.35, up=(i % 2 == 0))
        k12 = (cycle * len(PROG) + i) % len(NIGHT_M)
        off, ni = NIGHT_M[k12]
        sig = ks_pluck(midi2f(SCALE[ni]), 2.4, 0.24, damp=0.997, lp=4800, pick=0.45)
        tt = t0 + off * BAR / 4.0 + float(rng.uniform(-0.015, 0.015))
        pan = float(rng.uniform(-0.3, 0.3))
        ev.append((tt, sig, pan))
        ev.append((tt + 0.011, sig * 0.35, -pan))
render(os.path.join(MUS, "mus_city_night_v3.wav"))

# ---------------------------------------------------------------- день города
# v3.1.2: убран аддитивный pluck и мешанина слоёв — ровная KS-фактура:
# бас, держание, перебор, одна ясная мелодия.
BPM = 80
BAR = 4 * 60.0 / BPM
PROG = [
    ("C", [48, 52, 55]), ("G", [55, 59, 62]), ("Am", [45, 52, 57]), ("F", [53, 57, 60]),
]
BASS = {"C": 36, "G": 43, "Am": 33, "F": 41}
SCALE = [72, 74, 76, 79, 81, 84]
DAY_M = [
    (0.0, 0, 0.9, 0.32), (1.0, 1, 0.8, 0.28), (2.0, 2, 1.0, 0.32), (3.0, 1, 0.8, 0.28),
    (0.5, 2, 0.8, 0.28), (2.0, 3, 1.0, 0.32),
    (0.0, 3, 0.9, 0.32), (1.5, 4, 0.8, 0.28), (2.5, 3, 1.0, 0.32),
    (0.0, 2, 0.9, 0.3), (1.0, 3, 0.8, 0.28), (3.0, 2, 1.0, 0.3),
    (0.5, 4, 0.9, 0.32), (2.0, 5, 1.0, 0.34),
    (0.0, 3, 0.9, 0.3), (1.5, 2, 0.8, 0.28), (3.0, 1, 1.0, 0.3),
    (0.0, 5, 1.2, 0.34), (2.5, 4, 0.9, 0.3),
]
ev = []
total = 0.0
for cycle in range(2):
    for i, (root, chord) in enumerate(PROG):
        t0 = (cycle * len(PROG) + i) * BAR
        total = t0 + BAR
        ev.append((t0, ks_bass(midi2f(BASS[root]), BAR * 1.2, 0.55, damp=0.997, pick=0.2), 0.0))
        for j, m in enumerate(chord):
            ev.append((t0 + 0.08 * j, ks_pluck(midi2f(m + 12), BAR * 1.25 - 0.08 * j, 0.24,
                    damp=0.996, lp=4200, pick=0.4), -0.3 + 0.3 * j))
        arp_bar(ev, t0, chord, BAR, 0.14, wide=0.4, up=(i % 2 == 0))
        k13 = (cycle * len(PROG) + i) % len(DAY_M)
        off, ni, dur, vel = DAY_M[k13]
        sig = ks_pluck(midi2f(SCALE[ni]), dur, vel, damp=0.9955, lp=6000, pick=0.3)
        tt = t0 + off * BAR / 4.0 + float(rng.uniform(-0.015, 0.015))
        pan = float(rng.uniform(-0.3, 0.3))
        ev.append((tt, sig, pan))
        ev.append((tt + 0.011, sig * 0.38, -pan))
render(os.path.join(MUS, "mus_city_day_v3.wav"))

'''
s = s[:i_start] + NEW + s[i_end:]
io.open(P, "w", encoding="utf-8", newline="").write(s)
print("ok: 11/12/13 переписаны на KS-фактуру")
