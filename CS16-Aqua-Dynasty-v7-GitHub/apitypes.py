"""Структуры публичного API (обычные dict с типами)."""
from typing import Optional, TypedDict

class Stats(TypedDict):
    kills: int
    deaths: int
    teamkills: int
    hs: int
    streak: int
    current_streak: int
    sessions: int

class WeaponStats(TypedDict):
    kills: int
    headshots: int
    sessions: int

class Achievement(TypedDict):
    code: str
    name: str
    description: str
    category: str
    rarity: str
    version: int
    target: int
    progress: int
    available: bool
    unlocked: bool
    unlocked_at: Optional[float]
    legacy: bool

class Changes(TypedDict):
    events: list[dict]
    unlocked: list[dict]

class Session(TypedDict):
    id: int
    started: float
    source: str

class SessionSummary(Session):
    ended: Optional[float]
    interrupted: bool
    kills: int
    deaths: int
    headshots: int

class Status(TypedDict):
    logs: dict[str, str]  # путь: ok / waiting / locked
    session: Optional[Session]
