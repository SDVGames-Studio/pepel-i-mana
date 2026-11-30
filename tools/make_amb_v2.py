# -*- coding: utf-8 -*-
"""АМБИЕНТЫ v2 (v3.1.9): все 5 лупов пересобраны из натуральных текстур.
Старые (tools/make_sounds.py, 14.11) были «денди»: amb_raid = hit_low
55/75 Гц (синт-синус) + wood_click 900 Гц — буквально «бум уб пш пш».

Здесь: шумовые текстуры с настоящими спектрами (ветер/листва/вода/гроза),
птицы — глиссандо-свисты, сверчки — импульсные пачки, бубён — мембрана.
Низкие синт-удары НЕ используются.
Выход: assets/audio/amb/*.wav (22050, моно, бесшовный луп).
Запуск: python -I tools/make_amb_v2.py
"""
import os
import wave

import numpy as np

SR = 22050
rng = np.random.default_rng(3119)
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "assets", "audio", "amb")


def fft_band(x, lo, hi, order=2.0):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1.0 / SR)
    H = 1.0 / (1.0 + (lo / np.maximum(f, 1.0)) ** order) / (1.0 + (f / hi) ** order)
    return np.fft.irfft(X * H, n=len(x))


def breath(n, rate, depth):
    t = np.arange(n) / SR
    return 1.0 - depth + depth * (0.5 + 0.5 * np.sin(2 * np.pi * rate * t + rng.uniform(0, 6.28)))


def loopable(x):
    """Бесшовный луп (crossfade): последние L сэмплов перекрываются
    с первыми L и УДАЛЯЮТСЯ — тогда сэмпл после конца = начало.
    Без удаления конец затухал в ноль, а начало было не нулевым:
    скачок на стыке каждые N секунд (щелчок)."""
    L = int(0.2 * SR)
    if len(x) <= 2 * L:
        return x
    # перекрытие: конец затухает, начало нарастает — их сумма становится
    # новым концом; первые L сэмплов (уже вошедшие в перекрытие) убираются
    fade_out = np.linspace(1.0, 0.0, L)
    fade_in = np.linspace(0.0, 1.0, L)
    overlap = x[-L:] * fade_out + x[:L] * fade_in
    return np.concatenate([x[L:-L], overlap])


def place(buf, t, sig, gain=1.0):
    i = int(t * SR)
    if i >= len(buf):
        return
    seg = sig[: len(buf) - i]
    buf[i:i + len(seg)] += seg * gain


