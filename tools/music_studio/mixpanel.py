"""
Mixer panel of the studio: sliders for the instrument groups, tone and reverb.
Either for the whole track, or — with the checkbox on — as an adjustment stored for
the bars selected on the timeline.
"""
import tkinter as tk
from tkinter import ttk

from mixer import GAIN_RANGE, Sound, TONE_RANGE

ACCENT = "#c9973f"
# (attribute, title, min, max, unit)
SLIDERS = (("lead", "Мелодия", *GAIN_RANGE, " дБ"), ("chords", "Аккомпанемент", *GAIN_RANGE, " дБ"),
           ("bass", "Бас", *GAIN_RANGE, " дБ"), ("drums", "Ударные", *GAIN_RANGE, " дБ"),
           ("treble", "Яркость", *TONE_RANGE, " дБ"), ("low", "Низ", *TONE_RANGE, " дБ"),
           ("reverb", "Реверберация", 0, 100, "%"))
AS_IS = "(как в треке)"


class MixPanel(ttk.Frame):
    def __init__(self, master, on_change):
        super().__init__(master, padding=(0, 2, 0, 4))
        self.on_change = on_change
        self.section_mode = tk.BooleanVar(value=False)
        self.instrument = tk.StringVar(value=AS_IS)
        self.scales: dict = {}
        self.values: dict = {}
        self._pending = None
        self._build()

    def _build(self):
        head = ttk.Frame(self)
        head.pack(fill="x")
        ttk.Label(head, text="Звук и эффекты", style="H.TLabel").pack(side="left")
        ttk.Checkbutton(head, text="Только в выделенных тактах", variable=self.section_mode,
                        command=self._mode_changed).pack(side="left", padx=(16, 0))
        self.instrument_box = ttk.Combobox(head, textvariable=self.instrument, state="readonly", width=13,
                                           values=[AS_IS])
        self.instrument_box.pack(side="left", padx=(12, 0))
        self.instrument_box.bind("<<ComboboxSelected>>", lambda _e: self.on_change())
        ttk.Button(head, text="Сброс", width=7, command=self.reset).pack(side="right")
        self.reset_btn = head.winfo_children()[-1]
        self.titles = {attr: title for attr, title, *_ in SLIDERS}

        grid = ttk.Frame(self)
        grid.pack(fill="x", pady=(4, 0))
        for index, (attr, title, low, high, unit) in enumerate(SLIDERS):
            row, col = divmod(index, 4)
            grid.columnconfigure(col, weight=1, uniform="mix")
            cell = ttk.Frame(grid, padding=(0, 2, 14, 2))
            cell.grid(row=row, column=col, sticky="ew")
            scale = ttk.Scale(cell, from_=low, to=high, length=150, command=lambda v, a=attr: self._moved(a, float(v)))
            scale.pack(fill="x")
            label = ttk.Label(cell, text="", style="Muted.TLabel")
            label.pack(anchor="w")
            self.scales[attr], self.values[attr] = scale, label
            self._refresh(attr)
        self.note = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.note, style="Muted.TLabel").pack(anchor="w")

    # -- public ----------------------------------------------------------------
    def add_header_button(self, text: str, command) -> None:
        """A button at the right of the header, left of «Сброс» (used for «Убрать звуковые правки»)."""
        ttk.Button(self.winfo_children()[0], text=text, command=command).pack(side="right", padx=(0, 6))

    def set_instruments(self, names: list[str]) -> None:
        self.instrument_box["values"] = [AS_IS, *names]

    def show(self, sound: Sound) -> None:
        """Put a Sound on the sliders without firing the callback."""
        for attr, _title, _low, _high, _unit in SLIDERS:
            value = getattr(sound, attr)
            if attr == "reverb":
                value = 0 if value is None else round(value * 100)
            self.scales[attr].set(value)
            self._refresh(attr)
        self.instrument.set(sound.lead_instrument or AS_IS)

    def reset(self) -> None:
        """Back to neutral: for the track — only the slider values, the scene's reverb stays."""
        if self.section_mode.get():
            self.show(Sound(reverb=0))
        else:
            current = self.sound()
            self.show(Sound(reverb=current.reverb))

    def sound(self) -> Sound:
        """Current slider values as a Sound (reverb as 0..1)."""
        values = {attr: float(self.scales[attr].get()) for attr, *_ in SLIDERS}
        return Sound(lead=values["lead"], chords=values["chords"], bass=values["bass"], drums=values["drums"],
                     treble=values["treble"], low=values["low"], reverb=values["reverb"] / 100,
                     lead_instrument=None if self.instrument.get() == AS_IS else self.instrument.get())

    def set_sections_text(self, text: str) -> None:
        self.note.set(text)

    def set_legacy(self, on: bool) -> None:
        """For a finished track there are no instrument groups: one «Громкость» slider instead
        of the four group sliders, and no instrument substitution."""
        self.values["lead"].config(text=("Громкость" if on else "Мелодия") + ": +0 дБ")
        self.titles["lead"] = "Громкость" if on else "Мелодия"
        for attr in ("chords", "bass", "drums"):
            self.scales[attr].set(0)
            self.scales[attr]["state"] = "disabled" if on else "normal"
        self.instrument_box.pack_forget() if on else self.instrument_box.pack(side="left", padx=(12, 0), before=self.reset_btn)
        self._refresh("lead")

    # -- internals -------------------------------------------------------------
    def _refresh(self, attr: str) -> None:
        value = float(self.scales[attr].get())
        self.values[attr].config(text=f"{self.titles[attr]}: {value:+.0f}%" if attr == "reverb"
                                 else f"{self.titles[attr]}: {value:+.0f} дБ")

    def _moved(self, attr: str, value: float) -> None:
        self._refresh(attr)
        if self._pending:
            self.after_cancel(self._pending)
        self._pending = self.after(400, self._fire)  # re-mix after the dragging pauses

    def _fire(self):
        self._pending = None
        self.on_change()

    def _mode_changed(self):
        if self.section_mode.get():
            self.show(Sound(reverb=0))
        self.on_change()
