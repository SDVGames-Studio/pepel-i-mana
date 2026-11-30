# -*- coding: utf-8 -*-
"""v3.1.9 часть 2: добить остатки старого синтеза.
A) pad_voice (синт. подшка из сумм синусов, меню/весна/лето/осень) ->
   натуральный «струнный хор»: 3 KS-струны внахлёст с медленной атакой.
B) амбиенты: все 5 лупов были от старого генератора «денди» 14.11
   (amb_raid = hit_low 55/75Гц + wood_click 900Гц — буквально «бум уб пш пш»).
   Пересобраны из натуральных шумовых текстур; amb_raid — натуральная
   мембрана thump2 + трещотка, без синт-ударов.
   amb_raid больше не нужен (боевой трек несёт свои барабаны) — но файл
   оставлен в натуральном виде для совместимости с тестом.
Запуск: python -I tools/patch_music_legacy_out2.py
"""
import io
import os

GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(GAME, "tools", "make_music_v3.py")
s = io.open(P, encoding="utf-8", newline="").read()

i0 = s.index("def pad_voice(")
i1 = s.index("def ", i0 + 4)
NEW_PAD = '''def pad_voice(f, dur, vel=1.0):
    """Струнный хор (натуральный аналог старой синт. подушки): три
    KS-струны внахлёст, расстроенные на центы, мягкая атака — «гнездо»
    звука, а не сумма синусов. Дыхание — медленной волной."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for det, a in ((-7.0, 0.7), (0.0, 1.0), (6.0, 0.7)):
        out += a * ks_pluck(f * 2 ** (det / 1200.0), dur, 1.0,
                damp=0.9991, lp=2600, pick=0.45, course=False)[:n]
    out /= 2.4
    out *= 0.86 + 0.14 * np.sin(2 * np.pi * 0.09 * t + f * 0.01)
    return vel * fft_lp(out * env_ar(n, min(1.6, dur * 0.3), min(2.0, dur * 0.36)), 3200)


'''
s = s[:i0] + NEW_PAD + s[i1:]
io.open(P, "w", encoding="utf-8", newline="").write(s)
print("ok: pad_voice -> струнный хор (KS)")
