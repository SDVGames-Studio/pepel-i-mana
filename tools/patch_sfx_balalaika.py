# -*- coding: utf-8 -*-
"""v3.1.7 SFX: ks() синхронизирован с балалайкой-примой из музыки v3.1.6
(двойной строй + деревянный корпусный резонанс) — звуки действий в том
же тембре, что и музыка. Запуск: python -I tools/patch_sfx_balalaika.py
"""
import io
import os

P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "tools", "make_sfx_v3.py")
s = io.open(P, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"

old = (
    "    n = int(dur * SR)\n" +
    "    blocks = (n + N - 1) // N\n" +
    "    b = exc.copy()\n" +
    "    out = np.empty(blocks * N)\n" +
    "    for i in range(blocks):\n" +
    "        out[i * N:(i + 1) * N] = b\n"
)
new = (
    "    n = int(dur * SR)\n" +
    "    blocks = (n + N - 1) // N\n" +
    "\n" +
    "    def _ring(b0, period_damp):\n" +
    "        b = b0.copy()\n" +
    "        out = np.empty(blocks * N)\n" +
    "        for i in range(blocks):\n" +
    "            out[i * N:(i + 1) * N] = b\n" +
    "            b = period_damp * 0.5 * (b + np.roll(b, -1))\n" +
    "        return out[:n]\n" +
    "\n" +
    "    out = _ring(exc, damp)\n" +
    "    if N < 600:\n" +
    "        # v3.1.7: ДВОЙНОЙ СТРОЙ балалайки (вторая струна пары, период\n" +
    "        # +1 выборка) + деревянный корпусный резонанс — как в музыке v3.1.6\n" +
    "        b2 = np.concatenate([exc[1:], exc[:1] * 0.9])\n" +
    "        out2 = _ring(b2, damp)\n" +
    "        out = 0.74 * out + 0.42 * out2\n" +
    "        out = out + 0.22 * fft_lp(out, 380)\n"
)
assert s.count(old.replace("\n", nl)) == 1, "count=%d" % s.count(old.replace("\n", nl))
io.open(P, "w", encoding="utf-8", newline="").write(
    s.replace(old.replace("\n", nl), new.replace("\n", nl)))
print("ok: SFX ks = балалайка-прима (синхрон с музыкой)")
