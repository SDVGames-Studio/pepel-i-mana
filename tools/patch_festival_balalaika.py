# -*- coding: utf-8 -*-
"""v3.1.5 праздник v5 «Балалайка по-архиповски» (заказчик: «в славянском
стиле — балалаечка, славянские мотивы, посмотри примеры Архиповского»):
- мелодия = народный мотив «Коробейники» (public domain) в ре-миноре;
- фирменные приёмы: ТРЕМОЛО (длинные ноты = серия быстрых щипков
  16-ми, вел вниз-вверх), ДРОБЬ (перекличка двух струн 32-ми),
  ФЛАЖОЛЕТЫ (тонкий двухоктавный звон на концах фраз),
  балалаечные пробеги на переходах;
- аккомпанемент «ой-пах» сохранён (бас 1-3, аккорд 2-4, хлопки);
- тимбр балалайки-примы: яркий короткий KS (damp 0.994, pick 0.15).
Ночь/день байт-в-байт (frng + restore RNG_AFTER_FESTIVAL).
Запуск: python -I tools/patch_festival_balalaika.py
"""
import io
import os

P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "tools", "make_music_v3.py")
s = io.open(P, encoding="utf-8", newline="").read()

i_start = s.index("# ---------------------------------------------------------------- праздник")
i_end = s.index("# ---------------------------------------------------------------- ночь города")

