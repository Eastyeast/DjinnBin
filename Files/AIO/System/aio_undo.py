"""Undo / Redo buttons for any editable text box."""
import tkinter as tk

import theme


def undo_bar(widget):
    """Turn on undo for a Text widget and put Undo / Redo buttons just above it."""
    widget.configure(undo=True)
    delete = widget.delete

    def replace_aware_delete(start, end=None):
        delete(start, end)
        if str(start) == "1.0" and str(end).startswith("end"):
            # the app loaded something else: undo must not bring the old text into it
            widget.after_idle(widget.edit_reset)

    widget.delete = replace_aware_delete

    def step(action):
        try:
            action()
        except tk.TclError:
            pass  # nothing left to undo or redo

    def attach():
        if not widget.winfo_exists():
            return
        bar = theme.Frame(widget.master)
        theme.Button(bar, "Undo", lambda: step(widget.edit_undo), size=9, padx=8, pady=1).pack(side="left")
        theme.Button(bar, "Redo", lambda: step(widget.edit_redo), size=9, padx=8, pady=1).pack(side="left", padx=(4, 0))
        if widget.winfo_manager() == "pack":
            bar.pack(side="top", anchor="e", pady=(0, 2), before=widget)
        else:
            bar.place(in_=widget, relx=1.0, rely=0.0, anchor="ne")
            bar.lift()
        widget.edit_reset()

    widget.after_idle(attach)


def history(parent, get, put, key=None, **pack):
    """Undo / Redo buttons for anything that isn't typing.

    get() returns a copy of the current state and put(state) applies one. The state is
    checked a few times a second, so every way of changing it is picked up.
    key() names what the state belongs to; history starts again when it changes."""
    key = key or (lambda: None)
    past, future = [], []
    mem = {"now": get(), "seen": get(), "key": key()}

    def commit():
        state = get()
        if key() != mem["key"]:
            past.clear()
            future.clear()
            mem.update(now=state, key=key())
        elif state != mem["now"]:
            past.append(mem["now"])
            del past[:-50]
            future.clear()
            mem["now"] = state

    def watch():
        if not parent.winfo_exists():
            return
        state = get()
        if state == mem["seen"]:  # settled, so one drag is one step
            commit()
        mem["seen"] = state
        parent.after(300, watch)

    def move(source, other):
        commit()
        if source:
            other.append(mem["now"])
            put(source.pop())
            mem["now"] = mem["seen"] = get()

    bar = theme.Frame(parent)
    theme.Button(bar, "Undo", lambda: move(past, future), size=9).pack(side="left")
    theme.Button(bar, "Redo", lambda: move(future, past), size=9).pack(side="left", padx=(4, 0))
    bar.pack(**(pack or {"side": "left", "padx": 3}))
    parent.after(300, watch)
