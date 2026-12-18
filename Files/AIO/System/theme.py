"""
Shared cyberpunk theme for the All-In-One Hub.

Every tool module should build its UI using the widget factories in here
(Frame, Label, Button, Entry, etc.) instead of raw tkinter, so the whole
app looks consistent — neon accents on deep void black.

Also exposes: Separator, Card, SectionLabel, Tooltip, and Button(tip="...").
init(root) picks an installed font, styles ttk widgets, and swaps classic
scrollbars for slim flat ones.
"""

import os
import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

# ---------------------------------------------------------------------------
# Palette — cyberpunk (void black + neon cyan / magenta / acid green)
# ---------------------------------------------------------------------------
BG = "#0f1117"          # void black with a hint of indigo
BG_PANEL = "#151822"    # secondary panel / topbar
BG_RAISED = "#232837"   # raised surfaces / default buttons
BG_HOVER = "#2c3244"    # hover / input fields
BG_CARD = "#1a1e2a"     # home card surface
BG_CANVAS = "#0c0e13"   # canvases / preview areas
BORDER = "#262b3b"      # muted border
BORDER_LIGHT = "#3b4259"

FG = "#eef0f6"           # cool near-white text
FG_MUTED = "#8d93a8"     # muted lavender-gray
FG_DISABLED = "#5a6075"  # disabled text
FG_ON_ACCENT = "#ffffff"

ACCENT = "#5b8cff"        # muted cyan-blue (primary-button pop / accent)
ACCENT_HOVER = "#7aa3ff"
INFO = "#5b8cff"          # muted green (dominant scheme color)
INFO_HOVER = "#7aa3ff"
DANGER = "#e8607f"        # muted red-pink
DANGER_HOVER = "#ef849c"
SELECT_BG = "#2b3f73"     # deep green selection pool
SELECT_FG = "#e8e6ff"     # light text on selection (not on solid neon buttons)
WARNING = "#ffb800"       # amber warning
SUCCESS = INFO            # alias, reads better in status code

# Spacing scale (pixels) — use these instead of ad-hoc numbers so tools line up.
PAD_XS, PAD_S, PAD_M, PAD_L, PAD_XL = 4, 8, 14, 20, 28

# Fonts. These are *preferences*: init() picks the first family that is
# actually installed, so Linux/macOS no longer fall back to a random font
# just because "Segoe UI" (Windows-only) is missing.
FONT_FAMILY = "Segoe UI"
FONT_MONO = "Consolas"
_FONT_CANDIDATES = (
    "Inter", "Noto Sans", "Segoe UI Variable Text", "Segoe UI", "Ubuntu",
    "Cantarell", "SF Pro Text", "Helvetica Neue", "DejaVu Sans", "Arial",
)
_MONO_CANDIDATES = (
    "Cascadia Mono", "Consolas", "JetBrains Mono", "Fira Code", "Ubuntu Mono",
    "DejaVu Sans Mono", "Menlo", "Monaco", "Courier New",
)

# Replace every classic tk.Scrollbar (chunky, un-themeable on Linux) with a
# slim flat one. Same constructor arguments, so tools need no changes.
PATCH_SCROLLBARS = True


def _pick_font(root, candidates, fallback):
    try:
        have = {f.lower(): f for f in tkfont.families(root)}
    except Exception:
        return fallback
    for name in candidates:
        if name.lower() in have:
            return have[name.lower()]
    return fallback


