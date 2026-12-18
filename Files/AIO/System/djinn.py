# Legacy binary-format loader retained for old external callers only.
# Current Djinn Bin uses aio_djinn.py and standard ZIP archives.
"""Loads .djinn apps. A .djinn is its own file type: the DJINN signature, a checksum,
then the app's files (info.json, app.py, LICENSE, ...) packed and compressed."""
import importlib.util, json, os, re, shutil, struct, zlib
import tkinter as tk
from tkinter import filedialog
import theme, aio_sendto

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
APPS = os.path.join(ROOT, "apps")
DATA = os.path.join(ROOT, "Files", "AIO", "AppData")   # kept through updates
TEXT = ("name", "version", "icon", "description", "djinn_version", "difficulty", "instructions")

def check(info):
    for k in TEXT:
        if not isinstance(info.get(k), str) or not info[k].strip():
            raise ValueError(f'info.json is missing "{k}".')
    for k in ("accepts", "makes", "platforms"):
        if not isinstance(info.get(k), list) or not all(isinstance(x, str) for x in info[k]):
            raise ValueError(f'info.json needs a list called "{k}".')
    if not isinstance(info.get("mix"), bool):
        raise ValueError('info.json needs "mix": true or false.')
    n = info.get("max_files")
    if n != "any" and not (isinstance(n, int) and n >= 0):
        raise ValueError('info.json needs "max_files": a number or "any".')
    if info["difficulty"] not in ("Easy", "Medium", "Hard"):
        raise ValueError("Difficulty must be Easy, Medium or Hard.")
    if not {"windows", "linux"} <= set(info["platforms"]):
        raise ValueError("The app must support both Windows and Linux.")
    if info.get("requires"):
        raise ValueError("This app needs extra downloads, which aren't supported yet.")
    return info

def key_of(info):
    return "djinn_" + (re.sub(r"[^a-z0-9]+", "_", info["name"].lower()).strip("_") or "app")

def installed():
    out = {}
    for d in sorted(os.listdir(APPS)) if os.path.isdir(APPS) else []:
        try:
            with open(os.path.join(APPS, d, "info.json"), encoding="utf-8") as f:
                out[d] = check(json.load(f))
        except Exception:
            pass   # a broken app is left out, never stops Djinn Bin
    return out

MAGIC = b"DJINN\x00\x01\n"   # 8 bytes; every .djinn file starts with this
NEED = ("info.json", "app.py", "LICENSE")

def _safe(name):
    return bool(name) and not (name.startswith(("/", "\\")) or ".." in name or ":" in name or "\\" in name)

def pack(folder, out):
    """Make a .djinn file from a folder holding info.json, app.py and LICENSE."""
    parts = []
    for dirpath, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for f in sorted(files):
            full = os.path.join(dirpath, f)
            name = os.path.relpath(full, folder).replace(os.sep, "/")
            with open(full, "rb") as fh:
                data = fh.read()
            nb = name.encode("utf-8")
            parts.append(struct.pack(">H", len(nb)) + nb + struct.pack(">I", len(data)) + data)
    body = zlib.compress(b"".join(parts), 9)
    with open(out, "wb") as fh:
        fh.write(MAGIC + struct.pack(">I", zlib.crc32(body)) + body)

def _open(path):
    """Read a .djinn file: returns {name: bytes}."""
    with open(path, "rb") as fh:
        raw = fh.read(50_000_000)
    if raw[:8] != MAGIC:
        raise ValueError("This isn't a Djinn file.")
    body = raw[12:]
    if struct.unpack(">I", raw[8:12])[0] != zlib.crc32(body):
        raise ValueError("The file is damaged.")
    data = zlib.decompress(body)
    files, i = {}, 0
    while i < len(data):
        n = struct.unpack(">H", data[i:i + 2])[0]; i += 2
        name = data[i:i + n].decode("utf-8"); i += n
        size = struct.unpack(">I", data[i:i + 4])[0]; i += 4
        files[name] = data[i:i + size]; i += size
    for need in NEED:
        if need not in files:
            raise ValueError(f"The file has no {need}.")
    if not all(_safe(n) for n in files):
        raise ValueError("The file contains unsafe paths.")
    return files

