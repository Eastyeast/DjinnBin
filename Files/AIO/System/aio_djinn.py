"""Adding, loading and removing .djinn apps.

An Enhanced .djinn file has a versioned integrity header and ZIP payload with info.json, app.py (which has build(parent, root)) and LICENSE.
It is unpacked into <Djinn Bin>/apps/<id>. Whatever an app saves belongs in
Files/<app name> (aio_paths.tool_dir), so updating or removing the app leaves it alone.
"""
import ast
import importlib.util
import json
import math
import tempfile
import threading
import os
import re
import shutil
import subprocess
import sys
import time
import tkinter as tk
import types
import zipfile
from pathlib import Path, PurePosixPath

import theme
import djinn_enhanced
from aio_paths import AIO_ROOT, TOOL_FOLDERS

APPS = AIO_ROOT / "apps"
PREFIX = "djinn_"
MAX_BYTES, MAX_FILES = 200 * 1024 * 1024, 2000
TEXT_FIELDS = ("name", "version", "icon", "description", "djinn_version", "difficulty")
LEVELS = ("Easy", "Medium", "Hard")
# A package name with optional version limits. No web addresses, file paths or pip options.
PACKAGE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*(\[[\w,-]+\])?((==|>=|<=|~=|!=|<|>)[\w.*]+,?)*")
NEED_FIELDS = ("name", "windows", "linux", "remove_windows", "remove_linux")
# Extra software must say WHERE its downloaded files go ("where": a folder) and/or give COMMANDS to run
# ("commands_windows" / "commands_linux"). Commands run in ONE shared venv (Djinn Bin/venv) used by every
# app. An app gets its own venv (Djinn Bin/venvs/<app>) only if it says why in "own_venv" (a conflict).
# Placeholders: {python} = the venv's python, {venv} = the venv folder, {djinn_bin} = this folder.
PLACEHOLDERS = {"python", "venv", "djinn_bin", "files"}
SHARED_VENV = AIO_ROOT / "venv"      # the one venv every app shares by default
VENVS = AIO_ROOT / "venvs"           # only for apps that must be kept apart (own_venv)
WINDOWS_DEVICES = {"CON", "PRN", "AUX", "NUL", *(f"COM{x}" for x in range(1, 10)),
                   *(f"LPT{x}" for x in range(1, 10))}
_INSTALL_LOCK = threading.Lock()
RESERVED = {"aio", "docs", "ffmpeg"}  # Djinn Bin's own folders; any other name can be used


class DjinnError(Exception):
    """Why a file was refused, in words for the person adding it."""


def app_id(name):
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def _check_info(info):
    if not isinstance(info, dict):
        raise DjinnError("info.json is not laid out correctly.")
    missing = [f for f in TEXT_FIELDS if not isinstance(info.get(f), str) or not info[f].strip()]
    missing += [f for f in ("accepts", "makes") if not isinstance(info.get(f), list)]
    if not isinstance(info.get("mix"), bool):
        missing.append("mix")
    if missing:
        raise DjinnError("info.json is missing: " + ", ".join(missing))
    if not app_id(info["name"]) or len(info["name"]) > 40:
        raise DjinnError("The app name must be 1 to 40 characters and use letters or numbers.")
    if info["difficulty"] not in LEVELS:
        raise DjinnError("difficulty must be Easy, Medium or Hard.")
    # Older installed manifests remain readable; strict new checks run in inspect().
    if not all(isinstance(t, str) for t in info["accepts"] + info["makes"]):
        raise DjinnError("accepts and makes must be lists of file types, such as \"mp3\".")
    limit = info.get("max_files", "any")
    if limit != "any" and not (type(limit) is int and limit > 0):
        raise DjinnError("max_files must be a number above 0, or \"any\".")
    alone = info.get("alone", [])
    if not isinstance(alone, list) or not all(isinstance(t, str) for t in alone) or not (
            {file_type("x." + t.lstrip(".")) for t in alone}
            <= {file_type("x." + t.lstrip(".")) for t in info["accepts"]}):
        raise DjinnError("alone must be a list of file types that are also in accepts.")
    name = info["name"]
    if (not re.fullmatch(r"[\w &'()+-]+", name) or name != name.strip()
            or name.upper() in WINDOWS_DEVICES or name.lower() in RESERVED):
        raise DjinnError("That app name is taken or uses symbols Djinn Bin can't allow.")
    reqs, needs = info.get("requirements", []), info.get("system_needs", [])
    if not isinstance(reqs, list) or not all(isinstance(r, str) and PACKAGE.fullmatch(r) for r in reqs):
        raise DjinnError("requirements must be a list of package names, such as \"numpy\".")
    if not isinstance(needs, list) or not all(
            isinstance(n, dict) and all(isinstance(n.get(f), str) and n[f].strip() for f in NEED_FIELDS)
            for n in needs):
        raise DjinnError("Each system_needs entry needs: " + ", ".join(NEED_FIELDS))
    if needs and info["difficulty"] != "Hard":
        raise DjinnError("Apps that need software installed on the computer must be Hard.")
    if reqs and info["difficulty"] == "Easy":
        raise DjinnError("Apps that need downloads must be Medium or Hard.")


