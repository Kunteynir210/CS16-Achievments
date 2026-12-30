"""TrackerService: ядро в отдельном потоке для GUI. SQLite живёт только в нём."""
import logging, queue, threading
from concurrent.futures import Future
from core import Tracker
from monitor import GameMonitor, find_game

class TrackerService:
    def __init__(self, db_path, nicks, log_path=None, interval=0.4, finder=find_game):
        self.changes: queue.Queue = queue.Queue()  # GUI забирает из своего таймера
        self.game_state, self.error = "waiting", None
        self._commands: queue.Queue = queue.Queue()
        self._stop = threading.Event()
        self._ready: Future = Future()
        self._thread = threading.Thread(
            target=self._run, args=(db_path, nicks, log_path, interval, finder), daemon=True)
        self._thread.start()
        self._ready.result(30)  # ошибка открытия базы поднимется здесь

    def call(self, fn) -> Future:
        """call(lambda t: t.stats()) выполняется в потоке ядра."""
        if self._stop.is_set():
            raise RuntimeError("Сервис остановлен")
        future: Future = Future()
        self._commands.put((fn, future))
        return future

    def close(self):
        self._stop.set()
        self._commands.put(None)
        self._thread.join(15)

    def _run(self, db_path, nicks, log_path, interval, finder):
        try:
            tracker = Tracker(db_path, nicks)
        except Exception as e:
            self._ready.set_exception(e)
            return
        with tracker:
            tracker.subscribe(self.changes.put)
            monitor = GameMonitor(tracker, log_path, finder)
            self._ready.set_result(True)
            while not self._stop.is_set():
                try:
                    monitor.tick()
                    self.game_state, self.error = monitor.state, None
                except Exception as e:  # повторим на следующем шаге
                    self.error = str(e)
                    logging.exception("Ошибка мониторинга")
                try:
                    item = self._commands.get(timeout=interval)
                    while item:
                        fn, future = item
                        try:
                            future.set_result(fn(tracker))
                        except Exception as e:
                            future.set_exception(e)
                        item = self._commands.get_nowait()
                except queue.Empty:
                    pass
            while not self._commands.empty():
                if item := self._commands.get():
                    item[1].cancel()
