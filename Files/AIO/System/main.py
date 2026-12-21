"""Djinn Bin - single-window dark-mode utility suite."""

import importlib
import os
import json
import re
import sys
import tkinter as tk
import traceback
import aio_restart

# On Windows this waits for the old interpreter before any app folders are
# inspected or touched. On Linux execv has already replaced the interpreter.
_RESUME_ACTION = aio_restart.receive(sys.argv[1:]) if __name__ == "__main__" else None
_RESTART_TICKET = None

APP_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SYSTEM_DIR = os.path.dirname(os.path.abspath(__file__))

# main.py now lives in Files/AIO/System, while the tool modules live in the
# project-root `tools` package. Add the project root before importing anything
# so every built-in tool can be imported normally.
if APP_ROOT not in sys.path:
    sys.path.insert(0, APP_ROOT)
if SYSTEM_DIR not in sys.path:
    sys.path.insert(0, SYSTEM_DIR)

# Shared FFmpeg helper lives in Files/FFmpeg.
FFMPEG_HELPER_DIR = os.path.join(APP_ROOT, "Files", "FFmpeg")
if FFMPEG_HELPER_DIR not in sys.path:
    sys.path.insert(0, FFMPEG_HELPER_DIR)

# When launched with pythonw.exe (Windows, no console window) or via
# AIO.sh's nohup redirection (Linux), sys.stdout and sys.stderr can end up
# None or already redirected. Some libraries used by tools (e.g. tqdm, used
# by rembg's model downloader) call .write() on them unconditionally and
# crash with "'NoneType' object has no attribute 'write'" if they're None.
# Give them a harmless place to write instead.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

import theme
import aio_settings
import aio_session
import threading
import queue
import aio_djinn

# Make sure every tool has its own folder under Files.
try:
    from aio_paths import ensure_tool_folders
    ensure_tool_folders()
except Exception:
    pass

# (display name, module key, icon)
#
# Icon glyphs are deliberately plain single-codepoint symbols (no trailing
# U+FE0F "variation selector-16"). That selector forces some of these into
# full-color emoji-presentation glyphs, which (a) ignore the label's fg
# color, so they'd look visually heavier/different from the rest, and (b)
# count as an extra character for Tk's width-based centering, which is what
# was throwing their centering off inside the fixed-width icon slot.
BUILTIN_TOOLS = [
    ("AI Upscaler", "ai_upscaler", "✨"),
    ("Audio Denoiser", "audio_denoiser", "🔇"),
    ("Audio Editor", "audio_editor", "🎵"),
    ("Background Remover", "bg_remover", "✂"),
    ("Batch Renamer", "batch_renamer", "🏷"),
    ("Calculator", "calculator", "🔢"),
    ("Calendar", "calendar_tool", "📅"),
    ("Cleaner", "cleaner", "🧹"),
    ("Clipboard History", "clipboard_history", "📋"),
    ("Converter", "converter", "🔄"),
    ("Disk Usage", "disk_usage", "💽"),
    ("Download Manager", "download_manager", "📥"),
    ("Duplicate Finder", "duplicate_finder", "🔍"),
    ("Folder Merger", "folder_merger", "📁"),
    ("GIF Maker", "gif_maker", "🎞"),
    ("Image Editor", "image_editor", "🖼"),
    ("Metadata", "metadata_tool", "🕵"),
    ("Network Tools", "network_tools", "🌐"),
    ("Notes", "notes", "📝"),
    ("OCR", "ocr_tool", "🔤"),
    ("Password Manager", "password_manager", "🔒"),
    ("PyMixer", "pymixer", "🎛"),
    ("Reverse Image Search", "reverse_image_search", "🖼"),
    ("Screen Recorder", "screen_recorder", "🔴"),
    ("Snipping Tool", "snipping_tool", "✂"),
    ("Speech to Text", "speech_to_text", "💬"),
    ("Social Downloader", "social_downloader", "📲"),
    ("Startup Manager", "startup_manager", "🚀"),
    ("Kick & Twitch Downloader", "kick_twitch_downloader", "📺"),
    ("System Monitor", "system_monitor", "📊"),
    ("Timer & Alarms", "timer_tool", "⏰"),
    ("Torrent Client", "torrent_client", "⬇"),
    ("Video Editor", "video_editor", "🎬"),
    ("Video Trimmer", "video_trimmer", "⏱"),
    ("Webcam Viewer", "webcam_viewer", "📷"),
    ("Website Capture", "website_capture", "📸"),
    ("YouTube to MP3", "youtube_to_mp3", "♫"),
]


# Home-screen sections. A tool without a matching category goes in the last section.
CATEGORIES = {
    "Images": ("ai_upscaler", "bg_remover", "image_editor", "ocr_tool", "reverse_image_search",
               "snipping_tool", "website_capture"),
    "Video": ("video_editor", "video_trimmer", "gif_maker", "screen_recorder", "webcam_viewer"),
    "Audio": ("audio_editor", "audio_denoiser", "speech_to_text"),
    "Files": ("converter", "batch_renamer", "duplicate_finder", "folder_merger", "metadata_tool"),
    "Everyday": ("notes", "calendar_tool", "timer_tool", "calculator", "clipboard_history",
                 "password_manager"),
    "Downloads": ("download_manager", "social_downloader", "torrent_client",
                  "kick_twitch_downloader", "youtube_to_mp3"),
    "System": ("system_monitor", "network_tools", "startup_manager", "disk_usage", "cleaner"),
    "Games": (),
    "Extras": ("pymixer",),
}


GROUP_COLORS = {"Images": "#04aabe", "Video": "#2652be", "Audio": "#04bc7c",
                "Files": "#3c77be", "Everyday": "#0495be", "Downloads": "#16bc9e",
                "System": "#2652be", "Games": "#8250be", "Extras": "#04aabe"}
KNOWN_TOOLS = [key for _n, key, _i in BUILTIN_TOOLS]
# Only the tools whose file is actually in the tools folder are shown, so a fresh install
# with no tools just shows an empty home screen.
INSTALLED_TOOLS = [t for t in BUILTIN_TOOLS
                   if os.path.isfile(os.path.join(APP_ROOT, "tools", t[1] + ".py"))]
FILE_TOOLS = list(INSTALLED_TOOLS)


def refresh_tools():
    """Add the .djinn apps to the tool lists (changed in place; other code holds on to them)."""
    apps = aio_djinn.installed()
    INSTALLED_TOOLS[:] = sorted(
        FILE_TOOLS + [(i["name"], k, i["icon"].strip()[:2]) for k, i in apps.items()],
        key=lambda tool: (tool[0].casefold(), tool[1]))
    KNOWN_TOOLS[:] = [key for _n, key, _i in BUILTIN_TOOLS] + list(apps)


