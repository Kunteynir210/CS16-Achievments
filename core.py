"""SessionManager, EventProcessor, AchievementManager, Tracker."""
import logging, os, time
from apitypes import Achievement, Changes, SessionSummary, Stats, Status, WeaponStats
from logio import Event, LogParser, LogReader
from storage import DatabaseManager
from achievements import AchievementManager

class SessionManager:
    """Сессии открывает только внешний сигнал (будущий GameMonitor)."""
    def __init__(self, dbm):
        self.dbm = dbm

    def current(self):
        r = self.dbm.db.execute("SELECT id,started,source FROM sessions WHERE ended IS NULL").fetchone()
        return dict(id=r[0], started=r[1], source=r[2]) if r else None

    def start(self, source="manual", started=None):
        with self.dbm.transaction() as db:
            cur = self.current()
            # та же игра имеет то же время запуска процесса; другое: прошлую не закрыли
            if cur and source == cur["source"] == "game" and started and started != cur["started"]:
                self._close("game", 1)
                cur = None
            if cur and source == "game" and cur["source"] == "manual":
                db.execute("UPDATE sessions SET source='game',started=? WHERE id=?",
                           (started or cur["started"], cur["id"]))
            if not cur:
                db.execute("INSERT INTO sessions(started,source) VALUES(?,?)",
                           (started or time.time(), source))
        return self.current()

    def _close(self, source, interrupted):
        self.dbm.db.execute("UPDATE sessions SET ended=?,interrupted=? WHERE ended IS NULL "
                            "AND (? IS NULL OR source=?)", (time.time(), interrupted, source, source))

    def end(self, source=None, interrupted=False):
        self._close(source, int(interrupted))

    def finished(self, limit=50):
        rows = self.dbm.db.execute(
            """SELECT s.id,s.source,s.started,s.ended,s.interrupted,
               COUNT(CASE WHEN e.type='kill' THEN 1 END),
               COUNT(CASE WHEN e.type='death' THEN 1 END), COALESCE(SUM(e.hs),0)
               FROM sessions s LEFT JOIN events e ON e.session=s.id
               WHERE s.ended IS NOT NULL GROUP BY s.id ORDER BY s.id DESC LIMIT ?""", (limit,))
        return [dict(id=i, source=src, started=a, ended=None if x else b, interrupted=bool(x),
                     kills=k, deaths=d, headshots=h) for i, src, a, b, x, k, d, h in rows]

class EventProcessor:
    def __init__(self, dbm, nicks):
        self.dbm = dbm
        self.nicks = {n.strip().casefold() for n in nicks}

    def process(self, key, e, session):
        """Вызывать внутри транзакции. Возвращает записанное событие или None."""
        if e.source == "test" and self.dbm.profile != "test":
            raise ValueError("Тестовое событие нельзя писать в настоящую базу")
        mine = lambda n: bool(n) and n.casefold() in self.nicks
        if mine(e.victim):
            kind = "death"
        elif mine(e.killer) and e.kind in ("kill", "teamkill"):
            kind = e.kind
        else:
            return None
        hs = e.hs if kind == "kill" else 0
        row = (key, session, e.event_time, time.time(), kind, e.killer, e.victim,
               e.weapon, hs, e.source)
        if self.dbm.db.execute("INSERT OR IGNORE INTO events VALUES(?,?,?,?,?,?,?,?,?,?)",
                               row).rowcount:
            return dict(type=kind, killer=e.killer, victim=e.victim, weapon=e.weapon,
                        headshot=bool(hs), event_time=e.event_time, session=session)

