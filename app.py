"""CS 1.6 Achievement Tracker — Aqua Dynasty GUI.
Run: python app.py [--db PATH] [--nick NICK]
Requires: PySide6, psutil. Core modules from v7 must sit beside this file.
"""
from __future__ import annotations
import argparse, os, sys, time, queue
from pathlib import Path
from datetime import datetime

from PySide6.QtCore import Qt, QTimer, QSize, QSettings, QUrl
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
    # Saturated lapis, deep Nile teal, turquoise and sun-gold — no washed-out pastels.
    'bg':'#071C2B', 'panel':'#102D40', 'panel2':'#123B4B', 'panel3':'#174C59',
    'teal':'#087F83', 'aqua':'#26D6C1', 'gold':'#E9A72B', 'gold2':'#FFD166',
    'text':'#F4F0DF', 'muted':'#A6BAC0', 'line':'#315466', 'red':'#F0785D',
}
RARITY = {'common':('ОБЫЧНОЕ','#9FB6C2'), 'rare':('РЕДКОЕ','#42DCC8'),
          'epic':('ЭПИЧЕСКОЕ','#FFC857'), 'legendary':('ЛЕГЕНДАРНОЕ','#FF8F5C')}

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
    def pick_log(self):
        p,_=QFileDialog.getOpenFileName(self,'Выбрать лог CS 1.6','','Log files (*.log);;All files (*)')
        if p:self.log.setText(p)
    def accept(self):
        if not self.nick.text().strip(): QMessageBox.warning(self,'Нужен ник','Укажи игровой ник.'); return
        self.settings.setValue('nick',self.nick.text().strip()); self.settings.setValue('log_path',self.log.text().strip()); super().accept()

