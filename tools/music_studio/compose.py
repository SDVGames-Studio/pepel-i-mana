"""
Procedural composer for the studio's presets: modes, diatonic chords, motif-based melodies
and a small arrangement for the synthesized instruments from synth.py.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from presets import Preset
from synth import INSTRUMENTS, PERCUSSION, SR, Note, make_loop, master, reverb, track

SCALES = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
    "natural_minor": [0, 2, 3, 5, 7, 8, 10],
    "harmonic_minor": [0, 2, 3, 5, 7, 8, 11],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "major_pentatonic": [0, 2, 4, 7, 9],
    "minor_pentatonic": [0, 3, 5, 7, 10],
}
FAMILIES = {"major": "major", "mixolydian": "major", "major_pentatonic": "major",
            "natural_minor": "minor", "dorian": "minor", "minor_pentatonic": "minor",
            "harmonic_minor": "harmonic", "phrygian": "phrygian"}
# Chord progressions as scale degrees (0 = tonic), one chord per bar, 8 bars each.
PROGRESSIONS = {
    "minor": [[0, 5, 2, 6, 0, 5, 3, 0], [0, 3, 6, 0, 0, 5, 3, 0], [0, 6, 3, 0, 0, 5, 2, 0], [0, 5, 3, 0, 0, 6, 3, 0]],
    "major": [[0, 4, 5, 3, 0, 4, 3, 0], [0, 3, 4, 4, 0, 5, 3, 0], [0, 5, 3, 4, 0, 4, 5, 0], [0, 3, 1, 4, 0, 3, 4, 0]],
    "harmonic": [[0, 5, 4, 0, 0, 5, 3, 4], [0, 4, 5, 4, 0, 6, 5, 4], [0, 3, 6, 5, 0, 5, 4, 0]],
    "phrygian": [[0, 1, 0, 6, 0, 1, 4, 0], [0, 1, 5, 0, 0, 6, 1, 0]],
}
RHYTHMS = {  # per meter: cells, each cell fills one bar (in beats)
    2: [(1, 1), (0.5, 0.5, 1), (0.5, 0.5, 0.5, 0.5), (1.5, 0.5), (0.75, 0.25, 0.5, 0.5), (0.5, 1, 0.5)],
    3: [(1, 1, 1), (1, 0.5, 0.5, 1), (0.5, 0.5, 1, 1), (2, 1), (1, 2), (0.5, 0.5, 0.5, 0.5, 1)],
    4: [(1, 1, 1, 1), (1, 1, 2), (0.5, 0.5, 1, 2), (1.5, 0.5, 1, 1), (2, 2), (1, 0.5, 0.5, 1, 1)],
}
STRUMS = {  # (beat, velocity, direction) of the chord instrument per meter
    2: [(1, 1.0, "down"), (1.5, 0.55, "down"), (2, 0.85, "down"), (2.5, 0.6, "up")],
    3: [(1, 1.0, "down"), (2, 0.6, "down"), (3, 0.75, "up")],
    4: [(1, 1.0, "down"), (2, 0.7, "down"), (2.5, 0.55, "up"), (3, 0.9, "down"), (4, 0.7, "up"), (4.5, 0.6, "up")],
}
STRUMS_CALM = {2: [(1, 1.0, "down"), (2, 0.7, "up")], 3: [(1, 1.0, "down"), (3, 0.7, "up")], 4: [(1, 1.0, "down"), (3, 0.8, "up")]}
TONICS = {"До": 60, "Ре": 62, "Ми": 64, "Фа": 65, "Соль": 67, "Ля": 69, "Си": 71, "Соль диез": 68, "Ре диез": 63, "Фа диез": 66}
TAIL = 1.5  # seconds of reverb tail rendered after the last bar (folded back by make_loop)


@dataclass
class Recipe:
    """Everything needed to re-write part of the melody later without touching the rest."""
    preset: str
    seed: int
    beats_per_sec: float
    meter: int
    bars: int
    tonic_midi: int
    mode: str
    chords: list
    lead: str
    lively: float
    form: list            # A/B per 4-bar phrase
    motif: dict | None    # the theme (rhythm + contour) of the A sections
    melody: list          # raw notes: (start_beat, length_beats, midi, velocity)


@dataclass
class Tune:
    tracks: list = field(default_factory=list)  # (instrument, notes, pan, gain); tracks[0] is the melody
    bpm: int = 120
    seconds: float = 0.0
    reverb: float = 0.15
    mode: str = "natural_minor"
    lead: str = "Балалайка"
    key: str = ""
    recipe: Recipe | None = None


def _snap_scale(mode: str, degrees: list[int]) -> list[int]:
    """Pentatonic modes: fold diatonic degree numbers onto the 5-note scale."""
    scale = SCALES[mode]
    return [d if len(scale) == 7 else round(d * 4 / 6) for d in degrees]


def _degree_midi(tonic: int, mode: str, degree: int) -> int:
    scale = SCALES[mode]
    octave, step = divmod(degree, len(scale))
    return tonic + 12 * octave + scale[step]


def _chord_degrees(mode: str, degree: int) -> list[int]:
    return _snap_scale(mode, [degree, degree + 2, degree + 4])


def _voicing(tonic: int, mode: str, degree: int, lo: int, hi: int, extra: bool = True) -> list[int]:
    """Chord tones of a scale degree inside [lo, hi]: the lowest voicing that fits."""
    scale_len = len(SCALES[mode])
    tones = _chord_degrees(mode, degree)
    if extra:
        tones = tones + [tones[0] + scale_len]  # double the root an octave up
    for base in range(-3 * scale_len, 3 * scale_len):
        notes = sorted(_degree_midi(tonic, mode, base + d) for d in tones)
        if all(lo <= n <= hi for n in notes):
            return notes
    return sorted(_degree_midi(tonic, mode, d) for d in tones[:3])


def _rhythm(meter: int, rng: random.Random, lively: float) -> list[float]:
    """One bar of note lengths (beats); calm scenes prefer longer values."""
    weights = [max(0.15, lively ** max(0, len(c) - 2)) for c in RHYTHMS[meter]]
    return rng.choices(RHYTHMS[meter], weights)[0]


def _melody_shift(tonic: int, mode: str, lead_lo: int, lead_hi: int) -> int:
    """Scale degrees that put the tonic in the middle of the lead instrument range."""
    return round(((lead_lo + lead_hi) / 2 - _degree_midi(tonic, mode, 0)) / 12) * len(SCALES[mode])


def _melody_phrase(tonic, mode, chords, bar0, bars, beats_per_bar, lead_lo, lead_hi, rng, motif=None, lively=0.7, lift=0):
    """Melody for `bars` bars.

    With motif=None a new motif is invented: one rhythm cell per bar and a mostly stepwise
    contour that lands on chord tones on downbeats and cadences on the tonic or the fifth.
    With a motif, its rhythm is reused and its contour followed with small deviations
    (lifted by `lift` scale degrees for a "B" section).
    """
    shift = _melody_shift(tonic, mode, lead_lo, lead_hi)
    degree = (motif["start"] if motif else rng.choice([0, 4, 4, 7])) + shift + lift
    start_degree = degree - shift
    notes, rhythms, contour = [], [], []
    for bar in range(bars):
        rhythm = motif["rhythm"][bar] if motif and bar < len(motif["rhythm"]) else _rhythm(beats_per_bar, rng, lively)
        rhythms.append(list(rhythm))
        beat = 0.0
        chord_tones = _chord_degrees(mode, chords[(bar0 + bar) % len(chords)])
        for i, length in enumerate(rhythm):
            strong, cadence = i == 0, (bar == bars - 1 and i == len(rhythm) - 1)
            if cadence:
                degree = shift + (0 if rng.random() < 0.7 else 4)
                length = max(length, beats_per_bar - beat)
            elif motif and rng.random() < 0.8:  # follow the motif's contour
                degree = motif["contour"][len(contour)] + shift + lift + rng.choice([0, 0, 0, 1, -1])
            elif strong and rng.random() < 0.75:
                near = [t + 7 * k for t in chord_tones for k in (-2, -1, 0, 1, 2)]
                degree = min(near, key=lambda d: abs(d - degree))
            else:
                degree += rng.choices([-2, -1, -1, 0, 1, 1, 2, 3, -3, 4, -4], [1, 4, 4, 1, 4, 4, 2, 1, 1, 0.4, 0.4])[0]
            while not (lead_lo <= _degree_midi(tonic, mode, degree) <= lead_hi):
                degree += 1 if _degree_midi(tonic, mode, degree) < lead_lo else -1
            notes.append(((bar0 + bar) * beats_per_bar + beat, length, _degree_midi(tonic, mode, degree), 0.9 if strong else 0.75))
            contour.append(degree - shift - lift)
            beat += length
    return notes, {"start": start_degree, "rhythm": rhythms, "contour": contour}


def _articulate(instrument: str, notes, beats_per_sec, lively: float, rng: random.Random) -> list[Note]:
    """Instrument-specific articulation: balalaika tremolo on long notes, grace notes for winds."""
    out = []
    for start, length, midi, vel in notes:
        seconds = length / beats_per_sec
        if instrument == "Балалайка" and seconds > 0.45 and rng.random() < 0.45 * lively:
            unit = 0.125  # sixteenth notes
            for k in range(max(2, int(length / unit))):
                out.append(Note(start / beats_per_sec + k * unit / beats_per_sec, unit / beats_per_sec * 0.9,
                                midi, vel * (0.9 if k % 2 == 0 else 0.7)))
            continue
        if instrument in ("Свирель", "Скрипка") and seconds > 0.5 and rng.random() < 0.25:
            out.append(Note(start / beats_per_sec, 0.07, midi + 2, vel * 0.7))  # grace note from above
            out.append(Note(start / beats_per_sec + 0.07, seconds - 0.07, midi, vel))
            continue
        out.append(Note(start / beats_per_sec, seconds * 0.95, midi, vel))
    return out


def _chord_track(instrument, tonic, mode, chords, bars, beats_per_bar, beats_per_sec, strums, rng) -> list[Note]:
    notes = []
    lo, hi = INSTRUMENTS[instrument][1:3]
    for bar in range(bars):
        voicing = _voicing(tonic, mode, chords[bar % len(chords)], max(lo, 50), hi)
        for beat, vel, direction in strums:
            order = voicing if direction == "down" else voicing[::-1]
            stagger = 0.016 if direction == "down" else 0.010
            for k, midi in enumerate(order):
                t = (bar * beats_per_bar + beat - 1) / beats_per_sec + k * stagger
                notes.append(Note(t, 0.35 if instrument == "Балалайка" else 0.8, midi, vel * (0.95 if k == 0 else 0.8)))
    return notes


def _arpeggio_track(instrument, tonic, mode, chords, bars, beats_per_bar, beats_per_sec) -> list[Note]:
    notes = []
    lo, hi = INSTRUMENTS[instrument][1:3]
    for bar in range(bars):
        voicing = _voicing(tonic, mode, chords[bar % len(chords)], max(lo, 55), hi)
        pattern = voicing + voicing[-2::-1]
        while len(pattern) < beats_per_bar * 2:
            pattern = pattern * 2
        for i in range(beats_per_bar * 2):
            notes.append(Note((bar * beats_per_bar + i * 0.5) / beats_per_sec, 0.5 / beats_per_sec * 1.6,
                              pattern[i % len(pattern)], 0.7 if i % 2 == 0 else 0.55))
    return notes


def _garmon_track(tonic, mode, chords, bars, beats_per_bar, beats_per_sec) -> list[Note]:
    """Garmon accompaniment: bass on the beat, chord stabs between."""
    notes = []
    lo, hi = INSTRUMENTS["Гармонь"][1:3]
    for bar in range(bars):
        degree = chords[bar % len(chords)]
        root = _degree_midi(tonic, mode, degree)
        while root > 52:
            root -= 12
        voicing = _voicing(tonic, mode, degree, max(lo, 55), hi)
        for beat in range(1, beats_per_bar + 1):
            if beat == 1:
                notes.append(Note((bar * beats_per_bar) / beats_per_sec, 0.9 / beats_per_sec, root, 0.95))
            for k, midi in enumerate(voicing):
                length = 0.45 if beats_per_bar == 2 else (beats_per_bar - 1) * 0.25 + 0.1
                notes.append(Note((bar * beats_per_bar + beat - 1) / beats_per_sec + k * 0.012, length, midi, 0.7))
    return notes


def _bass_track(tonic, mode, chords, bars, beats_per_bar, beats_per_sec) -> list[Note]:
    notes = []
    lo, hi = INSTRUMENTS["Бас"][1:3]
    for bar in range(bars):
        degree = chords[bar % len(chords)]
        root = _degree_midi(tonic, mode, degree)
        while root > 45:
            root -= 12
        while root < lo:
            root += 12
        fifth = _degree_midi(tonic, mode, degree + 4)
        while fifth > root + 9:
            fifth -= 12
        hits = [(1, root, 0.95)]
        if beats_per_bar >= 3:
            hits.append((beats_per_bar, fifth if bar % 2 else root, 0.75))
        if beats_per_bar == 4:
            hits.append((3, root, 0.8))
        if beats_per_bar == 2:
            hits.append((2, fifth if bar % 2 else root, 0.8))
        for beat, midi, vel in hits:
            notes.append(Note((bar * beats_per_bar + beat - 1) / beats_per_sec, 0.95 / beats_per_sec, midi, vel))
    return notes


def _drone_track(tonic, mode, chords, bars, beats_per_bar, beats_per_sec) -> list[Note]:
    """Low gudok following the chord roots, two bars per bow."""
    notes = []
    lo, hi = INSTRUMENTS["Гудок"][1:3]
    for bar in range(0, bars, 2):
        root = _degree_midi(tonic, mode, chords[bar % len(chords)])
        while root > hi:
            root -= 12
        while root < lo:
            root += 12
        notes.append(Note(bar * beats_per_bar / beats_per_sec, 2 * beats_per_bar / beats_per_sec, root, 0.6))
    return notes


def _bell_track(tonic, bars, every, beats_per_bar, beats_per_sec) -> list[Note]:
    lo, hi = INSTRUMENTS["Било"][1:3]
    midi = tonic
    while midi > hi:
        midi -= 12
    while midi < lo:
        midi += 12
    return [Note(bar * beats_per_bar / beats_per_sec, 3.0, midi, 0.7 if bar % (2 * every) else 0.95)
            for bar in range(0, bars, every)]


def _drum_tracks(specs, bars, beats_per_bar, beats_per_sec) -> list[tuple]:
    out = []
    for instrument, pattern in specs:
        notes = []
        for bar in range(bars):
            for beat in range(beats_per_bar):
                t = bar * beats_per_bar + beat
                if pattern == "eighths" and instrument == "Бубен":
                    for half in (0, 0.5):
                        notes.append(Note((t + half) / beats_per_sec, 0.1, 60, 0.9 if half == 0 else 0.55))
                elif pattern == "beats":
                    notes.append(Note(t / beats_per_sec, 0.1, 76 if instrument == "Ложки" else 60, 0.85))
                elif pattern == "offbeat" and instrument == "Ложки":
                    notes.append(Note((t + 0.5) / beats_per_sec, 0.1, 76, 0.7))
                elif pattern == "two_four" and beat in (1, 3):
                    notes.append(Note(t / beats_per_sec, 0.1, 60, 0.85))
                elif pattern == "one" and beat == 0:
                    notes.append(Note(t / beats_per_sec, 0.1, 60, 0.7))
                elif pattern == "one_three" and beat in (0, 2):
                    notes.append(Note(t / beats_per_sec, 0.1, 36, 1.0))
                elif pattern == "pattern" and instrument == "Ложки" and beat in (0, 1):
                    notes.append(Note((t + (0.5 if beat else 0)) / beats_per_sec, 0.1, 76, 0.8 if beat == 0 else 0.6))
        out.append((instrument, notes))
    return out


def compose(preset: Preset, seed: int = 0, bpm: int | None = None, tonic: str | None = None,
            lead: str | None = None, seconds: float | None = None, drums: bool = True) -> Tune:
    """Compose one track of a scene. Deterministic for a given preset + seed.

    bpm, tonic, lead and seconds fall back to the preset (bpm/tonic/lead chosen by seed).
    """
    rng = random.Random(seed * 7919 + sum(map(ord, preset.id)) + sum(map(ord, tonic or "")))
    bpm = bpm or rng.randint(*preset.bpm)
    beats_per_sec = bpm / 60
    meter = preset.meter
    bar_dur = meter / beats_per_sec
    bars = max(8, 4 * round((seconds or preset.seconds) / bar_dur / 4))  # whole 4-bar phrases
    mode = rng.choice(preset.modes)
    lead = lead or rng.choice(preset.leads)
    tonic = tonic or rng.choice(["До", "Ре", "Ми", "Соль", "Ля"])
    family = FAMILIES[mode]
    tonic_midi = TONICS[tonic]
    chords = list(rng.choice(PROGRESSIONS[family]))[:8] * (bars // 8 + 1)
    lead_lo, lead_hi = INSTRUMENTS[lead][1:3]
    lead_hi -= 2
    lively = preset.lively

    melody, motif = [], None
    form = ["A", "A", "B", "A"] * (bars // 16 + 1)
    for index in range(bars // 4):
        part, bar0 = form[index], index * 4
        if part == "B":
            notes, _ = _melody_phrase(tonic_midi, mode, chords, bar0, 4, meter, lead_lo, lead_hi, rng, None, lively, lift=rng.choice([2, 3, 4, -2]))
        elif motif is None:
            notes, motif = _melody_phrase(tonic_midi, mode, chords, bar0, 4, meter, lead_lo, lead_hi, rng, None, lively)
        else:
            notes, _ = _melody_phrase(tonic_midi, mode, chords, bar0, 4, meter, lead_lo, lead_hi, rng, motif, lively)
        melody += notes
    melody = [n for n in melody if n[0] < (bars - 2) * meter]  # the cadence is left to the accompaniment

    recipe = Recipe(preset.id, seed, beats_per_sec, meter, bars, tonic_midi, mode, chords, lead, lively, form, motif, melody)
    tracks = [(lead, _articulate(lead, melody, beats_per_sec, lively, random.Random(seed * 31 + 7)),
               0.35 if rng.random() < 0.5 else 0.65, 1.0)]
    chord_inst = rng.choice(preset.chords)
    if chord_inst == "Гусли" and lively < 0.5:
        tracks.append((chord_inst, _arpeggio_track(chord_inst, tonic_midi, mode, chords, bars, meter, beats_per_sec), 0.62, 0.9))
    else:
        strums = STRUMS[meter] if lively >= 0.5 else STRUMS_CALM[meter]
        tracks.append((chord_inst, _chord_track(chord_inst, tonic_midi, mode, chords, bars, meter, beats_per_sec, strums, rng), 0.62, 0.8))
    if preset.garmon and lead != "Гармонь":
        tracks.append(("Гармонь", _garmon_track(tonic_midi, mode, chords, bars, meter, beats_per_sec), 0.58, 0.55))
    if preset.bass:
        tracks.append(("Бас", _bass_track(tonic_midi, mode, chords, bars, meter, beats_per_sec), 0.5, 1.0))
    if preset.drone:
        tracks.append(("Гудок", _drone_track(tonic_midi, mode, chords, bars, meter, beats_per_sec), 0.5, 0.9))
    if preset.bell:
        tracks.append(("Било", _bell_track(tonic_midi, bars, preset.bell, meter, beats_per_sec), 0.5, 1.0))
    if drums:
        tracks += [(inst, notes, 0.5, 1.0) for inst, notes in _drum_tracks(preset.drums, bars, meter, beats_per_sec)]
    return Tune(tracks=tracks, bpm=bpm, seconds=bars * bar_dur + TAIL, reverb=preset.reverb, mode=mode, lead=lead,
                key=f"{tonic} {'мажор' if family == 'major' else 'минор'}", recipe=recipe)


# ---------------------------------------------------------------------------
# Editing part of a track
# ---------------------------------------------------------------------------
def refresh_lead(tune: Tune) -> None:
    """Re-derive the lead track from the recipe's melody (after an edit to the melody)."""
    r = tune.recipe
    lead, _, pan, gain = tune.tracks[0]
    tune.tracks[0] = (lead, _articulate(lead, r.melody, r.beats_per_sec, r.lively, random.Random(r.seed * 31 + 7)), pan, gain)


