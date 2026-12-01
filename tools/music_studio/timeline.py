"""
Bar ruler of the studio: shows the track phrase by phrase (A/B sections, bar numbers,
seconds) and lets the user drag-select bars to re-write or mute.
"""
import tkinter as tk

BG, PANEL, FG, ACCENT, MUTED, SECTION, ENDING, SELECT = (
    "#17171c", "#202027", "#e8dfc8", "#c9973f", "#9a9488", "#2c2c36", "#1c1c21", "#4a3a1a")
PAD = 14


class Timeline(tk.Canvas):
    def __init__(self, master, on_change=None, height: int = 86):
        super().__init__(master, height=height, bg=BG, highlightthickness=0)
        self.tune = None
        self.sel: tuple[int, int] | None = None  # bars [b0, b1)
        self.sections: list = []                 # Section objects with sound adjustments
        self.on_change = on_change
        self._anchor: int | None = None
        self.bind("<Button-1>", self._down)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<Configure>", lambda _e: self._draw())

    # -- public ----------------------------------------------------------------
    def show(self, tune) -> None:
        """Display a new track; the selection is reset."""
        self.tune = tune
        self.sel = None
        self._draw()
        self._changed()

    def selection_seconds(self) -> tuple[float, float] | None:
        if not self.sel or not self.tune:
            return None
        r = self.tune.recipe
        return (self.sel[0] * r.meter / r.beats_per_sec, self.sel[1] * r.meter / r.beats_per_sec)

    # -- internals -------------------------------------------------------------
    def _bar_width(self) -> float:
        return (self.winfo_width() - 2 * PAD) / max(1, self.tune.recipe.bars)

    def _bar_at(self, x: float) -> int:
        return max(0, min(self.tune.recipe.bars - 1, int((x - PAD) / self._bar_width())))

    def _changed(self):
        if self.on_change:
            self.on_change()

    def _down(self, event):
        if not self.tune:
            return
        self._anchor = self._bar_at(event.x)
        self.sel = (self._anchor, self._anchor + 1)
        self._draw()
        self._changed()

    def _drag(self, event):
        if self._anchor is None or not self.tune:
            return
        bar = self._bar_at(event.x)
        self.sel = (min(self._anchor, bar), max(self._anchor, bar) + 1)
        self._draw()
        self._changed()

    def _draw(self):
        self.delete("all")
        if not self.tune or self.winfo_width() < 60:
            return
        r = self.tune.recipe
        bars, bar_w = r.bars, self._bar_width()
        adjusted = {bar for sec in self.sections for bar in range(sec.bar0, sec.bar1)}
        for bar in range(bars):
            x0, x1 = PAD + bar * bar_w, PAD + (bar + 1) * bar_w
            if self.sel and self.sel[0] <= bar < self.sel[1]:
                fill, outline, width = SELECT, ACCENT, 2
            elif bar >= bars - 2:
                fill, outline, width = ENDING, "", 1
            else:
                fill, outline, width = (SECTION if (bar // 4) % 2 else PANEL), "", 1
            if bar in adjusted and not (self.sel and self.sel[0] <= bar < self.sel[1]):
                outline, width = "#3f8f7a", 2  # bars with their own sound settings
            self.create_rectangle(x0 + 1, 18, x1 - 1, 56, fill=fill, outline=outline, width=width)
        for phrase in range((bars + 3) // 4):
            x = PAD + phrase * 4 * bar_w + 3
            part = r.form[phrase] if phrase < len(r.form) else ""
            self.create_text(x, 8, text=part, anchor="w", fill=ACCENT if part == "B" else MUTED, font=("Segoe UI", 9, "bold"))
            bar = phrase * 4
            if bar % 8 == 0 or phrase == (bars + 3) // 4 - 1:
                seconds = bar * r.meter / r.beats_per_sec
                self.create_text(x, 66, text=f"{bar + 1}", anchor="w", fill=FG, font=("Segoe UI", 8))
                self.create_text(x + 14, 66, text=f"{seconds:.0f} с", anchor="w", fill=MUTED, font=("Segoe UI", 8))
        self.create_text(self.winfo_width() - PAD, 8, text="такты · A/B — части темы", anchor="e", fill=MUTED, font=("Segoe UI", 8))
