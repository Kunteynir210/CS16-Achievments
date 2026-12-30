# CS 1.6 Achievement Tracker — Aqua Dynasty GUI

Desktop GUI for the v7 tracker core. The core remains the source of truth; the GUI uses `TrackerService` and never accesses SQLite directly.

## Run on Windows 10/11

1. Install Python 3.10+ (64-bit).
2. Extract the complete archive to a normal folder.
3. Open CMD in that folder and run:

   ```bat
   py -3 -m pip install -r requirements.txt
   py -3 app.py
   ```

4. Enter the exact player nickname used in `qconsole.log`. Leave the log path blank for automatic discovery, or select `qconsole.log` manually.
5. Start CS 1.6 with `-condebug` enabled. Do not type `condebug` in the console as that toggles logging.

## Controls

- **F10** — toggle the compact achievement overlay. A Windows global hotkey is registered when available.
- **F11** — toggle full-screen mode for the main application.
- The overlay is a separate always-on-top window. It is expected to work best with windowed or borderless CS 1.6. Exclusive fullscreen may cover it; this is a Windows/DirectX limitation.

## Included

- Overview dashboard, 33-achievement collection, weapon statistics, session history and settings.
- 33 individual SVG achievement emblems in a consistent Aqua Dynasty visual language.
- Original unlock chime (can be disabled in Settings).
- Local SQLite progress; no cloud, server or network upload.

## Build an EXE

Run `build_exe.bat` on Windows. The build output is placed in `dist/CS16 Achievement Tracker/`. The command uses PyInstaller and bundles the Qt runtime and `assets` folder.

## Notes

- GUI source: `app.py`.
- Core source: `core.py`, `achievements.py`, `logio.py`, `storage.py`, `monitor.py`, `service.py`, `apitypes.py`.
- The app currently requires Windows for the global F10 hotkey. If registration is unavailable, the fallback shortcut works while the main app has focus.
- The overlay does not inject into CS 1.6 or read game memory.
