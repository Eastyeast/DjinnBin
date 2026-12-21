"""Home-screen settings: what gets saved, how it is checked, and the Settings page.

Everything the person can change lives in one dictionary (see defaults()):

    title / title_font / title_size / title_color   the name shown at the top of the home screen
    tab_font / tab_size / tab_color                 the category tabs (color "" = automatic)
    fav_cols / list_cols / card_size     the layout
    categories                           [{"name", "color", "tools": [...]}, ...] in tab order

"Within reason": every size has a limit, and fit_size() shrinks any text that would
still be too wide for the space it is drawn in, so nothing spills out of its box.
"""
import copy
import json
import os
import re
import tkinter as tk
from tkinter import colorchooser, font as tkfont, ttk

import theme

TITLE_MAX, NAME_MAX, MAX_CATS = 28, 14, 11
TITLE_SIZE = (10, 28)
TAB_SIZE = (8, 16)
FAV_COLS = (3, 6)
LIST_COLS = (2, 4)
# card height, row step, icon size, name size
CARD_SIZES = {"Compact": (76, 92, 16, 10), "Normal": (92, 108, 20, 11), "Large": (116, 132, 24, 12)}
PALETTE = ["#04aabe", "#2652be", "#04bc7c", "#3c77be", "#0495be",
           "#16bc9e", "#2a8fbd", "#1fa77a", "#4a6fd0", "#0f9fb0"]


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def defaults(categories, colors):
    """The built-in settings. categories = {name: (tool keys...)}, colors = {name: '#rrggbb'}."""
    return {
        "remember_sessions": False, "session_overrides": {},
        "title": "Djinn Bin", "title_font": "", "title_size": 14, "title_color": "",
        "tab_font": "", "tab_size": 11, "tab_color": "",
        "fav_cols": 4, "list_cols": 3, "card_size": "Normal",
        "categories": [{"name": n, "color": colors.get(n, PALETTE[i % len(PALETTE)]),
                        "tools": list(t)} for i, (n, t) in enumerate(categories.items())],
    }


def _clamp(value, low_high, default):
    try:
        return max(low_high[0], min(low_high[1], int(value)))
    except (TypeError, ValueError):
        return default


def _color(value, default):
    return value.lower() if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value) else default


def normalize(cfg, known, base):
    """A safe copy of cfg: sizes limited, names short and unique, every tool in exactly one
    category (any tool that isn't placed goes into the last category)."""
    cfg = cfg if isinstance(cfg, dict) else {}
    overrides = cfg.get("session_overrides")
    if not isinstance(overrides, dict):
        overrides = {}
    out = {
        "remember_sessions": cfg.get("remember_sessions") is True,
        "session_overrides": {k: v for k, v in overrides.items()
                              if k in known and isinstance(v, bool)},
        "title": str(cfg.get("title", base["title"]) or "").strip()[:TITLE_MAX],
        "title_font": str(cfg.get("title_font") or ""),
        "title_size": _clamp(cfg.get("title_size"), TITLE_SIZE, base["title_size"]),
        "title_color": _color(cfg.get("title_color"), ""),
        "tab_color": _color(cfg.get("tab_color"), ""),
        "tab_font": str(cfg.get("tab_font") or ""),
        "tab_size": _clamp(cfg.get("tab_size"), TAB_SIZE, base["tab_size"]),
        "fav_cols": _clamp(cfg.get("fav_cols"), FAV_COLS, base["fav_cols"]),
        "list_cols": _clamp(cfg.get("list_cols"), LIST_COLS, base["list_cols"]),
        "card_size": cfg.get("card_size") if cfg.get("card_size") in CARD_SIZES else base["card_size"],
    }
    cats, names, placed = [], set(), set()
    for c in cfg.get("categories") or []:
        if not isinstance(c, dict) or len(cats) >= MAX_CATS:
            continue
        name = str(c.get("name") or "").strip()[:NAME_MAX]
        if not name or name.lower() in names:
            continue
        names.add(name.lower())
        tools = []
        for key in c.get("tools") or []:
            if key in known and key not in placed:
                placed.add(key)
                tools.append(key)
        cats.append({"name": name, "color": _color(c.get("color"), PALETTE[len(cats) % len(PALETTE)]),
                     "tools": tools})
    if not cats:
        cats = copy.deepcopy(base["categories"])
        placed = {k for c in cats for k in c["tools"]}
    cats[-1]["tools"] += [k for k in known if k not in placed]
    out["categories"] = cats
    out["category_layout_revision"] = cfg.get("category_layout_revision") if cfg.get("category_layout_revision") in (1, 2) else 0
    return out


