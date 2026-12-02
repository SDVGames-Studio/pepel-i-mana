# -*- coding: utf-8 -*-
"""ИНСТРУМЕНТЫ ТЁМНОГО ЯЗЫЧЕСТВА (v3.3.0, бриф заказчика 30.11.2026).

Модуль с инструментами для четырёх сезонов. ПОДКЛЮЧАЕТСЯ из
make_music_v3.py через exec в его пространстве имён — использует SR, rng,
fft_lp, env_ar, ks_pluck, ks_bass, bell2.

  варган      khomus()       — пульсирующий обертон
  жалейка     zhaleika()     — язычковая носовая трубка
  калюка      kalyuka()      — обертонная флейта
  гудок       gudok_bowed()  — смычковый (имя gudok занято KS-басом)
  виолончель  cello()        — тёмный деревянный смычковый
  валторна    horn()         — медный духовой
  хор         choir()        — формантный вокальный синтез (УСЛОВНЫЙ)
  выкрик      shout()        — мужской трансовый слог
  рамочный    frame_drum()   — мягкий барабан
  племенная   tribal_drum() / tribal_slap() — тяжёлая перкуссия
  контрабас   contrabass()   — очень низкий смычковый

БЕЗ звуков среды (решение заказчика: «только инструменты, без среды»).
"""
import numpy as np


def _norm(x):
    m = np.max(np.abs(x))
    return x / m if m > 1e-9 else x


def _resonance(x, peaks):
    """Прогнать сигнал через сумму резонансных пиков (fc, полуширина, усиление)."""
    X = np.fft.rfft(x)
    fr = np.fft.rfftfreq(len(x), 1.0 / SR)
    H = np.zeros_like(fr)
    for fc, bw, a in peaks:
        H += a / (1.0 + ((fr - fc) / bw) ** 2)
    return np.fft.irfft(X * H, n=len(x))


# --------------------------- духовые -------------------------------------

def _reed(f, dur, bright, breath):
    """Язычковое возбуждение: богатый спектр + дрожание языка + дыхание."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for k in range(1, 15):
        a = (1.0 / k ** 0.9) * (bright ** (k - 1)) * (0.55 if k % 2 == 0 else 1.0)
        fk = f * k * (1.0 + 0.0009 * k) * (1.0 + 0.004 * np.sin(2 * np.pi * 5.3 * t + k))
        out += a * np.sin(2 * np.pi * np.cumsum(fk) / SR + 0.6 * k)
    out *= 0.86 + 0.14 * np.sin(2 * np.pi * 4.7 * t + rng.uniform(0, 6.28))
    if breath > 0:
        out += breath * fft_lp(rng.standard_normal(n), f * 5.0) * 0.5
    return out * env_ar(n, min(0.08, dur * 0.2), min(0.12, dur * 0.3))


def zhaleika(f, dur, vel=0.5):
    """Жалейка: высокая носовая язычковая трубка — яркая, гнусавая."""
    return vel * fft_lp(_norm(_reed(f, dur, 0.86, 0.05)), 6500)


def horn(f, dur, vel=0.5):
    """Валторна: округлый, тёплый, мягкая атака."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for k in range(1, 10):
        out += (1.0 / k ** 1.25) * np.sin(2 * np.pi * f * k * t + 0.4 * k)
    out *= 0.9 + 0.1 * np.sin(2 * np.pi * 0.7 * t + rng.uniform(0, 6.28))
    return vel * fft_lp(_norm(out) * env_ar(n, min(0.22, dur * 0.3), min(0.35, dur * 0.4)), 3200)


def kalyuka(f, dur, vel=0.4):
    """Калюка: обертонная флейта — пустотная, «дыхательная»."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = (np.sin(2 * np.pi * f * t) * 0.55
           + np.sin(2 * np.pi * f * 2.0 * t + 0.3) * 0.9
           + np.sin(2 * np.pi * f * 3.0 * t + 1.1) * 0.5
           + np.sin(2 * np.pi * f * 4.0 * t) * 0.28
           + fft_lp(rng.standard_normal(n), 5200) * 0.14)
    out *= 0.85 + 0.15 * np.sin(2 * np.pi * 0.9 * t)
    return vel * fft_lp(_norm(out) * env_ar(n, min(0.12, dur * 0.25), min(0.2, dur * 0.3)), 7000)


def khomus(f, dur, vel=0.5, pulse=9.0):
    """Варган: импульсный язык + форманты «рта» + пульс жевания.
    Формантные фильтры — по одному на ВЕСЬ сигнал (потайловый FFT
    закольцовывал куски и убивал низ). «Речь» варгана — кроссфейд между
    двумя положениями формант («а» <-> «о»)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    period = max(2, int(round(SR / f)))
    tongue = np.zeros(n)
    tongue[::period] = 1.0
    tongue = np.convolve(tongue, np.exp(-np.arange(40) / 7.0), mode="same")
    # два положения рта: «а» (форманты выше) и «о» (ниже, глуше)
    vow_a = _resonance(tongue, ((820.0, 190.0, 1.0), (1450.0, 300.0, 0.7)))
    vow_o = _resonance(tongue, ((480.0, 150.0, 1.0), (900.0, 220.0, 0.6)))
    # положение рта ездит; сглаживаем, чтобы не щёлкало
    fm = 0.5 + 0.5 * np.sin(2 * np.pi * 0.9 * t + rng.uniform(0, 6.28))
    k = int(0.02 * SR)
    fm = np.convolve(fm, np.ones(k) / k, mode="same")
    out = vow_a * fm + vow_o * (1.0 - fm)
    # основа языка — обязательно в миксе: без неё нет низкого гула
    out = out + 0.9 * tongue
    # пульс «жевания»
    am = 0.6 + 0.4 * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * pulse * t + 0.3)))
    out *= am
    return vel * _norm(out) * env_ar(n, min(0.05, dur * 0.2), min(0.1, dur * 0.25))


