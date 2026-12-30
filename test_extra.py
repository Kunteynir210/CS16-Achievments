import os, subprocess, sys, unittest
from core import Tracker
from test_core import T as Base, K

class Extra(Base):
    def test_import_main(self):
        r = subprocess.run([sys.executable, "-c", "import main"], capture_output=True)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, b"", b""))
    def test_copy_replace_no_duplicates(self):
        self.add(K)
        new = self.dir / "new"
        new.write_bytes(self.log.read_bytes())
        os.replace(new, self.log)
        self.t.poll(self.log)
        self.assertEqual(self.kills(), 1)
    def test_utf16(self):
        for enc in ("utf-16-le", "utf-16-be"):
            self.log.write_bytes("\ufeff".encode(enc)); self.t.poll(self.log)
            data = "Me killed Бот with awp\n".encode(enc)
            before = self.kills()
            self.add(data[:-1]); self.assertEqual(self.kills(), before)
            self.add(data[-1:]); self.assertEqual(self.kills(), before + 1)
    def test_sessions(self):
        self.t.game_started(self.log, 100.0)
        with self.log.open("ab") as f:
            f.write(K)
        self.t.game_stopped(self.log)
        s = self.t.finished_sessions()[0]
        self.assertEqual((s["kills"], s["source"], s["interrupted"]), (1, "game", False))
        self.t.game_started(started_at=200.0); self.t.game_started(started_at=300.0)
        self.assertIsNone(self.t.finished_sessions()[0]["ended"])
        self.t.end_session(); self.t.start_session(); self.t.game_stopped()
        self.assertEqual(self.t.session_info()["source"], "manual")
    def test_wal_backup_is_standalone(self):
        self.add(K)
        copy = self.dir / "copy.db"
        self.t.backup(copy)
        with Tracker(copy, ["Me"]) as c:
            self.assertEqual(c.stats()["kills"], 1)
        self.add(K); self.assertEqual(self.kills(), 2)

    def test_migration_v1_to_v2(self):
        self.add(K)
        self.t.close()
        c = __import__("sqlite3").connect(self.db)
        for table, col in (("sessions", "source"), ("sessions", "interrupted"), ("logstate", "chain")):
            c.execute(f"ALTER TABLE {table} DROP COLUMN {col}")
        c.execute("PRAGMA user_version=1"); c.commit(); c.close()
        self.t = self.open()
        self.add(K)
        self.assertEqual(self.kills(), 2)

# базовые тесты не запускаем второй раз
for name in [n for n in vars(Base) if n.startswith("test_")]:
    setattr(Extra, name, None)
del Base

if __name__ == "__main__":
    unittest.main()
