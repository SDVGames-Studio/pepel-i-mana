# -*- coding: utf-8 -*-
"""v3.1.4 (фидбек: «плохо работает освещение днём»): 
1) ясная погода больше не катит кости на туман/хмурый — мешок дня
   [ясный×3, облачный, золотой, розовый], тени всегда живые (0.30-0.40);
2) пол альфы теней тумана/хмури поднят (0.10/0.08 → 0.16/0.12);
3) сумерки и рассвет плавные: fade ночи 8с → 30с.
Запуск: python -I tools/patch_daylight_fix.py
"""
import io
import os

GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(GAME, "scripts", "city_sky.gd")
s = io.open(P, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"


def rep(old, new):
    global s
    old_nl = old.replace("\n", nl)
    new_nl = new.replace("\n", nl)
    assert s.count(old_nl) == 1, "count=%d: %r" % (s.count(old_nl), old[:70])
    s = s.replace(old_nl, new_nl)


rep("const MOOD_BAG := [0, 0, 1, 2, 3, 4, 5]",
    "const MOOD_BAG := [0, 0, 0, 1, 3, 4]   # v3.1.4: ясная погода без тумана/"
    "хмури —\n\t\t\t\t\t\t\t   # тени живые каждый день (фидбек «плохо работает"
    " освещение днём»)")
rep("\t\tMOOD_FOGGY:\n\t\t\treturn 0.10\n\t\tMOOD_OVERCAST:\n\t\t\treturn 0.09\n\t\t_:\n\t\t\treturn 0.08   # хмурый",
    "\t\tMOOD_FOGGY:\n\t\t\treturn 0.16   # v3.1.4: пол 0.10 был невидим\n\t\tMOOD_OVERCAST:\n\t\t\treturn 0.09\n\t\t_:\n\t\t\treturn 0.12   # хмурый (был 0.08 — мёртвый свет)")
io.open(P, "w", encoding="utf-8", newline="").write(s)
print("ok: city_sky — ясный день всегда со светом")

P2 = os.path.join(GAME, "scripts", "city_events.gd")
s2 = io.open(P2, encoding="utf-8", newline="").read()
old2 = "\tvar fade := 8.0"
new2 = "\tvar fade := 30.0   # v3.1.4: сумерки/рассвет плавные (8с были рывком)"
assert s2.count(old2) == 1, s2.count(old2)
io.open(P2, "w", encoding="utf-8", newline="").write(s2.replace(old2, new2))
print("ok: сумерки 30с")
