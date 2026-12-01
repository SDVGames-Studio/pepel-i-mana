# -*- coding: utf-8 -*-
"""МУЗЫКАЛЬНАЯ СТУДИЯ «Пепел и Мана» — командная строка.

Сочиняет и синтезирует треки сцен игры (тёмное славянское фэнтези: балалайка,
гусли, гармонь, свирель, скрипка, гудок, било, бас, бубен/барабан/ложки).
Графическая версия: python tools/music_studio/app.py

    python tools/make_music_studio.py list
    python tools/make_music_studio.py render menu            -> build/audio_preview/mus_menu_v3.wav
    python tools/make_music_studio.py render all --seed 3
    python tools/make_music_studio.py install all            -> assets/audio/music/*.wav (те же имена)
    python tools/make_music_studio.py install menu raid --seed 5

`render` пишет предпросмотр 44,1 кГц в build/audio_preview (вне git);
`install` перезаписывает игровые треки (22,05 кГц, стерео, PCM16, бесшовный луп)
с теми же именами — data/music.json и код игры не меняются.
"""
import argparse
import sys
import time
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent / "music_studio"))
from compose import TONICS, compose, render  # noqa: E402
from presets import PRESETS, find  # noqa: E402
from synth import resample  # noqa: E402

GAME_SR = 22050  # as the tracks already in the game
MUSIC_DIR = ROOT / "assets" / "audio" / "music"
PREVIEW_DIR = ROOT / "build" / "audio_preview" / "music_studio"


def write_wav(path: Path, stereo: np.ndarray, sr: int) -> None:
    pcm = np.clip(stereo, -1, 1)
    pcm = (pcm * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def make(preset, seed: int, bpm=None, tonic=None):
    tune = compose(preset, seed=seed, bpm=bpm, tonic=tonic)
    return tune, render(tune)


def targets(names: list[str]) -> list:
    if not names or names == ["all"]:
        return list(PRESETS)
    out = []
    for name in names:
        preset = find(name)
        if preset is None:
            raise SystemExit(f"неизвестная сцена: {name} (см. 'list')")
        out.append(preset)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="музыкальная студия «Пепел и Мана»")
    parser.add_argument("command", choices=["list", "render", "install"])
    parser.add_argument("scenes", nargs="*", help="id сцены / имя трека / all")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--bpm", type=int)
    parser.add_argument("--tonic", default=None, choices=list(TONICS), help="тональность (по умолчанию — авто)")
    args = parser.parse_args()
    if args.command == "list":
        for p in PRESETS:
            print(f"{p.id:14} {p.file:24} {p.seconds:4.0f}s  {p.bpm[0]}-{p.bpm[1]} bpm  {p.title}")
        return
    for preset in targets(args.scenes):
        started = time.time()
        tune, audio = make(preset, args.seed, args.bpm, args.tonic)
        if args.command == "render":
            PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
            path = PREVIEW_DIR / f"{preset.file}.wav"
            write_wav(path, audio, 44100)
        else:
            path = MUSIC_DIR / f"{preset.file}.wav"
            write_wav(path, resample(audio, GAME_SR), GAME_SR)
        print(f"{preset.id:14} {tune.bpm:3} bpm  {tune.key:12} {tune.lead:9} "
              f"{audio.shape[0] / 44100:5.1f}s  -> {path.relative_to(ROOT)}  ({time.time() - started:.1f}s)")


if __name__ == "__main__":
    main()
