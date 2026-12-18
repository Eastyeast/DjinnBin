"""Automatic, one-shot continuation of a confirmed app-management action."""
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def prepare(action):
    fd, name = tempfile.mkstemp(prefix="djinn-resume-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(action, f, ensure_ascii=False)
        return name
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def launch_windows(main_file, ticket):
    return subprocess.Popen([sys.executable, str(main_file), "--resume-app-action", ticket,
                             "--wait-for-pid", str(os.getpid())],
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def wait_for_windows_parent(pid):
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not handle:
        if ctypes.get_last_error() == 87:  # old process already exited
            return
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if kernel.WaitForSingleObject(handle, 0xffffffff) != 0:
            raise OSError("Could not wait for the previous Djinn Bin process.")
    finally:
        kernel.CloseHandle(handle)


def receive(argv):
    """Read and delete a restart ticket once, only after the previous process exits."""
    if not argv:
        return None
    if len(argv) not in (2, 4) or argv[0] != "--resume-app-action":
        return None
    if len(argv) == 4:
        if argv[2] != "--wait-for-pid" or os.name != "nt":
            raise ValueError("Invalid restart request.")
        wait_for_windows_parent(int(argv[3]))
    ticket = Path(argv[1])
    if not ticket.name.startswith("djinn-resume-") or ticket.suffix != ".json" or ticket.parent.resolve() != Path(tempfile.gettempdir()).resolve():
        raise ValueError("Invalid restart ticket.")
    try:
        return json.loads(ticket.read_text(encoding="utf-8"))
    finally:
        ticket.unlink(missing_ok=True)
