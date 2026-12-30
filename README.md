# CS 1.6 Achievement Tracker

Desktop tracker for Counter-Strike 1.6 statistics and achievements.

## Visual direction — Aqua Dynasty
- Deep teal surfaces, turquoise/aquamarine accents, metallic gold highlights.
- Subtle Egyptian-inspired geometry and emblem language.
- Built as a readable desktop application, not a browser dashboard.

## Current status
The first GUI prototype is being developed separately from the tracking core.
The core integration will be connected after the v6 source archive is available in this working conversation.

## Run
```bash
python -m pip install -r requirements.txt
python app.py
```

## Safety and integration
The tracker is designed to consume the game's `qconsole.log` output. It does not inject into the game, read process memory, or install game hooks.
