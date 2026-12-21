"""One owner per installation. Only a normal quit commits a cleanup policy."""
import json
import os
import shutil

from aio_paths import FILES_ROOT
from aio_djinn import PREFIX, app_id

# Existing apps keep their established draft locations for in-place upgrades.
# Never recurse into an ordinary data, downloads, project or user-selected folder.
DRAFTS = {
    "Calculator": ("draft.json",),
    "Disk Usage": ("last_folder.txt",),
    "Notes": ("Draft/draft.json",),
    "Audio Editor": ("Draft/draft.npz",),
    "Video Editor": ("Draft/draft.json",),
    "Video Trimmer": ("draft.json",),
    "Download Manager": ("Logs/queue_state.json", "Logs/clipboard_seen.txt"),
    "Duplicate Finder": ("folders.json",),
    "GIF Maker": ("draft.json",),
    "OCR": ("draft.json",),
    "Image Editor": ("Draft/draft.aioimage",),
    "Metadata": ("list.json",),
    "PyMixer": ("draft.vtp", "draft.json"),
    "Snipping Tool": ("draft/last_snip.png", "draft/last_snip.json"),
    "VOD Downloader": ("links.txt",),
}
TEMP = {
    "Disk Usage": ("send/disk_usage.csv",),
    "Notes": ("Draft/draft.json.tmp",),
    "Video Editor": ("Draft/draft.json.tmp",),
    "Video Trimmer": ("draft.json.tmp",),
    "Download Manager": ("Logs/queue_state.json.tmp",),
    "GIF Maker": ("draft.tmp",),
    "OCR": ("draft.tmp",),
    "Image Editor": tuple(f"send/image_{n}.png" for n in range(1, 4)),
    "PyMixer": ("send/model.obj", "send/model.stl", "send/model.ply"),
    "Snipping Tool": ("send/snip.png",),
}


def _keep_pins(path):
    if path.resolve() != path or not path.is_file():
        return
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return  # never overwrite unreadable data
    if not isinstance(entries, list) or not all(isinstance(item, dict) for item in entries):
        return
    pins = [item for item in entries if item.get("pin")]
    if len(pins) != len(entries):
        import tempfile
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
            json.dump(pins, f)
        os.replace(f.name, path)


def clean(cfg):
    overrides = cfg.get("session_overrides", {})
    for folder in FILES_ROOT.iterdir():
        if folder.resolve() != folder or not folder.is_dir() or folder.name == "AIO":
            continue
        name = folder.name
        keep = overrides.get(PREFIX + app_id(name), cfg.get("remember_sessions", False))
        files = TEMP.get(name, ())
        directories = [".djinn-temp"]
        if not keep:
            if name == "Clipboard History":
                _keep_pins(folder / "History/history.json")
            files += DRAFTS.get(name, ())
            directories.append(".djinn-session")
        for rel in files:
            path = folder / rel
            if path.resolve() == path and path.is_file():
                path.unlink()
        for rel in directories:
            path = folder / rel
            if path.resolve() == path and (path / ".djinn-owned").is_file():
                # Leave the marker in place until every child is gone. A locked
                # Windows file can then be retried at the next launch.
                for child in path.iterdir():
                    if child.name == ".djinn-owned":
                        continue
                    if child.is_symlink() or not child.is_dir():
                        child.unlink()
                    else:
                        shutil.rmtree(child)
                (path / ".djinn-owned").unlink()
                path.rmdir()


class Session:
    def __init__(self):
        logs = FILES_ROOT / "AIO" / "Logs"
        logs.mkdir(parents=True, exist_ok=True)
        self.lock = (logs / "session.lock").open("a+b")
        try:
            if os.name == "nt":
                import msvcrt
                self.lock.seek(0)
                msvcrt.locking(self.lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self.lock.close()
            raise OSError("Unable to lock this installation. Close any other Djinn Bin window.") from exc
        self.pending = logs / "session-cleanup.json"
        # If cleanup was interrupted, finish before any app can read stale drafts.
        # On a crash during normal use no cleanup was requested. Apps simply
        # reopen the last checkpoint, even with session memory turned off.
        if self.pending.exists():
            clean(json.loads(self.pending.read_text(encoding="utf-8")))
            self.pending.unlink()

    def finish(self, cfg):
        policy = {k: cfg[k] for k in ("remember_sessions", "session_overrides")}
        tmp = self.pending.with_suffix(".tmp")
        tmp.write_text(json.dumps(policy), encoding="utf-8")
        tmp.replace(self.pending)
        clean(policy)
        self.pending.unlink()
