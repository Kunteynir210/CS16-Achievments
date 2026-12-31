"""CS 1.6 Achievement Tracker — Aqua Dynasty GUI.
Run: python app.py [--db PATH] [--nick NICK]
Requires: PySide6, psutil. Core modules from v7 must sit beside this file.
"""
from __future__ import annotations
import argparse, os, sys, time, queue
from pathlib import Path
from datetime import datetime

from PySide6.QtCore import Qt, QTimer, QSize, QSettings, QUrl, QEasingCurve, QPropertyAnimation
from PySide6.QtGui import QColor, QFont, QIcon, QPixmap, QPainter, QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame, QLabel, QPushButton, QVBoxLayout,
    QHBoxLayout, QGridLayout, QStackedWidget, QScrollArea, QProgressBar,
    QLineEdit, QFileDialog, QMessageBox, QDialog, QFormLayout, QComboBox,
    QCheckBox, QSpinBox, QTableWidget, QTableWidgetItem, QHeaderView, QSplitter,
    QSizePolicy, QGraphicsDropShadowEffect
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtMultimedia import QSoundEffect
from service import TrackerService

ROOT = Path(__file__).resolve().parent
DB_DEFAULT = ROOT / 'stats.db'
C = {
    # Royal lapis, deep Nile blue, living turquoise and hammered electrum gold.
    'bg':'#07142F', 'panel':'#10264B', 'panel2':'#173965', 'panel3':'#20517A',
    'teal':'#087F83', 'aqua':'#35E0C1', 'gold':'#D6A33A', 'gold2':'#FFD36A',
    'text':'#FFF1D0', 'muted':'#B6C7C4', 'line':'#42627A', 'red':'#E45B43',
}
RARITY = {
    'common':('ОБЫЧНОЕ','#B9C9D0'), 'uncommon':('НЕОБЫЧНОЕ','#38BFA8'),
    'rare':('РЕДКОЕ','#28C7E8'), 'epic':('ЭПИЧЕСКОЕ','#A875F5'),
    'legendary':('ЛЕГЕНДАРНОЕ','#F5C85B'), 'mythic':('МИФИЧЕСКОЕ','#F08A38'),
    'transcendent':('ЗАПРЕДЕЛЬНОЕ','#F05A62'),
}
RARITY_ORDER = {'common':0,'uncommon':1,'rare':2,'epic':3,'legendary':4,'mythic':5,'transcendent':6}

def animate_in(widget, duration=230):
    """Subtle fade-in for newly displayed UI surfaces."""
    previous=getattr(widget,'_entrance_animation',None)
    if previous is not None:previous.stop()
    effect=widget.graphicsEffect()
    if not isinstance(effect,QGraphicsOpacityEffect):
        effect=QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
    effect.setOpacity(0.0)
    animation=QPropertyAnimation(effect,b'opacity',widget)
    animation.setDuration(duration)
    animation.setStartValue(0.0)
    animation.setEndValue(1.0)
    animation.setEasingCurve(QEasingCurve.Type.OutCubic)
    widget._entrance_animation=animation
    animation.start()

class SetupDialog(QDialog):
    def __init__(self, settings, parent=None):
        super().__init__(parent); self.settings=settings
        self.setWindowTitle('Настройка профиля'); self.setModal(True); self.setMinimumWidth(440)
        self.setStyleSheet(STYLE)
        lay=QVBoxLayout(self); lay.setSpacing(14)
        title=QLabel('НАСТРОЙКА ПРОФИЛЯ'); title.setObjectName('eyebrow'); lay.addWidget(title)
        desc=QLabel('Укажи игровой ник, который отображается в qconsole.log.'); desc.setWordWrap(True); desc.setObjectName('muted'); lay.addWidget(desc)
        form=QFormLayout(); self.nick=QLineEdit(settings.value('nick','')); self.nick.setPlaceholderText('Например, KJLuToP')
        self.log=QLineEdit(settings.value('log_path','')); self.log.setPlaceholderText('Автоматический поиск qconsole.log')
        pick=QPushButton('Обзор…'); pick.clicked.connect(self.pick_log)
        row=QHBoxLayout(); row.addWidget(self.log,1); row.addWidget(pick)
        form.addRow('Игровой ник',self.nick); form.addRow('Путь к логу',row); lay.addLayout(form)
        hint=QLabel('Если путь не указан, программа будет искать лог в папке CS 1.6.'); hint.setObjectName('muted'); hint.setWordWrap(True); lay.addWidget(hint)
        buttons=QHBoxLayout(); buttons.addStretch(); cancel=QPushButton('Отмена'); cancel.clicked.connect(self.reject); ok=QPushButton('Запустить'); ok.setObjectName('primary'); ok.clicked.connect(self.accept); buttons.addWidget(cancel); buttons.addWidget(ok); lay.addLayout(buttons)
    def showEvent(self,event):
        super().showEvent(event)
        animate_in(self,190)
    def pick_log(self):
        p,_=QFileDialog.getOpenFileName(self,'Выбрать лог CS 1.6','','Log files (*.log);;All files (*)')
        if p:self.log.setText(p)
    def accept(self):
        if not self.nick.text().strip(): QMessageBox.warning(self,'Нужен ник','Укажи игровой ник.'); return
        self.settings.setValue('nick',self.nick.text().strip()); self.settings.setValue('log_path',self.log.text().strip()); super().accept()

