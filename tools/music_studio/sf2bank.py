"""
Minimal SoundFont 2 reader: presets -> instruments -> zones -> 16-bit samples.

Only what the studio needs to play a note: key/velocity ranges, root key, tuning,
attenuation, pan, loop points and the volume envelope. No modulators, no filters.
Spec: SF2 2.01 (RIFF 'sfbk', chunks phdr/pbag/pgen/pmod/inst/ibag/igen/imod/shdr + smpl).
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

# generator operators used here (SF2 2.01 enum)
INSTRUMENT, KEY_RANGE, VEL_RANGE = 41, 43, 44  # 41 = terminal of a preset zone
PAN, ATTACK, HOLD, DECAY, SUSTAIN, RELEASE = 17, 34, 35, 36, 37, 38
ATTENUATION, COARSE_TUNE, FINE_TUNE, SAMPLE, SAMPLE_MODES, ROOT_KEY = 48, 51, 52, 53, 54, 58


def timecents(v: int) -> float:
    """SF2 time in timecents -> seconds; -12000 (and below) means 'effectively zero'."""
    return 0.0 if v <= -12000 else 2 ** (v / 1200)


@dataclass
class Sample:
    name: str
    start: int
    end: int
    loop_start: int
    loop_end: int
    rate: int
    original_pitch: int
    pitch_correction: int


@dataclass
class Zone:
    gens: dict = field(default_factory=dict)
    instrument: int | None = None  # preset zone
    sample: int | None = None      # instrument zone


@dataclass
class Preset:
    name: str
    bank: int
    program: int
    zones: list  # [Zone] (first may be global: no instrument)


@dataclass
class Instrument:
    name: str
    zones: list  # [Zone] (first may be global: no sample)


class Bank:
    def __init__(self, path: Path):
        data = Path(path).read_bytes()
        if data[:4] != b"RIFF" or data[8:12] != b"sfbk":
            raise ValueError(f"not a SoundFont 2 file: {path}")
        self.samples_pcm: np.ndarray | None = None
        self.presets: list[Preset] = []
        self.instruments: list[Instrument] = []
        chunks = list(_chunks(data, 12, len(data)))  # sdta/smpl comes before pdta: materialise first
        sdta = next((body[4:] for name, body in chunks if name == b"LIST" and body[:4] == b"sdta"), b"")
        smpl_chunk = next((payload for sub, payload in _chunks(sdta, 0, len(sdta)) if sub == b"smpl"), None)
        self.samples_pcm = np.frombuffer(smpl_chunk, dtype="<i2") if smpl_chunk else np.zeros(0, "<i2")
        for name, body in chunks:
            if name != b"LIST" or body[:4] != b"pdta":
                continue
            parts = {sub: payload for sub, payload in _chunks(body, 4, len(body))}
            self._read_pdta(parts)
            break
        if self.samples_pcm is None or len(self.samples_pcm) == 0:
            raise ValueError(f"no sample data in {path}")

    def _read_pdta(self, parts: dict) -> None:
        def rec(chunk: bytes, size: int):
            for off in range(0, len(chunk) - size + 1, size):
                yield chunk[off:off + size]
        shdr = [struct.unpack("<20sIIIIIBbHH", r) for r in rec(parts[b"shdr"], 46)]
        igen = [struct.unpack("<HH", r) for r in rec(parts[b"igen"], 4)]
        ibag = [struct.unpack("<HH", r) for r in rec(parts[b"ibag"], 4)]
        pgen = [struct.unpack("<HH", r) for r in rec(parts[b"pgen"], 4)]
        pbag = [struct.unpack("<HH", r) for r in rec(parts[b"pbag"], 4)]

        self.samples = [Sample(*s[:8]) for s in shdr[:-1]]  # the last record is EOS; link/type unused

        def zones(bags, gens, terminal) -> list[Zone]:
            """One Zone per bag; a preset/instrument owns bags[i] .. bags[i+1] of its record."""
            out = []
            for i in range(len(bags) - 1):
                zone = Zone()
                for op, amount in gens[bags[i][0]:bags[i + 1][0]]:  # record = (genOper, genAmount)
                    if op == terminal:
                        if terminal == INSTRUMENT:
                            zone.instrument = amount
                        else:
                            zone.sample = amount
                    elif op in (KEY_RANGE, VEL_RANGE):
                        zone.gens[op] = (amount & 0xFF, amount >> 8)
                    else:
                        zone.gens[op] = amount
                out.append(zone)
            return out

        inst_records = [struct.unpack("<20sH", r[:22]) for r in rec(parts[b"inst"], 22)]
        inst_zones = zones(ibag, igen, SAMPLE)
        self.instruments = [Instrument(name.rstrip(b"\0").decode("latin-1"),
                                       inst_zones[ndx:inst_records[i + 1][1]] if i + 1 < len(inst_records) else inst_zones[ndx:])
                            for i, (name, ndx) in enumerate(inst_records[:-1])]  # last record is EOI
        preset_records = [struct.unpack("<20sHHH", r[:26]) for r in rec(parts[b"phdr"], 38)]
        preset_zones = zones(pbag, pgen, INSTRUMENT)
        for i, (name, program, bank, ndx) in enumerate(preset_records[:-1]):  # last record is EOP
            end = preset_records[i + 1][3] if i + 1 < len(preset_records) else len(preset_zones)
            self.presets.append(Preset(name.rstrip(b"\0").decode("latin-1"), bank, program, preset_zones[ndx:end]))

    def sample_data(self, sample: Sample) -> np.ndarray:
        return self.samples_pcm[sample.start:sample.end].astype("float32") / 32768.0

    def find(self, program: int | None = None) -> Preset:
        """Preset by program number, or the first one."""
        return next((p for p in self.presets if p.program == program), self.presets[0])


def _chunks(data: bytes, start: int, end: int):
    pos = start
    while pos + 8 <= end:
        name = data[pos:pos + 4]
        size = struct.unpack("<I", data[pos + 4:pos + 8])[0]
        yield name, data[pos + 8:pos + 8 + size]
        pos += 8 + size + (size & 1)
