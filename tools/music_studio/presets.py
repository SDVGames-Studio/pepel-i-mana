"""
Scenes of «Пепел и Мана» as music presets (dark Slavic fantasy).

Each preset maps 1:1 to a state of data/music.json: `file` is the track name the game loads
(assets/audio/music/<file>.wav), so the studio can rewrite the game's music in place.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Preset:
    id: str                 # state key in data/music.json
    file: str               # track name without .wav
    title: str
    about: str
    seconds: float          # target length (rounded to whole 8-bar sections)
    meter: int              # beats per bar
    bpm: tuple
    modes: list
    leads: list             # one is picked for the melody
    chords: list            # one is picked for the strum/arpeggio
    drums: list = field(default_factory=list)  # (instrument, pattern)
    bass: bool = True
    garmon: bool = False    # garmon "oom-pah" accompaniment
    drone: bool = False     # low gudok drone
    bell: int = 0           # било strike every N bars (0 = off)
    reverb: float = 0.15
    lively: float = 0.5     # 0..1: note density / strum energy


PRESETS = [
    Preset("menu", "mus_menu_v3", "Меню", "Главная тема: тёмный фолк — скрипка и гусли над низким гудком, редкий барабан и било.",
           60, 4, (66, 78), ["harmonic_minor", "natural_minor"], ["Скрипка", "Гусли"], ["Гусли"],
           [("Барабан", "one")], drone=True, bell=4, reverb=0.32, lively=0.3),
    Preset("world", "mus_world_v3", "Странствие по миру", "Дорога: гармонь и гитара, ровный шаг бубна и ложек.",
           72, 4, (100, 116), ["dorian", "mixolydian"], ["Гармонь", "Гусли", "Балалайка"], ["Гитара"],
           [("Бубен", "two_four"), ("Ложки", "beats")], garmon=True, reverb=0.16, lively=0.65),
    Preset("raid", "mus_battle_v3", "Бой (налёт)", "Быстрый бой: балалайка тремоло, барабан и бубен, низкий гудок.",
           45, 4, (140, 158), ["harmonic_minor", "phrygian"], ["Балалайка", "Скрипка"], ["Балалайка"],
           [("Барабан", "one_three"), ("Бубен", "eighths")], drone=True, reverb=0.12, lively=1.0),
    Preset("boss", "mus_boss_v3", "Босс", "Тяжёлое: фригийский лад, било, барабан, скрипка в низком регистре.",
           32, 4, (120, 136), ["phrygian", "harmonic_minor"], ["Скрипка", "Балалайка"], ["Гитара"],
           [("Барабан", "one_three"), ("Бубен", "eighths")], drone=True, bell=2, reverb=0.2, lively=0.9),
    Preset("dungeon", "mus_dungeon_base_v3", "Данж", "Подземелье: настороженные гусли, редкий барабан, гудок.",
           36, 4, (84, 96), ["natural_minor", "dorian"], ["Гусли", "Скрипка"], ["Гитара"],
           [("Барабан", "one")], drone=True, reverb=0.3, lively=0.4),
    Preset("dungeon_dark", "mus_dungeon_dark_v3", "Тёмный данж", "Самое мрачное: фригийский лад, гусли и свирель, било, длинный гул.",
           40, 4, (60, 72), ["phrygian", "harmonic_minor"], ["Гусли", "Свирель"], ["Гусли"],
           [], drone=True, bell=4, reverb=0.38, lively=0.2),
    Preset("city_festival", "mus_festival_v3", "Праздник в городе", "Плясовая: балалайка, гармонь, ложки и бубен.",
           56, 2, (132, 150), ["major", "mixolydian"], ["Балалайка", "Гармонь"], ["Гитара", "Балалайка"],
           [("Ложки", "pattern"), ("Бубен", "eighths")], garmon=True, reverb=0.10, lively=1.0),
    Preset("city_day", "mus_city_day_v3", "Город — день", "Рабочий день: гармонь и балалайка, лёгкий бубен.",
           28, 4, (96, 110), ["major", "dorian"], ["Гармонь", "Балалайка"], ["Гитара", "Балалайка"],
           [("Бубен", "two_four"), ("Ложки", "beats")], reverb=0.14, lively=0.65),
    Preset("city_night", "mus_city_night_v3", "Город — ночь", "Ночь: гусли и свирель над гудком, редкое било.",
           36, 4, (70, 84), ["harmonic_minor", "dorian"], ["Гусли", "Свирель"], ["Гусли"],
           [], drone=True, bell=4, reverb=0.3, lively=0.3),
    Preset("city_spring", "mus_city_spring_v3", "Город — весна", "Таяние снега: свирель и гусли, хоровод в три доли.",
           72, 3, (100, 116), ["dorian", "major"], ["Свирель", "Гусли", "Балалайка"], ["Гусли", "Гитара"],
           [("Бубен", "one")], reverb=0.18, lively=0.6),
    Preset("city_summer", "mus_city_summer_v3", "Город — лето", "Тёплый день: балалайка и гитара, ложки вразнобой.",
           72, 2, (108, 122), ["major", "mixolydian"], ["Балалайка", "Гармонь"], ["Гитара"],
           [("Ложки", "offbeat"), ("Бубен", "beats")], reverb=0.12, lively=0.75),
    Preset("city_autumn", "mus_city_autumn_v3", "Город — осень", "Листопад: скрипка и гусли, минор, медленный бубен.",
           72, 3, (80, 92), ["natural_minor", "dorian"], ["Скрипка", "Гусли"], ["Гитара", "Гусли"],
           [("Бубен", "one")], reverb=0.22, lively=0.4),
    Preset("city_winter", "mus_city_winter_v3", "Город — зима", "Мороз: гусли и свирель, редкие ноты, долгий гул.",
           72, 4, (66, 78), ["natural_minor", "harmonic_minor"], ["Гусли", "Свирель"], ["Гусли"],
           [], drone=True, reverb=0.32, lively=0.3),
]
BY_ID = {p.id: p for p in PRESETS}


def find(track_or_id: str) -> Preset | None:
    """Preset by state key ('menu') or by track name ('mus_menu_v3')."""
    return BY_ID.get(track_or_id) or next((p for p in PRESETS if p.file == track_or_id), None)
