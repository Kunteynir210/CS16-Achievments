# CS 1.6 Achievement Tracker

Windows desktop tracker for Counter-Strike 1.6. The tracking core reads the game's `qconsole.log` / `console.log` output and does not inject into the game, read process memory, or install hooks.

## Visual direction — Aqua Dynasty
Deep teal surfaces, turquoise/aquamarine accents and metallic gold highlights, with restrained Egyptian-inspired motifs.

## Current development bundle
The complete local source bundle currently contains the v6 tracking core and the first PySide6 GUI integration. The repository source sync is still in progress; do not treat this repository revision as a runnable release yet.

## Planned GUI pages
- Overview: kills, headshots, deaths, best streak and achievement progress.
- Achievements: all 20 core achievements and live progress.
- Weapon statistics and session history.
- Player nickname and optional explicit log path.

## Requirements
Python 3.10+, psutil and PySide6. Install from `requirements.txt` once the source bundle has been synced.

## Known core limitations
- Standard console logs do not include event timestamps, so time-window achievements cannot be unlocked reliably from ordinary logs.
- The process monitor identifies CS 1.6 using the `-game cstrike` command-line argument.
- Some event patterns remain assumptions; see `CHANGES.md` and `API.md`.
