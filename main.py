import argparse, json, os, time
from core import Tracker
from logio import LogParser, LogReader, detect_utf16, split_lines

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["watch", "diagnose", "stats", "session-start",
                                        "session-end", "run", "backup", "restore"])
    ap.add_argument("file", nargs="?", help="console.log или файл копии")
    ap.add_argument("--nick", action="append", default=[])
    ap.add_argument("--db", default="stats.db")
    ap.add_argument("--test-profile", action="store_true")
    a = ap.parse_args()
    if a.command in ("watch", "diagnose", "backup", "restore") and not a.file:
        ap.error("нужен путь к файлу")

    if a.command == "diagnose":
        if not os.path.isfile(a.file):
            ap.error(f"файл не найден: {a.file}")
        reader = LogReader(a.file)
        with open(a.file, "rb") as f:
            data = f.read()
        utf16 = detect_utf16(data[:4])
        for raw in split_lines(data, "\n".encode(utf16 or "ascii")):
            line = reader.decode(raw, utf16).strip()
            if "killed" in line or "died" in line:
                print(repr(line), "->", LogParser().parse(line) or "НЕ РАСПОЗНАНО")
        raise SystemExit
    if a.command in ("watch", "run") and not a.nick:
        ap.error("укажите --nick")

    with Tracker(a.db, a.nick, "test" if a.test_profile else "real") as t:
        if a.command == "run":  # монитор hl.exe + чтение лога
            from monitor import GameMonitor
            t.subscribe(lambda c: print(json.dumps(c, ensure_ascii=False), flush=True))
            monitor = GameMonitor(t, a.file)
            try:
                while True:
                    monitor.tick()
                    time.sleep(0.4)
            except KeyboardInterrupt:
                pass
        elif a.command == "watch":
            t.subscribe(lambda c: print(json.dumps(c, ensure_ascii=False)))
            try:
                while True:
                    t.poll(a.file)
                    time.sleep(0.4)
            except KeyboardInterrupt:
                pass
        elif a.command == "stats":
            print(json.dumps(dict(stats=t.stats(), weapons=t.weapons(), session=t.session_info(),
                                  finished=t.finished_sessions(),
                                  achievements=t.achievements()), ensure_ascii=False, indent=1))
        elif a.command == "session-start":
            print(t.start_session(a.file))
        elif a.command == "session-end":
            t.end_session(a.file)
        else:
            getattr(t, a.command)(a.file)


if __name__ == "__main__":
    main()