NEW = r'''# ---------------------------------------------------------------- праздник
# v3.1.5 «Балалайка по-архиповски» (заказчик: славянский стиль, балалайка,
# мотивы; приёмы Архиповского — тремоло/дробь/пиццикато/флажолеты):
# мелодия = народная «Коробейники» в ре-миноре, длинные ноты — тремоло
# (серия щипков 16-ми, вел вниз-вверх), аккомпанемент «ой-пах», хлопки,
# дробь и пробеги на переходах, флажолеты на концах секций.
BPM = 144
BAR = 4 * 60.0 / BPM
PROG = [
    ("D", [50, 53, 57]), ("C", [48, 52, 55]), ("G", [43, 50, 55]), ("A", [45, 49, 52]),
]
BASS = {"D": 38, "C": 36, "G": 43, "A": 33}
frng = np.random.default_rng(7777)
state_save = rng.bit_generator.state
ev = []
total = 0.0


def bal_trem(f, eighths, vel=0.34):
    """Тремоло примы: длинная нота = серия щипков 16-ми, вел вниз-вверх,
    живой питч-джиттер ±3 цента."""
    n_strike = max(1, int(round(eighths * 2.0)))
    step = n_strike * SR / 22050.0
    for k in range(n_strike):
        f2 = f * 2 ** (float(frng.uniform(-3, 3)) / 1200.0)
        v = vel * (1.0 if k % 2 == 0 else 0.72) * float(frng.uniform(0.92, 1.08))
        ev.append((t0 + k * eighths * BAR / 8.0 / 2.0 + float(frng.uniform(-0.004, 0.004)),
                   ks_pluck(f2, 0.16, v, damp=0.994, lp=7000, pick=0.15),
                   float(frng.uniform(-0.25, 0.25))))


def bal_run(idx_from, idx_to, n, start_eighth, vel=0.28):
    """Пробег 16-ми по гамме (вверх или вниз)."""
    for k in range(n):
        ni = int(idx_from + (idx_to - idx_from) * k / max(1, n - 1))
        f = RUN_SCALE[ni]
        ev.append((t0 + (start_eighth + k) * BAR / 8.0 / 2.0,
                   ks_pluck(f, 0.15, vel * (1.0 - 0.3 * k / max(1, n)), damp=0.994,
                            lp=7000, pick=0.12), 0.25 * np.sin(k)))


def harmonic(f, dur=1.2, vel=0.16):
    """Флажолет: тонкий двух-трёхкратный звон (натуральный флажолет)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = (np.sin(2 * np.pi * f * 2.0 * t) + 0.25 * np.sin(2 * np.pi * f * 3.0 * t)) \
        * np.exp(-t * 3.2)
    return vel * fft_lp(out * env_ar(n, 0.01, dur * 0.6), 9000)


# «Коробейники» в ре-миноре: (стартовая восьмая, midi, длина в восьмых)
THEME_A = [
    [(0, 62, 4), (4, 57, 2), (6, 58, 2)],
    [(0, 60, 4), (4, 58, 2), (6, 57, 2)],
    [(0, 55, 4), (4, 55, 2), (6, 58, 2)],
    [(0, 62, 4), (4, 60, 4)],
    [(0, 57, 4), (4, 57, 2), (6, 58, 2)],
    [(0, 60, 4), (4, 58, 2), (6, 57, 2)],
    [(0, 55, 4), (4, 55, 2), (6, 58, 2)],
    [(0, 62, 2), (2, 60, 4), (6, 58, 2)],
]
THEME_B = [
    [(0, 62, 2), (2, 58, 2), (4, 60, 2), (6, 55, 2)],
    [(0, 58, 2), (2, 55, 2), (4, 54, 2), (6, 57, 2)],
    [(0, 62, 2), (2, 58, 2), (4, 60, 2), (6, 55, 2)],
    [(0, 58, 2), (2, 62, 2), (4, 67, 4)],
    [(0, 62, 2), (2, 58, 2), (4, 60, 2), (6, 55, 2)],
    [(0, 58, 2), (2, 55, 2), (4, 54, 2), (6, 57, 2)],
    [(0, 62, 2), (2, 58, 2), (4, 60, 2), (6, 55, 2)],
    [(0, 58, 2), (2, 62, 2), (4, 67, 4)],
]
CHORDS = [
    ("D", [50, 53, 57]), ("C", [48, 52, 55]), ("G", [43, 50, 55]), ("A", [45, 49, 52]),
    ("D", [50, 53, 57]), ("C", [48, 52, 55]), ("G", [43, 50, 55]), ("A", [45, 49, 52]),
]
BASSM = {"D": 38, "C": 36, "G": 43, "A": 33}
RUN_SCALE = [midi2f(62), midi2f(63), midi2f(65), midi2f(67), midi2f(69),
             midi2f(70), midi2f(73), midi2f(74)]
for bar_i in range(32):
    i = bar_i % 8
    root, chord = CHORDS[i]
    t0 = bar_i * BAR
    total = t0 + BAR
    # «ой-пах»
    ev.append((t0, ks_bass(midi2f(BASSM[root]), BAR * 0.5, 0.58, damp=0.9965,
            pick=0.15), 0.0))
    ev.append((t0 + BAR / 2.0, ks_bass(midi2f(BASSM[root] + 7), BAR * 0.5, 0.42,
            damp=0.9965, pick=0.15), 0.0))
    for b in (1, 3):
        for j, m in enumerate(chord):
            ev.append((t0 + b * BAR / 4.0 + 0.014 * j, ks_pluck(midi2f(m + 12), 0.2,
                    0.26, damp=0.9925, lp=5000, pick=0.12), -0.25 + 0.25 * j))
    ev.append((t0 + BAR / 4.0, crack(0.26, 2800, 0.05), 0.3))
    ev.append((t0 + 3 * BAR / 4.0, crack(0.26, 2600, 0.05), -0.3))
    ev.append((t0, thump2(0.26), 0.0))
    # мелодия: тремоло на каждой ноте мотива
    theme = THEME_A if bar_i < 16 else THEME_B
    if bar_i % 16 >= 8:
        theme = theme  # повтор — тремоло варьируется вел/джиттером frng
    for start_e, midi_n, len_e in theme[bar_i % 8]:
        bal_trem(midi2f(midi_n), len_e, 0.34)
    # флажолет на конце 4-го и 12-го тактов
    if bar_i % 8 == 3:
        ev.append((t0 + BAR * 0.9, harmonic(midi2f(74), 1.4, 0.14), 0.25))
    if bar_i % 16 == 11:
        ev.append((t0 + BAR * 0.9, harmonic(midi2f(79), 1.4, 0.14), -0.25))
    # дробь (перекличка двух струн 32-ми) — последний такт каждой восьмёрки
    if bar_i % 8 == 7:
        for k15 in range(8):
            f_drum = midi2f(62) if k15 % 2 == 0 else midi2f(57)
            ev.append((t0 + (7 + k15 * 0.5) * BAR / 8.0 / 2.0,
                       ks_pluck(f_drum, 0.1, 0.24, damp=0.994, lp=6800, pick=0.12),
                       0.2 if k15 % 2 == 0 else -0.2))
    # пробег вверх при переходе между секциями
    if bar_i == 7 or bar_i == 23:
        bal_run(0, 7, 8, 4.0)
    if bar_i == 15 or bar_i == 31:
        bal_run(7, 0, 8, 4.0)
render(os.path.join(MUS, "mus_festival_v3.wav"))
rng.bit_generator.state = RNG_AFTER_FESTIVAL

'''
s = s[:i_start] + NEW + s[i_end:]

io.open(P, "w", encoding="utf-8", newline="").write(s)
print("ok: праздник v5 — балалайка по-архиповски (Коробейники, тремоло, дробь, флажолеты)")
