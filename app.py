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
    # Bright Egyptian palette: turquoise, lapis, sun-gold and warm papyrus.
    'bg':'#F5E7C5', 'panel':'#FFF5DC', 'panel2':'#D8F4EB', 'panel3':'#BDE9DE',
    'teal':'#087F83', 'aqua':'#13B8B0', 'gold':'#E69B18', 'gold2':'#FFC83D',
    'text':'#173B50', 'muted':'#547487', 'line':'#E6C36D', 'red':'#D85D45',
}
RARITY = {'common':('ОБЫЧНОЕ','#7D9B91'), 'rare':('РЕДКОЕ','#42C6B3'),
          'epic':('ЭПИЧЕСКОЕ','#C5A04B'), 'legendary':('ЛЕГЕНДАРНОЕ','#E5C978')}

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
        super().__init__(); self.setObjectName('achievementCard'); self.setProperty('unlocked',data.get('unlocked',False))
        lay=QHBoxLayout(self); lay.setContentsMargins(14,13,14,13); lay.setSpacing(13)
        icon=QLabel(); icon.setFixedSize(72,72); icon.setPixmap(svg_pixmap(ROOT/'assets'/'achievements'/f"{data['code']}.svg",72)); lay.addWidget(icon)
        col=QVBoxLayout(); col.setSpacing(5)
        top=QHBoxLayout(); name=QLabel(data['name']); name.setObjectName('cardTitle'); top.addWidget(name); top.addStretch()
        rarity, color=RARITY.get(data.get('rarity','common'),RARITY['common'])
        tag=QLabel(rarity); tag.setStyleSheet(f'color:{color};font-size:9px;font-weight:800;letter-spacing:1px;'); top.addWidget(tag); col.addLayout(top)
        desc=QLabel(data.get('description','')); desc.setObjectName('muted'); desc.setWordWrap(True); col.addWidget(desc)
        bottom=QHBoxLayout(); self.progress=QLabel(); self.progress.setObjectName('progressText'); bottom.addWidget(self.progress); bottom.addStretch()
        self.status=QLabel(); self.status.setObjectName('statusTag'); bottom.addWidget(self.status); col.addLayout(bottom)
        bar=QProgressBar(); bar.setTextVisible(False); bar.setFixedHeight(5); bar.setRange(0,100); bar.setObjectName('achievementProgress'); col.addWidget(bar)
        progress=int(data.get('progress') or 0); target=max(1,int(data.get('target') or 1)); pct=min(100,int(progress/target*100))
        bar.setValue(100 if data.get('unlocked') else pct); self.progress.setText(f"{min(progress,target):,} / {target:,}")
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
        self.setWindowTitle('CS 1.6 Achievement Tracker — Aqua Dynasty'); self.setMinimumSize(1080,700); self.resize(1380,860)
        self.setStyleSheet(STYLE); self.setWindowIcon(QIcon(str(ROOT/'assets'/'app.svg')))
        base=QWidget(); self.setCentralWidget(base); root=QHBoxLayout(base); root.setContentsMargins(0,0,0,0); root.setSpacing(0)
        side=QFrame(); side.setObjectName('sidebar'); side.setFixedWidth(226); sl=QVBoxLayout(side); sl.setContentsMargins(18,24,18,18); sl.setSpacing(8)
        brand=QHBoxLayout(); mark=QLabel('𓆣'); mark.setObjectName('brandMark'); brand.addWidget(mark)
        names=QVBoxLayout(); nm=QLabel('AQUA DYNASTY'); nm.setObjectName('brand'); sub=QLabel('CS 1.6 ACHIEVEMENT TRACKER'); sub.setObjectName('brandSub'); names.addWidget(nm); names.addWidget(sub); brand.addLayout(names); sl.addLayout(brand)
        sl.addSpacing(28); cap=QLabel('МЕНЮ'); cap.setObjectName('eyebrow'); sl.addWidget(cap)
        self.nav=[]; self.stack=QStackedWidget()
        for i,(label,ico) in enumerate([('Обзор','◈'),('Достижения','✥'),('Статистика','⌁'),('Сессии','◷'),('Настройки','⚙')]):
            b=QPushButton(f'{ico}   {label}'); b.setObjectName('navButton'); b.setCheckable(True); b.clicked.connect(lambda checked=False,n=i:self.navigate(n)); sl.addWidget(b); self.nav.append(b)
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
        scarab=QLabel('𓆣'); scarab.setStyleSheet('font-size:108px;color:#C5A04B;padding:8px 26px;'); hl.addWidget(scarab); l.addWidget(hero)
        grid=QGridLayout(); grid.setSpacing(12); self.metricLabels={}
        for idx,(key,title,unit) in enumerate([('kills','Убийства','ВСЕГО'),('hs','Хедшоты','ТОЧНЫХ ПОПАДАНИЙ'),('deaths','Смерти','ЗА ВСЁ ВРЕМЯ'),('streak','Лучшая серия','БЕЗ СМЕРТИ')]):
            card=QFrame(); card.setObjectName('metricCard'); v=QVBoxLayout(card); v.setContentsMargins(17,15,17,15)
            t=QLabel(title.upper()); t.setObjectName('eyebrow'); v.addWidget(t); num=QLabel('—'); num.setObjectName('metricNumber'); v.addWidget(num); u=QLabel(unit); u.setObjectName('muted'); v.addWidget(u); self.metricLabels[key]=num; grid.addWidget(card,idx//2,idx%2)
        l.addLayout(grid)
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
        got=sum(bool(a.get('unlocked')) for a in self.achievements); self.achSummary.setText(f'ОТКРЫТО {got} ИЗ {len(self.achievements)} · {len(self.achievements)-got} В КОЛЛЕКЦИИ')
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
QDialog{{background:{C['bg']};}}
#sidebar{{background:#0D5265;border-right:3px solid {C['gold2']};}}
#brandMark{{font-size:36px;color:{C['gold2']};min-width:44px;}}
#brand{{font-size:15px;font-weight:950;letter-spacing:1.2px;color:#FFF0B7;}}
#brandSub{{font-size:8px;letter-spacing:1px;color:#BCEFE4;}}
#eyebrow{{font-size:9px;font-weight:900;letter-spacing:1.5px;color:#087F83;}}
#muted{{color:{C['muted']};font-size:11px;}}
#navButton{{text-align:left;padding:13px 15px;border:2px solid transparent;border-radius:16px;background:transparent;color:#E4F8EF;font-weight:750;}}
#navButton:hover{{background:#14758A;border-color:#42D5C2;color:#FFF4C7;}}
#navButton:checked{{background:#FFC83D;border:2px solid #FFE28A;color:#17445A;}}
#profileBox{{background:#0B7180;border:2px solid #F5C34D;border-radius:20px;}}
#profileNick{{font-size:16px;font-weight:900;color:#FFF0B7;}}
#pageTitle{{font-size:27px;font-weight:950;color:#123F55;}}
#statePill{{padding:9px 15px;border-radius:18px;background:#D5F5E9;border:1px solid #70D3BC;color:#087F83;font-size:10px;font-weight:900;}}
#hero{{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #0E8C91,stop:0.48 #13B8B0,stop:1 #F4B832);border:3px solid #E5A526;border-radius:28px;}}
#heroTitle{{font-size:30px;font-weight:950;color:#FFF4D1;}}
#hero #muted{{color:#E8FFF5;font-size:12px;font-weight:600;}}
#heroStatus{{font-size:10px;font-weight:950;letter-spacing:1px;color:#FFF0A8;}}
#metricCard,#achievementCard,#settingsCard{{background:{C['panel']};border:2px solid #E7C66F;border-radius:22px;}}
#metricCard:hover,#achievementCard:hover{{background:#FFF9E9;border-color:#12AFA9;}}
#metricNumber{{font-size:32px;font-weight:950;color:#D98A08;}}
#sectionTitle{{font-size:18px;font-weight:900;color:#17445A;}}
#textButton{{border:0;background:transparent;color:#078B8A;font-weight:850;}}
#achievementCard[unlocked="true"]{{background:#D9F5D9;border:2px solid #E9A927;}}
#cardTitle{{font-size:14px;font-weight:900;color:#173B50;}}
#progressText{{font-size:10px;color:#B87508;font-weight:900;}}
#statusTag{{font-size:8px;font-weight:950;letter-spacing:1px;color:#087F83;}}
QProgressBar{{background:#CDE8D9;border:1px solid #A8D8C3;border-radius:8px;}}
QProgressBar::chunk{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #12B8B0,stop:1 #FFC83D);border-radius:8px;}}
QComboBox,QLineEdit,QSpinBox{{background:#FFFBEE;border:2px solid #E7C66F;border-radius:15px;padding:10px 13px;color:#173B50;selection-background-color:#13B8B0;}}
QComboBox:focus,QLineEdit:focus,QSpinBox:focus{{border:2px solid #0AA9A5;}}
QComboBox::drop-down{{border:0;width:28px;border-top-right-radius:13px;border-bottom-right-radius:13px;}}
QPushButton{{background:#D8F4EB;border:2px solid #A5DCCB;border-radius:16px;padding:10px 16px;color:#17445A;font-weight:850;}}
QPushButton:hover{{background:#B8EEE0;border-color:#0CAAA5;color:#075F6A;}}
QPushButton#primary{{background:#0B9290;border:2px solid #FFC83D;color:#FFF9E8;}}
QPushButton#primary:hover{{background:#0BAEAA;}}
QPushButton#secondary{{background:#FFF0C5;border:2px solid #E8B83D;color:#81510B;}}
QTableWidget{{background:#FFF8E6;alternate-background-color:#E6F6E9;border:2px solid #E7C66F;border-radius:18px;gridline-color:#EBD9A9;}}
QHeaderView::section{{background:#0D7180;color:#FFF0B7;padding:12px;border:0;border-bottom:2px solid #E8B83D;font-size:9px;font-weight:950;}}
QTableWidget::item{{padding:9px;border-bottom:1px solid #EBD9A9;}}
QTableWidget::item:selected{{background:#B8EEE0;color:#123F55;}}
QScrollArea{{border:0;background:transparent;}}
QCheckBox{{spacing:9px;color:{C['text']};font-weight:650;}}
QCheckBox::indicator{{width:19px;height:19px;border:2px solid #D6A52C;border-radius:6px;background:#FFFBEE;}}
QCheckBox::indicator:checked{{background:#13B8B0;border:2px solid #087F83;}}
#overlay{{background:#0D7180;border:3px solid #FFC83D;border-radius:24px;}}
#overlayTitle{{font-size:13px;font-weight:950;letter-spacing:1px;color:#FFF0B7;}}
#overlayLive{{font-size:9px;font-weight:950;color:#7DFFE5;}}
#overlayNumber{{font-size:36px;font-weight:950;color:#FFC83D;}}
#overlayItem{{font-size:12px;font-weight:800;color:#FFF8E6;}}
#toast{{background:#FFF0C5;border:3px solid #E6A51C;border-radius:20px;padding:15px 20px;color:#17445A;font-weight:950;}}
QToolTip{{background:#FFF4D6;color:#173B50;border:2px solid #E6A51C;border-radius:10px;padding:6px;}}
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
