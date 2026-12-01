"""
Plays notes from SoundFont 2 banks with real recordings (see sf2bank.py) in numpy.

A simplified SF2 engine: key/velocity ranges, root key and tuning, resampling, loops,
volume envelope, attenuation, stereo pan. No modulators and no filters, and the gusli
bank (sampled as strums without key ranges) gets an explicit strum-selection rule.
"""
from __future__ import annotations

import re
import struct
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

from sf2bank import (ATTENUATION, ATTACK, Bank, COARSE_TUNE, DECAY, FINE_TUNE, HOLD, KEY_RANGE, PAN,
                     RELEASE, ROOT_KEY, SAMPLE_MODES, SUSTAIN, VEL_RANGE)

SR = 44100
# studio instrument name -> (bank file, program number or None = first)
REAL_BANKS = {"Балалайка": ("Balalaika.sf2", None), "Гусли": ("Gusli.sf2", None), "Гармонь": ("Accordion.sf2", None)}
BANK_DIRS = [Path("G:/Users/arhim/MusicTools/sf2"), Path.home() / "MusicTools" / "sf2"]  # first existing wins
_MAX_SHOT = 6.0  # seconds a one-shot sample may last


def _signed(v: int) -> int:
    return struct.unpack("<h", struct.pack("<H", v & 0xFFFF))[0]


def _seconds(v: int | None) -> float:
    """timecents -> seconds; the SF2 default (-12000) means zero."""
    v = _signed(v if v is not None else -12000)
    return 0.0 if v <= -12000 else 2 ** (v / 1200)


