"""Shared portable path helpers for the All-In-One Hub."""
from pathlib import Path

AIO_ROOT = Path(__file__).resolve().parents[3]  # this file lives in <hub>/Files/AIO/System
FILES_ROOT = AIO_ROOT / "Files"


def file_path(*parts: str) -> Path:
    return AIO_ROOT.joinpath(*parts)


def tool_dir(tool_name: str, *subfolders: str) -> Path:
    """Return (and create) Files/<tool_name>/<subfolders...>.

    Every tool keeps its data under its own folder in Files, with named
    subfolders for things like Logs, so nothing is scattered around.
    """
    base = FILES_ROOT.resolve()
    path = FILES_ROOT.joinpath(tool_name, *subfolders).resolve()
    tool = (FILES_ROOT / tool_name).resolve()
    if tool.parent != base or not path.is_relative_to(tool):
        raise ValueError("App data paths must stay in the app's own Files folder.")
    path.mkdir(parents=True, exist_ok=True)
    return path


# Every tool's own folder under Files (module key -> folder name).
# Names match the folders that already exist, so nothing moves.
TOOL_FOLDERS = {
    "ai_upscaler": "AI Upscaler",
    "audio_denoiser": "Audio Denoiser",
    "audio_editor": "Audio Editor",
    "bg_remover": "Background_remover",
    "batch_renamer": "Batch Renamer",
    "calculator": "Calculator",
    "calendar_tool": "Calender",
    "cleaner": "Cleaner",
    "clipboard_history": "Clipboard History",
    "converter": "Converter",
    "disk_usage": "Disk Usage",
    "download_manager": "Download Manager",
    "duplicate_finder": "Duplicate Finder",
    "folder_merger": "Folder Merger",
    "gif_maker": "GIF Maker",
    "image_editor": "Image Editor",
    "kick_twitch_downloader": "VOD Downloader",
    "metadata_tool": "Metadata",
    "network_tools": "Network Tools",
    "notes": "Notes",
    "ocr_tool": "OCR",
    "password_manager": "Password manager",
    "pymixer": "PyMixer",
    "reverse_image_search": "Reverse Image Search",
    "screen_recorder": "Screen Record",
    "snipping_tool": "Snipping Tool",
    "social_downloader": "Social Downloader",
    "speech_to_text": "Speech to Text",
    "startup_manager": "Startup Manager",
    "system_monitor": "System Monitor",
    "timer_tool": "Timer & Alarms",
    "torrent_client": "Torrent_app",
    "video_editor": "Video Editor",
    "video_trimmer": "Video Trimmer",
    "webcam_viewer": "Webcam Viewer",
    "website_capture": "Website Capture",
    "youtube_to_mp3": "YouTube to MP3",
}


def ensure_tool_folders() -> None:
    """Create Files/<tool> for every tool, and fold the old 'Snipping tool'
    folder into 'Snipping Tool' so there is only one."""
    import shutil
    old, new = FILES_ROOT / "Snipping tool", FILES_ROOT / "Snipping Tool"
    try:
        if old.is_dir() and old.resolve() != new.resolve():
            new.mkdir(parents=True, exist_ok=True)
            for item in old.iterdir():
                dest = new / item.name
                if not dest.exists():
                    shutil.move(str(item), str(dest))
            try:
                old.rmdir()
            except OSError:
                pass
    except OSError:
        pass
    for key, name in TOOL_FOLDERS.items():
        if not (AIO_ROOT / "tools" / f"{key}.py").is_file():
            continue  # only tools that are installed get a folder
        try:
            (FILES_ROOT / name).mkdir(parents=True, exist_ok=True)
        except OSError:
            pass


def _private_dir(name, sub):
    folder = tool_dir(name)
    path = folder / sub
    if folder != FILES_ROOT / name or path.resolve() != path:
        raise ValueError("Session folders cannot be links.")
    marker = path / ".djinn-owned"
    if not path.exists() or not any(path.iterdir()):
        path.mkdir(mode=0o700, exist_ok=True)
        marker.touch()
    elif not marker.is_file():
        raise ValueError(f"Choose an unused session folder. Existing files at {path} were left alone.")
    return path


def session_dir(name):
    """Recovery checkpoints. The launcher decides whether to keep them on quit."""
    return _private_dir(name, ".djinn-session")


def temp_dir(name):
    """Disposable intermediates, cleared on quit even when remembering drafts."""
    return _private_dir(name, ".djinn-temp")


def remember_text(name, field, widget):
    """Checkpoint an explicitly opted-in Text or StringVar. Never use for secrets."""
    import tkinter as tk
    if not field.isidentifier():
        raise ValueError("Invalid field name")
    path = session_dir(name) / (field + ".txt")
    is_var = isinstance(widget, tk.StringVar)
    try:
        value = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        pass
    else:
        if is_var:
            widget.set(value)
        else:
            state = widget.cget("state")
            widget.configure(state="normal")
            widget.delete("1.0", "end")
            widget.insert("1.0", value)
            widget.edit_reset()
            widget.configure(state=state)

    def save(*_):
        if not is_var:
            if not widget.edit_modified():
                return
            widget.edit_modified(False)
        value = widget.get() if is_var else widget.get("1.0", "end-1c")
        try:
            tmp = path.with_suffix(".tmp")
            tmp.write_text(value, encoding="utf-8")
            tmp.replace(path)
        except OSError:
            pass

    if is_var:
        widget.trace_add("write", save)
    else:
        widget.edit_modified(False)
        widget.bind("<<Modified>>", save, add="+")


def checkpoint(name, value):
    import json
    path = session_dir(name) / "state.json"
    try:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(value), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass


def recover(name):
    import json
    try:
        return json.loads((session_dir(name) / "state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def watch_inputs(name, page, get_paths, restore, cleanup=None, *, folders=False):
    """Only restore input selections. Never restart a job or authorize an action."""
    import os
    valid = os.path.isdir if folders else os.path.isfile
    saved = recover(name)
    if isinstance(saved, list):
        paths = [p for p in saved if isinstance(p, str) and valid(p)]
        if paths:
            restore(paths)
    last = saved or []

    def save():
        nonlocal last
        current = list(get_paths())
        if last != current:
            checkpoint(name, current)
            last = current

    def tick():
        nonlocal timer
        save()
        timer = page.after(500, tick)

    def stop():
        page.after_cancel(timer)
        save()
        if cleanup:
            cleanup()

    timer = page.after(500, tick)
    return stop
