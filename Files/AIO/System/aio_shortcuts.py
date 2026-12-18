"""Optional menu shortcuts. Djinn Bin works without them: they only add a Start menu /
Desktop shortcut (Windows) or an Activities entry (Linux), and can be removed again."""
import hashlib
import os
import subprocess
import sys
from pathlib import Path

from aio_paths import AIO_ROOT

NAME = "Djinn Bin"
ICONS = AIO_ROOT / "Files" / "AIO" / "Icons"
WIN = sys.platform.startswith("win")
DESKTOP_FILE = Path.home() / ".local" / "share" / "applications" / "djinn-bin.desktop"

_PS_ADD = (
    "$ws = New-Object -ComObject WScript.Shell\n"
    "foreach ($d in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {\n"
    "  $s = $ws.CreateShortcut((Join-Path $d ($env:DJ_NAME + '.lnk')))\n"
    "  $s.TargetPath = $env:DJ_TARGET\n"
    "  $s.Arguments = '\"' + $env:DJ_ARGS + '\"'\n"
    "  $s.WorkingDirectory = $env:DJ_WORK\n"
    "  if ($env:DJ_ICON) { $s.IconLocation = $env:DJ_ICON }\n"
    "  $s.Save()\n}\n")
_PS_REMOVE = (
    "foreach ($d in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {\n"
    "  Remove-Item -LiteralPath (Join-Path $d ($env:DJ_NAME + '.lnk')) -ErrorAction SilentlyContinue\n}\n")


def _powershell(code, **env):
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", code],
                          env=dict(os.environ, DJ_NAME=NAME, **env), capture_output=True,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode == 0


def _icon():
    """DjinnBin.ico for Windows, DjinnBin.png for Linux (made from the .ico when only that exists)."""
    ico, png = ICONS / "DjinnBin.ico", ICONS / "DjinnBin.png"
    if WIN:
        return ico if ico.is_file() else None
    if not png.is_file() and ico.is_file():
        try:
            from PIL import Image
            im = Image.open(ico)
            try:
                im = im.ico.getimage(max(im.ico.sizes()))
            except Exception:  # noqa: BLE001
                pass
            im.convert("RGBA").save(png)
        except Exception:  # noqa: BLE001
            pass
    return png if png.is_file() else None


def _entries():
    """Every Linux menu entry called Djinn Bin, including ones left by older copies."""
    found = []
    for path in DESKTOP_FILE.parent.glob("*.desktop"):
        try:
            if f"Name={NAME}" in path.read_text(encoding="utf-8").splitlines():
                found.append(path)
        except (OSError, UnicodeDecodeError):
            pass
    return found


def _menu_icon(icon):
    """Linux remembers icons by file name, so name the copy after its contents."""
    if icon is None:
        return None
    data = icon.read_bytes()
    copy = ICONS / f"menu-{hashlib.md5(data).hexdigest()[:8]}.png"
    for old in ICONS.glob("menu-*.png"):
        if old != copy:
            old.unlink()
    copy.write_bytes(data)
    return copy


def refresh():
    """Linux: if Djinn Bin is already in the menu, point the entry at this copy."""
    if not WIN and _entries():
        add()


def add():
    """Add the menu entry. Returns (ok, message)."""
    icon = _icon()
    try:
        if WIN:
            python = AIO_ROOT / ".djinn-runtime" / "Scripts" / "pythonw.exe"
            ok = _powershell(_PS_ADD, DJ_TARGET=str(python),
                             DJ_ARGS=str(AIO_ROOT / "Files" / "AIO" / "System" / "main.py"),
                             DJ_WORK=str(AIO_ROOT), DJ_ICON=str(icon or ""))
            return ok, ("Added to the Start menu and Desktop." if ok else "Could not make the shortcut.")
        icon = _menu_icon(icon)
        for old in _entries():
            if old != DESKTOP_FILE:
                old.unlink()
        launcher = AIO_ROOT / "Djinn Bin.sh"
        lines = ["[Desktop Entry]", "Type=Application", f"Name={NAME}", f"Comment={NAME}",
                 f'Exec="{launcher}"', f"Path={AIO_ROOT}", "Terminal=false", "Categories=Utility;",
                 "StartupWMClass=Djinnbin"]
        if icon:
            lines.insert(5, f"Icon={icon}")
        DESKTOP_FILE.parent.mkdir(parents=True, exist_ok=True)
        DESKTOP_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
        DESKTOP_FILE.chmod(0o755)
        return True, "Added to Activities. If it isn't listed yet, log out and back in."
    except Exception as exc:  # noqa: BLE001
        return False, f"Could not add it: {exc}"


def remove():
    """Remove the menu entry. Returns (ok, message)."""
    try:
        if WIN:
            ok = _powershell(_PS_REMOVE)
            return ok, ("Removed the Start menu and Desktop shortcuts." if ok else "Could not remove the shortcuts.")
        for old in _entries():
            old.unlink()
        DESKTOP_FILE.unlink(missing_ok=True)
        return True, "Removed from Activities."
    except Exception as exc:  # noqa: BLE001
        return False, f"Could not remove it: {exc}"
