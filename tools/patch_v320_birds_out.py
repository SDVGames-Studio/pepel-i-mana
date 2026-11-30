# -*- coding: utf-8 -*-
"""v3.2.0 шаг 6 (дочистка после упавшего регекса): птицы (chirp) удалены из
весны/лета/осени — построчно, снизу вверх, с проверкой содержимого каждой
строки. Определение def chirp() остаётся (мёртвый код, не вызывается).
Запуск: python -I tools/patch_v320_birds_out.py
"""
import io
import os

P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "tools", "make_music_v3.py")
s = io.open(P, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
lines = s.split(nl)

# строки, содержащие вызов chirp (не def)
idx = [i for i, ln in enumerate(lines) if "chirp(" in ln and not ln.lstrip().startswith("def ")]
assert len(idx) == 3, "вызовов chirp: %d (ждём 3)" % len(idx)


def expect(i, needle):
    assert needle in lines[i], "строка %d: ждали %r, там %r" % (i + 1, needle, lines[i])


removed = 0
for i in sorted(idx, reverse=True):
    first, last = i, i
    # продолжение ev.append на следующей строке (весна)
    if lines[i].rstrip().endswith(","):
        last = i + 1
        expect(last, "rng.uniform(")
    # три строки выше: f0 / tt / if — проверяем каждую
    expect(i - 1, "f0 = rng.uniform(")
    expect(i - 2, "tt = t0 + rng.uniform(")
    expect(i - 3, "if (cycle * len(PROG) + i) %")
    del lines[i - 3: last + 1]
    removed += last - (i - 3) + 1

out = nl.join(lines)
body = out.split("def render(", 1)[1]
assert "chirp(" not in body, "chirp остался в треках"
io.open(P, "w", encoding="utf-8", newline="").write(out)
print("ok: удалено строк птиц: %d; вызовов chirp в треках: 0" % removed)
