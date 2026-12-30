import sys
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QMainWindow,
    QPushButton, QProgressBar, QStackedWidget, QVBoxLayout, QWidget
)

BG = "#071F22"
PANEL = "#0C3032"
PANEL_ALT = "#104044"
TURQUOISE = "#39BDAE"
AQUA = "#79E0D0"
GOLD = "#C9A34E"
GOLD_LIGHT = "#E8CC83"
TEXT = "#E9F1E9"
MUTED = "#91AAA4"

ACHIEVEMENTS = [
    ("Первый контакт", "Совершить первое убийство", "I"),
    ("Начало пути", "Совершить 100 убийств", "II"),
    ("Ветеран", "Совершить 1 000 убийств", "III"),
    ("Легенда", "Совершить 5 000 убийств", "IV"),
    ("В яблочко", "Сделать 50 хэдшотов", "V"),
    ("Хладнокровный", "Сделать 100 хэдшотов", "VI"),
    ("Снайперская точность", "10 хэдшотов из AWP", "VII"),
    ("Без лишних слов", "5 хэдшотов из Desert Eagle", "VIII"),
    ("Калашников", "100 убийств из AK-47", "IX"),
    ("Контроль отдачи", "100 убийств из M4A1", "X"),
    ("Один выстрел", "50 убийств из AWP", "XI"),
    ("Дигл решает", "50 убийств из Desert Eagle", "XII"),
    ("Холодное оружие", "10 убийств с ножа", "XIII"),
    ("Двойной удар", "2 убийства за 5 секунд", "XIV"),
    ("Тройное убийство", "3 убийства за 10 секунд", "XV"),
    ("Неудержимый", "5 убийств без смерти", "XVI"),
    ("Ультракилл", "5 убийств за 20 секунд", "XVII"),
    ("Машина", "10 убийств без смерти", "XVIII"),
    ("Постоянный игрок", "Сыграть 50 игровых сессий", "XIX"),
    ("Универсал", "10 убийств пятью типами оружия", "XX"),
]

STYLE = f"""
QWidget {{ background: {BG}; color: {TEXT}; font-family: 'Segoe UI'; font-size: 10pt; }}
QFrame#Sidebar {{ background: #08282A; border-right: 1px solid #1A5552; }}
QFrame#Panel {{ background: {PANEL}; border: 1px solid #1C5552; border-radius: 13px; }}
QFrame#Tile {{ background: {PANEL_ALT}; border: 1px solid #23645E; border-radius: 11px; }}
QLabel#Brand {{ color: {GOLD_LIGHT}; font-size: 17pt; font-weight: 800; letter-spacing: 2px; }}
QLabel#Eyebrow {{ color: {AQUA}; font-size: 8pt; font-weight: 700; letter-spacing: 2px; }}
QLabel#PageTitle {{ color: {TEXT}; font-size: 23pt; font-weight: 700; }}
QLabel#Metric {{ color: {GOLD_LIGHT}; font-size: 25pt; font-weight: 800; }}
QLabel#Muted {{ color: {MUTED}; }}
QPushButton {{ color: #B7D0C9; background: transparent; border: 1px solid transparent; border-radius: 8px; padding: 11px 13px; text-align: left; }}
QPushButton:hover {{ background: #12413F; color: {AQUA}; }}
QPushButton:checked {{ background: #15514C; color: {GOLD_LIGHT}; border: 1px solid #987B3E; }}
QProgressBar {{ background: #092629; border: 1px solid #1B514C; border-radius: 5px; height: 7px; text-align: center; }}
QProgressBar::chunk {{ background: {GOLD}; border-radius: 4px; }}
"""

def label(text, name=None):
    w = QLabel(text)
    if name:
        w.setObjectName(name)
    return w

def panel():
    f = QFrame()
    f.setObjectName("Panel")
    return f

class TrackerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CS 1.6 Achievement Tracker — Aqua Dynasty")
        self.resize(1180, 760)
        self.setMinimumSize(980, 650)
        root = QWidget()
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(self.sidebar())
        self.pages = QStackedWidget()
        self.pages.addWidget(self.dashboard())
        self.pages.addWidget(self.achievements_page())
        self.pages.addWidget(self.simple_page("Статистика", "Подробная статистика появится после подключения ядра трекера."))
        self.pages.addWidget(self.simple_page("Сессии", "История игровых сессий будет загружаться из базы данных."))
        self.pages.addWidget(self.simple_page("Настройки", "Путь к qconsole.log и параметры отслеживания."))
        row.addWidget(self.pages, 1)
        self.setCentralWidget(root)

    def sidebar(self):
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(224)
        layout = QVBoxLayout(side)
        layout.setContentsMargins(18, 28, 18, 20)
        layout.setSpacing(8)
        layout.addWidget(label("AQUA", "Brand"))
        layout.addWidget(label("DYNASTY  /  CS 1.6", "Eyebrow"))
        layout.addSpacing(32)
        self.nav = []
        for i, name in enumerate(("Обзор", "Достижения", "Статистика", "Сессии", "Настройки")):
            b = QPushButton(("◈   " if i == 0 else "◇   ") + name)
            b.setCheckable(True)
            b.setChecked(i == 0)
            b.clicked.connect(lambda checked=False, idx=i: self.go(idx))
            layout.addWidget(b)
            self.nav.append(b)
        layout.addStretch()
        layout.addWidget(label("TRACKER BUILD  /  GUI PREVIEW", "Eyebrow"))
        layout.addWidget(label("Ядро не подключено", "Muted"))
        return side

    def go(self, idx):
        self.pages.setCurrentIndex(idx)
        for i, b in enumerate(self.nav):
            b.setChecked(i == idx)

    def dashboard(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(34, 30, 34, 28)
        v.setSpacing(20)
        v.addWidget(label("ПАНЕЛЬ ИГРОКА  /  01", "Eyebrow"))
        v.addWidget(label("Обзор", "PageTitle"))
        hero = panel()
        h = QHBoxLayout(hero)
        h.setContentsMargins(24, 20, 24, 20)
        left = QVBoxLayout()
        left.addWidget(label("ТВОЯ ИСТОРИЯ В COUNTER-STRIKE 1.6", "Eyebrow"))
        t = label("Каждый фраг —
часть легенды.")
        t.setStyleSheet(f"font-size: 25pt; font-weight: 700; color: {GOLD_LIGHT};")
        left.addWidget(t)
        left.addWidget(label("Подключи qconsole.log, чтобы начать собирать статистику.", "Muted"))
        h.addLayout(left, 1)
        sigil = label("𓂀")
        sigil.setAlignment(Qt.AlignCenter)
        sigil.setStyleSheet(f"font-size: 66pt; color: {GOLD}; padding: 8px 26px;")
        h.addWidget(sigil)
        v.addWidget(hero)
        grid = QGridLayout()
        grid.setSpacing(13)
        for i, (caption, value) in enumerate((("УБИЙСТВА", "—"), ("ХЭДШОТЫ", "—"), ("СМЕРТИ", "—"), ("ЛУЧШАЯ СЕРИЯ", "—"))):
            tile = QFrame()
            tile.setObjectName("Tile")
            box = QVBoxLayout(tile)
            box.setContentsMargins(17, 15, 17, 15)
            box.addWidget(label(caption, "Eyebrow"))
            box.addWidget(label(value, "Metric"))
            grid.addWidget(tile, 0, i)
        v.addLayout(grid)
        lower = QHBoxLayout()
        lower.setSpacing(14)
        progress = panel()
        pv = QVBoxLayout(progress)
        pv.setContentsMargins(20, 18, 20, 18)
        pv.addWidget(label("КОЛЛЕКЦИЯ ДОСТИЖЕНИЙ", "Eyebrow"))
        pv.addWidget(label("0 из 20 открыто", "Metric"))
        bar = QProgressBar()
        bar.setRange(0, 20)
        bar.setValue(0)
        bar.setTextVisible(False)
        pv.addWidget(bar)
        pv.addWidget(label("Твои будущие трофеи ждут своего часа.", "Muted"))
        recent = panel()
        rv = QVBoxLayout(recent)
        rv.setContentsMargins(20, 18, 20, 18)
        rv.addWidget(label("ПОСЛЕДНЯЯ АКТИВНОСТЬ", "Eyebrow"))
        rv.addWidget(label("Пока нет игровых событий", "Metric"))
        rv.addWidget(label("Запусти CS 1.6 и укажи лог игры.", "Muted"))
        lower.addWidget(progress, 1)
        lower.addWidget(recent, 1)
        v.addLayout(lower)
        v.addStretch()
        return page

    def achievements_page(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(34, 30, 34, 28)
        v.setSpacing(17)
        v.addWidget(label("КОЛЛЕКЦИЯ ТРОФЕЕВ  /  02", "Eyebrow"))
        v.addWidget(label("Достижения", "PageTitle"))
        v.addWidget(label("20 испытаний. Каждое со своим характером.", "Muted"))
        grid = QGridLayout()
        grid.setSpacing(12)
        for i, (name, desc, roman) in enumerate(ACHIEVEMENTS):
            card = QFrame()
            card.setObjectName("Tile")
            box = QVBoxLayout(card)
            box.setContentsMargins(14, 12, 14, 12)
            top = QHBoxLayout()
            emblem = label("✧  " + roman)
            emblem.setStyleSheet(f"color: {GOLD}; font-size: 13pt; font-weight: 700;")
            top.addWidget(emblem)
            top.addStretch()
            top.addWidget(label("ЗАКРЫТО", "Eyebrow"))
            box.addLayout(top)
            title = label(name)
            title.setStyleSheet("font-size: 11pt; font-weight: 700;")
            box.addWidget(title)
            d = label(desc, "Muted")
            d.setWordWrap(True)
            box.addWidget(d)
            grid.addWidget(card, i // 4, i % 4)
        v.addLayout(grid)
        v.addStretch()
        return page

    def simple_page(self, title, description):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(34, 30, 34, 28)
        v.addWidget(label("AQUA DYNASTY  /  MODULE", "Eyebrow"))
        v.addWidget(label(title, "PageTitle"))
        box = panel()
        b = QVBoxLayout(box)
        b.setContentsMargins(22, 22, 22, 22)
        msg = label(description)
        msg.setWordWrap(True)
        b.addWidget(msg)
        b.addStretch()
        v.addWidget(box, 1)
        return page

def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    window = TrackerWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
