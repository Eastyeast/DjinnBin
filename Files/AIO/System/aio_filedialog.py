"""Dark file browser that replaces tkinter.filedialog in every tool (theme.init installs it)."""
import colorsys
import math
import fnmatch, json, os, time, tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk
import theme

_last = [os.path.expanduser("~")]
_HERE = os.path.abspath(__file__)
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(_HERE))))  # same root main.py uses
_STORE = os.path.join(_ROOT, "Files", "AIO", "Logs", "save_folders.json")
_OLD_STORE = os.path.join(os.path.dirname(_HERE), "Files", "save_folders.json")


def _load():
    if not os.path.isfile(_STORE) and os.path.isfile(_OLD_STORE):
        try:  # move the list from its old spot
            os.makedirs(os.path.dirname(_STORE), exist_ok=True)
            os.replace(_OLD_STORE, _STORE)
        except OSError:
            pass
    try:
        with open(_STORE, encoding="utf-8") as f:
            return dict(json.load(f))
    except (OSError, ValueError, TypeError):
        return {}


def remembered(default):
    """The folder last saved to instead of `default`, if it still exists; else `default`."""
    folder = _load().get(str(default or ""))
    return folder if folder and os.path.isdir(folder) else default


def remember(default, folder):
    data = _load()
    data[str(default or "")] = os.path.abspath(folder)
    try:
        os.makedirs(os.path.dirname(_STORE), exist_ok=True)
        with open(_STORE, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except OSError:
        pass  # not being able to remember must never stop a save
_show_hidden = [False]


def _places():
    home = os.path.expanduser("~")
    out = [("Home", home)]
    for n in ("Desktop", "Documents", "Downloads", "Pictures", "Videos", "Music"):
        out.append((n, os.path.join(home, n)))
    out.append(("All in one", os.path.join(home, "All in one", "Files")))
    user = os.path.basename(home)
    for base in (f"/media/{user}", f"/run/media/{user}", "/mnt"):
        try:
            out += [(n, os.path.join(base, n)) for n in sorted(os.listdir(base))]
        except OSError:
            pass
    out.append(("Computer", os.path.abspath(os.sep)))
    return [(n, p) for n, p in out if os.path.isdir(p)]


def _size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            break
        n /= 1024
    else:
        unit = "TB"
    return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"


def _icon(win, folder):
    img = tk.PhotoImage(master=win, width=18, height=16)
    if folder:
        img.put(theme.ACCENT, to=(1, 2, 8, 5))
        img.put(theme.ACCENT, to=(1, 4, 17, 14))
    else:
        img.put(theme.FG_MUTED, to=(3, 1, 14, 15))
        img.put(theme.BG_HOVER, to=(5, 3, 12, 13))
    return img


def folder_var(default):
    """A StringVar for a "Save to:" box that remembers the folder chosen last time."""
    var = tk.StringVar(value=remembered(default))

    def changed(*_):
        folder = var.get().strip()
        if os.path.isabs(folder) and os.path.isdir(folder):
            remember(default, folder)

    var.trace_add("write", changed)
    return var


class Sheet(tk.Frame):
    """Stands in for tk.Toplevel: a panel inside the hub window instead of a popout."""

    def __init__(self, parent=None, **kw):
        root = (parent or tk._default_root).winfo_toplevel()
        self.shade = tk.Frame(root, bg="#05060a")
        self.shade.place(x=0, y=0, relwidth=1, relheight=1)
        self.shade.lift()
        super().__init__(self.shade, bg=theme.BG_PANEL, highlightthickness=1,
                         highlightbackground=theme.BORDER)
        self._size, self._tag, self._closing = (0, 0), f"sheet{id(self)}", False
        self.after_idle(self._show)
        for ms in (30, 150, 500):
            self.after(ms, self._refit)

    def _show(self):
        if self._closing:
            return
        root = self.shade.master
        self.update_idletasks()
        w = min(max(self._size[0], self.winfo_reqwidth()), max(100, root.winfo_width() - 20))
        h = min(max(self._size[1], self.winfo_reqheight()), max(100, root.winfo_height() - 20))
        self.place(relx=0.5, rely=0.5, anchor="center", width=w, height=h)
        self.lift()
        self._tag_children()

    def _tag_children(self):
        # let keys bound on the panel work from anything inside it
        todo = [self]
        while todo:
            widget = todo.pop()
            tags = widget.bindtags()
            if self._tag not in tags:
                widget.bindtags((*tags, self._tag))
            todo += widget.winfo_children()

    def _refit(self):
        """Contents are added after the panel is created, so measure again once they exist."""
        if not self._closing:
            self._show()

    def geometry(self, spec=None):
        size = str(spec).split("+")[0]
        if "x" in size:
            self._size = tuple(int(n) for n in size.split("x"))
            self.after_idle(self._refit)

    def bind(self, sequence=None, func=None, add=None):
        return self.bind_class(self._tag, sequence, func, add)

    def grab_set(self):
        # the panel isn't on screen yet when a dialog asks for the grab, so wait for it
        def grab(tries=0):
            try:
                if self.winfo_viewable():
                    tk.Frame.grab_set(self)
                elif tries < 50:
                    self.after(20, grab, tries + 1)
            except tk.TclError:
                pass
        grab()

    def focus_force(self):
        def focus(tries=0):
            try:
                if self.winfo_viewable():
                    tk.Frame.focus_force(self)
                elif tries < 50:
                    self.after(20, focus, tries + 1)
            except tk.TclError:
                pass
        focus()

    def title(self, *a):
        pass

    transient = resizable = minsize = protocol = title

    def destroy(self):
        if self._closing:
            return
        self._closing = True
        super().destroy()
        self.shade.destroy()


def _modal(sheet):
    old = sheet.grab_current()
    try:
        sheet.wait_visibility()
        sheet.grab_set()
    except tk.TclError:
        pass
    sheet.wait_window()
    if old is not None:
        try:
            old.grab_set()
        except tk.TclError:
            pass


def _message(title, message, choices, parent=None):
    sheet, result = Sheet(parent), [choices[-1][1]]

    def pick(value):
        result[0] = value
        sheet.destroy()

    theme.Label(sheet, title or "", size=13, bold=True, bg=theme.BG_PANEL).pack(padx=24, pady=(18, 8))
    theme.Label(sheet, message or "", bg=theme.BG_PANEL, wraplength=420).pack(padx=24)
    row = tk.Frame(sheet, bg=theme.BG_PANEL)
    row.pack(pady=18, padx=24)
    for i, (text, value) in enumerate(choices):
        theme.Button(row, text, lambda v=value: pick(v),
                     kind="primary" if i == 0 else "default").pack(side="left", padx=4)
    sheet.bind("<Escape>", lambda e: sheet.destroy())
    _modal(sheet)
    return result[0]


def _wheel_image(size, background):
    """Hue around the circle, saturation from the middle outwards."""
    from PIL import Image
    r = size / 2
    empty = tuple(int(background[i:i + 2], 16) for i in (1, 3, 5))

    def pixel(x, y):
        dx, dy = x + 0.5 - r, r - y - 0.5
        sat = math.hypot(dx, dy) / r
        if sat > 1:
            return empty
        rgb = colorsys.hsv_to_rgb(math.atan2(dy, dx) / math.tau % 1, sat, 1)
        return tuple(round(c * 255) for c in rgb)

    image = Image.new("RGB", (size, size))
    image.putdata([pixel(x, y) for y in range(size) for x in range(size)])
    return image


def _askcolor(color=None, parent=None, title="Choose color", **_):
    from PIL import ImageTk
    size, r = 220, 110
    sheet, result = Sheet(parent), [(None, None)]
    hsv = [0.0, 0.0, 1.0]
    hexa = tk.StringVar(master=sheet)
    value = tk.IntVar(master=sheet, value=100)

    def current():
        return "#%02x%02x%02x" % tuple(round(c * 255) for c in colorsys.hsv_to_rgb(*hsv))

    def show():
        hexa.set(current())
        preview.config(bg=hexa.get())
        angle, dist = hsv[0] * math.tau, hsv[1] * r
        x, y = r + math.cos(angle) * dist, r - math.sin(angle) * dist
        for ring, pad in ((outer, 7), (inner, 5)):
            wheel.coords(ring, x - pad, y - pad, x + pad, y + pad)

    def use(text):
        hsv[:] = colorsys.rgb_to_hsv(*(v / 65535 for v in sheet.winfo_rgb(text)))
        value.set(round(hsv[2] * 100))
        show()

    def pick(event):
        dx, dy = event.x - r, r - event.y
        hsv[0] = math.atan2(dy, dx) / math.tau % 1
        hsv[1] = min(1.0, math.hypot(dx, dy) / r)
        if hsv[2] < 0.05:  # picking on the wheel while on black would show nothing
            hsv[2] = 1.0
            value.set(100)
        show()

    def brightness(_v):
        if value.get() != round(hsv[2] * 100):
            hsv[2] = value.get() / 100
            show()

    def typed(_event=None):
        try:
            use(hexa.get().strip())
        except tk.TclError:
            return False
        return True

    def done():
        if hexa.get().strip().lower() != current() and not typed():
            return
        result[0] = (tuple(round(c * 255) for c in colorsys.hsv_to_rgb(*hsv)), current())
        sheet.destroy()

    theme.Label(sheet, title, size=13, bold=True, bg=theme.BG_PANEL).pack(pady=(12, 6), padx=20)
    wheel = tk.Canvas(sheet, width=size, height=size, bg=theme.BG_PANEL, highlightthickness=0,
                      cursor="crosshair")
    wheel.pack(padx=30)
    wheel.picture = ImageTk.PhotoImage(_wheel_image(size, theme.BG_PANEL), master=sheet)
    wheel.create_image(0, 0, image=wheel.picture, anchor="nw")
    outer = wheel.create_oval(0, 0, 0, 0, outline="#000000", width=2)
    inner = wheel.create_oval(0, 0, 0, 0, outline="#ffffff", width=2)
    wheel.bind("<Button-1>", pick)
    wheel.bind("<B1-Motion>", pick)
    theme.Scale(sheet, from_=0, to=100, orient="horizontal", label="Brightness", variable=value,
                command=brightness, length=220, bg=theme.BG_PANEL).pack(pady=(4, 0))
    swatches = tk.Frame(sheet, bg=theme.BG_PANEL)
    swatches.pack(pady=6)
    for c in ("#000000", "#ffffff", "#808080", "#e53935", "#fb8c00", "#fdd835", "#43a047", "#1e88e5", "#8e24aa"):
        chip = tk.Frame(swatches, bg=c, width=20, height=20, cursor="hand2",
                        highlightthickness=1, highlightbackground=theme.BORDER_LIGHT)
        chip.pack(side="left", padx=2)
        chip.bind("<Button-1>", lambda _e, c=c: use(c))
    entry_row = tk.Frame(sheet, bg=theme.BG_PANEL)
    entry_row.pack(pady=4)
    preview = tk.Frame(entry_row, width=44, height=26)
    preview.pack(side="left", padx=(0, 8))
    entry = theme.Entry(entry_row, textvariable=hexa, width=10)
    entry.pack(side="left")
    entry.bind("<Return>", typed)
    row = tk.Frame(sheet, bg=theme.BG_PANEL)
    row.pack(pady=(4, 12))
    theme.Button(row, "Use color", done, kind="primary").pack(side="left", padx=4)
    theme.Button(row, "Cancel", sheet.destroy).pack(side="left", padx=4)
    use(color or "#000000")
    _modal(sheet)
    return result[0]


class _Browser:
    def __init__(self, mode, parent=None, title=None, initialdir=None, initialfile="",
                 filetypes=(), defaultextension="", allow_folder=False, **_):
        self.mode, self.result, self.defext = mode, "", defaultextension
        self.allow_folder = allow_folder and mode == "many"
        root = parent or tk._default_root
        self.types = []
        for label, pats in filetypes or ():
            if isinstance(pats, str):
                pats = pats.replace(";", " ").split()
            self.types.append((label, [p.lower() for p in pats]))
        self.default = initialdir
        if mode == "save":
            initialdir = remembered(initialdir)
        start = os.path.abspath(os.path.expanduser(str(initialdir or _last[0])))
        while not os.path.isdir(start) and os.path.dirname(start) != start:
            start = os.path.dirname(start)
        self.cwd, self.back, self.sort, self.rev, self.confirmed = start, [], "name", False, None

        w = self.win = Sheet(root)
        w.configure(bg=theme.BG)
        theme.Label(w, title or {"open": "Open file", "many": "Open files",
                                 "dir": "Choose folder", "save": "Save file"}[mode],
                    size=12, bold=True).pack(anchor="w", padx=12, pady=(10, 0))
        if self.allow_folder:
            theme.Label(w, "Ctrl/Shift: select several apps. Ctrl+A: select all visible apps.\nAdd folder: all .djinn files in the selected folder (or current folder).",
                        muted=True, justify="left").pack(anchor="w", padx=12, pady=(4, 0))
        w.geometry("860x540")
        w.minsize(620, 360)
        w.transient(root.winfo_toplevel())
        self.icons = (_icon(w, False), _icon(w, True))

        top = theme.Frame(w)
        top.pack(fill="x", padx=10, pady=10)
        theme.Button(top, "Back", self.go_back).pack(side="left")
        theme.Button(top, "Up", lambda: self.go(os.path.dirname(self.cwd))).pack(side="left", padx=4)
        self.path = tk.StringVar(master=w)
        self.search = tk.StringVar(master=w)
        theme.Button(top, "New folder", self.new_folder).pack(side="right")
        se = theme.Entry(top, textvariable=self.search, width=16)
        se.pack(side="right", padx=4)
        theme.Label(top, "Search", muted=True).pack(side="right")
        pe = theme.Entry(top, textvariable=self.path)
        pe.pack(side="left", fill="x", expand=True, padx=(4, 10))
        pe.bind("<Return>", lambda e: self.go(os.path.expanduser(self.path.get())))
        self.search.trace_add("write", lambda *a: self.fill())

        # bottom is packed before the list so shrinking the window never hides it
        bottom = theme.Frame(w)
        bottom.pack(side="bottom", fill="x", padx=10, pady=10)
        self.status = theme.Label(w, "", size=9, muted=True, anchor="w")
        self.status.pack(side="bottom", fill="x", padx=12)
        row = theme.Frame(bottom)
        row.pack(fill="x")
        self.name = tk.StringVar(master=w, value=initialfile or "")
        if mode != "dir":
            theme.Label(row, "File name", muted=True).pack(side="left", padx=(0, 8))
            self.entry = theme.Entry(row, textvariable=self.name)
            self.entry.pack(side="left", fill="x", expand=True)
            self.entry.bind("<Return>", lambda e: self.accept())
        row2 = theme.Frame(bottom)
        row2.pack(fill="x", pady=(8, 0))
        self.kind = ttk.Combobox(row2, state="readonly", width=34,
                                 values=[f"{l}" for l, _p in self.types])
        if self.types and mode != "dir":
            self.kind.current(0)
            self.kind.pack(side="left")
            self.kind.bind("<<ComboboxSelected>>", lambda e: self.type_changed())
        self.hidden = tk.BooleanVar(master=w, value=_show_hidden[0])
        theme.Checkbutton(row2, text="Hidden files", variable=self.hidden,
                          command=self.fill).pack(side="left", padx=10)
        label = {"save": "Save", "dir": "Select folder"}.get(mode, "Open")
        theme.Button(row2, "Add selected" if self.allow_folder else label, self.accept, kind="primary").pack(side="right")
        if self.allow_folder:
            theme.Button(row2, "Add folder", self.accept_folder).pack(side="right", padx=6)
        theme.Button(row2, "Cancel", w.destroy).pack(side="right", padx=6)

        body = theme.Frame(w)
        body.pack(fill="both", expand=True, padx=10)
        side = theme.Panel(body, width=140)
        side.pack(side="left", fill="y", padx=(0, 8))
        for n, p in _places():
            lb = theme.Label(side, n[:18], bg=theme.BG_PANEL, anchor="w", width=15,
                             padx=10, pady=4, cursor="hand2")
            lb.pack(fill="x")
            lb.bind("<Button-1>", lambda e, p=p: self.go(p))
            lb.bind("<Enter>", lambda e: e.widget.config(bg=theme.BG_HOVER))
            lb.bind("<Leave>", lambda e: e.widget.config(bg=theme.BG_PANEL))
        t = self.tree = ttk.Treeview(body, columns=("size", "date"),
                                     selectmode="extended" if mode == "many" else "browse")
        for col, text, key in (("#0", "Name", "name"), ("size", "Size", "size"),
                               ("date", "Modified", "date")):
            t.heading(col, text=text, anchor="w", command=lambda k=key: self.resort(k))
        t.column("#0", width=380, stretch=True)
        t.column("size", width=90, stretch=False, anchor="e")
        t.column("date", width=140, stretch=False)
        t.tag_configure("dim", foreground=theme.FG_DISABLED)
        sb = ttk.Scrollbar(body, orient="vertical", command=t.yview)
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        t.bind("<<TreeviewSelect>>", lambda e: self.picked())
        t.bind("<Double-1>", self.double)
        t.bind("<Return>", lambda e: self.accept())
        t.bind("<BackSpace>", lambda e: self.go(os.path.dirname(self.cwd)))
        t.bind("<Control-a>", lambda e: mode == "many" and t.selection_set(
            [i for i in t.get_children() if not os.path.isdir(i)]))
        w.bind("<Escape>", lambda e: w.destroy())
        self.fill()

    def patterns(self):
        i = self.kind.current()
        return self.types[i][1] if i >= 0 else []

    def fill(self):
        t = self.tree
        t.delete(*t.get_children())
        self.path.set(self.cwd)
        _show_hidden[0] = self.hidden.get()
        query, pats = self.search.get().lower(), self.patterns()
        everything = not pats or "*" in pats or "*.*" in pats
        dirs, files = [], []
        try:
            with os.scandir(self.cwd) as entries:
                for e in entries:
                    low = e.name.lower()
                    if (e.name.startswith(".") and not _show_hidden[0]) or query not in low:
                        continue
                    try:
                        st, isdir = e.stat(), e.is_dir()
                    except OSError:
                        continue
                    if not isdir and self.mode != "dir" and not everything \
                            and not any(fnmatch.fnmatch(low, p) for p in pats):
                        continue
                    (dirs if isdir else files).append((low, st.st_size, st.st_mtime, e.path, e.name))
        except OSError as exc:
            self.status.config(text=f"Can't open this folder: {exc.strerror}")
            return
        key = {"name": 0, "size": 1, "date": 2}[self.sort]
        for group, isdir in ((dirs, True), (files, False)):
            for _low, size, mtime, path, name in sorted(group, key=lambda r: r[key], reverse=self.rev):
                t.insert("", "end", iid=path, text=" " + name, image=self.icons[isdir],
                         values=("" if isdir else _size(size),
                                 time.strftime("%Y-%m-%d %H:%M", time.localtime(mtime))),
                         tags=("dim",) if self.mode == "dir" and not isdir else ())
        self.status.config(text=f"{len(dirs)} folders, {len(files)} files")

    def go(self, path, remember=True):
        if not os.path.isdir(path):
            self.status.config(text="That folder doesn't exist.")
            return
        if remember:
            self.back.append(self.cwd)
        self.cwd = os.path.abspath(path)
        if self.allow_folder:
            self.name.set("")
        self.search.set("")
        self.fill()

    def go_back(self):
        if self.back:
            self.go(self.back.pop(), remember=False)

    def resort(self, key):
        self.rev = not self.rev if key == self.sort else False
        self.sort = key
        self.fill()

    def picked(self):
        files = [i for i in self.tree.selection() if not os.path.isdir(i)]
        if files and self.mode != "dir":
            self.name.set(os.path.basename(files[0]) if len(files) == 1
                          else f"{len(files)} files selected")

    def double(self, event):
        item = self.tree.identify_row(event.y)
        if item and os.path.isdir(item):
            self.go(item)
        elif item and self.mode != "dir":
            self.accept()

    def type_changed(self):
        pats = self.patterns()
        if self.mode == "save" and pats and pats[0].startswith("*.") and pats[0] != "*.*":
            self.name.set(os.path.splitext(self.name.get())[0] + pats[0][1:])
        self.fill()

    def new_folder(self):
        if not hasattr(self, "bar"):
            self.bar = theme.InputBar(self.win, submit_text="Create")

        def make(text):
            try:
                path = os.path.join(self.cwd, text.strip())
                os.mkdir(path)
                self.go(path)
            except OSError as exc:
                self.status.config(text=f"Couldn't create it: {exc.strerror}")

        self.bar.ask("New folder name:", on_submit=make,
                     pack_kw=dict(side="bottom", fill="x", padx=12, before=self.status))

    def finish(self, value):
        self.result = value
        _last[0] = self.cwd
        if self.mode == "save" and value:
            remember(self.default, self.cwd)
        self.win.destroy()

    def accept_folder(self):
        dirs = [i for i in self.tree.selection() if os.path.isdir(i)]
        if len(dirs) > 1:
            self.status.config(text="Select one folder, or open it first.")
            return
        folder = dirs[0] if dirs else self.cwd
        try:
            with os.scandir(folder) as entries:
                files = sorted((e.path for e in entries if e.is_file() and e.name.lower().endswith(".djinn")), key=str.casefold)
        except OSError as exc:
            self.status.config(text=f"Cannot read folder: {exc}")
            return
        if not files:
            self.status.config(text="No .djinn files in that folder.")
            return
        self.finish(tuple(files))

    def accept(self):
        sel = self.tree.selection()
        dirs = [i for i in sel if os.path.isdir(i)]
        files = [i for i in sel if not os.path.isdir(i)]
        if self.mode == "dir":
            return self.finish(dirs[0] if dirs else self.cwd)
        if self.allow_folder and files:
            return self.finish(tuple(p for p in files if p.lower().endswith(".djinn")))
        if self.allow_folder and dirs:
            return self.go(dirs[0])
        if self.mode == "many" and len(files) > 1 and self.name.get().endswith("files selected"):
            return self.finish(tuple(files))
        text = self.name.get().strip()
        if not text:
            if dirs:
                self.go(dirs[0])
            return
        path = os.path.normpath(os.path.join(self.cwd, os.path.expanduser(text)))
        if os.path.isdir(path):
            self.name.set("")
            return self.go(path)
        if self.mode == "save":
            if not os.path.splitext(path)[1]:
                pats = self.patterns()
                ext = pats[0][1:] if pats and pats[0].startswith("*.") else self.defext
                path += "" if ext == ".*" else ext
            if os.path.exists(path) and self.confirmed != path:
                self.confirmed = path
                self.status.config(text="That file already exists. Press Save again to replace it.",
                                   fg=theme.WARNING)
                return
        elif not os.path.isfile(path):
            self.status.config(text="No file with that name.", fg=theme.DANGER)
            return
        if self.allow_folder and not path.lower().endswith(".djinn"):
            self.status.config(text="Select a .djinn file.")
            return
        self.finish((path,) if self.mode == "many" else path)

    def run(self):
        w = self.win
        old = w.grab_current()
        try:
            w.wait_visibility()
            w.grab_set()
        except tk.TclError:
            pass
        (self.entry if self.mode == "save" else self.tree).focus_set()
        w.wait_window()
        if old is not None:
            try:
                old.grab_set()
            except tk.TclError:
                pass
        return self.result


def install():
    for name, mode in (("askopenfilename", "open"), ("askopenfilenames", "many"),
                       ("askdirectory", "dir"), ("asksaveasfilename", "save")):
        setattr(filedialog, name, lambda _m=mode, **kw: _Browser(_m, **kw).run())
    colorchooser.askcolor = _askcolor
    yes_no = (("Yes", True), ("No", False))
    messagebox.askyesno = lambda title=None, message=None, **kw: _message(title, message, yes_no, kw.get("parent"))
    messagebox.askokcancel = lambda title=None, message=None, **kw: _message(
        title, message, (("OK", True), ("Cancel", False)), kw.get("parent"))
    for name in ("showinfo", "showwarning", "showerror"):
        setattr(messagebox, name, lambda title=None, message=None, **kw: _message(
            title, message, (("OK", "ok"),), kw.get("parent")))
