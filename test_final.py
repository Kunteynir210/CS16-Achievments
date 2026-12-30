import sqlite3, subprocess, sys, time, tracemalloc, unittest
from pathlib import Path
import test_core
from core import Tracker
from logio import Event, LogReader
from monitor import Game, GameMonitor, UNKNOWN, classify
from service import TrackerService
from storage import CorruptDatabaseError

K = test_core.K

class Final(unittest.TestCase):
    setUp, tearDown = test_core.T.setUp, test_core.T.tearDown
    open, add, kills = test_core.T.open, test_core.T.add, test_core.T.kills

    def test_all_20_achievements(self):
        with Tracker(self.dir / "a.db", ["Me"], "test") as t:
            def feed(n, weapon="ak47", hs=0, at=None, start=0):
                with t.dbm.transaction():
                    for i in range(n):
                        t.processor.process(f"{weapon}{hs}{start}-{i}", Event(
                            "kill", "Bot", "Me", weapon, hs, at, "test"), None)
                    t.achievements_manager.unlock()
            done = lambda: {a["code"] for a in t.achievements() if a["unlocked"]}
            self.assertEqual(done(), set())
            feed(4)
            self.assertEqual(done(), {"first"})
            feed(1, start=1)
            self.assertEqual(done(), {"first", "streak5"})
            for w, hs in (("awp", 1), ("awp", 0), ("deagle", 1), ("deagle", 0),
                          ("m4a1", 1), ("knife", 0)):
                feed(100, w, hs)
            feed(4500, start=2)
            feed(5, at=1.0, start=3)
            for i in range(50):
                t.start_session(); t.end_session()
            self.assertTrue({a.id for a in t.achievements_manager.DEFS[:20]} <= done())
            times = [a["unlocked_at"] for a in t.achievements()]
            feed(1, start=4)
            self.assertEqual(times, [a["unlocked_at"] for a in t.achievements()])

    def test_session_attaches_while_log_is_written_continuously(self):
        self.t.close(); self.t = test_core.Tracker(self.db, ["Me"])
        self.t.start_session()
        with self.log.open("ab") as f:
            f.write(K)
        self.t.poll(self.log)          # накопленное: без сессии
        self.add(K)                    # ни одного пустого чтения между ними
        self.assertIsNotNone(self.t.recent_events()[0]["session"])

    def test_drain_backlog_larger_than_chunk(self):
        with self.log.open("ab") as f:
            f.write(b"noise\n" * 300000 + K)
        self.t.start_session(self.log)
        self.assertEqual(self.kills(), 1)
        self.assertIsNone(self.t.recent_events()[0]["session"])

    def test_large_log_memory(self):
        with self.log.open("ab") as f:
            f.write((b"x" * 99 + b"\n") * 200000)
        tracemalloc.start()
        self.t.start_session(self.log)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        self.assertLess(peak, 15_000_000)

    def test_bom_and_encoding_switch(self):
        for i, enc in enumerate(("utf-8-sig", "utf-16", "utf-8"), 1):
            self.log.write_bytes(b""); self.t.poll(self.log)
            self.log.write_bytes(f"Me killed Bot{i} with awp\n".encode(enc))
            self.t.poll(self.log); self.t.poll(self.log)
            self.assertEqual(self.kills(), i, enc)

    def test_monitor(self):
        root = self.dir / "Half-Life"
        (root / "cstrike").mkdir(parents=True)
        state = [None]
        m = GameMonitor(self.t, finder=lambda: state[0])
        m.tick(); state[0] = Game(10.0, root); m.tick(); m.tick()
        (root / "cstrike" / "qconsole.log").write_bytes(K); m.tick()
        state[0] = UNKNOWN; m.tick()
        self.assertEqual(self.t.session_info()["source"], "game")
        state[0] = None; m.tick(); m.tick()
        (s,) = self.t.finished_sessions()
        self.assertEqual((s["kills"], s["interrupted"]), (1, False))
        state[0] = Game(20.0, root); m.tick()
        state[0] = None; GameMonitor(self.t, finder=lambda: None).tick()
        self.assertTrue(self.t.finished_sessions()[0]["interrupted"])
        self.assertEqual(self.t.stats()["sessions"], 2)

    def test_classify(self):
        info = lambda *cmd: [("hl.exe", 1.0, "/g/hl.exe", list(cmd))]
        self.assertIsInstance(classify(info("hl.exe", "-game", "cstrike")), Game)
        self.assertIsNone(classify(info("hl.exe")))
        self.assertEqual(classify([("hl.exe", 1.0, None, None)]), UNKNOWN)

    def test_two_trackers_one_session(self):
        with Tracker(self.db, ["Me"]) as other:
            self.assertEqual(other.start_session()["id"], self.t.start_session()["id"])

    def test_corrupt_db_is_left_untouched(self):
        bad = self.dir / "bad.db"
        bad.write_bytes(b"garbage" * 1000)
        with self.assertRaises(CorruptDatabaseError):
            Tracker(bad, ["Me"])
        self.assertEqual(bad.read_bytes(), b"garbage" * 1000)

    def test_crash_in_transaction(self):
        self.add(K); self.t.close()
        code = ("import os,sys\nfrom core import Tracker\nt=Tracker(sys.argv[1],['Me'])\n"
                "c=t.dbm.transaction(); db=c.__enter__(); db.execute('DELETE FROM events'); os._exit(1)")
        subprocess.run([sys.executable, "-c", code, str(self.db)])
        self.t = self.open()
        self.assertEqual(self.kills(), 1)

    def test_service_thread(self):
        s = TrackerService(self.dir / "s2.db", ["Me"], self.dir / "q.log", 0.02, lambda: None)
        try:
            s.call(lambda t: t.status()).result(5)
            (self.dir / "q.log").write_bytes(K)
            self.assertEqual(s.changes.get(timeout=5)["events"][0]["type"], "kill")
            self.assertEqual(s.call(lambda t: t.stats()).result(5)["kills"], 1)
        finally:
            s.close()
        self.assertFalse(s._thread.is_alive())

if __name__ == "__main__":
    unittest.main()
