"""Определения и расчёт достижений. Новое достижение = строка в DEFS (и метрика, если нужна).
Прогресс выводится из истории в SQLite, факт получения хранится отдельно (таблица unlocked).
id не менять никогда; при изменении условия увеличивать version (полученное остаётся)."""
import time
from typing import NamedTuple

class A(NamedTuple):
    id: str
    name: str
    metric: str
    target: int
    category: str
    rarity: str
    description: str
    version: int = 1

C, U, R, E, L, M, X = "common", "uncommon", "rare", "epic", "legendary", "mythic", "transcendent"
DEFS = [
    A("first","Первый контакт","kills",1,"total",C,"Первое убийство"),
    A("k100","Начало пути","kills",100,"total",C,"100 убийств"),
    A("k1000","Ветеран","kills",1000,"total",U,"1000 убийств"),
    A("k5000","Легенда","kills",5000,"total",L,"5000 убийств"),
    A("hs50","В яблочко","hs",50,"headshot",C,"50 хедшотов"),
    A("hs100","Хладнокровный","hs",100,"headshot",U,"100 хедшотов"),
    A("awp_hs","Снайперская точность","awp_hs",10,"headshot",R,"10 хедшотов из AWP"),
    A("deagle_hs","Без лишних слов","deagle_hs",5,"headshot",C,"5 хедшотов из Desert Eagle"),
    A("ak","Калашников","ak47",100,"weapon",U,"100 убийств из AK-47"),
    A("m4","Контроль отдачи","m4a1",100,"weapon",U,"100 убийств из M4A1"),
    A("awp","Один выстрел","awp",50,"weapon",R,"50 убийств из AWP"),
    A("deagle","Дигл решает","deagle",50,"weapon",U,"50 убийств из Desert Eagle"),
    A("knife","Холодное оружие","knife",10,"weapon",R,"10 убийств ножом"),
    A("double","Двойной удар","w5s",2,"timed",C,"2 убийства за 5 секунд"),
    A("triple","Тройное убийство","w10s",3,"timed",U,"3 убийства за 10 секунд"),
    A("streak5","Неудержимый","streak",5,"streak",C,"5 убийств без смерти"),
    A("ultra","Ультракилл","w20s",5,"timed",E,"5 убийств за 20 секунд"),
    A("streak10","Машина","streak",10,"streak",R,"10 убийств без смерти"),
    A("regular","Постоянный игрок","sessions",50,"session",R,"50 игровых сессий"),
    A("universal","Универсал","universal",5,"weapon",E,"По 10 убийств из 5 видов оружия"),
    A("pistols","Пистолетный король","pistols",100,"weapon",R,"100 убийств из пистолетов"),
    A("grenade","Пиротехник","grenade",25,"weapon",R,"25 убийств гранатами"),
    A("knife25","Последний аргумент","knife",25,"weapon",E,"25 убийств ножом"),
    A("arsenal","Оружейный мастер","universal",10,"weapon",L,"По 10 убийств из 10 видов оружия"),
    A("streak25","Неубиваемый","streak",25,"streak",L,"25 убийств без смерти"),
    A("hs_row10","Контрольная точка","hs_row",10,"headshot",L,"10 убийств в голову подряд"),
    A("flash","Молниеносный","w5s",3,"timed",R,"3 убийства за 5 секунд"),
    A("harvest","Кровавая жатва","session_kills",50,"session",E,"50 убийств за сессию"),
    A("phoenix","Феникс","phoenix",5,"streak",E,"5 убийств подряд после смерти"),
    A("long_road","Долгая дорога","hours",100,"session",M,"100 часов в игре"),
    A("stubborn","Упрямый","stubborn",10,"session",E,"10 убийств после 10 смертей за сессию"),
    A("revenge","Реванш","revenge",10,"rivalry",R,"10 раз отомстить последнему убийце"),
    A("comeback","Возвращение","comeback",1,"session",M,"Вернуться после 30 дней перерыва"),
]
PISTOLS = ("glock18", "usp", "deagle", "p228", "fiveseven", "elite")

def max_in_window(times, seconds):
    times, left, best = sorted(times), 0, 0
    for right, t in enumerate(times):
        while t - times[left] > seconds:
            left += 1
        best = max(best, right - left + 1)
    return best

