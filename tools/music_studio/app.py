"""
Графическая студия музыки «Пепел и Мана»: выбор сцены, сочинение, прослушивание,
запись трека в игру. Запуск: python tools/music_studio/app.py

Треки сочиняются процедурно и синтезируются с нуля (tools/music_studio/synth.py):
балалайка, гусли, гармонь, свирель, скрипка, гудок, било, бас, бубен, барабан, ложки.
"""
import queue
import subprocess
import sys
import threading
import wave
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import tkinter as tk

import numpy as np
import sounddevice as sd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compose import TONICS, compose, render  # noqa: E402
from presets import PRESETS  # noqa: E402
from synth import INSTRUMENTS, PERCUSSION, real_instrument, real_names, resample  # noqa: E402

ROOT = HERE.parents[1]
MUSIC_DIR = ROOT / "assets" / "audio" / "music"
GAME_SR = 22050  # sample rate of the tracks already in the game
MELODIC = [n for n in INSTRUMENTS if n not in PERCUSSION and n not in ("Бас", "Гудок", "Било")]
BG, PANEL, FG, ACCENT, MUTED = "#17171c", "#202027", "#e8dfc8", "#c9973f", "#9a9488"


def write_wav(path: Path, stereo: np.ndarray, sr: int) -> None:
    pcm = (np.clip(stereo, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def write_ogg(path: Path, stereo: np.ndarray) -> None:
    import imageio_ffmpeg
    import soundfile as sf
    tmp = path.with_suffix(".tmp.wav")
    sf.write(str(tmp), stereo, 44100, subtype="PCM_16")
    try:
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", "-i", str(tmp),
                        "-c:a", "libvorbis", "-q:a", "5", str(path)], check=True, capture_output=True)
    finally:
        tmp.unlink(missing_ok=True)


class Studio(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Кузница мелодий — Пепел и Мана")
        self.geometry("980x600")
        self.minsize(860, 520)
        self.configure(bg=BG)
        self.audio: np.ndarray | None = None
        self.tune = None
        self.results: queue.Queue = queue.Queue()
        self._style()
        self._build()
        self.after(100, self._poll)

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
        ttk.Label(left, text="Сцены игры", style="H.TLabel").pack(anchor="w", pady=(14, 4))
        self.scenes = tk.Listbox(left, width=26, height=15, bg=PANEL, fg=FG, selectbackground=ACCENT,
                                 selectforeground="#17171c", activestyle="none", borderwidth=0,
                                 highlightthickness=0, font=("Segoe UI", 11), exportselection=False)
        self.scenes.pack(fill="both", expand=True)
        for preset in PRESETS:
            self.scenes.insert("end", preset.title)
        self.scenes.bind("<<ListboxSelect>>", self._describe)
        self.scenes.selection_set(0)
        self.about = tk.Text(left, height=6, width=26, wrap="word", bg=BG, fg=MUTED, borderwidth=0,
                             font=("Segoe UI", 9))
        self.about.pack(fill="x", pady=(10, 0))
        self.about.configure(state="disabled")

        right = ttk.Frame(self, padding=(8, 14, 14, 14))
        right.pack(side="left", fill="both", expand=True)
        form = ttk.Frame(right)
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

        form2 = ttk.Frame(right)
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

        actions = ttk.Frame(right)
        actions.pack(fill="x", pady=(16, 6))
        self.compose_btn = ttk.Button(actions, text="Сочинить и сыграть", style="Accent.TButton", command=self._compose)
        self.compose_btn.pack(side="left")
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
        ttk.Button(game, text="Все 13 сцен в игру…", command=self._install_all).pack(side="left", padx=6)
        ttk.Label(game, text=f"→ assets/audio/music  ({MUSIC_DIR.parent.name})", style="Muted.TLabel").pack(side="left", padx=8)

        self.info = tk.Text(right, height=5, wrap="word", bg=PANEL, fg=FG, borderwidth=0, font=("Consolas", 10), padx=10, pady=8)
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
        p = self._preset()
        self.about.configure(state="normal")
        self.about.delete("1.0", "end")
        self.about.insert("1.0", f"{p.about}\nТемп {p.bpm[0]}–{p.bpm[1]}, ~{p.seconds:.0f} с\nФайл: {p.file}.wav")
        self.about.configure(state="disabled")

    def _args(self, preset):
        """(seed, bpm, tonic, lead, seconds, drums) from the controls."""
        return (self.seed.get(), self.bpm.get() or None, None if self.tonic.get() == "Авто" else self.tonic.get(),
                None if self.lead.get() == "Авто" else self.lead.get(), self.seconds.get() or None, self.drums.get())

    def _busy(self, on: bool, text=""):
        self.prog.start(12) if on else self.prog.stop()
        for btn in (self.compose_btn, self.install_btn):
            btn["state"] = "disabled" if on else ("normal" if self.audio is not None else "disabled")
        if text:
            self.status.set(text)

    def _show(self, text: str):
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
                    self._play()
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
                audio = render(tune)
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

    def _play(self):
        if self.audio is None:
            return
        data = np.concatenate([self.audio, self.audio]) if self.loop_twice.get() else self.audio
        sd.play(data, 44100)

    def _stop(self):
        try:
            sd.stop()
        except Exception:  # noqa: BLE001
            pass

    def _save(self, kind: str):
        if self.audio is None:
            return
        preset = self._preset()
        default = f"{preset.file}_{self.seed.get()}.{kind}"
        path = filedialog.asksaveasfilename(
            defaultextension=f".{kind}", initialfile=default, title="Сохранить трек",
            filetypes=[("OGG audio", "*.ogg")] if kind == "ogg" else [("WAV audio", "*.wav")])
        if not path:
            return
        if kind == "ogg":
            write_ogg(Path(path), self.audio)
        else:
            write_wav(Path(path), self.audio, 44100)
        self.status.set(f"Сохранено: {path}")

    def _install_one(self):
        preset = self._preset()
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
                                                     "На каждую сцену — своё зерно от текущего + номер сцены.\n"
                                                     "Старые файлы останутся в истории git."):
            return
        seed = self.seed.get()
        self._install([(p, (seed + i, None, None, None, None, True)) for i, p in enumerate(PRESETS)],
                      "Записаны все 13 сцен в assets/audio/music")

    def _install(self, jobs, done_text):
        self._busy(True, "Записываю в игру…")

        def work():
            try:
                for preset, args in jobs:
                    self.results.put(("status", f"Сочиняю: {preset.title}"))
                    tune = compose(preset, seed=args[0], bpm=args[1], tonic=args[2], lead=args[3], seconds=args[4], drums=args[5])
                    write_wav(MUSIC_DIR / f"{preset.file}.wav", resample(render(tune), GAME_SR), GAME_SR)
                self.results.put(("done", done_text + ". Откройте проект в Godot — он переимпортирует треки."))
            except Exception as exc:  # noqa: BLE001
                self.results.put(("error", f"{type(exc).__name__}: {exc}"))

        threading.Thread(target=work, daemon=True).start()


if __name__ == "__main__":
    Studio().mainloop()
