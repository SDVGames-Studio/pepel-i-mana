# Банки записей настоящих инструментов

Студия играет настоящими записями, если банк лежит в `G:\Users\<пользователь>\MusicTools\sf2\`
(запасной путь — `MusicTools\sf2` в домашней папке). Без банка инструмент синтезируется.
Банки в репозиторий не входят — их нужно скачать один раз (по 0,4–18 МБ).

| Инструмент | Файл | Откуда | Лицензия | Автор | SHA-256 |
|---|---|---|---|---|---|
| Балалайка | `Balalaika.sf2` | https://musical-artifacts.com/artifacts/3728 | CC BY 3.0 (нужно указание автора) | Levi Diniz — «Balalaika soundfont» | `3dfc426979ed5fcf80e4d235ee620157a4363842ed3a13ccc86dbbcd5676b236` |
| Гусли | `Gusli.sf2` | https://musical-artifacts.com/artifacts/3314 | CC BY 3.0 (нужно указание автора) | Lime — «Perepyolochka Gusli soundfont»; исходные записи — Ilian Ladov, Pianobook «Gusli Perepyolochka» | `66e8a3d20333c5fbed6d9f6ae69ed49e675ad10d5fbf8426454a4c1f3aec7a80` |
| Гармонь | `Accordion.sf2` | https://musical-artifacts.com/artifacts/9671 | Общественное достояние (public domain) | Simone Piervergili — «Castelfidardo Accordion 2» | `39c5e7a511f2e681ec037344fc185861af6ee9916be94c627aca6d36c3f6346e` |

Сайт отдаёт файлы только через браузер (защита от ботов): открыть страницу, нажать
«Download», проверить сумму командой `certutil -hashfile <файл> SHA256` и положить в папку.

**Указание авторов (требование CC BY 3.0).** Если треки студии попадают в распространяемую
игру, укажите в титрах или в файле лицензий игры:
«Balalaika soundfont» by Levi Diniz, «Perepyolochka Gusli soundfont» by Lime —
Licensed under Creative Commons Attribution 3.0 Unported (https://creativecommons.org/licenses/by/3.0/).
«Castelfidardo Accordion 2» by Simone Piervergili — public domain.

Как играть банками: `sf2bank.py` читает SoundFont 2, `sf2play.py` — упрощённый проигрыватель
(диапазоны клавиш и силы, корневая нота, передискретизация, лупы, огибающая, панорама;
без модуляторов и фильтров). Гусли записаны штрихами без разбивки по клавишам, поэтому для
них правило: длинная нота — штрих по шести струнам, ниже 60 — по трём, короткая или тихая —
глухой удар ладонью.
