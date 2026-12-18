"""Hub-wide "Send to..." support.

A tool that has produced a file (a snip, a recording, a denoised clip...) can
offer a "Send to..." menu. Picking a target tool opens that tool in the Hub and
hands it the file, so there's no hunting for the file in a dialog again.

Sending side:   aio_sendto.send_button(parent, get_path, kind="image")
Receiving side: for p in aio_sendto.take("image_editor"): open it
                (call it once, right after the tool has been built)
"""

import os
import tkinter as tk

import theme

IMAGE = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff")
AUDIO = (".wav", ".flac", ".ogg", ".oga", ".aiff", ".aif", ".mp3", ".m4a", ".aac", ".wma")
VIDEO = (".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv", ".wmv", ".m4v", ".ts", ".mts")

# kind -> [(label, module_name)]
TARGETS = {
    "image": [
        ("Image Editor", "image_editor"),
        ("Background Remover", "bg_remover"),
        ("AI Upscaler", "ai_upscaler"),
        ("GIF Maker", "gif_maker"),
        ("OCR (read the text)", "ocr_tool"),
        ("Reverse Image Search", "reverse_image_search"),
        ("Metadata", "metadata_tool"),
        ("Converter", "converter"),
    ],
    "audio": [
        ("Audio Editor", "audio_editor"),
        ("Audio Denoiser", "audio_denoiser"),
        ("Speech to Text", "speech_to_text"),
        ("Converter", "converter"),
    ],
    "video": [
        ("Video Trimmer", "video_trimmer"),
        ("Video Editor", "video_editor"),
        ("GIF Maker", "gif_maker"),
        ("Speech to Text", "speech_to_text"),
        ("Background Remover", "bg_remover"),
        ("Metadata", "metadata_tool"),
        ("Converter", "converter"),
    ],
    "text": [           # transcripts, subtitles, plain text
        ("Notes (new note)", "notes"),
        ("Converter", "converter"),
    ],
    "other": [          # documents, archives...
        ("Converter", "converter"),
    ],
}
TEXT = (".txt", ".md", ".srt", ".vtt")
DOCUMENTS = (".pdf", ".docx", ".doc", ".odt", ".rtf", ".html", ".htm", ".epub", ".mobi",
             ".azw3", ".fb2", ".csv", ".xlsx")   # things the Converter can take
SINGLE = ("image_editor", "video_trimmer", "reverse_image_search")   # these open one file at a time
KIND_NAMES = {"text": "Text files", "image": "Images", "audio": "Audio", "video": "Videos", "other": "Other files"}

_pending = {}          # module_name -> [paths]
NAVIGATE = None        # set by main.py: callable(module_name)


def kind_of(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in IMAGE:
        return "image"
    if ext in AUDIO:
        return "audio"
    if ext in VIDEO:
        return "video"
    if ext in TEXT:
        return "text"
    return None


def send(module_name, path):
    """Queue `path` for a tool and switch the Hub to it."""
    _pending.setdefault(module_name, []).append(os.path.abspath(path))
    if NAVIGATE is not None:
        NAVIGATE(module_name)


def send_many(module_name, paths):
    """Queue every path for a tool, then switch to it once (switching per file rebuilt the
    tool each time, so it only kept the last file)."""
    _pending.setdefault(module_name, []).extend(os.path.abspath(p) for p in paths)
    if NAVIGATE is not None:
        NAVIGATE(module_name)


def take(module_name):
    """Receiving tools call this right after building; returns and clears the queue."""
    return [p for p in _pending.pop(module_name, []) if os.path.isfile(p)]


def _as_list(value):
    if not value:
        return []
    if isinstance(value, (str, os.PathLike)):
        value = [value]
    seen, out = set(), []
    for p in value:
        p = os.fspath(p)
        if p not in seen and os.path.isfile(p):
            seen.add(p)
            out.append(p)
    return out


def send_button(parent, get_path, kind=None, text="Send to…", skip=None):
    """A button that pops up a list of tools able to open the file(s).

    get_path -- callable returning the current file path, a list of paths, or None.
                Mixed lists get one sub-menu per kind (Images, Videos...).
    kind     -- 'image' | 'audio' | 'video' to force the kind; detected from each file when None.
    skip     -- module name to leave out (the tool the button lives in). Can also be a tuple;
                an entry like "image:gif_maker" leaves that tool out for images only.
    """
    skip = (skip,) if isinstance(skip, str) else tuple(skip or ())
    btn = theme.Button(parent, text)

    def popup():
        paths = _as_list(get_path())
        menu = tk.Menu(btn, tearoff=0, bg=theme.BG_RAISED, fg=theme.FG,
                       activebackground=theme.SELECT_BG, activeforeground=theme.SELECT_FG,
                       bd=0, relief="flat")
        groups = {}
        for p in paths:
            k = kind or kind_of(p) or ("other" if p.lower().endswith(DOCUMENTS) else None)
            if k:   # files no tool here can open (zip, exe...) are left out
                groups.setdefault(k, []).append(p)

        def fill(target_menu, k, files):
            items = [t for t in TARGETS.get(k, []) if t[1] not in skip and f"{k}:{t[1]}" not in skip]
            for label, mod in items:
                chosen = files[:1] if mod in SINGLE else files
                n = " (first file)" if len(chosen) < len(files) else (
                    f" ({len(files)} files)" if len(files) > 1 else "")
                target_menu.add_command(
                    label=label + n,
                    command=lambda m=mod, f=tuple(chosen): send_many(m, f))
            return bool(items)

        usable = False
        if len(groups) == 1:
            (k, files), = groups.items()
            usable = fill(menu, k, files)
        else:
            for k, files in groups.items():
                sub = tk.Menu(menu, tearoff=0, bg=theme.BG_RAISED, fg=theme.FG,
                              activebackground=theme.SELECT_BG, activeforeground=theme.SELECT_FG,
                              bd=0, relief="flat")
                if fill(sub, k, files):
                    menu.add_cascade(label=f"{KIND_NAMES.get(k, k)} ({len(files)})", menu=sub)
                    usable = True
        import aio_djinn
        for key, info in aio_djinn.takers(paths):
            if key in skip:
                continue
            menu.add_command(label=info["name"], command=lambda m=key, f=tuple(paths):
                             aio_djinn.NAVIGATE and aio_djinn.NAVIGATE(m, list(f)))
            usable = True
        if not usable:
            menu.add_command(label="Nothing to send yet" if not paths else "No tool here can open this",
                             state="disabled")
        try:
            menu.tk_popup(btn.winfo_rootx(), btn.winfo_rooty() + btn.winfo_height())
        finally:
            menu.grab_release()

    btn.config(command=popup)
    return btn