class AchievementCard(QFrame):
    def __init__(self, data):
        super().__init__(); self.setObjectName('achievementCard'); self.setProperty('unlocked',data.get('unlocked',False)); self.setProperty('rarity',data.get('rarity','common')); self.setMinimumHeight(132)
        lay=QHBoxLayout(self); lay.setContentsMargins(16,15,16,15); lay.setSpacing(15)
        icon=QLabel(); icon.setFixedSize(82,82); icon.setPixmap(svg_pixmap(ROOT/'assets'/'achievements'/f"{data['code']}.svg",82)); lay.addWidget(icon)
        col=QVBoxLayout(); col.setSpacing(5)
        top=QHBoxLayout(); name=QLabel(data['name']); name.setObjectName('cardTitle'); top.addWidget(name); top.addStretch()
        rarity, color=RARITY.get(data.get('rarity','common'),RARITY['common'])
        tag=QLabel(rarity); tag.setStyleSheet(f'color:{color};background:#082C43;border:1px solid {color};border-radius:7px;padding:4px 7px;font-size:8px;font-weight:950;letter-spacing:1px;'); top.addWidget(tag); col.addLayout(top)
        desc=QLabel(data.get('description','')); desc.setObjectName('muted'); desc.setWordWrap(True); col.addWidget(desc)
        bottom=QHBoxLayout(); self.progress=QLabel(); self.progress.setObjectName('progressText'); bottom.addWidget(self.progress); bottom.addStretch()
        self.status=QLabel(); self.status.setObjectName('statusTag'); bottom.addWidget(self.status); col.addLayout(bottom)
        bar=QProgressBar(); bar.setTextVisible(False); bar.setFixedHeight(13); bar.setRange(0,100); bar.setObjectName('achievementProgress'); col.addWidget(bar)
        progress=int(data.get('progress') or 0); target=max(1,int(data.get('target') or 1)); pct=min(100,int(progress/target*100))
        bar.setValue(100 if data.get('unlocked') else pct); self.progress.setText(f"{min(progress,target):,} / {target:,}  ·  {100 if data.get('unlocked') else pct}%")
        self.status.setText('ПОЛУЧЕНО' if data.get('unlocked') else ('НЕДОСТУПНО' if not data.get('available',True) else 'В ПРОЦЕССЕ'))
        lay.addLayout(col,1)

class Overlay(QWidget):
    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setObjectName('overlay'); self.setFixedWidth(360); self.data={}
        self.setStyleSheet(STYLE)
        self.root=QVBoxLayout(self); self.root.setContentsMargins(18,16,18,16); self.root.setSpacing(10)
        head=QHBoxLayout(); logo=QLabel('✦'); logo.setStyleSheet('color:#F5C85B;font-size:20px;'); head.addWidget(logo)
        title=QLabel('AQUA DYNASTY'); title.setObjectName('overlayTitle'); head.addWidget(title); head.addStretch()
        self.live=QLabel('ОЖИДАНИЕ'); self.live.setObjectName('overlayLive'); head.addWidget(self.live); self.root.addLayout(head)
        self.kills=QLabel('0'); self.kills.setObjectName('overlayNumber'); self.root.addWidget(self.kills)
        self.sub=QLabel('УБИЙСТВ · 0 ХЕДШОТОВ'); self.sub.setObjectName('muted'); self.root.addWidget(self.sub)
        line=QFrame(); line.setFrameShape(QFrame.Shape.HLine); line.setStyleSheet(f'color:{C["gold"]};'); self.root.addWidget(line)
        self.section=QLabel('АКТИВНЫЕ ДОСТИЖЕНИЯ'); self.section.setObjectName('eyebrow'); self.root.addWidget(self.section)
        self.items=QVBoxLayout(); self.items.setSpacing(7); self.root.addLayout(self.items)
        foot=QLabel('F10  ·  ЗАКРЫТЬ'); foot.setObjectName('muted'); foot.setAlignment(Qt.AlignmentFlag.AlignRight); self.root.addWidget(foot)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground,True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground,True)
    def update_data(self, stats, achievements, state):
        self.kills.setText(f"{stats.get('kills',0):,}"); self.sub.setText(f"УБИЙСТВ · {stats.get('hs',0)} ХЕДШОТОВ · СЕРИЯ {stats.get('current_streak',0)}")
        self.live.setText('В ИГРЕ' if state=='running' else 'ОЖИДАНИЕ')
        while self.items.count():
            it=self.items.takeAt(0); w=it.widget(); w and w.deleteLater()
        pending=[a for a in achievements if not a.get('unlocked') and a.get('available') and a.get('progress',0)>0]
        pending.sort(key=lambda a:a.get('progress',0)/max(1,a.get('target',1)),reverse=True)
        for a in pending[:3]:
            row=QHBoxLayout(); lbl=QLabel(a['name']); lbl.setObjectName('overlayItem'); row.addWidget(lbl); row.addStretch(); val=QLabel(f"{a['progress']}/{a['target']}"); val.setObjectName('progressText'); row.addWidget(val)
            wrap=QWidget(); wrap.setLayout(row); self.items.addWidget(wrap)
        if not pending:
            empty=QLabel('Пока нет активного прогресса'); empty.setObjectName('muted'); self.items.addWidget(empty)
    def showEvent(self,e):
        screen=QApplication.primaryScreen().availableGeometry(); self.move(screen.right()-self.width()-24,screen.top()+100); super().showEvent(e)

