# Djinn Bin v1.2

[What changed in v1.2](CHANGELOG.md)

<p align="center"><img src="Files/AIO/Icons/DjinnBin.png" width="160" alt="Djinn Bin logo"></p>

Djinn Bin is an open-source desktop platform for installing and running independently packaged `.djinn` apps. Start with the tools you need, then add more without reinstalling the main program.

**[Download Djinn Bin (source ZIP)](https://github.com/Eastyeast/DjinnBin/archive/refs/heads/main.zip)**

- Browse [40 public apps](https://github.com/Eastyeast/DjinnApps), grouped by installation difficulty and Games.
- [Create your own apps](https://github.com/Eastyeast/DjinnTemplate) using AI and the Djinn template.

## Sessions

Switching apps keeps unfinished work available. On normal exit Djinn Bin clears recovery drafts, snips, pasted links, scan results, unpinned clipboard entries, unfinished Download Manager transfers and unsaved screen recordings. Save anything you want to keep before quitting. Existing drafts from older versions are subject to the same cleanup.

In **Settings → Sessions**, turn on **Remember previous sessions** to keep unfinished work between launches. For each app choose **Use global**, **Remember** or **Clear on exit**. Press **Save**. Recovery checkpoints are stored locally while you work. After a crash, reopen the affected app to recover its last checkpoint, even with session memory off.

Saved notes, exports, completed downloads, vaults, preferences, downloaded models, pinned clipboard items and game progress stay in place. Only one window can use a given installation at a time.

## Features

- Add, update and remove apps individually, or select multiple files or a folder to add apps.
- Organize apps into categories and favorites, with alphabetical ordering.
- Send compatible files between apps that support it.
- Automatically install declared Python packages with download progress and a Stop button.
- Create custom apps using the template and checker.

Djinn files use the [Enhanced Djinn format](https://github.com/Eastyeast/DjinnTemplate/blob/main/ENHANCED_FORMAT.txt): a versioned archive with an integrity hash. Integrity checking detects corruption; it does not establish who wrote an app or make it a sandbox. Only install apps you trust.

## Screenshots

**Home screen** — categories, installed apps and favorites.

![Djinn Bin home screen](Screenshots/home.png)

**Calculator** — an app running inside Djinn Bin.

![Calculator in Djinn Bin](Screenshots/calculator.png)

**Add app** — review an app's requirements before installing it.

![Djinn Bin Add app screen](Screenshots/add-app.png)

## Supported systems

Djinn Bin has been tested on Windows and Ubuntu. Not every app feature has been tested on every operating system. Other Linux distributions may require manual setup. No macOS support is claimed.

## Quick start

Download the source ZIP above, then extract the entire archive into a writable folder and keep its contents together.

### Windows

1. Open the extracted **DjinnBin** folder in File Explorer.
2. Double-click **Djinn Bin.bat** (Windows Batch File; it may appear as **Djinn Bin** if extensions are hidden).
3. If Python is missing, agree to install it using Windows Package Manager (Winget).
4. Wait for setup to finish. The launcher will open Djinn Bin automatically. Keep the command window open while using Djinn Bin.

**Every time you want to open Djinn Bin, double-click the same Djinn Bin.bat file.** You can also create a normal Windows shortcut to that file. There is no separate setup program to run.

If the window does not open, the launcher keeps the error visible. To start it from a terminal, open the extracted folder in File Explorer, type `cmd` in the address bar, press Enter, then run:

```bat
"Djinn Bin.bat"
```

If setup completed but the launcher still fails, you can also try running the app directly from that same Command Prompt:

```bat
".djinn-runtime\Scripts\python.exe" "Files\AIO\System\main.py"
```

This direct command requires setup to have completed successfully.

### Linux

1. Run **Djinn Bin.sh**, or open a terminal in the extracted folder and run:

   ```sh
   bash "Djinn Bin.sh"
   ```

2. If Python is missing, the launcher can install the required packages on Ubuntu 24.04, compatible derivatives, and apt-based systems with the required Python 3.12 packages available. Approve the installation and enter your administrator password if requested.

On other Linux distributions, install the required Python components manually first. Djinn Bin opens after setup; run the same launcher whenever you want to open it again.

**Internet access is required for initial setup.** Later launches reuse the installed environment. After setup, apps that do not need online services or further downloads can run offline.

## Manual installation (if automatic setup is unavailable)

Djinn Bin needs **Python 3.12**, Tkinter (Tcl/Tk), and Python's `venv` and `ensurepip` modules. Pip is installed into Djinn Bin's private environment automatically; a separate system-wide pip installation or exact pip version is not required.

### Windows

- Download a Python 3.12 Windows installer from [python.org](https://www.python.org/downloads/windows/). Choose the installer for your computer.
- Keep **pip**, **Tcl/Tk and IDLE**, and the Python launcher enabled. If Python 3.12 is already installed but missing a component, open its installer and choose Modify or Repair.
- Double-click **Djinn Bin.bat** again.

If Winget is available, you can also install Python from a terminal:

```bat
winget install --id Python.Python.3.12 --exact --source winget --scope user
```

### Linux (Ubuntu 24.04)

Open a terminal and run:

```sh
sudo apt update
sudo apt install python3.12 python3-tk python3.12-venv
```

Then run **Djinn Bin.sh**. On other distributions use their package manager or official installation instructions for Python 3.12 with Tkinter and venv/ensurepip. Do not replace or change your system's default Python.

## Creating apps with AI

Use [DjinnTemplate](https://github.com/Eastyeast/DjinnTemplate) to create your own .djinn apps. Ask your AI to double-check (or triple-check) its app against all 20 rules and run the included checker. AI can make mistakes even when the checker passes. Some rules cannot be fully tested by AI; manually test those on your own system.

## Apps

The launcher automatically installs CustomTkinter, Pillow, tkinterdnd2 and their required dependencies into the local `.djinn-runtime` environment. No additional core software needs to be downloaded manually.

1. Download an app from [DjinnApps](https://github.com/Eastyeast/DjinnApps).
2. Open Djinn Bin and press **+ Add app**.
3. Select one or more downloaded .djinn files, or a folder of apps.
4. Review each app's requirements, then add it. Complete any additional setup steps shown.

Some apps need additional Python packages, Python or pip in a separate environment, tools or AI models; others only need Djinn Bin's core runtime. The Add app screen explains those requirements. Difficulty describes installation complexity, not how difficult an app is to use.

A backup copy of the installation and startup instructions is included in [START HERE.txt](START%20HERE.txt).

## License and credits

Project-owned code: [GPL-3.0-only](LICENSE). Third-party credits: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). No Python runtime, external programs or model weights are bundled.