def _check_needs_new(info):
    """Add-time only: each system_needs entry says where its files go and/or gives commands."""
    own = info.get("own_venv")
    if own is not None and not (isinstance(own, str) and own.strip()):
        raise DjinnError("own_venv must say, in a sentence, which software conflicts and why "
                         "this app needs its own venv.")
    if own and not uses_venv(info):
        raise DjinnError("own_venv only makes sense when the app gives commands to run.")
    for need in info.get("system_needs", []):
        where = need.get("where")
        cmds = [need.get("commands_windows", []), need.get("commands_linux", [])]
        if where is not None and not (isinstance(where, str) and where.strip()):
            raise DjinnError(f"{need['name']}: \"where\" must say where the downloaded files go.")
        for lst in cmds:
            if not isinstance(lst, list) or not all(isinstance(c, str) and c.strip() and "\n" not in c and "\r" not in c for c in lst):
                raise DjinnError(f"{need['name']}: commands must be a list of text lines.")
        if not where and not any(cmds):
            raise DjinnError(f"{need['name']}: say where its downloaded files go (\"where\"), "
                             "or give commands (\"commands_windows\" / \"commands_linux\").")
        for text in [where or ""] + cmds[0] + cmds[1]:
            bad = set(re.findall(r"\{(\w*)\}", text)) - PLACEHOLDERS
            if bad:
                raise DjinnError(f"{need['name']}: unknown placeholder {{{sorted(bad)[0]}}}.")


def models_of(info):
    """The downloaded AI models an app lists in info.json: [{"file", "name", "mb"}]."""
    return info.get("models") or []


def _model_links():
    """{borrowing app id: {model file: owning app id}}"""
    try:
        links = json.loads((APPS / ".shared_models.json").read_text(encoding="utf-8"))
        if not isinstance(links, dict) or not all(isinstance(v, dict) and
                all(isinstance(owner, str) for owner in v.values()) for v in links.values()):
            raise DjinnError("Model-sharing settings are damaged; restore the settings file.")
        return links
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        raise DjinnError("Could not read model-sharing settings.") from exc


