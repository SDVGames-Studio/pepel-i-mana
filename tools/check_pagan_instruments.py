# -*- coding: utf-8 -*-
"""Проверка инструментов pagan_instruments.py: каждый звучит, не тишина,
не клиппинг, основной тон там, где ожидается. Запуск:
python -I tools/check_pagan_instruments.py
"""
import importlib.util
import os
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.dirname(HERE)
sys.path.insert(0, HERE)

SR = 44100


def fft_lp(x, fc, order=3.0):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1.0 / SR)
    return np.fft.irfft(X / (1.0 + (f / max(60.0, fc)) ** order), n=len(x))


def env_ar(n, atk, rel):
    e = np.ones(n)
    a = min(n, max(1, int(atk * SR)))
    r = min(n - a, max(1, int(rel * SR)))
    e[:a] = np.linspace(0, 1, a) ** 2
    e[-r:] *= np.linspace(1, 0, r) ** 1.3
    return e


def ks_pluck(f, dur, vel=1.0, **kw):
    n = int(dur * SR)
    return vel * np.sin(2 * np.pi * f * np.arange(n) / SR) * np.exp(-np.arange(n) / SR * 3)


def ks_bass(f, dur, vel=1.0, **kw):
    return ks_pluck(f, dur, vel)


def bell2(*a, **k):
    return ks_pluck(a[0], a[1])


class _RNG:
    def __init__(self):
        self.g = np.random.default_rng(1)

    def standard_normal(self, n):
        return self.g.standard_normal(n)

    def uniform(self, a, b):
        return self.g.uniform(a, b)


def midi2f(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


spec = importlib.util.spec_from_file_location(
    "pagan", os.path.join(HERE, "pagan_instruments.py"))
mod = importlib.util.module_from_spec(spec)
mod.__dict__.update(SR=SR, rng=_RNG(), fft_lp=fft_lp, env_ar=env_ar,
                    ks_pluck=ks_pluck, ks_bass=ks_bass, bell2=bell2, midi2f=midi2f)
spec.loader.exec_module(mod)

TESTS = [
    ("zhaleika",    lambda: mod.zhaleika(midi2f(74), 1.0, 0.5),          580),
    ("horn",        lambda: mod.horn(midi2f(52), 1.5, 0.5),              160),
    ("kalyuka",     lambda: mod.kalyuka(midi2f(67), 1.2, 0.4),           400),
    ("khomus",      lambda: mod.khomus(midi2f(45), 1.0, 0.5),           440),   # пик на обертонах, f0=110 проверяется ниже
    ("gudok_bowed", lambda: mod.gudok_bowed(midi2f(57), 1.2, 0.5),       220),
    ("cello",       lambda: mod.cello(midi2f(48), 1.5, 0.5),             130),
    ("contrabass",  lambda: mod.contrabass(midi2f(36), 2.0, 0.6),        65),
    ("choir low",   lambda: mod.choir(midi2f(45), 2.0, 0.4, True),       110),
    ("choir high",  lambda: mod.choir(midi2f(81), 1.5, 0.3, False),      880),
    ("shout",       lambda: mod.shout(0.5),                             700),
    ("frame_drum",  lambda: mod.frame_drum(0.4),                         85),
    ("tribal_drum", lambda: mod.tribal_drum(0.6),                        72),
    ("tribal_slap", lambda: mod.tribal_slap(0.4),                      1200),
]

print("%-13s %6s %6s %8s %9s  %s" % ("инструмент", "длит", "пик", "rms", "тон", "вердикт"))
ok_all = True
for name, fn, want in TESTS:
    x = np.asarray(fn(), dtype=np.float64)
    n = len(x)
    X = np.abs(np.fft.rfft(x))
    f = np.fft.rfftfreq(n, 1.0 / SR)
    peak = float(np.max(np.abs(x))) if n else 0.0
    rms = float(np.sqrt(np.mean(x ** 2))) if n else 0.0
    tone = float(f[np.argmax(X)]) if n else 0.0
    # вердикт
    bad = []
    if n < 100:
        bad.append("слишком короткий")
    if peak < 0.05:
        bad.append("ТИШИНА")
    if peak > 1.0:
        bad.append("КЛИППИНГ")
    if n and rms / max(peak, 1e-9) < 0.01:
        bad.append("щелчок, не тон")
    ratio = tone / max(1.0, want)
    if not (0.5 <= ratio <= 4.0):
        bad.append("тон не там (ждём ~%d)" % want)
    if not np.all(np.isfinite(x)):
        bad.append("NaN")
    # варган: основной тон языка обязан присутствовать (гул) — не тише -6 дБ
    if name == "khomus" and n:
        m0 = (f >= 104) & (f <= 116)
        l0 = 20 * np.log10(X[m0].max() / X.max() + 1e-12)
        if l0 < -6.0:
            bad.append("нет гула языка (%.1f дБ)" % l0)
    ok_all = ok_all and not bad
    print("%-13s %5.2fs %6.2f %8.4f %7.0fГц  %s" % (
        name, n / SR, peak, rms, tone, "ок" if not bad else "; ".join(bad)))
print("\nИТОГ:", "все инструменты в норме" if ok_all else "ЕСТЬ ПРОБЛЕМЫ")