class RealInstrument:
    def __init__(self, bank_path: Path, program: int | None = None):
        self.bank = Bank(bank_path)
        self.preset = self.bank.find(program)
        self.instruments = []
        seen = set()
        for zone in self.preset.zones:  # the balalaika bank lists its instrument twice
            if zone.instrument is not None and zone.instrument not in seen:
                seen.add(zone.instrument)
                self.instruments.append((self.bank.instruments[zone.instrument], zone.gens))
        self._pitch_cache: dict = {}
        self._strums = self._strum_groups()  # only for banks whose zones have no key ranges

    # -- zone selection ---------------------------------------------------------
    def _strum_groups(self) -> dict | None:
        """Group zones by sample name for banks without key ranges (the gusli strums)."""
        inst, _ = self.instruments[0]
        if any(KEY_RANGE in z.gens for z in inst.zones if z.sample is not None):
            return None
        groups: dict = {}
        for index, z in enumerate(inst.zones):
            if z.sample is None:
                continue
            m = re.match(r"(.*?)(?:_RR(\d))?([LR])$", self.bank.samples[z.sample].name.rstrip(b"\0").decode("latin-1"))
            base = (m.group(1) if m else str(index)).lower()
            groups.setdefault(base, []).append(index)
        return groups

    def _zones_for(self, key: int, velocity: float, duration: float, salt: int) -> list[tuple]:
        """[(instrument, global gens, zone, note gens)] to play for a note."""
        inst, preset_gens = self.instruments[0]
        glob = inst.zones[0].gens if inst.zones and inst.zones[0].sample is None else {}
        if self._strums:
            short = duration < 0.25 or velocity < 0.35
            if short:
                bases = sorted(b for b in self._strums if b.startswith("pm"))
                base = bases[salt % max(1, len(bases))]
            else:
                base = ("6_str_h" if key >= 72 else "6_str_l") if "6_str_h" in self._strums else sorted(self._strums)[0]
                if key < 60 and "3_str_l" in self._strums:
                    base = "3_str_l"
            indices = self._strums.get(base, [])
            rr = [i for i in indices if f"_rr{salt % 2 + 1}" in self.bank.samples[inst.zones[i].sample].name.decode("latin-1").lower()]
            chosen = rr or indices
            return [(inst, glob, inst.zones[i], {**preset_gens, **inst.zones[i].gens}) for i in chosen]
        out = []
        for inst, preset_gens in self.instruments:
            glob = inst.zones[0].gens if inst.zones and inst.zones[0].sample is None else {}
            lo, hi = preset_gens.get(KEY_RANGE, (0, 127))
            if not lo <= key <= hi:
                continue
            for z in inst.zones:
                if z.sample is None:
                    continue
                lo, hi = z.gens.get(KEY_RANGE, (0, 127))
                if not lo <= key <= hi:
                    continue
                vlo, vhi = z.gens.get(VEL_RANGE, preset_gens.get(VEL_RANGE, (0, 127)))
                if not vlo <= velocity * 127 <= vhi:
                    continue
                out.append((inst, glob, z, {**preset_gens, **z.gens}))
        return out

    # -- playback ---------------------------------------------------------------
    def _pitched(self, sample, cents: float, semis: float) -> np.ndarray:
        """Sample resampled once to studio pitch and rate (cached by sample record and ratio)."""
        ratio = 2 ** (semis / 12 + cents / 1200)
        key_ = (sample.start, round(ratio, 5))
        if key_ not in self._pitch_cache:
            frac = Fraction(SR / (sample.rate * ratio)).limit_denominator(2000)
            self._pitch_cache[key_] = resample_poly(self.bank.sample_data(sample), frac.numerator, frac.denominator).astype("float32")
        return self._pitch_cache[key_]

    def note(self, key: int, velocity: float, duration: float, salt: int = 0, damp: bool = False) -> np.ndarray:
        """Render one note into a stereo (n, 2) float32 buffer at SR (44.1 kHz).

        damp: the same key is re-struck right after (tremolo) -> the string is muted quickly.
        """
        note_end = int(duration * SR)
        voices = []
        for inst, glob, z, gens in self._zones_for(key, velocity, duration, salt):
            sample = self.bank.samples[z.sample]
            g = {**glob, **gens}
            percussive = self._strums is not None and sample.name.lower().startswith(b"pm")
            semis = 0 if percussive else key - g.get(ROOT_KEY, sample.original_pitch)
            cents = 0.0 if percussive else (g.get(COARSE_TUNE, 0) + g.get(FINE_TUNE, 0) / 100) * 100 + sample.pitch_correction
            data = self._pitched(sample, cents, semis)
            loop_start, loop_end = sample.loop_start - sample.start, sample.loop_end - sample.start
            looping = (g.get(SAMPLE_MODES, glob.get(SAMPLE_MODES, 0)) & 1) and loop_end > loop_start
            # volume envelope: attack, hold until note-off (or the bank's hold time), release
            attack = max(0.002, _seconds(g.get(ATTACK)))
            hold = _seconds(g.get(HOLD))
            release = 0.08 if damp else max(0.01, _seconds(g.get(RELEASE)))
            sustain_db = -g.get(SUSTAIN, 0) / 10.0
            gate = note_end if hold <= 0 else min(note_end, int(hold * SR))
            tail = gate + int(release * 4 * SR)  # release faded to about -83 dB
            if looping:
                need = min(int(_MAX_SHOT * SR), tail)
                head, loop = data[:loop_start], data[loop_start:loop_end]
                voice = np.zeros(need, dtype="float32")
                voice[: min(len(head), need)] = head[:need]
                pos = min(len(head), need)
                while pos < need and len(loop):
                    chunk = loop[: need - pos]
                    voice[pos:pos + len(chunk)] = chunk
                    pos += len(chunk)
            else:
                need = min(len(data), tail, int(_MAX_SHOT * SR))
                voice = data[:need].copy()
            length = len(voice)
            env = np.ones(length, dtype="float32")
            a = min(length, int(attack * SR))
            if a > 1:
                env[:a] = np.linspace(0, 1, a, dtype="float32")
            if sustain_db < -60:  # the bank cuts the note at the end of its hold phase
                env[gate:] = 0.0
            elif sustain_db < 0:  # decay to a sustain level after the hold phase
                decay = max(0.01, _seconds(g.get(DECAY)))
                level = 10 ** (sustain_db / 20)
                start = min(length, int(hold * SR))
                t = np.arange(length - start, dtype="float32") / SR
                env[start:] = level + (1 - level) * np.exp(-t / (decay / 6.9))
            if gate < length:
                env[gate:] *= np.exp(-np.arange(length - gate, dtype="float32") / (release * SR / 6.9))
            voices.append((voice * env, _signed(g.get(PAN, 0)) / 500.0, 10 ** (-g.get(ATTENUATION, 0) / 200.0)))
        out = np.zeros((max([len(v) for v, _, _ in voices] + [0]), 2), dtype="float32")
        for voice, pan, atten in voices:
            peak = float(np.abs(voice).max())
            if peak < 1e-5:
                continue
            voice = voice / peak * 0.7 * (0.45 + 0.55 * velocity) * atten
            left, right = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
            out[: len(voice), 0] += voice * left * 1.41
            out[: len(voice), 1] += voice * right * 1.41
        return out

    def track(self, notes, length: float, gain: float = 1.0) -> np.ndarray:
        """Render Note objects (from synth.py) into a stereo (n, 2) buffer; identical notes are cached."""
        out = np.zeros((int(length * SR) + SR, 2), dtype="float32")
        cache: dict = {}
        starts = {}
        for note in sorted(notes, key=lambda n: n.start):
            starts.setdefault(note.midi, []).append(note.start)
        for note in notes:
            # tremolo: the same key is struck again within 0.2 s -> mute the string in between
            same = starts[note.midi]
            damp = any(0 < other - (note.start + note.dur) < 0.2 for other in same)
            key_ = (note.midi, round(note.vel, 1), round(note.dur, 2), int(note.start * 1000) % 2, damp)
            if key_ not in cache:
                cache[key_] = self.note(note.midi, min(1.0, note.vel), note.dur, int(note.start * 1000) + note.midi, damp)
            voice = cache[key_]
            start = int(note.start * SR)
            n = min(len(voice), len(out) - start)
            if n > 0:
                out[start:start + n] += voice[:n]
        return out[: int(length * SR)] * gain


_available: dict | None = None


_available: dict | None = None


def available() -> dict:
    """{studio instrument name: RealInstrument} for every bank found on this machine."""
    global _available
    if _available is None:
        _available = {}
        for name, (file, program) in REAL_BANKS.items():
            path = next((d / file for d in BANK_DIRS if (d / file).is_file()), None)
            if path is not None:
                try:
                    _available[name] = RealInstrument(path, program)
                except Exception:  # noqa: BLE001 - a broken bank falls back to synthesis
                    pass
    return _available