aio_djinn.sweep()
refresh_tools()
BASE_SETTINGS = aio_settings.defaults(CATEGORIES, GROUP_COLORS)
# Default assignments for the 40 public release apps, independent of older
# installed manifests. Private and user-created apps are never reassigned.
RELEASE_CATEGORIES = {'AI Upscaler': 'Images', 'Background Remover': 'Images', 'Image Editor': 'Images', 'OCR': 'Images', 'Reverse Image Search': 'Images', 'Snipping Tool': 'Images', 'Website Capture': 'Images', 'GIF Maker': 'Video', 'Screen Record': 'Video', 'Video Editor': 'Video', 'Video Trimmer': 'Video', 'Webcam Viewer': 'Video', 'Audio Denoiser': 'Audio', 'Audio Editor': 'Audio', 'Speech to Text': 'Audio', 'Batch Renamer': 'Files', 'Converter': 'Files', 'Duplicate Finder': 'Files', 'Folder Merger': 'Files', 'Metadata': 'Files', 'Calculator': 'Everyday', 'Calendar': 'Everyday', 'Clipboard History': 'Everyday', 'Notes': 'Everyday', 'Password manager': 'Everyday', 'Timer & Alarms': 'Everyday', 'Download Manager': 'Downloads', 'Social Downloader': 'Downloads', 'Torrent Client': 'Downloads', 'VOD Downloader': 'Downloads', 'YouTube to MP3': 'Downloads', 'Cleaner': 'System', 'Disk Usage': 'System', 'Network Tools': 'System', 'Startup Manager': 'System', 'System Monitor': 'System', 'PyMixer': 'Extras',
                      'Djinn Pin': 'Games', 'Djinn Solitaire': 'Games', 'Slimeberg': 'Games'}
DEFAULT_FAVORITES = ("converter", "video_editor", "notes", "screen_recorder")
MAX_FAVORITES = 8


