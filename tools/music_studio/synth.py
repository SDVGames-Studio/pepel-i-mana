"""
Instrument synthesis for folk melodies: pure numpy, no samples.

Every instrument is built from decaying harmonics (plucked strings) or from harmonic
series with an envelope and vibrato (sustained instruments), then shaped by simple
body-resonance filters. Notes are cached per (instrument, pitch) so a long tune renders fast.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, lfilter

SR = 44100
_rng = np.random.default_rng(1234)


def midi_hz(midi: int) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


@dataclass
class Note:
    start: float  # seconds
    dur: float    # seconds
    midi: int
    vel: float = 0.8  # 0..1


# ---------------------------------------------------------------------------
# Filters
# ---------------------------------------------------------------------------
def _biquad(x: np.ndarray, b, a) -> np.ndarray:
    return lfilter(b, a, x).astype("float32")


def peak_eq(x: np.ndarray, f0: float, gain_db: float, q: float = 1.0) -> np.ndarray:
    """RBJ peaking EQ."""
    a = 10 ** (gain_db / 40)
    w0 = 2 * math.pi * f0 / SR
    alpha = math.sin(w0) / (2 * q)
    cosw = math.cos(w0)
    b = [1 + alpha * a, -2 * cosw, 1 - alpha * a]
    a_ = [1 + alpha / a, -2 * cosw, 1 - alpha / a]
    return _biquad(x, np.array(b) / a_[0], np.array(a_) / a_[0])


def lowpass(x: np.ndarray, cutoff: float, order: int = 2) -> np.ndarray:
    b, a = butter(order, cutoff / (SR / 2))
    return _biquad(x, b, a)


def highpass(x: np.ndarray, cutoff: float, order: int = 2) -> np.ndarray:
    b, a = butter(order, cutoff / (SR / 2), btype="high")
    return _biquad(x, b, a)


def bandpass(x: np.ndarray, lo: float, hi: float, order: int = 2) -> np.ndarray:
    b, a = butter(order, [lo / (SR / 2), hi / (SR / 2)], btype="band")
    return _biquad(x, b, a)


def _fade(x: np.ndarray, ms: float = 4.0) -> np.ndarray:
    """Short fade in/out to avoid clicks at the note edges."""
    n = int(SR * ms / 1000)
    if len(x) > 2 * n:
        ramp = np.linspace(0, 1, n, dtype="float32")
        x[:n] *= ramp
        x[-n:] *= ramp[::-1]
    return x


def _adsr(n: int, attack: float, release: float, decay: float = 0.0, sustain: float = 1.0) -> np.ndarray:
    env = np.ones(n, dtype="float32")
    a = min(n, int(SR * attack))
    if a:
        env[:a] = np.linspace(0, 1, a, dtype="float32") ** 0.7
    r = min(n, int(SR * release))
    if r:
        env[-r:] *= np.linspace(1, 0, r, dtype="float32") ** 1.5
    if decay > 0:
        d = min(n, int(SR * decay))
        if d:
            env[:d] *= np.linspace(1, sustain, d, dtype="float32")
    return env


# ---------------------------------------------------------------------------
# Plucked strings
# ---------------------------------------------------------------------------
def _pluck(freq: float, dur: float, bright: float, decay: float, pick: float, max_partials: int = 40) -> np.ndarray:
    """Decaying harmonic series with a pick-position comb plus a short pick-noise burst."""
    n = int(dur * SR)
    t = np.arange(n, dtype="float64") / SR
    out = np.zeros(n, dtype="float64")
    k = 1
    while k <= max_partials and freq * k < SR * 0.45:
        fk = freq * k * (1 + 0.0003 * k * k)  # slight string inharmonicity
        amp = (1.0 / k) * np.exp(-(k - 1) * (1.0 - bright) * 0.6) * math.cos(math.pi * k * pick)
        tau = decay / (1 + 0.22 * (k - 1) * bright)  # high partials die first
        out += amp * np.exp(-t / tau) * np.sin(2 * math.pi * fk * t + _rng.uniform(0, 2 * math.pi))
        k += 1
    click_n = int(0.010 * SR)
    click = _rng.standard_normal(click_n) * np.exp(-np.arange(click_n) / (0.0025 * SR))
    click = bandpass(click.astype("float32"), 1500, 9000).astype("float64")
    out[:click_n] += 0.35 * bright * click
    peak = np.abs(out).max()
    return (out / peak if peak else out).astype("float32")


def _balalaika(freq: float, dur: float) -> np.ndarray:
    x = _pluck(freq, dur, bright=1.0, decay=0.75, pick=0.11)
    x = peak_eq(x, 380, 5, 1.2)
    x = peak_eq(x, 1150, 4, 1.0)
    x = highpass(x, 160)
    return x


def _guitar(freq: float, dur: float) -> np.ndarray:
    x = _pluck(freq, dur, bright=0.65, decay=2.6, pick=0.16)
    x = peak_eq(x, 105, 5, 1.1)
    x = peak_eq(x, 260, 3, 1.2)
    return x


def _gusli(freq: float, dur: float) -> np.ndarray:
    x = _pluck(freq, dur, bright=0.85, decay=3.4, pick=0.22)
    x = x + 0.5 * np.roll(x, 90)  # a doubled, slightly detuned string: shimmer
    x = peak_eq(x, 190, 3, 1.3)
    x = peak_eq(x, 800, 2, 1.0)
    return (x / np.abs(x).max()).astype("float32")


def _bass(freq: float, dur: float) -> np.ndarray:
    x = _pluck(freq, dur, bright=0.45, decay=2.0, pick=0.08, max_partials=14)
    x = lowpass(x, 700)
    return peak_eq(x, 90, 4, 1.0)


# ---------------------------------------------------------------------------
# Sustained instruments (reeds, air, bowed)
# ---------------------------------------------------------------------------
def _harmonic_series(freq: float, dur: float, amps: list[float], vib_hz: float, vib_depth: float,
                     attack: float, release: float, detune_cents: float = 0.0, vib_delay: float = 0.15) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n, dtype="float64") / SR
    vibrato = np.clip((t - vib_delay) / 0.4, 0, 1) * vib_depth * np.sin(2 * math.pi * vib_hz * t)
    out = np.zeros(n, dtype="float64")
    voices = [0.0] if not detune_cents else [-detune_cents / 2, detune_cents / 2]
    for cents in voices:
        f = freq * 2 ** (cents / 1200)
        phase = 2 * math.pi * f * t + f / freq * vibrato
        for k, amp in enumerate(amps, start=1):
            if f * k >= SR * 0.45:
                break
            out += amp * np.sin(k * phase + _rng.uniform(0, 2 * math.pi))
    out *= _adsr(n, attack, release)
    peak = np.abs(out).max()
    return (out / peak if peak else out).astype("float32")


def _garmon(freq: float, dur: float) -> np.ndarray:
    """Reed with two slightly detuned reeds (musette) — the 'squeeze' of a garmon/bayan."""
    amps = [(1.0 if k % 2 else 1.25) / k for k in range(1, 26)]
    x = _harmonic_series(freq, dur, amps, vib_hz=5.0, vib_depth=0.004, attack=0.045, release=0.09,
                         detune_cents=14)
    x = peak_eq(x, 900, 3, 0.9)
    return lowpass(x, 5200)


def _flute(freq: float, dur: float) -> np.ndarray:
    n = int(dur * SR)
    x = _harmonic_series(freq, dur, [1.0, 0.12, 0.045], vib_hz=5.2, vib_depth=0.006, attack=0.06,
                         release=0.12, vib_delay=0.25)
    breath = bandpass(_rng.standard_normal(n).astype("float32"), 1200, 5000)
    breath *= _adsr(n, 0.03, 0.12) * 0.06
    return x + breath


def _violin(freq: float, dur: float) -> np.ndarray:
    amps = [1.0 / k for k in range(1, 30)]
    x = _harmonic_series(freq, dur, amps, vib_hz=5.6, vib_depth=0.009, attack=0.13, release=0.16,
                         vib_delay=0.22)
    x = lowpass(x, 2600)
    return peak_eq(x, 1500, 2, 1.0)


def _gudok(freq: float, dur: float) -> np.ndarray:
    """Low bowed string (gudok) — dark drones under the mix."""
    amps = [1.0 / k for k in range(1, 22)]
    x = _harmonic_series(freq, dur, amps, vib_hz=4.2, vib_depth=0.005, attack=0.30, release=0.35,
                         vib_delay=0.5, detune_cents=6)
    x = lowpass(x, 900)
    return peak_eq(x, 120, 4, 1.1)


def _bilo(freq: float, dur: float) -> np.ndarray:
    """Struck metal plate: inharmonic partials with a long ring."""
    n = int(dur * SR)
    t = np.arange(n, dtype="float64") / SR
    out = np.zeros(n, dtype="float64")
    for ratio, amp, tau in [(1.0, 1.0, 3.4), (2.76, 0.55, 2.0), (5.40, 0.30, 1.1), (8.93, 0.15, 0.6)]:
        out += amp * np.exp(-t / tau) * np.sin(2 * math.pi * freq * ratio * t)
    strike = _rng.standard_normal(int(0.008 * SR)) * np.exp(-np.arange(int(0.008 * SR)) / (0.0015 * SR))
    out[: len(strike)] += highpass(strike.astype("float32"), 3000) * 0.5
    return (out / np.abs(out).max()).astype("float32")


# ---------------------------------------------------------------------------
# Percussion
# ---------------------------------------------------------------------------
def _tambourine(_freq: float, dur: float) -> np.ndarray:
    n = int(0.16 * SR)
    t = np.arange(n) / SR
    x = highpass(_rng.standard_normal(n).astype("float32"), 5500, 3) * np.exp(-t / 0.045)
    return _fade(x, 2)


def _drum(_freq: float, dur: float) -> np.ndarray:
    n = int(0.32 * SR)
    t = np.arange(n) / SR
    f = 55 + 95 * np.exp(-t / 0.045)
    x = np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t / 0.11)
    click = _rng.standard_normal(n) * np.exp(-t / 0.004) * 0.4
    return _fade((x + click).astype("float32"), 2)


def _spoons(_freq: float, dur: float) -> np.ndarray:
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    x = bandpass(_rng.standard_normal(n).astype("float32"), 1800, 5500, 2) * np.exp(-t / 0.008)
    second = np.zeros(n, dtype="float32")
    off = int(0.026 * SR)
    second[off:] = x[: n - off] * 0.7  # the second spoon follows the first
    return _fade(x + second, 1)


# ---------------------------------------------------------------------------
# Instrument registry
# ---------------------------------------------------------------------------
INSTRUMENTS = {
    # name: (generator, low midi, high midi, gain)
    "Балалайка": (_balalaika, 64, 91, 0.9),
    "Гитара": (_guitar, 40, 76, 0.8),
    "Гусли": (_gusli, 53, 88, 0.8),
    "Гармонь": (_garmon, 48, 84, 0.6),
    "Свирель": (_flute, 72, 93, 0.7),
    "Скрипка": (_violin, 55, 84, 0.6),
    "Гудок": (_gudok, 36, 60, 0.55),
    "Било": (_bilo, 50, 74, 0.5),
    "Бас": (_bass, 28, 50, 0.9),
    "Бубен": (_tambourine, 60, 60, 0.5),
    "Барабан": (_drum, 36, 36, 0.9),
    "Ложки": (_spoons, 76, 76, 0.5),
}
SUSTAINED = {"Гармонь", "Свирель", "Скрипка", "Гудок"}
PERCUSSION = {"Бубен", "Барабан", "Ложки"}
MAX_LEN = 4.0  # seconds; longer notes are cut (re-attacked for plucked instruments)

_cache: dict[tuple, np.ndarray] = {}


def note_sample(instrument: str, midi: int, dur: float = MAX_LEN) -> np.ndarray:
    """A cached sample of one note. Sustained instruments get their true length (rounded)."""
    if instrument in SUSTAINED:
        dur = max(0.08, round(dur, 1))
    key = (instrument, midi, round(dur, 2) if instrument in SUSTAINED else MAX_LEN)
    if key not in _cache:
        gen = INSTRUMENTS[instrument][0]
        _cache[key] = gen(midi_hz(midi), min(dur, MAX_LEN))
    return _cache[key]


def reset_cache() -> None:
    _cache.clear()


_real: dict = {}


def real_instrument(name: str):
    """A bank with real recordings of this instrument, if one is installed (sf2play.py).

    Балалайка, гусли and гармонь have banks; without a bank the synthesized version is used.
    """
    if name not in _real:
        try:
            import sf2play
            _real[name] = sf2play.available().get(name) or False
        except Exception:  # noqa: BLE001 - no banks / broken bank: fall back to synthesis
            _real[name] = False
    return _real[name] or None


def real_names() -> list[str]:
    """Studio instruments for which a real-recording bank is installed."""
    return [n for n in INSTRUMENTS if real_instrument(n) is not None]


def track(instrument: str, notes: list[Note], length: float, gain: float = 1.0) -> np.ndarray:
    """Render notes into a mono float32 buffer of `length` seconds
    (stereo (n, 2) for instruments played from real-recording banks)."""
    real = real_instrument(instrument)
    if real is not None:
        return real.track(notes, length, gain * INSTRUMENTS[instrument][3])
    out = np.zeros(int(length * SR) + SR, dtype="float32")
    inst_gain = INSTRUMENTS[instrument][3] * gain
    sustained = instrument in SUSTAINED
    for note in notes:
        n = int(note.dur * SR)
        start = int(note.start * SR)
        if sustained:
            sample = note_sample(instrument, note.midi, note.dur + 0.2)[: n + int(0.2 * SR)]
            out[start: start + len(sample)] += sample * note.vel * inst_gain
        else:
            sample = note_sample(instrument, note.midi)
            if note.dur < MAX_LEN:  # damp the string when the next note starts
                sample = sample[: int((note.dur + 0.06) * SR)].copy()
                tail = int(0.06 * SR)
                sample[-tail:] *= np.linspace(1, 0, tail, dtype="float32")
            out[start: start + len(sample)] += sample * note.vel * inst_gain
    return out[: int(length * SR)]


# ---------------------------------------------------------------------------
# Mix effects
# ---------------------------------------------------------------------------
def _comb(src: np.ndarray, d: int, g: float) -> np.ndarray:
    blocks = len(src) // d + 1
    padded = np.pad(src, (0, blocks * d - len(src)))
    cmb = padded.reshape(blocks, d)
    acc = np.empty_like(cmb)
    prev = np.zeros(d, dtype="float32")
    for i in range(blocks):
        prev = cmb[i] + g * prev
        acc[i] = prev
    return acc.reshape(-1)[: len(src)]


def _allpass(src: np.ndarray, d: int, g: float) -> np.ndarray:
    blocks = len(src) // d + 1
    padded = np.pad(src, (0, blocks * d - len(src)))
    x = padded.reshape(blocks, d)
    out = np.empty_like(x)
    prev_y = np.zeros(d, dtype="float32")
    for i in range(blocks):
        prev_x = x[i - 1] if i else np.zeros(d, dtype="float32")
        out[i] = -g * x[i] + prev_x + g * prev_y
        prev_y = out[i]
    return out.reshape(-1)[: len(src)]


def wet_reverb(x: np.ndarray, size: float = 1.0, sr: int = SR) -> np.ndarray:
    """Schroeder reverb (4 combs + 2 allpasses) of a stereo (n, 2) signal: the wet part only."""
    out = np.zeros_like(x)
    for ch in range(x.shape[1]):
        y = np.zeros_like(x[:, ch])
        for delay_ms, g in [(29.7, 0.78), (37.1, 0.76), (41.1, 0.74), (43.7, 0.72)]:
            y += _comb(x[:, ch], int(sr * delay_ms * size / 1000), g)
        y /= 4
        for delay_ms, g in [(5.0, 0.7), (1.7, 0.7)]:  # allpass diffusers
            y = _allpass(y, int(sr * delay_ms / 1000), g)
        out[:, ch] = y
    return out


def reverb(x: np.ndarray, amount: float = 0.2, size: float = 1.0, sr: int = SR) -> np.ndarray:
    """Dry signal plus its reverb (block-vectorised; see wet_reverb)."""
    return x if amount <= 0 else x + wet_reverb(x, size, sr) * amount * 1.6


def master(stereo: np.ndarray) -> np.ndarray:
    """Soft limiting and normalisation to -1 dBFS."""
    peak = np.abs(stereo).max()
    if peak > 0:
        stereo = stereo / peak * 1.2
        stereo = np.tanh(stereo * 1.1) / math.tanh(1.1) * 0.5  # gentle saturation
    peak = np.abs(stereo).max()
    if peak > 0:
        stereo = stereo / peak * 10 ** (-1 / 20)
    return stereo.astype("float32")


def make_loop(stereo: np.ndarray, tail: float = 1.5, sr: int = SR) -> np.ndarray:
    """Fold the reverb tail of the last `tail` seconds onto the start: a seamless loop."""
    n = int(tail * sr)
    if len(stereo) <= n:
        return stereo
    body = stereo[:-n].copy()
    body[:n] += stereo[-n:]
    return body


def resample(stereo: np.ndarray, to_sr: int, sr: int = SR) -> np.ndarray:
    """Change the sample rate of a stereo (n, 2) signal (e.g. 44.1 kHz -> 22.05 kHz for the game)."""
    from math import gcd
    from scipy.signal import resample_poly

    g = gcd(sr, to_sr)
    mono = resample_poly(stereo, to_sr // g, sr // g, axis=0)
    return mono.astype("float32")