class AchievementManager:
    DEFS = DEFS

    def __init__(self, dbm):
        self.db = dbm.db

    def metrics(self):
        s = dict(kills=0, deaths=0, teamkills=0, hs=0, streak=0, current_streak=0,
                 hs_row=0, session_kills=0, phoenix=0, stubborn=0, revenge=0)
        weapons, times, prev = {}, {}, object()
        for session, at, kind, w, hs, killer, victim in self.db.execute(
                "SELECT session,event_time,type,weapon,hs,killer,victim FROM events ORDER BY rowid"):
            if session != prev:
                prev, s["current_streak"] = session, 0
                row = skills = sdeaths = after = 0
                died, nemesis = False, None
            if kind == "death":
                s["deaths"] += 1
                sdeaths += 1
                s["current_streak"] = row = 0
                died, nemesis = True, killer or nemesis
            elif kind == "teamkill":
                s["teamkills"] += 1
            else:
                s["kills"] += 1
                s["hs"] += hs
                s["current_streak"] += 1
                s["streak"] = max(s["streak"], s["current_streak"])
                row = row + 1 if hs else 0
                s["hs_row"] = max(s["hs_row"], row)
                if died:
                    s["phoenix"] = max(s["phoenix"], s["current_streak"])
                if nemesis and victim == nemesis:
                    s["revenge"] += 1
                    nemesis = None
                if session is not None:
                    skills += 1
                    s["session_kills"] = max(s["session_kills"], skills)
                    if sdeaths >= 10:
                        after += 1
                        s["stubborn"] = max(s["stubborn"], after)
                item = weapons.setdefault(w, dict(kills=0, headshots=0, sessions=set()))
                item["kills"] += 1
                item["headshots"] += hs
                if session is not None:
                    item["sessions"].add(session)
                if at is not None:  # окна только по настоящему времени события
                    times.setdefault(session, []).append(at)
        cur = self.db.execute("SELECT id FROM sessions WHERE ended IS NULL").fetchone()
        if cur and cur[0] != prev:
            s["current_streak"] = 0
        for name, sec in (("w5s", 5), ("w10s", 10), ("w20s", 20)):
            s[name] = max((max_in_window(t, sec) for t in times.values()), default=None)
        for w in ("ak47", "m4a1", "awp", "deagle", "knife", "grenade"):
            s[w] = weapons.get(w, {}).get("kills", 0)
        for w in ("awp", "deagle"):
            s[w + "_hs"] = weapons.get(w, {}).get("headshots", 0)
        s["pistols"] = sum(weapons.get(w, {}).get("kills", 0) for w in PISTOLS)
        s["universal"] = sum(v["kills"] >= 10 for k, v in weapons.items() if k != "unknown")
        for item in weapons.values():
            item["sessions"] = len(item["sessions"])
        self._session_metrics(s)
        return s, weapons

    def _session_metrics(self, s):
        rows = self.db.execute("SELECT source,started,ended,interrupted FROM sessions "
                               "ORDER BY started").fetchall()
        s["sessions"] = len(rows)
        if not rows:
            s["session_kills"] = s["stubborn"] = None
        game = [r for r in rows if r[0] == "game"]
        s["hours"] = s["comeback"] = None
        if not game:
            return
        s["hours"] = int(sum(e - a for _, a, e, x in game if e and not x) // 3600)
        s["comeback"] = 0
        for (_, _, end, lost), (source, start, stop, _) in zip(rows, rows[1:]):
            if source == "game" and end and not lost and start - end >= 30 * 86400:
                # строки, накопленные без трекера, означают, что перерыв мог быть не настоящим
                if not self.db.execute(
                        "SELECT 1 FROM events WHERE session IS NULL AND seen_at>? AND seen_at<=?",
                        (end, stop or time.time())).fetchone():
                    s["comeback"] = 1

    def list(self):
        stats, _ = self.metrics()
        done = {r[0]: r[1:] for r in self.db.execute("SELECT code,at,legacy FROM unlocked")}
        return [dict(code=a.id, name=a.name, description=a.description, category=a.category,
                     rarity=a.rarity, version=a.version, target=a.target,
                     available=stats[a.metric] is not None,
                     progress=a.target if a.id in done else min(stats[a.metric] or 0, a.target),
                     unlocked=a.id in done, unlocked_at=done.get(a.id, (None,))[0],
                     legacy=bool(done.get(a.id, (0, 0))[1])) for a in self.DEFS]

    def unlock(self):
        new = []
        for a in self.list():
            if not a["unlocked"] and a["available"] and a["progress"] >= a["target"]:
                self.db.execute("INSERT INTO unlocked(code,at,version) VALUES(?,?,?)",
                                (a["code"], time.time(), a["version"]))
                new.append(dict(code=a["code"], name=a["name"]))
        return new
