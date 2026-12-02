"""
Графическая студия музыки «Пепел и Мана»: выбор сцены, сочинение, прослушивание,
запись трека в игру. Запуск: python tools/music_studio/app.py

Треки сочиняются процедурно и синтезируются с нуля (tools/music_studio/synth.py):
балалайка, гусли, гармонь, свирель, скрипка, гудок, било, бас, бубен, барабан, ложки.
"""
import queue
import random
import subprocess
import sys
import threading
import wave
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import tkinter as tk

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compose import TONICS, compose, refresh_lead, remove_melody, rewrite_melody  # noqa: E402
from mixer import Section, Sound, bar_times, mix_render  # noqa: E402
from mixpanel import MixPanel  # noqa: E402
from player import Player  # noqa: E402
from presets import PRESETS  # noqa: E402
import remarks  # noqa: E402
from synth import INSTRUMENTS, PERCUSSION, real_instrument, real_names, resample  # noqa: E402
from timeline import Timeline  # noqa: E402
from legacy_mode import LegacyModeMixin  # noqa: E402

ROOT = HERE.parents[1]
MUSIC_DIR = ROOT / "assets" / "audio" / "music"
GAME_SR = 22050  # sample rate of the tracks already in the game
MELODIC = [n for n in INSTRUMENTS if n not in PERCUSSION and n not in ("Бас", "Гудок", "Било")]
BG, PANEL, FG, ACCENT, MUTED = "#17171c", "#202027", "#e8dfc8", "#c9973f", "#9a9488"
CONTEXT = 1.5   # seconds played before and after the selected bars
# widgets where Space types a space or presses the button instead of toggling playback
NO_SPACE = ("Entry", "Text", "Listbox", "TEntry", "TCombobox", "TSpinbox", "TButton", "TCheckbutton")


def write_wav(path: Path, stereo: np.ndarray, sr: int) -> None:
    pcm = (np.clip(stereo, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def write_ogg(path: Path, stereo: np.ndarray, sr: int = 44100) -> None:
    import imageio_ffmpeg
    import soundfile as sf
    tmp = path.with_suffix(".tmp.wav")
    sf.write(str(tmp), stereo, sr, subtype="PCM_16")
    try:
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", "-i", str(tmp),
                        "-c:a", "libvorbis", "-q:a", "5", str(path)], check=True, capture_output=True)
    finally:
        tmp.unlink(missing_ok=True)


