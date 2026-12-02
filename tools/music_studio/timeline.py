"""
Bar ruler of the studio: shows the track phrase by phrase (A/B sections, bar numbers,
seconds), the playhead and the customer's remarks. Drag to select bars; a click moves
the playhead to a bar (seek), a double-click plays from it.
"""
import tkinter as tk

BG, PANEL, FG, ACCENT, MUTED, SECTION, ENDING, SELECT = (
    "#17171c", "#202027", "#e8dfc8", "#c9973f", "#9a9488", "#2c2c36", "#1c1c21", "#4a3a1a")
PLAYHEAD, MARK = "#f3e9cf", "#e0604c"
PAD = 14
TOP, BOTTOM = 24, 60            # the bar rectangles
LABEL_Y, TIME_Y, HINT_Y = 70, 90, 110  # bar numbers, playhead time, how to use the ruler


class Timeline(tk.Canvas):
    def __init__(self, master, on_change=None, on_seek=None, on_play_from=None, height: int = 124):
        super().__init__(master, height=height, bg=BG, highlightthickness=0)
        self.tune = None
        self.sel: tuple[int, int] | None = None  # bars [b0, b1)
        self.sections: list = []                 # Section objects with sound adjustments
        self.marks: set[int] = set()             # bars the customer has a remark about
        self.playhead: float | None = None       # seconds, or None when nothing is loaded
        self.on_change = on_change
        self.on_seek = on_seek                   # (bar) a click: the playhead goes to the bar
        self.on_play_from = on_play_from         # (bar) a double-click: play from the bar
        self._anchor: int | None = None
        self.bind("<Button-1>", self._down)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<Double-Button-1>", self._double)
        self.bind("<Configure>", lambda _e: self._draw())

    # -- public ----------------------------------------------------------------
    def show(self, tune) -> None:
        """Display a new track; the selection and the playhead are reset."""
        self.tune = tune
        self.sel = None
        self.playhead = None
        self.delete("all")
        if self.tune is not None:
            self._draw()
        self._changed()

    def selection_seconds(self) -> tuple[float, float] | None:
        if not self.sel or not self.tune:
            return None
        r = self.tune.recipe
        return (self.sel[0] * r.meter / r.beats_per_sec, self.sel[1] * r.meter / r.beats_per_sec)

    def bar_start(self, bar: int) -> float:
        """Seconds where the bar begins (clamped to the end of the track)."""
        if not self.tune:
            return 0.0
        r = self.tune.recipe
        return min(bar * r.meter / r.beats_per_sec, self._seconds())

    def set_playhead(self, t: float | None) -> None:
        """Move the playhead (called while playing); only the playhead is redrawn."""
        self.playhead = t
        if not self.tune:
            return
        self.delete("playhead")
        if t is None:
            return
        x = self._x(t)
        self.create_line(x, TOP - 10, x, LABEL_Y - 6, fill=PLAYHEAD, width=2, tags="playhead")
        self.create_polygon(x - 5, TOP - 14, x + 5, TOP - 14, x, TOP - 7, fill=PLAYHEAD, outline="", tags="playhead")
        label = f"{t:.1f} с"
        if self._bar_w() and self.sel:
            inside = self.sel[0] * self._bar_dur() <= t < self.sel[1] * self._bar_dur()
            if inside:
                label += f"   (такт {min(self.sel[1], int(t // self._bar_dur()) + 1)})"
        anchor = "e" if x > self.winfo_width() - 90 else "w"
        self.create_text(x + (3 if anchor == "w" else -3), TIME_Y, text=label, anchor=anchor, fill=PLAYHEAD,
                         font=("Segoe UI", 8), tags="playhead")

    def set_marks(self, bars) -> None:
        self.marks = set(bars)
        self._draw()

    # -- internals -------------------------------------------------------------
    def _seconds(self) -> float:
        r = self.tune.recipe
        return r.bars * r.meter / r.beats_per_sec

    def _bar_dur(self) -> float:
        r = self.tune.recipe
        return r.meter / r.beats_per_sec

    def _bar_w(self) -> float:
        return (self.winfo_width() - 2 * PAD) / max(1, self.tune.recipe.bars)

    def _x(self, t: float) -> float:
        return PAD + t / self._bar_dur() * self._bar_w()

    def _bar_at(self, x: float) -> int:
        return max(0, min(self.tune.recipe.bars - 1, int((x - PAD) / self._bar_w())))

    def _changed(self):
        if self.on_change:
            self.on_change()

    def _down(self, event):
        if not self.tune:
            return
        self._anchor = self._bar_at(event.x)
        self.sel = (self._anchor, self._anchor + 1)
        self.playhead = self.bar_start(self._anchor)
        self._draw()
        if self.on_seek:
            self.on_seek(self._anchor)
        self._changed()

    def _drag(self, event):
        if self._anchor is None or not self.tune:
            return
        bar = self._bar_at(event.x)
        self.sel = (min(self._anchor, bar), max(self._anchor, bar) + 1)
        self._draw()
        self._changed()

    def _double(self, event):
        if self.tune and self.on_play_from:
            self.on_play_from(self._bar_at(event.x))

    def _draw(self):
        self.delete("all")
        if not self.tune or self.winfo_width() < 60:
            return
        r = self.tune.recipe
        bars, bar_w = r.bars, self._bar_w()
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
            self.create_rectangle(x0 + 1, TOP, x1 - 1, BOTTOM, fill=fill, outline=outline, width=width)
            if bar in self.marks:  # «здесь не нравится»: red strip above the bar and a red underline
                self.create_rectangle(x0 + 1, TOP - 8, x1 - 1, TOP - 3, fill=MARK, outline="")
                self.create_line(x0 + 1, BOTTOM - 1, x1 - 1, BOTTOM - 1, fill=MARK, width=2)
        for phrase in range((bars + 3) // 4):
            x = PAD + phrase * 4 * bar_w + 3
            part = r.form[phrase] if phrase < len(r.form) else ""
            self.create_text(x, 10, text=part, anchor="w", fill=ACCENT if part == "B" else MUTED, font=("Segoe UI", 9, "bold"))
            bar = phrase * 4
            if bar % 8 == 0 or phrase == (bars + 3) // 4 - 1:
                seconds = self.bar_start(bar)
                self.create_text(x, LABEL_Y, text=f"{bar + 1}", anchor="w", fill=FG, font=("Segoe UI", 8))
                self.create_text(x + 14, LABEL_Y, text=f"{seconds:.0f} с", anchor="w", fill=MUTED, font=("Segoe UI", 8))
        self.create_text(self.winfo_width() - PAD, 10, text="такты · A/B — части темы", anchor="e", fill=MUTED, font=("Segoe UI", 8))
        self.create_text(PAD, HINT_Y, anchor="w", fill=MUTED, font=("Segoe UI", 8),
                         text="Клик по шкале — выделить такт и перемотать · двойной клик — играть с такта · пробел — играть/пауза · красное — замечание")
        self.set_playhead(self.playhead)
