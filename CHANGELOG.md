# Djinn Bin v1.2

Switching apps keeps unfinished work available. On normal exit Djinn Bin clears recovery drafts, snips, pasted links, scan results, unpinned clipboard entries, unfinished Download Manager transfers and unsaved screen recordings. Save anything you want to keep before quitting. Existing drafts from older versions are subject to the same cleanup.

In **Settings → Sessions**, turn on **Remember previous sessions** to keep unfinished work between launches. For each app choose **Use global**, **Remember** or **Clear on exit**. Press **Save**. Recovery checkpoints are stored locally while you work. After a crash, reopen the affected app to recover its last checkpoint, even with session memory off.

Saved notes, exports, completed downloads, vaults, preferences, downloaded models, pinned clipboard items and game progress stay in place. Only one window can use a given installation at a time.

## Upgrade from v1.1

Close Djinn Bin and back up your installation. Copy main.py, aio_paths.py, aio_session.py and aio_settings.py from Files/AIO/System in the v1.2 ZIP into the same folder in your existing installation. Keep your apps and data folders. Open Djinn Bin and use + Add app to update the apps.

# Djinn Bin v1.1

## Games now have their own category

- Added Games to the default home screen before Extras. Newly installed games that request Games go straight there.
- On existing v1.0 layouts, move Djinn Pin, Djinn Solitaire and Slimeberg from Extras to Games once. Games already in custom categories stay where you put them.
- Raised the category limit from 10 to 11 so existing layouts have room for Games. Extras remains the default fallback on fresh installations.

## Installation

For a new installation, extract the full ZIP into a writable folder and follow START HERE.txt.

To update v1.0, close Djinn Bin and back up your installation. Copy the updated main.py and aio_settings.py into Files/AIO/System in your existing folder. Keep the existing apps, settings and saved files. Reopen Djinn Bin and use **+ Add app** for the [updated apps](https://github.com/Eastyeast/DjinnApps).

## Testing

Installed all three games in an isolated Linux copy of Djinn Bin. Verified the Games assignment, settings persistence and migration of a layout with two custom categories. Windows was not tested.