def init(root):
    """Configure the root window, fonts and ttk styles for dark mode."""
    global FONT_FAMILY, FONT_MONO
    root.configure(bg=BG)
    keep_menu_grab(root)
    FONT_FAMILY = _pick_font(root, _FONT_CANDIDATES, FONT_FAMILY)
    FONT_MONO = _pick_font(root, _MONO_CANDIDATES, "Courier")
    for name, fam, size in (
        ("TkDefaultFont", FONT_FAMILY, 10), ("TkTextFont", FONT_FAMILY, 10),
        ("TkMenuFont", FONT_FAMILY, 10), ("TkHeadingFont", FONT_FAMILY, 10),
        ("TkCaptionFont", FONT_FAMILY, 10), ("TkTooltipFont", FONT_FAMILY, 9),
        ("TkFixedFont", FONT_MONO, 10),
    ):
        try:
            tkfont.nametofont(name).configure(family=fam, size=size)
        except Exception:
            pass

    if PATCH_SCROLLBARS:
        tk.Scrollbar = _FlatScrollbar

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    # Force dark defaults on *all* classic Tk widgets (even ones that bypass
    # the theme factories) so every tool looks consistent.
    root.option_add("*Background", BG)
    root.option_add("*Foreground", FG)
    root.option_add("*selectBackground", SELECT_BG)
    root.option_add("*selectForeground", SELECT_FG)
    root.option_add("*Entry.Background", BG_HOVER)
    root.option_add("*Entry.Foreground", FG)
    root.option_add("*Entry.insertBackground", FG)
    root.option_add("*Text.Background", BG_HOVER)
    root.option_add("*Text.Foreground", FG)
    root.option_add("*Text.insertBackground", FG)
    root.option_add("*Text.highlightThickness", 1)
    root.option_add("*Text.highlightBackground", BORDER)
    root.option_add("*Text.highlightColor", INFO)
    root.option_add("*Listbox.Background", BG_HOVER)
    root.option_add("*Listbox.Foreground", FG)
    root.option_add("*Listbox.selectBackground", SELECT_BG)
    root.option_add("*Listbox.selectForeground", SELECT_FG)
    root.option_add("*Button.Background", BG_RAISED)
    root.option_add("*Button.Foreground", FG)
    root.option_add("*Button.activeBackground", BG_HOVER)
    root.option_add("*Button.activeForeground", FG)
    root.option_add("*Label.Background", BG)
    root.option_add("*Label.Foreground", FG)
    root.option_add("*Frame.Background", BG)
    root.option_add("*Canvas.Background", BG_CANVAS)
    root.option_add("*Scale.Background", BG)
    root.option_add("*Scale.troughColor", BG_RAISED)
    root.option_add("*Checkbutton.Background", BG)
    root.option_add("*Checkbutton.Foreground", FG)
    root.option_add("*Checkbutton.selectColor", BG_HOVER)
    root.option_add("*Radiobutton.Background", BG)
    root.option_add("*Radiobutton.Foreground", FG)
    root.option_add("*Radiobutton.selectColor", BG_HOVER)
    root.option_add("*Menu.Background", BG_PANEL)
    root.option_add("*Menu.Foreground", FG)
    root.option_add("*Menu.activeBackground", INFO)
    root.option_add("*Menu.activeForeground", FG_ON_ACCENT)
    root.option_add("*Menu.activeBorderWidth", 0)
    root.option_add("*Menu.borderWidth", 1)
    root.option_add("*Menu.relief", "flat")

    style.configure("TFrame", background=BG)
    style.configure("TLabel", background=BG, foreground=FG)
    style.configure("TSeparator", background=BORDER)

    # --- Notebook: flat tabs, no white clam bevels, no dotted focus box ----
    style.configure(
        "TNotebook", background=BG, borderwidth=0, bordercolor=BG,
        lightcolor=BG, darkcolor=BG, tabmargins=(0, 6, 0, 0),
    )
    style.configure(
        "TNotebook.Tab",
        background=BG_RAISED, foreground=FG_MUTED,
        padding=(18, 9), borderwidth=0, bordercolor=BG,
        lightcolor=BG_RAISED, darkcolor=BG_RAISED,
        font=(FONT_FAMILY, 10),
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", BG_HOVER), ("active", BG_HOVER)],
        foreground=[("selected", INFO), ("active", FG)],
        lightcolor=[("selected", BG_HOVER), ("active", BG_HOVER)],
        darkcolor=[("selected", BG_HOVER), ("active", BG_HOVER)],
    )
    style.layout("TNotebook.Tab", [("Notebook.tab", {"sticky": "nswe", "children": [
        ("Notebook.padding", {"side": "top", "sticky": "nswe", "children": [
            ("Notebook.label", {"side": "top", "sticky": ""})]})]})])

    # --- Scrollbars: slim, flat, arrow-less ---------------------------------
    style.configure(
        "TScrollbar",
        background=BORDER_LIGHT, troughcolor=BG, bordercolor=BG,
        lightcolor=BORDER_LIGHT, darkcolor=BORDER_LIGHT,
        arrowcolor=FG_MUTED, relief="flat", arrowsize=11, borderwidth=0,
        gripcount=0,
    )
    style.map(
        "TScrollbar",
        background=[("pressed", ACCENT), ("active", "#5a5a7c")],
        lightcolor=[("pressed", ACCENT), ("active", "#5a5a7c")],
        darkcolor=[("pressed", ACCENT), ("active", "#5a5a7c")],
    )
    for orient, sticky in (("Vertical", "ns"), ("Horizontal", "we")):
        name = f"{orient}.TScrollbar"
        style.layout(name, [(f"{orient}.Scrollbar.trough", {"sticky": sticky, "children": [
            (f"{orient}.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
        style.configure(name, background=BORDER_LIGHT, troughcolor=BG, bordercolor=BG,
                        lightcolor=BORDER_LIGHT, darkcolor=BORDER_LIGHT, arrowsize=11,
                        gripcount=0)
        style.map(
            name,
            background=[("pressed", ACCENT), ("active", "#5a5a7c")],
            lightcolor=[("pressed", ACCENT), ("active", "#5a5a7c")],
            darkcolor=[("pressed", ACCENT), ("active", "#5a5a7c")],
        )

    # --- Treeview (Notes list, Torrent client, Duplicate Finder, etc.) -----
    style.configure(
        "Treeview",
        background=BG_HOVER, foreground=FG, fieldbackground=BG_HOVER,
        borderwidth=0, bordercolor=BORDER, lightcolor=BG_HOVER, darkcolor=BG_HOVER,
        rowheight=30, font=(FONT_FAMILY, 10),
    )
    style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])  # no focus box
    style.configure(
        "Treeview.Heading",
        background=BG_RAISED, foreground=FG, relief="flat", borderwidth=0,
        bordercolor=BG, lightcolor=BG_RAISED, darkcolor=BG_RAISED,
        padding=(8, 7), font=(FONT_FAMILY, 10, "bold"),
    )
    style.map(
        "Treeview",
        background=[("selected", SELECT_BG)],
        foreground=[("selected", SELECT_FG)],
    )
    style.map(
        "Treeview.Heading",
        background=[("active", BG_HOVER)],
    )

    # --- Sliders -------------------------------------------------------------
    for orient in ("Horizontal", "Vertical"):
        style.configure(
            f"{orient}.TScale", background=ACCENT, troughcolor=BG_RAISED,
            bordercolor=BG, lightcolor=ACCENT, darkcolor=ACCENT,
        )
        style.map(
            f"{orient}.TScale",
            background=[("active", ACCENT_HOVER)],
            lightcolor=[("active", ACCENT_HOVER)],
            darkcolor=[("active", ACCENT_HOVER)],
        )

    # --- ttk inputs (used by a few tools directly) --------------------------
    style.configure(
        "TEntry", fieldbackground=BG_HOVER, foreground=FG, insertcolor=FG,
        bordercolor=BORDER, lightcolor=BG_HOVER, darkcolor=BG_HOVER, padding=6,
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", INFO)],
        lightcolor=[("focus", INFO)], darkcolor=[("focus", INFO)],
        fieldbackground=[("disabled", BG_PANEL)],
        foreground=[("disabled", FG_DISABLED)],
    )
    style.configure(
        "TSpinbox",
        fieldbackground=BG_HOVER, background=BG_RAISED, foreground=FG,
        arrowcolor=FG, bordercolor=BORDER, lightcolor=BG_HOVER, darkcolor=BG_HOVER,
        padding=4,
    )
    style.map("TSpinbox", bordercolor=[("focus", INFO)])

    style.configure(
        "TCombobox",
        fieldbackground=BG_HOVER, background=BG_RAISED, foreground=FG,
        arrowcolor=FG, bordercolor=BORDER,
        lightcolor=BG_HOVER, darkcolor=BG_HOVER, padding=5,
    )
    # The line above only covers the combobox's *default* state. Every
    # combobox in this app is used with state="readonly" (or gets set to
    # "disabled" when a field doesn't apply), and ttk's built-in "clam"
    # theme has its own state-based overrides for exactly those two states
    # that take priority over the plain style.configure above -- readonly
    # normally resolves to a light gray fieldbackground (#dcdad5) with the
    # foreground we set above, which is how you get near-invisible light
    # text on a near-white box even though the "default" state looks fine.
    # Mapping fieldbackground/foreground/background explicitly for
    # "readonly" and "disabled" is what actually fixes every dropdown
    # across the app (Converter, AI Upscaler, Background Remover,
    # Torrent Client, etc.) since they all share this one ttk.Style.
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", BG_HOVER), ("disabled", BG_RAISED)],
        foreground=[("readonly", FG), ("disabled", FG_MUTED)],
        background=[("readonly", BG_RAISED), ("disabled", BG_RAISED)],
        arrowcolor=[("disabled", FG_MUTED)],
        selectbackground=[("readonly", BG_HOVER), ("disabled", BG_RAISED)],
        selectforeground=[("readonly", FG), ("disabled", FG_MUTED)],
        bordercolor=[("focus", INFO)],
    )
    # The dropdown *list* that pops open below a combobox is a separate,
    # plain Tk Listbox that ttk creates on the fly -- it doesn't use ttk
    # styles at all, only Tk's old option database. Without these, the
    # popped-open list is plain white-on-black system default regardless
    # of anything configured above.
    root.option_add("*TCombobox*Listbox.background", BG_HOVER)
    root.option_add("*TCombobox*Listbox.foreground", FG)
    root.option_add("*TCombobox*Listbox.selectBackground", SELECT_BG)
    root.option_add("*TCombobox*Listbox.selectForeground", SELECT_FG)
    root.option_add("*TCombobox*Listbox.font", (FONT_FAMILY, 10))

    style.configure(
        "TCheckbutton", background=BG, foreground=FG,
        indicatorbackground=BG_HOVER, indicatorforeground=FG_ON_ACCENT,
        bordercolor=BORDER, focuscolor=BG,
    )
    style.map(
        "TCheckbutton",
        background=[("active", BG)], foreground=[("disabled", FG_DISABLED)],
        indicatorbackground=[("selected", INFO), ("active", BG_RAISED)],
    )
    style.configure(
        "TRadiobutton", background=BG, foreground=FG,
        indicatorbackground=BG_HOVER, indicatorforeground=FG_ON_ACCENT,
        bordercolor=BORDER, focuscolor=BG,
    )
    style.map(
        "TRadiobutton",
        background=[("active", BG)], foreground=[("disabled", FG_DISABLED)],
        indicatorbackground=[("selected", INFO), ("active", BG_RAISED)],
    )
    style.configure(
        "TButton", background=BG_RAISED, foreground=FG, bordercolor=BORDER,
        lightcolor=BG_RAISED, darkcolor=BG_RAISED, focuscolor=BG_RAISED,
        relief="flat", padding=(12, 6),
    )
    style.map(
        "TButton",
        background=[("active", BG_HOVER), ("disabled", BG_PANEL)],
        foreground=[("disabled", FG_DISABLED)],
        bordercolor=[("focus", INFO)],
    )
    style.configure(
        "TLabelframe", background=BG, bordercolor=BORDER,
        lightcolor=BG, darkcolor=BG, relief="solid", borderwidth=1,
    )
    style.configure(
        "TLabelframe.Label", background=BG, foreground=INFO,
        font=(FONT_FAMILY, 10, "bold"),
    )
    style.configure("TPanedwindow", background=BG)
    style.configure("Sash", sashthickness=6, background=BORDER, bordercolor=BG,
                    lightcolor=BORDER, darkcolor=BORDER, gripcount=0)

    # --- Progress bars -------------------------------------------------------
    for orient in ("Horizontal", "Vertical"):
        style.configure(
            f"{orient}.TProgressbar",
            background=ACCENT, troughcolor=BG_RAISED, bordercolor=BG_RAISED,
            lightcolor=ACCENT, darkcolor=ACCENT, thickness=8,
        )


    install_edit_menu(root)

    # Every tool's Open / Save / folder dialog uses the dark browser.
    try:
        import aio_filedialog
        aio_filedialog.install()
    except Exception as exc:  # keep Tk's own dialogs if it can't load
        print(f"[theme] file browser unavailable: {exc}")



# --- Right-click Cut / Copy / Paste / Delete for every text field --------------
_EDIT_CLASSES = ("Entry", "TEntry", "Spinbox", "TSpinbox", "TCombobox", "Text")


def _edit_state(w):
    """Return (is_text_widget, editable, has_selection, has_content)."""
    is_text = w.winfo_class() == "Text"
    try:
        state = str(w.cget("state"))
    except tk.TclError:
        state = "normal"
    try:  # ttk widgets keep readonly/disabled in their state flags
        flags = {str(f) for f in w.state()}
    except (AttributeError, tk.TclError):
        flags = set()
    editable = state == "normal" and not ({"readonly", "disabled"} & flags)
    if is_text:
        has_sel = bool(w.tag_ranges("sel"))
        has_content = bool(w.get("1.0", "end-1c"))
    else:
        try:
            has_sel = bool(w.tk.call(w._w, "selection", "present"))
        except tk.TclError:
            has_sel = False
        has_content = bool(w.get())
    return is_text, editable, has_sel, has_content


def _edit_menu_popup(event):
    w = event.widget
    # Tools that built their own menu for this widget (Notes, OCR, Password
    # Manager, Snipping Tool) keep it; showing ours too would stack two menus.
    try:
        if w.bind("<Button-3>") or w.bind("<Button-2>"):
            return None
    except tk.TclError:
        return None
    is_text, editable, has_sel, has_content = _edit_state(w)
    if w.winfo_class() == "TCombobox" and not editable:
        return None  # a pick-only dropdown has nothing to edit

    # With nothing selected, put the cursor where the click was so Paste lands there.
    if not has_sel:
        try:
            if is_text:
                w.mark_set("insert", f"@{event.x},{event.y}")
            else:
                w.icursor(f"@{event.x}")
        except tk.TclError:
            pass
    try:
        w.focus_set()
    except tk.TclError:
        pass

    def selected():
        try:
            return w.get("sel.first", "sel.last") if is_text else w.selection_get()
        except tk.TclError:
            return ""

    def delete_sel():
        try:
            w.delete("sel.first", "sel.last")
        except tk.TclError:
            pass

    def copy():
        text = selected()
        if text:
            w.clipboard_clear()
            w.clipboard_append(text)

    def cut():
        copy()
        delete_sel()

    def paste():
        try:
            clip = w.clipboard_get()
        except tk.TclError:
            return
        if _edit_state(w)[2]:
            delete_sel()
        w.insert("insert", clip)
        if is_text:
            w.see("insert")

    def select_all():
        if is_text:
            w.tag_add("sel", "1.0", "end-1c")
            w.mark_set("insert", "end-1c")
        else:
            w.selection_range(0, "end")
            w.icursor("end")

    try:
        w.clipboard_get()
        can_paste = True
    except tk.TclError:
        can_paste = False

    on = lambda ok: "normal" if ok else "disabled"
    menu = tk.Menu(w, tearoff=0, bg=BG_RAISED, fg=FG, bd=0,
                   activebackground=SELECT_BG, activeforeground=SELECT_FG,
                   disabledforeground=FG_DISABLED)
    menu.add_command(label="Cut", command=cut, state=on(editable and has_sel))
    menu.add_command(label="Copy", command=copy, state=on(has_sel))
    menu.add_command(label="Paste", command=paste, state=on(editable and can_paste))
    menu.add_command(label="Delete", command=delete_sel, state=on(editable and has_sel))
    menu.add_separator()
    menu.add_command(label="Select All", command=select_all, state=on(has_content))
    try:
        menu.tk_popup(event.x_root, event.y_root)
    finally:
        menu.grab_release()
    return "break"


def keep_menu_grab(root):
    """Make popup menus close when you click somewhere else (Linux).

    tk_popup() grabs the mouse so that an outside click closes the menu, and Tk
    drops that grab itself once the menu closes. Tools call grab_release()
    straight after tk_popup(), which throws the grab away while the menu is
    still open and leaves it stuck on screen.
    """
    if root.tk.call("tk", "windowingsystem") == "x11":
        tk.Menu.grab_release = lambda self: None


def install_edit_menu(root):
    """Give every text field in the app a right-click edit menu."""
    buttons = ("<Button-3>",)
    if root.tk.call("tk", "windowingsystem") == "aqua":
        buttons += ("<Button-2>", "<Control-Button-1>")
    for cls in _EDIT_CLASSES:
        for seq in buttons:
            root.bind_class(cls, seq, _edit_menu_popup)

class _FlatScrollbar(ttk.Scrollbar):
    """Drop-in for tk.Scrollbar that renders as a slim themed ttk scrollbar.

    Accepts (and ignores) the classic styling options such as bg, troughcolor,
    activebackground or width, so existing calls keep working unchanged.
    """

    _KEEP = ("command", "orient", "takefocus", "cursor")

    def __init__(self, master=None, cnf=None, **kw):
        opts = dict(cnf or {})
        opts.update(kw)
        clean = {k: v for k, v in opts.items() if k in self._KEEP}
        horizontal = str(clean.get("orient", "vertical")).lower().startswith("h")
        clean["style"] = "Horizontal.TScrollbar" if horizontal else "Vertical.TScrollbar"
        super().__init__(master, **clean)

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, str):
            return super().configure(cnf)
        opts = dict(cnf or {})
        opts.update(kw)
        clean = {k: v for k, v in opts.items() if k in self._KEEP and k != "orient"}
        if clean:
            return super().configure(**clean)
        return super().configure()

    config = configure

    def __setitem__(self, key, value):
        if key in self._KEEP and key != "orient":
            super().__setitem__(key, value)


# ---------------------------------------------------------------------------
# Widget factories
# ---------------------------------------------------------------------------
def Frame(parent, **kw):
    kw.setdefault("bg", BG)
    return tk.Frame(parent, **kw)


def Panel(parent, **kw):
    kw.setdefault("bg", BG_PANEL)
    return tk.Frame(parent, **kw)


def Label(parent, text="", size=10, bold=False, muted=False, **kw):
    kw.setdefault("bg", BG)
    kw.setdefault("fg", FG_MUTED if muted else FG)
    weight = "bold" if bold else "normal"
    kw.setdefault("font", (FONT_FAMILY, size, weight))
    return tk.Label(parent, text=text, **kw)


def Title(parent, text, size=16, neon=False, **kw):
    """Title label. neon=True uses electric cyan for cyberpunk headers."""
    lbl = Label(parent, text=text, size=size, bold=True, **kw)
    if neon:
        lbl.configure(fg=INFO)
    return lbl


_BUTTON_PALETTES = {
    "default": (BG_RAISED, FG, BG_HOVER, BG_RAISED),
    "primary": (ACCENT, FG_ON_ACCENT, ACCENT_HOVER, ACCENT),
    "info": (INFO, FG_ON_ACCENT, INFO_HOVER, INFO),
    "danger": (DANGER, FG_ON_ACCENT, DANGER_HOVER, DANGER),
}

# Widgets that resize with the main window
_SCALE = 1.0
_SCALABLE_BUTTONS = []
_SCALABLE_LABELS = []


def apply_scale(scale: float):
    """Resize registered buttons/labels to match the current window size."""
    global _SCALE
    scale = max(0.8, min(1.4, float(scale)))
    if abs(scale - _SCALE) < 0.02:
        return
    _SCALE = scale

    alive_btns = []
    for btn in _SCALABLE_BUTTONS:
        try:
            if not btn.winfo_exists():
                continue
            base = getattr(btn, "_base_size", 10)
            bpadx = getattr(btn, "_base_padx", 12)
            bpady = getattr(btn, "_base_pady", 6)
            size = max(8, int(round(base * scale)))
            padx = max(4, int(round(bpadx * scale)))
            pady = max(2, int(round(bpady * scale)))
            btn.configure(font=(FONT_FAMILY, size), padx=padx, pady=pady)
            alive_btns.append(btn)
        except Exception:
            pass
    _SCALABLE_BUTTONS[:] = alive_btns

    alive_lbls = []
    for lbl in _SCALABLE_LABELS:
        try:
            if not lbl.winfo_exists():
                continue
            base = getattr(lbl, "_base_size", 10)
            bold = getattr(lbl, "_base_bold", False)
            size = max(8, int(round(base * scale)))
            weight = "bold" if bold else "normal"
            lbl.configure(font=(FONT_FAMILY, size, weight))
            alive_lbls.append(lbl)
        except Exception:
            pass
    _SCALABLE_LABELS[:] = alive_lbls


def _blend_hex(hex_a: str, hex_b: str, t: float) -> str:
    """Blend two '#rrggbb' colors; t=0 -> hex_a, t=1 -> hex_b."""
    a = hex_a.lstrip("#")
    b = hex_b.lstrip("#")
    ar, ag, ab = int(a[0:2], 16), int(a[2:4], 16), int(a[4:6], 16)
    br, bg_, bb = int(b[0:2], 16), int(b[2:4], 16), int(b[4:6], 16)
    r = round(ar + (br - ar) * t)
    g = round(ag + (bg_ - ag) * t)
    bl = round(ab + (bb - ab) * t)
    return f"#{r:02x}{g:02x}{bl:02x}"


def Button(parent, text, command=None, kind="default", size=10, **kw):
    bg, fg, hover, glow = _BUTTON_PALETTES.get(kind, _BUTTON_PALETTES["default"])
    bg = kw.pop("bg", kw.pop("background", bg))
    fg = kw.pop("fg", kw.pop("foreground", fg))
    hover = kw.pop("activebackground", bg if bg != _BUTTON_PALETTES.get(kind, _BUTTON_PALETTES["default"])[0] else hover)
    active_fg = kw.pop("activeforeground", fg)
    glow = kw.pop("highlightbackground", glow)
    padx = kw.pop("padx", 12)
    pady = kw.pop("pady", 6)
    tip = kw.pop("tip", None)  # optional hover hint
    # Apply current window scale immediately
    scaled_size = max(8, int(round(size * _SCALE)))
    scaled_padx = max(4, int(round(padx * _SCALE)))
    scaled_pady = max(2, int(round(pady * _SCALE)))
    kw.setdefault("font", (FONT_FAMILY, scaled_size))
    # Neon kinds get a glowing highlight ring; default gets a 1px outline.
    ht = kw.pop("highlightthickness", 1)
    try:
        rgb = parent.winfo_rgb(bg)
        hex_bg = "#%02x%02x%02x" % tuple(v // 257 for v in rgb)
    except tk.TclError:
        hex_bg = BG
    disabled_bg = _blend_hex(hex_bg, BG, 0.6) if kind != "default" else bg
    initial_state = kw.get("state")
    starts_disabled = initial_state in ("disabled", tk.DISABLED)
    init_bg = disabled_bg if (kind != "default" and starts_disabled) else bg
    init_glow = disabled_bg if (kind != "default" and starts_disabled) else glow
    kw.setdefault("disabledforeground", FG_MUTED if kind != "default" else FG_DISABLED)
    btn = tk.Button(
        parent,
        text=text,
        command=command,
        bg=init_bg,
        fg=fg,
        activebackground=hover,
        activeforeground=active_fg,
        relief=kw.pop("relief", "flat"),
        bd=kw.pop("bd", kw.pop("borderwidth", 0)),
        padx=scaled_padx,
        pady=scaled_pady,
        cursor=kw.pop("cursor", "hand2"),
        highlightthickness=ht,
        highlightbackground=init_glow,
        highlightcolor=kw.pop("highlightcolor", ACCENT if kind == "default" else FG),
        **kw,
    )
    btn._base_size = size
    btn._base_padx = padx
    btn._base_pady = pady
    btn._btn_kind = kind
    btn._btn_bg = bg
    btn._btn_hover = hover
    btn._btn_glow = glow
    _SCALABLE_BUTTONS.append(btn)

    if kind != "default":
        # Plain Tk only swaps the text to a system gray when a button is
        # disabled — it leaves the bright neon background untouched. On a
        # colorful "primary"/"info"/"danger" button that gray-on-neon
        # combo is nearly unreadable (e.g. a disabled pink "Stop
        # Recording" button). Dim the whole button toward the background
        # instead, and keep the text a legible muted color.
        disabled_fg = FG_MUTED
        base_configure = btn.configure

        def _state_aware_configure(*args, **kwargs):
            result = base_configure(*args, **kwargs)
            new_state = kwargs.get("state")
            if new_state is None and args and isinstance(args[0], dict):
                new_state = args[0].get("state")
            if new_state in ("disabled", tk.DISABLED):
                base_configure(
                    bg=disabled_bg,
                    disabledforeground=disabled_fg,
                    highlightbackground=disabled_bg,
                )
            elif new_state in ("normal", tk.NORMAL):
                base_configure(bg=bg, fg=fg, highlightbackground=glow)
            return result

        btn.configure = _state_aware_configure
        btn.config = _state_aware_configure

    def on_enter(_e):
        # Respect persistent tool-mode highlight (e.g. video editor Pointer)
        if getattr(btn, "_persistent_active", False):
            return
        if str(btn["state"]) == tk.DISABLED:
            return
        btn.config(bg=hover)
        if kind != "default":
            btn.config(highlightbackground=hover)
        else:
            btn.config(highlightbackground=hover)

    def on_leave(_e):
        if getattr(btn, "_persistent_active", False):
            return
        if str(btn["state"]) == tk.DISABLED:
            btn.config(bg=disabled_bg if kind != "default" else bg)
            return
        btn.config(bg=bg)
        if kind != "default":
            btn.config(highlightbackground=glow)
        else:
            btn.config(highlightbackground=glow)

    btn.bind("<Enter>", on_enter)
    btn.bind("<Leave>", on_leave)
    if tip:
        Tooltip(btn, tip)
    return btn


def CardButton(parent, text, command=None, icon="", size=10, **kw):
    """Rounded home-screen tile: icon left, name right. Works with Tab/Enter."""
    tile = tk.Canvas(parent, bg=BG, width=10, height=38, highlightthickness=0,
                     cursor="hand2", takefocus=1)
    state = {"hover": False, "focus": False}

    def draw(_e=None):
        w, h, r = tile.winfo_width(), tile.winfo_height(), 12
        if w < 20:
            return
        x2, y2 = w - 2, h - 2
        pts = (1+r, 1, 1+r, 1, x2-r, 1, x2-r, 1, x2, 1, x2, 1+r, x2, 1+r, x2, y2-r,
               x2, y2-r, x2, y2, x2-r, y2, x2-r, y2, 1+r, y2, 1+r, y2, 1, y2,
               1, y2-r, 1, y2-r, 1, 1+r, 1, 1+r, 1, 1)
        on = state["hover"] or state["focus"]
        tile.delete("all")
        if on:  # no box until you point at it
            tile.create_polygon(pts, smooth=True, fill=BG_RAISED, outline=BG_RAISED)
        tile.create_text(18, h / 2, text=icon, fill=ACCENT if on else INFO,
                         font=(FONT_FAMILY, 12))
        tile.create_text(36, h / 2, text=text, fill=FG, anchor="w",
                         width=max(w - 40, 40), font=(FONT_FAMILY, size))

    def set_state(key, value):
        state[key] = value
        draw()

    def fire(_e=None):
        if command:
            command()

    tile.bind("<Configure>", draw)
    tile.bind("<Enter>", lambda _e: set_state("hover", True))
    tile.bind("<Leave>", lambda _e: set_state("hover", False))
    tile.bind("<FocusIn>", lambda _e: set_state("focus", True))
    tile.bind("<FocusOut>", lambda _e: set_state("focus", False))
    for seq in ("<Button-1>", "<Return>", "<space>"):
        tile.bind(seq, fire)
    return tile


def Entry(parent, textvariable=None, **kw):
    kw.setdefault("bg", BG_HOVER)
    kw.setdefault("fg", FG)
    kw.setdefault("insertbackground", INFO)
    kw.setdefault("relief", "flat")
    kw.setdefault("highlightthickness", 1)
    kw.setdefault("highlightbackground", BORDER)
    kw.setdefault("highlightcolor", INFO)  # neon focus ring
    kw.setdefault("bd", 6)
    kw.setdefault("disabledbackground", BG_PANEL)
    kw.setdefault("disabledforeground", FG_DISABLED)
    kw.setdefault("readonlybackground", BG_RAISED)
    if textvariable is not None:
        kw["textvariable"] = textvariable
    return tk.Entry(parent, **kw)


def Listbox(parent, **kw):
    kw.setdefault("bg", BG_HOVER)
    kw.setdefault("fg", FG)
    kw.setdefault("selectbackground", SELECT_BG)
    kw.setdefault("selectforeground", SELECT_FG)
    kw.setdefault("relief", "flat")
    kw.setdefault("bd", 0)
    kw.setdefault("activestyle", "none")  # no underline on the "active" row
    kw.setdefault("highlightthickness", 1)
    kw.setdefault("highlightbackground", BORDER)
    kw.setdefault("highlightcolor", INFO)
    return tk.Listbox(parent, **kw)


def Text(parent, **kw):
    kw.setdefault("bg", BG_HOVER)
    kw.setdefault("fg", FG)
    kw.setdefault("insertbackground", FG)
    kw.setdefault("selectbackground", SELECT_BG)
    kw.setdefault("selectforeground", SELECT_FG)
    kw.setdefault("relief", "flat")
    kw.setdefault("bd", 6)
    kw.setdefault("highlightthickness", 1)
    kw.setdefault("highlightbackground", BORDER)  # no default white outline
    kw.setdefault("highlightcolor", INFO)
    return tk.Text(parent, **kw)


def Canvas(parent, **kw):
    kw.setdefault("bg", BG_CANVAS)
    kw.setdefault("highlightthickness", 0)
    return tk.Canvas(parent, **kw)


def Scale(parent, **kw):
    kw.setdefault("bg", BG)
    kw.setdefault("fg", FG_MUTED)
    kw.setdefault("troughcolor", BG_RAISED)
    kw.setdefault("highlightthickness", 0)
    kw.setdefault("bd", 1)
    kw.setdefault("relief", "flat")
    # A flat Tk slider is drawn in the widget background color (invisible on a
    # dark theme), so keep a thin raised edge: crisp outline, still visible.
    kw.setdefault("sliderrelief", "raised")
    kw.setdefault("sliderlength", 16)
    kw.setdefault("width", 12)
    kw.setdefault("activebackground", ACCENT)
    kw.setdefault("font", (FONT_FAMILY, 9))
    return tk.Scale(parent, **kw)


def Spinbox(parent, **kw):
    kw.setdefault("bg", BG_HOVER)
    kw.setdefault("fg", FG)
    kw.setdefault("relief", "flat")
    kw.setdefault("buttonbackground", BG_RAISED)
    kw.setdefault("insertbackground", FG)
    kw.setdefault("disabledbackground", BG_PANEL)
    kw.setdefault("disabledforeground", FG_DISABLED)
    kw.setdefault("readonlybackground", BG_RAISED)
    kw.setdefault("highlightthickness", 1)
    kw.setdefault("highlightbackground", BORDER)
    kw.setdefault("highlightcolor", INFO)
    return tk.Spinbox(parent, **kw)


def Checkbutton(parent, **kw):
    kw.setdefault("bg", BG)
    kw.setdefault("fg", FG)
    kw.setdefault("selectcolor", BG_HOVER)
    kw.setdefault("activebackground", BG)
    kw.setdefault("activeforeground", INFO)
    kw.setdefault("disabledforeground", FG_DISABLED)
    kw.setdefault("highlightthickness", 0)
    kw.setdefault("bd", 0)
    kw.setdefault("cursor", "hand2")
    return tk.Checkbutton(parent, **kw)


def Radiobutton(parent, **kw):
    kw.setdefault("bg", BG)
    kw.setdefault("fg", FG)
    kw.setdefault("selectcolor", BG_HOVER)
    kw.setdefault("activebackground", BG)
    kw.setdefault("activeforeground", INFO)
    kw.setdefault("disabledforeground", FG_DISABLED)
    kw.setdefault("highlightthickness", 0)
    kw.setdefault("bd", 0)
    kw.setdefault("cursor", "hand2")
    return tk.Radiobutton(parent, **kw)


def notebook(parent, **kw):
    return ttk.Notebook(parent, **kw)


def Progressbar(parent, **kw):
    kw.setdefault("orient", "horizontal")
    kw.setdefault("mode", "determinate")
    if str(kw["orient"]).lower().startswith("v"):
        kw.setdefault("style", "Vertical.TProgressbar")
    else:
        kw.setdefault("style", "Horizontal.TProgressbar")
    return ttk.Progressbar(parent, **kw)


# ---------------------------------------------------------------------------
# Extra building blocks (new, optional — existing tools don't need them)
# ---------------------------------------------------------------------------
def Separator(parent, vertical=False, **kw):
    """Thin divider line."""
    kw.setdefault("bg", BORDER)
    if vertical:
        kw.setdefault("width", 1)
        return tk.Frame(parent, **kw)
    kw.setdefault("height", 1)
    return tk.Frame(parent, **kw)


def Card(parent, **kw):
    """Bordered raised surface for grouping related controls."""
    kw.setdefault("bg", BG_CARD)
    kw.setdefault("highlightthickness", 1)
    kw.setdefault("highlightbackground", BORDER)
    kw.setdefault("highlightcolor", BORDER)
    return tk.Frame(parent, **kw)


def SectionLabel(parent, text, **kw):
    """Small uppercase caption for sections inside a tool."""
    kw.setdefault("bg", BG)
    kw.setdefault("fg", ACCENT)
    kw.setdefault("font", (FONT_FAMILY, 10, "bold"))
    kw.setdefault("anchor", "w")
    return tk.Label(parent, text=text, **kw)


class Tooltip:
    """Small dark hover hint:  theme.Tooltip(widget, "What this does")."""

    def __init__(self, widget, text, delay=450):
        self.widget, self.text, self.delay = widget, text, delay
        self._after = None
        self._tip = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")
        widget.bind("<Destroy>", self._hide, add="+")

    def _schedule(self, _e=None):
        self._cancel()
        self._after = self.widget.after(self.delay, self._show)

    def _cancel(self):
        if self._after is not None:
            try:
                self.widget.after_cancel(self._after)
            except Exception:
                pass
            self._after = None

    def _show(self):
        self._after = None
        if self._tip is not None or not self.text:
            return
        try:
            x = self.widget.winfo_pointerx() + 14
            y = self.widget.winfo_pointery() + 18
            tip = tk.Toplevel(self.widget)
            tip.wm_overrideredirect(True)
            tip.wm_geometry(f"+{x}+{y}")
            tip.configure(bg=BORDER_LIGHT)
            tk.Label(
                tip, text=self.text, bg=BG_RAISED, fg=FG, justify="left",
                font=(FONT_FAMILY, 9), padx=8, pady=4, wraplength=320,
            ).pack(padx=1, pady=1)
            self._tip = tip
        except Exception:
            self._tip = None

    def _hide(self, _e=None):
        self._cancel()
        if self._tip is not None:
            try:
                self._tip.destroy()
            except Exception:
                pass
            self._tip = None


# ---------------------------------------------------------------------------
# Inline notification widgets
#
# These replace tkinter.messagebox / simpledialog popups. Popups steal
# focus into a separate OS window, block the caller until dismissed, and
# look inconsistent with the rest of the dark theme. Every tool should use
# these instead so notifications and confirmations happen inline, in place.
# ---------------------------------------------------------------------------
class StatusLine:
    """Inline replacement for messagebox.showinfo/showwarning/showerror.

    A single-line label that changes color with the kind of message.
    Unlike a popup, it never blocks -- call .info()/.warning()/.error()
    to update it and move on.

        status = theme.StatusLine(parent)
        status.pack(anchor="w", padx=12, pady=(0, 4))
        status.info("Scan complete.")
        status.error("Could not read a frame for cropping.")
        status.clear()
    """

    _COLORS = {
        "muted": FG_MUTED,
        "info": INFO,
        "success": ACCENT,
        "warning": WARNING,
        "error": DANGER,
    }

    def __init__(self, parent, size=9, **kw):
        self.label = Label(parent, text="", size=size, muted=True, **kw)

    def pack(self, *a, **kw):
        self.label.pack(*a, **kw)
        return self

    def grid(self, *a, **kw):
        self.label.grid(*a, **kw)
        return self

    def set(self, text, kind="muted"):
        self.label.config(text=text, fg=self._COLORS.get(kind, FG_MUTED))

    def info(self, text):
        self.set(text, "info")

    def success(self, text):
        self.set(text, "success")

    def warning(self, text):
        self.set(text, "warning")

    def error(self, text):
        self.set(text, "error")

    def clear(self):
        self.set("", "muted")


class ConfirmBar:
    """Inline replacement for messagebox.askyesno / askokcancel.

    Hidden until .ask() is called. Not blocking -- pass callbacks instead
    of checking a return value:

        confirm = theme.ConfirmBar(parent)
        confirm.ask(
            "Delete 5 files? This cannot be undone.",
            on_yes=do_delete,
            pack_kw=dict(fill="x", padx=12, pady=(0, 6), before=anchor),
        )

    For askyesnocancel (Save / Don't Save / Cancel), pass on_alt and
    alt_text -- a third button is packed between Yes and Cancel.
    """

    def __init__(self, parent, confirm_text="Yes", cancel_text="Cancel", kind="danger", **kw):
        self.frame = Frame(parent, **kw)
        self._label = Label(self.frame, text="", size=9, bold=True, fg=DANGER)
        self._label.pack(side="left", padx=(0, 10))
        self._on_yes = None
        self._on_no = None
        self._on_alt = None
        self._manager = "pack"
        self._mount_kw = {"fill": "x", "padx": 12, "pady": (0, 6)}
        self._default_confirm = confirm_text
        self._default_cancel = cancel_text

        def _yes():
            fn = self._on_yes
            self.hide()
            if fn:
                fn()

        def _no():
            fn = self._on_no
            self.hide()
            if fn:
                fn()

        def _alt():
            fn = self._on_alt
            self.hide()
            if fn:
                fn()

        self.yes_btn = Button(self.frame, confirm_text, kind=kind, size=9, command=_yes)
        self.yes_btn.pack(side="left", padx=3)
        self.alt_btn = Button(self.frame, "Don't Save", size=9, command=_alt)
        self.cancel_btn = Button(self.frame, cancel_text, size=9, command=_no)
        self.cancel_btn.pack(side="left", padx=3)

    def ask(self, message, on_yes, on_no=None, pack_kw=None, manager="pack",
            on_alt=None, confirm_text=None, cancel_text=None, alt_text=None):
        self._label.config(text=message)
        self._on_yes = on_yes
        self._on_no = on_no
        self._on_alt = on_alt
        self._manager = manager
        self.yes_btn.config(text=confirm_text or self._default_confirm)
        self.cancel_btn.config(text=cancel_text or self._default_cancel)
        if alt_text or on_alt:
            self.alt_btn.config(text=alt_text or "Don't Save")
            self.alt_btn.pack(side="left", padx=3, before=self.cancel_btn)
        else:
            self.alt_btn.pack_forget()
        if pack_kw:
            self._mount_kw = pack_kw
        if manager == "grid":
            self.frame.grid(**self._mount_kw)
        else:
            self.frame.pack(**self._mount_kw)

    def hide(self):
        if self._manager == "grid":
            self.frame.grid_remove()
        else:
            self.frame.pack_forget()
        self._on_yes = None
        self._on_no = None
        self._on_alt = None


class InputBar:
    """Inline replacement for simpledialog.askstring.

    Hidden until .ask() is called with a prompt and a submit callback;
    on_submit(text) fires on Enter/submit, on_cancel() on Escape/cancel:

        input_bar = theme.InputBar(parent)
        input_bar.ask("New event title:", on_submit=create_event)
    """

    def __init__(self, parent, submit_text="OK", cancel_text="Cancel", width=24, **kw):
        self.frame = Frame(parent, **kw)
        self._label = Label(self.frame, text="", size=9)
        self._label.pack(side="left", padx=(0, 8))
        self._var = tk.StringVar()
        self._entry = Entry(self.frame, textvariable=self._var, width=width)
        self._entry.pack(side="left", padx=(0, 6))
        self._on_submit = None
        self._on_cancel = None
        self._manager = "pack"
        self._mount_kw = {"fill": "x", "padx": 12, "pady": (0, 6)}

        def _submit(_e=None):
            fn = self._on_submit
            text = self._var.get()
            self.hide()
            if fn:
                fn(text)

        def _cancel(_e=None):
            fn = self._on_cancel
            self.hide()
            if fn:
                fn()

        self._entry.bind("<Return>", _submit)
        self._entry.bind("<Escape>", _cancel)
        self.submit_btn = Button(self.frame, submit_text, kind="primary", size=9, command=_submit)
        self.submit_btn.pack(side="left", padx=3)
        self.cancel_btn = Button(self.frame, cancel_text, size=9, command=_cancel)
        self.cancel_btn.pack(side="left", padx=3)

    def ask(self, prompt, on_submit, initial="", on_cancel=None, pack_kw=None, manager="pack", show=None):
        self._entry.config(show=show or "")      # e.g. show="•" for passwords
        self._label.config(text=prompt)
        self._var.set(initial)
        self._on_submit = on_submit
        self._on_cancel = on_cancel
        self._manager = manager
        if pack_kw:
            self._mount_kw = pack_kw
        if manager == "grid":
            self.frame.grid(**self._mount_kw)
        else:
            self.frame.pack(**self._mount_kw)
        self._entry.focus_set()
        self._entry.select_range(0, "end")

    def hide(self):
        try:
            self._entry.config(show="")
        except Exception:
            pass
        if self._manager == "grid":
            self.frame.grid_remove()
        else:
            self.frame.pack_forget()
        self._on_submit = None
        self._on_cancel = None


# ---------------------------------------------------------------------------
# Drag & drop helpers (needs the optional tkinterdnd2 package + a TkinterDnD
# root, which main.py creates when the package is installed). Every function
# here fails soft: with no tkinterdnd2, nothing happens and the tool's normal
# Browse / Add buttons keep working.
# ---------------------------------------------------------------------------
def parse_drop(root, data):
    """Turn a tkdnd drop string into a clean list of paths.

    Paths with spaces arrive wrapped in {braces}; Tcl's own list parser
    handles that (and mixed braced/unbraced lists) correctly.
    """
    if not data:
        return []
    try:
        items = list(root.tk.splitlist(data))
    except Exception:
        items = [p for p in str(data).split() if p]
    return [p.strip().strip("{}") for p in items if p and p.strip()]


def expand_drop(paths, exts=None, folders="expand", recursive=True, skip_dirs=()):
    """Resolve dropped paths into (files, folders_found).

    exts     -- tuple/set of lowercase extensions ('.png', ...) to keep; None keeps all files.
    folders  -- 'expand' walks dropped folders for matching files, 'keep' returns
                folders untouched in the second list, 'ignore' skips them.
    """
    import os
    want = tuple(e.lower() for e in exts) if exts else None
    skip = {s.lower() for s in skip_dirs}
    files, dirs = [], []
    for p in paths:
        p = os.path.normpath(p)
        if os.path.isdir(p):
            if folders == "keep":
                dirs.append(p)
            elif folders == "expand":
                for r, dnames, fnames in os.walk(p):
                    dnames[:] = sorted(d for d in dnames if d.lower() not in skip)
                    for n in sorted(fnames):
                        if want is None or n.lower().endswith(want):
                            files.append(os.path.join(r, n))
                    if not recursive:
                        break
        elif os.path.isfile(p):
            if want is None or p.lower().endswith(want):
                files.append(p)
    seen, out = set(), []
    for f in files:
        k = os.path.normcase(f)
        if k not in seen:
            seen.add(k)
            out.append(f)
    return out, dirs


def enable_drop(root, widgets, on_paths, highlight=None, text=False):
    """Make `widgets` (and everything inside them) accept dropped files.

    on_paths(list_of_paths) is called on a drop. `highlight` is an optional
    frame that gets an accent border while something is dragged over it.
    text=True also accepts dropped text (e.g. magnet links), passed as one item.
    Returns a rescan() function -- call it after you build new child widgets
    so they accept drops too. Returns None if drag & drop isn't available.
    """
    try:
        from tkinterdnd2 import DND_FILES
    except Exception:
        return None
    try:
        root.tk.eval("package present tkdnd")  # only a TkinterDnD root has it
    except Exception:
        return None

    done = set()

    def _set_highlight(on):
        if highlight is None:
            return
        try:
            highlight.config(highlightthickness=2 if on else 0,
                             highlightbackground=INFO, highlightcolor=INFO)
        except Exception:
            pass

    def _enter(event):
        _set_highlight(True)
        return event.action

    def _leave(event):
        _set_highlight(False)
        return event.action

    def _drop(event):
        _set_highlight(False)
        try:
            on_paths(parse_drop(root, event.data))
        except Exception as exc:  # never let a bad drop kill the Hub
            print(f"[theme] drop handler failed: {type(exc).__name__}: {exc}")
        return event.action

    def _register(w):
        key = str(w)
        if key in done:
            return
        try:
            if text:
                w.drop_target_register(DND_FILES, "DND_Text")
            else:
                w.drop_target_register(DND_FILES)
            w.dnd_bind("<<DropEnter>>", _enter)
            w.dnd_bind("<<DropLeave>>", _leave)
            w.dnd_bind("<<Drop>>", _drop)
            done.add(key)
        except Exception:
            pass

    def _walk(w):
        _register(w)
        try:
            kids = w.winfo_children()
        except Exception:
            return
        for k in kids:
            _walk(k)

    def rescan():
        for w in widgets:
            try:
                if w.winfo_exists():
                    _walk(w)
            except Exception:
                pass

    rescan()
    # Pick up widgets the tool builds a moment after startup.
    for delay in (600, 2500):
        try:
            root.after(delay, rescan)
        except Exception:
            pass
    return rescan


# ---------------------------------------------------------------------------
# CustomTkinter skin: rounded widgets that still accept the classic tk options
# the tools pass in. Without the package, the plain widgets above are used.
# ---------------------------------------------------------------------------
def _private_fonts():
    """Linux: let fontconfig read CustomTkinter's fonts from inside this folder, so nothing
    is copied to ~/.fonts. Must run before the first Tk window is made."""
    if not sys.platform.startswith("linux"):
        return
    try:
        import importlib.util
        from xml.sax.saxutils import escape
        spec = importlib.util.find_spec("customtkinter")
        fonts = os.path.join(os.path.dirname(spec.origin), "assets", "fonts")
        logs = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Logs")
        os.makedirs(logs, exist_ok=True)
        conf = os.path.join(logs, "fonts.conf")
        system = os.environ.get("FONTCONFIG_FILE") or "/etc/fonts/fonts.conf"
        if system == conf:
            system = "/etc/fonts/fonts.conf"
        with open(conf, "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0"?>\n<fontconfig>\n'
                    f'  <cachedir>{escape(os.path.join(logs, "font-cache"))}</cachedir>\n'
                    f'  <include ignore_missing="yes">{escape(system)}</include>\n'
                    f'  <dir>{escape(fonts)}</dir>\n</fontconfig>\n')
        os.environ["FONTCONFIG_FILE"] = conf
        os.environ["DJINN_FONTS"] = "1"
    except Exception:  # noqa: BLE001 - rounded corners just look a bit rougher
        pass


_private_fonts()
try:
    import customtkinter as ctk
except ImportError:
    ctk = None
    print("[theme] customtkinter is not installed: pip install customtkinter")

if ctk is not None:
    ctk.set_appearance_mode("dark")
    ctk.deactivate_automatic_dpi_awareness()  # keep in step with plain tk widgets

    _RENAME = {"bg": "fg_color", "background": "fg_color", "fg": "text_color",
               "foreground": "text_color", "activebackground": "hover_color",
               "highlightbackground": "border_color",
               "disabledforeground": "text_color_disabled"}
    _BACK = {"bg": "fg_color", "fg": "text_color"}

    class _Compat:
        """Translate tk option names and drop the ones CustomTkinter lacks."""
        _ALLOWED = ()

        def _clean(self, opts):
            out = {_RENAME.get(k, k): v for k, v in opts.items()}
            return {k: v for k, v in out.items() if k in self._ALLOWED}

        def configure(self, cnf=None, **kw):
            opts = self._clean({**(cnf or {}), **kw})
            if opts:
                super().configure(**opts)

        config = configure

        def cget(self, key):
            return super().cget(_BACK.get(key, key))

        __getitem__ = cget

        def __setitem__(self, key, value):
            self.configure(**{key: value})

        def bind(self, sequence=None, func=None, add=True):
            return super().bind(sequence, func, add="+")

    class _Button(_Compat, ctk.CTkButton):
        _ALLOWED = ("text", "command", "state", "fg_color", "text_color", "hover_color",
                    "border_color", "text_color_disabled", "font", "width", "height",
                    "anchor", "image", "compound", "textvariable")
        _rest = None  # normal fill of a coloured button, restored when enabled

        def configure(self, cnf=None, **kw):
            super().configure(cnf, **kw)
            state = kw.get("state")
            if self._rest and state is not None:
                off = str(state) == "disabled"
                super().configure(
                    fg_color=_blend_hex(self._rest, BG, 0.65) if off else self._rest)

        config = configure

    class _Entry(_Compat, ctk.CTkEntry):
        _ALLOWED = ("state", "show", "font", "width", "justify", "textvariable",
                    "fg_color", "text_color", "border_color")

    class _Check(_Compat, ctk.CTkCheckBox):
        _ALLOWED = ("text", "command", "state", "variable", "onvalue", "offvalue",
                    "font", "text_color")

    class _Radio(_Compat, ctk.CTkRadioButton):
        _ALLOWED = ("text", "command", "state", "variable", "value", "font", "text_color")

    def Button(parent, text, command=None, kind="default", size=10, **kw):
        bg, fg, hover, _ = _BUTTON_PALETTES.get(kind, _BUTTON_PALETTES["default"])
        tip = kw.pop("tip", None)
        kw.pop("padx", None)
        kw.pop("pady", None)
        if kw.get("width"):
            kw["width"] = kw["width"] * 8 + 24  # tk counts characters, ctk pixels
        opts = dict(text=text, command=command, fg_color=bg, text_color=fg,
                    hover_color=hover, width=40, height=34,
                    font=(FONT_FAMILY, -round(size * 1.35)),
                    text_color_disabled=FG_DISABLED)
        extra = {_RENAME.get(k, k): v for k, v in kw.items()}
        opts.update({k: v for k, v in extra.items() if k in _Button._ALLOWED})
        btn = _Button(parent, corner_radius=12, border_width=0, **opts)
        if kind != "default":
            btn._rest = opts["fg_color"]
            btn.configure(state=opts.get("state", "normal"))
        if tip:
            Tooltip(btn, tip)
        return btn

    def Entry(parent, textvariable=None, **kw):
        chars = kw.pop("width", 20)
        opts = {_RENAME.get(k, k): v for k, v in kw.items()}
        opts = {k: v for k, v in opts.items() if k in _Entry._ALLOWED}
        base = dict(fg_color=BG_HOVER, text_color=FG, border_color=BORDER,
                    font=(FONT_FAMILY, -13))
        base.update(opts)
        if textvariable is not None:
            base["textvariable"] = textvariable
        return _Entry(parent, width=chars * 8 + 16, height=34, corner_radius=12,
                      border_width=1, **base)

    def _toggle(cls, parent, kw, **extra):
        opts = {_RENAME.get(k, k): v for k, v in kw.items()}
        opts = {k: v for k, v in opts.items() if k in cls._ALLOWED}
        base = dict(text_color=FG, font=(FONT_FAMILY, -13))
        base.update(opts)
        return cls(parent, fg_color=INFO, hover_color=INFO_HOVER,
                   border_color=BORDER_LIGHT, width=24, **extra, **base)

    def Checkbutton(parent, **kw):
        return _toggle(_Check, parent, kw, checkbox_width=18, checkbox_height=18,
                       corner_radius=5, border_width=2, checkmark_color=FG_ON_ACCENT)

    def Radiobutton(parent, **kw):
        return _toggle(_Radio, parent, kw, radiobutton_width=18, radiobutton_height=18)
