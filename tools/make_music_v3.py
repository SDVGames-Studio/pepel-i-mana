# -*- coding: utf-8 -*-
"""МУЗЫКА v3 (бриф заказчика: «не денди 1992» — пэды/реверб/минор,
инструментальные тембры). Чистый numpy: additive pluck (гусли),
мягкие пэды с детюном и LFO, дрон-бас, Frame-drum, FFT-фильтры,
свёрточный реверб (шумовой IR), стерео-широта.

Рендер на ПРИЁМКУ (2 файла, build/audio_preview — вне git):
  mus_menu_v3.wav          — главное меню: тёмный фолк, ля-минор
  mus_city_spring_v3.wav   — город, весна: ре-дорий, светлее

Запуск: python -I tools/make_music_v3.py
"""
import os
import wave

import numpy as np

SR = 44100
rng = np.random.default_rng(20261128)


def midi2f(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def fft_lp(x, fc, order=3.0):
    """Мягкий lowpass через спектр (векторно, без IIR-циклов)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1.0 / SR)
    H = 1.0 / (1.0 + (f / max(80.0, fc)) ** order)
    return np.fft.irfft(X * H, n=len(x))


def env_ar(n, atk, rel):
    e = np.ones(n)
    a = min(n, int(atk * SR))
    r = min(n - a, int(rel * SR))
    if a > 0:
        e[:a] = np.linspace(0, 1, a) ** 2
    if r > 0:
        e[-r:] *= np.linspace(1, 0, r) ** 1.4
    return e


def pluck(f, dur, vel=1.0):
    """Ясная щипковая струна (сантур/гусли): один когерентный голос,
    выровненные фазы, жёсткость струны даёт блеск без биений;
    живость — атака и стерео-дубль, ноты не «выскакивают»."""
    vel = vel * float(rng.uniform(0.9, 1.1))
    f = f * 2 ** (float(rng.uniform(-3, 3)) / 1200.0)
    dur = dur * float(rng.uniform(0.94, 1.1))
    n = int(dur * SR)
    t = np.arange(n) / SR
    bright = min(1.0, 0.55 + vel * 0.6)
    out = np.zeros(n)
    for k in range(1, 13):
        amp = (1.0 / k ** 1.3) * (bright ** (k - 1))
        fk = f * k * (1.0 + 0.0004 * k * k)   # жёсткость струны
        out += amp * np.sin(2 * np.pi * fk * t) * np.exp(-t * (2.2 + 1.5 * k ** 0.65))
    out += 0.07 * rng.standard_normal(n) * np.exp(-t * 90)
    return vel * out * 0.4


def arp_bar(events, t0, chord, BAR, vel, wide=0.5, up=True):
    """Перебор гуслей: 8 струн за такт по аккорду, соседние внахлёст
    (хвост 2.2с), чередование панорамы — в любой момент звенят 3-4 струны."""
    tones = [chord[0], chord[1], chord[2], chord[2] + 12]
    order = tones + tones[::-1][1:-1] if False else (tones + tones[1:3])
    seq = order[:8]
    while len(seq) < 8:
        seq.append(tones[len(seq) % len(tones)])
    if not up:
        seq = seq[::-1]
    for k, m in enumerate(seq):
        events.append((t0 + k * BAR / 8.0 + float(rng.uniform(-0.012, 0.012)),
                       ks_pluck(midi2f(m), 2.2, vel * float(rng.uniform(0.85, 1.15)),
                                damp=0.998, lp=5200, pick=0.3, course=False),
                       (-wide if k % 2 == 0 else wide) * float(rng.uniform(0.7, 1.0))))

def gudok(f, dur, vel=0.8):
    """Гудок (низкая волынка/гудок гуслей) — натуральный аналог старого
    синтетического drone(): Karplus-Strong по низкой струне с очень медленным
    спадом + деревянный корпус + лёгкое дыхание. Без «бум уб» — это тон, а не
    удар."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = ks_pluck(f, dur, 1.0, damp=0.9994, lp=1500, pick=0.42, course=True)
    # дыхание: медленная волна громкости (как меха)
    out *= 0.82 + 0.18 * np.sin(2 * np.pi * 0.11 * t + f * 0.01)
    # мягкая атака — гудок не «стартует», а НАСТУПАЕТ
    out *= env_ar(n, min(0.9, dur * 0.22), min(1.4, dur * 0.3))
    return vel * fft_lp(out, 900)


def pad_voice(f, dur, vel=1.0):
    """Струнный хор (натуральный аналог старой синт. подушки): три
    KS-струны внахлёст, расстроенные на центы, мягкая атака — «гнездо»
    звука, а не сумма синусов. Дыхание — медленной волной."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for det, a in ((-7.0, 0.7), (0.0, 1.0), (6.0, 0.7)):
        out += a * ks_pluck(f * 2 ** (det / 1200.0), dur, 1.0,
                damp=0.9991, lp=2600, pick=0.45, course=False)[:n]
    out /= 2.4
    out *= 0.86 + 0.14 * np.sin(2 * np.pi * 0.09 * t + f * 0.01)
    return vel * fft_lp(out * env_ar(n, min(1.6, dur * 0.3), min(2.0, dur * 0.36)), 3200)


def drone(f, dur, vel=0.8):
    """Дрон-бас: корень + субоктава, медленное дыхание."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    v = np.sin(2 * np.pi * f * t) \
        + (0.62 * np.sin(2 * np.pi * f * 0.5 * t + 0.4) if f >= 48.0 else 0.0) \
        + 0.22 * np.sin(2 * np.pi * f * 2.0 * t + 1.1)
    v *= 0.86 + 0.14 * np.sin(2 * np.pi * 0.07 * t)
    return vel * fft_lp(v * env_ar(n, 2.2, 2.4), 700) / 1.7


def thump(vel=0.5):
    """Обрядовый барабан: низкий удар с падением питча."""
    n = int(0.3 * SR)
    t = np.arange(n) / SR
    f = 92 * np.exp(-t * 16) + 42
    v = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 15)
    v += 0.28 * rng.standard_normal(n) * np.exp(-t * 80)
    return vel * fft_lp(v, 900)