# --------------------------- смычковые -----------------------------------

def _bowed(f, dur, bright, vib):
    """Смычок: гармоники + вибрато + шум волоса. Корпус — снаружи."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    fm = f * (1.0 + 0.006 * np.sin(2 * np.pi * vib * t + rng.uniform(0, 6.28)))
    ph = 2 * np.pi * np.cumsum(fm) / SR
    out = np.zeros(n)
    for k in range(1, 16):
        out += (1.0 / k) * (bright ** (k - 1)) * np.sin(ph * k + 0.2 * k)
    out = fft_lp(out, 5200) + 0.03 * fft_lp(rng.standard_normal(n), 3800)
    return out * env_ar(n, min(0.14, dur * 0.22), min(0.3, dur * 0.35))


def _body(x, fc, bw=190.0):
    """Резонанс деревянного корпуса."""
    X = np.fft.rfft(x)
    fr = np.fft.rfftfreq(len(x), 1.0 / SR)
    H = 0.9 + 1.4 / (1.0 + ((fr - fc) / bw) ** 2)
    return np.fft.irfft(X * H, n=len(x))


def gudok_bowed(f, dur, vel=0.5):
    """Гудок (смычковый): резковатый, носовой, средне-низкий."""
    return vel * fft_lp(_norm(_body(_bowed(f, dur, 0.95, 5.4), 560.0)), 3400)


def cello(f, dur, vel=0.5):
    """Виолончель: тёмная, деревянная, тёплый низ, вибрато."""
    return vel * fft_lp(_norm(_body(_bowed(f, dur, 0.8, 5.0), 210.0)), 2400)


def contrabass(f, dur, vel=0.6):
    """Контрабас: очень низкий, глуховатый."""
    return vel * fft_lp(_norm(_body(_bowed(f, dur, 0.7, 4.2), 120.0)), 1500)


# --------------------------- хор ----------------------------------------

def choir(f, dur, vel=0.4, low=True):
    """Формантный вокальный синтез: источник «связок» + форманты гласной.
    УСЛОВНЫЙ голос, не человек."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    fm = f * (1.0 + 0.004 * np.sin(2 * np.pi * 4.6 * t + rng.uniform(0, 6.28)))
    ph = 2 * np.pi * np.cumsum(fm) / SR
    src = np.zeros(n)
    for k in range(1, 40):
        src += (1.0 / k) * np.sin(ph * k + 0.15 * k)
    F = (((420.0, 70.0, 1.0), (760.0, 90.0, 0.55), (2400.0, 160.0, 0.18)) if low
         else ((620.0, 70.0, 1.0), (1500.0, 110.0, 0.7), (2900.0, 170.0, 0.3)))
    out = _resonance(src, F)
    out *= 0.92 + 0.08 * np.sin(2 * np.pi * 0.5 * t + rng.uniform(0, 6.28))
    return vel * _norm(out) * env_ar(n, min(0.5, dur * 0.35), min(0.8, dur * 0.4))


def shout(vel=0.5):
    """Мужской выкрик-слог: короткий формантный удар."""
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    f = 150.0 * (1.0 - 0.22 * t / 0.22)
    src = np.zeros(n)
    for k in range(1, 26):
        src += (1.0 / k) * np.sin(2 * np.pi * np.cumsum(f * k) / SR)
    out = _resonance(src, ((700.0, 90.0, 1.0), (1150.0, 140.0, 0.8)))
    out *= np.exp(-t * 14)
    return vel * _norm(out)


# --------------------------- перкуссия ----------------------------------

def frame_drum(vel=0.4):
    """Рамочный барабан: мягкий глухой удар."""
    n = int(0.3 * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * np.cumsum(104 * np.exp(-t * 12) + 70) / SR) * np.exp(-t * 13)
    skin = 0.2 * fft_lp(rng.standard_normal(n), 900) * np.exp(-t * 50)
    return vel * _norm(body + skin)


def tribal_drum(vel=0.6, pitch=96, dur=0.34):
    """Тяжёлая племенная перкуссия: низкий плотный удар."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * np.cumsum(pitch * np.exp(-t * 13) + pitch * 0.5) / SR) * np.exp(-t * 10)
    tone = 0.35 * np.sin(2 * np.pi * pitch * 1.6 * t) * np.exp(-t * 18)
    return vel * _norm(body + tone)


def tribal_slap(vel=0.4):
    """Шлепок по барабану: открытый, звонкий."""
    n = int(0.14 * SR)
    t = np.arange(n) / SR
    return vel * _norm(fft_lp(rng.standard_normal(n), 2400) * np.exp(-t * 38))
