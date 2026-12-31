import tempfile, unittest
from pathlib import Path
from core import Tracker
from logio import Event

DAY = 86400
TK = (Path(__file__).parent / "fixtures" / "teamkill_real.log").read_bytes()

class New(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.db = Path(self.d.name, "a.db")
        self.t, self.n = Tracker(self.db, ["Me"], "test"), 0
    def tearDown(self):
        self.t.close()
        self.d.cleanup()
    def feed(self, count=1, w="usp", hs=0, victim="Bot", session=None, death=False):
        with self.t.dbm.transaction():
            for _ in range(count):
                self.n += 1
                e = (Event("kill", "Me", victim, w, source="test") if death
                     else Event("kill", victim, "Me", w, hs, source="test"))
                self.t.processor.process(str(self.n), e, session)
            self.t.achievements_manager.unlock()
    def a(self, code):
        return next(x for x in self.t.achievements() if x["code"] == code)
    def boundary(self, code, before, last):
        before(); self.assertFalse(self.a(code)["unlocked"], code)
        last(); self.assertTrue(self.a(code)["unlocked"], code)
    def session(self, start, end, source="game"):
        self.t.dbm.db.execute("INSERT INTO sessions(started,ended,source) VALUES(?,?,?)",
                              (start, end, source))
        self.t._unlock_now()

    def test_seven_achievement_ranks(self):
        ranks = {a["rarity"] for a in self.t.achievements()}
        self.assertEqual(ranks, {"common", "uncommon", "rare", "epic", "legendary", "mythic", "transcendent"})

    def test_weapons(self):
        for code, w, n in (("pistols", "p228", 100), ("grenade", "grenade", 25), ("knife25", "knife", 25)):
            self.boundary(code, lambda: self.feed(n - 1, w), lambda: self.feed(1, w))
    def test_arsenal(self):
        def nine():
            for i in range(9):
                self.feed(10, f"w{i}")
            self.feed(9, "w9"); self.feed(20, "unknown")
        self.boundary("arsenal", nine, lambda: self.feed(1, "w9"))
    def test_streak25_and_death(self):
        self.feed(24); self.feed(death=True)
        self.boundary("streak25", lambda: self.feed(24), lambda: self.feed())
    def test_hs_row(self):
        self.feed(9, hs=1); self.feed(); self.feed(9, hs=1); self.feed(death=True)
        self.boundary("hs_row10", lambda: self.feed(9, hs=1), lambda: self.feed(hs=1))
    def test_phoenix_needs_death_in_same_session(self):
        self.feed(8, session=1)
        self.assertFalse(self.a("phoenix")["unlocked"])
        self.feed(death=True, session=1); self.feed(5, session=2)
        self.assertFalse(self.a("phoenix")["unlocked"])
        self.feed(death=True, session=2)
        self.boundary("phoenix", lambda: self.feed(4, session=2), lambda: self.feed(session=2))
    def test_session_kills_and_stubborn(self):
        self.t.start_session(); self.t.end_session()
        self.feed(49, session=1); self.feed(49, session=2); self.feed(49)
        self.assertFalse(self.a("harvest")["unlocked"])
        self.feed(10, death=True, session=3)
        self.boundary("stubborn", lambda: self.feed(9, session=3), lambda: self.feed(session=3))
        self.boundary("harvest", lambda: self.feed(39, session=3), lambda: self.feed(session=3))
    def test_revenge_once_per_death(self):
        def nine():
            for _ in range(9):
                self.feed(victim="X", death=True); self.feed(2, victim="X")
            self.feed(victim="X", death=True); self.feed(victim="Y")
        self.boundary("revenge", nine, lambda: self.feed(victim="X"))
    def test_hours(self):
        self.session(0, 99 * 3600); self.session(10**6, 10**6 + 900 * 3600, "manual")
        self.boundary("long_road", lambda: None, lambda: self.session(2 * 10**6, 2 * 10**6 + 3600))
    def test_comeback(self):
        self.session(1000, 2000)
        self.boundary("comeback", lambda: self.session(2000 + 29 * DAY, 2100 + 29 * DAY),
                      lambda: self.session(2100 + 59 * DAY, None))
    def test_flash_locked_without_time(self):
        self.feed(10)
        self.assertFalse(self.a("flash")["available"] or self.a("flash")["unlocked"])
    def test_persist_once(self):
        self.feed(25, "knife"); at = self.a("knife25")["unlocked_at"]
        self.t.close(); self.t = Tracker(self.db, ["Me"], "test")
        self.feed(1, "knife")
        self.assertEqual(self.a("knife25")["unlocked_at"], at)
        ids = [x["code"] for x in self.t.achievements()]
        self.assertEqual(len(ids), len(set(ids)))
    def test_migration_v2_keeps_unlocked(self):
        import sqlite3
        self.feed()
        at = self.a("first")["unlocked_at"]
        self.t.close()
        c = sqlite3.connect(self.db)
        c.execute("ALTER TABLE unlocked DROP COLUMN version")
        c.execute("PRAGMA user_version=2"); c.commit(); c.close()
        self.t = Tracker(self.db, ["Me"], "test")
        self.assertEqual(self.a("first")["unlocked_at"], at)
        self.assertTrue(list(self.db.parent.glob("a.db.v2-*.bak")))

    def test_real_teamkills_split_read_restart(self):
        log = Path(self.d.name, "q.log")
        def tracker():
            return Tracker(Path(self.d.name, "r.db"), ["KJLuToP"])
        t = tracker(); t.poll(log)
        for line in TK.splitlines(True):
            with log.open("ab") as f:
                f.write(line)
            t.poll(log); t.close(); t = tracker(); t.poll(log)
        with log.open("ab") as f:
            f.write(b"KJLuToP killed Bot with usp\n")
        t.poll(log); t.poll(log)
        self.assertEqual((t.stats()["teamkills"], t.stats()["kills"]), (4, 1))
        t.close()

if __name__ == "__main__":
    unittest.main()
