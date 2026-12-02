# -*- coding: utf-8 -*-
"""v3.3.0-превью шаг 2: внести вычисленный баланс (tools/balance_seasons.py)
в композитор сезонов. Каждая vel-константа в теле треков заменяется на
значение из таблицы VEL[сезон][партия] * (динамика). Запуск:
python -I tools/patch_seasons_balance.py
"""
import io
import os
import re

P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "tools", "make_seasons_pagan.py")
s = io.open(P, encoding="utf-8", newline="").read()

VEL_BLOCK = '''
# -----------------------------------------------------------------------------
#  БАЛАНС партий (дБ-цели из tools/balance_seasons.py). Отдача инструментов
#  при vel=1 отличается в ~10 раз — vel «по смыслу» топила микс (контрабас
#  был громче хора на 15 дБ). Здесь vel = базовая * динамика (0.5..1.0).
# -----------------------------------------------------------------------------
VEL = {
    "spring": {"gudok": 1.9731, "gusli": 1.181, "frame": 0.6207, "voice": 1.0,
               "zhaleika": 0.6147},
    "summer": {"tribal": 1.0, "slap": 0.5921, "gudok_b": 0.2457, "khomus": 1.7182,
               "zhaleika": 0.4601, "choir": 0.4609, "shout": 0.7855, "cb": 0.1147},
    "autumn": {"cello": 1.0, "guitar": 1.6889, "cb": 0.1854, "bell": 0.8395,
               "kalyuka": 0.7823},
    "winter": {"choir": 1.0, "cb": 0.1226, "drum": 0.7789, "horn": 0.3008,
               "bell": 0.8441},
}

'''

anchor = "def place(buf, t, sig, pan=0.0):"
assert s.count(anchor) == 1
s = s.replace(anchor, VEL_BLOCK.lstrip("\n") + anchor)


def rep(old, new, count=1):
    global s
    assert s.count(old) == count, "count=%d (ждём %d): %r" % (s.count(old), count, old[:70])
    s = s.replace(old, new)


# --------------------------- ВЕСНА ---------------------------
rep("        ev.append((t0, gudok(midi2f(bass), BAR * 1.05, 0.42), 0.0))",
    "        ev.append((t0, gudok(midi2f(bass), BAR * 1.05, VEL[\"spring\"][\"gudok\"]), 0.0))")
rep("        ev.append((t0 + 0.03, gudok(midi2f(bass + 7), BAR * 1.0, 0.22), -0.25))",
    "        ev.append((t0 + 0.03, gudok(midi2f(bass + 7), BAR * 1.0, VEL[\"spring\"][\"gudok\"] * 0.5), -0.25))")
rep("                           ks_pluck(midi2f(seqn[k]), 2.0, 0.13 + 0.05 * phase,",
    "                           ks_pluck(midi2f(seqn[k]), 2.0, VEL[\"spring\"][\"gusli\"] * (0.6 + 0.4 * phase),")
rep("            ev.append((t0, frame_drum(0.18 + 0.22 * phase), 0.0))",
    "            ev.append((t0, frame_drum(VEL[\"spring\"][\"frame\"] * (0.5 + 0.5 * phase)), 0.0))")
rep("                ev.append((t0 + 0.28, frame_drum(0.10 + 0.12 * phase), 0.0))",
    "                ev.append((t0 + 0.28, frame_drum(VEL[\"spring\"][\"frame\"] * 0.45), 0.0))")
rep("                ev.append((t0 + BAR / 2.0, frame_drum(0.14 + 0.14 * phase), 0.0))",
    "                ev.append((t0 + BAR / 2.0, frame_drum(VEL[\"spring\"][\"frame\"] * 0.6), 0.0))")
rep("                               choir(midi2f(m), ln * BAR / 4.0 * 1.05, 0.26 + 0.06 * phase, low=False),",
    "                               choir(midi2f(m), ln * BAR / 4.0 * 1.05, VEL[\"spring\"][\"voice\"] * (0.8 + 0.2 * phase), low=False),")
rep("                           zhaleika(midi2f(m), ln * BAR / 4.0 * 0.95, 0.16 + 0.05 * phase),",
    "                           zhaleika(midi2f(m), ln * BAR / 4.0 * 0.95, VEL[\"spring\"][\"zhaleika\"] * (0.8 + 0.2 * phase)),")