class MainWindow(QMainWindow):
    def __init__(self, service, settings, nick):
        super().__init__(); self.service=service; self.settings=settings; self.nick=nick
        self.stats={}; self.achievements=[]; self.weapons={}; self.sessions=[]; self.pending={}; self.last_unlocked=set()
        self.setWindowTitle('CS 1.6 Achievement Tracker — Aqua Dynasty'); self.setMinimumSize(1080,700); self.resize(1440,900)
        self.setStyleSheet(STYLE); self.setWindowIcon(QIcon(str(ROOT/'assets'/'app.svg')))
        base=QWidget(); base.setObjectName('appRoot'); self.setCentralWidget(base); root=QHBoxLayout(base); root.setContentsMargins(12,12,12,12); root.setSpacing(14)
        side=QFrame(); side.setObjectName('sidebar'); side.setFixedWidth(230); sl=QVBoxLayout(side); sl.setContentsMargins(14,22,14,18); sl.setSpacing(10)
        brand=QHBoxLayout(); mark=QLabel(); mark.setObjectName('brandMark'); mark.setFixedSize(48,48); mark.setPixmap(svg_pixmap(ROOT/'assets'/'app.svg',46)); brand.addWidget(mark)
        names=QVBoxLayout(); nm=QLabel('AQUA DYNASTY'); nm.setObjectName('brand'); nm.setMinimumWidth(0); nm.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred); sub=QLabel('CS 1.6 ACHIEVEMENT TRACKER'); sub.setObjectName('brandSub'); names.addWidget(nm); names.addWidget(sub); brand.addLayout(names); sl.addLayout(brand)
        sl.addSpacing(28); cap=QLabel('МЕНЮ'); cap.setObjectName('eyebrow'); sl.addWidget(cap)
        self.nav=[]; self.stack=QStackedWidget()
        for i,(label,ico) in enumerate([('Обзор','◈'),('Достижения','✥'),('Статистика','⌁'),('Сессии','◷'),('Настройки','⚙')]):
            b=QPushButton(f'{ico}   {label}'); b.setObjectName('navButton'); b.setMinimumHeight(56); b.setCheckable(True); b.clicked.connect(lambda checked=False,n=i:self.navigate(n)); sl.addWidget(b); self.nav.append(b)
        sl.addStretch(); profile=QFrame(); profile.setObjectName('profileBox'); pl=QVBoxLayout(profile); pl.setContentsMargins(12,12,12,12)
        p1=QLabel('ТЕКУЩИЙ ПРОФИЛЬ'); p1.setObjectName('eyebrow'); pl.addWidget(p1); p2=QLabel(nick); p2.setObjectName('profileNick'); pl.addWidget(p2)
        p3=QLabel('ЛОКАЛЬНОЕ СОХРАНЕНИЕ'); p3.setObjectName('muted'); pl.addWidget(p3); sl.addWidget(profile); root.addWidget(side)
        content=QWidget(); cl=QVBoxLayout(content); cl.setContentsMargins(28,24,28,22); cl.setSpacing(18)
        top=QHBoxLayout(); self.pageTitle=QLabel('Обзор'); self.pageTitle.setObjectName('pageTitle'); top.addWidget(self.pageTitle); top.addStretch()
        self.state=QLabel('●  ОЖИДАНИЕ ИГРЫ'); self.state.setObjectName('statePill'); top.addWidget(self.state)
        overlayBtn=QPushButton('Оверлей  F10'); overlayBtn.setObjectName('secondary'); overlayBtn.clicked.connect(self.toggle_overlay); top.addWidget(overlayBtn)
        fullBtn=QPushButton('Полный экран  F11'); fullBtn.setObjectName('secondary'); fullBtn.clicked.connect(self.toggle_fullscreen); top.addWidget(fullBtn); cl.addLayout(top)
        self.pages=[self.build_dashboard(),self.build_achievements(),self.build_stats(),self.build_sessions(),self.build_settings()]
        for p in self.pages:self.stack.addWidget(p)
        cl.addWidget(self.stack,1); root.addWidget(content,1)
        self.overlay=Overlay(); self.sound=QSoundEffect(self); self.sound.setSource(QUrl.fromLocalFile(str(ROOT/'assets'/'sounds'/'unlock.wav'))); self.sound.setVolume(.48)
        self.toast=QLabel('',self); self.toast.setObjectName('toast'); self.toast.hide()
        self.timer=QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(900)
        self._current_page=-1
        self.navigate(0); self.refresh()
        self.register_hotkey()
        full=QAction(self); full.setShortcut(QKeySequence('F11')); full.triggered.connect(self.toggle_fullscreen); self.addAction(full)
    def toggle_fullscreen(self):
        if self.isFullScreen():self.showMaximized()
        else:self.showFullScreen()
    def build_dashboard(self):
        page=QWidget(); l=QVBoxLayout(page); l.setContentsMargins(0,0,0,0); l.setSpacing(16)
        hero=QFrame(); hero.setObjectName('hero'); hl=QHBoxLayout(hero); hl.setContentsMargins(24,22,24,22)
        left=QVBoxLayout(); eyebrow=QLabel('ЛИЧНЫЙ ПРОФИЛЬ · CS 1.6'); eyebrow.setObjectName('eyebrow'); left.addWidget(eyebrow)
        h=QLabel('Твоя история.\nТвои достижения.'); h.setObjectName('heroTitle'); left.addWidget(h)
        text=QLabel('Собирай трофеи, отслеживай статистику и открывай новые эмблемы.'); text.setObjectName('muted'); text.setWordWrap(True); left.addWidget(text)
        self.heroStatus=QLabel('ОЖИДАНИЕ ПОДКЛЮЧЕНИЯ К ИГРЕ'); self.heroStatus.setObjectName('heroStatus'); left.addSpacing(8); left.addWidget(self.heroStatus); hl.addLayout(left,1)
        scarab=QLabel(); scarab.setFixedSize(190,190); scarab.setPixmap(svg_pixmap(ROOT/'assets'/'hero.svg',190)); hl.addWidget(scarab); l.addWidget(hero)
        grid=QGridLayout(); grid.setSpacing(12); self.metricLabels={}
        for idx,(key,title,unit) in enumerate([('kills','Убийства','ВСЕГО'),('hs','Хедшоты','ТОЧНЫХ ПОПАДАНИЙ'),('deaths','Смерти','ЗА ВСЁ ВРЕМЯ'),('streak','Лучшая серия','БЕЗ СМЕРТИ')]):
            card=QFrame(); card.setObjectName('metricCard'); v=QVBoxLayout(card); v.setContentsMargins(17,15,17,15)
            t=QLabel(title.upper()); t.setObjectName('eyebrow'); v.addWidget(t); num=QLabel('—'); num.setObjectName('metricNumber'); v.addWidget(num); u=QLabel(unit); u.setObjectName('muted'); v.addWidget(u); self.metricLabels[key]=num; grid.addWidget(card,0,idx)
        l.addLayout(grid)
        progressCard=QFrame(); progressCard.setObjectName('collectionProgress'); pv=QVBoxLayout(progressCard); pv.setContentsMargins(18,13,18,14); pv.setSpacing(8)
        phead=QHBoxLayout(); ptitle=QLabel('ПУТЬ К МАСТЕРСТВУ'); ptitle.setObjectName('eyebrow'); phead.addWidget(ptitle); phead.addStretch()
        self.collectionProgressText=QLabel('0% · 0 ИЗ 0'); self.collectionProgressText.setObjectName('collectionProgressText'); phead.addWidget(self.collectionProgressText); pv.addLayout(phead)
        self.collectionProgress=QProgressBar(); self.collectionProgress.setObjectName('collectionProgressBar'); self.collectionProgress.setTextVisible(False); self.collectionProgress.setFixedHeight(15); self.collectionProgress.setRange(0,100); pv.addWidget(self.collectionProgress)
        l.addWidget(progressCard)
        row=QHBoxLayout(); title=QLabel('Последние достижения'); title.setObjectName('sectionTitle'); row.addWidget(title); row.addStretch(); go=QPushButton('Вся коллекция  →'); go.setObjectName('textButton'); go.clicked.connect(lambda:self.navigate(1)); row.addWidget(go); l.addLayout(row)
        self.recentWrap=QGridLayout(); self.recentWrap.setSpacing(10); l.addLayout(self.recentWrap); l.addStretch(); return page
    def build_achievements(self):
        page=QWidget(); l=QVBoxLayout(page); l.setContentsMargins(0,0,0,0); l.setSpacing(12)
        bar=QHBoxLayout(); self.achSummary=QLabel('ЗАГРУЗКА КОЛЛЕКЦИИ'); self.achSummary.setObjectName('eyebrow'); bar.addWidget(self.achSummary); bar.addStretch()
        self.filter=QComboBox(); self.filter.addItems(['Все достижения','Полученные','В процессе','Недоступные']); self.filter.currentIndexChanged.connect(self.render_achievements); bar.addWidget(self.filter)
        self.search=QLineEdit(); self.search.setPlaceholderText('Поиск достижения…'); self.search.textChanged.connect(self.render_achievements); self.search.setMaximumWidth(240); bar.addWidget(self.search); l.addLayout(bar)
        self.achScroll=QScrollArea(); self.achScroll.setWidgetResizable(True); self.achScroll.setFrameShape(QFrame.Shape.NoFrame)
        self.achContainer=QWidget(); self.achGrid=QGridLayout(self.achContainer); self.achGrid.setContentsMargins(2,2,8,2); self.achGrid.setSpacing(12); self.achScroll.setWidget(self.achContainer); l.addWidget(self.achScroll,1); return page
    def build_stats(self):
        page=QWidget(); l=QVBoxLayout(page); l.setContentsMargins(0,0,0,0); l.setSpacing(14)
        self.statsHeadline=QLabel('СТАТИСТИКА ИГРОКА'); self.statsHeadline.setObjectName('eyebrow'); l.addWidget(self.statsHeadline)
        self.weaponTable=QTableWidget(0,4); self.weaponTable.setHorizontalHeaderLabels(['ОРУЖИЕ','УБИЙСТВА','ХЕДШОТЫ','СЕССИИ']); self.weaponTable.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch); self.weaponTable.verticalHeader().setVisible(False); self.weaponTable.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers); self.weaponTable.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.weaponStack=QStackedWidget(); self.weaponEmpty=QLabel('ПОКА НЕТ СТАТИСТИКИ ПО ОРУЖИЮ\nЗапусти CS 1.6 — данные появятся после первых событий.'); self.weaponEmpty.setObjectName('emptyState'); self.weaponEmpty.setAlignment(Qt.AlignmentFlag.AlignCenter); self.weaponStack.addWidget(self.weaponEmpty); self.weaponStack.addWidget(self.weaponTable); l.addWidget(self.weaponStack,1); return page
    def build_sessions(self):
        page=QWidget(); l=QVBoxLayout(page); l.setContentsMargins(0,0,0,0); l.setSpacing(12)
        title=QLabel('ИСТОРИЯ ИГРОВЫХ СЕССИЙ'); title.setObjectName('eyebrow'); l.addWidget(title)
        self.sessionTable=QTableWidget(0,6); self.sessionTable.setHorizontalHeaderLabels(['СЕССИЯ','ДАТА','ДЛИТЕЛЬНОСТЬ','УБИЙСТВА','СМЕРТИ','СТАТУС']); self.sessionTable.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch); self.sessionTable.verticalHeader().setVisible(False); self.sessionTable.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.sessionStack=QStackedWidget(); self.sessionEmpty=QLabel('ИСТОРИЯ ПОКА ПУСТА\nЗавершённые игровые сессии будут отображаться здесь.'); self.sessionEmpty.setObjectName('emptyState'); self.sessionEmpty.setAlignment(Qt.AlignmentFlag.AlignCenter); self.sessionStack.addWidget(self.sessionEmpty); self.sessionStack.addWidget(self.sessionTable); l.addWidget(self.sessionStack,1); return page
    def build_settings(self):
        page=QWidget(); l=QVBoxLayout(page); l.setContentsMargins(0,0,0,0); l.setSpacing(14)
        card=QFrame(); card.setObjectName('settingsCard'); form=QFormLayout(card); form.setContentsMargins(20,20,20,20); form.setSpacing(14)
        self.nickEdit=QLineEdit(self.nick); self.logEdit=QLineEdit(self.settings.value('log_path','')); browse=QPushButton('Выбрать…'); browse.clicked.connect(self.choose_log)
        lr=QHBoxLayout(); lr.addWidget(self.logEdit,1); lr.addWidget(browse)
        self.overlayCheck=QCheckBox('Показывать оверлей поверх игры'); self.overlayCheck.setChecked(self.settings.value('overlay_enabled','true')=='true')
        self.soundCheck=QCheckBox('Звук при получении достижения'); self.soundCheck.setChecked(self.settings.value('sound_enabled','true')=='true')
        self.autoStart=QCheckBox('Запускать вместе с Windows (позже)'); self.autoStart.setEnabled(False)
        form.addRow('Игровой ник',self.nickEdit); form.addRow('Путь к логу',lr); form.addRow('',self.overlayCheck); form.addRow('',self.soundCheck); form.addRow('',self.autoStart)
        save=QPushButton('Сохранить настройки'); save.setObjectName('primary'); save.clicked.connect(self.save_settings); l.addWidget(card); l.addWidget(save,0,Qt.AlignmentFlag.AlignLeft)
        note=QLabel('Статистика хранится локально в SQLite. Приложение не отправляет игровые данные в интернет.'); note.setObjectName('muted'); note.setWordWrap(True); l.addWidget(note); l.addStretch(); return page
    def navigate(self,n):
        if n==self._current_page:return
        self._current_page=n
        self.stack.setCurrentIndex(n)
        animate_in(self.pages[n],230)
        self.pageTitle.setText(['Обзор','Достижения','Статистика','Сессии','Настройки'][n])
        for i,b in enumerate(self.nav):b.setChecked(i==n)
    def choose_log(self):
        p,_=QFileDialog.getOpenFileName(self,'Выбрать лог CS 1.6','','Log files (*.log);;All files (*)')
        if p:self.logEdit.setText(p)
    def save_settings(self):
        if self.nickEdit.text().strip()!=self.nick:
            QMessageBox.information(self,'Нужен перезапуск','Изменение игрового ника применится после перезапуска приложения.')
        self.settings.setValue('log_path',self.logEdit.text().strip()); self.settings.setValue('overlay_enabled','true' if self.overlayCheck.isChecked() else 'false'); self.settings.setValue('sound_enabled','true' if self.soundCheck.isChecked() else 'false')
        QMessageBox.information(self,'Сохранено','Настройки сохранены. Изменение пути к логу и ника применится после перезапуска.')
    def request(self,key,fn):
        if key in self.pending:return
        try:self.pending[key]=self.service.call(fn)
        except Exception as e:self.show_error(str(e))
    def refresh(self):
        self.request('stats',lambda t:t.stats()); self.request('ach',lambda t:t.achievements()); self.request('weapons',lambda t:t.weapons()); self.request('sessions',lambda t:t.finished_sessions(100))
    def tick(self):
        for key,f in list(self.pending.items()):
            if f.done():
                try:
                    val=f.result()
                    if key=='stats':self.stats=val; self.update_stats()
                    elif key=='ach':self.achievements=val; self.render_achievements(); self.update_recent(); self.overlay.update_data(self.stats,self.achievements,self.service.game_state)
                    elif key=='weapons':self.weapons=val; self.render_weapons()
                    elif key=='sessions':self.sessions=val; self.render_sessions()
                except Exception as e:self.show_error(str(e))
                del self.pending[key]
        self.state.setText('●  В ИГРЕ' if self.service.game_state=='running' else ('●  НЕИЗВЕСТНО' if self.service.game_state=='unknown' else '●  ОЖИДАНИЕ ИГРЫ'))
        self.heroStatus.setText('ИГРА ОБНАРУЖЕНА · СТАТИСТИКА ОБНОВЛЯЕТСЯ' if self.service.game_state=='running' else 'ОЖИДАНИЕ ЗАПУСКА CS 1.6')
        try:
            while True:
                change=self.service.changes.get_nowait()
                if change.get('unlocked'):self.on_unlocked(change['unlocked'])
                self.refresh()
        except queue.Empty:pass
        if not self.pending:self.refresh()
    def update_stats(self):
        for k,w in self.metricLabels.items():w.setText(f"{self.stats.get(k,0):,}")
        self.overlay.update_data(self.stats,self.achievements,self.service.game_state)
    def update_recent(self):
        while self.recentWrap.count():
            it=self.recentWrap.takeAt(0); w=it.widget(); w and w.deleteLater()
        unlocked=[a for a in self.achievements if a.get('unlocked')]
        if not unlocked:unlocked=[a for a in self.achievements if a.get('available') and a.get('progress',0)>0]
        unlocked.sort(key=lambda a: a.get('unlocked_at') or 0, reverse=True)
        for i,a in enumerate(unlocked[:4]):
            card=AchievementCard(a); self.recentWrap.addWidget(card,i//2,i%2)
    def render_achievements(self):
        if not hasattr(self,'achGrid'):return
        while self.achGrid.count():
            it=self.achGrid.takeAt(0); w=it.widget(); w and w.deleteLater()
        f=self.filter.currentIndex() if hasattr(self,'filter') else 0; query=self.search.text().casefold() if hasattr(self,'search') else ''
        items=[]
        for a in self.achievements:
            if f==1 and not a.get('unlocked'):continue
            if f==2 and (a.get('unlocked') or not a.get('available')):continue
            if f==3 and a.get('available'):continue
            if query and query not in (a['name']+' '+a.get('description','')).casefold():continue
            items.append(a)
        items.sort(key=lambda a: RARITY_ORDER.get(a.get('rarity','common'),0))
        for i,a in enumerate(items):self.achGrid.addWidget(AchievementCard(a),i//2,i%2)
        got=sum(bool(a.get('unlocked')) for a in self.achievements); total=len(self.achievements); pct=int(got/total*100) if total else 0
        self.achSummary.setText(f'ОТКРЫТО {got} ИЗ {total} · {total-got} В КОЛЛЕКЦИИ')
        if hasattr(self,'collectionProgress'):
            self.collectionProgress.setValue(pct); self.collectionProgressText.setText(f'{pct}%  ·  {got} ИЗ {total}')
    def render_weapons(self):
        rows=sorted(self.weapons.items(),key=lambda x:x[1].get('kills',0),reverse=True); self.weaponStack.setCurrentIndex(1 if rows else 0); self.weaponTable.setRowCount(len(rows))
        for r,(name,d) in enumerate(rows):
            vals=[name.upper(),d.get('kills',0),d.get('headshots',0),d.get('sessions',0)]
            for c,v in enumerate(vals):self.weaponTable.setItem(r,c,QTableWidgetItem(str(v)))
    def render_sessions(self):
        self.sessionStack.setCurrentIndex(1 if self.sessions else 0); self.sessionTable.setRowCount(len(self.sessions))
        for r,s in enumerate(self.sessions):
            start=datetime.fromtimestamp(s['started']).strftime('%d.%m.%Y %H:%M') if s.get('started') else '—'
            dur='—' if not s.get('ended') else f"{max(0,int(s['ended']-s['started']))//60} мин"
            vals=[f"#{s['id']}",start,dur,s['kills'],s['deaths'],'Прервана' if s['interrupted'] else 'Завершена']
            for c,v in enumerate(vals):self.sessionTable.setItem(r,c,QTableWidgetItem(str(v)))
    def on_unlocked(self,items):
        if self.settings.value('sound_enabled','true') in ('true', True, 1):self.sound.play()
        names=', '.join(x['name'] for x in items); self.toast.setText('✦  ДОСТИЖЕНИЕ ОТКРЫТО  ·  '+names); self.toast.adjustSize(); self.toast.show(); self.toast.raise_(); self.toast.move(self.width()-self.toast.width()-28,72)
        animate_in(self.toast,260)
        QTimer.singleShot(5000,self.toast.hide); self.refresh()
    def toggle_overlay(self):
        if self.settings.value('overlay_enabled','true') not in ('true', True, 1):return
        if self.overlay.isVisible():self.overlay.hide()
        else:
            self.overlay.update_data(self.stats,self.achievements,self.service.game_state)
            self.overlay.show(); self.overlay.raise_(); animate_in(self.overlay,240)
    def register_hotkey(self):
        self._hotkey=False
        if sys.platform=='win32':
            try:
                import ctypes
                self._user32=ctypes.windll.user32; self._hotkey=bool(self._user32.RegisterHotKey(int(self.winId()),1,0x4000,0x79))
            except Exception:self._hotkey=False
        if not self._hotkey:
            act=QAction(self); act.setShortcut(QKeySequence('F10')); act.triggered.connect(self.toggle_overlay); self.addAction(act)
    def nativeEvent(self,eventType,message):
        if sys.platform=='win32' and self._hotkey:
            import ctypes
            from ctypes import wintypes
            msg=ctypes.cast(int(message),ctypes.POINTER(wintypes.MSG)).contents
            if msg.message==0x0312 and msg.wParam==1:self.toggle_overlay(); return True,0
        return super().nativeEvent(eventType,message)
    def show_error(self,msg):
        self.state.setToolTip(msg)
    def closeEvent(self,event):
        if getattr(self,'_hotkey',False):
            try:self._user32.UnregisterHotKey(int(self.winId()),1)
            except Exception:pass
        self.overlay.close(); self.service.close(); super().closeEvent(event)

def svg_pixmap(path,size):
    pix=QPixmap(size,size); pix.fill(Qt.GlobalColor.transparent)
    if path.exists():
        renderer=QSvgRenderer(str(path)); painter=QPainter(pix); renderer.render(painter); painter.end()
    return pix

STYLE=f"""
QMainWindow{{background:{C['bg']};color:{C['text']};font-family:'Segoe UI';font-size:13px;}}
QWidget{{background:transparent;color:{C['text']};font-family:'Segoe UI';font-size:13px;}}
QFrame{{background:transparent;}}
#appRoot{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #07142F,stop:.48 #0A2042,stop:1 #06132B);}}
QLabel{{background:transparent;border:0;}}
QDialog{{background:#0A1B38;border:1px solid #D6A33A;}}
#sidebar{{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #123D68,stop:.22 #0D315B,stop:.62 #09234A,stop:1 #07162F);border:1px solid #D6A33A;border-radius:20px;}}
#brandMark{{font-size:38px;color:#FFD36A;min-width:48px;}}
#brand{{font-size:13px;font-weight:950;letter-spacing:1px;color:#FFE3A0;}}
#brandSub{{font-size:7px;letter-spacing:.7px;color:#49E1C5;}}
#eyebrow{{font-size:9px;font-weight:950;letter-spacing:1.7px;color:#55E3C8;}}
#muted{{color:#B6C7C4;font-size:11px;}}
#navButton{{text-align:left;padding:15px 16px;min-height:56px;border:1px solid #31577A;border-radius:10px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #10294D,stop:1 #0B2040);color:#E8E3D0;font-size:13px;font-weight:800;}}
#navButton:hover{{background:#145477;border-color:#42D9C0;color:#FFF0C8;}}
#navButton:checked{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #E8B84D,stop:.5 #D49A2F,stop:1 #9B6824);border:1px solid #FFE5A1;color:#152344;font-weight:950;}}
#profileBox{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #16456A,stop:1 #0A2447);border:1px solid #B98731;border-radius:12px;}}
#profileNick{{font-size:16px;font-weight:900;color:#FFE2A0;}}
#pageTitle{{font-size:28px;font-weight:950;color:#FFF0CD;letter-spacing:-.5px;}}
#statePill{{padding:9px 15px;border-radius:8px;background:#0B4C59;border:1px solid #36C9AE;color:#76F2D8;font-size:10px;font-weight:950;}}
#hero{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #164D78,stop:.38 #0D6B72,stop:.72 #0A4D65,stop:1 #10264B);border:1px solid #D6A33A;border-radius:16px;}}
#heroTitle{{font-size:31px;font-weight:950;color:#FFE3A0;letter-spacing:-.5px;}}
#hero #muted{{color:#D4E9D9;font-size:12px;font-weight:600;}}
#heroStatus{{font-size:10px;font-weight:950;letter-spacing:1.2px;color:#FFD36A;}}
#metricCard{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #173B63,stop:.55 #102B52,stop:1 #0B2041);border:1px solid #49627A;border-top:2px solid #B98A35;border-radius:12px;}}
#metricCard:hover{{background:#1B4D70;border-color:#49DCC2;}}
#metricNumber{{font-size:34px;font-weight:950;color:#FFD36A;}}
#sectionTitle{{font-size:18px;font-weight:900;color:#FFF0CD;}}
#emptyState{{background:#10284A;border:1px solid #526B7D;border-radius:12px;color:#C4D8D1;font-size:13px;font-weight:800;letter-spacing:1px;padding:30px;}}
#textButton{{border:0;background:transparent;color:#5DE4C7;font-weight:850;}}
#achievementCard,#settingsCard{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #142F56,stop:1 #0C2042);border:1px solid #3D5A78;border-radius:12px;}}
#achievementCard:hover{{background:#1A4265;border-color:#42DCC1;}}
#achievementCard[rarity="common"]{{border-left:3px solid #B9C9D0;}}
#achievementCard[rarity="uncommon"]{{border-left:3px solid #38BFA8;}}
#achievementCard[rarity="rare"]{{border-left:3px solid #28C7E8;}}
#achievementCard[rarity="epic"]{{border-left:3px solid #A875F5;}}
#achievementCard[rarity="legendary"]{{border-left:3px solid #F5C85B;}}
#achievementCard[rarity="mythic"]{{border-left:3px solid #F08A38;}}
#achievementCard[rarity="transcendent"]{{border-left:3px solid #F05A62;}}
#achievementCard[unlocked="true"]{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #164D61,stop:1 #102C4D);border:1px solid #D6A33A;}}
#cardTitle{{font-size:14px;font-weight:900;color:#FFF0CD;}}
#progressText{{font-size:10px;color:#FFD36A;font-weight:900;}}
#statusTag{{font-size:8px;font-weight:950;letter-spacing:1px;color:#6DE6C9;}}
QProgressBar{{background:#091A37;border:1px solid #52758A;border-radius:5px;min-height:13px;}}
QProgressBar::chunk{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #087F83,stop:.48 #35D9B6,stop:1 #E6B447);border:1px solid #F2CD75;border-radius:4px;}}
#collectionProgress{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #123E61,stop:.55 #0B5B66,stop:1 #17375A);border:1px solid #D6A33A;border-radius:12px;}}
#collectionProgressText{{font-size:11px;font-weight:950;color:#FFD36A;letter-spacing:.5px;}}
#collectionProgressBar{{min-height:15px;border-radius:5px;background:#081A37;border:1px solid #52758A;}}
#collectionProgressBar::chunk{{border-radius:4px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #087F83,stop:.55 #35D9B6,stop:1 #E6B447);}}
QComboBox,QLineEdit,QSpinBox{{background:#0B2345;border:1px solid #42627A;border-radius:8px;padding:11px 13px;color:#FFF0CD;selection-background-color:#087F83;}}
QComboBox:focus,QLineEdit:focus,QSpinBox:focus{{border:1px solid #43DCC0;}}
QComboBox::drop-down{{border:0;width:28px;}}
QPushButton{{background:#123C5B;border:1px solid #287E83;border-radius:8px;padding:10px 15px;color:#E8F4E7;font-weight:850;}}
QPushButton:hover{{background:#17627A;border-color:#53E0C2;color:#FFFFFF;}}
QPushButton#primary{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #0B938D,stop:1 #087F83);border:1px solid #E5B54D;color:#FFF3D1;}}
QPushButton#primary:hover{{background:#0DA89A;}}
QPushButton#secondary{{background:#102D50;border:1px solid #C99A3A;color:#FFD36A;}}
QTableWidget{{background:#0B2345;alternate-background-color:#122F52;border:1px solid #48657B;border-radius:12px;gridline-color:#294D68;}}
QHeaderView::section{{background:#174D69;color:#FFE2A0;padding:12px;border:0;border-bottom:2px solid #D6A33A;font-size:9px;font-weight:950;}}
QTableWidget::item{{padding:9px;border-bottom:1px solid #294D68;color:#E8F0E2;}}
QTableWidget::item:selected{{background:#126D79;color:#FFFFFF;}}
QScrollArea{{border:0;background:transparent;}}
QCheckBox{{spacing:9px;color:#E8F0E2;font-weight:650;}}
QCheckBox::indicator{{width:19px;height:19px;border:1px solid #D6A33A;border-radius:4px;background:#0B2345;}}
QCheckBox::indicator:checked{{background:#35D9B6;border:1px solid #35D9B6;}}
#overlay{{background:#0B2850;border:2px solid #D6A33A;border-radius:14px;}}
#overlay QLabel{{background:transparent;}}
#overlayTitle{{font-size:13px;font-weight:950;letter-spacing:1px;color:#FFE2A0;}}
#overlayLive{{font-size:9px;font-weight:950;color:#6DE6C9;}}
#overlayNumber{{font-size:38px;font-weight:950;color:#FFD36A;}}
#overlayItem{{font-size:12px;font-weight:800;color:#FFF3D8;}}
#toast{{background:#123D4B;border:2px solid #FFD36A;border-radius:10px;padding:15px 20px;color:#FFE2A0;font-weight:950;}}
QToolTip{{background:#10284A;color:#FFE2A0;border:1px solid #D6A33A;border-radius:6px;padding:6px;}}
"""
def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--db',default=str(DB_DEFAULT)); parser.add_argument('--nick'); args=parser.parse_args()
    app=QApplication(sys.argv); app.setApplicationName('CS16 Achievement Tracker'); app.setOrganizationName('AquaDynasty')
    settings=QSettings('AquaDynasty','CS16AchievementTracker')
    nick=args.nick or settings.value('nick','')
    if not nick:
        d=SetupDialog(settings)
        if d.exec()!=QDialog.DialogCode.Accepted:return 0
        nick=d.nick.text().strip()
    else:settings.setValue('nick',nick)
    log=settings.value('log_path','').strip() or None
    try:service=TrackerService(args.db,[nick],log_path=log)
    except Exception as e:QMessageBox.critical(None,'Не удалось запустить трекер',str(e)); return 1
    w=MainWindow(service,settings,nick); w.show(); return app.exec()

if __name__=='__main__':raise SystemExit(main())
