"""
Finished tracks of the game (the generated WAV files: a mix without notes) loaded into
the studio and edited as audio: sound settings per section, cutting a passage out,
copying a passage within the track, or replacing a passage with a fragment the studio
composes in the same key and tempo.
"""
from __future__ import annotations

import math
import wave
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import soundfile as sf

from mixer import Sound, gate, shelf
from synth import SR, resample, wet_reverb

# stem -> (bpm, tonic, mode, title): the keys and tempos the tracks were generated with
# (tools/make_music_v3.py). Unknown files get a 4/4 grid at 100 bpm.
LEGACY = {
    "mus_menu_v3": (68, "Ля", "natural_minor", "Меню"),
    "mus_world_v3": (84, "Ми", "dorian", "Странствие по миру"),
    "mus_battle_v3": (138, "Ля", "natural_minor", "Бой (налёт)"),
    "mus_boss_v3": (132, "Ми", "harmonic_minor", "Босс"),
    "mus_dungeon_base_v3": (58, "Ре", "harmonic_minor", "Данж"),
    "mus_dungeon_dark_v3": (54, "Ля", "phrygian", "Тёмный данж"),
    "mus_festival_v3": (144, "Ре", "natural_minor", "Праздник в городе"),
    "mus_city_day_v3": (80, "До", "major", "Город — день"),
    "mus_city_night_v3": (60, "Ля", "natural_minor", "Город — ночь"),
    "mus_city_spring_v3": (86, "Ре", "dorian", "Город — весна"),
    "mus_city_summer_v3": (82, "До", "major", "Город — лето"),
    "mus_city_autumn_v3": (74, "Ля", "natural_minor", "Город — осень"),
    "mus_city_winter_v3": (56, "Ми", "natural_minor", "Город — зима"),
}
MODE_RU = {"major": "мажор", "natural_minor": "минор", "harmonic_minor": "гарм. минор",
           "dorian": "дорийский", "phrygian": "фригийский"}
FADE = 0.25  # seconds of crossfade at the edges of a spliced fragment


@dataclass
class LegacyTrack:
    path: Path
    audio: np.ndarray  # (n, 2) float32, the file's sample rate
    sr: int
    bpm: int
    tonic: str
    mode: str
    title: str
    meter: int = 4
    recipe: SimpleNamespace = field(init=False)  # what the bar ruler needs

    def __post_init__(self):
        bar_dur = self.meter * 60 / self.bpm
        self.recipe = SimpleNamespace(bars=max(1, math.ceil(self.seconds / bar_dur - 1e-6)), meter=self.meter,
                                      beats_per_sec=self.bpm / 60, form=[])

    @property
    def seconds(self) -> float:
        return len(self.audio) / self.sr

    def bar_times(self, bar0: int, bar1: int) -> tuple[float, float]:
        bar_dur = self.meter * 60 / self.bpm
        return bar0 * bar_dur, min(bar1 * bar_dur, self.seconds)


def found(music_dir: Path) -> list[Path]:
    """Every WAV of the game's music folder, known ones first by their table order."""
    files = sorted(p for p in music_dir.glob("*.wav"))
    order = {stem: i for i, stem in enumerate(LEGACY)}
    return sorted(files, key=lambda p: (order.get(p.stem, 999), p.stem))


def load(path: Path) -> LegacyTrack:
    data, sr = sf.read(str(path), dtype="float32", always_2d=True)
    if data.shape[1] == 1:
        data = np.stack([data[:, 0], data[:, 0]], axis=1)
    bpm, tonic, mode, title = LEGACY.get(path.stem, (100, "Ля", "natural_minor", path.stem))
    return LegacyTrack(path, data, sr, bpm, tonic, mode, title)


