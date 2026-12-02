"""
Потоковый проигрыватель студии: трек играет непрерывно, есть пауза, перемотка и
повтор выделенных тактов. Звук идёт через PortAudio (sounddevice) постоянным
потоком — данные подаются из callback заранее, с запасом больше периода
устройства, поэтому воспроизведение не рвётся, пока окно чем-то занято.
"""
from __future__ import annotations

import threading

import numpy as np
import sounddevice as sd

BLOCK = 2048      # frames per callback: ~46 ms at 44.1 kHz, ~93 ms at 22.05 kHz
FADE = 0.006      # s: ramps on play/pause/seek and the crossfade where a passage repeats


class Player:
    def __init__(self):
        self.audio: np.ndarray | None = None   # (n, 2) float32
        self.sr = 44100
        self._lock = threading.Lock()
        self._stream = None
        self._stream_sr = 0
        self._i = 0              # next frame to feed
        self._end = None         # frame where playback stops (None = end of the track)
        self._loop_from = None   # frame where a repeated passage starts (None = no repeat)
        self._repeats = 1        # how many times the whole track plays
        self._left = 1           # repeats left
        self._playing = False
        self._ramp_in = 0        # frames of the fade-in still to apply (at the next frames fed)
        self._ramp_out = False   # pause requested: fade the next block out, then silence
        self._latency = 0.0      # s from the callback to the speakers
        self._start_frame = 0    # where the sound last (re)started: the playhead never shows earlier
        self.error = ""

    # -- state -----------------------------------------------------------------
    def load(self, audio: np.ndarray | None, sr: int) -> None:
        """A new track (or none); the playhead goes to its start."""
        with self._lock:
            self.audio, self.sr = audio, sr
            self._i, self._end, self._loop_from, self._repeats, self._left = 0, None, None, 1, 1
            self._start_frame = 0
            self._ramp_out = False
            self._playing = False

    @property
    def playing(self) -> bool:
        with self._lock:
            return self._playing

    def position(self) -> float:
        """Where the sound is right now, seconds from the start of the track."""
        with self._lock:
            if self.audio is None or len(self.audio) == 0:
                return 0.0
            last = len(self.audio) / self.sr
            if not self._playing:
                return float(min(self._i / self.sr, last))   # parked: nothing is on its way to the speakers
            at = max(self._start_frame, self._i - self._latency * self.sr)  # minus the part already fed but not yet heard
            return float(min(at / self.sr, last))

    def _len(self) -> int:
        return len(self.audio) if self.audio is not None else 0

    # -- transport -------------------------------------------------------------
    def play(self, start: float = 0.0, stop_at: float | None = None, repeat_from: float | None = None,
             repeats: int = 1) -> bool:
        """Play from `start` seconds. stop_at: where to stop; repeat_from: jump back there
        when stop_at is reached and go on until paused; repeats: play the whole track N times."""
        if self.audio is None or len(self.audio) == 0:
            return False
        try:
            self._ensure_stream()
        except Exception as exc:  # noqa: BLE001 - shown in the status line
            self.error = f"{type(exc).__name__}: {exc}"
            return False
        self.error = ""
        n = len(self.audio)
        with self._lock:
            self._i = int(min(max(start, 0.0), n - 1) * self.sr)
            self._end = int(min(max(stop_at, 0.0), n) * self.sr) if stop_at is not None else None
            self._loop_from = (int(min(max(repeat_from, 0.0), n - 1) * self.sr)
                               if repeat_from is not None else None)
            self._repeats = max(1, int(repeats))
            self._left = self._repeats
            self._ramp_out = False
            self._ramp_in = int(FADE * self.sr)
            self._start_frame = self._i
            self._playing = True
        return True

    def pause(self) -> None:
        """Silence after a short fade; the playhead stays where it is."""
        with self._lock:
            if self._playing:
                self._ramp_out = True

    def stop(self) -> None:
        """Silence at once; the playhead goes to the start."""
        with self._lock:
            self._playing = False
            self._ramp_out = False
            self._i = 0
            self._end = self._loop_from = None

    def close(self) -> None:
        with self._lock:
            self._playing = False
            stream, self._stream = self._stream, None
        if stream is not None:
            stream.stop()
            stream.close()

    # -- internals -------------------------------------------------------------
    def _ensure_stream(self) -> None:
        if self._stream is not None:
            if self._stream_sr == self.sr and self._stream.active:
                return
            self.close()
        self._stream = sd.OutputStream(samplerate=self.sr, channels=2, dtype="float32",
                                       blocksize=BLOCK, callback=self._callback)
        self._stream_sr = self.sr
        self._stream.start()

    def _callback(self, outdata, frames, time_info, status):  # noqa: ARG002 - PortAudio signature
        with self._lock:
            if self._latency == 0.0 and time_info.outputBufferDacTime > 0.0:
                self._latency = max(0.0, time_info.outputBufferDacTime - time_info.currentTime)
            if not self._playing:
                outdata.fill(0.0)
                return
            filled = 0
            while filled < frames:                       # fill the block, jumping back where needed
                limit = self._end if self._end is not None else self._len()
                if self._i >= limit:
                    if self._loop_from is not None and self._loop_from < limit:
                        self._seam(outdata, filled)
                        self._i = self._start_frame = self._loop_from
                        continue
                    if self._left > 1:
                        self._left -= 1
                        self._seam(outdata, filled)
                        self._i = self._start_frame = 0
                        continue
                    break
                k = min(frames - filled, limit - self._i)
                outdata[filled:filled + k] = self.audio[self._i:self._i + k]
                self._i += k
                if self._ramp_in > 0:                    # (re)start or a jump: fade the waveform in
                    m = min(k, self._ramp_in)
                    outdata[filled:filled + m] *= np.linspace(0, 1, m, dtype="float32")[:, None]
                    self._ramp_in -= m
                filled += k
            if filled < frames:
                outdata[filled:] = 0.0
                self._playing = False
            if self._ramp_out:                           # pause: fade this block out, then silence
                m = min(frames, int(FADE * self.sr))
                outdata[:m] *= np.linspace(1, 0, m, dtype="float32")[:, None]
                outdata[m:] = 0.0
                self._i -= frames - m             # the playhead stays where the sound faded out
                self._ramp_out = False
                self._playing = False

    def _seam(self, buf, p: int) -> None:
        """Crossfade where the sound jumps back: the last frames before p fade out,
        the next frames fed fade in."""
        m = min(int(FADE * self.sr), p)
        if m > 0:
            buf[p - m:p] *= np.linspace(1, 0, m, dtype="float32")[:, None]
            self._ramp_in = m
        else:
            self._ramp_in = int(FADE * self.sr)
