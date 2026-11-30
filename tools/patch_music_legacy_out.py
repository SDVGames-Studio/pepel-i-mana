# -*- coding: utf-8 -*-
"""v3.1.9 «старые звуки убраны из музыки» (заказчик: «ты не убрал звуки
старые. в начале меню есть бум уб пш пш»).

Диагноз (по коду + анализу спектра): на KS-балалайку был переведён только
МЕЛОДИЧЕСКИЙ голос, а под ним в меню/весне/лете/осене продолжали играть
три СТАРЫХ аддитивных инструмента генератора «денди»:
  drone()   -> «бум уб»  (синт. гул: сумма синусов низких)
  thump()   -> «пш пш»   (синт. удар: синус с падением питча)
  pluck()   -> перебор arp_bar + «колокол» меню (сумма синусов)

Фикс — НАТУРАЛЬНЫЕ аналоги той же роли (не KS-струна: у баса и барабана
свои физики), чтобы роль в аранжировке сохранилась:
  drone  -> gudok():   волынка-гудок — KS низкая струна + деревянный корпус
  thump  -> thump2():  мембрана (уже есть: тело+обода+щелчок кожи)
  pluck  -> ks_pluck:  балалайка-прима (course=False для перебора — чище)
Плюс: bell2 колокола меню остаётся (натуральный).
Громкости выровнены под прежние роли.
Запуск: python -I tools/patch_music_legacy_out.py
"""
import io
import os

P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "tools", "make_music_v3.py")
s = io.open(P, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"


def rep(old, new, count=1):
    global s
    o, n = old.replace("\n", nl), new.replace("\n", nl)
    assert s.count(o) == count, "count=%d (ждём %d): %r" % (s.count(o), count, old[:70])
    s = s.replace(o, n)


# 0) натуральный гудок (волынка) — вместо синт. drone()
GUDOK = '''def gudok(f, dur, vel=0.8):
    """Гудок (низкая волынка/гудок гуслей) — натуральный аналог старого
    синтетического drone(): Karplus-Strong по низкой струне с очень медленным
    спадом + деревянный корпус + лёгкое дыхание. Без «бум уб» — это тон, а не
    удар."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = ks_pluck(f, dur, 1.0, damp=0.9994, lp=1500, pick=0.42, course=True)
    # дыхание: медленная волна громкости (как меха)
    out *= 0.82 + 0.18 * np.sin(2 * np.pi * 0.11 * t + f * 0.01)
    # мягкая атака — гудок не «стартует», а НАСТУПАЕТ
    out *= env_ar(n, min(0.9, dur * 0.22), min(1.4, dur * 0.3))
    return vel * fft_lp(out, 900)


'''
rep("def pad_voice(", GUDOK + "def pad_voice(")

# 1) arp_bar: перебор -> KS-балалайка (без двойного строя — перебор чище).
#    Точный текст: 8 пробелов (тело функции), а не 12.
rep("        events.append((t0 + k * BAR / 8.0 + float(rng.uniform(-0.012, 0.012)),\n"
    "                       pluck(midi2f(m), 2.2, vel * float(rng.uniform(0.85, 1.15))),",
    "        events.append((t0 + k * BAR / 8.0 + float(rng.uniform(-0.012, 0.012)),\n"
    "                       ks_pluck(midi2f(m), 2.2, vel * float(rng.uniform(0.85, 1.15)),\n"
    "                                damp=0.998, lp=5200, pick=0.3, course=False),")

# 2) меню: колокол + гудок
rep("            ev.append((t0, pluck(midi2f(SCALE[4]) * 0.5, 3.5, 0.16), -0.15))",
    "            ev.append((t0, bell2(midi2f(SCALE[4]) * 0.5, 3.5, 0.2), -0.15))")
rep("        ev.append((t0, drone(midi2f(bass_m), BAR * 1.05, 0.55 if i % 4 == 3 else 0.5), 0.0))",
    "        ev.append((t0, gudok(midi2f(bass_m), BAR * 1.05, 0.5 if i % 4 == 3 else 0.46), 0.0))")

# 3) весна/лето/осень: drone -> gudok (строка дрон-«1.04» трижды —
#    весна, лето, осень: одинаковый текст, заменяем все три)
rep("ev.append((t0, drone(midi2f(bass_m), BAR * 1.04, 0.42 if i % 4 == 3 else 0.5), 0.0))",
    "ev.append((t0, gudok(midi2f(bass_m), BAR * 1.04, 0.4 if i % 4 == 3 else 0.46), 0.0))",
    count=3)

# 4) thump -> thump2 (натуральная мембрана), фактические 5 мест:
#    весна 0.42/0.2, лето 0.3/0.16, осень 0.2
rep("ev.append((t0, thump(0.42), -0.1))", "ev.append((t0, thump2(0.3), -0.1))")
rep("ev.append((t0 + 2 * BAR / 4.0, thump(0.2), 0.1))",
    "ev.append((t0 + 2 * BAR / 4.0, thump2(0.15), 0.1))")
rep("ev.append((t0, thump(0.3), -0.1))", "ev.append((t0, thump2(0.22), -0.1))")
rep("ev.append((t0 + 2 * BAR / 4.0, thump(0.16), 0.1))",
    "ev.append((t0 + 2 * BAR / 4.0, thump2(0.12), 0.1))")
rep("ev.append((t0, thump(0.2), -0.1))", "ev.append((t0, thump2(0.15), -0.1))")

io.open(P, "w", encoding="utf-8", newline="").write(s)
print("ok: старые drone/thump/pluck выведены из музыки")
