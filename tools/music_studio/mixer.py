"""
Mixer and sound shaping of a Tune: volume per instrument group, tone (treble / low
shelves), reverb amount — for the whole track, and as adjustments limited to selected
bars (sections with smooth edges, so the sound changes without a click).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.signal import lfilter

from synth import PERCUSSION, SR, make_loop, master, track, wet_reverb

LEAD, CHORDS, BASS, DRUMS = "lead", "chords", "bass", "drums"
GROUPS = ((LEAD, "Мелодия"), (CHORDS, "Аккомпанемент"), (BASS, "Бас"), (DRUMS, "Ударные"))
GAIN_RANGE, TONE_RANGE = (-24.0, 6.0), (-12.0, 12.0)


@dataclass
class Sound:
    """Slider values. Gains and tone shelves in dB; reverb 0..1 (None = as in the scene)."""
    lead: float = 0.0
    chords: float = 0.0
    bass: float = 0.0
    drums: float = 0.0
    treble: float = 0.0
    low: float = 0.0
    reverb: float | None = None
    lead_instrument: str | None = None  # sections only: melody played by another instrument

    def is_neutral(self) -> bool:
        return (not any(getattr(self, g) for g, _ in GROUPS) and not self.treble and not self.low
                and not self.reverb and not self.lead_instrument)


@dataclass
class Section:
    """Sound adjustments for bars [bar0, bar1): gains are relative to the track, the
    shelves and the reverb are added on top of the track settings."""
    bar0: int
    bar1: int
    sound: Sound = field(default_factory=Sound)


def group_of(index: int, instrument: str) -> str:
    if index == 0:
        return LEAD
    if instrument in PERCUSSION:
        return DRUMS
    return BASS if instrument in ("Бас", "Гудок") else CHORDS


def track_buffer(tune, index: int, instrument: str, notes, gain: float, cache: dict | None) -> np.ndarray:
    """Rendered track, reused from the cache while its notes are unchanged."""
    key = (index, instrument, len(notes), hash(tuple((round(x.start, 4), round(x.dur, 4), x.midi, round(x.vel, 3)) for x in notes)))
    if cache is not None and key in cache:
        return cache[key]
    mono = track(instrument, notes, tune.seconds, gain)
    if cache is not None:
        cache[key] = mono
    return mono


def to_stereo(mono: np.ndarray, instrument: str, pan: float, n: int) -> np.ndarray:
    if mono.ndim == 2:  # real-recording instrument: already stereo
        out = np.zeros((n, 2), dtype="float32")
        m = min(n, len(mono))
        out[:m] = mono[:m]
        return out
    out = np.zeros((n, 2), dtype="float32")
    m = min(n, len(mono))
    if instrument in PERCUSSION or instrument in ("Бас", "Гудок"):
        out[:m, 0], out[:m, 1] = mono[:m] * (1 - pan), mono[:m] * pan
    else:
        out[:m, 0], out[:m, 1] = mono[:m] * min(1.0, (1 - pan) * 1.3), mono[:m] * min(1.0, pan * 1.3)
    return out


def shelf(x: np.ndarray, low_db: float, treble_db: float, sr: int = SR) -> np.ndarray:
    """Bass shelf at 150 Hz and treble shelf at 4 kHz (RBJ, zero dB = untouched)."""
    if abs(low_db) < 0.01 and abs(treble_db) < 0.01:
        return x
    y = x.astype("float64")
    for f0, gain_db in ((150.0, low_db), (4000.0, treble_db)):
        if abs(gain_db) < 0.01:
            continue
        a = 10 ** (gain_db / 40)
        w0 = 2 * math.pi * f0 / sr
        cosw = math.cos(w0)
        sa = math.sin(w0) / 2 * math.sqrt(a + 1 / a)  # S = 1
        if gain_db > 0:  # high/low shelf boost
            b = [a * ((a + 1) + (a - 1) * cosw + 2 * math.sqrt(a) * sa),
                 -2 * a * ((a - 1) + (a + 1) * cosw),
                 a * ((a + 1) + (a - 1) * cosw - 2 * math.sqrt(a) * sa)]
            a_ = [(a + 1) - (a - 1) * cosw + 2 * math.sqrt(a) * sa,
                  2 * ((a - 1) - (a + 1) * cosw),
                  (a + 1) - (a - 1) * cosw - 2 * math.sqrt(a) * sa]
        else:            # cut: swap the roles
            b = [(a + 1) - (a - 1) * cosw + 2 * math.sqrt(a) * sa,
                 2 * ((a - 1) - (a + 1) * cosw),
                 (a + 1) - (a - 1) * cosw - 2 * math.sqrt(a) * sa]
            a_ = [a * ((a + 1) + (a - 1) * cosw + 2 * math.sqrt(a) * sa),
                  -2 * a * ((a - 1) + (a + 1) * cosw),
                  a * ((a + 1) + (a - 1) * cosw - 2 * math.sqrt(a) * sa)]
        y = lfilter(np.array(b) / a_[0], np.array(a_) / a_[0], y, axis=0)
    return y.astype("float32")


def gate(n: int, t0: float, t1: float, ramp: float = 0.12, sr: int = SR) -> np.ndarray:
    """1 inside [t0, t1], 0 outside, with short linear ramps at the edges."""
    g = np.zeros(n, dtype="float32")
    r = int(ramp * sr)
    a, b = int(t0 * sr), int(t1 * sr)
    g[max(0, a): min(n, b)] = 1.0
    if a > 0 and r:
        g[max(0, a - r): a] = np.linspace(0, 1, min(r, a), dtype="float32")
    if b < n and r:
        g[b: min(n, b + r)] = np.linspace(1, 0, min(r, n - b), dtype="float32")
    return g


def bar_times(tune, bar0: int, bar1: int) -> tuple[float, float]:
    r = tune.recipe
    return bar0 * r.meter / r.beats_per_sec, bar1 * r.meter / r.beats_per_sec


def mix_render(tune, cache: dict | None = None, sound: Sound | None = None, sections=(), loop: bool = True):
    """Render the tune with the mixer settings and section adjustments applied.

    loop: fold the reverb tail into the start (the game loops tracks); False for fragments.
    """
    sound = sound or Sound()
    n = int(tune.seconds * SR)
    buses = {g: np.zeros((n, 2), dtype="float32") for g, _ in GROUPS}
    for index, (instrument, notes, pan, gain) in enumerate(tune.tracks):
        stereo = to_stereo(track_buffer(tune, index, instrument, notes, gain, cache), instrument, pan, n)
        for sec in sections:  # melody of this section on another instrument
            other = sec.sound.lead_instrument
            if index == 0 and other:
                t0, t1 = bar_times(tune, sec.bar0, sec.bar1)
                g = gate(n, t0, t1, 0.02)[:, None]
                inside = [x for x in notes if t0 <= x.start < t1]
                stereo = stereo * (1 - g)
                if inside:
                    stereo = stereo + to_stereo(track_buffer(tune, (99, other), other, inside, 1.0, cache), other, pan, n) * g
        buses[group_of(index, instrument)] += stereo

    dry = np.zeros((n, 2), dtype="float32")
    for g, _ in GROUPS:
        dry += buses[g] * 10 ** (getattr(sound, g) / 20)
    for sec in sections:
        t0, t1 = bar_times(tune, sec.bar0, sec.bar1)
        inside = np.zeros((n, 2), dtype="float32")
        for g, _ in GROUPS:
            inside += buses[g] * 10 ** (getattr(sec.sound, g) / 20)
        plain = sum(buses[g] for g, _ in GROUPS)
        changed = shelf(inside, sec.sound.low, sec.sound.treble) - plain
        dry += changed * gate(n, t0, t1)[:, None]

    amount = tune.reverb if sound.reverb is None else sound.reverb
    if cache is None:
        wet = wet_reverb(dry)
    else:  # the wet signal is linear: reuse it while the dry mix is unchanged (reverb slider only)
        sig = (len(dry), hash(dry.tobytes()))
        wet = cache.get(("wet", sig))
        if wet is None:
            wet = cache[("wet", sig)] = wet_reverb(dry)
    out = dry + wet * amount * 1.6
    for sec in sections:
        if sec.sound.reverb:
            t0, t1 = bar_times(tune, sec.bar0, sec.bar1)
            out += wet_reverb(dry * gate(n, t0, t1)[:, None]) * sec.sound.reverb * 1.6
    return master(make_loop(out, 1.5, SR) if loop else out)