# --------------------------- ЛЕТО ---------------------------
rep("        ev.append((t0, tribal_drum(0.55 + 0.25 * intense, pitch=92), 0.0))",
    "        ev.append((t0, tribal_drum(VEL[\"summer\"][\"tribal\"] * (0.8 + 0.2 * intense), pitch=92), 0.0))")
rep("        ev.append((t0 + BAR / 4.0, tribal_drum(0.34 + 0.22 * intense, pitch=88), 0.12))",
    "        ev.append((t0 + BAR / 4.0, tribal_drum(VEL[\"summer\"][\"tribal\"] * 0.6, pitch=88), 0.12))")
rep("        ev.append((t0 + BAR / 2.0, tribal_drum(0.5 + 0.25 * intense, pitch=86), -0.1))",
    "        ev.append((t0 + BAR / 2.0, tribal_drum(VEL[\"summer\"][\"tribal\"] * (0.8 + 0.2 * intense), pitch=86), -0.1))")
rep("        ev.append((t0 + 3 * BAR / 4.0, tribal_drum(0.36 + 0.22 * intense, pitch=90), 0.12))",
    "        ev.append((t0 + 3 * BAR / 4.0, tribal_drum(VEL[\"summer\"][\"tribal\"] * 0.65, pitch=90), 0.12))")
rep("                ev.append((t0 + (k + 0.5) * BAR / 4.0, tribal_slap(0.10 + 0.16 * intense),",
    "                ev.append((t0 + (k + 0.5) * BAR / 4.0, tribal_slap(VEL[\"summer\"][\"slap\"] * (0.5 + 0.5 * intense)),")
rep("                ev.append((t0 + (k + 0.25) * BAR / 4.0, tribal_slap(0.14), 0.3 if k % 2 else -0.3))",
    "                ev.append((t0 + (k + 0.25) * BAR / 4.0, tribal_slap(VEL[\"summer\"][\"slap\"] * 0.7), 0.3 if k % 2 else -0.3))")
rep("                       gudok_bowed(midi2f(BASSLINE[k] - 12), BAR / 8.0 * 1.2, 0.30 + 0.12 * intense),",
    "                       gudok_bowed(midi2f(BASSLINE[k] - 12), BAR / 8.0 * 1.2, VEL[\"summer\"][\"gudok_b\"] * (0.8 + 0.2 * intense)),")
rep("            ev.append((t0, khomus(midi2f(33), BAR * 0.98, 0.20 + 0.10 * intense, pulse=8.5), 0.25))",
    "            ev.append((t0, khomus(midi2f(33), BAR * 0.98, VEL[\"summer\"][\"khomus\"] * (0.8 + 0.2 * intense), pulse=8.5), 0.25))")
rep("                           zhaleika(midi2f(RIFF[k] + octv), BAR / 8.0 * 0.9, 0.14 + 0.10 * intense),",
    "                           zhaleika(midi2f(RIFF[k] + octv), BAR / 8.0 * 0.9, VEL[\"summer\"][\"zhaleika\"] * (0.7 + 0.3 * intense)),")
rep("            ev.append((t0, choir(midi2f(45), BAR * 0.95, 0.22 + 0.10 * intense, low=True), 0.0))",
    "            ev.append((t0, choir(midi2f(45), BAR * 0.95, VEL[\"summer\"][\"choir\"] * (0.8 + 0.2 * intense), low=True), 0.0))")
rep("            ev.append((t0 + 0.02, choir(midi2f(52), BAR * 0.95, 0.16 + 0.08 * intense, low=True), 0.2))",
    "            ev.append((t0 + 0.02, choir(midi2f(52), BAR * 0.95, VEL[\"summer\"][\"choir\"] * 0.7, low=True), 0.2))")
rep("            ev.append((t0 + BAR / 2.0, shout(0.18 + 0.14 * intense), -0.2))",
    "            ev.append((t0 + BAR / 2.0, shout(VEL[\"summer\"][\"shout\"] * (0.7 + 0.3 * intense)), -0.2))")
rep("                ev.append((t0 + 3 * BAR / 4.0, shout(0.14 + 0.12 * intense), 0.25))",
    "                ev.append((t0 + 3 * BAR / 4.0, shout(VEL[\"summer\"][\"shout\"] * 0.8), 0.25))")