def load(path, base, known):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return normalize(json.load(f), known, base)
    except Exception:
        return normalize(base, known, base)


def add_games_tab(cats, base):
    if len(cats) >= MAX_CATS or any(c["name"].casefold() == "games" for c in cats):
        return False
    default = next((c for c in base["categories"] if c["name"] == "Games"), None)
    if default is None:
        return False
    # Leave the fallback category last, including in a custom layout.
    cats.insert(max(0, len(cats) - 1), {"name": "Games", "color": default["color"], "tools": []})
    return True


def migrate_categories(cfg, base, assignments):
    """Only move previously uncategorized release games on an existing layout."""
    if cfg.get("category_layout_revision") == 2:
        return False
    cats = cfg["categories"]
    if cfg.get("category_layout_revision") == 1:
        add_games_tab(cats, base)
        games = next((c for c in cats if c["name"].casefold() == "games"), None)
        if games is None:
            return False
        for c in cats:
            if c["name"].casefold() == "extras":
                move = [k for k in c["tools"] if assignments.get(k) == "Games"]
                c["tools"] = [k for k in c["tools"] if k not in move]
                games["tools"].extend(move)
        cfg["category_layout_revision"] = 2
        return True
    by_name = {c["name"].casefold(): c for c in cats}
    missing = [c for c in base["categories"] if c["name"].casefold() not in by_name]
    if len(cats) + len(missing) > MAX_CATS:
        # Preserve custom layouts if the old default tabs cannot all fit.
        cfg["category_layout_revision"] = 1
        return migrate_categories(cfg, base, assignments)
    for c in missing:
        added = {"name": c["name"], "color": c["color"], "tools": []}
        cats.append(added)
        by_name[added["name"].casefold()] = added
    for c in cats:
        c["tools"] = [k for k in c["tools"] if k not in assignments]
    for key, category in assignments.items():
        if category.casefold() in by_name:
            by_name[category.casefold()]["tools"].append(key)
    cfg["category_layout_revision"] = 2
    return True


def save(path, cfg):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[hub] could not save settings: {exc}")
        return False


# ---------------------------------------------------------------------------
# Making text fit
# ---------------------------------------------------------------------------
_fonts = {}


def fit_size(text, family, size, bold, max_width, minimum=7):
    """The largest font size, up to `size`, at which `text` is no wider than max_width."""
    weight = "bold" if bold else "normal"
    family = family or theme.FONT_FAMILY
    for s in range(int(size), minimum - 1, -1):
        key = (family, s, weight)
        if key not in _fonts:
            _fonts[key] = tkfont.Font(family=family, size=s, weight=weight)
        if _fonts[key].measure(text) <= max_width:
            return s
    return minimum


