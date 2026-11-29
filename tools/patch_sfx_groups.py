# -*- coding: utf-8 -*-
"""v3.1.4 SFX-группы «гармонично с музыкой»: переопределение в КОНЦЕ файла —
поздняя запись в dict перекрывает старую, ничего не вырезаем.
Запуск: python -I tools/patch_sfx_groups.py
"""
import io
import os

P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "tools", "make_sfx_v3.py")
s = io.open(P, encoding="utf-8", newline="").read()

OVERRIDE = r'''

# --- v3.1.4: группы действий в тембре музыки (KS + мембрана + било) ---
# переопределяют ранние лямбды (поздняя запись в dict побеждает).

def wood_knock(f0=180.0, vel=0.8, dur=0.2):
    """Дерево: низкий KS-кнок + щепная трещота + резонанс корпуса."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * f0 * t * (1.0 - 0.06 * t)) * np.exp(-t * 26)
    ring = 0.3 * np.sin(2 * np.pi * f0 * 2.7 * t) * np.exp(-t * 40)
    return vel * fft_lp((body + ring + 0.2 * rng.standard_normal(n) * np.exp(-t * 70))
                        * env_ar(n, 0.002, dur * 0.6), 2200)


def anvil_ping(f0=920.0, vel=0.7, dur=0.28):
    """Металл молота: яркий KS-звон + гармоника + глухой тычок."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    ring = (np.sin(2 * np.pi * f0 * t) + 0.5 * np.sin(2 * np.pi * f0 * 2.76 * t)) \
        * np.exp(-t * 18)
    return vel * fft_lp((ring * env_ar(n, 0.001, dur * 0.7)
                         + 0.4 * mem(1.0, pitch=85, drop=22, dur=dur)), 8000)


def spell_ping(f0, vel=0.4, dur=0.4, det=1.002):
    """Магия: KS-звон с биением пары (живой шиммер) + искристый верх."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    sh = np.sin(2 * np.pi * f0 * 3.0 * t) * np.exp(-t * 9) * 0.2
    return vel * fft_lp(ks(f0, dur, 1.0, damp=0.9975, lp=9000, pick=0.2)
                        + 0.4 * ks(f0 * det, dur, 0.6, damp=0.9975, lp=9000, pick=0.2)
                        + sh * env_ar(n, 0.01, dur * 0.6), 9000)


GEN["build_done"] = lambda: seq([(0.0, wood_knock(170, 0.85) + crack(0.4, 2400, 0.04)),
        (0.14, wood_knock(170, 0.9) + crack(0.5, 2600, 0.04)),
        (0.3, wood_knock(215, 0.75) + crack(0.4, 2000, 0.04)),
        (0.42, spell_ping(midi2f(91), 0.22, 0.5))], 0.95)
for i, (f0, v0, w) in enumerate(((150, 0.85, 2100), (172, 0.9, 2400), (132, 0.8, 1800))):
    GEN["chop" if i == 0 else "chop_%d" % (i + 1)] = (lambda f0=f0, v0=v0, w=w: seq(
        [(0.0, crack(v0 * 0.7, w, 0.05)),
         (0.015, wood_knock(f0, v0, 0.22)),
         (0.09, crack(v0 * 0.35, w * 0.8, 0.05))], 0.34))
for i, (f0, v0) in enumerate(((880, 0.75), (975, 0.8), (830, 0.7))):
    GEN["hammer" if i == 0 else "hammer_%d" % (i + 1)] = (lambda f0=f0, v0=v0: seq(
        [(0.0, crack(0.5, 5000, 0.025)),
         (0.01, anvil_ping(f0, v0)),
         (0.06, crack(0.25, 3000, 0.04))], 0.36))
for i, v0 in enumerate((0.95, 0.85, 0.9)):
    GEN["mine" if i == 0 else "mine_%d" % (i + 1)] = (lambda v0=v0, i=i: seq(
        [(0.0, crack(v0, 3600 + i * 200, 0.05)),
         (0.0, mem(v0 * 0.4, pitch=64, drop=20, dur=0.18)),
         (0.06 + i * 0.01, crack(v0 * 0.5, 2400, 0.05)),
         (0.13, crack(v0 * 0.35, 1900, 0.05))], 0.34))
GEN["tree_fall"] = lambda: seq([(0.0, crack(0.7, 2200, 0.07)),
        (0.12, crack(0.75, 1900, 0.08)),
        (0.24, sweep(0.85, 1600, 160, 0.8)),
        (0.92, mem(1.0, pitch=52, drop=15, dur=0.5)),
        (0.95, crack(0.85, 1400, 0.14)),
        (1.1, wood_knock(120, 0.7, 0.3)),
        (1.25, crack(0.4, 1000, 0.1))], 1.6)
GEN["hit"] = lambda: seq([(0, mem(1.0, pitch=88, drop=16, dur=0.28)),
        (0, crack(0.55, 3400, 0.045)),
        (0.02, ks(midi2f(45), 0.18, 0.4, damp=0.99, lp=2600, pick=0.3))], 0.4)
GEN["hero_hurt"] = lambda: seq([(0, mem(0.95, pitch=66, drop=18, dur=0.35)),
        (0, crack(0.45, 1700, 0.09)),
        (0.03, ks(midi2f(39), 0.3, 0.5, damp=0.992, lp=1900, pick=0.35))], 0.5)
GEN["swing"] = lambda: seq([(0, sweep(0.2, 1300, 320, 0.6)),
        (0.02, crack(0.18, 2600, 0.03))], 0.3)
GEN["enemy_die"] = lambda: seq([(0, crack(0.7, 2600, 0.09)),
        (0.04, sweep(0.45, 1700, 190, 0.7)),
        (0.28, mem(0.55, pitch=58, drop=20, dur=0.3)),
        (0.3, wood_knock(140, 0.4, 0.2))], 0.7)
GEN["boss_roar"] = lambda: seq([(0, mem(1.0, pitch=50, drop=9, dur=0.95)),
        (0.04, sweep(0.9, 850, 140, 0.8)),
        (0.4, crack(0.5, 900, 0.22)),
        (0.55, ks(midi2f(33), 0.5, 0.5, damp=0.992, lp=1400, pick=0.4))], 1.15)
GEN["spell_light"] = lambda: seq([(0.00, spell_ping(midi2f(96), 0.5, 0.45)),
        (0.05, spell_ping(midi2f(100), 0.45, 0.45)),
        (0.10, spell_ping(midi2f(103), 0.4, 0.5)),
        (0.15, sweep(0.25, 2600, 5200, 0.3))], 0.65)
GEN["spell_nature"] = lambda: seq([(0, crack(0.28, 1400, 0.12)),
        (0.04, spell_ping(midi2f(67), 0.4, 0.55, det=1.004)),
        (0.10, spell_ping(midi2f(74), 0.3, 0.5, det=0.997)),
        (0.16, crack(0.2, 1200, 0.1))], 0.75)
GEN["spell_wild"] = lambda: seq([(0, sweep(0.3, 380, 2100, 0.45)),
        (0.08, spell_ping(midi2f(63), 0.45, 0.6, det=1.005)),
        (0.14, spell_ping(midi2f(70), 0.3, 0.5, det=0.996))], 0.8)
GEN["spell_forbidden"] = lambda: seq([(0, sweep(0.4, 2100, 230, 0.5)),
        (0.06, spell_ping(midi2f(51), 0.45, 0.7, det=1.006)),
        (0.12, spell_ping(midi2f(54), 0.3, 0.6, det=0.994))], 0.85)
GEN["rune"] = lambda: seq([(0, spell_ping(midi2f(57), 0.5, 1.0, det=1.003)),
        (0.09, spell_ping(midi2f(64), 0.4, 0.9, det=0.997)),
        (0.18, bell(midi2f(69), 1.6, 0.22))], 1.8)
GEN["fanfare"] = lambda: seq([(0.0 * i, ks(midi2f(72 + i * 4), 0.4, 0.55, damp=0.995,
        lp=7000, pick=0.22)) for i in range(4)] + [(0.4, mem(0.5))], 0.9)
'''

anchor = "os.makedirs(OUT, exist_ok=True)"
assert s.count(anchor) == 1
s = s.replace(anchor, OVERRIDE.strip() + "\n\n" + anchor)
io.open(P, "w", encoding="utf-8", newline="").write(s)
print("ok: переопределения в конце файла")