def read(path):
    return check(json.loads(_open(path)["info.json"].decode("utf-8")))

def install(path):
    files = _open(path)
    key = key_of(check(json.loads(files["info.json"].decode("utf-8"))))
    dest, new = os.path.join(APPS, key), os.path.join(APPS, key + ".new")
    shutil.rmtree(new, ignore_errors=True)
    for name, data in files.items():
        target = os.path.join(new, *name.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as fh:
            fh.write(data)
    shutil.rmtree(dest, ignore_errors=True)
    os.rename(new, dest)

def targets(paths, skip=()):
    """Apps able to take ALL of these files: [(name, key)]."""
    exts = [os.path.splitext(p)[1].lower().lstrip(".") for p in paths]
    out = []
    for key, i in installed().items():
        ok = {a.lower().lstrip(".") for a in i["accepts"]}
        if (paths and key not in skip and set(exts) <= ok and (i["mix"] or len(set(exts)) == 1)
                and (i["max_files"] == "any" or len(paths) <= i["max_files"])):
            out.append((i["name"], key))
    return out

def build(parent, root, key):
    outer = theme.Frame(parent)
    spec = importlib.util.spec_from_file_location(key, os.path.join(APPS, key, "app.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.DATA_DIR = os.path.join(DATA, key)
    os.makedirs(mod.DATA_DIR, exist_ok=True)
    result = mod.build(outer, root)
    frame, cleanup = result if isinstance(result, tuple) else (result, None)
    paths = aio_sendto.take(key)
    if paths and hasattr(mod, "open_files"):
        tray = theme.Frame(outer)
        tray.pack(fill="x", padx=24, pady=12)
        theme.Label(tray, "Incoming files", size=13, bold=True).pack(anchor="w")
        ticks = []
        for p in paths:
            v = tk.BooleanVar(value=True)
            theme.Checkbutton(tray, text=os.path.basename(p), variable=v).pack(anchor="w")
            ticks.append((p, v))
        def use(chosen):
            tray.destroy()
            if chosen:
                mod.open_files(frame, chosen)
        for text, pick in (("Use selected", lambda: [p for p, v in ticks if v.get()]),
                           ("Use all", lambda: paths), ("Cancel", lambda: [])):
            theme.Button(tray, text, command=lambda f=pick: use(f())).pack(side="left", padx=(0, 8), pady=8)
    frame.pack(fill="both", expand=True)
    return outer, cleanup

def open_page(app, on_change):
    page = theme.Frame(app.content)
    page.pack(fill="both", expand=True, padx=32, pady=24)
    ask = theme.ConfirmBar(page, confirm_text="Yes")
    status = theme.Label(page, "", muted=True, wraplength=760, justify="left")
    def refresh():
        on_change()
        app.show_apps()
    def add():
        path = filedialog.askopenfilename(filetypes=[("Djinn apps", "*.djinn")])
        if not path:
            return
        try:
            info = read(path)
        except Exception as e:
            status.config(text=f"Not added. {e}")
            return
        def go():
            try:
                install(path)
                refresh()
            except Exception as e:
                status.config(text=f"Not added. {e}")
        ask.ask(f"Add {info['name']} {info['version']}? Difficulty: {info['difficulty']}. Apps can run any code, so only add ones you trust.",
                go, pack_kw={"fill": "x"})
    theme.Button(page, "Add a .djinn file", command=add).pack(anchor="w")
    status.pack(anchor="w", pady=8)
    for key, i in installed().items():
        row = theme.Frame(page)
        row.pack(fill="x", pady=4)
        theme.Label(row, f"{i['name']} {i['version']}").pack(side="left")
        def delete(k=key, n=i["name"]):
            def go():
                shutil.rmtree(os.path.join(APPS, k), ignore_errors=True)
                shutil.rmtree(os.path.join(DATA, k), ignore_errors=True)
                refresh()
            ask.ask(f"Delete {n} and its saved data?", go, pack_kw={"fill": "x"})
        theme.Button(row, "Delete", command=delete).pack(side="right")