class Studio(LegacyModeMixin, tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Кузница мелодий — Пепел и Мана")
        self.geometry("980x930")
        self.minsize(900, 820)
        self.configure(bg=BG)
        self.audio: np.ndarray | None = None
        self.tune = None
        self.tune_preset: str | None = None  # scene id of the tune in memory
        self.undo: list = []                  # melodies before each edit (newest last)
        self.track_cache: dict = {}           # rendered tracks, reused after an edit
        self.sound = Sound()                  # mixer settings of the whole track
        self.sections: list = []              # Section: sound adjustments for selected bars
        self.busy = False                     # a render is running
        self.mode = "scene"                   # scene: compose from scratch; legacy: edit a finished track
        self.legacy = None                    # legacy.LegacyTrack currently open
        self.base = None                      # its audio after the cuts/splices (sound settings not applied)
        self.sr = 44100                       # sample rate of self.audio
        self.copied = None                    # (t0, t1) seconds remembered for «Вставить сюда»
        self.tracks: list = []                # finished tracks found in assets/audio/music
        self.MUSIC_DIR = MUSIC_DIR            # for the legacy-mode mixin
        self.results: queue.Queue = queue.Queue()
        self.player = Player()                # streaming playback: seek, pause, repeat a passage
        self.paused_at: float | None = None   # where Space paused; Space again continues from here
        self.resume_at: float | None = None   # playing position to bring back after a re-mix
        self._style()
        self._build()
        self.bind("<space>", self._space)
        self.after(100, self._poll)

    def destroy(self):
        self.player.close()
        super().destroy()

    def _style(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure(".", background=BG, foreground=FG, fieldbackground=PANEL, bordercolor="#34343d",
                     troughcolor=PANEL, darkcolor=PANEL, lightcolor=PANEL, insertcolor=FG)
        st.configure("TFrame", background=BG)
        st.configure("TLabel", background=BG, foreground=FG, font=("Segoe UI", 10))
        st.configure("Muted.TLabel", foreground=MUTED, font=("Segoe UI", 9))
        st.configure("Title.TLabel", font=("Segoe UI", 16, "bold"), foreground=ACCENT)
        st.configure("H.TLabel", font=("Segoe UI", 11, "bold"), foreground=ACCENT)
        st.configure("TButton", font=("Segoe UI", 10), padding=(12, 6), background="#2b2b34", foreground=FG)
        st.map("TButton", background=[("active", ACCENT)], foreground=[("active", "#17171c")])
        st.configure("Accent.TButton", font=("Segoe UI", 11, "bold"), background=ACCENT, foreground="#17171c")
        st.map("Accent.TButton", background=[("active", "#e0b35a")])
        st.configure("TCheckbutton", background=BG, font=("Segoe UI", 10))
        st.map("TCheckbutton", background=[("active", BG)])
        st.configure("TCombobox", font=("Segoe UI", 10), padding=3, arrowcolor=ACCENT)
        st.map("TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", FG), ("!disabled", FG)],
               background=[("readonly", ACCENT)], selectbackground=[("readonly", PANEL)], selectforeground=[("readonly", FG)])
        st.configure("TSpinbox", font=("Segoe UI", 10), padding=3, arrowsize=11, arrowcolor=ACCENT)
        st.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=PANEL, bordercolor=PANEL)

    def _build(self):
        left = ttk.Frame(self, padding=(14, 14, 8, 14))
        left.pack(side="left", fill="y")
        ttk.Label(left, text="Кузница мелодий", style="Title.TLabel").pack(anchor="w")
        self.source = tk.StringVar(value="Сцены студии")
        source_box = ttk.Combobox(left, textvariable=self.source, state="readonly", width=24,
                                  values=["Сцены студии", "Треки игры (готовые)"])
        source_box.pack(anchor="w", pady=(10, 0))
        source_box.bind("<<ComboboxSelected>>", self._switch_source)
        self.list_title = tk.StringVar(value="Сцены игры")
        ttk.Label(left, textvariable=self.list_title, style="H.TLabel").pack(anchor="w", pady=(10, 4))
        self.scenes = tk.Listbox(left, width=26, height=15, bg=PANEL, fg=FG, selectbackground=ACCENT,
                                 selectforeground="#17171c", activestyle="none", borderwidth=0,
                                 highlightthickness=0, font=("Segoe UI", 11), exportselection=False)
        self.scenes.pack(fill="both", expand=True)
        for preset in PRESETS:
            self.scenes.insert("end", preset.title)
        self.scenes.bind("<<ListboxSelect>>", self._load_selected)
        self.scenes.selection_set(0)
        self.about = tk.Text(left, height=6, width=26, wrap="word", bg=BG, fg=MUTED, borderwidth=0,
                             font=("Segoe UI", 9))
        self.about.pack(fill="x", pady=(10, 0))
        self.about.configure(state="disabled")

        right = ttk.Frame(self, padding=(8, 14, 14, 14))
        right.pack(side="left", fill="both", expand=True)
        form = self.form = ttk.Frame(right)
        form.pack(fill="x")
        ttk.Label(form, text="Зерно:").grid(row=0, column=0, sticky="w")
        self.seed = tk.IntVar(value=1)
        ttk.Spinbox(form, from_=0, to=9999, textvariable=self.seed, width=6).grid(row=0, column=1, sticky="w", padx=(6, 18))
        ttk.Button(form, text="Случайно", command=lambda: self.seed.set(np.random.randint(0, 10000))).grid(row=0, column=2, sticky="w", padx=(0, 18))
        ttk.Label(form, text="Темп:").grid(row=0, column=3, sticky="w")
        self.bpm = tk.IntVar(value=0)
        ttk.Spinbox(form, from_=0, to=220, textvariable=self.bpm, width=5).grid(row=0, column=4, sticky="w", padx=(6, 4))
        ttk.Label(form, text="0 — как у сцены", style="Muted.TLabel").grid(row=0, column=5, sticky="w", padx=(0, 18))
        ttk.Label(form, text="Тональность:").grid(row=0, column=6, sticky="w")
        self.tonic = tk.StringVar(value="Авто")
        ttk.Combobox(form, textvariable=self.tonic, state="readonly", width=9,
                     values=["Авто", *TONICS]).grid(row=0, column=7, sticky="w", padx=6)

        form2 = self.form2 = ttk.Frame(right)
        form2.pack(fill="x", pady=(10, 0))
        ttk.Label(form2, text="Ведущий инструмент:").grid(row=0, column=0, sticky="w")
        self.lead = tk.StringVar(value="Авто")
        ttk.Combobox(form2, textvariable=self.lead, state="readonly", width=12,
                     values=["Авто", *MELODIC]).grid(row=0, column=1, sticky="w", padx=(6, 18))
        ttk.Label(form2, text="Длина, с:").grid(row=0, column=2, sticky="w")
        self.seconds = tk.IntVar(value=0)
        ttk.Spinbox(form2, from_=0, to=300, increment=4, textvariable=self.seconds, width=5).grid(row=0, column=3, sticky="w", padx=(6, 4))
        ttk.Label(form2, text="0 — как у сцены", style="Muted.TLabel").grid(row=0, column=4, sticky="w", padx=(0, 18))
        self.drums = tk.BooleanVar(value=True)
        ttk.Checkbutton(form2, text="Ударные", variable=self.drums).grid(row=0, column=5, sticky="w")
        self.loop_twice = tk.BooleanVar(value=True)
        ttk.Checkbutton(form2, text="Слушать луп дважды", variable=self.loop_twice).grid(row=0, column=6, sticky="w", padx=(12, 0))

        actions = self.actions = ttk.Frame(right)
        actions.pack(fill="x", pady=(16, 6))
        self.compose_btn = ttk.Button(actions, text="Сочинить и сыграть", style="Accent.TButton", command=self._compose)
        self.compose_btn.pack(side="left")
        self.play_btn_master = actions
        self.play_btn = ttk.Button(actions, text="▶ Играть", command=self._play, state="disabled")
        self.play_btn.pack(side="left", padx=6)
        ttk.Button(actions, text="■ Стоп", command=self._stop).pack(side="left")
        ttk.Button(actions, text="💾 OGG…", command=lambda: self._save("ogg"), state="disabled").pack(side="left", padx=(18, 6))
        self.save_wav_btn = ttk.Button(actions, text="💾 WAV…", command=lambda: self._save("wav"), state="disabled")
        self.save_wav_btn.pack(side="left")

        game = ttk.Frame(right)
        game.pack(fill="x", pady=(4, 6))
        self.install_btn = ttk.Button(game, text="Записать эту сцену в игру", command=self._install_one, state="disabled")
        self.install_btn.pack(side="left")
        self.install_all_btn = ttk.Button(game, text="Все 13 сцен в игру…", command=self._install_all)
        self.install_all_btn.pack(side="left", padx=6)
        ttk.Label(game, text=f"→ assets/audio/music  ({MUSIC_DIR.parent.name})", style="Muted.TLabel").pack(side="left", padx=8)

        # bar ruler: select the bars you dislike and re-write only them; click = seek
        self.timeline = Timeline(right, on_change=self._on_selection, on_seek=self._seek_bar,
                                 on_play_from=self._play_from_bar)
        self.timeline.pack(fill="x", pady=(4, 4))
        edit = self.edit_scene = ttk.Frame(right)
        edit.pack(fill="x", pady=(0, 6))
        self.rewrite_btn = ttk.Button(edit, text="Пересочинить", command=self._rewrite_selection, state="disabled")
        self.rewrite_btn.pack(side="left")
        self.mute_btn = ttk.Button(edit, text="Убрать мелодию", command=self._remove_selection, state="disabled")
        self.mute_btn.pack(side="left", padx=6)
        self._build_legacy_edit(right)  # edit_legacy: shown only for the «Треки игры» source
        common = ttk.Frame(right)  # for both sources: selection playback, undo, sound-section list
        common.pack(fill="x", pady=(0, 6))
        self.selection_btn = ttk.Button(common, text="▶ Выделенное", command=self._play_selection, state="disabled")
        self.selection_btn.pack(side="left")
        self.loop_sel = tk.BooleanVar(value=False)
        ttk.Checkbutton(common, text="Повторять выделенное", variable=self.loop_sel,
                        command=self._loop_changed).pack(side="left", padx=(4, 0))
        self.undo_btn = ttk.Button(common, text="↶ Вернуть", command=self._undo, state="disabled")
        self.undo_btn.pack(side="left", padx=(12, 6))
        self.sel_lbl = tk.StringVar(value="Проведите мышью по шкале, чтобы выделить такты")
        ttk.Label(common, textvariable=self.sel_lbl, style="Muted.TLabel").pack(side="left", padx=6)

        # «здесь не нравится»: the remark is stored with the selected bars (two rows: everything fits)
        mark = ttk.Frame(right)
        mark.pack(fill="x", pady=(0, 2))
        ttk.Label(mark, text="Что не нравится в выделенных тактах:").pack(side="left")
        self.remark_text = tk.StringVar()
        self.remark_entry = ttk.Entry(mark, textvariable=self.remark_text, width=10)
        self.remark_entry.pack(side="left", fill="x", expand=True, padx=(6, 6))
        self.remark_entry.bind("<Return>", lambda _e: self._add_remark())
        self.remark_btn = ttk.Button(mark, text="Запомнить замечание", command=self._add_remark, state="disabled")
        self.remark_btn.pack(side="left")
        mark2 = ttk.Frame(right)
        mark2.pack(fill="x", pady=(0, 6))
        ttk.Button(mark2, text="Скопировать для чата", command=self._copy_remarks).pack(side="left")
        self.unmark_btn = ttk.Button(mark2, text="Снять замечание", command=self._remove_remark, state="disabled")
        self.unmark_btn.pack(side="left", padx=(6, 0))
        ttk.Label(mark2, text="замечания копятся в tools/music_studio/remarks.json — агент читает их в новом чате",
                  style="Muted.TLabel").pack(side="left", padx=(12, 0))

        self.mixpanel = MixPanel(right, on_change=self._apply_sound)
        self.mixpanel.pack(fill="x", pady=(0, 6))
        self.mixpanel.set_instruments(MELODIC)
        self.mixpanel.add_header_button("Убрать звуковые правки", self._clear_sections)

        self.info = tk.Text(right, height=4, wrap="word", bg=PANEL, fg=FG, borderwidth=0, font=("Consolas", 10), padx=10, pady=8)
        self.info.pack(fill="both", expand=True)
        self.info.configure(state="disabled")
        bar = ttk.Frame(right)
        bar.pack(fill="x", pady=(8, 0))
        self.status = tk.StringVar(value="Выберите сцену и нажмите «Сочинить»")
        ttk.Label(bar, textvariable=self.status, style="Muted.TLabel").pack(side="left")
        self.prog = ttk.Progressbar(bar, mode="indeterminate", length=140)
        self.prog.pack(side="right")
        found = real_names()
        self.status.set(("Настоящие записи: " + ", ".join(found).lower() + "; остальные инструменты синтезированы")
                        if found else "Банки записей не найдены — все инструменты синтезированы (см. BANKS.md)")
        self._describe()

    # -- helpers ----------------------------------------------------------------
    def _preset(self):
        return PRESETS[max(self.scenes.curselection())]

    def _describe(self, _event=None):
        """Show the description of the selected scene (scene mode only)."""
        p = self._preset()
        self.about.configure(state="normal")
        self.about.delete("1.0", "end")
        self.about.insert("1.0", f"{p.about}\nТемп {p.bpm[0]}–{p.bpm[1]}, ~{p.seconds:.0f} с\nФайл: {p.file}.wav")
        self.about.configure(state="disabled")

    def _reset_source_state(self):
        """Forget the track in memory (both sources)."""
        self._stop()
        self.player.load(None, self.sr)
        self.paused_at = self.resume_at = None
        self.tune, self.legacy, self.audio, self.base = None, None, None, None
        self.tune_preset, self.copied = None, None
        self.undo.clear()
        self.sections, self.sound = [], Sound()
        self.track_cache = {}
        self.timeline.show(None)
        for btn in (self.compose_btn, self.play_btn, self.save_wav_btn, self.install_btn):
            btn["state"] = "disabled"
        self._show("")
        self._on_selection()

    def _args(self, preset):
        """(seed, bpm, tonic, lead, seconds, drums) from the controls."""
        return (self.seed.get(), self.bpm.get() or None, None if self.tonic.get() == "Авто" else self.tonic.get(),
                None if self.lead.get() == "Авто" else self.lead.get(), self.seconds.get() or None, self.drums.get())

    def _busy(self, on: bool, text=""):
        self.busy = on
        self.prog.start(12) if on else self.prog.stop()
        for btn in (self.compose_btn, self.install_btn):
            btn["state"] = "disabled" if on else ("normal" if self.audio is not None else "disabled")
        if on:
            for btn in (self.rewrite_btn, self.mute_btn, self.selection_btn, self.undo_btn):
                btn["state"] = "disabled"
        else:
            self._on_selection()
        if text:
            self.status.set(text)

    def _show(self, text: str):
        self._info_base = text
        self._refresh_info()

    def _refresh_info(self):
        """The description of what is open, followed by the remarks about it."""
        track = self._open_track()
        text = getattr(self, "_info_base", "") + (self._remarks_note(track) if track else "")
        self.info.configure(state="normal")
        self.info.delete("1.0", "end")
        self.info.insert("1.0", text)
        self.info.configure(state="disabled")

    def _poll(self):
        try:
            while True:
                kind, payload = self.results.get_nowait()
                if kind == "tune":
                    self.tune, self.audio, info = payload
                    self._show(info)
                    self._busy(False, f"Готово: {len(self.audio) / 44100:.0f} с")
                    self.play_btn["state"] = self.save_wav_btn["state"] = self.install_btn["state"] = "normal"
                    self.undo.clear()
                    self.sr = 44100
                    self.tune_preset = self._preset().id
                    self.sound, self.sections = Sound(), []
                    self.mixpanel.section_mode.set(False)
                    self.mixpanel.show(Sound(reverb=self.tune.reverb))
                    self._refresh_sections()
                    self.timeline.show(self.tune)
                    self._show_marks(self._preset().file)
                    self._play()
                elif kind == "legacy":
                    self._legacy_loaded(payload)
                elif kind == "legacy_base":
                    self._legacy_base_ready(payload)
                elif kind == "edited":
                    self.audio = payload
                    self._busy(False, f"Готово: {len(self.audio) / 44100:.0f} с (правка только в выделенных тактах)")
                    self._play_selection()
                elif kind == "mixed":
                    self.audio = payload
                    self._busy(False, f"Готово: {len(self.audio) / 44100:.0f} с (новый микс)")
                    if self.resume_at is not None:  # it was playing before the sliders moved: carry on
                        at, self.resume_at = self.resume_at, None
                        self._start(at)
                elif kind == "cache":
                    self.track_cache = payload
                elif kind == "status":
                    self.status.set(payload)
                elif kind == "done":
                    self._busy(False, payload)
                    messagebox.showinfo("Кузница мелодий", payload)
                elif kind == "error":
                    self._busy(False, "")
                    messagebox.showerror("Ошибка", payload)
        except queue.Empty:
            pass
        if self.player.playing:
            self.timeline.set_playhead(self.player.position())
        text = "⏸ Пауза" if self.player.playing else "▶ Играть"
        if str(self.play_btn["text"]) != text and str(self.play_btn["state"]) != "disabled":
            self.play_btn["text"] = text
        self.after(100, self._poll)

    # -- actions ----------------------------------------------------------------
    def _compose(self):
        preset = self._preset()
        self._stop()
        self._busy(True, "Сочиняю…")
        args = self._args(preset)

        def work():
            try:
                tune = compose(preset, seed=args[0], bpm=args[1], tonic=args[2], lead=args[3], seconds=args[4], drums=args[5])
                cache = {}
                audio = self._render(tune, cache)
                self.results.put(("cache", cache))
                instruments = " · ".join(dict.fromkeys(
                    i + (" (запись)" if real_instrument(i) else "" if i in PERCUSSION else " (синтез)")
                    for i, *_ in tune.tracks))
                info = (f"{tune.bpm} bpm   {tune.key}   ведущий — {tune.lead}\n"
                        f"Лад: {tune.mode}   Длина: {len(audio) / 44100:.1f} с   Луп без шва\n\n"
                        f"Инструменты: {instruments}\n"
                        f"Сцена: {preset.id}  →  {preset.file}.wav")
                self.results.put(("tune", (tune, audio, info)))
            except Exception as exc:  # noqa: BLE001
                self.results.put(("error", f"{type(exc).__name__}: {exc}"))

        threading.Thread(target=work, daemon=True).start()

    # -- playback: play / pause / seek / repeat the selected bars -------------
    def _start(self, start: float, stop_at: float | None = None, repeat_from: float | None = None, repeats: int = 1):
        """Play the current audio from `start` (the playhead goes there at once)."""
        if self.audio is None:
            return
        self.player.load(self.audio, self.sr)
        if not self.player.play(start, stop_at, repeat_from, repeats):
            self.status.set("Звук не пошёл: " + self.player.error)
            return
        self.paused_at = None
        self.timeline.set_playhead(max(0.0, start))

    def _play(self):
        """▶ / ⏸: from the paused position, else from the selected bars (or the playhead)."""
        if self.player.playing:
            self.paused_at = self.player.position()
            self.player.pause()
            self.timeline.set_playhead(self.paused_at)
            return
        if self.audio is None:
            return
        if self.paused_at is not None:
            self._start(self.paused_at)
            return
        start = self.timeline.selection_seconds()[0] if self.timeline.sel else (self.timeline.playhead or 0.0)
        twice = 2 if (self.mode == "scene" and self.loop_twice.get()) else 1  # a finished game track is not a loop
        self._start(max(0.0, start), repeats=twice)

    def _stop(self):
        self.player.stop()
        self.paused_at = self.resume_at = None
        if self.timeline.tune is not None:
            self.timeline.set_playhead(self._selection_start())

    def _selection_start(self) -> float:
        sel = self.timeline.selection_seconds()
        return sel[0] if sel else 0.0

    def _space(self, event):
        """Space: play / pause — unless the keyboard focus is in a field or on a button."""
        if event.widget.winfo_class() in NO_SPACE or str(self.play_btn["state"]) == "disabled":
            return
        self.focus_set()
        self._play()
        return "break"

    def _seek_bar(self, bar: int):
        """A click on the ruler: the playhead goes to the bar; if it was playing it goes on from there."""
        self.paused_at = None
        at = self.timeline.bar_start(bar)
        self.timeline.set_playhead(at)
        if self.player.playing:
            self._start(at)

    def _play_from_bar(self, bar: int):
        self.focus_set()
        self._start(self.timeline.bar_start(bar))

    def _loop_changed(self):
        if self.loop_sel.get() and self.player.playing and self.timeline.sel:
            self._play_selection()  # switch to repeating the selection right away

    def _play_selection(self):
        """Play the selected bars: once with a little context before and after, or — with
        «Повторять выделенное» — the bars themselves over and over."""
        sel = self.timeline.selection_seconds()
        if self.audio is None or sel is None:
            return
        length = len(self.audio) / self.sr
        if self.loop_sel.get():
            t0, t1 = max(0.0, sel[0]), min(sel[1], length)
            self._start(t0, stop_at=t1, repeat_from=t0)
        else:
            a, b = max(0.0, sel[0] - CONTEXT), min(length, sel[1] + CONTEXT)
            self._start(a, stop_at=b if b < length else None)

    # -- remarks: «here I don't like it» ---------------------------------------
    def _open_track(self) -> str:
        """File name (without .wav) of what is open; "" when nothing."""
        if self.mode == "legacy":
            return self.legacy.path.stem if self.legacy is not None else ""
        return self._preset().file if self.tune is not None else ""

    def _target(self):
        """(track file name, title, (t0, t1) of the selected bars) of what is open."""
        sel, track = self.timeline.sel, self._open_track()
        if sel is None or not track:
            return "", "", (0.0, 0.0)
        if self.mode == "legacy":
            return track, self.legacy.title, self.legacy.bar_times(*sel)
        return track, self._preset().title, bar_times(self.tune, *sel)

    def _remarks_note(self, track: str) -> str:
        """Text for the info panel: the remarks about this track."""
        open_ = remarks.for_track(track, open_only=True)
        if not open_:
            return ""
        return "\n\nЗамечания к этой музыке:\n" + "\n".join("  — " + remarks.describe(r, with_track=False) for r in open_)

    def _show_marks(self, track: str):
        self.timeline.set_marks(b for r in remarks.for_track(track, open_only=True) for b in range(r["bars"][0] - 1, r["bars"][1]))

    def _add_remark(self):
        sel = self.timeline.sel
        if sel is None:
            self.status.set("Сначала выделите такты на шкале")
            return
        track, title, seconds = self._target()
        if not track:
            return
        remark = remarks.add(track, title, (sel[0] + 1, sel[1]), seconds, self.remark_text.get())
        self.remark_text.set("")
        self._show_marks(track)
        self._refresh_info()
        self._on_selection()
        self.status.set("Запомнено: " + remarks.describe(remark, with_track=False)
                        + ".  Вставьте в чат кнопкой «Скопировать для чата»")

    def _remove_remark(self):
        """Withdraw the remarks about the selected bars of this track."""
        track = self._open_track()
        b0, b1 = self.timeline.sel
        for remark in remarks.for_track(track, open_only=True):
            if remark["bars"][0] <= b1 and remark["bars"][1] > b0:
                remarks.remove(remark)
        self._show_marks(track)
        self._refresh_info()
        self._on_selection()
        self.status.set("Замечание снято")

    def _copy_remarks(self):
        text = remarks.for_chat()
        if not text:
            self.status.set("Замечаний пока нет: выделите такты, напишите что не нравится, «Запомнить замечание»")
            return
        self.clipboard_clear()
        self.clipboard_append(text)
        self.status.set(f"Скопировано замечаний: {text.count(chr(10))} — вставьте в чат с агентом (Ctrl+V)")

    # -- editing selected bars -------------------------------------------------
    def _on_selection(self):
        """Selection changed (or the tune changed): refresh the label and the buttons."""
        if self.mode == "legacy":
            return self._legacy_on_selection()
        sel = self.timeline.selection_seconds() if self.tune is not None else None
        has = sel is not None and self.tune is not None
        if sel:
            b0, b1 = self.timeline.sel
            self.sel_lbl.set(f"Такты {b0 + 1}–{b1}  ·  {sel[0]:.1f}–{sel[1]:.1f} с")
        else:
            self.sel_lbl.set("Проведите мышью по шкале, чтобы выделить такты")
        for btn in (self.rewrite_btn, self.mute_btn, self.selection_btn):
            btn["state"] = "normal" if has and not self.busy else "disabled"
        self.undo_btn["state"] = "normal" if self.undo and not self.busy else "disabled"
        self._remark_buttons(has)
        if has and self.mixpanel.section_mode.get():
            self.mixpanel.show(self._section_sound(b0, b1))

    def _remark_buttons(self, has: bool):
        self.remark_btn["state"] = "normal" if has and not self.busy else "disabled"
        marked = False
        if has:
            track = self._open_track()
            b0, b1 = self.timeline.sel
            marked = any(r["bars"][0] <= b1 and r["bars"][1] > b0 for r in remarks.for_track(track, open_only=True))
        self.unmark_btn["state"] = "normal" if marked and not self.busy else "disabled"

    # -- mixer: whole track or selected bars --------------------------------
    def _render(self, tune, cache):
        """Render with the current mixer settings and section adjustments."""
        return mix_render(tune, cache, self.sound, self.sections)

    def _section_sound(self, bar0: int, bar1: int) -> Sound:
        """Sound stored for exactly these bars (neutral when none)."""
        sec = next((x for x in self.sections if (x.bar0, x.bar1) == (bar0, bar1)), None)
        return sec.sound if sec else Sound(reverb=0)

    def _refresh_sections(self):
        self.timeline.sections = self.sections
        self.timeline._draw()
        text = "Звуковые правки: " + ", ".join(f"такты {x.bar0 + 1}–{x.bar1}" for x in self.sections) if self.sections else ""
        self.mixpanel.set_sections_text(text)

    def _apply_sound(self):
        """A slider moved (after a pause) or the mode switched: re-mix."""
        if self.busy or (self.tune is None and self.legacy is None):
            return
        was_at = self.player.position() if self.player.playing else None
        self._stop()
        self.resume_at = was_at
        if self.mode == "legacy":
            return self._legacy_apply_sound()
        if self.mixpanel.section_mode.get():
            if not self.timeline.sel:
                self.status.set("Сначала выделите такты на шкале")
                return
            b0, b1 = self.timeline.sel
            sound = self.mixpanel.sound()
            # a new adjustment replaces the ones it overlaps with
            self.sections = [x for x in self.sections if x.bar1 <= b0 or x.bar0 >= b1]
            if not sound.is_neutral():
                self.sections.append(Section(b0, b1, sound))
            self._refresh_sections()
        else:
            self.sound = self.mixpanel.sound()
        tune, cache = self.tune, self.track_cache
        selection = self.mixpanel.section_mode.get()

        def work():
            try:
                self.results.put(("edited" if selection else "mixed", self._render(tune, cache)))
            except Exception as exc:  # noqa: BLE001
                self.results.put(("error", f"{type(exc).__name__}: {exc}"))

        self._busy(True, "Перемешиваю…")
        threading.Thread(target=work, daemon=True).start()

    def _clear_sections(self):
        if not self.sections:
            return
        self.sections = []
        self._refresh_sections()
        if self.mixpanel.section_mode.get():  # neutral sliders, or the next apply would re-create one
            self.mixpanel.show(Sound(reverb=0))
        self._apply_sound()

    def _edit(self, apply, status_text, remember: bool = True):
        """Apply a melody edit to the tune, re-render only what changed, play the selection.

        remember: push the current melody onto the undo stack (not for the undo itself).
        """
        self._stop()
        if remember:
            self.undo.append(list(self.tune.recipe.melody))
        tune, cache = self.tune, self.track_cache

        def work():
            try:
                apply(tune)
                self.results.put(("edited", self._render(tune, cache)))
            except Exception as exc:  # noqa: BLE001
                self.results.put(("error", f"{type(exc).__name__}: {exc}"))

        self._busy(True, status_text)
        threading.Thread(target=work, daemon=True).start()

    def _rewrite_selection(self):
        b0, b1 = self.timeline.sel
        self._edit(lambda tune: rewrite_melody(tune, b0, b1, random.randint(0, 999999)),
                   f"Пересочиняю такты {b0 + 1}–{b1}…")

    def _remove_selection(self):
        b0, b1 = self.timeline.sel
        self._edit(lambda tune: remove_melody(tune, b0, b1), f"Убираю мелодию в тактах {b0 + 1}–{b1}…")

    def _undo(self):
        if self.mode == "legacy":
            return self._legacy_undo()
        if not self.undo:
            return
        melody = self.undo.pop()

        def restore(tune):
            tune.recipe.melody = melody
            refresh_lead(tune)

        self._edit(restore, "Возвращаю как было…", remember=False)

    def _save(self, kind: str):
        if self.audio is None:
            return
        if self.mode == "legacy":
            default = f"{self.legacy.path.stem}_edit.{kind}"
        else:
            default = f"{self._preset().file}_{self.seed.get()}.{kind}"
        path = filedialog.asksaveasfilename(
            defaultextension=f".{kind}", initialfile=default, title="Сохранить трек",
            filetypes=[("OGG audio", "*.ogg")] if kind == "ogg" else [("WAV audio", "*.wav")])
        if not path:
            return
        if kind == "ogg":
            write_ogg(Path(path), self.audio, self.sr)
        else:
            write_wav(Path(path), self.audio, self.sr)
        self.status.set(f"Сохранено: {path}")

    def _install_one(self):
        if self.mode == "legacy":
            return self._legacy_install()
        preset = self._preset()
        edited = self.audio is not None and self.tune_preset == preset.id  # keep manual edits
        if edited:
            if not messagebox.askyesno("Запись в игру", f"Записать текущий трек (с правками) в {preset.file}.wav?\n"
                                                            f"Старый файл останется в истории git."):
                return
            audio = resample(self.audio, GAME_SR)
            self._busy(True, "Записываю в игру…")

            def work():
                try:
                    write_wav(MUSIC_DIR / f"{preset.file}.wav", audio, GAME_SR)
                    self.results.put(("done", f"Записан {preset.title}. Откройте проект в Godot — он переимпортирует треки."))
                except Exception as exc:  # noqa: BLE001
                    self.results.put(("error", f"{type(exc).__name__}: {exc}"))

            threading.Thread(target=work, daemon=True).start()
            return
        args = self._args(preset)
        if not messagebox.askyesno("Запись в игру", f"Заменить {preset.file}.wav в игре новым треком?\n"
                                                     f"Старый файл останется в истории git."):
            return
        self._install([(preset, args)], f"Записан {preset.title}")

    def _install_all(self):
        if not MUSIC_DIR.is_dir():
            messagebox.showerror("Игра не найдена", f"Нет папки {MUSIC_DIR}")
            return
        if not messagebox.askyesno("Запись в игру", "Заменить все 13 треков игры новыми?\n"
                                                     f"На каждую сцену — своё зерно от текущего + номер сцены.\n"
                                                     f"Старые файлы останутся в истории git."):
            return
        seed = self.seed.get()
        self._install([(p, (seed + i, None, None, None, None, True)) for i, p in enumerate(PRESETS)],
                      "Записаны все 13 сцен в assets/audio/music")

    def _install(self, jobs, done_text):
        self._stop()
        self._busy(True, "Записываю в игру…")

        def work():
            try:
                for preset, args in jobs:
                    self.results.put(("status", f"Сочиняю: {preset.title}"))
                    tune = compose(preset, seed=args[0], bpm=args[1], tonic=args[2], lead=args[3], seconds=args[4], drums=args[5])
                    write_wav(MUSIC_DIR / f"{preset.file}.wav", resample(mix_render(tune), GAME_SR), GAME_SR)
                self.results.put(("done", done_text + ". Откройте проект в Godot — он переимпортирует треки."))
            except Exception as exc:  # noqa: BLE001
                self.results.put(("error", f"{type(exc).__name__}: {exc}"))

        threading.Thread(target=work, daemon=True).start()


if __name__ == "__main__":
    Studio().mainloop()
