# -*- coding: utf-8 -*-
"""v3.1.6 «балалайка-прима»: ks_pluck → тембр балалайки (двойной строй,
корпусный резонанс, яркий щипок); мелодии весны/лета/осени/меню →
KS-балалайка с МИНИ-ТРЕМОЛО на длинных нотах. Запуск:
python -I tools/patch_balalaika_timbre.py
"""
import io
import os

P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "tools", "make_music_v3.py")
s = io.open(P, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"


def rep(old, new, count=1):
    global s
    old_nl = old.replace("\n", nl)
    new_nl = new.replace("\n", nl)
    assert s.count(old_nl) == count, "count=%d (ждём %d): %r" % (
        s.count(old_nl), count, old[:70])
    s = s.replace(old_nl, new_nl)


# 1) ks_pluck → балалайка-прима
i0 = s.index("def ks_pluck(")
i1 = s.index("def ", i0 + 4)
NEW_FN = '''def ks_pluck(f, dur, vel=1.0, damp=0.996, lp=8000, pick=0.15, course=True):
    """Балалайка-прима (Karplus-Strong): ДВОЙНОЙ СТРОЙ — пара расстроенных
    струн (второй слой на N+1 период, живой хорус-звон), деревянный
    резонанс корпуса (низкий оверлей), яркий щипок у подставки."""
    N = max(2, int(SR / f))
    exc = rng.standard_normal(N)
    exc = fft_lp(exc, min(f * 6.0, lp))
    d = max(1, int(N * pick))
    exc[d:] -= exc[:-d] * 0.4
    exc[:d] *= 0.45
    m = min(N // 8, 24)
    if m > 0 and N - m > 0:   # у высоких нот период крошечный — без сшивки
        exc[N - m:] = np.linspace(exc[N - m], exc[0], m)
    n = int(dur * SR)
    blocks = (n + N - 1) // N

    def _ring(b0, period_damp):
        b = b0.copy()
        out = np.empty(blocks * N)
        for i in range(blocks):
            out[i * N:(i + 1) * N] = b
            b = period_damp * 0.5 * (b + np.roll(b, -1))
        return out[:n]

    out = _ring(exc, damp)
    if course and N < 600:
        # вторая струна пары: период +1 выборка (лёгкая расстройка)
        b2 = np.concatenate([exc[1:], exc[:1] * 0.9])
        out2 = _ring(b2, damp)
        out = 0.74 * out + 0.42 * out2
    # деревянный корпус: мягкий низкий резонанс поверх струны
    out = out + 0.22 * fft_lp(out, 380)
    return vel * fft_lp(out[:n], lp)


'''
s = s[:i0] + NEW_FN + s[i1:]

# 2) меню: мотив -> KS-балалайка (тёмный вариант, без двойного строя)
rep("""        for off, ni, dur, vel in MOTIF[k * 3: k * 3 + 3]:
            sig = pluck(midi2f(SCALE[ni]), dur, vel)""",
    """        for off, ni, dur, vel in MOTIF[k * 3: k * 3 + 3]:
            sig = ks_pluck(midi2f(SCALE[ni]), dur, vel, damp=0.9975, lp=4200,
                    pick=0.4, course=False)""")

# 3) весна И лето: одинаковый блок — замена ×2 (мини-тремоло на длинных)
rep("""        for off, ni, dur, vel in MELO[k2 * 3: k2 * 3 + 3]:
            sig = pluck(midi2f(SCALE[ni]), dur, vel)
            tt = t0 + off * BAR / 4.0 + float(rng.uniform(-0.015, 0.015))
            pan = float(rng.uniform(-0.35, 0.35))
            ev.append((tt, sig, pan))
            ev.append((tt + 0.011, sig * 0.4, -pan))""",
    """        for off, ni, dur, vel in MELO[k2 * 3: k2 * 3 + 3]:
            # v3.1.6: KS-балалайка + мини-тремоло на длинных нотах
            f_m = midi2f(SCALE[ni])
            tt0 = t0 + off * BAR / 4.0 + float(rng.uniform(-0.015, 0.015))
            pan = float(rng.uniform(-0.35, 0.35))
            n_str = 3 if dur >= 0.85 else 1
            for k16 in range(n_str):
                v2 = vel * (1.0 if k16 == 0 else 0.6)
                sig = ks_pluck(f_m, dur / float(n_str) * 1.25, v2,
                        damp=0.9955, lp=6500, pick=0.2)
                ev.append((tt0 + k16 * dur / float(n_str), sig, pan))
                ev.append((tt0 + k16 * dur / float(n_str) + 0.011,
                        sig * 0.4, -pan))""", count=2)

# 4) осень: замена (мини-тремоло на очень длинных)
rep("""        for off, ni, dur, vel in AUT_MELO[k3 * 2: k3 * 2 + 2]:
            sig = pluck(midi2f(SCALE[ni]), dur, vel)
            tt = t0 + off * BAR / 4.0 + float(rng.uniform(-0.015, 0.015))
            pan = float(rng.uniform(-0.3, 0.3))
            ev.append((tt, sig, pan))
            ev.append((tt + 0.011, sig * 0.4, -pan))""",
    """        for off, ni, dur, vel in AUT_MELO[k3 * 2: k3 * 2 + 2]:
            f_m = midi2f(SCALE[ni])
            tt0 = t0 + off * BAR / 4.0 + float(rng.uniform(-0.015, 0.015))
            pan = float(rng.uniform(-0.3, 0.3))
            n_str = 2 if dur >= 1.0 else 1
            for k17 in range(n_str):
                v2 = vel * (1.0 if k17 == 0 else 0.6)
                sig = ks_pluck(f_m, dur / float(n_str) * 1.3, v2,
                        damp=0.996, lp=5200, pick=0.4)
                ev.append((tt0 + k17 * dur / float(n_str), sig, pan))
                ev.append((tt0 + k17 * dur / float(n_str) + 0.011,
                        sig * 0.4, -pan))""")

io.open(P, "w", encoding="utf-8", newline="").write(s)
print("ok: ks_pluck = балалайка-прима; весна/лето/осень/меню на KS с мини-тремоло")
