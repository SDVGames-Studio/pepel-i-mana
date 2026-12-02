# -*- coding: utf-8 -*-
"""ЧЕТЫРЕ СЕЗОНА ТЁМНОГО ЯЗЫЧЕСТВА (v3.3.0-превью, бриф заказчика 30.11.2026).

Четыре РАЗНЫХ мира — свой состав инструментов, лад, темп, регистр, плотность.
Общих мелодических таблиц НЕТ (прошлая ошибка: весна и лето играли одну MELO).

    весна  74 BPM  ре-минор (эолийский)   русалочий «женский» голос, гусли-
           арпеджио, жалейка, низкие гудки, рамочный барабан (ритм как
           сердцебиение, растёт), воздушно, тревожно
    лето  116 BPM  ля-фригийский доминантовый (соль-диез)   тяжёлая племенная
           перкуссия, варган, мужской выкрикивающий хор, смычковый гудок,
           быстрая жалейка; транс, повторяющаяся мелодия к кульминации
    осень  64 BPM  си-минор   виолончель-соло (главная мелодия), пальцевая
           «гитара» (KS), калюка, дальние колокола; минимальная перкуссия
    зима   54 BPM  ми-минор (низко)   низкий мужской хор, валторна,
           контрабас, дальние колокола, МЕДЛЕННЫЕ военные барабаны

БЕЗ звуков среды (решение заказчика). Рендер — ТОЛЬКО в build/audio_preview/
(файлы с префиксом new_): игровые треки не трогаются до приёмки.
Запуск: python -I tools/make_seasons_pagan.py
"""
import os
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.dirname(HERE)
OUT = os.path.join(GAME, "build", "audio_preview")
os.makedirs(OUT, exist_ok=True)

SR = 44100
rng = np.random.default_rng(1130)


# ------------------------- база (та же, что в игре) -------------------------

