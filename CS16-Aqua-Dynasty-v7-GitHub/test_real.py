"""Настоящие строки из qconsole.log."""
import tempfile, unittest
from pathlib import Path
from core import Tracker
from logio import LogParser

DATA = (Path(__file__).parent / "fixtures" / "qconsole_real.log").read_bytes()

class Real(unittest.TestCase):
    def test_totals(self):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d, "qconsole.log")
            with Tracker(Path(d, "s.db"), ["KJLuToP"]) as t:
                t.poll(log)
                log.write_bytes(DATA)
                t.poll(log); t.poll(log)
                s = t.stats()
                self.assertEqual((s["kills"], s["hs"], s["deaths"]), (26, 11, 8))
                self.assertEqual(t.weapons()["grenade"]["kills"], 2)

    def test_system_lines_ignored(self):
        self.assertIsNone(LogParser().parse("\x01KJLuToP connected\r\n"))
        self.assertIsNone(LogParser().parse("\x02Bot killed KJLuToP with usp"))

if __name__ == "__main__":
    unittest.main()
