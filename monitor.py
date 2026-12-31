"""GameMonitor: определяет запуск и закрытие CS 1.6 по hl.exe (память игры не читается)."""
from pathlib import Path
from typing import NamedTuple, Optional

LOG_NAMES = ("qconsole.log", "console.log")

class Game(NamedTuple):
    started: float
    root: Path

UNKNOWN = "unknown"  # hl.exe есть, но нет прав понять, какая игра

def classify(infos):
    """infos: (name, create_time, exe, cmdline). Возвращает Game, None или UNKNOWN."""
    unknown = False
    for name, created, exe, cmd in infos:
        if (name or "").lower() != "hl.exe":
            continue
        if not cmd or not exe or not created:
            unknown = True
            continue
        args = [x.lower() for x in cmd]
        if "-game" in args[:-1] and args[args.index("-game") + 1] == "cstrike":
            return Game(created, Path(exe).parent)
    return UNKNOWN if unknown else None

def find_game():
    import psutil
    return classify(tuple(p.info[k] for k in ("name", "create_time", "exe", "cmdline"))
                    for p in psutil.process_iter(["name", "create_time", "exe", "cmdline"]))

class GameMonitor:
    """Вызывайте tick() каждые 300-500 мс в том же потоке, где создан Tracker."""
    def __init__(self, tracker, log_path=None, finder=find_game):
        self.tracker, self.finder = tracker, finder
        self.fixed: Optional[str] = str(log_path) if log_path else None
        self.logs = [self.fixed] if self.fixed else []
        self.game: Optional[Game] = None
        self.state = "waiting"

    def tick(self):
        found = self.finder()
        if found == UNKNOWN:
            self.state = UNKNOWN
        elif found:
            if found != self.game:
                if not self.fixed:
                    self.logs = [str(d / n) for d in (found.root / "cstrike", found.root)
                                 for n in LOG_NAMES]
                self.tracker.game_started(self.logs, found.started)
                self.game = found
            self.state = "running"
        else:
            current = self.tracker.session_info()
            if current and current["source"] == "game":
                # Сначала дочитываем лог и закрываем сессию, затем чистим только qconsole.log.
                self.tracker.game_stopped(self.logs, interrupted=self.game is None)
                if self.game is not None:
                    for path in self.logs:
                        if Path(path).name.casefold() == "qconsole.log":
                            self.tracker.clear_log(path)
            self.game, self.state = None, "waiting"
        for path in self.logs:
            self.tracker.poll(path)
