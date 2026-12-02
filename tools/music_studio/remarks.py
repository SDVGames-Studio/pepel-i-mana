"""
Замечания заказчика к музыке («вот здесь не нравится»): студия запоминает их по
выделенным тактам, агент читает этот файл в новом чате. Файл лежит рядом со
студией и хранится в git, поэтому замечания переживают смену машины.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

PATH = Path(__file__).resolve().parent / "remarks.json"


def load() -> list[dict]:
    """All remarks, oldest first. A missing or damaged file is an empty list."""
    try:
        data = json.loads(PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def save(remarks: list[dict]) -> None:
    PATH.write_text(json.dumps(remarks, ensure_ascii=False, indent=1), encoding="utf-8")


def add(track: str, title: str, bars: tuple[int, int], seconds: tuple[float, float], text: str) -> dict:
    """Remember: in track `track` (file name without .wav) the bars [b0, b1] (1-based, inclusive)
    sound wrong; `text` is what the customer says about it."""
    remark = {"track": track, "title": title, "bars": [bars[0], bars[1]],
              "seconds": [round(seconds[0], 2), round(seconds[1], 2)],
              "text": text.strip(), "at": datetime.now().strftime("%Y-%m-%d %H:%M"), "done": False}
    remarks = load()
    remarks.append(remark)
    save(remarks)
    return remark


def remove(remark: dict) -> None:
    """The remark is withdrawn or fixed."""
    remarks = [x for x in load() if x != remark]
    save(remarks)


def for_track(track: str, open_only: bool = False) -> list[dict]:
    return [x for x in load() if x["track"] == track and not (open_only and x["done"])]


def describe(r: dict, with_track: bool = True) -> str:
    bars = (f"такт {r['bars'][0]}" if r["bars"][0] == r["bars"][1]
            else f"такты {r['bars'][0]}–{r['bars'][1]}")
    where = f"{r['seconds'][0]:.1f}–{r['seconds'][1]:.1f} с"
    return (f"{r['title']} ({r['track']}), " if with_track else "") + f"{bars}, {where}: «{r['text']}»"


def for_chat(track: str | None = None) -> str:
    """Lines to paste into the chat with the agent: the agent finds the place by them."""
    remarks = [x for x in load() if not x["done"] and (track is None or x["track"] == track)]
    if not remarks:
        return ""
    head = "Кузница мелодий — что не нравится в музыке (файл tools/music_studio/remarks.json):"
    return "\n".join([head, *(f"— {describe(x)}" for x in remarks)])