def midi2f(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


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


def ks_pluck(f, dur, vel=1.0, damp=0.996, lp=8000, pick=0.15, course=True):
    """Балалайка-прима (KS, двойной строй + корпус) — как в игре."""
    N = max(2, int(SR / f))
    exc = rng.standard_normal(N)
    exc = fft_lp(exc, min(f * 6.0, lp))
    d = max(1, int(N * pick))
    exc[d:] -= exc[:-d] * 0.4
    exc[:d] *= 0.45
    m = min(N // 8, 24)
    if m > 0 and N - m > 0:
        exc[N - m:] = np.linspace(exc[N - m], exc[0], m)
    n = int(dur * SR)
    blocks = (n + N - 1) // N

    def _ring(b0, pd):
        b = b0.copy()
        out = np.empty(blocks * N)
        for i in range(blocks):
            out[i * N:(i + 1) * N] = b
            b = pd * 0.5 * (b + np.roll(b, -1))
        return out[:n]

    out = _ring(exc, damp)
    if course and N < 600:
        out = 0.74 * out + 0.42 * _ring(np.concatenate([exc[1:], exc[:1] * 0.9]), damp)
    out = out + 0.22 * fft_lp(out, 380)
    return vel * fft_lp(out[:n], lp)


def ks_bass(f, dur, vel=1.0, damp=0.9993, pick=0.42):
    return vel * fft_lp(ks_pluck(f, dur, 1.0, damp=damp, lp=1400, pick=pick), 520)


def bell2(f, dur, vel=0.3):
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for ratio, a in ((0.5, 0.4), (1.0, 1.0), (2.4, 0.4), (3.0, 0.2), (4.2, 0.09)):
        for det in (1.0, 1.0015):
            out += a * 0.5 * np.sin(2 * np.pi * f * ratio * det * t
                    + float(rng.uniform(0, 6.28))) * np.exp(-t * (1.3 + ratio * 0.5))
    strike = 0.25 * fft_lp(rng.standard_normal(n), f * 6.0) * np.exp(-t * 60)
    return vel * fft_lp((out + strike) * env_ar(n, 0.002, dur * 0.7), 3600)


def gudok(f, dur, vel=0.8):
    """Гудок (низкая волынка): KS по низкой струне, медленный спад, дыхание
    мехов, мягкая атака — тон, а не удар (та же формула, что в игре)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = ks_pluck(f, dur, 1.0, damp=0.9994, lp=1500, pick=0.42, course=True)
    out *= 0.82 + 0.18 * np.sin(2 * np.pi * 0.11 * t + f * 0.01)
    out *= env_ar(n, min(0.9, dur * 0.22), min(1.4, dur * 0.3))
    return vel * fft_lp(out, 900)


def convolve_reverb(x, wet=0.26, tone=4200):
    ir_len = int(2.1 * SR)
    ir = rng.standard_normal(ir_len) * np.exp(-np.arange(ir_len) / (SR * 0.52))
    ir = fft_lp(ir, tone)
    ir /= np.sqrt(np.sum(ir ** 2)) if np.sum(ir ** 2) > 0 else 1.0
    N = 1
    while N < len(x) + ir_len:
        N <<= 1
    wet_sig = np.fft.irfft(np.fft.rfft(x, N) * np.fft.rfft(ir, N), N)[:len(x)]
    return x + wet * wet_sig


# инструменты язычества — из модуля
_ns = {"SR": SR, "rng": rng, "fft_lp": fft_lp, "env_ar": env_ar, "ks_pluck": ks_pluck,
       "ks_bass": ks_bass, "bell2": bell2, "midi2f": midi2f, "np": np,
       "__name__": "pagan_instruments"}
with open(os.path.join(HERE, "pagan_instruments.py"), encoding="utf-8") as _f:
    exec(compile(_f.read(), "pagan_instruments.py", "exec"), _ns)
zhaleika = _ns["zhaleika"]
horn = _ns["horn"]
kalyuka = _ns["kalyuka"]
khomus = _ns["khomus"]
gudok_bowed = _ns["gudok_bowed"]
cello = _ns["cello"]
contrabass = _ns["contrabass"]
choir = _ns["choir"]
shout = _ns["shout"]
frame_drum = _ns["frame_drum"]
tribal_drum = _ns["tribal_drum"]
tribal_slap = _ns["tribal_slap"]


# -----------------------------------------------------------------------------
#  БАЛАНС партий (дБ-цели из tools/balance_seasons.py). Отдача инструментов
#  при vel=1 отличается в ~10 раз — vel «по смыслу» топила микс (контрабас
#  был громче хора на 15 дБ). Здесь vel = базовая * динамика (0.5..1.0).
# -----------------------------------------------------------------------------
VEL = {
    "spring": {"gudok": 1.9731, "gusli": 1.181, "frame": 0.6207, "voice": 1.0,
               "zhaleika": 0.6147},
    "summer": {"tribal": 1.0, "slap": 0.5921, "gudok_b": 0.2457, "khomus": 1.7182,
               "zhaleika": 0.4601, "choir": 0.4609, "shout": 0.7855, "cb": 0.1147},
    "autumn": {"cello": 1.0, "guitar": 1.6889, "cb": 0.1854, "bell": 0.8395,
               "kalyuka": 0.7823},
    "winter": {"choir": 1.0, "cb": 0.1226, "drum": 0.7789, "horn": 0.3008,
               "bell": 0.8441},
}

def place(buf, t, sig, pan=0.0):
    i = int(t * SR)
    if i < 0 or i >= len(buf):
        return
    seg = sig[: len(buf) - i]
    buf[i: i + len(seg), 0] += seg * np.sqrt(0.5 * (1.0 - pan))
    buf[i: i + len(seg), 1] += seg * np.sqrt(0.5 * (1.0 + pan))


def render(ev, total, out_name):
    n = int((total + 3.0) * SR)
    buf = np.zeros((n, 2))
    for t, sig, pan in ev:
        place(buf, t, sig, pan)
    for ch, tone, wet in ((0, 4300, 0.27), (1, 3600, 0.24)):
        buf[:, ch] = convolve_reverb(buf[:, ch], wet, tone)
    peak = np.max(np.abs(buf))
    if peak > 0:
        buf *= 0.86 / peak
    for ch in (0, 1):
        buf[:, ch] = fft_lp(buf[:, ch], 10000)
    pcm = (buf[::2] * 32767).astype(np.int16)
    path = os.path.join(OUT, out_name)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR // 2)
        w.writeframes(pcm.tobytes())
    print("ok: %s (%.1fs, %.1fMB)" % (out_name, len(pcm) / float(SR // 2),
                                      os.path.getsize(path) / 1e6))


# =============================================================================
#  ВЕСНА — пробуждение как тревога. Русалочья песня, туман.
#  74 BPM, ре-минор. Голос + гусли + жалейка + гудки + рамочный (сердцебиение)
# =============================================================================
def make_spring():
    BPM = 74
    BAR = 4 * 60.0 / BPM
    # ре-минор: Dm — Bb — Gm — A (эолийский, с мрачной VI ступенью)
    PROG = [("Dm", [50, 53, 57], 38), ("Bb", [46, 53, 58], 34), ("Gm", [43, 50, 55], 31),
            ("Dm", [50, 53, 57], 38), ("Gm", [43, 50, 55], 31), ("Bb", [46, 53, 58], 34),
            ("A", [45, 49, 52], 33), ("Dm", [50, 53, 57], 38)]
    # русалочья мелодия (высокий «женский» голос): ре-минор, рвано, с «полутоновым страхом»
    # (midi, долей) — нисходящие вздохи
    VOICE = [
        [(0, 74, 1.5), (1.5, 77, 0.5), (2, 76, 1.0), (3, 74, 2.0)],
        [(0, 70, 1.0), (1, 74, 1.5), (2.5, 73, 0.5), (3, 70, 2.0)],
        [(0, 67, 1.0), (1, 70, 1.0), (2, 74, 1.5), (3.5, 72, 1.5)],
        [(0, 74, 2.5), (2.5, 72, 0.5), (3, 71, 0.5), (3.5, 70, 1.5)],
        [(0, 67, 1.0), (1, 70, 1.0), (2, 72, 1.0), (3, 74, 2.0)],
        [(0, 77, 1.5), (1.5, 74, 1.0), (2.5, 70, 1.5), (4, 69, 2.0)],
        [(0, 73, 2.0), (2, 76, 1.5), (3.5, 73, 1.5)],
        [(0, 74, 3.0), (3, 62, 2.0)],
    ]
    # жалейка отвечает голосу — короче, ниже, гнусаво
    PIPE = [
        [(0, 62, 1.0), (2, 65, 1.0), (3, 64, 1.0)], [(0, 58, 2.0), (2.5, 62, 1.5)],
        [(0, 55, 1.0), (1, 58, 1.0), (2.5, 62, 1.5)], [(0, 62, 1.5), (2, 64, 2.0)],
        [(0, 58, 1.0), (1.5, 60, 1.0), (3, 62, 1.0)], [(0, 65, 1.5), (2, 62, 2.0)],
        [(0, 61, 2.0), (2, 64, 2.0)], [(0, 62, 3.0)],
    ]
    ev, total = [], 0.0
    BARS = 24
    for b in range(BARS):
        root, chord, bass = PROG[b % 8]
        t0 = b * BAR
        total = t0 + BAR
        phase = b / float(BARS)
        # Intro -> Verse -> Chorus: голос входит со 2-го такта, жалейка с 8-го
        # 1) низкие гудки — всегда (туман)
        ev.append((t0, gudok(midi2f(bass), BAR * 1.05, VEL["spring"]["gudok"]), 0.0))
        ev.append((t0 + 0.03, gudok(midi2f(bass + 7), BAR * 1.0, VEL["spring"]["gudok"] * 0.5), -0.25))
        # 2) гусли-арпеджио — тихо, рвано (не каждый такт в начале)
        if b >= 1:
            tones = [chord[0] + 12, chord[1] + 12, chord[2] + 12, chord[2] + 24]
            seqn = (tones + tones[1:3])[:8]
            while len(seqn) < 8:           # перебор ровно 8 нот
                seqn.append(tones[len(seqn) % 4])
            for k in range(8):
                if phase < 0.35 and k % 2 == 1:
                    continue
                ev.append((t0 + k * BAR / 8.0 + rng.uniform(-0.01, 0.01),
                           ks_pluck(midi2f(seqn[k]), 2.0, VEL["spring"]["gusli"] * (0.6 + 0.4 * phase),
                                    damp=0.998, lp=4200, pick=0.4, course=False),
                           (-0.4 if k % 2 == 0 else 0.4) * rng.uniform(0.7, 1.0)))
        # 3) рамочный барабан — сердцебиение: растёт от редкого к двойному
        if b >= 4:
            ev.append((t0, frame_drum(VEL["spring"]["frame"] * (0.5 + 0.5 * phase)), 0.0))
            if phase > 0.3:
                ev.append((t0 + 0.28, frame_drum(VEL["spring"]["frame"] * 0.45), 0.0))
            if phase > 0.65:
                ev.append((t0 + BAR / 2.0, frame_drum(VEL["spring"]["frame"] * 0.6), 0.0))
        # 4) русалочий голос
        if b >= 1:
            for off, m, ln in VOICE[b % 8]:
                if b >= 16 or off < 3:   # в последней секции — полные фразы
                    ev.append((t0 + off * BAR / 4.0,
                               choir(midi2f(m), ln * BAR / 4.0 * 1.05, VEL["spring"]["voice"] * (0.8 + 0.2 * phase), low=False),
                               0.0))
        # 5) жалейка — отвечает, с середины
        if b >= 8 and b % 2 == 0:
            for off, m, ln in PIPE[(b // 2) % 8]:
                ev.append((t0 + off * BAR / 4.0,
                           zhaleika(midi2f(m), ln * BAR / 4.0 * 0.95, VEL["spring"]["zhaleika"] * (0.8 + 0.2 * phase)),
                           -0.3))
    return ev, total


# =============================================================================
#  ЛЕТО — Купала. Тёмный лес, огонь, жертва. Транс.
#  116 BPM, ля-фригийский доминантовый (соль-диез = «восточный» страх)
# =============================================================================
def make_summer():
    BPM = 116
    BAR = 4 * 60.0 / BPM
    # остинато на ля-фригийском доминантовом: A Bb C# D E F G
    BASSLINE = [45, 45, 48, 45, 46, 45, 44, 45]        # виолончельный гудок, восьмые
    RIFF = [69, 70, 73, 69, 67, 69, 65, 69]             # жалейка — повторяющаяся мелодия
    CHORD_A = [57, 61, 64]                              # A до-мажорное трезвучие (фриг.дом.)
    ev, total = [], 0.0
    BARS = 32
    for b in range(BARS):
        t0 = b * BAR
        total = t0 + BAR
        phase = b / float(BARS)
        intense = phase ** 0.7
        # 1) тяжёлая племенная перкуссия — драйв, нарастает
        ev.append((t0, tribal_drum(VEL["summer"]["tribal"] * (0.8 + 0.2 * intense), pitch=92), 0.0))
        ev.append((t0 + BAR / 4.0, tribal_drum(VEL["summer"]["tribal"] * 0.6, pitch=88), 0.12))
        ev.append((t0 + BAR / 2.0, tribal_drum(VEL["summer"]["tribal"] * (0.8 + 0.2 * intense), pitch=86), -0.1))
        ev.append((t0 + 3 * BAR / 4.0, tribal_drum(VEL["summer"]["tribal"] * 0.65, pitch=90), 0.12))
        if phase > 0.3:
            for k in range(4):
                ev.append((t0 + (k + 0.5) * BAR / 4.0, tribal_slap(VEL["summer"]["slap"] * (0.5 + 0.5 * intense)),
                           0.45 if k % 2 else -0.45))
        if phase > 0.7 and b % 2 == 1:
            for k in range(4):   # финальный разгон — двойные шлепки
                ev.append((t0 + (k + 0.25) * BAR / 4.0, tribal_slap(VEL["summer"]["slap"] * 0.7), 0.3 if k % 2 else -0.3))
        # 2) гудок-смычковый — остинато (низкий, гипнотичный)
        for k in range(8):
            if phase < 0.2 and k % 2 == 1:
                continue
            ev.append((t0 + k * BAR / 8.0,
                       gudok_bowed(midi2f(BASSLINE[k] - 12), BAR / 8.0 * 1.2, VEL["summer"]["gudok_b"] * (0.8 + 0.2 * intense)),
                       0.0))
        # 3) варган — вибрирующая текстура (со второй четверти)
        if b >= 8:
            ev.append((t0, khomus(midi2f(33), BAR * 0.98, VEL["summer"]["khomus"] * (0.8 + 0.2 * intense), pulse=8.5), 0.25))
        # 4) жалейка — повторяющаяся мелодия, выше и настойчивее к кульминации
        if b >= 4:
            for k in range(8):
                if phase < 0.45 and k % 2 == 1:
                    continue
                octv = 0 if b < 24 else 12          # в кульминации — октавой выше
                ev.append((t0 + k * BAR / 8.0,
                           zhaleika(midi2f(RIFF[k] + octv), BAR / 8.0 * 0.9, VEL["summer"]["zhaleika"] * (0.7 + 0.3 * intense)),
                           -0.3))
        # 5) мужской хор — скандирует тоническую квинту (со второй трети)
        if b >= 12:
            ev.append((t0, choir(midi2f(45), BAR * 0.95, VEL["summer"]["choir"] * (0.8 + 0.2 * intense), low=True), 0.0))
            ev.append((t0 + 0.02, choir(midi2f(52), BAR * 0.95, VEL["summer"]["choir"] * 0.7, low=True), 0.2))
        # 6) выкрики — трансовые «хэй» на слабые доли, в кульминации чаще
        if b >= 10:
            ev.append((t0 + BAR / 2.0, shout(VEL["summer"]["shout"] * (0.7 + 0.3 * intense)), -0.2))
            if phase > 0.6:
                ev.append((t0 + 3 * BAR / 4.0, shout(VEL["summer"]["shout"] * 0.8), 0.25))
        # 7) контрабас — фундамент
        ev.append((t0, contrabass(midi2f(33), BAR * 1.0, VEL["summer"]["cb"]), 0.0))
    return ev, total


# =============================================================================
#  ОСЕНЬ — увядание, тоска, проводы света. Самый меланхоличный.
#  64 BPM, си-минор. Виолончель-соло + пальцевая «гитара» + калюка + колокола
# =============================================================================
def make_autumn():
    BPM = 64
    BAR = 4 * 60.0 / BPM
    # си-минор: Bm — G — D — F#m (минорная тоника, свет мажорных не радует)
    PROG = [("Bm", [47, 54, 59], 35), ("G", [43, 50, 55], 31), ("D", [50, 57, 62], 38),
            ("F#m", [42, 49, 54], 30), ("Bm", [47, 54, 59], 35), ("Em", [40, 47, 52], 28),
            ("G", [43, 50, 55], 31), ("F#m", [42, 49, 54], 30)]
    # виолончель — ГЛАВНАЯ мелодия: нисходящие, длинные, «вздыхающие» фразы
    CELLO = [
        [(0, 59, 2.0), (2, 62, 1.0), (3, 61, 1.0)],
        [(0, 59, 1.5), (1.5, 57, 1.5), (3, 55, 2.0)],
        [(0, 54, 2.0), (2, 57, 1.0), (3, 59, 1.5)],
        [(0, 61, 3.0), (3, 61, 1.5)],
        [(0, 59, 1.0), (1, 62, 1.0), (2, 66, 2.5)],
        [(0, 64, 2.0), (2, 62, 1.0), (3, 59, 2.0)],
        [(0, 55, 1.5), (1.5, 59, 1.5), (3, 58, 1.0)],
        [(0, 54, 4.0)],
    ]
    # калюка — одинокие длинные обертоновые ноты, редко
    KAL = [(2, 74, 3.0), (6, 71, 3.0), (10, 78, 3.0), (14, 74, 3.0), (18, 71, 4.0), (22, 66, 4.0)]
    ev, total = [], 0.0
    BARS = 24
    for b in range(BARS):
        root, chord, bass = PROG[b % 8]
        t0 = b * BAR
        total = t0 + BAR
        # 1) виолончель — с первого такта, главная мелодия
        for off, m, ln in CELLO[b % 8]:
            ev.append((t0 + off * BAR / 4.0, cello(midi2f(m), ln * BAR / 4.0 * 1.04, VEL["autumn"]["cello"]), 0.05))
        # 2) пальцевая «гитара» — медленные арпеджио KS, глухо
        tones = [chord[0], chord[1], chord[2], chord[2] + 12, chord[1] + 12, chord[0] + 12]
        for k in range(6):
            if k == 5 and b % 2 == 1:
                continue
            ev.append((t0 + k * BAR / 6.0 + rng.uniform(-0.012, 0.012),
                       ks_pluck(midi2f(tones[k]), 2.4, VEL["autumn"]["guitar"], damp=0.9985, lp=2600, pick=0.45,
                                course=False),
                       (-0.35 if k % 2 == 0 else 0.35)))
        # 3) низкий контрабас — длинные, редкие
        if b % 2 == 0:
            ev.append((t0, contrabass(midi2f(bass - 12), BAR * 1.9, VEL["autumn"]["cb"]), 0.0))
        # 4) дальние колокола — раз в 4 такта
        if b % 4 == 2:
            ev.append((t0, bell2(midi2f(47), 6.0, VEL["autumn"]["bell"]), -0.2))
    # 5) калюка — поверх формы
    for b, m, ln in KAL:
        ev.append((b * BAR + BAR * 0.5, kalyuka(midi2f(m), ln * 1.0, VEL["autumn"]["kalyuka"]), 0.3))
    return ev, total


# =============================================================================
#  ЗИМА — смерть, стужа, власть Мораны. Похоронный марш.
#  54 BPM, ми-минор (низко). Низкий мужской хор + валторна + контрабас +
#  дальние колокола + МЕДЛЕННЫЕ военные барабаны
# =============================================================================
def make_winter():
    BPM = 54
    BAR = 4 * 60.0 / BPM
    # похоронный ход в ми-миноре: Em — C — Am — B(VII-мажор: угроза) — Em — C — B — Em
    PROG = [("Em", [40, 47, 52], 28), ("C", [36, 43, 48], 24), ("Am", [33, 40, 45], 21),
            ("B", [35, 42, 47], 23), ("Em", [40, 47, 52], 28), ("C", [36, 43, 48], 24),
            ("B", [35, 42, 47], 23), ("Em", [40, 47, 52], 28)]
    # валторна — холодная разреженная мелодия
    HORN = [
        [(0, 52, 3.0)], [(0, 48, 2.0), (2, 47, 2.0)], [(0, 45, 3.0)],
        [(0, 47, 2.0), (2, 46, 2.0)], [(0, 52, 2.0), (2, 55, 2.0)],
        [(0, 48, 3.0)], [(0, 50, 2.0), (2, 47, 2.0)], [(0, 52, 4.0)],
    ]
    ev, total = [], 0.0
    BARS = 16
    for b in range(BARS):
        root, chord, bass = PROG[b % 8]
        t0 = b * BAR
        total = t0 + BAR
        # 1) низкий мужской хор — поёт аккорд, как на похороне
        for j, m in enumerate(chord):
            ev.append((t0 + 0.05 * j, choir(midi2f(m), BAR * 1.02, VEL["winter"]["choir"], low=True),
                       -0.25 + 0.25 * j))
        # 2) контрабас — фундамент, очень низко
        ev.append((t0, contrabass(midi2f(bass - 12), BAR * 1.08, VEL["winter"]["cb"]), 0.0))
        # 3) медленные военные барабаны — шаги в снегу: на 1 и 3
        ev.append((t0, tribal_drum(VEL["winter"]["drum"], pitch=62, dur=0.55), 0.0))
        ev.append((t0 + BAR / 2.0, tribal_drum(VEL["winter"]["drum"] * 0.72, pitch=58, dur=0.55), 0.0))
        if b >= 12:   # в финале — двойной удар
            ev.append((t0 + BAR * 0.75, tribal_drum(VEL["winter"]["drum"] * 0.68, pitch=55, dur=0.5), 0.0))
        # 4) валторна — с 3-го такта
        if b >= 2:
            for off, m, ln in HORN[b % 8]:
                ev.append((t0 + off * BAR / 4.0, horn(midi2f(m), ln * BAR / 4.0 * 1.02, VEL["winter"]["horn"]), 0.2))
        # 5) дальние колокола — раз в 4 такта, тяжёлые
        if b % 4 == 0:
            ev.append((t0, bell2(midi2f(40), 8.0, VEL["winter"]["bell"]), -0.15))
    return ev, total


if __name__ == "__main__":
    for name, fn in (("new_02_город_весна.wav", make_spring),
                     ("new_03_город_лето.wav", make_summer),
                     ("new_04_город_осень.wav", make_autumn),
                     ("new_05_город_зима.wav", make_winter)):
        ev, total = fn()
        render(ev, total, name)
    print("ГОТОВО — 4 сезона (превью, игровые треки не тронуты)")