def chirp(f0, f1, dur, vel, vib=0.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f0 * (f1 / f0) ** (t / dur)
    if vib:
        f = f * (1.0 + vib * np.sin(2 * np.pi * 28 * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    return vel * np.sin(ph) * np.sin(np.pi * t / dur) ** 2


def bird_call(vel=0.2):
    """Птица: 2-4 свиста с паузами."""
    out = []
    t = 0.0
    for k in range(rng.integers(2, 5)):
        f0 = rng.uniform(2300, 3600)
        d = rng.uniform(0.07, 0.13)
        out.append((t, chirp(f0, f0 * rng.uniform(1.2, 1.6), d, vel, vib=0.02)))
        t += d + rng.uniform(0.05, 0.14)
    return out


def raven(vel=0.16):
    """Ворон: низкое хриплое «кар» — шум + форманта."""
    n = int(0.32 * SR)
    t = np.arange(n) / SR
    f = rng.uniform(620, 760) * (1.0 - 0.15 * t / 0.32)
    src = rng.standard_normal(n) * 0.6 + np.sin(2 * np.pi * np.cumsum(f) / SR)
    x = fft_band(src, 400, 2400, 1.5) * np.exp(-t * 9) * (1 - np.exp(-t * 120))
    return vel * x / max(1e-9, np.max(np.abs(x)))


def leaf(dur, vel, fc):
    """Шелест листвы/травы: полосовой шум с бугристой огибающей."""
    n = int(dur * SR)
    x = fft_band(rng.standard_normal(n), fc * 0.45, fc * 1.8, 1.4)
    bumps = np.abs(np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) *
                 np.exp(-np.fft.rfftfreq(n, 1 / SR) / 7.0), n=n))
    x = x * (0.4 + 0.6 * bumps / max(1e-9, bumps.max()))
    x *= np.sin(np.pi * np.arange(n) / n) ** 1.5
    return vel * x / max(1e-9, np.max(np.abs(x)))


def cricket(vel=0.05):
    """Сверчок: пачка импульсов ~40 Гц на несущей ~4.5 кГц."""
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    pulses = (np.sin(2 * np.pi * 42 * t) > 0.75).astype(np.float32)
    pulses = np.convolve(pulses, np.exp(-np.arange(60) / 12.0), mode="same")
    x = pulses * np.sin(2 * np.pi * rng.uniform(4200, 4800) * t)
    return vel * x * np.sin(np.pi * t / 0.5) ** 1.2


def membrane(vel=0.5, pitch=92, dur=0.32):
    """Бубён: мембрана (тело с падением питча + звон обода + щелчок кожи)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * np.cumsum(pitch * np.exp(-t * 15) + pitch * 0.45) / SR) * np.exp(-t * 12)
    ring = 0.32 * np.sin(2 * np.pi * pitch * 2.1 * t) * np.exp(-t * 26)
    click = 0.28 * fft_band(rng.standard_normal(n), 600, 5000, 1.2) * np.exp(-t * 85)
    return vel * (body + ring + click)


def shaker(vel=0.07):
    """Погремушка/бубенцы: короткий металлический шелест."""
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    x = fft_band(rng.standard_normal(n), 3200, 9500, 1.3) * np.exp(-t * 42)
    return vel * x / max(1e-9, np.max(np.abs(x)))


def owl(vel=0.14):
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    f = rng.uniform(330, 390) * (1 + 0.03 * np.sin(2 * np.pi * 7 * t))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3.2) * (1 - np.exp(-t * 40))
    return vel * x


def finish(buf, name, peak=0.7):
    buf = loopable(buf)
    m = np.max(np.abs(buf))
    if m > 0:
        buf = buf * (peak / m)
    path = os.path.join(OUT, name + ".wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((buf * 32767).astype(np.int16).tobytes())
    print("ok:", name, "%.0fs" % (len(buf) / SR))


def silence(sec):
    return np.zeros(int(sec * SR))


# ---------------- день: ветер в листве, птицы, ворон, шелест травы ----------
def amb_day():
    D = 24.0
    b = silence(D)
    n = len(b)
    wind = fft_band(rng.standard_normal(n), 120, 900, 1.6)
    b += wind * breath(n, 0.05, 0.6) * 0.05
    for t in (2.5, 9.0, 15.5, 21.0):
        place(b, t, leaf(1.1, rng.uniform(0.05, 0.09), rng.uniform(900, 1500)))
    for t in (4.5, 12.5, 18.5):
        for tt, sig in bird_call(rng.uniform(0.12, 0.18)):
            place(b, t + tt, sig)
    place(b, 10.5, raven(0.2))
    place(b, 22.0, raven(0.13))
    return b


# ---------------- ночь: сверчки, сова, лёгкий ветер, вода ------------------
def amb_night():
    D = 24.0
    b = silence(D)
    n = len(b)
    b += fft_band(rng.standard_normal(n), 90, 600, 1.8) * breath(n, 0.04, 0.7) * 0.045
    for t in np.arange(0.3, D - 0.6, 0.55):
        if rng.uniform() < 0.82:
            place(b, t, cricket(rng.uniform(0.028, 0.05)))
    place(b, 6.5, owl(0.17))
    place(b, 7.4, owl(0.13))
    place(b, 17.2, owl(0.15))
    # далёкая вода: низкочастотный плёск
    water = fft_band(rng.standard_normal(n), 150, 1300, 1.3)
    wave_env = np.abs(fft_band(rng.standard_normal(n), 0.2, 1.6, 1.0))
    b += water * wave_env / max(1e-9, wave_env.max()) * 0.03
    return b


# ---------------- данж: капель, ветер в камне, низкий гул воздуха ----------
def amb_dungeon():
    D = 24.0
    b = silence(D)
    n = len(b)
    b += fft_band(rng.standard_normal(n), 30, 240, 2.2) * breath(n, 0.03, 0.5) * 0.11
    b += fft_band(rng.standard_normal(n), 200, 700, 2.0) * breath(n, 0.06, 0.8) * 0.03
    for t in sorted(rng.uniform(0.5, D - 0.5, 7)):
        n_d = int(0.16 * SR)
        td = np.arange(n_d) / SR
        f = rng.uniform(900, 1700)
        drop = np.sin(2 * np.pi * f * td * (1 + 0.6 * td)) * np.exp(-td * 34)
        place(b, t, drop * rng.uniform(0.05, 0.1))
        place(b, t + 0.19, drop * 0.035)   # эхо
    for t in (5.0, 14.0, 21.0):
        place(b, t, leaf(0.7, 0.035, 300))   # шорох в камне
    return b


# ---------------- гроза: дождь, ветер, дальний гром ------------------------
def amb_storm():
    D = 24.0
    b = silence(D)
    n = len(b)
    rain = fft_band(rng.standard_normal(n), 700, 9000, 1.1)
    b += rain * breath(n, 0.09, 0.35) * 0.12
    b += fft_band(rng.standard_normal(n), 80, 700, 1.5) * breath(n, 0.05, 0.8) * 0.09
    for t in (3.5, 13.0):
        n_t = int(2.8 * SR)
        tt = np.arange(n_t) / SR
        th = fft_band(rng.standard_normal(n_t), 25, 170, 2.0)
        th *= (1 - np.exp(-tt * 3.5)) * np.exp(-tt * 1.15)
        th *= 0.75 + 0.25 * np.sin(2 * np.pi * 1.7 * tt)
        place(b, t, th / max(1e-9, np.max(np.abs(th))) * rng.uniform(0.3, 0.42))
    return b


# ---------------- тревога: натуральный бубён + погремушка (без синт-ударов) --
def amb_raid():
    D = 12.0
    b = silence(D)
    pat = [(0.0, 0.95, 92), (0.75, 0.6, 88), (1.5, 0.8, 92), (2.25, 0.55, 86),
           (3.0, 0.7, 90), (3.5, 0.5, 86)]
    for bar in (0.0, 3.0, 6.0, 9.0):
        for at, v, p in pat:
            place(b, bar + at, membrane(v * 0.55, p))
        place(b, bar + 2.0, shaker(0.16))
        place(b, bar + 2.75, shaker(0.13))
    return b


os.makedirs(OUT, exist_ok=True)
finish(amb_day(), "amb_day", 0.55)
finish(amb_night(), "amb_night", 0.5)
finish(amb_dungeon(), "amb_dungeon", 0.6)
finish(amb_storm(), "amb_storm", 0.7)
finish(amb_raid(), "amb_raid", 0.7)
print("ГОТОВО — 5 амбиентов v2")