# ---------------------------------------------------------------------------
# The Settings page
# ---------------------------------------------------------------------------
def open_page(app, base, tools):
    """Build the Settings page inside app.content. tools = [(name, key, icon), ...]."""
    root, content = app.root, app.content
    known = [key for _n, key, _i in tools]
    families = ["Default"] + sorted({f for f in tkfont.families(root) if not f.startswith("@")},
                                    key=str.lower)

    page = theme.Frame(content)
    page.pack(fill="both", expand=True)

    # Buttons stay at the bottom; everything else scrolls above them.
    bar = theme.Frame(page)
    bar.pack(side="bottom", fill="x", padx=24, pady=(6, 12))
    status = theme.Label(bar, "", muted=True)
    status.pack(side="left")
    wrap = theme.Frame(page)
    wrap.pack(side="top", fill="both", expand=True)
    scrollbar = tk.Scrollbar(wrap, orient="vertical")
    scrollbar.pack(side="right", fill="y", padx=(0, 6), pady=6)
    canvas = theme.Canvas(wrap, bg=theme.BG)
    canvas.pack(side="left", fill="both", expand=True)
    canvas.configure(yscrollcommand=scrollbar.set)
    scrollbar.configure(command=canvas.yview)
    body = theme.Frame(canvas)
    window = canvas.create_window(0, 0, window=body, anchor="nw")
    body.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window, width=e.width))

    WHEEL = ("<MouseWheel>", "<Button-4>", "<Button-5>")

    def scroll_page(event):
        canvas.yview_scroll(-3 if event.num == 4 or event.delta > 0 else 3, "units")

    def wheel(event):
        # An open drop-down list scrolls itself; the page should stay where it is.
        try:
            if event.widget.winfo_class() == "Listbox":
                return
        except Exception:  # noqa: BLE001
            return
        scroll_page(event)

    for sequence in WHEEL:
        root.bind_all(sequence, wheel)  # removed again when the page is left

    def calm(widget):
        """Over a drop-down box or number box the wheel scrolls the page, and no longer
        changes the box's value behind your back."""
        for sequence in WHEEL:
            widget.bind(sequence, lambda e: (scroll_page(e), "break")[1])
        return widget

    def combo(parent, **kw):
        return calm(ttk.Combobox(parent, state="readonly", **kw))

    def spin(parent, **kw):
        return calm(theme.Spinbox(parent, **kw))

    def say(text, bad=False):
        status.config(text=text, fg=theme.WARNING if bad else theme.FG_MUTED)

    def section(title):
        theme.SectionLabel(body, title.upper()).pack(fill="x", padx=24, pady=(18, 6))
        frame = theme.Frame(body)
        frame.pack(fill="x", padx=24)
        return frame

    # ---- variables -------------------------------------------------------
    title_var, title_font = tk.StringVar(), tk.StringVar()
    title_size, tab_size = tk.StringVar(), tk.StringVar()
    tab_font, card_size = tk.StringVar(), tk.StringVar()
    title_color, tab_color = tk.StringVar(), tk.StringVar()  # "" = automatic
    fav_cols, list_cols = tk.StringVar(), tk.StringVar()
    cats = []  # working copy: {"name" (StringVar), "color", "tools"}

    def limit(var, length):
        def trim(*_a):
            if len(var.get()) > length:
                var.set(var.get()[:length])
        var.trace_add("write", trim)

    limit(title_var, TITLE_MAX)

    def new_cat(name, color, tool_keys):
        var = tk.StringVar(value=name)
        limit(var, NAME_MAX)
        return {"name": var, "color": color, "tools": list(tool_keys)}

    remember = tk.BooleanVar()
    modes = ("Use global", "Remember", "Clear on exit")
    choices = {key: tk.StringVar() for name, key, icon in tools}

    def fill(cfg):
        remember.set(cfg["remember_sessions"])
        for key, var in choices.items():
            flag = cfg["session_overrides"].get(key)
            var.set(modes[0 if flag is None else 1 if flag else 2])
        title_var.set(cfg["title"])
        title_font.set(cfg["title_font"] or "Default")
        title_size.set(str(cfg["title_size"]))
        title_color.set(cfg.get("title_color", ""))
        tab_color.set(cfg.get("tab_color", ""))
        tab_font.set(cfg["tab_font"] or "Default")
        tab_size.set(str(cfg["tab_size"]))
        card_size.set(cfg["card_size"])
        fav_cols.set(str(cfg["fav_cols"]))
        list_cols.set(str(cfg["list_cols"]))
        cats[:] = [new_cat(c["name"], c["color"], c["tools"]) for c in cfg["categories"]]

    fill(app.cfg)

    def color_row(parent, var, _unused=None):
        """A row with a Change color button and a Reset button back to the default color."""
        row = theme.Frame(parent)
        row.pack(fill="x", pady=3)
        theme.Label(row, "Text color").pack(side="left", padx=(0, 8))
        def choose():
            result = colorchooser.askcolor(color=var.get() or theme.FG, parent=root, title="Pick a text color")
            if result and result[1]:
                var.set(result[1].lower())

        theme.Button(row, "Change color", choose).pack(side="left")
        theme.Button(row, "Reset", lambda: var.set("")).pack(side="left", padx=(8, 0))

    # ---- title -----------------------------------------------------------
    s = section("Sessions")
    theme.Checkbutton(s, text="Remember previous sessions", variable=remember).pack(anchor="w")
    theme.Label(s, "Off clears drafts on exit. Saved work and game progress stay. Crash recovery is always on.").pack(anchor="w")
    if tools:
        row = theme.Frame(s)
        row.pack(anchor="w", pady=6)
        theme.Label(row, "Per app").pack(side="left")
        selector = combo(row, values=[name for name, key, icon in tools], width=26)
        selector.current(0)
        selector.pack(side="left", padx=8)
        mode = combo(row, values=modes, width=16, textvariable=choices[tools[0][1]])
        mode.pack(side="left")
        def select_app(_event):
            mode.configure(textvariable=choices[tools[selector.current()][1]])
        selector.bind("<<ComboboxSelected>>", select_app)

    s = section("Name of the app")
    row = theme.Frame(s)
    row.pack(fill="x", pady=3)
    theme.Label(row, "Name").pack(side="left", padx=(0, 8))
    theme.Entry(row, textvariable=title_var, width=30).pack(side="left")
    theme.Label(row, "Leave empty to hide the name.").pack(side="left", padx=(12, 0))
    row = theme.Frame(s)
    row.pack(fill="x", pady=3)
    theme.Label(row, "Font").pack(side="left", padx=(0, 8))
    combo(row, textvariable=title_font, values=families, width=24).pack(side="left")
    theme.Label(row, "Size").pack(side="left", padx=(16, 8))
    spin(row, from_=TITLE_SIZE[0], to=TITLE_SIZE[1], width=4,
                  textvariable=title_size).pack(side="left")
    theme.Label(row, "Text that is too wide for the window shrinks to fit.",
                muted=True).pack(side="left", padx=(16, 0))
    color_row(s, title_color, "Default")
    title_box = tk.Frame(s, bg=theme.BG_RAISED, height=72)  # fixed size: the font can't move things
    title_box.pack(fill="x", pady=(4, 3))
    title_box.pack_propagate(False)
    title_preview = tk.Label(title_box, text="", bg=theme.BG_RAISED, fg=theme.FG, anchor="w")
    title_preview.pack(side="left", padx=12)

    # ---- tabs and layout -------------------------------------------------
    s = section("Category tabs")
    row = theme.Frame(s)
    row.pack(fill="x", pady=3)
    theme.Label(row, "Font").pack(side="left", padx=(0, 8))
    combo(row, textvariable=tab_font, values=families, width=24).pack(side="left")
    theme.Label(row, "Size").pack(side="left", padx=(16, 8))
    spin(row, from_=TAB_SIZE[0], to=TAB_SIZE[1], width=4,
                  textvariable=tab_size).pack(side="left")
    theme.Label(row, "A tab's text shrinks if it won't fit.", muted=True).pack(side="left", padx=(16, 0))
    color_row(s, tab_color, "Default")
    tab_box = tk.Frame(s, bg=theme.BG_RAISED, height=56)  # fixed size: the font can't move things
    tab_box.pack(fill="x", pady=(4, 3))
    tab_box.pack_propagate(False)
    tab_preview = tk.Label(tab_box, text="", bg=theme.BG_RAISED, fg=theme.FG, anchor="w")
    tab_preview.pack(side="left", padx=12)

    def refresh_previews(*_a):
        """Show the name and tab text in the chosen fonts and sizes, before saving."""
        def pick(font_var, size_var, limits, default):
            family = theme.FONT_FAMILY if font_var.get() in ("", "Default") else font_var.get()
            return family, _clamp(size_var.get(), limits, default)
        try:
            family, size = pick(title_font, title_size, TITLE_SIZE, base["title_size"])
            text = title_var.get().strip()
            size = fit_size(text, family, size, True, 520, 9)
            title_preview.config(text=text, font=(family, size, "bold"), fg=title_color.get() or theme.FG)
            family, size = pick(tab_font, tab_size, TAB_SIZE, base["tab_size"])
            sample = "   ".join(c["name"].get() for c in cats[:4]) or "Images   Video   Audio"
            size = fit_size(sample, family, size, True, 520, 7)
            tab_preview.config(text=sample, font=(family, size, "bold"),
                               fg=tab_color.get() or (cats[0]["color"] if cats else theme.FG))
        except Exception:  # noqa: BLE001
            pass

    for var in (title_var, title_font, title_size, tab_font, tab_size, title_color, tab_color):
        var.trace_add("write", refresh_previews)
    refresh_previews()

    s = section("Layout")
    row = theme.Frame(s)
    row.pack(fill="x", pady=3)
    theme.Label(row, "Favorites per row").pack(side="left", padx=(0, 8))
    spin(row, from_=FAV_COLS[0], to=FAV_COLS[1], width=3,
                  textvariable=fav_cols).pack(side="left")
    theme.Label(row, "Tool list columns").pack(side="left", padx=(20, 8))
    spin(row, from_=LIST_COLS[0], to=LIST_COLS[1], width=3,
                  textvariable=list_cols).pack(side="left")
    theme.Label(row, "Favorite size").pack(side="left", padx=(20, 8))
    combo(row, textvariable=card_size, values=list(CARD_SIZES), width=9).pack(side="left")

    # ---- shortcuts -------------------------------------------------------
    s = section("Menu shortcut (Linux Only)")
    row = theme.Frame(s)
    row.pack(fill="x", pady=3)
    theme.Label(row, "Optional. Djinn Bin works without it; everything else stays in its folder.",
                muted=True).pack(side="left", padx=(0, 16))

    def shortcut(action):
        try:
            import aio_shortcuts
            ok, message = getattr(aio_shortcuts, action)()
        except Exception as exc:  # noqa: BLE001
            ok, message = False, f"Could not do that: {exc}"
        say(message, not ok)

    theme.Button(row, "Add to menu", lambda: shortcut("add")).pack(side="left")
    theme.Button(row, "Remove from menu", lambda: shortcut("remove")).pack(side="left", padx=(8, 0))

    # ---- categories ------------------------------------------------------
    s = section("Categories (tab order, left to right)")
    cat_frame = theme.Frame(s)
    cat_frame.pack(fill="x")
    add_row = theme.Frame(s)
    add_row.pack(fill="x", pady=(8, 0))

    # ---- tools -----------------------------------------------------------
    s = section("Which category each tool is in")
    tool_frame = theme.Frame(s)
    tool_frame.pack(fill="x", pady=(0, 20))

    def names():
        return [c["name"].get().strip() for c in cats]

    def find(key):
        return next((c for c in cats if key in c["tools"]), None)

    def clear(frame):
        for w in frame.winfo_children():
            w.destroy()

    def pick_color(c):
        result = colorchooser.askcolor(color=c["color"], parent=root, title="Pick a color")
        if result and result[1]:
            c["color"] = result[1].lower()
            rebuild_cats()

    def swap(i, j):
        if 0 <= j < len(cats):
            cats[i], cats[j] = cats[j], cats[i]
            rebuild_cats()
            rebuild_tools()

    def remove(i):
        if len(cats) <= 1:
            say("There has to be at least one category.", True)
            return
        gone = cats.pop(i)
        cats[min(i, len(cats) - 1)]["tools"] += gone["tools"]  # its tools move to a neighbour
        say(f"Removed \"{gone['name'].get()}\". Its tools moved to \"{cats[min(i, len(cats) - 1)]['name'].get()}\".")
        rebuild_cats()
        rebuild_tools()

    def add():
        if len(cats) >= MAX_CATS:
            say(f"{MAX_CATS} categories is the most that fit.", True)
            return
        taken, n = {x.lower() for x in names()}, 1
        name = "New"
        while name.lower() in taken:
            n += 1
            name = f"New {n}"
        cats.append(new_cat(name, PALETTE[len(cats) % len(PALETTE)], []))
        rebuild_cats()
        rebuild_tools()

    def rebuild_cats():
        clear(cat_frame)
        for i, c in enumerate(cats):
            row = theme.Frame(cat_frame)
            row.pack(fill="x", pady=3)
            tk.Button(row, bg=c["color"], activebackground=c["color"], width=4, relief="flat",
                      bd=0, cursor="hand2", command=lambda c=c: pick_color(c)).pack(side="left")
            e = theme.Entry(row, textvariable=c["name"], width=16)
            e.pack(side="left", padx=8)
            e.bind("<FocusOut>", lambda _e: rebuild_tools())
            e.bind("<Return>", lambda _e: rebuild_tools())
            theme.Label(row, f"{len(c['tools'])} tools", muted=True, width=9,
                        anchor="w").pack(side="left")
            theme.Button(row, "↑", lambda i=i: swap(i, i - 1)).pack(side="left", padx=2)
            theme.Button(row, "↓", lambda i=i: swap(i, i + 1)).pack(side="left", padx=2)
            theme.Button(row, "Remove", lambda i=i: remove(i)).pack(side="left", padx=(10, 0))

    def rebuild_tools():
        clear(tool_frame)
        tool_frame.columnconfigure((0, 1), weight=1, uniform="tools")
        for n, (name, key, icon) in enumerate(sorted(tools, key=lambda t: t[0].lower())):
            cell = theme.Frame(tool_frame)
            cell.grid(row=n // 2, column=n % 2, sticky="ew", pady=2, padx=(0, 16))
            theme.Label(cell, f"{icon}  {name}", anchor="w").pack(side="left")
            holder = find(key)
            var = tk.StringVar(value=holder["name"].get().strip() if holder else "")
            box = combo(cell, textvariable=var, values=names(), width=14)
            box.pack(side="right")
            box.bind("<<ComboboxSelected>>", lambda _e, key=key, var=var: move_tool(key, var.get()))

    def move_tool(key, target_name):
        src = find(key)
        dst = next((c for c in cats if c["name"].get().strip() == target_name), None)
        if src is not None and dst is not None and src is not dst:
            src["tools"].remove(key)
            dst["tools"].append(key)
            rebuild_cats()

    theme.Button(add_row, "+ Add category", add).pack(side="left")
    rebuild_cats()
    rebuild_tools()

    # ---- save / reset / cancel -------------------------------------------
    def collect():
        taken = set()
        out_cats = []
        for c in cats:
            name = c["name"].get().strip()
            if not name:
                say("Every category needs a name.", True)
                return None
            if name.lower() in taken:
                say(f"Two categories are called \"{name}\". Give them different names.", True)
                return None
            taken.add(name.lower())
            out_cats.append({"name": name, "color": c["color"], "tools": list(c["tools"])})
        return {
            "remember_sessions": remember.get(),
            "session_overrides": {k: v.get() == modes[1] for k, v in choices.items()
                                  if v.get() != modes[0]},
            "title": title_var.get(),
            "title_font": "" if title_font.get() == "Default" else title_font.get(),
            "title_size": title_size.get(), "title_color": title_color.get(),
            "tab_font": "" if tab_font.get() == "Default" else tab_font.get(),
            "tab_size": tab_size.get(), "tab_color": tab_color.get(),
            "fav_cols": fav_cols.get(), "list_cols": list_cols.get(),
            "card_size": card_size.get(), "categories": out_cats,
        }

    def on_save():
        cfg = collect()
        if cfg is not None:
            app.apply_settings(cfg)

    def on_reset():
        fill(normalize(base, known, base))
        rebuild_cats()
        rebuild_tools()
        say("Back to the original settings. Press Save to keep them.")

    theme.Button(bar, "Save", on_save, kind="primary").pack(side="right")
    theme.Button(bar, "Cancel", app.show_home).pack(side="right", padx=(0, 8))
    theme.Button(bar, "Reset to defaults", on_reset).pack(side="right", padx=(0, 8))
