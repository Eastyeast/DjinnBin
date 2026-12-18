"""Tools live in this folder. The shared helpers live in Files/AIO/System; this makes
`from .aio_paths import ...` and `tools.aio_sendto` keep working for every tool."""
import importlib
import os
import sys

_SYSTEM = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "Files", "AIO", "System")
if _SYSTEM not in sys.path:
    sys.path.insert(0, _SYSTEM)

for _name in ("aio_paths", "aio_undo", "aio_pick", "aio_sendto", "aio_bgremove", "job_queue"):
    try:
        sys.modules[f"{__name__}.{_name}"] = importlib.import_module(_name)
    except Exception:  # a helper that can't load yet must not stop the app starting
        pass