def _mix(color, base, amount):
    """`color` blended over `base` ('#rrggbb'); amount 0 = base, 1 = color."""
    a = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(base[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(y + (x - y) * amount) for x, y in zip(a, b))


class HubApp:
    def __init__(self, root):
        self.root = root
        self.session = aio_session.Session()
        theme.init(root)
        root.minsize(880, 560)
        self.position_file = os.path.join(APP_ROOT, "Files", "AIO", "Logs", "window_position.json")
        os.makedirs(os.path.dirname(self.position_file), exist_ok=True)
        self._restore_window_position()
        self.favorites_file = os.path.join(os.path.dirname(self.position_file), "favorites.json")
        self.favorites = self._load_favorites()
        self.settings_file = os.path.join(os.path.dirname(self.position_file), "aio_settings.json")
        self.cfg = aio_settings.load(self.settings_file, BASE_SETTINGS, KNOWN_TOOLS)
        assignments = {key: RELEASE_CATEGORIES[info["name"]]
                       for key, info in aio_djinn.installed().items()
                       if info["name"] in RELEASE_CATEGORIES}
        if aio_settings.migrate_categories(self.cfg, BASE_SETTINGS, assignments):
            aio_settings.save(self.settings_file, self.cfg)
        root.title("")
        self.on_home = False
        self.current_cleanup = None

        # Cyberpunk topbar
        self.topbar = theme.Panel(root)
        self.topbar.pack(fill="x", side="top")
        self.back_btn = theme.Button(self.topbar, "← Back", command=self.show_home, size=10)
        self.settings_btn = theme.Button(self.topbar, "⚙ Settings", command=self.show_settings, size=10)
        self.add_btn = theme.Button(self.topbar, "+ Add app", command=self.choose_app, size=10)
        self.remove_btn = theme.Button(self.topbar, "− Remove app", command=self.choose_remove, size=10)
        aio_djinn.NAVIGATE = self.incoming
        self.open_tab = None  # category to show next time the home screen is drawn
        self.topbar_title = theme.Title(self.topbar, self.cfg["title"], size=14)
        self.topbar_title.configure(bg=theme.BG_PANEL)
        self.topbar_title.pack(side="left", padx=18, pady=16)
        # Keeps the bar the same height while the home title is centered with place().
        self.topbar_spacer = tk.Frame(self.topbar, width=1, height=1, bg=theme.BG_PANEL)

        theme.Separator(root).pack(fill="x")

        self.content = theme.Frame(root)
        self.content.pack(fill="both", expand=True)
        # Opaque shield used during screen transitions to prevent flash.
        self._shield = tk.Frame(root, bg=theme.BG, highlightthickness=0)
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        # Scale buttons/labels as the window is resized (baseline 960px wide)
        self._resize_after_id = None
        root.bind("<Configure>", self._on_root_configure)
        self._enable_app_drop = theme.enable_drop(root, [self.content, self.topbar], self._dropped)
        self.show_home()

    # ---- .djinn apps -------------------------------------------------------
    def incoming(self, key, paths):
        """The Incoming tray. It covers the current screen, so Cancel leaves that as it was."""
        info = aio_djinn.installed().get(key)
        if info is None:
            return
        tray = theme.Frame(self.content)
        tray.place(x=0, y=0, relwidth=1, relheight=1)
        tray.lift()

        theme.Label(tray, f"Incoming files for {info['name']}", size=16, bold=True).pack(
            anchor="w", padx=48, pady=(32, 12))
        bar = theme.Frame(tray)
        bar.pack(side="bottom", anchor="w", padx=48, pady=24)
        scroll = tk.Scrollbar(tray, orient="vertical")
        scroll.pack(side="right", fill="y")
        canvas = theme.Canvas(tray, bg=theme.BG)
        canvas.pack(side="left", fill="both", expand=True, padx=(48, 0))
        canvas.configure(yscrollcommand=scroll.set)
        scroll.configure(command=canvas.yview)
        rows = theme.Frame(canvas)
        canvas.create_window(0, 0, window=rows, anchor="nw")
        rows.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))

        ticks = []
        for path in paths:
            ticked = tk.BooleanVar(tray, True)
            ticks.append((ticked, path))
            theme.Checkbutton(rows, text=os.path.basename(path), variable=ticked).pack(anchor="w", pady=4)

        def use(chosen):
            if not chosen:
                note.config(text="Tick at least one file, or press Cancel.")
                return
            if not aio_djinn.can_take(info, chosen):
                note.config(text="This combination of files is not supported.")
                return
            tray.destroy()
            self.show_tool(key, info["name"])
            page = self.current_page
            if page is None:
                return  # the app failed to start; that screen already says why
            try:
                aio_djinn.load(key).receive(page, chosen)
            except Exception as exc:  # noqa: BLE001
                self.clear_content()
                self._show_error(f"{info['name']} could not take the files.", str(exc))

        theme.Button(bar, "Use selected", lambda: use([p for t, p in ticks if t.get()]),
                     kind="accent").pack(side="left")
        theme.Button(bar, "Use all", lambda: use(list(paths))).pack(side="left", padx=8)
        theme.Button(bar, "Cancel", tray.destroy).pack(side="left")
        note = theme.Label(bar, "", muted=True)
        note.pack(side="left", padx=12)

    def _dropped(self, paths):
        apps = [p for p in paths if str(p).lower().endswith(".djinn")]
        if self.on_home and apps:
            self.root.after_idle(self.confirm_apps, apps)

    def choose_app(self):
        from tkinter import filedialog
        paths = filedialog.askopenfilenames(parent=self.root, title="Add Djinn apps",
                                            filetypes=[("Djinn apps", "*.djinn")],
                                            allow_folder=True)
        if paths:
            self.confirm_apps(list(self.root.tk.splitlist(paths)))

    def confirm_apps(self, paths):
        """One screen per file: what it is, a warning, then Add or Cancel."""
        if not paths:
            self.show_home()
            return
        path, rest = paths[0], paths[1:]
        self.clear_content()
        self.set_topbar("Add app", False)
        box, row = self._scrolling(pady=(32, 12))

        def line(value, **kw):
            theme.Label(box, text=value, wraplength=760, justify="left", **kw).pack(anchor="w", pady=(0, 8))

        try:
            info = aio_djinn.inspect(path)
        except aio_djinn.DjinnError as exc:
            line(f"Can't add {os.path.basename(path)}", size=15, bold=True)
            line(str(exc), size=11)
            theme.Button(row, "OK", lambda: self.confirm_apps(rest)).pack(side="left")
        else:
            update = aio_djinn.is_installed(info)
            line(f"{info['icon']}  {info['name']}  {info['version']}", size=16, bold=True)
            line(info["description"], size=11)
            line(f"Difficulty: {info['difficulty']}", size=11)
            if info.get("instructions"):
                line(str(info["instructions"]), size=11)
            line("Opens: " + (", ".join(map(str, info["accepts"])) or "no files")
                 + "     Makes: " + (", ".join(map(str, info["makes"])) or "no files"), muted=True)
            os_key = "windows" if sys.platform.startswith("win") else "linux"
            if info.get("requirements"):
                line("Extra packages install automatically.", size=11)
            if info.get("system_needs"):
                if any(c for _n, _w, c in aio_djinn.setup_steps(info)):
                    line("Setup commands will appear after installation.", size=11)
                for need in info["system_needs"]:
                    line(need["name"] + ": " + need[os_key], size=11)
            if info.get("requirements") or info.get("system_needs") or info.get("models"):
                details = theme.Frame(box)
                def toggle_details():
                    if details.winfo_manager():
                        details.pack_forget()
                        toggle.config(text="Show technical details")
                    else:
                        details.pack(anchor="w", fill="x", after=toggle, pady=(0, 8))
                        toggle.config(text="Hide technical details")
                toggle = theme.Button(box, "Show technical details", toggle_details)
                toggle.pack(anchor="w", pady=(0, 8))
                if info.get("requirements"):
                    theme.Label(details, text="Packages: " + ", ".join(info["requirements"]), wraplength=760, justify="left").pack(anchor="w")
                    self._path_line(details, str(aio_djinn.package_dir(info["name"])))
                if aio_djinn.uses_venv(info):
                    theme.Label(details, text="Python environment (created automatically)").pack(anchor="w")
                    if aio_djinn.has_own_venv(info):
                        theme.Label(details, text=str(info["own_venv"]), wraplength=760, justify="left").pack(anchor="w")
                    self._path_line(details, str(aio_djinn.venv_dir(info)))
                for model in info.get("models", []):
                    theme.Label(details, text=f"{model['name']} ({model['mb']} MB)").pack(anchor="w")
                self._setup_block(details, info)
            line("Only add apps you trust. Apps can run code on your computer.",
                 size=11, bold=True, fg=theme.WARNING)
            verb = "Update" if update else "Add app"
            try:
                share = aio_djinn.shareable(info)
                current = aio_djinn._model_links().get(aio_djinn.app_id(info["name"]), {})
            except aio_djinn.DjinnError as exc:
                line(str(exc), fg=theme.WARNING)
                theme.Button(row, "Cancel", lambda: self.confirm_apps(rest)).pack(side="left")
                self._reveal_content()
                return
            alive = aio_djinn.installed()
            current = {f: o for f, o in current.items() if aio_djinn.PREFIX + o in alive}
            share = {f: v for f, v in share.items() if f not in current}
            if share:
                line("You can save space by sharing", size=13, bold=True)
                for _owner, owner_name, model in share.values():
                    line(f"{model['name']} ({model['mb']} MB) is already downloaded for {owner_name}.",
                         size=11)
                line("Share: no second download. But if you delete the app named above, the parts of "
                     f"{info['name']} that use the model will stop working.", size=11)
                line(f"Keep separate: uses more space, but {info['name']} keeps working if you delete "
                     "the other app.", size=11)
                choices = {**current, **{f: v[0] for f, v in share.items()}}
                theme.Button(row, f"{verb} and share",
                             lambda: self.add_app(path, info, rest, choices),
                             kind="accent").pack(side="left", padx=(0, 8))
                theme.Button(row, f"{verb}, keep separate",
                             lambda: self.add_app(path, info, rest, current)).pack(side="left")
            else:
                theme.Button(row, verb, lambda: self.add_app(path, info, rest, current),
                             kind="accent").pack(side="left")
            theme.Button(row, "Cancel", lambda: self.confirm_apps(rest)).pack(side="left", padx=(8, 0))
        self._reveal_content()

    def _restart_for(self, action):
        """Close the old GUI and automatically continue the approved operation."""
        global _RESTART_TICKET
        ticket = None
        try:
            ticket = aio_restart.prepare(action)
            if sys.platform.startswith("win"):
                # The successor waits for this process (and its DLL handles).
                aio_restart.launch_windows(os.path.abspath(__file__), ticket)
        except Exception as exc:
            if ticket:
                try:
                    os.unlink(ticket)
                except OSError:
                    pass
            self.clear_content()
            self._show_error("Could not restart Djinn Bin.", str(exc))
            theme.Button(self.content, "OK", self.show_home).pack(pady=12)
            self._reveal_content()
            return
        _RESTART_TICKET = ticket
        self.on_close()

    def _resume_operation(self, action):
        if not isinstance(action, dict):
            self.show_home()
            return
        if action.get("kind") == "update":
            path, rest = action["path"], action["rest"]
            try:
                # Confirm the exact same payload the person approved.
                info = aio_djinn.inspect(path)
                fingerprint = aio_djinn.djinn_enhanced.verify(path)[2]
                if info != action["info"] or fingerprint != action["digest"]:
                    self.confirm_apps([path, *rest])
                    return
                if aio_djinn.update_needs_restart(info):
                    raise aio_djinn.DjinnError("Packages are still in use after restart.")
                self.add_app(path, info, rest, action["sharing"])
            except Exception as exc:
                self.clear_content()
                self._show_error("Could not resume the update.", str(exc))
                theme.Button(self.content, "OK", lambda: self.confirm_apps(rest)).pack(pady=12)
                self._reveal_content()
        elif action.get("kind") == "remove":
            key = action["key"]
            if aio_djinn.installed().get(key) != action["info"]:
                self.choose_remove()
            elif aio_djinn.remove_needs_restart(key):
                self.clear_content()
                self._show_error("Could not resume removal.", "Packages are still in use.")
                theme.Button(self.content, "OK", self.choose_remove).pack(pady=12)
                self._reveal_content()
            else:
                self.remove_app(key, action.get("data_name"))

    def add_app(self, path, info, rest=(), sharing=None):
        if aio_djinn.update_needs_restart(info):
            try:
                digest = aio_djinn.djinn_enhanced.verify(path)[2]
            except Exception as exc:
                self.clear_content()
                self._show_error("Could not read app.", str(exc))
                theme.Button(self.content, "OK", lambda: self.confirm_apps(list(rest))).pack(pady=12)
                self._reveal_content()
                return
            self._restart_for({"kind": "update", "path": os.path.abspath(path),
                               "rest": [os.path.abspath(p) for p in rest], "info": info,
                               "digest": digest, "sharing": sharing or {}})
            return
        new = not aio_djinn.is_installed(info)
        stop, result = threading.Event(), {}
        events = queue.SimpleQueue()

        def report(message, percent=None):
            events.put((message, percent))

        def work():
            try:
                result["key"] = aio_djinn.install(path, stop, progress=report)
                aio_djinn.set_sharing(info, sharing or {})
            except Exception as exc:  # noqa: BLE001
                result["error"] = str(exc)

        self.clear_content()
        self.set_topbar("Add app", False)
        box = theme.Frame(self.content)
        box.pack(fill="both", expand=True, padx=48, pady=32)
        theme.Label(box, text=f"Adding {info['name']}…", size=14, bold=True).pack(anchor="w", pady=(0, 12))
        status = theme.Label(box, text="Checking app file", size=11, muted=True)
        status.pack(anchor="w", pady=(0, 8))
        bar = theme.Progressbar(box, mode="indeterminate", maximum=100)
        bar.pack(fill="x", pady=(0, 16))
        bar.start(15)
        animated = True

        def display(message, percent=None):
            nonlocal animated
            if percent is None:
                if not animated:
                    bar.configure(mode="indeterminate", value=0)
                    bar.start(15)
                    animated = True
                status.config(text=message + "…")
            else:
                if animated:
                    bar.stop()
                    bar.configure(mode="determinate")
                    animated = False
                bar.configure(value=percent)
                status.config(text=f"{message} — {int(percent)}%")

        def cancel():
            stop.set()
            stop_button.config(state="disabled")
            display("Stopping")

        stop_button = theme.Button(box, "Stop", cancel)
        stop_button.pack(anchor="w")

        def cleanup():
            stop.set()
            bar.stop()

        self.current_cleanup = cleanup
        self._reveal_content()
        worker = threading.Thread(target=work, daemon=True)
        worker.start()

        def finish():
            if box.winfo_exists():
                self._added(result["key"], info, new, rest)

        def watch():
            if not box.winfo_exists():
                if worker.is_alive():
                    self.root.after(100, watch)
                else:
                    refresh_tools()
                return
            # Only the UI thread touches widgets. Consume queued progress updates
            # in one pass, painting the latest state without blocking the screen.
            latest = None
            while True:
                try:
                    latest = events.get_nowait()
                except queue.Empty:
                    break
            if latest is not None and not stop.is_set():
                display(*latest)
            if worker.is_alive():
                self.root.after(100, watch)
                return
            bar.stop()
            self.current_cleanup = None
            if "error" in result:
                self.clear_content()
                self._show_error(f"Could not add {info['name']}.", result["error"])
                theme.Button(self.content, "OK", lambda: self.confirm_apps(list(rest))).pack(pady=16)
                self._reveal_content()
            else:
                display("Installation complete", 100)
                stop_button.config(state="disabled")
                self.root.after(350, finish)

        watch()

    def _added(self, key, info, new, rest):
        refresh_tools()
        cfg = self.cfg
        requested = str(info.get("category") or "").strip().casefold()
        if requested == "games" and not any(c["name"].casefold() == "games" for c in cfg["categories"]):
            aio_settings.add_games_tab(cfg["categories"], BASE_SETTINGS)
        if new:  # put it in the category it asks for, if there is one by that name
            wanted = str(info.get("category") or "").strip().lower()
            names = [c["name"].lower() for c in cfg["categories"]]
            for c in cfg["categories"]:
                c["tools"] = [k for k in c["tools"] if k != key]
            cfg["categories"][names.index(wanted) if wanted in names else -1]["tools"].append(key)
        self.cfg = aio_settings.normalize(cfg, KNOWN_TOOLS, BASE_SETTINGS)
        aio_settings.save(self.settings_file, self.cfg)
        self.open_tab = next(c["name"] for c in self.cfg["categories"] if key in c["tools"])
        if info.get("system_needs"):
            self.setup_page(info, rest)
        else:
            self.confirm_apps(list(rest))

    def setup_page(self, info, rest):
        """Shown after adding an app that needs software installed on the computer."""
        self.clear_content()
        self.set_topbar("Add app", False)
        box, foot = self._scrolling(pady=(32, 12))
        theme.Label(box, text=f"{info['name']} added — setup", size=16, bold=True,
                    wraplength=760, justify="left").pack(anchor="w", pady=(0, 8))
        os_key = "windows" if sys.platform.startswith("win") else "linux"
        for need in info.get("system_needs", []):
            theme.Label(box, text=need["name"] + ": " + need[os_key], size=11,
                        wraplength=760, justify="left").pack(anchor="w", pady=(0, 8))
        self._setup_block(box, info)
        theme.Button(foot, "Done", lambda: self.confirm_apps(list(rest)),
                     kind="accent").pack(side="left")
        self._reveal_content()

    def _setup_block(self, box, info):
        """Where downloaded files go, and commands you can click to copy."""
        def line(value, **kw):
            theme.Label(box, text=value, wraplength=760, justify="left", **kw).pack(anchor="w", pady=(0, 6))

        for name, where, commands in aio_djinn.setup_steps(info):
            if where:
                line(f"{name} — download location:", size=11, bold=True)
                self._path_line(box, where)
            if commands:
                line(f"{name} — terminal command:" if len(commands) == 1
                     else f"{name} — terminal commands (run in order):",
                     size=11, bold=True)
                for command in commands:
                    self._copy_line(box, command)
        if any(c for _n, _w, c in aio_djinn.setup_steps(info)) and sys.platform.startswith("win"):
            line("On Windows, use Command Prompt (press Start, type cmd).", size=10, muted=True)

    def _path_line(self, parent, text):
        """A folder or path, shown in the same kind of box as a command but with nothing to click.
        Only real terminal commands get "Click to copy" (see _copy_line)."""
        row = theme.Frame(parent)
        row.pack(anchor="w", fill="x", pady=(0, 6))
        theme.Label(row, text=text, wraplength=640, justify="left", anchor="w", padx=10, pady=7,
                    bg=theme.BG_CANVAS, font=(theme.FONT_MONO, 10)).pack(side="left")

    def _copy_line(self, parent, text):
        """A terminal command in a box. Clicking it copies it to the clipboard."""
        row = theme.Frame(parent)
        row.pack(anchor="w", fill="x", pady=(0, 6))
        label = theme.Label(row, text=text, wraplength=640, justify="left", anchor="w", padx=10, pady=7,
                            bg=theme.BG_CANVAS, cursor="hand2", font=(theme.FONT_MONO, 10))
        label.pack(side="left")
        hint = theme.Label(row, text="Click to copy", size=9, muted=True)
        hint.pack(side="left", padx=10)
        done = {"job": None}

        def copy(_event=None):
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.root.update()  # keeps it on the clipboard on Linux
            hint.config(text="Copied ✓", fg=theme.SUCCESS)
            label.config(bg=theme.SELECT_BG)
            if done["job"]:
                self.root.after_cancel(done["job"])
            done["job"] = self.root.after(1800, reset)

        def reset():
            if label.winfo_exists():
                hint.config(text="Click to copy", fg=theme.FG_MUTED)
                label.config(bg=theme.BG_CANVAS)

        label.bind("<Button-1>", copy)
        label.bind("<Enter>", lambda _e: label.config(bg=theme.BG_HOVER)
                   if hint.cget("text") == "Click to copy" else None)
        label.bind("<Leave>", lambda _e: label.config(bg=theme.BG_CANVAS)
                   if hint.cget("text") == "Click to copy" else None)

    def _scrolling(self, pady=(24, 12)):
        """(body, footer). The body scrolls when it is taller than the window; the footer
        (for buttons) always stays visible at the bottom."""
        outer = theme.Frame(self.content)
        outer.pack(fill="both", expand=True, padx=48, pady=pady)
        footer = theme.Frame(outer)
        footer.pack(side="bottom", fill="x", pady=(8, 0))
        canvas = tk.Canvas(outer, bg=theme.BG, highlightthickness=0, bd=0)
        canvas.pack(side="left", fill="both", expand=True)
        bar = tk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        body = theme.Frame(canvas)
        window = canvas.create_window((0, 0), window=body, anchor="nw")
        canvas.configure(yscrollcommand=bar.set)

        def fit(_event=None):
            canvas.itemconfigure(window, width=canvas.winfo_width())
            canvas.configure(scrollregion=canvas.bbox("all"))
            if body.winfo_reqheight() > canvas.winfo_height() > 1:
                if not bar.winfo_ismapped():
                    bar.pack(side="right", fill="y", before=canvas)
            else:
                bar.pack_forget()
                canvas.yview_moveto(0)

        def wheel(event):
            if not bar.winfo_ismapped():
                return
            try:
                canvas.yview_scroll(-1 if (event.num == 4 or event.delta > 0) else 1, "units")
            except tk.TclError:
                pass

        def local_wheel(event):
            # Only events over this scroll panel belong to it.
            if not str(event.widget).startswith(str(outer) + ".") and event.widget != outer:
                return
            wheel(event)

        bindings = {seq: self.root.bind(seq, local_wheel, add="+")
                    for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>")}

        def unhook(event):
            if event.widget != outer:
                return
            for seq, ident in bindings.items():
                self.root.unbind(seq, ident)

        body.bind("<Configure>", fit)
        canvas.bind("<Configure>", fit)
        outer.bind("<Destroy>", unhook)
        return body, footer

    # ---- removing apps -----------------------------------------------------
    def _page(self, title):
        self.clear_content()
        self.set_topbar(title, True)
        box = theme.Frame(self.content)
        box.pack(fill="both", expand=True, padx=48, pady=24)
        return box

    def choose_remove(self):
        self.clear_content()
        self.set_topbar("Remove app", True)
        box, _footer = self._scrolling()
        apps = aio_djinn.installed()
        if not apps:
            theme.Label(box, text="You haven't added any apps yet.", size=11).pack(anchor="w")
        for key, info in sorted(apps.items(), key=lambda item: (item[1]["name"].casefold(), item[0])):
            row = theme.Frame(box)
            row.pack(fill="x", pady=3)
            theme.Label(row, text=info["name"], size=11, width=28, anchor="w").pack(side="left")
            theme.Button(row, "Remove", lambda key=key: self.confirm_remove(key)).pack(side="left")
        self._reveal_content()

    def confirm_remove(self, key):
        info = aio_djinn.installed().get(key)
        if info is None:
            return
        self.clear_content()
        self.set_topbar("Remove app", True)
        box, row = self._scrolling()

        def line(value, **kw):
            theme.Label(box, text=value, wraplength=760, justify="left", **kw).pack(anchor="w", pady=(0, 8))

        line(f"Delete {info['name']}?", size=16, bold=True)
        if info.get("requirements"):
            line("Its downloads are deleted with it: " + ", ".join(info["requirements"]), size=11)
        if aio_djinn.uses_venv(info) and aio_djinn.venv_dir(info).is_dir():
            if aio_djinn.has_own_venv(info):
                line("Its own venv, and everything installed in it, is deleted with it: "
                     + str(aio_djinn.venv_dir(info)), size=11)
            else:
                others = aio_djinn.shared_venv_users(skip=key)
                if others:
                    line("It uses the shared venv, which stays because these apps use it too: "
                         + ", ".join(others), size=11)
                elif os.path.realpath(sys.prefix) == os.path.realpath(aio_djinn.SHARED_VENV):
                    line("Djinn Bin runs from this venv, so it will be kept.", size=11)
                else:
                    line("It is the last app using the shared venv, so the venv and everything "
                         "installed in it is deleted too: " + str(aio_djinn.venv_dir(info)), size=11)
        os_key = "remove_windows" if sys.platform.startswith("win") else "remove_linux"
        if info.get("system_needs"):
            line("Software you installed for it stays on your computer. Other programs might need it, "
                 "so only remove it if you're sure.", size=11, bold=True, fg=theme.WARNING)
            for need in info["system_needs"]:
                line(f"{need['name']}: {need[os_key]}", size=11)
                if need.get("where"):
                    line("Files you put here stay until you delete them: "
                         + aio_djinn.fill(need["where"], info), size=11)
        for file, names in aio_djinn.borrowers(key).items():
            label = next((x["name"] for x in aio_djinn.models_of(info) if x["file"] == file), file)
            line(f"{', '.join(names)} shares {label} from this app. If you delete {info['name']}, "
                 "the model is deleted too, and the parts that use it will stop working.",
                 size=11, bold=True, fg=theme.WARNING)
        also = tk.BooleanVar(box, False)
        theme.Checkbutton(box, text="Also delete its saved settings and work (can't be undone)",
                          variable=also).pack(anchor="w", pady=8)
        theme.Button(row, "Delete app", lambda: self.remove_app(key, info["name"] if also.get() else None),
                     kind="danger").pack(side="left")
        theme.Button(row, "Cancel", self.choose_remove).pack(side="left", padx=8)
        self._reveal_content()

    def remove_app(self, key, data_name=None):
        if aio_djinn.remove_needs_restart(key):
            self._restart_for({"kind": "remove", "key": key, "data_name": data_name,
                               "info": aio_djinn.installed().get(key)})
            return
        try:
            aio_djinn.remove(key, data_name)
        except (OSError, aio_djinn.DjinnError) as exc:
            self.clear_content()
            self._show_error("Could not remove the app.", str(exc))
            theme.Button(self.content, "OK", self.choose_remove).pack(pady=12)
            self._reveal_content()
            return
        refresh_tools()
        if key in self.favorites:
            self.favorites.remove(key)
            self._save_favorites()
        self.cfg = aio_settings.normalize(self.cfg, KNOWN_TOOLS, BASE_SETTINGS)
        aio_settings.save(self.settings_file, self.cfg)
        self.choose_remove()

    def _on_root_configure(self, event):
        if event.widget is not self.root:
            return
        # Debounce rapid resize events
        if self._resize_after_id is not None:
            try:
                self.root.after_cancel(self._resize_after_id)
            except Exception:
                pass
        self._resize_after_id = self.root.after(150, self._apply_window_scale)

    def _apply_window_scale(self):
        self._resize_after_id = None
        try:
            w = max(self.root.winfo_width(), 1)
            # 960px ≈ scale 1.0; clamp so UI never gets tiny or huge
            scale = max(0.8, min(1.35, w / 960.0))
            theme.apply_scale(scale)
            if self.on_home:
                self._style_title()
        except Exception:
            pass

    def _restore_window_position(self):
        try:
            if not os.path.isfile(self.position_file):
                self.root.geometry("1160x760")
                return
            with open(self.position_file, "r", encoding="utf-8") as f:
                geom = json.load(f).get("geometry", "")
            if not re.match(r"^\d+x\d+[-+]\d+[-+]\d+$", geom):
                self.root.geometry("1160x760")
                return
            self.root.geometry(geom)
            self.root.update_idletasks()
            # Keep the saved window on a currently available monitor.
            x, y = self.root.winfo_x(), self.root.winfo_y()
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            if x < 0 or y < 0 or x >= sw - 80 or y >= sh - 60:
                self.root.geometry("1160x760")
        except Exception:
            self.root.geometry("1160x760")

    def _save_window_position(self):
        try:
            self.root.update_idletasks()
            with open(self.position_file, "w", encoding="utf-8") as f:
                json.dump({"geometry": self.root.geometry()}, f, indent=2)
        except Exception:
            pass

    def set_topbar(self, title, show_back, home=False):
        self.on_home = home
        self.topbar_title.config(text=title)
        self._style_title()
        self.back_btn.pack_forget()
        self.settings_btn.pack_forget()
        self.add_btn.pack_forget()
        self.remove_btn.pack_forget()
        if home:
            # The name sits in the middle of the bar on the home screen.
            self.topbar_title.pack_forget()
            self.topbar_title.place(relx=0.5, rely=0.5, anchor="center")
            self.topbar_title.lift()
            self.settings_btn.pack(side="right", padx=16, pady=16)
            self.topbar_spacer.pack(side="left")
            self.add_btn.pack(side="left", padx=(16, 8), pady=16)
            self.remove_btn.pack(side="left", pady=16)
        else:
            self.topbar_title.place_forget()
            self.topbar_spacer.pack_forget()
            self.topbar_title.pack(side="left", padx=18, pady=16)
            if show_back:
                self.back_btn.pack(side="left", padx=(16, 4), pady=16, before=self.topbar_title)
        self._style_title()

    def _style_title(self):
        """The home screen shows the chosen name in the chosen font; text that would be too
        wide for the window is made smaller so it never runs off the bar."""
        if not self.on_home:
            self.topbar_title.config(font=(theme.FONT_FAMILY, 14, "bold"), fg=theme.FG)
            return
        family = self.cfg["title_font"] or theme.FONT_FAMILY
        room = max(200, self.root.winfo_width() - 560)
        size = aio_settings.fit_size(self.topbar_title.cget("text"), family,
                                     self.cfg["title_size"], True, room, 9)
        self.topbar_title.config(font=(family, size, "bold"), fg=self.cfg.get("title_color") or theme.FG)
        try:  # the bar must stay tall enough for the title, which no longer holds it open
            self.topbar.update_idletasks()
            self.topbar_spacer.config(height=max(self.topbar_title.winfo_reqheight() + 32,
                                                 self.settings_btn.winfo_reqheight() + 32))
        except Exception:
            pass

    def show_settings(self):
        self.clear_content()
        self.set_topbar("Settings", True)
        aio_settings.open_page(self, BASE_SETTINGS, INSTALLED_TOOLS)
        self._reveal_content()

    def apply_settings(self, cfg):
        cfg["category_layout_revision"] = self.cfg.get("category_layout_revision", 0)
        self.cfg = aio_settings.normalize(cfg, KNOWN_TOOLS, BASE_SETTINGS)
        aio_settings.save(self.settings_file, self.cfg)
        self.root.title("")
        self.show_home()

    def _cover(self):
        """Place an opaque dark shield over the content area."""
        self.root.update_idletasks()
        try:
            x = self.content.winfo_rootx() - self.root.winfo_rootx()
            y = self.content.winfo_rooty() - self.root.winfo_rooty()
            w = max(self.content.winfo_width(), 1)
            h = max(self.content.winfo_height(), 1)
        except Exception:
            x, y, w, h = 0, 40, self.root.winfo_width(), self.root.winfo_height()
        self._shield.configure(bg=theme.BG)
        self._shield.place(x=x, y=y, width=w, height=h)
        self._shield.lift()
        self.root.update_idletasks()

    def _uncover(self):
        """Remove the transition shield once the new screen is ready."""
        self.root.update_idletasks()
        self._shield.place_forget()

    def clear_content(self):
        if self.current_cleanup:
            try:
                self.current_cleanup()
            except Exception:
                pass
            self.current_cleanup = None
        # Cover first so the user never sees widgets being destroyed or an
        # empty content frame (the source of the enter/leave flash).
        self._cover()
        for widget in self.content.winfo_children():
            widget.destroy()

    def _reveal_content(self):
        """Finish layout, then drop the shield."""
        self._uncover()

    def show_home(self):
        self.clear_content()
        self.set_topbar(self.cfg["title"], False, home=True)
        # Two canvases: the favorites and category tabs stay put at the top, and only the
        # tool list underneath scrolls (with its own scroll bar).
        top = theme.Canvas(self.content, bg=theme.BG, height=1)
        top.pack(fill="x")
        body = theme.Frame(self.content)
        body.pack(fill="both", expand=True)
        scroll = tk.Scrollbar(body, orient="vertical")
        scroll.pack(side="right", fill="y", padx=(0, 6), pady=(6, 10))
        lst = theme.Canvas(body, bg=theme.BG, yscrollincrement=12)
        lst.pack(side="left", fill="both", expand=True)
        lst.configure(yscrollcommand=scroll.set)
        scroll.configure(command=lst.yview)
        cfg = self.cfg
        tools = {key: (name, icon) for name, key, icon in INSTALLED_TOOLS}
        def alphabetical(keys):
            return sorted((key for key in keys if key in tools),
                          key=lambda key: (tools[key][0].casefold(), key))

        # Sort the displayed names, not the persisted category order or app IDs.
        groups = {c["name"]: alphabetical(c["tools"]) for c in cfg["categories"]}
        gcolor = {c["name"]: c["color"] for c in cfg["categories"]}
        colors = {k: gcolor[g] for g, keys in groups.items() for k in keys}
        # Opens on the category just added to, else the first one that has something in it.
        first = next((g for g, keys in groups.items() if keys), next(iter(groups)))
        tab = [self.open_tab if self.open_tab in groups else first]
        self.open_tab = None
        CARD_H, ROW, ICON, NAME = aio_settings.CARD_SIZES[cfg["card_size"]]
        FCOLS, LCOLS = cfg["fav_cols"], cfg["list_cols"]
        ROWS = max(1, (MAX_FAVORITES + FCOLS - 1) // FCOLS)  # room for a full set, so the tabs never jump
        tab_family = cfg["tab_font"] or theme.FONT_FAMILY

        def font(size, bold=False, family=None):
            return (family or theme.FONT_FAMILY, size, "bold" if bold else "normal")

        def text(c, x, y, value, size=11, color=theme.FG, bold=False, anchor="center", tags=(),
                 family=None):
            c.create_text(x, y, text=value, fill=color, anchor=anchor,
                          font=font(size, bold, family), tags=tags)

        def area(c, tag, x, y, w, h, fill, hover, click):
            """Rounded clickable area. Draw its contents afterwards with the same tag."""
            r, x2, y2 = 18, x + w, y + h
            pts = (x+r, y, x+r, y, x2-r, y, x2-r, y, x2, y, x2, y+r, x2, y+r, x2, y2-r,
                   x2, y2-r, x2, y2, x2-r, y2, x2-r, y2, x+r, y2, x+r, y2, x, y2,
                   x, y2-r, x, y2-r, x, y+r, x, y+r, x, y)
            shape = c.create_polygon(pts, smooth=True, fill=fill, outline="", tags=(tag,))
            c.tag_bind(tag, "<Enter>", lambda _e: (
                c.itemconfig(shape, fill=hover), c.config(cursor="hand2")))
            c.tag_bind(tag, "<Leave>", lambda _e: (
                c.itemconfig(shape, fill=fill), c.config(cursor="")))
            c.tag_bind(tag, "<Button-1>", lambda _e: click())

        def open_or_star(c, key):
            if "star" in c.gettags("current"):
                toggle(key)
            else:
                self.root.after_idle(self.show_tool, key, tools[key][0])

        def toggle(key):
            if key in self.favorites:
                self.favorites.remove(key)
            elif len(self.favorites) < MAX_FAVORITES:
                self.favorites.append(key)
            else:
                draw(note=f"You can pin up to {MAX_FAVORITES}. Remove one first.")
                return
            self._save_favorites()
            draw()

        def pick(group):
            tab[0] = group
            draw()
            lst.yview_moveto(0)

        def tool_area(c, tag, key, x, y, w, h, fill, hover):
            area(c, tag, x, y, w, h, fill, hover, lambda: open_or_star(c, key))
            c.tag_bind(tag, "<Button-3>", lambda _e: toggle(key))

        def draw_top(note=""):
            width = max(top.winfo_width(), 700)
            inner = width - 96 + 20  # 48px margins, 20px gaps
            top.delete("all")
            top.config(cursor="")
            text(top, 48, 28, "Favorites", 12, theme.FG_MUTED, True, "w")
            text(top, width - 48, 28, note or "Click a star to pin or unpin a tool", 10,
                 theme.WARNING if note else theme.FG_MUTED, anchor="e")
            y = 52
            step = inner // FCOLS
            card_w = step - 20
            for i, key in enumerate(alphabetical(self.favorites)):
                name, icon = tools[key]
                tag, x, cy = f"f{i}", 48 + (i % FCOLS) * step, y + (i // FCOLS) * ROW
                tool_area(top, tag, key, x, cy, card_w, CARD_H, colors[key],
                          _mix("#ffffff", colors[key], 0.15))  # a slightly lighter shade, not white
                middle = x + card_w / 2  # the card's horizontal center
                text(top, middle, cy + CARD_H * 0.37, icon, ICON, theme.BG, tags=tag)
                fit = aio_settings.fit_size(name, None, NAME, True, card_w - 44, 7)
                text(top, middle, cy + CARD_H * 0.74, name, fit, theme.BG, True, tags=tag)
                text(top, x + card_w - 20, cy + 22, "★", 13, theme.BG, tags=(tag, "star"))
            if not self.favorites:
                text(top, 48, y + 20, "Nothing pinned yet.", 11, theme.FG_MUTED, anchor="w")
            y += ROW * ROWS + 4

            # One row of tabs, centered under the favorites grid (48px in from the
            # left). Tabs shrink to fit, and so does their text.
            grid_w = FCOLS * step - 20
            gap = 16 if grid_w >= len(groups) * 132 else 8
            tab_w = max(40, min(116, (grid_w - gap * (len(groups) - 1)) // len(groups)))
            left = round(48 + (grid_w - (len(groups) * tab_w + (len(groups) - 1) * gap)) / 2)
            tab_font_size = min(aio_settings.fit_size(g, tab_family, cfg["tab_size"], True, tab_w - 16, 7)
                                for g in groups)  # one size for all tabs, set by the longest name
            for i, group in enumerate(groups):
                on = group == tab[0]
                tag = "tab" + group
                x = left + i * (tab_w + gap)
                color = gcolor[group]
                # Selected tab: solid group color. Others: a faint tint of it.
                area(top, tag, x, y, tab_w, 42, color if on else _mix(color, theme.BG, 0.22),
                     color if on else _mix(color, theme.BG, 0.40), lambda g=group: pick(g))
                text(top, x + tab_w / 2, y + 21, group, tab_font_size,
                     cfg.get("tab_color") or (theme.BG if on else color), on, tags=tag,
                     family=tab_family)
            top.create_line(48, y + 58, width - 48, y + 58, fill=theme.BORDER)
            top.config(height=y + 62)

        def draw_list():
            width = max(lst.winfo_width(), 600)
            lst.delete("all")
            lst.config(cursor="")
            step = (width - 96 + 24) // LCOLS
            for i, key in enumerate(groups[tab[0]]):
                name, icon = tools[key]
                tag, x, cy = f"r{i}", 48 + (i % LCOLS) * step, 14 + (i // LCOLS) * 76
                tool_area(lst, tag, key, x, cy, step - 24, 60, theme.BG, theme.BG_RAISED)
                text(lst, x + 28, cy + 30, icon, 15, colors[key], tags=tag)
                fit = aio_settings.fit_size(name, None, 12, False, step - 24 - 58 - 44, 7)
                text(lst, x + 58, cy + 30, name, fit, anchor="w", tags=tag)
                pinned = key in self.favorites
                text(lst, x + step - 50, cy + 30, "★" if pinned else "☆", 14,
                     theme.ACCENT if pinned else theme.FG_MUTED, tags=(tag, "star"))
            if not tools:
                text(lst, width / 2, 90, "No tools installed yet.", 13, theme.FG_MUTED)
            box = lst.bbox("all")
            height = (box[3] + 20) if box else 0
            lst.config(scrollregion=(0, 0, width, max(height, lst.winfo_height())))

        def draw(_event=None, note=""):
            draw_top(note)
            draw_list()

        def wheel(event):
            lst.yview_scroll(-3 if event.num == 4 or event.delta > 0 else 3, "units")

        for widget in (lst, top):
            for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                widget.bind(sequence, wheel)
        top.bind("<Configure>", lambda _e: draw_top())
        lst.bind("<Configure>", lambda _e: draw_list())
        draw_top()
        self._reveal_content()
        if self._enable_app_drop:
            self._enable_app_drop()

    def _load_favorites(self):
        known = {key for _name, key, _icon in INSTALLED_TOOLS}
        try:
            with open(self.favorites_file, "r", encoding="utf-8") as f:
                saved = json.load(f)
            return [k for k in dict.fromkeys(saved) if k in known][:MAX_FAVORITES]
        except Exception:
            return [k for k in DEFAULT_FAVORITES if k in known]

    def _save_favorites(self):
        try:
            with open(self.favorites_file, "w", encoding="utf-8") as f:
                json.dump(self.favorites, f, indent=2)
        except Exception as exc:
            print(f"[hub] could not save favorites: {exc}")

    def show_tool(self, module_name, display_name):
        self.clear_content()
        aio_djinn.CURRENT, self.current_page = module_name, None
        self.set_topbar(display_name, True)
        # Always host tools in the content pane directly so pack(expand=True)
        # fills the window normally. Bottom action bars are pinned inside each
        # form tool so controls are never cut off.
        try:
            if module_name.startswith(aio_djinn.PREFIX):
                module = aio_djinn.load(module_name)
            else:
                module = importlib.import_module(f"tools.{module_name}")
            result = module.build(self.content, self.root)
            if isinstance(result, tuple):
                frame, cleanup = result
            else:
                frame, cleanup = result, None
            if not isinstance(frame, tk.Widget) or frame.master is not self.content:
                raise TypeError("build() must return a page widget (or page, cleanup).")
            if cleanup is not None and not callable(cleanup):
                raise TypeError("The cleanup returned by build() must be callable.")
            frame.pack(fill="both", expand=True)
        except Exception as e:
            detail = traceback.format_exc()
            for widget in self.content.winfo_children():
                widget.destroy()
            self.current_page = self.current_cleanup = None
            aio_djinn.CURRENT = None
            hint = "Check the app's declared dependencies and setup steps." if isinstance(e, ImportError) else "The app could not build its screen."
            self._show_error(f"'{display_name}' failed to start.",
                             f"{type(e).__name__}: {e}\n\n{hint}", detail)
            self._reveal_content()
            return
        self.current_page = frame
        self.current_cleanup = cleanup
        self._reveal_content()

    def _show_error(self, headline, detail, technical=None):
        box = theme.Frame(self.content)
        box.pack(fill="both", expand=True, padx=32, pady=32)
        theme.Label(box, text="⚠  " + headline, size=14, bold=True).pack(anchor="w")
        theme.Label(box, text=detail, muted=True, wraplength=780, justify="left", size=11).pack(
            anchor="w", pady=(12, 0)
        )

        if technical:
            def copy_details():
                self.root.clipboard_clear()
                self.root.clipboard_append(technical)
            theme.Button(box, "Copy error details", copy_details).pack(anchor="w", pady=12)

    def on_close(self):
        if self.current_cleanup:
            try:
                self.current_cleanup()
            except Exception:
                pass
        self._save_window_position()
        self.root.destroy()
        if _RESTART_TICKET is None:
            try:
                self.session.finish(self.cfg)
            except OSError as exc:
                from tkinter import messagebox
                messagebox.showerror("Session cleanup incomplete",
                                     f"Could not clear all temporary work. Check file permissions.\n{exc}")
        self.session.lock.close()


def _make_root():
    # Use a drag-and-drop-capable root (tkinterdnd2) when it's installed, so
    # tools like the AI Upscaler can accept dropped files safely. Falls back
    # to a plain Tk root if the package isn't installed -- everything else
    # still works, those tools just fall back to their "Add Files" button.
    try:
        from tkinterdnd2 import TkinterDnD
        return TkinterDnD.Tk(className="djinnbin")
    except Exception:
        return tk.Tk(className="djinnbin")


def _apply_dark_titlebar(root):
    # Windows draws its own title bar (the app has no control over it via
    # Tk), so making it black takes a direct call into the DWM API rather
    # than anything Tk-level. Call
    # root.update() first so the window actually has a native HWND for
    # GetParent() to return; harmless no-op (silently skipped) on any
    # platform/Windows build where dwmapi or these attributes don't exist.
    try:
        from ctypes import windll, c_int, byref, sizeof
        root.update()
        hwnd = windll.user32.GetParent(root.winfo_id())
        # DWMWA_USE_IMMERSIVE_DARK_MODE -- enable dark mode for the frame
        windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, byref(c_int(1)), sizeof(c_int))
        # DWMWA_CAPTION_COLOR -- title bar background, near-black (0x00BBGGRR)
        windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, byref(c_int(0x00221815)), sizeof(c_int))
        # DWMWA_TEXT_COLOR -- title bar text, white
        windll.dwmapi.DwmSetWindowAttribute(hwnd, 36, byref(c_int(0x00FFFFFF)), sizeof(c_int))
    except Exception:
        pass


def _set_icon(root):
    """Window and taskbar icon: DjinnBin.ico on Windows, DjinnBin.png on Linux."""
    icons = os.path.join(APP_ROOT, "Files", "AIO", "Icons")
    try:
        if sys.platform.startswith("win"):
            from ctypes import windll
            # Without an ID of its own, the taskbar shows Python's icon.
            windll.shell32.SetCurrentProcessExplicitAppUserModelID("DjinnBin")
            root.iconbitmap(default=os.path.join(icons, "DjinnBin.ico"))
        else:
            root._icon_image = tk.PhotoImage(file=os.path.join(icons, "DjinnBin.png"))
            root.iconphoto(True, root._icon_image)
    except Exception:
        pass  # a missing or unreadable icon must not stop the app


def main():
    root = _make_root()
    _set_icon(root)
    _apply_dark_titlebar(root)

    # Remove an obsolete diagnostic log if it exists.
    try:
        stale_trace_path = os.path.join(APP_ROOT, "Files", "AIO", "Logs", "freeze_trace.log")
        if os.path.isfile(stale_trace_path):
            os.remove(stale_trace_path)
    except Exception:
        pass

    try:
        app = HubApp(root)
    except (OSError, ValueError) as exc:
        from tkinter import messagebox
        root.withdraw()
        messagebox.showerror("Could not open Djinn Bin", str(exc), parent=root)
        root.destroy()
        return
    # A menu entry from an older copy keeps its old icon and folder; update it.
    try:
        import aio_shortcuts
        aio_shortcuts.refresh()
    except Exception:
        pass

    # Timers and alarms keep running (and ring) while you use other tools, so
    # their clock starts with the Hub instead of when the tool is first opened.
    try:
        from tools import timer_tool
        timer_tool.start_background(root)
    except Exception:
        pass

    # "Send to..." hand-off between tools (see tools/aio_sendto.py).
    try:
        from tools import aio_sendto
        _names = {mod: name for name, mod, _icon in BUILTIN_TOOLS}
        aio_sendto.NAVIGATE = lambda mod: app.show_tool(mod, _names.get(mod, mod))
    except Exception:
        pass

    if _RESUME_ACTION is not None:
        root.after_idle(app._resume_operation, _RESUME_ACTION)
    root.mainloop()
    if _RESTART_TICKET is not None:
        if sys.platform.startswith("win"):
            # Root cleanup/geometry saving is complete. Terminate this
            # interpreter so the waiting successor can unlock the DLLs.
            os._exit(0)
        os.execv(sys.executable, [sys.executable, os.path.abspath(__file__),
                                  "--resume-app-action", _RESTART_TICKET])


if __name__ == "__main__":
    main()
