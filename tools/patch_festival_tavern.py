# -*- coding: utf-8 -*-
"""v3.1.3 праздник по референсу заказчика (DF «Tavern Song» — тавернная
пьют-песня): 144 BPM, ре-минор с доминантой, «ой-пах» (бас 1-3, аккорд
2-4), хлопки, перекличка фраз, балалаечные пробеги. Ночь/день (приняты)
сохраняются байт-в-байт: у праздника СВОЙ rng (frng), а глобальный
восстанавливается к состоянию после старого праздника (RNG_AFTER_FESTIVAL).
Запуск: python -I tools/patch_festival_tavern.py
"""
import io
import os

P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "tools", "make_music_v3.py")
s = io.open(P, encoding="utf-8", newline="").read()

RNG_AFTER_FESTIVAL = ('{"bit_generator": "PCG64", "state": {"state": '
    "221510228521353776148213599542369872737, "
    '"inc": 141175114031338290367143764666070095369}, "has_uint32": 0, '
    '"uinteger": 0}')

i_start = s.index("# ---------------------------------------------------------------- праздник")
i_end = s.index("# ---------------------------------------------------------------- ночь города")

NEW = r'''# ---------------------------------------------------------------- праздник
# v3.1.3 (референс заказчика: DF «Tavern Song» — тавернная пьют-песня):
# 144 BPM, ре-минор с доминантой Си-мажор, «ой-пах» (бас 1-3, аккорд 2-4),
# хлопки, цепкая перекличка фраз, балалаечные пробеги. Свой RNG (frng) —
# глобальный восстановлен к состоянию после старого праздника, ночь/день
# байт-в-байт.
BPM = 144
BAR = 4 * 60.0 / BPM
PROG = [
    ("D", [50, 53, 57]), ("C", [48, 52, 55]), ("B", [46, 53, 58]), ("A", [45, 49, 52]),
]
BASS = {"D": 38, "C": 36, "B": 34, "A": 33}
SCALE = [62, 63, 65, 67, 69, 70, 73, 74]   # ре-гармонический
frng = np.random.default_rng(4417)
state_save = rng.bit_generator.state
ev = []
total = 0.0
# фразы: (доля, индекс SCALE, длительность) — перекличка A A' B A A' B C A'
PH = {
    "A": [(0.0, 0, 0.3), (0.5, 2, 0.3), (1.0, 4, 0.35), (2.0, 3, 0.35), (3.0, 2, 0.35)],
    "A2": [(0.0, 0, 0.3), (0.5, 2, 0.3), (1.0, 4, 0.35), (2.0, 5, 0.35), (3.0, 4, 0.35)],
    "B": [(0.0, 7, 0.3), (0.5, 6, 0.3), (1.0, 4, 0.35), (2.0, 3, 0.3), (2.5, 2, 0.3),
          (3.0, 3, 0.35)],
    "C": [(0.0, 3, 0.35), (1.0, 2, 0.35), (2.0, 1, 0.35), (3.0, 0, 0.45)],
}
ORDER = ["A", "A2", "B", "A", "A2", "B", "C", "A2"]
for bar_i in range(32):
    i = bar_i % 4
    root, chord = PROG[i]
    t0 = bar_i * BAR
    total = t0 + BAR
    # «ой»: бас на 1 и 3
    ev.append((t0, ks_bass(midi2f(BASS[root]), BAR * 0.5, 0.6, damp=0.9965, pick=0.15), 0.0))
    ev.append((t0 + BAR / 2.0, ks_bass(midi2f(BASS[root] + 7), BAR * 0.5, 0.45,
            damp=0.9965, pick=0.15), 0.0))
    # «пах»: аккорд-щипок на 2 и 4
    for b in (1, 3):
        for j, m in enumerate(chord):
            ev.append((t0 + b * BAR / 4.0 + 0.015 * j, ks_pluck(midi2f(m + 12), 0.22,
                    0.3, damp=0.9925, lp=5200, pick=0.12), -0.25 + 0.25 * j))
    # хлопки на 2 и 4
    ev.append((t0 + BAR / 4.0, crack(0.3, 2800, 0.05), 0.3))
    ev.append((t0 + 3 * BAR / 4.0, crack(0.3, 2600, 0.05), -0.3))
    ev.append((t0, thump2(0.3), 0.0))
    # мелодия
    phrase = PH[ORDER[bar_i % 8]]
    for off, ni, dur in phrase:
        sig = ks_pluck(midi2f(SCALE[ni]), dur, float(frng.uniform(0.3, 0.4)),
                damp=0.9955, lp=6800, pick=0.2)
        tt = t0 + off * BAR / 4.0 + float(frng.uniform(-0.012, 0.012))
        ev.append((tt, sig, float(frng.uniform(-0.3, 0.3))))
    # балалаечный пробег на конце каждого 4-го такта
    if bar_i % 4 == 3:
        for k14, ni in enumerate((0, 2, 4, 6)):
            ev.append((t0 + (3 + k14 * 0.25) * BAR / 4.0,
                       ks_pluck(midi2f(SCALE[ni]), 0.22, 0.28, damp=0.994, lp=6800,
                               pick=0.12), 0.2 * np.sin(k14)))
render(os.path.join(MUS, "mus_festival_v3.wav"))
import json as _json
rng.bit_generator.state = _json.loads(RNG_AFTER_FESTIVAL)

'''
s = s[:i_start] + NEW + s[i_end:]

# убрать след инструментации (print RNG_STATE) если остался в других местах
s = s.replace("import json as _j\nprint(" + chr(34) + "RNG_STATE=" + chr(34)
              + " + _j.dumps(rng.bit_generator.state))\n", "")

io.open(P, "w", encoding="utf-8", newline="").write(s)
print("ok: праздник = тавернная пьют-песня, RNG восстановлен")
