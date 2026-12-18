"""Shared "pick a folder" helper for tools that take input files.

Every tool that already had an "Add Files…" button (one or many files) now also
gets an "Add Folder…" button built on this module, so the user can give a tool
one file, several files, or a whole folder.

    paths = aio_pick.pick_folder(root, exts=IMAGE_EXTS, what="images")
    aio_pick.folder_button(parent, root, exts, on_paths, what="images")

Folder rules:
  * the files directly inside the folder are always taken;
  * if the folder also has sub-folders holding matching files, the user is asked
    once whether to include those too (no question when it makes no difference).
"""

import os
import re
import tkinter as tk
from tkinter import filedialog, messagebox

import theme


def _natural(name):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def _count(folder, exts, skip_dirs):
    top, deep = [], []
    skip = {s.lower() for s in skip_dirs}
    for r, dirs, names in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d.lower() not in skip)
        for n in sorted(names, key=_natural):
            if n.lower().endswith(exts):
                (top if r == folder else deep).append(os.path.join(r, n))
    return top, deep


def pick_folder(root, exts, what="files", title=None, skip_dirs=(), initialdir=None):
    """Ask for a folder and return the matching files in it ([] when cancelled/none)."""
    exts = tuple(e.lower() for e in exts)
    folder = filedialog.askdirectory(
        parent=root, title=title or f"Choose a folder of {what}", initialdir=initialdir)
    if not folder:
        return []
    folder = os.path.normpath(folder)
    top, deep = _count(folder, exts, skip_dirs)
    if not top and not deep:
        messagebox.showinfo("Nothing to add", f"No {what} found in that folder.", parent=root)
        return []
    if top and deep:
        n = len(deep)
        if messagebox.askyesno(
                "Include sub-folders?",
                f"Found {len(top)} {what} in this folder and {n} more in its sub-folders.\n\n"
                "Include the ones in the sub-folders too?", parent=root):
            return top + deep
        return top
    return top or deep


def folder_button(parent, root, exts, on_paths, what="files", text="Add Folder…",
                  skip_dirs=(), **pack):
    """A button that picks a folder and hands the files in it to on_paths(list)."""

    def go():
        paths = pick_folder(root, exts, what=what, skip_dirs=skip_dirs)
        if paths:
            on_paths(paths)

    btn = theme.Button(parent, text, command=go)
    btn.pack(**(pack or {"side": "left", "padx": 3}))
    return btn


def popup(root, entries):
    """Pop a small menu at the mouse pointer. entries = [(label, command), ...]"""
    menu = tk.Menu(root, tearoff=0, bg=theme.BG_RAISED, fg=theme.FG,
                   activebackground=theme.SELECT_BG, activeforeground=theme.SELECT_FG,
                   bd=0, relief="flat")
    for label, command in entries:
        menu.add_command(label=label, command=command)
    x, y = root.winfo_pointerxy()
    try:
        menu.tk_popup(x, y)
    finally:
        menu.grab_release()


def confirm_many(root, n, what="files"):
    """Ask before importing a very large number of files at once."""
    if n <= 20:
        return True
    return messagebox.askyesno("Add many files?", f"This will add {n} {what}. Continue?", parent=root)
