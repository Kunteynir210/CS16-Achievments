import os, sqlite3, tempfile, unittest
from pathlib import Path
from core import Tracker
from logio import Event, LogParser

K = b"Me killed Bot with ak47\n"

class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.dir = Path(self.d.name)
        self.log, self.db = self.dir / "console.log", self.dir / "s.db"
        self.log.write_bytes(b"old\n" + K)
        self.t = self.open()
    def tearDown(self):
        self.t.close()
        self.d.cleanup()
    def open(self, profile="real"):
        t = Tracker(self.db, ["Me"], profile)
        t.poll(self.log)
        return t
    def add(self, data):
        with self.log.open("ab") as f:
            f.write(data)
        return self.t.poll(self.log)
    def kills(self):
        return self.t.stats()["kills"]

    def test_history_partial_repeat(self):
        self.assertEqual(self.kills(), 0)
        self.add(K[:7]); self.assertEqual(self.kills(), 0)
        self.add(K[7:]); self.t.poll(self.log); self.assertEqual(self.kills(), 1)
    def test_batch_streak_and_no_fake_timing(self):
        self.add(K * 3 + b"Bot killed Me with awp\n" + K * 2)
        self.assertEqual(self.t.stats()["streak"], 3)
        a = {x["code"]: x for x in self.t.achievements()}
        self.assertFalse(a["double"]["available"] or a["double"]["unlocked"])
    def test_teamkill_suicide_chat(self):
        self.add(b"Me killed his teammate Pal\nMe killed self with grenade\n"
                 b"Bot : Me killed Bot with awp\n")
        s = self.t.stats()
        self.assertEqual((s["kills"], s["teamkills"], s["deaths"]), (0, 1, 1))
        self.assertIsNone(LogParser().parse("hello"))
    def test_restart_keeps_offline_lines(self):
        self.add(K); self.t.close()
        with self.log.open("ab") as f:
            f.write(K)
        self.t = self.open()
        self.assertEqual(self.kills(), 2)
        self.assertEqual(self.t.stats()["sessions"], 0)
    def test_truncate_and_recreate(self):
        self.add(K)
        self.log.write_bytes(b""); self.t.poll(self.log); self.add(K)
        new = self.dir / "new"
        new.write_bytes(self.log.read_bytes() + K)
        os.replace(new, self.log); self.t.poll(self.log)
        self.assertEqual(self.kills(), 3)  # только одна новая строка
    def test_cp1251(self):
        self.add("Me killed Бот with awp\n".encode("cp1251"))
        self.assertEqual(self.t.recent_events()[0]["victim"], "Бот")
    def test_windows_and_test_isolation(self):
        ev = lambda at: Event("kill", "Bot", "Me", event_time=at, source="test")
        with self.assertRaises(ValueError):
            self.t.add_event("x", ev(1))
        self.t.close()
        with self.assertRaises(ValueError):
            Tracker(self.db, ["Me"], "test")
        self.t = Tracker(self.dir / "test.db", ["Me"], "test")
        got = []
        self.t.subscribe(got.append)
        for i, at in enumerate((0, 30, 34, 36)):
            self.t.add_event(str(i), ev(at))
        done = {x["code"] for x in self.t.achievements() if x["unlocked"]}
        self.assertTrue({"double", "triple"} <= done)
        self.assertNotIn("ultra", done)
        self.assertEqual(len(got), 4)
    def test_backup_restore(self):
        self.add(K)
        copy = self.dir / "copy.db"
        self.t.backup(copy); self.add(K)
        self.t.restore(copy)
        self.assertEqual(self.kills(), 1)
        self.t.poll(self.log); self.assertEqual(self.kills(), 2)
    def test_migration_from_v0(self):
        old = self.dir / "old.db"
        c = sqlite3.connect(old)
        c.executescript("""
        CREATE TABLE events(key TEXT PRIMARY KEY,session INTEGER,ts REAL,type TEXT,killer TEXT,victim TEXT,weapon TEXT,hs INTEGER);
        CREATE TABLE unlocked(code TEXT PRIMARY KEY,at REAL);
        CREATE TABLE sessions(id INTEGER PRIMARY KEY,started REAL);
        CREATE TABLE logstate(path TEXT PRIMARY KEY,pos INTEGER,gen INTEGER,tail BLOB);
        INSERT INTO events VALUES('a',1,5,'kill','Me','Bot','ak47',0);
        INSERT INTO unlocked VALUES('first',5);""")
        c.close()
        with Tracker(old, ["Me"]) as t:
            self.assertEqual(t.stats()["kills"], 1)
            self.assertTrue(t.achievements()[0]["legacy"])
        self.assertTrue(list(self.dir.glob("old.db.v0-*.bak")))

if __name__ == "__main__":
    unittest.main()
