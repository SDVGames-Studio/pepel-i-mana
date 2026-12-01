# -*- coding: utf-8 -*-
"""Самопроверка музыкальной студии (числом, без прослушки).

    python tools/music_studio/selftest.py

Проверяет: высоту каждого инструмента (пик Фурье = нота), все 13 сцен (длина, уровень,
шов лупа), детерминированность (одно зерно -> байт-в-байт тот же трек) и экспорт в игре
(22,05 кГц). Код выхода 1, если что-то не сошлось.
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compose import compose, render  # noqa: E402
from presets import PRESETS  # noqa: E402
from synth import INSTRUMENTS, PERCUSSION, SR, midi_hz, resample, reset_cache  # noqa: E402

fails = []


def check(ok: bool, text: str) -> None:
    print(("  ok   " if ok else "  FAIL ") + text)
    if not ok:
        fails.append(text)


def db(x: np.ndarray) -> float:
    return 20 * np.log10(max(1e-9, float(np.sqrt((x.astype("float64") ** 2).mean()))))


def pitch_cents(wav: np.ndarray, target: float) -> float:
    n = min(len(wav), 2 * SR)
    spec = np.abs(np.fft.rfft(wav[:n] * np.hanning(n)))
    freqs = np.fft.rfftfreq(n, 1 / SR)
    return 1200 * np.log2(freqs[spec[5:].argmax() + 5] / target)


print("== инструменты: высота ==")
for name, (gen, lo, hi, _gain) in INSTRUMENTS.items():
    if name in PERCUSSION:
        continue
    midi = 69 if lo <= 69 <= hi else 57 if name in ("Бас", "Гудок") else 81
    cents = pitch_cents(gen(midi_hz(midi), 1.0), midi_hz(midi))
    check(abs(cents) <= 12, f"{name}: {cents:+.0f} центов от ноты {midi}")

print("== настоящие записи ==")
from synth import real_names, real_instrument  # noqa: E402
real = real_names()
check(bool(real), f"банки записей найдены: {', '.join(real) if real else 'нет (всё синтез)'}")
balalaika = real_instrument("Балалайка")
if balalaika is not None:
    wav = balalaika.note(69, 0.9, 0.5)[:, 0]
    cents = pitch_cents(wav[: int(1.5 * SR)], midi_hz(69))
    check(abs(cents) <= 15, f"балалайка (запись): нота A4 — {cents:+.0f} центов")
    for name in real:
        voice = real_instrument(name).note(72, 0.8, 0.3)
        check(0.3 <= float(np.abs(voice).max()) <= 1.3, f"{name} (запись): нота 72 — пик {float(np.abs(voice).max()):.2f}")

print("== сцены: длина, уровень, шов ==")
reset_cache()
for preset in PRESETS:
    tune = compose(preset, seed=1)
    audio = render(tune)
    seconds = len(audio) / SR
    jump = float(np.abs(audio[-1] - audio[0]).max())
    step = max(1e-9, float(np.abs(np.diff(audio[SR:2 * SR], axis=0)).max()))
    level, peak = db(audio), float(np.abs(audio).max())
    ok = (0.6 * preset.seconds <= seconds <= 1.3 * preset.seconds and -18 <= level <= -6
          and peak <= 1.0 and jump <= 3 * step)
    check(ok, f"{preset.id:13} {seconds:5.1f}s (цель {preset.seconds:.0f})  {level:6.1f} дБ  пик {peak:.2f}  "
              f"шов {jump / step:.2f}x  {tune.bpm} bpm {tune.key}")

print("== детерминированность ==")
reset_cache()
first = render(compose(PRESETS[0], seed=7))
again = render(compose(PRESETS[0], seed=7))
other = render(compose(PRESETS[0], seed=8))
check(first.tobytes() == again.tobytes(), "одно зерно -> одинаковый трек")
check(first.tobytes() != other.tobytes(), "другое зерно -> другой трек")

print("== правка части трека ==")
import copy  # noqa: E402
from compose import remove_melody, rewrite_melody  # noqa: E402
from mixer import Section, Sound, mix_render  # noqa: E402
tune = compose(PRESETS[2], seed=1)
snapshot = copy.deepcopy(tune.tracks)
rewrite_melody(tune, 4, 6, subseed=11)
m, bps = tune.recipe.meter, tune.recipe.beats_per_sec
t0, t1 = 4 * m / bps, 6 * m / bps
sig = lambda n: (round(n.start, 4), round(n.dur, 4), n.midi)
outside = [n for n, o in zip(tune.tracks[0][1], snapshot[0][1]) if sig(n) != sig(o) and not t0 <= n.start < t1]
check(not outside and tune.tracks[0][1] != snapshot[0][1] and tune.tracks[1:] == snapshot[1:],
      "пересочинение тактов 4–6 меняет мелодию только внутри них")
remove_melody(tune, 8, 10)
check(not [n for n in tune.recipe.melody if 8 * m <= n[0] < 10 * m], "мелодия убрана в тактах 8–10")
plain = compose(PRESETS[2], seed=1)
cache = {}
check(float(np.abs(mix_render(plain, cache) - render(plain)).max()) < 1e-5, "микшер по умолчанию = обычный рендер")
base = mix_render(plain, cache)
boosted = mix_render(plain, cache, None, [Section(4, 6, Sound(drums=-24, lead=6))])
s0, s1 = int(4 * m / bps * SR), int(6 * m / bps * SR)
check(float(np.abs(boosted[s0 + SR // 5: s1] - base[s0 + SR // 5: s1]).max()) > 0.1, "правка звука в тактах 4–6 слышна внутри них")
check(float(np.abs(mix_render(plain, cache) - base).max()) == 0.0, "без правок — тот же микс")
other = mix_render(plain, cache, None, [Section(4, 6, Sound(lead_instrument="Гитара"))])
check(float(np.abs(other[s0: s1] - base[s0: s1]).max()) > 0.1, "мелодия на другом инструменте в тактах 4–6")
check(float(np.abs(mix_render(plain, cache, Sound(lead=6, drums=6, treble=12, low=12, reverb=1.0))).max()) <= 1.0, "все бегунки на максимуме — без перегрузки")

print("== треки игры (готовые записи) ==")
import legacy  # noqa: E402
from mixer import Section, Sound, mix_render  # noqa: E402
from presets import find  # noqa: E402
files = legacy.found(HERE.parents[1] / "assets" / "audio" / "music")
check(bool(files), f"найдено готовых треков: {len(files)}")
if files:
    track = legacy.load(files[0])
    check(track.recipe.bars > 0 and track.seconds > 5 and track.audio.shape[1] == 2,
          f"{track.path.name}: {track.seconds:.0f} с, {track.bpm} bpm, {track.recipe.bars} тактов")
    quiet = legacy.process(track, track.audio, Sound(lead=-12), [Section(0, 2, Sound(lead=-12))])
    check(float(np.abs(quiet).max()) < float(np.abs(track.audio).max()), "звук готового трека меняется бегунками")
    muted = legacy.mute(track, track.audio, 2, 4)
    a, b = (int(t * track.sr) for t in track.bar_times(2, 4))
    check(float(np.abs(muted[a + track.sr // 10: b - track.sr // 10]).max()) == 0.0, "отрезок вырезается")
    frag = legacy.studio_fragment(track, 2, find(track.path.stem) or PRESETS[0], 3)
    check(abs(len(frag) - round(2 * track.meter * 60 / track.bpm * track.sr)) <= 2, "фрагмент студии той же длины, в темпе и тональности трека")
    spliced = legacy.splice(track, track.audio, 2, 4, frag)
    check(bool((spliced[: a - track.sr // 5] == track.audio[: a - track.sr // 5]).all()) and float(np.abs(spliced).max()) <= 1.0,
          "замена отрезка не трогает остальное и не даёт перегрузки")

print("== экспорт в игре ==")
game = resample(first, 22050)
check(game.shape[0] == len(first) // 2 and game.shape[1] == 2, f"22,05 кГц стерео: {game.shape}")

print(f"\n{'ПРОВАЛОВ: ' + str(len(fails)) if fails else 'ВСЁ ЗЕЛЁНОЕ'}")
sys.exit(1 if fails else 0)
