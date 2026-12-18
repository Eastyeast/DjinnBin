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
