"""
«Треки игры» source of the studio: a finished track of the game (a WAV without notes)
opened on the same bar ruler and edited as audio. Mixed into the Studio window
(app.py); the shared state it relies on is declared in Studio.__init__.
"""
import random
import threading
from tkinter import messagebox, ttk

import legacy
from mixer import Sound, Section
from presets import PRESETS, find


class LegacyModeMixin:
    # -- widgets ----------------------------------------------------------------
    def _build_legacy_edit(self, right):
        edit = self.edit_legacy = ttk.Frame(right)
        self.cut_btn = ttk.Button(edit, text="Убрать отрезок", command=self._legacy_cut, state="disabled")
        self.cut_btn.pack(side="left")
        self.copy_btn = ttk.Button(edit, text="Запомнить выделенное", command=self._legacy_copy, state="disabled")
        self.copy_btn.pack(side="left", padx=6)
        self.paste_btn = ttk.Button(edit, text="Вставить сюда", command=self._legacy_paste, state="disabled")
        self.paste_btn.pack(side="left")
        self.replace_btn = ttk.Button(edit, text="Заменить фрагментом из студии", command=self._legacy_replace, state="disabled")
        self.replace_btn.pack(side="left", padx=6)
        self.legacy_btns = (self.cut_btn, self.copy_btn, self.paste_btn, self.replace_btn)

    def _switch_source(self, _event=None):
        self.mode = "legacy" if self.source.get().startswith("Треки") else "scene"
        self._reset_source_state()
        if self.mode == "legacy":
            self.tracks = legacy.found(self.MUSIC_DIR)
            self.list_title.set("Треки игры")
            self.edit_legacy.pack(fill="x", pady=(0, 6), before=self.edit_scene)  # then hide the scene row
            self.edit_scene.pack_forget()
            self.form.pack_forget()
            self.form2.pack_forget()
            self.install_all_btn.pack_forget()
            self.install_btn.config(text="Записать трек в игру")
            self.compose_btn.pack_forget()
            self.mixpanel.set_legacy(True)
            self._about("Готовая запись без нот. Отрезки можно убирать, копировать\nвнутри трека и заменять фрагментом студии в той же тональности\nи темпе; звук — бегунками, целиком или по тактам.")
            self.status.set("Выберите трек игры — он откроется на шкале")
        else:
            self.list_title.set("Сцены игры")
            self.edit_scene.pack(fill="x", pady=(0, 6), before=self.edit_legacy)
            self.edit_legacy.pack_forget()
            self.form2.pack(fill="x", pady=(10, 0), before=self.actions)  # then form above it
            self.form.pack(fill="x", before=self.form2)
            self.install_all_btn.pack(side="left", padx=6)
            self.install_btn.config(text="Записать эту сцену в игру")
            self.compose_btn.pack(side="left", before=self.play_btn)
            self.mixpanel.set_legacy(False)
            self._about("")
        self.scenes.delete(0, "end")
        if self.mode == "legacy":
            for path in self.tracks:
                bpm, tonic, mode, title = legacy.LEGACY.get(path.stem, (100, "—", "", path.stem))
                self.scenes.insert("end", f"{title} · {bpm}" + (f", {tonic.lower()} {legacy.MODE_RU.get(mode, mode)}" if mode else ""))
        else:
            for preset in PRESETS:
                self.scenes.insert("end", preset.title)
        self.scenes.selection_set(0)
        self._load_selected()

    def _load_selected(self, _event=None):
        """List click: describe the scene (scene mode) or open the track (legacy mode)."""
        if not self.scenes.curselection():
            return
        if self.mode == "scene":
            self._describe()
            return
        path = self.tracks[max(self.scenes.curselection())]
        self._reset_source_state()
        self._busy(True, "Открываю трек…")

        def work():
            try:
                self.results.put(("legacy", legacy.load(path)))
            except Exception as exc:  # noqa: BLE001
                self.results.put(("error", f"{type(exc).__name__}: {exc}"))

        threading.Thread(target=work, daemon=True).start()

    # -- state ------------------------------------------------------------------
    def _legacy_loaded(self, track):
        self.legacy = track
        self.sr = track.sr
        self.base = track.audio.copy()
        self.sections, self.sound = [], Sound()
        self.mixpanel.section_mode.set(False)
        self.mixpanel.show(Sound(reverb=0))
        self._refresh_sections()
        self.timeline.show(track)
        self._show_marks(track.path.stem)
        self._legacy_audio_ready(self.base.copy())
        key = f"{track.tonic} {track.mode.replace('_', ' ')}" if track.path.stem in legacy.LEGACY else "темп и тональность неизвестны"
        self._show(f"Трек игры: {track.title}\n{track.bpm} bpm · {key} · {track.seconds:.1f} с · {track.sr} Гц\n"
                   f"Файл: {track.path.name}\n\n"
                   "Это готовая запись без нот: мелодию пересочинить нельзя, но отрезок можно\n"
                   "убрать, скопировать из другого места трека или заменить фрагментом студии\n"
                   "в той же тональности и темпе; звук меняется бегунками целиком или по тактам.")

    def _legacy_audio_ready(self, audio, play: bool = False):
        self.audio = audio
        self._busy(False, f"Готово: {len(self.audio) / self.sr:.0f} с")
        self.play_btn["state"] = self.save_wav_btn["state"] = self.install_btn["state"] = "normal"
        if play:
            self._play_selection()

    def _legacy_on_selection(self):
        sel = self.timeline.selection_seconds() if self.legacy is not None else None
        if sel:
            b0, b1 = self.timeline.sel
            self.sel_lbl.set(f"Такты {b0 + 1}–{b1}  ·  {sel[0]:.1f}–{sel[1]:.1f} с")
        else:
            self.sel_lbl.set("Проведите мышью по шкале, чтобы выделить такты")
        ready = sel is not None and not self.busy
        for btn in self.legacy_btns[:3]:
            btn["state"] = "normal" if (ready and self.audio is not None) else "disabled"
        self.replace_btn["state"] = "normal" if ready and self.audio is not None else "disabled"
        self.paste_btn["state"] = "normal" if ready and self.copied else "disabled"
        self.selection_btn["state"] = "normal" if ready and self.audio is not None else "disabled"
        self.undo_btn["state"] = "normal" if self.undo and not self.busy else "disabled"
        self._remark_buttons(ready)
        if sel and self.mixpanel.section_mode.get():
            self.mixpanel.show(self._section_sound(b0, b1))

    # -- edits (each returns a new base; the sound settings are applied on top) ---
    def _legacy_run(self, label, job, remember=True):
        """Run an audio edit in the background; job(base) -> new base. Undo keeps a copy."""
        self._stop()
        old = self.base
        if remember:
            self.undo.append(old.copy())
        track, sound, sections = self.legacy, self.sound, self.sections

        def work():
            try:
                base = job(old)
                self.results.put(("legacy_base", (base, legacy.process(track, base, sound, sections))))
            except Exception as exc:  # noqa: BLE001
                self.results.put(("error", f"{type(exc).__name__}: {exc}"))

        self._busy(True, label)
        threading.Thread(target=work, daemon=True).start()

    def _legacy_base_ready(self, payload):
        self.base, audio = payload
        self._legacy_audio_ready(audio, play=True)

    def _legacy_cut(self):
        b0, b1 = self.timeline.sel
        self._legacy_run(f"Убираю такты {b0 + 1}–{b1}…", lambda base: legacy.mute(self.legacy, base, b0, b1))

    def _legacy_copy(self):
        self.copied = self.legacy.bar_times(*self.timeline.sel)
        b0, b1 = self.timeline.sel
        self.status.set(f"Запомнены такты {b0 + 1}–{b1}. Выделите место и нажмите «Вставить сюда».")
        self._on_selection()

    def _legacy_paste(self):
        if not self.copied:
            return
        dst = self.legacy.bar_times(*self.timeline.sel)[0]
        self._legacy_run("Вставляю…", lambda base: legacy.copy_over(self.legacy, base, self.copied, dst))

    def _legacy_replace(self):
        b0, b1 = self.timeline.sel
        track = self.legacy
        preset = find(track.path.stem) or PRESETS[0]
        lead = None if self.lead.get() == "Авто" else self.lead.get()
        seed = self.seed.get() if self.seed.get() else random.randint(0, 999999)
        self._legacy_run(f"Сочиняю фрагмент в тональности трека ({preset.title})…",
                         lambda base: legacy.splice(track, base, b0, b1, legacy.studio_fragment(track, b1 - b0, preset, seed, lead)))

    def _legacy_undo(self):
        if not self.undo:
            return
        base = self.undo.pop()
        self._legacy_run("Возвращаю как было…", lambda _old, b=base: b, remember=False)

    def _legacy_apply_sound(self):
        if self.mixpanel.section_mode.get():
            if not self.timeline.sel:
                self.status.set("Сначала выделите такты на шкале")
                return
            b0, b1 = self.timeline.sel
            sound = self.mixpanel.sound()
            self.sections = [x for x in self.sections if x.bar1 <= b0 or x.bar0 >= b1]
            if not sound.is_neutral():
                self.sections.append(Section(b0, b1, sound))
            self._refresh_sections()
        else:
            self.sound = self.mixpanel.sound()
        self._legacy_run("Перемешиваю…", lambda base: base, remember=False)

    def _legacy_install(self):
        track = self.legacy
        if not messagebox.askyesno("Запись в игру", f"Перезаписать {track.path.name} в игре с правками?\n"
                                                        f"Прежняя версия останется в истории git."):
            return
        audio, sr = self.audio, track.sr
        self._busy(True, "Записываю в игру…")

        def work():
            try:
                legacy.write_wav(track.path, audio, sr)
                self.results.put(("done", f"Записан {track.title}. Откройте проект в Godot — он переимпортирует треки."))
            except Exception as exc:  # noqa: BLE001
                self.results.put(("error", f"{type(exc).__name__}: {exc}"))

        threading.Thread(target=work, daemon=True).start()

    def _about(self, text: str) -> None:
        """Text under the list: scene descriptions or the legacy-mode hint."""
        self.about.configure(state="normal")
        self.about.delete("1.0", "end")
        self.about.insert("1.0", text)
        self.about.configure(state="disabled")
