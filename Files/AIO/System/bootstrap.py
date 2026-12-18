"""Set up Djinn Bin's private core environment; no dependencies are bundled."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys

SYSTEM = Path(__file__).resolve().parent
ROOT = SYSTEM.parents[2]
CORE = ROOT / ".djinn-runtime"
REQUIREMENTS = ROOT / "Files" / "Docs" / "requirements.txt"
WINDOWS = os.name == "nt"


def prepare():
    if sys.version_info[:2] != (3, 12):
        raise RuntimeError("Install Python 3.12 (with Tkinter, pip and venv).")
    try:
        import tkinter
        import venv
        import ensurepip
    except ImportError as exc:
        raise RuntimeError("Python 3.12 needs Tkinter, venv and ensurepip. See START HERE.txt.") from exc

    python = CORE / ("Scripts/python.exe" if WINDOWS else "bin/python")
    marker = CORE / ".djinn-requirements"
    signature = hashlib.sha256(REQUIREMENTS.read_bytes() + str(ROOT).encode("utf-8")).hexdigest()
    if CORE.exists() and (CORE.is_symlink() or not CORE.is_dir()):
        raise RuntimeError("The .djinn-runtime path is not a regular directory.")
    if marker.is_file() and marker.read_text(encoding="ascii") == signature and python.is_file():
        probe = subprocess.run([str(python), "-c", "import tkinter, pip, customtkinter, PIL, tkinterdnd2"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if probe.returncode == 0:
            return python

    if marker.is_file():
        # venvs are not portable. Do not silently delete an existing environment.
        if marker.read_text(encoding="ascii") != signature:
            marker.unlink()
            # Re-running venv updates its scripts at the current location.
    print("Preparing Djinn Bin. The first launch needs internet access.", flush=True)
    subprocess.run([sys.executable, "-m", "venv", str(CORE)], check=True)
    subprocess.run([str(python), "-m", "pip", "--disable-pip-version-check", "install",
                    "--only-binary=:all:", "-r", str(REQUIREMENTS)], check=True)
    subprocess.run([str(python), "-c", "import tkinter, pip, customtkinter, PIL, tkinterdnd2"], check=True)
    marker.write_text(signature, encoding="ascii")
    return python


def main():
    phase = "setup"
    try:
        python = prepare()
        if sys.argv[1:] == ["--setup-only"]:
            print("Setup complete. Run the Djinn Bin launcher to open the app.", flush=True)
            return 0
        phase = "startup"
        # Do not use app venvs (venv and venvs/), which can be deleted with apps.
        if WINDOWS:
            # Keep the console attached so a failed GUI import or startup is
            # visible. The batch launcher pauses on failure, but closes normally
            # when the GUI exits. Do not silently detach with pythonw.exe.
            print("Opening Djinn Bin. Leave this command window open while using the app.",
                  flush=True)
            subprocess.run([str(python), str(SYSTEM / "main.py")],
                           cwd=ROOT, check=True)
        else:
            os.chdir(ROOT)
            os.execv(str(python), [str(python), str(SYSTEM / "main.py")])
        return 0
    except (OSError, RuntimeError, subprocess.CalledProcessError, UnicodeError) as exc:
        message = f"Djinn Bin {phase} failed: {exc}\nSee START HERE.txt."
        if phase == "setup":
            message += " If setup is damaged, delete only .djinn-runtime and retry."
        print(message, file=sys.stderr)
        if not WINDOWS:
            try:
                from tkinter import messagebox
                messagebox.showerror("Djinn Bin", message)
            except Exception:
                pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
