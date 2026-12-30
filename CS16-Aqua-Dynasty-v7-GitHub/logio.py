"""LogReader (tail -f) и LogParser."""
import hashlib, os, re
from dataclasses import dataclass

HS = ("kill", r"\*\*\* (?P<k>.+?) killed (?P<v>.+) with a headshot from (?P<w>\S+) \*\*\*", 1)
TEAMKILL = ("teamkill", r"(?P<k>.+?) killed (?:his|her) teammate (?P<v>.+?)(?: with (?P<w>\S+))?", 0)
SELF = ("suicide", r"(?P<v>.+?) killed (?:self|himself|herself)(?: with (?P<w>\S+))?", 0)
DIED = ("suicide", r"(?P<v>.+?) died", 0)
KILL = ("kill", r"(?P<k>.+?) killed (?P<v>.+) with (?P<w>\S+)", 0)

# Подтверждено по qconsole.log настоящего клиента (локальный сервер с ботами, ReGameDLL).
VERIFIED_PATTERNS = [HS, DIED, KILL]
ASSUMED_PATTERNS = [TEAMKILL, SELF]  # в полученном логе не встречались
PATTERNS = [HS, TEAMKILL, SELF, DIED, KILL]  # порядок важен

@dataclass
class Event:
    kind: str                       # kill / teamkill / suicide / death
    victim: str
    killer: str = None
    weapon: str = "unknown"
    hs: int = 0
    event_time: float = None        # только если время даёт сам источник
    source: str = "console.log"

class LogParser:
    def parse(self, line):
        line = line.strip().lstrip("\ufeff")
        # служебные сообщения (\x01) и чат (\x02) не являются строками убийств
        if line.startswith(("\x01", "\x02")):
            return None
        # чат и неоднозначные строки не засчитываются
        if " : " in line or line.count(" killed ") > 1:
            return None
        for kind, rx, hs in PATTERNS:
            if m := re.fullmatch(rx, line):
                g = m.groupdict()
                return Event(kind, g["v"], g.get("k"), (g.get("w") or "unknown").lower(), hs)

def detect_utf16(head):
    if head[:2] == b"\xff\xfe" or (len(head) >= 4 and head[1] == head[3] == 0):
        return "utf-16-le"
    if head[:2] == b"\xfe\xff" or (len(head) >= 4 and head[0] == head[2] == 0):
        return "utf-16-be"

def split_lines(data, nl):
    """Только полные строки; data начинается на границе символа."""
    out, start, i = [], 0, data.find(nl)
    while i >= 0:
        if i % len(nl) == 0:
            out.append(data[start:i + len(nl)])
            start = i + len(nl)
        i = data.find(nl, i + 1)
    return out

def chain(h, raw):
    """Отпечаток всего прочитанного, который можно продолжить после перезапуска."""
    return hashlib.sha256(h + raw).digest()

class LogReader:
    CHUNK = 1 << 20

    def __init__(self, path, encodings=("utf-8", "cp1251")):
        self.path = os.path.normcase(os.path.abspath(path))
        self.encodings = encodings

    def decode(self, raw, utf16=None):
        if utf16:
            return raw.decode(utf16, "replace")
        for enc in self.encodings:
            try:
                return raw.decode(enc)
            except UnicodeDecodeError:
                pass
        return raw.decode(self.encodings[-1], "replace")

    def _lines(self, f, pos, utf16):
        f.seek(pos)
        data = f.read(self.CHUNK)
        lines = split_lines(data, "\n".encode(utf16 or "ascii"))
        if not lines and len(data) == self.CHUNK:
            lines = [data]  # сверхдлинная мусорная строка
        return lines

    def _prefix_chain(self, f, length, utf16):
        pos, h = 0, b""
        while pos < length:
            lines = self._lines(f, pos, utf16)
            if not lines:
                return None
            for raw in lines:
                if pos >= length:
                    break
                pos, h = pos + len(raw), chain(h, raw)
        return h if pos == length else None

    def end_state(self):
        """Первый запуск: историю пропускаем, но запоминаем её отпечаток."""
        state = (0, 0, b"", None, b"")
        while True:
            lines, state = self.read(state)
            if not lines:
                return state

    def read(self, state):
        """state=(pos, gen, tail, ino, chain) -> ([(ключ, строка)], новый state)."""
        pos, gen, tail, ino, h = state
        with open(self.path, "rb") as f:
            new_ino = os.fstat(f.fileno()).st_ino
            utf16 = detect_utf16(f.read(4))
            size = f.seek(0, 2)
            f.seek(max(0, pos - len(tail)))
            same = size >= pos and f.read(len(tail)) == tail
            if same and h is None:  # состояние из старой версии
                h = self._prefix_chain(f, pos, utf16)
            if not same or (ino is not None and ino != new_ino):
                # замена файла: если прочитанное начало совпадает, не считаем повторно
                if not (size >= pos and h is not None and self._prefix_chain(f, pos, utf16) == h):
                    pos, gen, tail, h = 0, gen + 1, b"", b""
            out = []
            lines = self._lines(f, pos, utf16)
            # всё накопленное поместилось в один блок (хвост без перевода строки не в счёт)
            self.at_end = size - pos < self.CHUNK
            for raw in lines:
                out.append((f"{self.path}:{gen}:{pos}", self.decode(raw, utf16)))
                pos, tail = pos + len(raw), (tail + raw)[-128:]
                h = None if h is None else chain(h, raw)
        return out, (pos, gen, tail, new_ino, h)
