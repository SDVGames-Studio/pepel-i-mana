# -*- coding: utf-8 -*-
"""v3.3.0-превью, правка баланса: инструменты имеют разную отдачу (RMS при
vel=1 отличается в ~20 раз), и я задавал vel «по смыслу» — контрабас
глушил всё (в зиме громче хора на 15 дБ, колокол тише на 34 дБ).

Здесь: целевой баланс каждой партии в дБ (0 = самая громкая), vel
вычисляется автоматически из измеренной отдачи инструмента.
Запуск: python -I tools/balance_seasons.py
"""
import importlib.util
import os
import sys

import numpy as np

HERE = os.path.abspath("tools")


def rms(fn):
    x = np.asarray(fn())
    return float(np.sqrt(np.mean(x ** 2)))


def make_vel(gain_fn, target_db, ref_db, ref_rms):
    """vel такой, чтобы партия встала на target_db относительно референса."""
    want = ref_rms * (10 ** ((target_db - ref_db) / 20.0))
    return want / max(1e-9, gain_fn)


if __name__ == "__main__":
    src = open(os.path.join(HERE, "make_seasons_pagan.py"), encoding="utf-8").read()
    head = src.split("# =============================================================================")[0]
    ns = {"__name__": "seasons", "__file__": os.path.join(HERE, "make_seasons_pagan.py")}
    exec(compile(head, "seasons_head", "exec"), ns)
    m = ns["midi2f"]

    # (партия, замер при vel=1) для каждого сезона
    probe = {
        "spring": {
            "gudok": lambda: ns["gudok"](m(38), 2.0, 1.0),
            "gusli": lambda: ns["ks_pluck"](m(62), 2.0, 1.0, damp=0.998, lp=4200, pick=0.4, course=False),
            "frame": lambda: ns["frame_drum"](1.0),
            "voice": lambda: ns["choir"](m(74), 1.0, 1.0, low=False),
            "zhaleika": lambda: ns["zhaleika"](m(62), 1.0, 1.0),
        },
        "summer": {
            "tribal": lambda: ns["tribal_drum"](1.0, pitch=92),
            "slap": lambda: ns["tribal_slap"](1.0),
            "gudok_b": lambda: ns["gudok_bowed"](m(33), 0.3, 1.0),
            "khomus": lambda: ns["khomus"](m(33), 1.0, 1.0),
            "zhaleika": lambda: ns["zhaleika"](m(69), 0.3, 1.0),
            "choir": lambda: ns["choir"](m(45), 1.0, 1.0, low=True),
            "shout": lambda: ns["shout"](1.0),
            "cb": lambda: ns["contrabass"](m(33), 1.0, 1.0),
        },
        "autumn": {
            "cello": lambda: ns["cello"](m(59), 1.0, 1.0),
            "guitar": lambda: ns["ks_pluck"](m(47), 2.4, 1.0, damp=0.9985, lp=2600, pick=0.45, course=False),
            "cb": lambda: ns["contrabass"](m(23), 3.0, 1.0),
            "bell": lambda: ns["bell2"](m(47), 6.0, 1.0),
            "kalyuka": lambda: ns["kalyuka"](m(74), 3.0, 1.0),
        },
        "winter": {
            "choir": lambda: ns["choir"](m(40), 3.0, 1.0, low=True),
            "cb": lambda: ns["contrabass"](m(16), 3.0, 1.0),
            "drum": lambda: ns["tribal_drum"](1.0, pitch=62, dur=0.55),
            "horn": lambda: ns["horn"](m(52), 3.0, 1.0),
            "bell": lambda: ns["bell2"](m(40), 8.0, 1.0),
        },
    }
    # целевой баланс, дБ (0 — самая громкая партия). Опирается на бриф.
    target = {
        "spring": {"voice": 0.0, "zhaleika": -5.0, "gusli": -8.0, "gudok": -12.0, "frame": -9.0},
        "summer": {"tribal": 0.0, "zhaleika": -3.0, "khomus": -6.0, "choir": -7.0,
                   "gudok_b": -8.0, "shout": -6.0, "slap": -9.0, "cb": -11.0},
        "autumn": {"cello": 0.0, "kalyuka": -6.0, "guitar": -9.0, "bell": -13.0, "cb": -14.0},
        "winter": {"choir": 0.0, "horn": -4.0, "drum": -5.0, "bell": -9.0, "cb": -10.0},
    }
    out = {}
    for season, parts in probe.items():
        r = {k: rms(fn) for k, fn in parts.items()}
        ref_key = max(target[season], key=target[season].get)
        ref_rms, ref_db = r[ref_key], target[season][ref_key]
        out[season] = {k: round(make_vel(r[k], target[season][k], ref_db, ref_rms), 4) for k in parts}
        print("=== %s (референс: %s, rms %.4f) ===" % (season, ref_key, ref_rms))
        for k in parts:
            print("   %-9s отдача rms %.4f  цель %+5.1f дБ  -> vel %.4f" % (
                k, r[k], target[season][k], out[season][k]))
    print()
    print("VEL =", repr(out))
