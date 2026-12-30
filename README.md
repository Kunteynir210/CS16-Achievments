# CS 1.6 Achievement Tracker

Windows desktop tracker for Counter-Strike 1.6. The tracking core reads the game's `qconsole.log` / `console.log` output. It does not inject into the game, read process memory, or install hooks.

## Visual direction — Aqua Dynasty
Deep teal surfaces, turquoise/aquamarine accents and metallic gold highlights, with restrained Egyptian-inspired motifs.

## Desktop GUI
The PySide6 interface is in `app.py` and uses `TrackerService` to keep SQLite and the tracking core off the GUI thread. It provides overview metrics, achievement progress, weapon statistics, session history and player/log settings.

## Install and launch
```powershell
py -m pip install -r requirements.txt
py app.py
```

Enter the in-game nickname exactly as it appears in CS 1.6. Leave the log path blank for automatic discovery. Launch CS 1.6 with `-condebug`.

## Core tests
```powershell
py -m unittest test_core test_extra test_scenarios test_final test_real
```

Database: `%APPDATA%\\AquaDynasty\\CS16Tracker\\stats.db`.

## Known limitations
- Standard console logs do not include event timestamps, so time-window achievements cannot be unlocked reliably from ordinary logs.
- The process monitor identifies CS 1.6 using the `-game cstrike` command-line argument.
- Some event patterns remain assumptions; see `CHANGES.md` and `API.md`.