def _write_links(links):
    APPS.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=APPS, delete=False) as out:
            temp = Path(out.name)
            json.dump(links, out)
        temp.replace(APPS / ".shared_models.json")
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def _own_model(app_name, file):
    if (not isinstance(app_name, str) or not re.fullmatch(r"[\w &'()+-]+", app_name)
            or not isinstance(file, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", file)):
        raise DjinnError("Invalid model name or app name.")
    return AIO_ROOT / "Files" / app_name / "models" / file


def model_path(app_name, file):
    """Where an app must read (or download) a model. Apps call this and never build the path."""
    owner = _model_links().get(app_id(app_name), {}).get(file)
    if not owner:
        return _own_model(app_name, file)
    info = installed().get(PREFIX + owner)
    if info is None or not _own_model(info["name"], file).is_file():
        raise DjinnError("The shared model was deleted. To get your own copy, add this app "
                         "again with + Add app.")
    return _own_model(info["name"], file)


def shareable(info):
    """{model file: (owning app id, owner's name, model)} this app could borrow."""
    me, links, found = app_id(info["name"]), _model_links(), {}
    for model in models_of(info):
        file = model["file"]
        if _own_model(info["name"], file).is_file():
            continue  # it already has its own copy
        for key, other in installed().items():
            owner = key[len(PREFIX):]
            if (owner != me and any(m["file"] == file for m in models_of(other))
                    and _own_model(other["name"], file).is_file()):
                found[file] = (owner, other["name"], model)
                break
    return found


def set_sharing(info, choices):
    """Remember the answer from the Add app screen. {} means keep its own copies."""
    links = _model_links()
    links.pop(app_id(info["name"]), None)
    if choices:
        links[app_id(info["name"])] = choices
    _write_links(links)


def borrowers(key):
    """{model file: [names of apps borrowing it from this app]}"""
    owner, apps, found = key[len(PREFIX):], installed(), {}
    for ident, files in _model_links().items():
        for file, source in files.items():
            if source == owner and PREFIX + ident in apps:
                found.setdefault(file, []).append(apps[PREFIX + ident]["name"])
    return found


def inspect(path):
    """The app's info, or DjinnError saying why the file can't be added. Runs none of its code."""
    try:
        with open(path, "rb") as stream:
            try:
                djinn_enhanced.verify(stream)
            except (ValueError, OSError, zipfile.BadZipFile) as exc:
                raise DjinnError(f"Enhanced Djinn required: {exc}") from None
            with zipfile.ZipFile(stream) as z:
                items = z.infolist()
                if len(items) > MAX_FILES or sum(i.file_size for i in items) > MAX_BYTES:
                    raise DjinnError("This app is too big (200 MB is the most).")
                for i in items:
                    parts = PurePosixPath(i.filename).parts
                    is_link = (i.external_attr >> 16) & 0o170000 == 0o120000
                    if (is_link or "\\" in i.filename or ":" in i.filename
                            or i.filename.startswith("/") or ".." in parts):
                        raise DjinnError("This file tries to write outside its own folder.")
                normalized = [i.filename.rstrip('/').casefold() for i in items]
                if len(set(normalized)) != len(normalized):
                    raise DjinnError("This app has duplicate or case-conflicting paths.")
                for i in items:
                    if any(part.endswith((' ', '.')) or part.split('.')[0].upper() in
                           WINDOWS_DEVICES
                           for part in PurePosixPath(i.filename).parts):
                        raise DjinnError("This app has a filename that Windows cannot use.")
                names = set(z.namelist())
                for needed in ("info.json", "app.py", "LICENSE"):
                    if needed not in names:
                        raise DjinnError(f"It has no {needed} file.")
                info = json.loads(z.read("info.json").decode("utf-8-sig"))
                code = ast.parse(z.read("app.py"))  # reads the code without running it
    except DjinnError:
        raise
    except zipfile.BadZipFile:
        raise DjinnError("This is not a .djinn file.") from None
    except Exception as exc:  # noqa: BLE001
        raise DjinnError(f"Could not read it: {exc}") from None
    _check_info(info)
    _check_needs_new(info)
    instructions = info.get("instructions", "")
    limit = {"Easy": 0, "Medium": 3, "Hard": 5}[info["difficulty"]]
    if (not isinstance(instructions, str) or len(instructions.splitlines()) > limit
            or any(len(line) > 60 for line in instructions.splitlines())):
        raise DjinnError("Instructions must be one short string: Easy 0, Medium 0-3, Hard 0-5 lines (60 characters each).")
    if not any(isinstance(n, ast.FunctionDef) and n.name == "build" for n in code.body):
        raise DjinnError("app.py needs build(parent, root).")
    if any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", t) for t in info["accepts"] + info["makes"]):
        raise DjinnError("File types must be extensions without a dot or wildcard.")
    models = info.get("models", [])
    if not isinstance(models, list) or not all(
            isinstance(m, dict) and isinstance(m.get("name"), str)
            and m["name"].strip() and type(m.get("mb")) in (int, float)
            and math.isfinite(m["mb"]) and m["mb"] > 0 and isinstance(m.get("file"), str)
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", m["file"]) for m in models):
        raise DjinnError('Its "models" list in info.json is not laid out correctly.')
    if len({m["file"].casefold() for m in models}) != len(models):
        raise DjinnError("Each model file must be listed only once.")
    if models and (info["difficulty"] != "Hard" or not info.get("system_needs")):
        raise DjinnError("Downloaded models need Hard difficulty and system_needs.")
    if info["accepts"] and not any(isinstance(n, ast.FunctionDef) and n.name == "receive"
                                   for n in code.body):
        raise DjinnError("It says it accepts files but has no receive(page, paths) to take them.")
    return info


def has_own_venv(info):
    """True only if the app said it must be kept apart from the shared venv (\"own_venv\")."""
    return bool(str(info.get("own_venv") or "").strip())


def venv_dir(info):
    """The venv this app uses: the one shared venv, unless the app asked for its own."""
    return VENVS / app_id(info["name"]) if has_own_venv(info) else SHARED_VENV


def venv_python(info):
    sub = ("Scripts", "python.exe") if sys.platform.startswith("win") else ("bin", "python")
    return venv_dir(info).joinpath(*sub)


def _os_key():
    return "windows" if sys.platform.startswith("win") else "linux"


def uses_venv(info):
    """True if any extra software for this computer comes with commands to run."""
    return any(n.get("commands_" + _os_key()) for n in info.get("system_needs", []))


def fill(text, info):
    """Swap {python}, {venv}, {djinn_bin} and {files} for this computer's real paths."""
    q = '"' + str(venv_python(info)) + '"'
    values = {"python": q, "venv": str(venv_dir(info)), "djinn_bin": str(AIO_ROOT),
              "files": str(AIO_ROOT / "Files" / info["name"])}
    return re.sub(r"\{(\w+)\}", lambda m: values.get(m.group(1), m.group(0)), text)


def setup_steps(info):
    """[(software name, where files go or None, [commands])] for this computer, paths filled in."""
    steps = []
    for need in info.get("system_needs", []):
        where = need.get("where")
        steps.append((need["name"], str(Path(fill(where, info))) if where else None,
                      [fill(c, info) for c in need.get("commands_" + _os_key(), [])]))
    return steps


def package_dir(name):
    """Where `requirements` are downloaded to. Automatic: the person places nothing."""
    return APPS / app_id(name) / "packages"


def is_installed(info):
    return (APPS / app_id(info["name"])).is_dir()


def _loaded_from(folder):
    """Package roots on sys.path or used by live modules cannot be replaced safely.

    Native extensions (e.g. NumPy, VTK) cannot reliably be unloaded from Python.
    On Windows their DLLs can also lock the directory. Be conservative even
    when an app swallowed an import exception or used ctypes directly.
    """
    base = os.path.normcase(os.path.realpath(folder))
    def within(path):
        try:
            return os.path.commonpath((base, os.path.normcase(os.path.realpath(path)))) == base
        except (OSError, ValueError, TypeError):
            return False
    if any(p and within(p) for p in list(sys.path)):
        return True
    for module in list(sys.modules.values()):
        path = getattr(module, "__dict__", {}).get("__file__") if module is not None else None
        if path and within(path):
            return True
    return False


def update_needs_restart(info):
    return is_installed(info) and _loaded_from(package_dir(info["name"]))


def remove_needs_restart(key):
    if not isinstance(key, str) or not re.fullmatch(r"djinn_[a-z0-9_]+", key):
        return False
    ident = key[len(PREFIX):]
    if _loaded_from(APPS / ident / "packages") or _loaded_from(VENVS / ident):
        return True
    info = installed().get(key)
    return bool(info and uses_venv(info) and not has_own_venv(info)
                and not shared_venv_users(skip=key)
                and Path(sys.prefix).resolve() != SHARED_VENV.resolve()
                and _loaded_from(SHARED_VENV))


def _forget(ident):
    name = f"djinn_apps.{ident}"
    for loaded in [m for m in sys.modules if m == name or m.startswith(name + ".")]:
        del sys.modules[loaded]
    importlib.invalidate_caches()


def _progress(progress, message, percent=None):
    # A progress callback runs on the installer thread. Never call Tk here.
    if progress is not None:
        progress(message, percent)


def _pip_progress_mode():
    """Use pip's machine-readable byte counts when supported, even on Windows."""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--help"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", errors="replace", timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        options = re.search(r"--progress-bar[\s\S]*?\[([^\]]+)\]", result.stdout)
        if result.returncode == 0 and options and "raw" in {choice.strip() for choice in options.group(1).split(",")}:
            return "raw"
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "off"


def _pip_status(line, progress):
    """A raw pip progress line describes one file, not the entire install."""
    line = line.strip()
    counts = re.fullmatch(r"Progress (\d+) of (\d+)", line)
    if counts:
        downloaded, size = map(int, counts.groups())
        percent = min(100, downloaded * 100 / size) if size else None
        _progress(progress, "Downloading current file", percent)
    elif line.startswith(("Downloading ", "Downloading:")):
        _progress(progress, "Downloading packages")
    elif line.startswith(("Collecting ", "Using cached ", "Obtaining ")):
        _progress(progress, "Resolving packages")
    elif line.startswith("Installing collected packages"):
        _progress(progress, "Installing packages")


def _download(reqs, target, stop, progress=None):
    """pip into the app's own folder, so deleting the app deletes these too."""
    log = target.parent / ".download.log"
    _progress(progress, "Preparing package downloads")
    mode = _pip_progress_mode() if progress is not None else "off"
    if stop is not None and stop.is_set():
        raise DjinnError("Stopped. Nothing was added.")
    command = [sys.executable, "-m", "pip", "install", "--target", str(target), "--only-binary=:all:",
               "--no-cache-dir", "--disable-pip-version-check", "--no-input",
               "--progress-bar", mode, *reqs]
    _progress(progress, "Downloading packages")
    pending = b""
    try:
        # Keep pip output in the same staging log for error reporting and tail it
        # from the installer thread. A file avoids pipe-buffer deadlocks.
        with open(log, "wb") as out, open(log, "rb") as reader:
            job = subprocess.Popen(command, stdout=out, stderr=subprocess.STDOUT,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            try:
                while True:
                    if stop is not None and stop.is_set() and job.poll() is None:
                        job.kill()
                        job.wait()
                        raise DjinnError("Stopped. Nothing was added.")
                    done = job.poll() is not None
                    pending += reader.read()
                    lines = pending.split(b"\n")
                    pending = lines.pop()
                    for line in lines:
                        _pip_status(line.decode("utf-8", errors="replace"), progress)
                    if done:
                        if pending:
                            _pip_status(pending.decode("utf-8", errors="replace"), progress)
                        break
                    time.sleep(0.1)
            finally:
                if job.poll() is None:
                    job.kill()
                    job.wait()
        text = log.read_text(encoding="utf-8", errors="replace").strip()
        if job.returncode:
            raise DjinnError("The download failed. Check your internet.\n" + "\n".join(text.splitlines()[-3:]))
    finally:
        log.unlink(missing_ok=True)


def _make_venv(info, stop, progress=None):
    """Make the shared venv (or the app's own, if it asked) with Djinn Bin's own Python.
    If it already exists it is reused, so apps share it and updates keep it."""
    target = venv_dir(info)
    if venv_python(info).exists():
        return
    _progress(progress, "Creating Python environment")
    target.parent.mkdir(exist_ok=True)
    shutil.rmtree(target, ignore_errors=True)
    job = subprocess.Popen([sys.executable, "-m", "venv", str(target)], stdout=subprocess.DEVNULL,
                           stderr=subprocess.STDOUT, text=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    while job.poll() is None:
        if stop is not None and stop.is_set():
            job.kill()
            job.wait()
            shutil.rmtree(target, ignore_errors=True)
            raise DjinnError("Stopped. Nothing was added.")
        time.sleep(0.1)
    if job.returncode:
        shutil.rmtree(target, ignore_errors=True)
        raise DjinnError("Could not make the venv. Check that Python supports venv.")


def install(path, stop=None, progress=None):
    """Serialize installs in this process so staging directories cannot collide."""
    if not _INSTALL_LOCK.acquire(blocking=False):
        raise DjinnError("Another app is being installed. Try again after it finishes.")
    try:
        return _install(path, stop, progress)
    finally:
        _INSTALL_LOCK.release()


def _install(path, stop=None, progress=None):
    """Unpack (or update) an app and return its tool key. The old copy survives a failure."""
    _progress(progress, "Checking app file")
    info = inspect(path)
    ident = app_id(info["name"])
    existing = installed().get(PREFIX + ident)
    if update_needs_restart(info):
        raise DjinnError("Restart Djinn Bin before replacing packages that are in use.")
    if existing and existing["name"] != info["name"]:
        raise DjinnError("Another app has the same internal ID. Choose a distinct name.")
    final, new, old = APPS / ident, APPS / f".new-{ident}", APPS / f".old-{ident}"
    APPS.mkdir(exist_ok=True)
    if old.exists() and not final.exists():
        old.rename(final)  # recover an interrupted update
    for leftover in (new, old):
        shutil.rmtree(leftover, ignore_errors=True)
    try:
        # Revalidate the exact archive used for extraction, not a mutable source path.
        with tempfile.TemporaryDirectory(dir=APPS) as stage:
            archive = Path(stage) / "input.djinn"
            shutil.copyfile(path, archive)
            if inspect(archive) != info:
                raise DjinnError("The selected app changed during installation.")
            with zipfile.ZipFile(archive) as z:
                members = z.infolist()
                total = sum(item.file_size for item in members)
                unpacked = 0
                _progress(progress, "Unpacking app", 0 if total else None)
                for item in members:
                    if stop is not None and stop.is_set():
                        raise DjinnError("Stopped. Nothing was added.")
                    z.extract(item, new)
                    unpacked += item.file_size
                    if total:
                        _progress(progress, "Unpacking app", unpacked * 100 / total)
        if info.get("requirements"):
            _download(info["requirements"], new / "packages", stop, progress)
        if uses_venv(info):
            _make_venv(info, stop, progress)
        _progress(progress, "Finishing installation")
        if stop is not None and stop.is_set():
            raise DjinnError("Stopped. Nothing was added.")
        if final.exists():
            final.rename(old)
        try:
            new.rename(final)
        except OSError:
            if old.exists():
                old.rename(final)
            raise
    finally:
        shutil.rmtree(new, ignore_errors=True)
    shutil.rmtree(old, ignore_errors=True)
    _forget(ident)
    return PREFIX + ident


def installed():
    """{tool key: info} for every app that can be read."""
    found = {}
    if APPS.is_dir():
        for folder in sorted(APPS.iterdir()):
            if folder.name.startswith(".") or not (folder / "app.py").is_file():
                continue
            try:
                info = json.loads((folder / "info.json").read_text(encoding="utf-8-sig"))
                _check_info(info)
            except Exception:  # noqa: BLE001 - a damaged app must not stop Djinn Bin
                continue
            found[PREFIX + folder.name] = info
    return found


def load(key):
    """Import an installed app's app.py (it may import its own files with `from . import x`)."""
    ident = key[len(PREFIX):]
    name = f"djinn_apps.{ident}"
    if name in sys.modules:
        return sys.modules[name]
    if "djinn_apps" not in sys.modules:
        parent = types.ModuleType("djinn_apps")
        parent.__path__ = []
        sys.modules["djinn_apps"] = parent
    folder = APPS / ident
    extras = str(folder / "packages")
    if os.path.isdir(extras) and extras not in sys.path:
        sys.path.append(extras)  # last, so Djinn Bin's own packages always win
    try:
        info = json.loads((folder / "info.json").read_text(encoding="utf-8-sig"))
        venv = venv_dir(info)
        for site in (venv / "Lib" / "site-packages", *venv.glob("lib/python*/site-packages")):
            if site.is_dir() and str(site) not in sys.path:
                sys.path.append(str(site))
    except (OSError, ValueError, KeyError):
        pass
    spec = importlib.util.spec_from_file_location(name, folder / "app.py",
                                                  submodule_search_locations=[str(folder)])
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        _forget(ident)
        raise
    return module


def _drop_venv(venv):
    """Delete an unused venv without trying to unload live extensions."""
    if _loaded_from(venv):
        raise DjinnError("Restart Djinn Bin before removing packages that are in use.")
    sys.path[:] = [p for p in sys.path if not p.startswith(str(venv) + os.sep)]
    shutil.rmtree(venv, ignore_errors=True)


def shared_venv_users(skip=None):
    """Names of the installed apps that use the shared venv."""
    return [i["name"] for k, i in installed().items()
            if k != skip and uses_venv(i) and not has_own_venv(i)]


def remove(key, data_name=None):
    """Delete the app, its downloads and its own venv. The shared venv goes only when no other app
    uses it. Give data_name to delete its saved work too."""
    if not isinstance(key, str) or not re.fullmatch(r"djinn_[a-z0-9_]+", key):
        raise DjinnError("Invalid app key.")
    ident = key[len(PREFIX):]
    folder = APPS / ident
    info = installed().get(key)
    if remove_needs_restart(key):
        raise DjinnError("Restart Djinn Bin before removing packages that are in use.")
    _forget(ident)
    if info is not None:
        for file in borrowers(key):  # the person was warned: shared models go with their owner
            _own_model(info["name"], file).unlink(missing_ok=True)
        links = _model_links()
        if links.pop(ident, None) is not None:
            _write_links(links)
    if ident and (VENVS / ident).is_dir():
        _drop_venv(VENVS / ident)
    if info is not None and uses_venv(info) and not has_own_venv(info) and SHARED_VENV.is_dir() \
            and Path(sys.prefix).resolve() != SHARED_VENV.resolve() \
            and not shared_venv_users(skip=key):
        _drop_venv(SHARED_VENV)
    if ident and folder.is_dir():
        extras = str(folder / "packages")
        if extras in sys.path:
            sys.path.remove(extras)
        (folder / "app.py").unlink(missing_ok=True)  # off the list even if a file is busy
        shutil.rmtree(folder, ignore_errors=True)    # leftovers go at the next start
    # also keep the folder of a built-in tool that is still in "tools": it is not this app's to delete
    keep = RESERVED | {folder.lower() for key, folder in TOOL_FOLDERS.items()
                       if (AIO_ROOT / "tools" / f"{key}.py").is_file()}
    if data_name and data_name.strip().lower() not in keep:
        data = AIO_ROOT / "Files" / data_name
        if data.is_dir() and data.parent == AIO_ROOT / "Files":
            shutil.rmtree(data)


def sweep():
    """Finish removing apps whose files were busy last time."""
    if APPS.is_dir():
        for folder in APPS.glob(".old-*"):
            final = APPS / folder.name[5:]
            if folder.is_dir() and not final.exists() and (folder / "app.py").is_file():
                folder.rename(final)
        for folder in APPS.iterdir():
            if folder.is_dir() and (folder.name.startswith((".new-", ".old-"))
                                   or (not folder.name.startswith(".") and not (folder / "app.py").is_file())):
                shutil.rmtree(folder, ignore_errors=True)


# ---------------------------------------------------------------------------
# Send to
# ---------------------------------------------------------------------------
CURRENT = None   # key of the app on screen; set by main.py
NAVIGATE = None  # set by main.py: callable(key, paths) that opens the Incoming tray


def file_type(path):
    ext = os.path.splitext(str(path))[1].lower().lstrip(".")
    return {"jpeg": "jpg", "tif": "tiff"}.get(ext, ext)


def can_take(info, paths):
    """True if this app accepts every one of these files, in this mix and number."""
    accepts = {file_type("x." + t.lstrip(".")) for t in info["accepts"]}
    types = {file_type(p) for p in paths}
    limit = info.get("max_files", "any")
    alone = {file_type("x." + t.lstrip(".")) for t in info.get("alone", [])}
    if len(paths) > 1 and types & alone:  # these types only go on their own
        return False
    return (bool(types) and types <= accepts and (info["mix"] or len(types) == 1)
            and (limit == "any" or len(paths) <= limit))


def takers(paths, skip=None):
    """[(key, info)] for the installed apps that can take these files."""
    return [(k, i) for k, i in installed().items() if k != skip and can_take(i, paths)]


def send_button(parent, get_paths, text="Send to…"):
    """A button listing the apps that accept get_paths(). Djinn Bin does the rest."""
    button = theme.Button(parent, text)

    def popup():
        paths = [os.path.abspath(p) for p in get_paths() or [] if os.path.isfile(p)]
        menu = tk.Menu(button, tearoff=0, bg=theme.BG_RAISED, fg=theme.FG, bd=0, relief="flat",
                       activebackground=theme.SELECT_BG, activeforeground=theme.SELECT_FG)
        apps = takers(paths, skip=CURRENT) if paths else []
        for key, info in apps:
            menu.add_command(label=info["name"], command=lambda k=key: NAVIGATE and NAVIGATE(k, paths))
        if not apps:
            menu.add_command(state="disabled", label="No app can take these files" if paths
                             else "Nothing to send yet")
        try:
            menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())
        finally:
            menu.grab_release()

    button.config(command=popup)
    return button
