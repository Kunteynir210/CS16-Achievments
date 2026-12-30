# Архитектура
GUI → `TrackerService` (свой поток) → `GameMonitor` → `Tracker` → компоненты.

| Файл | Ответственность |
|---|---|
| logio.py | LogReader (позиция, кодировки, замена файла), LogParser |
| storage.py | DatabaseManager: WAL, транзакции, миграции, копии, проверка целостности |
| core.py | SessionManager, EventProcessor, AchievementManager, Tracker |
| monitor.py | GameMonitor: hl.exe через psutil |
| service.py | поток, очередь изменений, вызовы через Future |
| apitypes.py | типы данных API |
| main.py | CLI |

Правила: GUI не обращается к SQLite; события и позиция чтения пишутся одной транзакцией;
ядро не импортирует GUI. Повреждённая база вызывает `CorruptDatabaseError` и не изменяется:
восстановление из копии выбирает пользователь (сначала переименовать повреждённый файл).