class AchievementCard(QFrame):
    def __init__(self, data):
        super().__init__(); self.setObjectName('achievementCard'); self.setProperty('unlocked',data.get('unlocked',False)); self.setMinimumHeight(132)
        lay=QHBoxLayout(self); lay.setContentsMargins(16,15,16,15); lay.setSpacing(15)
        icon=QLabel(); icon.setFixedSize(82,82); icon.setPixmap(svg_pixmap(ROOT/'assets'/'achievements'/f"{data['code']}.svg",82)); lay.addWidget(icon)
        col=QVBoxLayout(); col.setSpacing(5)
        top=QHBoxLayout(); name=QLabel(data['name']); name.setObjectName('cardTitle'); top.addWidget(name); top.addStretch()
        rarity, color=RARITY.get(data.get('rarity','common'),RARITY['common'])
        tag=QLabel(rarity); tag.setStyleSheet(f'color:{color};background:#0A2435;border:1px solid {color};border-radius:7px;padding:4px 7px;font-size:8px;font-weight:950;letter-spacing:1px;'); top.addWidget(tag); col.addLayout(top)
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
        head=QHBoxLayout(); logo=QLabel('✦'); logo.setStyleSheet('color:#E5C978;font-size:20px;'); head.addWidget(logo)
        title=QLabel('AQUA DYNASTY'); title.setObjectName('overlayTitle'); head.addWidget(title); head.addStretch()
        self.live=QLabel('ОЖИДАНИЕ'); self.live.setObjectName('overlayLive'); head.addWidget(self.live); self.root.addLayout(head)
        self.kills=QLabel('0'); self.kills.setObjectName('overlayNumber'); self.root.addWidget(self.kills)
        self.sub=QLabel('УБИЙСТВ · 0 ХЕДШОТОВ'); self.sub.setObjectName('muted'); self.root.addWidget(self.sub)
        line=QFrame(); line.setFrameShape(QFrame.Shape.HLine); line.setStyleSheet(f'color:{C["gold"]};'); self.root.addWidget(line)
        self.section=QLabel('АКТИВНЫЕ ДОСТИЖЕНИЯ'); self.section.setObjectName('eyebrow'); self.root.addWidget(self.section)
        self.items=QVBoxLayout(); self.items.setSpacing(7); self.root.addLayout(self.items)
        foot=QLabel('F10  ·  ЗАКРЫТЬ'); foot.setObjectName('muted'); foot.setAlignment(Qt.AlignmentFlag.AlignRight); self.root.addWidget(foot)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground,False)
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
        base=QWidget(); self.setCentralWidget(base); root=QHBoxLayout(base); root.setContentsMargins(12,12,12,12); root.setSpacing(14)
        side=QFrame(); side.setObjectName('sidebar'); side.setFixedWidth(214); sl=QVBoxLayout(side); sl.setContentsMargins(14,22,14,18); sl.setSpacing(10)
        brand=QHBoxLayout(); mark=QLabel(); mark.setObjectName('brandMark'); mark.setFixedSize(48,48); mark.setPixmap(svg_pixmap(ROOT/'assets'/'app.svg',46)); brand.addWidget(mark)
        names=QVBoxLayout(); nm=QLabel('AQUA DYNASTY'); nm.setObjectName('brand'); sub=QLabel('CS 1.6 ACHIEVEMENT TRACKER'); sub.setObjectName('brandSub'); names.addWidget(nm); names.addWidget(sub); brand.addLayout(names); sl.addLayout(brand)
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
        self.weaponTable=QTableWidget(0,4); self.weaponTable.setHorizontalHeaderLabels(['ОРУЖИЕ','УБИЙСТВА','ХЕДШОТЫ','СЕССИИ']); self.weaponTable.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch); self.weaponTable.verticalHeader().setVisible(False); self.weaponTable.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers); self.weaponTable.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows); l.addWidget(self.weaponTable,1); return page
    def build_sessions(self):
        page=QWidget(); l=QVBoxLayout(page); l.setContentsMargins(0,0,0,0); l.setSpacing(12)
        title=QLabel('ИСТОРИЯ ИГРОВЫХ СЕССИЙ'); title.setObjectName('eyebrow'); l.addWidget(title)
        self.sessionTable=QTableWidget(0,6); self.sessionTable.setHorizontalHeaderLabels(['СЕССИЯ','ДАТА','ДЛИТЕЛЬНОСТЬ','УБИЙСТВА','СМЕРТИ','СТАТУС']); self.sessionTable.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch); self.sessionTable.verticalHeader().setVisible(False); self.sessionTable.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers); l.addWidget(self.sessionTable,1); return page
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
        self.stack.setCurrentIndex(n); self.pageTitle.setText(['Обзор','Достижения','Статистика','Сессии','Настройки'][n])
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
        for i,a in enumerate(unlocked[-4:]):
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
        for i,a in enumerate(items):self.achGrid.addWidget(AchievementCard(a),i//2,i%2)
        got=sum(bool(a.get('unlocked')) for a in self.achievements); total=len(self.achievements); pct=int(got/total*100) if total else 0
        self.achSummary.setText(f'ОТКРЫТО {got} ИЗ {total} · {total-got} В КОЛЛЕКЦИИ')
        if hasattr(self,'collectionProgress'):
            self.collectionProgress.setValue(pct); self.collectionProgressText.setText(f'{pct}%  ·  {got} ИЗ {total}')
    def render_weapons(self):
        rows=sorted(self.weapons.items(),key=lambda x:x[1].get('kills',0),reverse=True); self.weaponTable.setRowCount(len(rows))
        for r,(name,d) in enumerate(rows):
            vals=[name.upper(),d.get('kills',0),d.get('headshots',0),d.get('sessions',0)]
            for c,v in enumerate(vals):self.weaponTable.setItem(r,c,QTableWidgetItem(str(v)))
    def render_sessions(self):
        self.sessionTable.setRowCount(len(self.sessions))
        for r,s in enumerate(self.sessions):
            start=datetime.fromtimestamp(s['started']).strftime('%d.%m.%Y %H:%M') if s.get('started') else '—'
            dur='—' if not s.get('ended') else f"{max(0,int(s['ended']-s['started']))//60} мин"
            vals=[f"#{s['id']}",start,dur,s['kills'],s['deaths'],'Прервана' if s['interrupted'] else 'Завершена']
            for c,v in enumerate(vals):self.sessionTable.setItem(r,c,QTableWidgetItem(str(v)))
    def on_unlocked(self,items):
        if self.settings.value('sound_enabled','true') in ('true', True, 1):self.sound.play()
        names=', '.join(x['name'] for x in items); self.toast.setText('✦  ДОСТИЖЕНИЕ ОТКРЫТО  ·  '+names); self.toast.adjustSize(); self.toast.show(); self.toast.raise_(); self.toast.move(self.width()-self.toast.width()-28,72)
        QTimer.singleShot(5000,self.toast.hide); self.refresh()
    def toggle_overlay(self):
        if self.settings.value('overlay_enabled','true') not in ('true', True, 1):return
        if self.overlay.isVisible():self.overlay.hide()
        else:self.overlay.update_data(self.stats,self.achievements,self.service.game_state); self.overlay.show(); self.overlay.raise_()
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
QMainWindow,QWidget{{background:{C['bg']};color:{C['text']};font-family:'Segoe UI';font-size:13px;}}
QDialog{{background:#0A2233;}}
#sidebar{{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #14546A,stop:.48 #0C344A,stop:1 #071E30);border:1px solid #D99B2B;border-radius:26px;}}
#brandMark{{font-size:38px;color:#FFD166;min-width:48px;}}
#brand{{font-size:15px;font-weight:950;letter-spacing:1.6px;color:#FFF0C2;}}
#brandSub{{font-size:8px;letter-spacing:1px;color:#65DCCB;}}
#eyebrow{{font-size:9px;font-weight:950;letter-spacing:1.7px;color:#53D8C6;}}
#muted{{color:#9BB3BD;font-size:11px;}}
#navButton{{text-align:left;padding:15px 16px;min-height:56px;border:1px solid #28586A;border-radius:15px;background:#0B2A3D;color:#D2E5DF;font-size:13px;font-weight:800;}}
#navButton:hover{{background:#176071;border-color:#39D8C2;color:#FFF0C2;}}
#navButton:checked{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #FFD166,stop:1 #E9A72B);border:2px solid #FFF0A8;color:#102B3C;font-weight:950;}}
#profileBox{{background:#123F50;border:1px solid #D99B2B;border-radius:15px;}}
#profileNick{{font-size:16px;font-weight:900;color:#FFF0C2;}}
#pageTitle{{font-size:28px;font-weight:950;color:#F8F0D8;letter-spacing:-.5px;}}
#statePill{{padding:9px 15px;border-radius:12px;background:#123D45;border:1px solid #238E82;color:#66E6D0;font-size:10px;font-weight:950;}}
#hero{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #0D5265,stop:0.52 #087F83,stop:1 #153C55);border:1px solid #D99B2B;border-radius:23px;}}
#heroTitle{{font-size:31px;font-weight:950;color:#FFF2CE;letter-spacing:-.5px;}}
#hero #muted{{color:#C5E7DF;font-size:12px;font-weight:600;}}
#heroStatus{{font-size:10px;font-weight:950;letter-spacing:1.2px;color:#FFD166;}}
#metricCard{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #15394C,stop:1 #102A3B);border:1px solid #31586A;border-radius:17px;}}
#metricCard:hover{{background:#17465A;border-color:#27CDBB;}}
#metricNumber{{font-size:34px;font-weight:950;color:#FFD166;}}
#sectionTitle{{font-size:18px;font-weight:900;color:#F8F0D8;}}
#textButton{{border:0;background:transparent;color:#55DCC8;font-weight:850;}}
#achievementCard,#settingsCard{{background:#102D40;border:1px solid #31586A;border-radius:17px;}}
#achievementCard:hover{{background:#153B4F;border-color:#29CBB9;}}
#achievementCard[unlocked="true"]{{background:#123E42;border:1px solid #D99B2B;}}
#cardTitle{{font-size:14px;font-weight:900;color:#FFF1D0;}}
#progressText{{font-size:10px;color:#FFD166;font-weight:900;}}
#statusTag{{font-size:8px;font-weight:950;letter-spacing:1px;color:#62DCC8;}}
QProgressBar{{background:#254D5D;border:1px solid #3B6C75;border-radius:7px;min-height:13px;}}
QProgressBar::chunk{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #14BFAE,stop:.55 #32DCC0,stop:1 #FFD166);border:1px solid #FFD166;border-radius:6px;}}
#collectionProgress{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #103C50,stop:1 #14535A);border:1px solid #D99B2B;border-radius:17px;}}
#collectionProgressText{{font-size:11px;font-weight:950;color:#FFD166;letter-spacing:.5px;}}
#collectionProgressBar{{min-height:15px;border-radius:7px;background:#09283B;border:1px solid #39717A;}}
#collectionProgressBar::chunk{{border-radius:6px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #13BFAE,stop:.55 #4AE0BD,stop:1 #FFD166);}}
QComboBox,QLineEdit,QSpinBox{{background:#0B2537;border:1px solid #365C6D;border-radius:11px;padding:11px 13px;color:#F4F0DF;selection-background-color:#087F83;}}
QComboBox:focus,QLineEdit:focus,QSpinBox:focus{{border:1px solid #35D5C1;}}
QComboBox::drop-down{{border:0;width:28px;}}
QPushButton{{background:#16485A;border:1px solid #2B7880;border-radius:11px;padding:10px 15px;color:#E7F5E9;font-weight:850;}}
QPushButton:hover{{background:#1B6370;border-color:#36D5C0;color:#FFFFFF;}}
QPushButton#primary{{background:#087F83;border:1px solid #FFD166;color:#FFF4D8;}}
QPushButton#primary:hover{{background:#0B9A96;}}
QPushButton#secondary{{background:#15384A;border:1px solid #D99B2B;color:#FFD166;}}
QTableWidget{{background:#0D293B;alternate-background-color:#123448;border:1px solid #31586A;border-radius:15px;gridline-color:#24495B;}}
QHeaderView::section{{background:#16495A;color:#FFE7A8;padding:12px;border:0;border-bottom:1px solid #D99B2B;font-size:9px;font-weight:950;}}
QTableWidget::item{{padding:9px;border-bottom:1px solid #24495B;color:#E6ECE4;}}
QTableWidget::item:selected{{background:#176C70;color:#FFFFFF;}}
QScrollArea{{border:0;background:transparent;}}
QCheckBox{{spacing:9px;color:#E8E8D9;font-weight:650;}}
QCheckBox::indicator{{width:19px;height:19px;border:1px solid #D99B2B;border-radius:5px;background:#0B2537;}}
QCheckBox::indicator:checked{{background:#26D6C1;border:1px solid #26D6C1;}}
#overlay{{background:#0D3447;border:2px solid #E9A72B;border-radius:19px;}}
#overlayTitle{{font-size:13px;font-weight:950;letter-spacing:1px;color:#FFF0C2;}}
#overlayLive{{font-size:9px;font-weight:950;color:#65E7D1;}}
#overlayNumber{{font-size:38px;font-weight:950;color:#FFD166;}}
#overlayItem{{font-size:12px;font-weight:800;color:#FFF8E6;}}
#toast{{background:#123D4B;border:2px solid #FFD166;border-radius:15px;padding:15px 20px;color:#FFF0C2;font-weight:950;}}
QToolTip{{background:#12384A;color:#FFF0C2;border:1px solid #FFD166;border-radius:8px;padding:6px;}}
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