class Tracker:
    """Публичный интерфейс. Создавать и использовать в одном потоке."""
    def __init__(self, db_path, nicks, profile="real",
                 encodings=("utf-8", "cp1251")):
        self.encodings = encodings
        self.dbm = DatabaseManager(db_path, profile)
        self.parser = LogParser()
        self.sessions = SessionManager(self.dbm)
        self.processor = EventProcessor(self.dbm, nicks)
        self.achievements_manager = AchievementManager(self.dbm)
        self.listeners, self.caught_up = [], set()
        self.log_status: dict[str, str] = {}
        self.at_end: dict[str, bool] = {}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        self.dbm.close()

    def subscribe(self, callback):
        self.listeners.append(callback)
        return lambda: self.listeners.remove(callback)

    def _notify(self, events, unlocked):
        if events or unlocked:
            for callback in list(self.listeners):
                try:
                    callback(dict(events=events, unlocked=unlocked))
                except Exception:
                    logging.exception("Ошибка подписчика")
        return dict(events=events, unlocked=unlocked)

    def _load(self, path, raw):
        for name in (path, raw):  # v2 хранила путь так, как его передали
            r = self.dbm.db.execute("SELECT pos,gen,tail,ino,chain FROM logstate WHERE path=?",
                                    (name,)).fetchone()
            if r:
                return tuple(r)

    def _save(self, path, state):
        self.dbm.db.execute("INSERT OR REPLACE INTO logstate VALUES(?,?,?,?,?,?)", (path, *state))

    def _drain(self, log_paths):
        """Дочитать записанное до смены сессии. Принимает путь или список путей."""
        if not log_paths:
            return
        if isinstance(log_paths, (str, os.PathLike)):
            log_paths = [log_paths]
        for log_path in log_paths:
            key = LogReader(log_path).path
            for _ in range(10000):  # предел на случай бесконечно растущего лога
                self.poll(log_path)
                if self.at_end[key]:
                    break

    def _unlock_now(self):
        with self.dbm.transaction():
            unlocked = self.achievements_manager.unlock()
        self._notify([], unlocked)

    def start_session(self, log_path=None):
        self._drain(log_path)
        session = self.sessions.start()
        self._unlock_now()
        return session

    def end_session(self, log_path=None):
        self._drain(log_path)
        self.sessions.end()
        self._unlock_now()

    def game_started(self, log_path=None, started_at=None):
        """Для будущего GameMonitor; started_at: время создания процесса."""
        self._drain(log_path)
        session = self.sessions.start("game", started_at)
        self._unlock_now()
        return session

    def game_stopped(self, log_path=None, interrupted=False):
        """interrupted=True: закрытие не наблюдалось, время конца неизвестно."""
        self._drain(log_path)
        self.sessions.end("game", interrupted)
        self._unlock_now()

    def finished_sessions(self, limit=50) -> list[SessionSummary]:
        return self.sessions.finished(limit)

    def clear_log(self, log_path) -> bool:
        """Очистить закрытый qconsole.log после полного чтения и фиксации событий."""
        reader = LogReader(log_path, self.encodings)
        path = reader.path
        if not os.path.basename(path).casefold().startswith("qconsole"):
            return False
        self._drain(path)
        # Вызывается монитором только после завершения процесса CS.
        try:
            with open(path, "r+b") as f:
                f.seek(0)
                f.truncate()
                f.flush()
                os.fsync(f.fileno())
                ino = os.fstat(f.fileno()).st_ino
        except (FileNotFoundError, PermissionError, OSError):
            self.log_status[path] = "cleanup_pending"
            return False
        with self.dbm.transaction():
            old = self._load(path, str(log_path))
            gen = (old[1] if old else 0) + 1
            self._save(path, (0, gen, b"", ino, b""))
        self.caught_up.add(path)
        self.at_end[path] = True
        self.log_status[path] = "ok"
        return True

    def poll(self, log_path) -> Changes:
        reader = LogReader(log_path, self.encodings)
        path, events, unlocked, lines = reader.path, [], [], []
        with self.dbm.transaction():
            state = self._load(path, str(log_path))
            new_state, status = None, "ok"
            reader.at_end = True
            try:
                if state is None:
                    new_state = reader.end_state()  # первый запуск: историю пропускаем
                else:
                    lines, new_state = reader.read(state)
            except FileNotFoundError:
                status = "waiting"
                if state is None:  # лог появится позже: читать с начала
                    new_state = (0, 0, b"", None, b"")
            except PermissionError:  # файл занят: повторим в следующий раз
                self.log_status[path] = "locked"
                self.at_end[path] = True
                return dict(events=[], unlocked=[])
            # накопленное без трекера не приписываем текущей сессии
            first = path not in self.caught_up
            current = None if first else self.sessions.current()
            flag = f"tk:{path}"
            warned = bool(self.dbm.db.execute("SELECT 1 FROM meta WHERE k=?", (flag,)).fetchone())
            for key, line in lines:
                if not line.strip():
                    continue
                e = self.parser.parse(line)
                if e and warned and e.kind == "kill" and e.killer.casefold() in self.processor.nicks:
                    e.kind = "teamkill"
                warned = line.startswith("Teammate kills: ")
                if e:
                    if done := self.processor.process(key, e, current and current["id"]):
                        events.append(done)
            if lines:
                self.dbm.db.execute("DELETE FROM meta WHERE k=?", (flag,))
                if warned:
                    self.dbm.db.execute("INSERT INTO meta VALUES(?,'1')", (flag,))
            if events or first:
                unlocked = self.achievements_manager.unlock()
            if new_state is not None:
                self._save(path, new_state)
        # после первого запуска или пустого чтения всё накопленное разобрано
        self.log_status[path] = status
        self.at_end[path] = reader.at_end
        if reader.at_end:  # пустое чтение не требуется: лог может писаться непрерывно
            self.caught_up.add(path)
        return self._notify(events, unlocked)

    def add_event(self, key, event):
        """Для тестов и будущих источников с настоящим временем событий."""
        current = self.sessions.current()
        with self.dbm.transaction():
            done = self.processor.process(key, event, current and current["id"])
            unlocked = self.achievements_manager.unlock()
        return self._notify([done] if done else [], unlocked)

    def stats(self) -> Stats:
        s, _ = self.achievements_manager.metrics()
        return {k: s[k] for k in ("kills", "deaths", "teamkills", "hs", "streak",
                                  "current_streak", "sessions")}

    def weapons(self) -> dict[str, WeaponStats]:
        return self.achievements_manager.metrics()[1]

    def achievements(self) -> list[Achievement]:
        return self.achievements_manager.list()

    def status(self) -> Status:
        return Status(logs=dict(self.log_status), session=self.sessions.current())

    def session_info(self):
        return self.sessions.current()

    def recent_events(self, limit=20):
        cur = self.dbm.db.execute("SELECT type,killer,victim,weapon,hs,event_time,seen_at,session "
                                  "FROM events ORDER BY rowid DESC LIMIT ?", (limit,))
        names = [d[0] for d in cur.description]
        return [dict(zip(names, r)) for r in cur]

    def backup(self, dest):
        self.dbm.backup(dest)

    def restore(self, src):
        self.dbm.restore(src)
        self.caught_up.clear()
