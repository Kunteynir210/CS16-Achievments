# Публичный API (`core.Tracker`)
`Tracker(db_path, nicks, profile="real", encodings=("utf-8","cp1251"))`, поддерживает `with`.
Все вызовы, включая создание, делать из одного потока.

| Вызов | Результат |
|---|---|
| `poll(log)` | `{events:[…], unlocked:[{code,name}]}`; за раз читает до 1 МБ |
| `subscribe(fn)` | fn получает тот же dict после записи в базу; возвращает функцию отписки |
| `stats()` | kills, deaths, teamkills, hs, streak, current_streak, sessions (все строки таблицы sessions, включая пустые, открытые и прерванные) |
| `weapons()` | `{оружие: {kills, headshots, sessions}}` |
| `achievements()` | code, name, target, progress, available, unlocked, unlocked_at, legacy |
| `recent_events(n)` | type, killer, victim, weapon, hs, event_time (None для лога), seen_at, session |
| `session_info()` | `{id, started, source}` или None |
| `finished_sessions(n)` | id, source, started, ended, interrupted, kills, deaths, headshots |
| `start_session(log)`, `end_session(log)` | ручное управление |
| `game_started(log, started_at)`, `game_stopped(log, interrupted)` | вход для будущего GameMonitor |
| `add_event(key, Event)` | источники со своим временем; тестовые только в профиле test |
| `backup(path)`, `restore(path)`, `close()` | копии и закрытие |

Открытая вручную сессия при `game_started` становится игровой и закрывается `game_stopped`.
Отсутствующий или занятый лог не ошибка: `poll` вернёт пустой результат.

GameMonitor: при появлении hl.exe вызвать `game_started` с временем создания процесса,
при закрытии `game_stopped`. Если при старте трекера игры нет, вызвать
`game_stopped(interrupted=True)`: незакрытая сессия получит `ended=None`.

## Для GUI: `service.TrackerService(db_path, nicks, log_path=None)`
    service = TrackerService("stats.db", ["Ник"])
    future = service.call(lambda t: t.stats())   # не блокирует GUI
    changes = service.changes.get_nowait()       # в таймере; queue.Empty, если пусто
    service.game_state, service.error            # waiting / running / unknown
    service.close()                              # закрывает поток и SQLite

`t.status()` возвращает `{logs: {путь: ok|waiting|locked}, session}`. Типы: apitypes.py.
Смена ников: закрыть сервис и создать новый. `future.result()` в потоке GUI блокирует:
используйте `add_done_callback` и передавайте результат в GUI сигналом.
Без `log_path` монитор читает qconsole.log и console.log в `cstrike` и в корне игры.
