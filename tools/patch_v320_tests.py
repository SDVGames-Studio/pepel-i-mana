# -*- coding: utf-8 -*-
"""v3.2.0 тесты: амбиентов в игре быть не должно (заказчик 30.11: «убери всё
старое, оставь только то, что мы генерировали недавно»). test_sfx теперь
ОХРАНЯЕТ отсутствие амбиентов, а не их наличие. Запуск:
python -I tools/patch_v320_tests.py
"""
import io
import os

GAME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(GAME, "tests", "test_sfx.gd")
s = io.open(P, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"


def rep(old, new):
    global s
    o, n = old.replace("\n", nl), new.replace("\n", nl)
    assert s.count(o) == 1, "count=%d: %r" % (s.count(o), old[:60])
    s = s.replace(o, n)


rep('''	# 2) амбиент и музыкальные стемы
	for want in ["amb_day", "amb_night", "amb_dungeon", "amb_raid", "amb_storm"]:
		_check(_wav_ok("res://assets/audio/amb/%s.wav" % want),
				"амбиент на месте: %s" % want)
''',
    '''	# 2) амбиенты УБРАНЫ (v3.2.0, приказ заказчика: в игре только недавно
	#    сгенерированные треки и звуки действий — без шумовых кроватей и птиц)
	for want in ["amb_day", "amb_night", "amb_dungeon", "amb_raid", "amb_storm"]:
		_check(not _wav_ok("res://assets/audio/amb/%s.wav" % want),
				"v3.2.0: амбиент убран из игры: %s" % want)
	_check(not (cfg.get("ambience", {}) as Dictionary).has("day"),
			"v3.2.0: секция ambience пуста в манифесте")
''')

rep('''	_check(_wav_ok("res://assets/audio/amb/amb_raid.wav"),
			"амбиент тревоги на месте (слои сняты — барабаны в mus_battle_v3)")
''', "")

# убрать задвоенный mus_battle_v3 в списке стемов (был дважды)
rep('''			"mus_city_autumn_v3", "mus_city_winter_v3", "mus_battle_v3"]:
		_check(_wav_ok("res://assets/audio/music/%s.wav" % mus),
				"музыкальный стем на месте: %s" % mus)''',
    '''			"mus_city_autumn_v3", "mus_city_winter_v3"]:
		_check(_wav_ok("res://assets/audio/music/%s.wav" % mus),
				"музыкальный стем на месте: %s" % mus)''')

io.open(P, "w", encoding="utf-8", newline="").write(s)
print("ok: test_sfx — амбиенты должны отсутствовать")