def tick(vel=0.08):
    n = int(0.06 * SR)
    v = rng.standard_normal(n) * np.exp(-np.arange(n) / (SR * 0.009))
    return vel * fft_lp(fft_lp(v, 7000, 1.2), 2500, 0.8)


def chirp(f0, f1, dur=0.09, vel=0.10):
    """Птица: короткий глиссандо-свист."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f0 * (f1 / f0) ** (t / dur)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return vel * np.sin(ph) * np.sin(np.pi * t / dur) ** 2


def bell(f, dur, vel=0.3):
    """Било/колокол: негармоничные партии (реальный профиль колокола),
    долгий холодный спад — тяжесть зимнего периода."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for ratio, a in ((0.5, 0.4), (1.0, 1.0), (2.4, 0.45), (3.0, 0.22), (4.2, 0.1)):
        out += a * np.sin(2 * np.pi * f * ratio * t + float(rng.uniform(0, 6.28))) \
            * np.exp(-t * (1.4 + ratio * 0.55))
    return vel * fft_lp(out * env_ar(n, 0.004, dur * 0.7), 3400)


def ks_pluck(f, dur, vel=1.0, damp=0.996, lp=8000, pick=0.15, course=True):
    """Балалайка-прима (Karplus-Strong): ДВОЙНОЙ СТРОЙ — пара расстроенных
    струн (второй слой на N+1 период, живой хорус-звон), деревянный
    резонанс корпуса (низкий оверлей), яркий щипок у подставки."""
    N = max(2, int(SR / f))
    exc = rng.standard_normal(N)
    exc = fft_lp(exc, min(f * 6.0, lp))
    d = max(1, int(N * pick))
    exc[d:] -= exc[:-d] * 0.4
    exc[:d] *= 0.45
    m = min(N // 8, 24)
    if m > 0 and N - m > 0:   # у высоких нот период крошечный — без сшивки
        exc[N - m:] = np.linspace(exc[N - m], exc[0], m)
    n = int(dur * SR)
    blocks = (n + N - 1) // N

    def _ring(b0, period_damp):
        b = b0.copy()
        out = np.empty(blocks * N)
        for i in range(blocks):
            out[i * N:(i + 1) * N] = b
            b = period_damp * 0.5 * (b + np.roll(b, -1))
        return out[:n]

    out = _ring(exc, damp)
    if course and N < 600:
        # вторая струна пары: период +1 выборка (лёгкая расстройка)
        b2 = np.concatenate([exc[1:], exc[:1] * 0.9])
        out2 = _ring(b2, damp)
        out = 0.74 * out + 0.42 * out2
    # деревянный корпус: мягкий низкий резонанс поверх струны
    out = out + 0.22 * fft_lp(out, 380)
    return vel * fft_lp(out[:n], lp)


def ks_bass(f, dur, vel=1.0, damp=0.9993, pick=0.42):
    """Низкая струна: медленный KS-спад + lowpass в тело — тяжесть без
    синтетического гула."""
    return vel * fft_lp(ks_pluck(f, dur, 1.0, damp=damp, lp=1400, pick=pick), 520)


def thump2(vel=0.5):
    """Обрядовая мембрана: две моды (тело с падением питча + звон обода)
    и настоящий щелчок кожи."""
    n = int(0.32 * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * np.cumsum(96 * np.exp(-t * 14) + 44) / SR) * np.exp(-t * 11)
    ring = 0.38 * np.sin(2 * np.pi * 187 * t) * np.exp(-t * 26)
    click = 0.3 * rng.standard_normal(n) * np.exp(-t * 75)
    return vel * fft_lp(body + ring + click, 1100)


def bell2(f, dur, vel=0.3):
    """Било: партии с биением (пара расстроенных ~0.15%), щелчок удара
    в атаке — живой металл, не органный регистр."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for ratio, a in ((0.5, 0.4), (1.0, 1.0), (2.4, 0.4), (3.0, 0.2), (4.2, 0.09)):
        for det in (1.0, 1.0015):
            out += a * 0.5 * np.sin(2 * np.pi * f * ratio * det * t
                    + float(rng.uniform(0, 6.28))) * np.exp(-t * (1.3 + ratio * 0.5))
    strike = 0.25 * fft_lp(rng.standard_normal(n), f * 6.0) * np.exp(-t * 60)
    return vel * fft_lp((out + strike) * env_ar(n, 0.002, dur * 0.7), 3600)


def crack(vel=0.4, fc=2800, dur=0.05):
    """Хлопок/трещотка: короткий шумовой хлопок."""
    n = int(dur * SR)
    return vel * fft_lp(rng.standard_normal(n) * np.exp(-np.arange(n) / (SR * 0.009)), fc)


def thump2(vel=0.5):
    """Мембрана: тело с падением питча + звон обода + щелчок кожи."""
    n = int(0.32 * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * np.cumsum(96 * np.exp(-t * 14) + 44) / SR) * np.exp(-t * 11)
    ring = 0.3 * np.sin(2 * np.pi * 187 * t) * np.exp(-t * 24)
    click = 0.25 * rng.standard_normal(n) * np.exp(-t * 80)
    return vel * fft_lp(body + ring + click, 1100)


def convolve_reverb(x, wet=0.26, tone=4200):
    """Свёрточный реверб: экспон. шумовой IR, lowpass, FFT-свёртка."""
    ir_len = int(2.1 * SR)
    ir = rng.standard_normal(ir_len) * np.exp(-np.arange(ir_len) / (SR * 0.52))
    ir = fft_lp(ir, tone)
    ir /= np.sqrt(np.sum(ir ** 2)) if np.sum(ir ** 2) > 0 else 1.0
    N = 1
    while N < len(x) + ir_len:
        N <<= 1
    X = np.fft.rfft(x, N)
    H = np.fft.rfft(ir, N)
    wet_sig = np.fft.irfft(X * H, N)[:len(x)]
    return x + wet * wet_sig


RELEASE = 0.012  # s: fade-out at the end of every sound placed into the mix


def release(sig):
    """Отпуск в конце любого звука (v3.2.1). Раньше струна обрывалась ступенькой на
    5-10 % пика (у каждой десятой ~20 %), а у коротких ударов циклический фильтр
    заворачивал начало хлопка в его конец — щелчки «шп» на каждой ноте. Здесь гасится
    одно место, через которое проходят все инструменты; случайные числа не трогает.
    Отпуск короткий (12 мс, не длиннее четверти звука) намеренно: ступенька за 12 мс —
    не щелчок, а характер звука не меняется (в празднике 69 % звуков короче 0.18 с)."""
    n = len(sig)
    rel = min(n // 4, int(RELEASE * SR))
    if rel > 1:
        sig = sig.copy()
        sig[-rel:] *= np.cos(np.linspace(0.0, np.pi / 2, rel)) ** 2
    return sig


def place(buf, t_s, sig, pan=0.0):
    i = int(t_s * SR)
    if i < 0 or i >= len(buf):
        return
    sig = release(sig)
    seg = sig[: len(buf) - i]
    gl = np.sqrt(0.5 * (1.0 - pan))
    gr = np.sqrt(0.5 * (1.0 + pan))
    buf[i: i + len(seg), 0] += seg * gl
    buf[i: i + len(seg), 1] += seg * gr


TAIL = 3.0  # секунды после последнего такта: дотекают ноты и реверберация


def render(out_path):
    """Синтез 44.1к -> реверб -> lowpass 10к -> ЛУП БЕЗ ШВА -> 22050 стерео (формат треков).
    v3.2.1: длина файла = ровно такты (total). Раньше в файл шёл и хвост TAIL секунд
    затухания, игра зацикливала его вместе с музыкой — каждые 30-80 с музыка стихала
    на ~3 с и начиналась заново. Теперь хвост возвращается на начало трека: в лупе
    последние такты перетекают в первые без паузы и без щелчка."""
    n = int((total + TAIL) * SR)
    buf = np.zeros((n, 2))
    for t, sig, pan in ev:
        place(buf, t, sig, pan)
    for ch, tone, wet in ((0, 4300, 0.27), (1, 3600, 0.24)):
        buf[:, ch] = convolve_reverb(buf[:, ch], wet, tone)
    loop_n = 2 * int(round(total * (SR // 2)))   # целое число кадров НА ВЫХОДЕ (22050)
    tail = buf[loop_n:]
    buf = buf[:loop_n]
    buf[:len(tail)] += tail
    peak = np.max(np.abs(buf))
    if peak > 0:
        buf *= 0.86 / peak
    for ch in (0, 1):
        buf[:, ch] = fft_lp(buf[:, ch], 10000)
    pcm = (buf[::2] * 32767).astype(np.int16)
    with wave.open(out_path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR // 2)
        w.writeframes(pcm.tobytes())
    print("ok: %s (%.1fs, %.1fMB)" % (out_path, len(pcm) / float(SR // 2),
            os.path.getsize(out_path) / 1e6))


HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.dirname(HERE)
MUS = os.path.join(GAME, "assets", "audio", "music")

# ---------------------------------------------------------------- меню
# Тёмный фолк «Пепел и Благодать»: ля-минор, 68 BPM, пэды + гусли + дрон.
BPM = 68
BAR = 4 * 60.0 / BPM
# 8-тактовый круг ×2: Am F C Em | Am F G Em
PROG = [
    ("A", [57, 60, 64]), ("F", [53, 57, 60]), ("C", [48, 52, 55]), ("E", [52, 55, 59]),
    ("A", [57, 60, 64]), ("F", [53, 57, 60]), ("G", [55, 59, 62]), ("E", [52, 55, 59]),
]
BASS = {"A": 33, "F": 41, "C": 36, "E": 40, "G": 43}   # ниже 48 Гц дрон мутнеет
SCALE = [69, 72, 74, 76, 79, 81]   # ля-минор пентатоника (A4..A5)
# мотив гуслей: (доля в такте, индекс ноты, длительность, вел)
MOTIF = [
    (0.0, 0, 1.4, 0.42), (1.5, 2, 0.8, 0.34), (2.5, 3, 1.0, 0.38),
    (3.5, 1, 0.5, 0.30),
    (0.0, 3, 1.2, 0.40), (2.0, 4, 0.9, 0.34), (3.0, 2, 1.0, 0.30),
    (0.5, 1, 0.8, 0.32), (2.5, 0, 1.4, 0.40),
    (1.0, 3, 0.9, 0.34), (2.0, 5, 1.4, 0.36),
    (0.0, 2, 1.2, 0.36), (2.5, 3, 0.8, 0.30), (3.5, 1, 0.5, 0.26),
    (0.0, 4, 1.4, 0.40), (2.0, 2, 1.0, 0.32),
    (1.0, 1, 0.9, 0.30), (3.0, 0, 1.2, 0.34),
    (0.5, 3, 1.0, 0.34), (2.5, 2, 1.2, 0.38),
    (0.0, 0, 1.4, 0.40), (2.0, 3, 1.0, 0.34),
    (1.0, 4, 0.9, 0.34), (3.0, 2, 1.0, 0.30),
    (0.0, 5, 1.6, 0.42), (2.5, 3, 1.0, 0.30),
    (0.0, 2, 1.2, 0.36), (2.0, 1, 1.0, 0.32), (3.5, 0, 0.5, 0.26),
    (0.5, 3, 1.2, 0.36), (2.5, 0, 1.4, 0.40),
    (0.0, 1, 1.2, 0.34), (2.0, 2, 1.4, 0.38),
]
ev = []
total = 0.0
for cycle in range(2):
    for i, (root, chord) in enumerate(PROG):
        t0 = (cycle * len(PROG) + i) * BAR
        total = t0 + BAR
        for j, m in enumerate(chord):
            pan = -0.35 + 0.35 * j
            ev.append((t0 + 0.045 * j, pad_voice(midi2f(m), BAR * 1.05 - 0.045 * j, 0.42), pan))
        # гусли-перебор: несколько струн звенят внахлёст весь такт
        arp_bar(ev, t0, chord, BAR, 0.16, wide=0.45, up=(i % 2 == 0))
        bass_m = BASS[root] + (7 if i % 4 == 3 else 0)
        ev.append((t0, gudok(midi2f(bass_m), BAR * 1.05, 0.5 if i % 4 == 3 else 0.46), 0.0))
        k = (cycle * len(PROG) + i) % (len(MOTIF) // 3)
        for off, ni, dur, vel in MOTIF[k * 3: k * 3 + 3]:
            sig = ks_pluck(midi2f(SCALE[ni]), dur, vel, damp=0.9975, lp=4200,
                    pick=0.4, course=False)
            tt = t0 + off * BAR / 4.0 + float(rng.uniform(-0.015, 0.015))
            pan = float(rng.uniform(-0.3, 0.3))
            ev.append((tt, sig, pan))
            # стерео-дубль 11мс с той же нотой — блеск, не чужая нота
            ev.append((tt + 0.011, sig * 0.42, -pan))
        # редкий тёплый колокол на сильную долю каждого 4-го такта
        if i % 4 == 2:
            ev.append((t0, bell2(midi2f(SCALE[4]) * 0.5, 3.5, 0.2), -0.15))
render(os.path.join(MUS, "mus_menu_v3.wav"))

# ---------------------------------------------------------------- весна
# Город весной: ре-дорий, 86 BPM, светлее, гусли активнее, барабан, птицы.
BPM = 86
BAR = 4 * 60.0 / BPM
# 8-тактовый круг ×3: Dm G C Am | Dm C G C
PROG = [
    ("D", [50, 53, 57]), ("G", [55, 59, 62]), ("C", [48, 52, 55]), ("A", [57, 60, 64]),
    ("D", [50, 53, 57]), ("C", [48, 52, 55]), ("G", [55, 59, 62]), ("C", [48, 52, 55]),
]
BASS = {"D": 38, "G": 43, "C": 36, "A": 33}
SCALE = [62, 65, 67, 69, 72, 74, 76, 79]   # ре-дорий
MELO = [
    (0.0, 4, 0.9, 0.34), (1.0, 5, 0.7, 0.30), (1.5, 4, 0.7, 0.28), (2.0, 6, 1.0, 0.36), (3.0, 5, 0.8, 0.30),
    (0.0, 3, 0.8, 0.32), (1.0, 4, 0.9, 0.34), (2.5, 3, 0.9, 0.28),
    (0.0, 2, 0.8, 0.30), (1.5, 3, 0.7, 0.30), (2.0, 4, 1.2, 0.36),
    (0.5, 5, 0.8, 0.32), (1.5, 6, 0.9, 0.34), (3.0, 4, 0.8, 0.30),
    (0.0, 4, 0.9, 0.34), (1.5, 7, 0.8, 0.30), (2.5, 6, 1.0, 0.36),
    (0.0, 5, 0.9, 0.32), (2.0, 3, 1.0, 0.34), (3.0, 2, 0.8, 0.28),
    (0.0, 4, 0.8, 0.34), (1.0, 3, 0.7, 0.28), (2.0, 2, 1.2, 0.36),
    (0.5, 3, 0.9, 0.32), (2.0, 4, 0.9, 0.34), (3.0, 5, 0.8, 0.30),
    (0.0, 6, 0.9, 0.36), (1.5, 5, 0.7, 0.28), (2.5, 4, 0.9, 0.32),
    (0.0, 3, 0.8, 0.32), (1.5, 2, 0.8, 0.28), (2.5, 3, 1.2, 0.34),
    (0.0, 4, 1.0, 0.36), (2.0, 5, 0.9, 0.32), (3.0, 6, 0.8, 0.30),
    (0.5, 4, 0.8, 0.30), (1.5, 3, 0.8, 0.30), (2.5, 2, 1.2, 0.34),
    (0.0, 2, 0.9, 0.32), (1.5, 3, 0.8, 0.30), (2.5, 4, 1.2, 0.36),
    (0.0, 5, 0.8, 0.32), (1.0, 4, 0.8, 0.30), (2.5, 3, 1.0, 0.32),
    (0.0, 4, 0.9, 0.34), (2.0, 2, 1.0, 0.32), (3.0, 1, 0.8, 0.28),
    (0.5, 3, 0.9, 0.32), (2.0, 4, 1.0, 0.34),
    (0.0, 6, 1.0, 0.36), (1.5, 4, 0.8, 0.30), (3.0, 2, 0.9, 0.30),
    (0.0, 3, 0.9, 0.32), (2.0, 4, 0.9, 0.34), (3.0, 3, 0.7, 0.28),
    (0.0, 2, 0.9, 0.32), (1.5, 4, 0.8, 0.30), (2.5, 5, 1.2, 0.36),
    (0.0, 4, 0.9, 0.34), (2.0, 3, 0.9, 0.30),
    (0.5, 2, 0.9, 0.30), (2.0, 3, 1.2, 0.34), (3.5, 4, 0.5, 0.26),
    (0.0, 5, 0.9, 0.34), (1.5, 6, 0.8, 0.30), (2.5, 7, 1.2, 0.38),
    (0.0, 4, 0.9, 0.34), (2.0, 5, 0.9, 0.32), (3.0, 6, 0.8, 0.30),
    (0.0, 3, 1.0, 0.32), (2.0, 2, 1.2, 0.34),
    (0.5, 3, 0.8, 0.30), (1.5, 4, 0.8, 0.30), (2.5, 3, 1.0, 0.32),
]
ev = []
total = 0.0
for cycle in range(3):
    for i, (root, chord) in enumerate(PROG):
        t0 = (cycle * len(PROG) + i) * BAR
        total = t0 + BAR
        for j, m in enumerate(chord):
            ev.append((t0 + 0.045 * j, pad_voice(midi2f(m), BAR * 1.04 - 0.045 * j, 0.36), -0.35 + 0.35 * j))
        arp_bar(ev, t0, chord, BAR, 0.19, wide=0.5, up=(i % 2 == 0))
        bass_m = BASS[root] + (7 if i % 4 == 3 else 0)
        ev.append((t0, gudok(midi2f(bass_m), BAR * 1.04, 0.4 if i % 4 == 3 else 0.46), 0.0))
        # обрядовый барабан: сильная доля + мягкая третья
        ev.append((t0, thump2(0.3), -0.1))
        ev.append((t0 + 2 * BAR / 4.0, thump2(0.15), 0.1))
        ev.append((t0 + 1.5 * BAR / 4.0, tick(0.07), 0.3))
        ev.append((t0 + 3.5 * BAR / 4.0, tick(0.06), -0.3))
        k2 = (cycle * len(PROG) + i) % (len(MELO) // 3)
        for off, ni, dur, vel in MELO[k2 * 3: k2 * 3 + 3]:
            # v3.1.6: KS-балалайка + мини-тремоло на длинных нотах.
            # v3.2.1 (заказчик 02.12: «одна струна выбивается или спешит»): перепощипки
            # длинной ноты — по ВОСЬМЫМ (0.5 доли), как перебор и барабан. Было по третям
            # доли: 41 щипок трека стоял за 90-110 мс до прямой восьмой — на слух спешит.
            # Число вызовов ks_pluck то же, что было: иначе сбивается генератор случайных
            # чисел и все следующие треки перерисовываются другими шумами и микротаимингом.
            f_m = midi2f(SCALE[ni])
            tt0 = t0 + off * BAR / 4.0 + float(rng.uniform(-0.015, 0.015))
            pan = float(rng.uniform(-0.35, 0.35))
            n_str = 3 if dur >= 0.85 else 1
            for k16 in range(n_str):
                v2 = vel * (1.0 if k16 == 0 else 0.6)
                sig = ks_pluck(f_m, dur / float(n_str) * 1.25, v2,
                        damp=0.9955, lp=6500, pick=0.2)
                at = k16 * 0.5 * BAR / 4.0          # доли 0, 0.5, 1.0 — по сетке
                if n_str == 3 and k16 * 0.5 > dur - 0.05:
                    continue                          # перепощипок за пределами ноты не ставим
                ev.append((tt0 + at, sig, pan))
                ev.append((tt0 + at + 0.011, sig * 0.4, -pan))
        # птицы: 1-2 щелчка в такте через такт, тише на 2-м круге
render(os.path.join(MUS, "mus_city_spring_v3.wav"))

# ---------------------------------------------------------------- лето
# Самый светлый: до-мажор, 82 BPM, птиц больше, перебор живее.
BPM = 82
BAR = 4 * 60.0 / BPM
PROG = [
    ("C", [48, 52, 55]), ("G", [55, 59, 62]), ("A", [57, 60, 64]), ("F", [53, 57, 60]),
    ("C", [48, 52, 55]), ("F", [53, 57, 60]), ("G", [55, 59, 62]), ("C", [48, 52, 55]),
]
BASS = {"C": 36, "G": 43, "A": 33, "F": 41}
SCALE = [60, 62, 64, 67, 69, 72, 74, 76]   # до-мажор
ev = []
total = 0.0
for cycle in range(3):
    for i, (root, chord) in enumerate(PROG):
        t0 = (cycle * len(PROG) + i) * BAR
        total = t0 + BAR
        for j, m in enumerate(chord):
            ev.append((t0 + 0.045 * j, pad_voice(midi2f(m), BAR * 1.04 - 0.045 * j, 0.36), -0.35 + 0.35 * j))
        arp_bar(ev, t0, chord, BAR, 0.2, wide=0.5, up=(i % 2 == 0))
        bass_m = BASS[root] + (7 if i % 4 == 3 else 0)
        ev.append((t0, gudok(midi2f(bass_m), BAR * 1.04, 0.4 if i % 4 == 3 else 0.46), 0.0))
        ev.append((t0, thump2(0.22), -0.1))
        ev.append((t0 + 2 * BAR / 4.0, thump2(0.12), 0.1))
        k2 = (cycle * len(PROG) + i) % (len(MELO) // 3)
        for off, ni, dur, vel in MELO[k2 * 3: k2 * 3 + 3]:
            # v3.1.6: KS-балалайка + мини-тремоло на длинных нотах.
            # v3.2.1: перепощипки по восьмым — та же правка, что у весны (см. выше)
            f_m = midi2f(SCALE[ni])
            tt0 = t0 + off * BAR / 4.0 + float(rng.uniform(-0.015, 0.015))
            pan = float(rng.uniform(-0.35, 0.35))
            n_str = 3 if dur >= 0.85 else 1
            for k16 in range(n_str):
                v2 = vel * (1.0 if k16 == 0 else 0.6)
                sig = ks_pluck(f_m, dur / float(n_str) * 1.25, v2,
                        damp=0.9955, lp=6500, pick=0.2)
                at = k16 * 0.5 * BAR / 4.0
                if n_str == 3 and k16 * 0.5 > dur - 0.05:
                    continue
                ev.append((tt0 + at, sig, pan))
                ev.append((tt0 + at + 0.011, sig * 0.4, -pan))
render(os.path.join(MUS, "mus_city_summer_v3.wav"))

# ---------------------------------------------------------------- осень
# Темнее и реже: ля-минор, 74 BPM, мотив редкий, птиц мало.
BPM = 74
BAR = 4 * 60.0 / BPM
PROG = [
    ("A", [57, 60, 64]), ("F", [53, 57, 60]), ("C", [48, 52, 55]), ("G", [55, 59, 62]),
    ("A", [57, 60, 64]), ("C", [48, 52, 55]), ("F", [53, 57, 60]), ("E", [52, 55, 59]),
]
BASS = {"A": 33, "F": 41, "C": 36, "G": 43, "E": 40}
SCALE = [69, 72, 74, 76, 79, 81]
AUT_MELO = [
    (0.0, 0, 1.3, 0.34), (2.0, 2, 1.0, 0.30), (3.0, 1, 0.9, 0.26),
    (0.5, 3, 1.1, 0.32), (2.5, 2, 1.2, 0.34),
    (0.0, 4, 1.4, 0.36), (2.5, 3, 1.0, 0.28),
    (1.0, 2, 0.9, 0.30), (3.0, 0, 1.2, 0.32),
    (0.0, 1, 1.2, 0.32), (2.5, 4, 1.2, 0.34),
    (0.5, 3, 1.1, 0.30), (3.0, 2, 1.0, 0.28),
    (0.0, 5, 1.5, 0.36), (2.5, 1, 1.0, 0.28),
    (1.0, 0, 1.1, 0.30), (2.5, 2, 1.2, 0.34),
    (0.0, 3, 1.3, 0.34), (2.0, 4, 1.2, 0.32),
    (0.5, 2, 1.0, 0.30), (3.0, 0, 1.2, 0.30),
    (0.0, 4, 1.4, 0.34), (2.5, 2, 1.1, 0.28),
    (1.0, 1, 1.0, 0.28), (3.0, 3, 1.2, 0.32),
]
ev = []
total = 0.0
for cycle in range(3):
    for i, (root, chord) in enumerate(PROG):
        t0 = (cycle * len(PROG) + i) * BAR
        total = t0 + BAR
        for j, m in enumerate(chord):
            ev.append((t0 + 0.045 * j, pad_voice(midi2f(m), BAR * 1.04 - 0.045 * j, 0.4), -0.35 + 0.35 * j))
        arp_bar(ev, t0, chord, BAR, 0.15, wide=0.45, up=(i % 2 == 0))
        bass_m = BASS[root] + (7 if i % 4 == 3 else 0)
        ev.append((t0, gudok(midi2f(bass_m), BAR * 1.04, 0.4 if i % 4 == 3 else 0.46), 0.0))
        ev.append((t0, thump2(0.15), -0.1))
        k3 = (cycle * len(PROG) + i) % (len(AUT_MELO) // 2)
        for off, ni, dur, vel in AUT_MELO[k3 * 2: k3 * 2 + 2]:
            f_m = midi2f(SCALE[ni])
            tt0 = t0 + off * BAR / 4.0 + float(rng.uniform(-0.015, 0.015))
            pan = float(rng.uniform(-0.3, 0.3))
            n_str = 2 if dur >= 1.0 else 1
            for k17 in range(n_str):
                v2 = vel * (1.0 if k17 == 0 else 0.6)
                sig = ks_pluck(f_m, dur / float(n_str) * 1.3, v2,
                        damp=0.996, lp=5200, pick=0.4)
                ev.append((tt0 + k17 * dur / float(n_str), sig, pan))
                ev.append((tt0 + k17 * dur / float(n_str) + 0.011,
                        sig * 0.4, -pan))
render(os.path.join(MUS, "mus_city_autumn_v3.wav"))

# ---------------------------------------------------------------- зима
# v3.0.7 «натурально»: ветер-шум и аддитивные пэды УБРАНЫ. Вся ткань —
# Karplus-Strong струны: низкая тяжёлая (перезакачка каждый такт),
# холодный перебор-держание, льдинки, било с биениями. 56 BPM.
BPM = 56
BAR = 4 * 60.0 / BPM
PROG = [
    ("E", [52, 55, 59]), ("C", [48, 52, 55]), ("A", [45, 52, 57]), ("B", [47, 51, 54]),
    ("E", [52, 55, 59]), ("F", [53, 57, 60]), ("C", [48, 52, 55]), ("B", [47, 51, 54]),
]
BASS = {"E": 40, "C": 36, "A": 33, "B": 35, "F": 41}
SCALE = [64, 65, 67, 69, 71, 72, 76]
WIN_MELO = [
    (1.0, 0, 2.2), (0.0, 2, 2.4),
    (1.5, 3, 2.2), (0.0, 1, 2.6),
    (2.0, 4, 2.4), (0.0, 3, 2.4),
    (1.0, 5, 2.6), (0.0, 2, 2.4),
    (1.5, 1, 2.2), (0.0, 4, 2.6),
    (2.0, 2, 2.4), (0.0, 3, 2.4),
    (1.0, 6, 2.6), (0.0, 5, 2.4),
    (1.5, 4, 2.4), (0.0, 2, 2.6),
    (1.0, 3, 2.4), (0.0, 1, 2.4),
    (2.0, 0, 2.6),
]
ev = []
total = 0.0
for cycle in range(2):
    for i, (root, chord) in enumerate(PROG):
        t0 = (cycle * len(PROG) + i) * BAR
        total = t0 + BAR
        # низкая струна — перезакачка каждый такт (жизнь инструмента)
        ev.append((t0, ks_bass(midi2f(BASS[root]), BAR * 1.5, 0.9), 0.0))
        # держание: три струны аккорда внахлёст, долго звенят
        for j, m in enumerate(chord):
            ev.append((t0 + 0.09 * j,
                       ks_pluck(midi2f(m), BAR * 1.6 - 0.09 * j, 0.3,
                                damp=0.9985, lp=2400, pick=0.45),
                       -0.35 + 0.35 * j))
        # сердце: глухой удар через такт
        if (cycle * len(PROG) + i) % 2 == 0:
            ev.append((t0, bell2(midi2f(40), 4.0, 0.22), 0.0))
        # било на первом и пятом тактах круга
        if i == 0 or i == 4:
            ev.append((t0, bell2(midi2f(64), 7.0, 0.42), -0.2))
        # льдинка: одна струна на такт
        k4 = (cycle * len(PROG) + i) % len(WIN_MELO)
        off, ni, dur = WIN_MELO[k4]
        sig = ks_pluck(midi2f(SCALE[ni]), dur, 0.3, damp=0.997, lp=5000, pick=0.45)
        tt = t0 + off * BAR / 4.0 + float(rng.uniform(-0.015, 0.015))
        pan = float(rng.uniform(-0.3, 0.3))
        ev.append((tt, sig, pan))
        ev.append((tt + 0.011, sig * 0.4, -pan))
render(os.path.join(MUS, "mus_city_winter_v3.wav"))

# ---------------------------------------------------------------- бой
# v3.0.7 «натурально»: та же агрессия (138 BPM, A/B секции), но вся
# ткань KS-струны и мембрана thump2 — остинато, уколы, перекличка.
BPM = 138
BAR = 4 * 60.0 / BPM
PROG = [
    ("A", [45, 52, 57]), ("G", [43, 50, 55]), ("F", [41, 48, 53]), ("E", [40, 47, 52]),
]
BASS = {"A": 33, "G": 31, "F": 29, "E": 28}
OST = [57, 60, 62, 64, 60, 57, 64, 60]
RIFF = [64, 65, 64, 62, 60, 62, 64, 60, 57, 60, 62, 64, 65, 64, 62, 60]
HIGH = [72, 74, 76, 77, 76, 74]
ev = []
total = 0.0


def _battle_bar(t0, root, chord, section, bar_i):
    global total
    total = t0 + BAR
    # укол: три KS-струны аккорда быстро друг за другом (щипок-выпад)
    for j, m in enumerate(chord):
        ev.append((t0 + 0.02 * j,
                   ks_pluck(midi2f(m + 12), 0.5 - 0.02 * j, 0.5,
                            damp=0.9935, lp=6000, pick=0.12),
                   -0.3 + 0.3 * j))
    if section != "A" and bar_i % 2 == 1:
        ev.append((t0 + BAR * 0.375,
                   ks_pluck(midi2f(chord[2] + 24), 0.35, 0.4, damp=0.9935, lp=6500, pick=0.12),
                   0.2))
    ev.append((t0, ks_bass(midi2f(BASS[root]), BAR * 1.05, 0.7, damp=0.9975, pick=0.15), 0.0))
    # мембрана: все доли + шестнадцатые тики перекличкой
    for b in range(4):
        ev.append((t0 + b * BAR / 4.0, thump2(0.6 if b % 2 == 0 else 0.38), 0.0))
    for b in range(8):
        ev.append((t0 + b * BAR / 8.0 + BAR / 16.0, tick(0.1 if b % 2 == 0 else 0.06),
                   0.45 if b % 2 == 0 else -0.45))
    if bar_i % 4 == 3:
        ev.append((t0 + BAR * 0.75, thump2(0.45), 0.0))
        ev.append((t0 + BAR * 0.875, thump2(0.55), 0.0))
    # остинато: восьмые KS-струны, в B — перекличка рифом и высокими
    for k5 in range(8):
        sig = ks_pluck(midi2f(OST[k5]), 0.45, 0.34, damp=0.994, lp=6500, pick=0.12)
        ev.append((t0 + k5 * BAR / 8.0, sig, 0.3 * np.sin(k5 + bar_i)))
    if section == "B":
        for k6 in range(4):
            m = RIFF[(bar_i * 4 + k6) % len(RIFF)]
            ev.append((t0 + k6 * BAR / 4.0 + BAR / 16.0,
                       ks_pluck(midi2f(m + 12), 0.45, 0.36, damp=0.994, lp=6500, pick=0.12),
                       -0.3 * np.sin(bar_i + k6)))
        if bar_i % 2 == 0:
            ev.append((t0 + BAR * 0.5,
                       ks_pluck(midi2f(HIGH[(bar_i // 2) % len(HIGH)] + 12), 0.5, 0.22,
                                damp=0.994, lp=7000, pick=0.12), 0.4))


for cycle in range(6):
    for i, (root, chord) in enumerate(PROG):
        # A A B B A A B B (разгон-циклы: вторая половина — секция B)
        section = "B" if i >= 2 else "A"
        _battle_bar((cycle * len(PROG) + i) * BAR, root, chord, section, cycle * len(PROG) + i)
render(os.path.join(MUS, "mus_battle_v3.wav"))

# ---------------------------------------------------------------- мир
# Карта мира: степной переход, 84 BPM, ми-дорий, шаг баса на каждую
# половину такта — путь через дикий мир.
BPM = 84
BAR = 4 * 60.0 / BPM
PROG = [
    ("E", [52, 55, 59]), ("C", [48, 52, 55]), ("D", [50, 54, 57]), ("G", [43, 47, 50]),
    ("E", [52, 55, 59]), ("G", [43, 47, 50]), ("D", [50, 54, 57]), ("C", [48, 52, 55]),
]
BASS = {"E": 40, "C": 36, "D": 38, "G": 43}
SCALE = [64, 66, 67, 69, 71, 74, 76]   # ми-дорий
WRLD = [
    (0.0, 2, 0.9, 0.32), (1.0, 3, 0.8, 0.28), (2.0, 4, 1.0, 0.34), (3.0, 2, 0.8, 0.28),
    (0.5, 1, 0.8, 0.28), (1.5, 2, 0.9, 0.30), (3.0, 3, 1.0, 0.32),
    (0.0, 3, 1.0, 0.32), (1.5, 4, 0.9, 0.30), (2.5, 5, 1.0, 0.32),
    (0.0, 4, 0.9, 0.30), (1.0, 3, 0.8, 0.28), (2.5, 2, 1.2, 0.34),
    (0.5, 2, 0.9, 0.28), (2.0, 3, 1.0, 0.32), (3.0, 1, 0.8, 0.26),
    (0.0, 4, 1.0, 0.34), (2.0, 5, 1.0, 0.32),
    (0.5, 3, 0.9, 0.28), (2.0, 2, 1.0, 0.30), (3.5, 1, 0.6, 0.24),
]
ev = []
total = 0.0
for cycle in range(3):
    for i, (root, chord) in enumerate(PROG):
        t0 = (cycle * len(PROG) + i) * BAR
        total = t0 + BAR
        for j, m in enumerate(chord):
            ev.append((t0 + 0.05 * j, ks_pluck(midi2f(m), BAR * 1.3 - 0.05 * j, 0.28,
                    damp=0.998, lp=3000, pick=0.45), -0.3 + 0.3 * j))
        # шаг: бас на каждую половину такта (корень-квинта)
        ev.append((t0, ks_bass(midi2f(BASS[root]), BAR * 0.55, 0.5, damp=0.9975), 0.0))
        ev.append((t0 + BAR / 2.0, ks_bass(midi2f(BASS[root] + 7), BAR * 0.55, 0.4,
                damp=0.9975), 0.0))
        ev.append((t0, thump2(0.22), -0.1))
        k7 = (cycle * len(PROG) + i) % len(WRLD)
        off, ni, dur, vel = WRLD[k7]
        sig = ks_pluck(midi2f(SCALE[ni]), dur, vel, damp=0.9955, lp=6000, pick=0.3)
        tt = t0 + off * BAR / 4.0 + float(rng.uniform(-0.015, 0.015))
        ev.append((tt, sig, float(rng.uniform(-0.3, 0.3))))
render(os.path.join(MUS, "mus_world_v3.wav"))

# ---------------------------------------------------------------- данж
# База данжа: ре-минор низко и редко, 58 BPM, без перкуссии, било-намёк.
BPM = 58
BAR = 4 * 60.0 / BPM
PROG = [
    ("D", [50, 53, 57]), ("B", [46, 53, 58]), ("G", [43, 50, 55]), ("A", [45, 52, 57]),
]
BASS = {"D": 38, "B": 35, "G": 43, "A": 33}
SCALE = [62, 65, 68, 69, 72, 74]   # ре-гармонический, низко-средне
ev = []
total = 0.0
for cycle in range(2):
    for i, (root, chord) in enumerate(PROG):
        t0 = (cycle * len(PROG) + i) * BAR
        total = t0 + BAR
        ev.append((t0, ks_bass(midi2f(BASS[root]), BAR * 1.6, 0.85), 0.0))
        for j, m in enumerate(chord):
            ev.append((t0 + 0.12 * j, ks_pluck(midi2f(m - 12), BAR * 2.0 - 0.12 * j, 0.2,
                    damp=0.9988, lp=1800, pick=0.45), -0.3 + 0.3 * j))
        if (cycle * len(PROG) + i) % 4 == 2:
            ev.append((t0, bell2(midi2f(45), 7.0, 0.3), -0.15))
        if i % 2 == 1:
            k8 = (cycle * len(PROG) + i) % len(SCALE)
            ev.append((t0 + BAR * 0.5, ks_pluck(midi2f(SCALE[k8]), 2.5, 0.22,
                    damp=0.9975, lp=4000, pick=0.45), float(rng.uniform(-0.3, 0.3))))
render(os.path.join(MUS, "mus_dungeon_base_v3.wav"))

# ---------------------------------------------------------------- данж тёмный
# Тёмный биом: ля-фригийский, 54 BPM, глуше и реже базы, било тяжёлое.
BPM = 54
BAR = 4 * 60.0 / BPM
PROG = [
    ("A", [45, 52, 57]), ("B", [47, 51, 54]), ("G", [43, 50, 55]), ("E", [40, 47, 52]),
]
BASS = {"A": 33, "B": 35, "G": 31, "E": 28}
SCALE = [57, 58, 60, 62, 64, 65]
ev = []
total = 0.0
for cycle in range(2):
    for i, (root, chord) in enumerate(PROG):
        t0 = (cycle * len(PROG) + i) * BAR
        total = t0 + BAR
        ev.append((t0, ks_bass(midi2f(BASS[root]), BAR * 1.8, 0.9), 0.0))
        for j, m in enumerate(chord):
            ev.append((t0 + 0.14 * j, ks_pluck(midi2f(m - 12), BAR * 2.2 - 0.14 * j, 0.17,
                    damp=0.9989, lp=1500, pick=0.48), -0.3 + 0.3 * j))
        if i % 2 == 0:
            ev.append((t0, bell2(midi2f(40), 8.0, 0.35), 0.0))
        if i % 2 == 1:
            k9 = (cycle * len(PROG) + i) % len(SCALE)
            ev.append((t0 + BAR * 0.75, ks_pluck(midi2f(SCALE[k9] + 12), 3.0, 0.18,
                    damp=0.9975, lp=3600, pick=0.45), float(rng.uniform(-0.4, 0.4))))
render(os.path.join(MUS, "mus_dungeon_dark_v3.wav"))

# ---------------------------------------------------------------- босс
# Босс: 132 BPM, ми-гармонический (доминанта Си-мажор — угроза),
# KS-уколы + тяжёлая мембрана + било-акценты. Агрессия не как в бою.
BPM = 132
BAR = 4 * 60.0 / BPM
PROG = [
    ("E", [40, 47, 52]), ("C", [36, 43, 48]), ("D", [38, 45, 50]), ("B", [35, 47, 51]),
]
BASS = {"E": 28, "C": 36, "D": 38, "B": 35}
OST = [52, 55, 56, 59, 55, 52, 59, 56]
RIFF = [64, 65, 64, 62, 59, 62, 64, 59, 52, 55, 56, 59, 65, 64, 62, 59]
ev = []
total = 0.0
for cycle in range(4):
    for i, (root, chord) in enumerate(PROG):
        t0 = (cycle * len(PROG) + i) * BAR
        total = t0 + BAR
        for j, m in enumerate(chord):
            ev.append((t0 + 0.02 * j, ks_pluck(midi2f(m + 12), 0.55 - 0.02 * j, 0.5,
                    damp=0.9935, lp=5600, pick=0.12), -0.3 + 0.3 * j))
        ev.append((t0, ks_bass(midi2f(BASS[root]), BAR * 1.05, 0.75, damp=0.9972, pick=0.15), 0.0))
        for b in range(4):
            ev.append((t0 + b * BAR / 4.0, thump2(0.58 if b % 2 == 0 else 0.36), 0.0))
        for b in range(8):
            ev.append((t0 + b * BAR / 8.0 + BAR / 16.0, tick(0.09 if b % 2 == 0 else 0.05),
                       0.45 if b % 2 == 0 else -0.45))
        for k10 in range(8):
            sig = ks_pluck(midi2f(OST[k10]), 0.4, 0.32, damp=0.994, lp=6000, pick=0.12)
            ev.append((t0 + k10 * BAR / 8.0, sig, 0.3 * np.sin(k10 + i)))
        if i == 3:
            ev.append((t0, bell2(midi2f(52), 5.0, 0.32), 0.0))
render(os.path.join(MUS, "mus_boss_v3.wav"))

# ---------------------------------------------------------------- праздник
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
RNG_AFTER_FESTIVAL = {"bit_generator": "PCG64", "state": {"state": 221510228521353776148213599542369872737, "inc": 141175114031338290367143764666070095369}, "has_uint32": 0, "uinteger": 0}
rng.bit_generator.state = RNG_AFTER_FESTIVAL

# ---------------------------------------------------------------- ночь города
# v3.1.2: ночь была пустой — добавлены второе держание, тихий перебор
# и эхо-высокая; темп и мягкость сохранены.
BPM = 60
BAR = 4 * 60.0 / BPM
PROG = [
    ("Am", [45, 52, 57]), ("F", [53, 57, 60]), ("C", [48, 52, 55]), ("G", [55, 59, 62]),
]
BASS = {"Am": 33, "F": 41, "C": 36, "G": 43}
SCALE = [69, 72, 76, 79, 81, 84]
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

print("ГОТОВО — 13 треков в assets/audio/music/")