rep("        ev.append((t0, contrabass(midi2f(33), BAR * 1.0, 0.4 + 0.15 * intense), 0.0))",
    "        ev.append((t0, contrabass(midi2f(33), BAR * 1.0, VEL[\"summer\"][\"cb\"]), 0.0))")

# --------------------------- ОСЕНЬ ---------------------------
rep("            ev.append((t0 + off * BAR / 4.0, cello(midi2f(m), ln * BAR / 4.0 * 1.04, 0.34), 0.05))",
    "            ev.append((t0 + off * BAR / 4.0, cello(midi2f(m), ln * BAR / 4.0 * 1.04, VEL[\"autumn\"][\"cello\"]), 0.05))")
rep("                       ks_pluck(midi2f(tones[k]), 2.4, 0.12, damp=0.9985, lp=2600, pick=0.45,",
    "                       ks_pluck(midi2f(tones[k]), 2.4, VEL[\"autumn\"][\"guitar\"], damp=0.9985, lp=2600, pick=0.45,")
rep("            ev.append((t0, contrabass(midi2f(bass - 12), BAR * 1.9, 0.36), 0.0))",
    "            ev.append((t0, contrabass(midi2f(bass - 12), BAR * 1.9, VEL[\"autumn\"][\"cb\"]), 0.0))")
rep("            ev.append((t0, bell2(midi2f(47), 6.0, 0.20), -0.2))",
    "            ev.append((t0, bell2(midi2f(47), 6.0, VEL[\"autumn\"][\"bell\"]), -0.2))")
rep("        ev.append((b * BAR + BAR * 0.5, kalyuka(midi2f(m), ln * 1.0, 0.16), 0.3))",
    "        ev.append((b * BAR + BAR * 0.5, kalyuka(midi2f(m), ln * 1.0, VEL[\"autumn\"][\"kalyuka\"]), 0.3))")

# --------------------------- ЗИМА ---------------------------
rep("            ev.append((t0 + 0.05 * j, choir(midi2f(m), BAR * 1.02, 0.24, low=True),",
    "            ev.append((t0 + 0.05 * j, choir(midi2f(m), BAR * 1.02, VEL[\"winter\"][\"choir\"], low=True),")
rep("        ev.append((t0, contrabass(midi2f(bass - 12), BAR * 1.08, 0.5), 0.0))",
    "        ev.append((t0, contrabass(midi2f(bass - 12), BAR * 1.08, VEL[\"winter\"][\"cb\"]), 0.0))")
rep("        ev.append((t0, tribal_drum(0.5, pitch=62, dur=0.55), 0.0))",
    "        ev.append((t0, tribal_drum(VEL[\"winter\"][\"drum\"], pitch=62, dur=0.55), 0.0))")
rep("        ev.append((t0 + BAR / 2.0, tribal_drum(0.36, pitch=58, dur=0.55), 0.0))",
    "        ev.append((t0 + BAR / 2.0, tribal_drum(VEL[\"winter\"][\"drum\"] * 0.72, pitch=58, dur=0.55), 0.0))")
rep("            ev.append((t0 + BAR * 0.75, tribal_drum(0.34, pitch=55, dur=0.5), 0.0))",
    "            ev.append((t0 + BAR * 0.75, tribal_drum(VEL[\"winter\"][\"drum\"] * 0.68, pitch=55, dur=0.5), 0.0))")
rep("                ev.append((t0 + off * BAR / 4.0, horn(midi2f(m), ln * BAR / 4.0 * 1.02, 0.26), 0.2))",
    "                ev.append((t0 + off * BAR / 4.0, horn(midi2f(m), ln * BAR / 4.0 * 1.02, VEL[\"winter\"][\"horn\"]), 0.2))")
rep("            ev.append((t0, bell2(midi2f(40), 8.0, 0.26), -0.15))",
    "            ev.append((t0, bell2(midi2f(40), 8.0, VEL[\"winter\"][\"bell\"]), -0.15))")

io.open(P, "w", encoding="utf-8", newline="").write(s)
left = len(re.findall(r"(?:gudok|ks_pluck|frame_drum|choir|zhaleika|tribal_drum|tribal_slap|gudok_bowed|"
                      r"khomus|shout|contrabass|cello|bell2|kalyuka|horn)\([^\n]*?, 0\.\d", s))
print("ok: баланс внесён; партий со старой vel-константой осталось:", left)
