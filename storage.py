"""DatabaseManager: схема, миграции, транзакции, копии."""
import os, sqlite3, time
from contextlib import contextmanager

VERSION = 3
SCHEMA = [
 """CREATE TABLE IF NOT EXISTS events(key TEXT PRIMARY KEY, session INTEGER, event_time REAL,
    seen_at REAL, type TEXT, killer TEXT, victim TEXT, weapon TEXT, hs INTEGER, source TEXT)""",
 "CREATE TABLE IF NOT EXISTS unlocked(code TEXT PRIMARY KEY, at REAL, legacy INTEGER DEFAULT 0)",
 "CREATE TABLE IF NOT EXISTS sessions(id INTEGER PRIMARY KEY, started REAL, ended REAL)",
 "CREATE TABLE IF NOT EXISTS logstate(path TEXT PRIMARY KEY, pos INTEGER, gen INTEGER, tail BLOB, ino INTEGER)",
 "CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)",
]

class CorruptDatabaseError(sqlite3.DatabaseError):
    """База повреждена. Файл не изменяется и не удаляется."""

class DatabaseManager:
    def __init__(self, path, profile="real"):
        self.path = str(path)
        self.db = sqlite3.connect(self.path, isolation_level=None, timeout=10)
        try:
            try:
                ok = self.db.execute("PRAGMA quick_check").fetchone()[0] == "ok"
            except sqlite3.OperationalError:
                raise  # занята или недоступна, а не повреждена
            except sqlite3.DatabaseError as e:
                raise CorruptDatabaseError(f"{self.path}: {e}") from e
            if not ok:
                raise CorruptDatabaseError(f"{self.path}: не прошла quick_check")
            self.db.execute("PRAGMA journal_mode=WAL")
            self._migrate()
            self.db.execute("INSERT OR IGNORE INTO meta VALUES('profile',?)", (profile,))
            self.profile = self.db.execute("SELECT v FROM meta WHERE k='profile'").fetchone()[0]
            if self.profile != profile:
                raise ValueError(f"База имеет профиль {self.profile}, а не {profile}")
        except Exception:
            self.db.close()
            raise

    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield self.db
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.db.execute("COMMIT")

    def _tables(self, db):
        return {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}

    def _migrate(self):
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version > VERSION:
            raise ValueError("База создана более новой версией программы")
        if version == VERSION:
            return
        if "events" in self._tables(self.db):
            self.backup(f"{self.path}.v{version}-{time.time_ns()}.bak")
        with self.transaction() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version >= VERSION:
                return
            old = version == 0 and "events" in self._tables(db)
            if old:
                for t in ("events", "unlocked", "sessions", "logstate"):
                    db.execute(f"ALTER TABLE {t} RENAME TO legacy_{t}")
            for sql in SCHEMA:
                db.execute(sql)
            if old:  # старое ts было временем обнаружения, сессии: запусками трекера
                db.execute("INSERT INTO events SELECT key,NULL,NULL,ts,type,killer,victim,"
                           "weapon,hs,'console.log' FROM legacy_events ORDER BY rowid")
                db.execute("INSERT INTO unlocked SELECT code,at,1 FROM legacy_unlocked")
                db.execute("INSERT INTO logstate SELECT path,pos,gen,tail,NULL FROM legacy_logstate")
                db.execute("INSERT INTO meta VALUES('profile','real')")
            columns = {r[1] for r in db.execute("PRAGMA table_info(unlocked)")}
            if "version" not in columns:  # v3: версия условия на момент получения
                db.execute("ALTER TABLE unlocked ADD COLUMN version INTEGER DEFAULT 1")
            if version < 2:
                db.execute("ALTER TABLE sessions ADD COLUMN source TEXT DEFAULT 'manual'")
                db.execute("ALTER TABLE sessions ADD COLUMN interrupted INTEGER DEFAULT 0")
                db.execute("ALTER TABLE logstate ADD COLUMN chain BLOB")
            db.execute(f"PRAGMA user_version={VERSION}")

    def backup(self, dest):
        """Online Backup API: согласованная копия вместе с данными из WAL."""
        if os.path.exists(dest):
            raise FileExistsError(dest)
        tmp = f"{dest}.{time.time_ns()}.tmp"
        target = sqlite3.connect(tmp)
        try:
            self.db.backup(target)
            if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Копия повреждена")
            target.close()
            os.replace(tmp, dest)
        finally:
            target.close()
            if os.path.exists(tmp):
                os.remove(tmp)

    def restore(self, src):
        if not os.path.isfile(src):
            raise FileNotFoundError(src)
        source = sqlite3.connect(src)
        try:
            tables = self._tables(source)
            if (source.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
                    or not {"events", "unlocked", "sessions", "logstate"} <= tables
                    or source.execute("PRAGMA user_version").fetchone()[0] > VERSION):
                raise ValueError("Файл не является подходящей копией базы")
            p = "meta" in tables and source.execute("SELECT v FROM meta WHERE k='profile'").fetchone()
            if (p[0] if p else "real") != self.profile:
                raise ValueError("Копия от другого профиля")
            self.backup(f"{self.path}.before-restore-{time.time_ns()}.bak")
            source.backup(self.db)
        finally:
            source.close()
        self._migrate()

    def close(self):
        self.db.close()