# ---------------------------------------------------------------------------
# Audio edits: every function returns a new array, the input stays intact
# ---------------------------------------------------------------------------
def process(track: LegacyTrack, base: np.ndarray, sound: Sound, sections=()) -> np.ndarray:
    """Mixer settings for a finished track: volume (sound.lead), tone, reverb; per section too."""
    sr = track.sr
    out = shelf(base, sound.low, sound.treble, sr) * 10 ** (sound.lead / 20)
    if sound.reverb:
        out = out + wet_reverb(out, 1.0, sr) * sound.reverb * 1.6
    n = len(base)
    for sec in sections:
        t0, t1 = track.bar_times(sec.bar0, sec.bar1)
        inside = shelf(base, sec.sound.low, sec.sound.treble, sr) * 10 ** (sec.sound.lead / 20)
        out = out + (inside - base) * gate(n, t0, t1, 0.12, sr)[:, None]
        if sec.sound.reverb:
            out = out + wet_reverb(base * gate(n, t0, t1, 0.12, sr)[:, None], 1.0, sr) * sec.sound.reverb * 1.6
    return out.astype("float32")


def mute(track: LegacyTrack, base: np.ndarray, bar0: int, bar1: int) -> np.ndarray:
    """Silence the bars with short fades (a passage is cut out, the timing stays)."""
    t0, t1 = track.bar_times(bar0, bar1)
    out = base.copy()
    out *= (1.0 - gate(len(base), t0, t1, 0.03, track.sr))[:, None]
    return out


def copy_over(track: LegacyTrack, base: np.ndarray, src: tuple[float, float], dst: float) -> np.ndarray:
    """Lay a copy of the passage src over the track starting at dst seconds."""
    sr = track.sr
    s0, s1 = int(src[0] * sr), int(src[1] * sr)
    d0 = min(int(dst * sr), len(base))
    length = min(s1 - s0, len(base) - d0)
    if length <= 0:
        return base.copy()
    out = base.copy()
    g = gate(len(base), d0 / sr, (d0 + length) / sr, 0.03, sr)[:, None]
    out[d0:d0 + length] = base[d0:d0 + length] * (1 - g[d0:d0 + length]) + base[s0:s0 + length] * g[d0:d0 + length]
    return out


def splice(track: LegacyTrack, base: np.ndarray, bar0: int, bar1: int, fragment: np.ndarray) -> np.ndarray:
    """Replace the bars with a fragment of the same length (crossfaded at both edges)."""
    t0, t1 = track.bar_times(bar0, bar1)
    a, b = int(t0 * track.sr), int(t1 * track.sr)
    frag = fragment[: b - a]
    if len(frag) < b - a:  # pad a short fragment with silence
        frag = np.concatenate([frag, np.zeros((b - a - len(frag), 2), dtype="float32")])
    level = float(np.sqrt((base[a:b].astype("float64") ** 2).mean()))
    frag_level = float(np.sqrt((frag.astype("float64") ** 2).mean()))
    if frag_level > 1e-6:  # as loud as the passage it replaces
        frag = frag * min(4.0, level / frag_level)
    out = base.copy()
    f = int(FADE * track.sr)
    w = np.linspace(0, 1, f, dtype="float32")[:, None]
    out[a:a + f] = base[a:a + f] * (1 - w) + frag[:f] * w
    out[a + f:b - f] = frag[f:len(frag) - f] if b - a > 2 * f else frag
    if b - a > 2 * f:
        out[b - f:b] = frag[len(frag) - f:] * (1 - w[::-1]) + base[b - f:b] * w[::-1]
    return out


def studio_fragment(track: LegacyTrack, bars: int, preset, seed: int, lead: str | None = None) -> np.ndarray:
    """A fragment of `bars` bars composed in the track's key and tempo, at the track's rate."""
    from compose import compose, render

    seconds = bars * track.meter * 60 / track.bpm
    tune = compose(preset, seed=seed, bpm=track.bpm, tonic=track.tonic, mode=track.mode, lead=lead, seconds=seconds)
    frag = render(tune, loop=False)
    need = int(round(seconds * SR))
    frag = frag[:need] if len(frag) >= need else np.concatenate([frag, np.zeros((need - len(frag), 2), dtype="float32")])
    return frag if track.sr == SR else resample(frag, track.sr, SR)


def to_wav_pcm(audio: np.ndarray) -> np.ndarray:
    """float32 stereo -> int16 samples for wave.writeframes."""
    return (np.clip(audio, -1, 1) * 32767).astype("<i2")


def write_wav(path: Path, audio: np.ndarray, sr: int) -> None:
    """Stereo float32 -> 16-bit PCM WAV."""
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(to_wav_pcm(audio).tobytes())