def _nearest_degree(tonic: int, mode: str, midi: int) -> int:
    return min(range(-14, 22), key=lambda d: abs(_degree_midi(tonic, mode, d) - midi))


def rewrite_melody(tune: Tune, bar0: int, bar1: int, subseed: int) -> None:
    """New melody for bars [bar0, bar1); everything else stays note for note.

    Inside "A" sections the theme's rhythm is kept and only the pitches vary, so the
    section still sounds like the same theme. A cadence is only placed where a
    four-bar phrase really ends, so a cut-out in the middle of a phrase stays open.
    """
    r = tune.recipe
    rng = random.Random(subseed * 104729 + bar0 * 131 + bar1)
    lo, hi = INSTRUMENTS[r.lead][1:3]
    hi -= 2
    shift = _melody_shift(r.tonic_midi, r.mode, lo, hi)
    before = [n for n in r.melody if n[0] < bar0 * r.meter]
    degree = _nearest_degree(r.tonic_midi, r.mode, before[-1][2]) if before else shift + 4
    fresh = []
    for bar in range(bar0, min(bar1, r.bars - 2)):  # the last two bars stay with the accompaniment
        rhythm = r.motif["rhythm"][bar % 4] if r.form[bar // 4] == "A" and r.motif else _rhythm(r.meter, rng, r.lively)
        chord_tones = _chord_degrees(r.mode, r.chords[bar % len(r.chords)])
        beat = 0.0
        for i, length in enumerate(rhythm):
            strong, last = i == 0, i == len(rhythm) - 1
            if last and bar % 4 == 3:
                degree = shift + (0 if rng.random() < 0.7 else 4)
                length = max(length, r.meter - beat)
            elif strong and rng.random() < 0.75:
                near = [t + 7 * k for t in chord_tones for k in (-2, -1, 0, 1, 2)]
                degree = min(near, key=lambda d: abs(d - degree))
            else:
                degree += rng.choices([-2, -1, -1, 0, 1, 1, 2, 3, -3, 4, -4], [1, 4, 4, 1, 4, 4, 2, 1, 1, 0.4, 0.4])[0]
            while not (lo <= _degree_midi(r.tonic_midi, r.mode, degree) <= hi):
                degree += 1 if _degree_midi(r.tonic_midi, r.mode, degree) < lo else -1
            fresh.append((bar * r.meter + beat, length, _degree_midi(r.tonic_midi, r.mode, degree), 0.9 if strong else 0.75))
            beat += length
    r.melody = before + fresh + [n for n in r.melody if n[0] >= bar1 * r.meter]
    refresh_lead(tune)


def remove_melody(tune: Tune, bar0: int, bar1: int) -> None:
    """Silence the melody in bars [bar0, bar1): a break for the accompaniment."""
    r = tune.recipe
    r.melody = [n for n in r.melody if not bar0 * r.meter <= n[0] < bar1 * r.meter]
    refresh_lead(tune)


def render(tune: Tune, cache: dict | None = None):
    """Render a Tune to a normalised stereo float32 array (44.1 kHz) with the loop seam folded.

    cache: optional dict; unchanged tracks are reused from it after an edit, so only the
    edited track is rendered again.
    """
    import numpy as np

    n = int(tune.seconds * SR)
    left = np.zeros(n, dtype="float32")
    right = np.zeros(n, dtype="float32")
    for index, (instrument, notes, pan, gain) in enumerate(tune.tracks):
        key = (index, instrument, len(notes), hash(tuple((round(x.start, 4), round(x.dur, 4), x.midi, round(x.vel, 3)) for x in notes)))
        if cache is not None and key in cache:
            mono = cache[key]
        else:
            mono = track(instrument, notes, tune.seconds, gain)
            if cache is not None:
                cache[key] = mono
        if mono.ndim == 2:  # real-recording instrument: already stereo
            n = min(len(mono), len(left))
            left[:n] += mono[:n, 0]
            right[:n] += mono[:n, 1]
        elif instrument in PERCUSSION or instrument in ("Бас", "Гудок"):
            left += mono * (1 - pan)
            right += mono * pan
        else:
            left += mono * min(1.0, (1 - pan) * 1.3)
            right += mono * min(1.0, pan * 1.3)
    # fold the tail first, normalise last: otherwise tail + start can exceed 0 dBFS
    return master(make_loop(reverb(np.stack([left, right], axis=1), tune.reverb), TAIL, SR))
