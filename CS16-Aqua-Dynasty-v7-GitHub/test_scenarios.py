import os, unittest
from core import Tracker
import test_core

K = test_core.K

class Scenarios(unittest.TestCase):
    setUp = test_core.T.setUp
    tearDown = test_core.T.tearDown
    open, add, kills = test_core.T.open, test_core.T.add, test_core.T.kills

    def fresh(self):
        """Трекер, запущенный при отсутствующем console.log."""
        self.log = self.dir / "later.log"
        self.assertEqual(self.t.poll(self.log)["events"], [])
        self.assertEqual(self.t.poll(self.log)["events"], [])

    def reopen(self):
        self.t.close()
        self.t = self.open()

    def test_log_appears_later(self):
        self.fresh()
        self.log.write_bytes(K * 3)
        self.assertEqual(len(self.t.poll(self.log)["events"]), 3)
        self.t.poll(self.log); self.reopen()
        self.assertEqual(self.kills(), 3)

    def test_restart_before_log_appears(self):
        self.fresh(); self.t.close()
        self.log.write_bytes(K * 2)
        self.t = self.open()
        self.assertEqual(self.kills(), 2)

    def test_clear_and_recreate_same_content(self):
        self.add(K)
        self.log.unlink(); self.t.poll(self.log)
        self.log.write_bytes(b"old\n" + K + K); self.t.poll(self.log)
        self.assertEqual(self.kills(), 1)
        self.log.write_bytes(b""); self.t.poll(self.log)
        self.add(K); self.assertEqual(self.kills(), 2)

    def test_locked_log(self):
        from unittest import mock
        with mock.patch("logio.open", side_effect=PermissionError, create=True):
            self.assertEqual(self.t.poll(self.log)["events"], [])

    def test_empty_and_interrupted_sessions(self):
        self.t.start_session(); self.t.end_session()
        self.t.game_started(started_at=10.0); self.t.game_stopped(interrupted=True)
        self.reopen()
        self.assertEqual(self.t.stats()["sessions"], 2)
        self.assertIsNone(self.t.session_info())
        self.assertEqual([s["interrupted"] for s in self.t.finished_sessions()], [True, False])

    def test_game_adopts_manual_session(self):
        self.t.start_session()
        self.t.game_started(started_at=10.0); self.t.game_started(started_at=10.0)
        self.t.game_stopped()
        self.assertIsNone(self.t.session_info())
        self.assertEqual(self.t.stats()["sessions"], 1)

    def test_fifty_empty_sessions(self):
        got = []
        self.t.subscribe(got.append)
        regular = lambda: next(a for a in self.t.achievements() if a["code"] == "regular")
        for i in range(50):
            self.assertFalse(regular()["unlocked"], i)
            self.t.game_started(started_at=float(i + 1)); self.t.game_stopped()
        self.assertTrue(regular()["unlocked"])
        self.assertEqual([u["code"] for n in got for u in n["unlocked"]].count("regular"), 1)

    def test_restore_sessions_and_events(self):
        self.add(K); self.t.start_session(); self.t.end_session()
        copy = self.dir / "copy.db"
        self.t.backup(copy)
        self.t.start_session(); self.t.end_session(); self.add(K)
        self.t.restore(copy)
        self.assertEqual((self.t.stats()["sessions"], self.kills()), (1, 1))
        self.t.poll(self.log); self.t.poll(self.log)
        self.assertEqual(self.kills(), 2)

if __name__ == "__main__":
    unittest.main()
