"""Shared download queue for the link tools.

Every job runs as its own process and writes into its own hidden ".partial-" folder.
Finished files are moved out; Stop kills the process tree and deletes the folder.
"""
import glob, importlib, json, os, shutil, signal, subprocess, sys, tempfile, threading, time
import theme
import aio_sendto

from aio_paths import AIO_ROOT as _HUB
AIO_ROOT = str(_HUB)


def kill_tree(proc):
    """Kill a process and everything it started (FFmpeg, Chromium...), right now."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        return
    children = {}
    for stat in glob.glob("/proc/[0-9]*/stat"):
        try:
            with open(stat) as f:
                ppid = int(f.read().rsplit(")", 1)[1].split()[1])
            children.setdefault(ppid, []).append(int(stat.split("/")[2]))
        except (OSError, ValueError, IndexError):
            pass
    pids = [proc.pid]
    for pid in pids:  # grows as descendants are found
        pids += children.get(pid, [])
    for pid in pids:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


def child_command(tool, **params):
    """Command that runs Tools/<tool>.py's run_job(**params) in a separate process."""
    return [sys.executable, "-u", "-m", "job_queue", tool, json.dumps(params)]


def _unique(path):
    base, ext = os.path.splitext(path)
    n = 2
    while os.path.exists(path):
        path, n = f"{base} ({n}){ext}", n + 1
    return path


def move_file(path, root, out_dir):
    dest = _unique(os.path.join(out_dir, os.path.relpath(path, root)))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.move(path, dest)
    return dest


def _remux(path):
    """Tidy up a recording that was cut off, if FFmpeg can. Otherwise leave it as is."""
    try:
        import ffmpeg_locate
        ffmpeg = ffmpeg_locate.get_ffmpeg()
    except Exception:
        ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not path.lower().endswith(".mp4"):
        return
    fixed = path[:-4] + ".fixing.mp4"
    run = subprocess.run([ffmpeg, "-y", "-v", "error", "-i", path, "-c", "copy", fixed],
                         capture_output=True)
    if run.returncode == 0:
        os.replace(fixed, path)
    elif os.path.exists(fixed):
        os.remove(fixed)


def collect(staging, out_dir, salvage=False):
    saved = []
    for folder, _dirs, names in os.walk(staging):
        for name in names:
            path = os.path.join(folder, name)
            if name.endswith(".ytdl") or "-Frag" in name or not os.path.getsize(path):
                continue
            if name.endswith(".part"):
                if not salvage:
                    continue
                os.replace(path, path[:-5])
                path = path[:-5]
            if salvage:
                _remux(path)
            saved.append(move_file(path, staging, out_dir))
    return saved


class Job:
    def __init__(self, label, out_dir, prepare, direct=False):
        self.label, self.out_dir, self.prepare, self.direct = label, out_dir, prepare, direct
        self.state, self.info, self.pct = "waiting", "", None
        self.stop, self.proc, self.live, self.staging = None, None, False, None
        self.saved, self.note = [], ""

    def popen(self, cmd, **kw):
        if os.name == "nt":
            kw["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        kw.setdefault("env", dict(os.environ, PYTHONPATH=os.pathsep.join(p for p in sys.path if p)))
        self.proc = subprocess.Popen(cmd, cwd=AIO_ROOT, stdout=subprocess.PIPE, text=True,
                                     errors="replace", start_new_session=os.name != "nt", **kw)
        if self.stop:
            kill_tree(self.proc)
        return self.proc

    def run(self, cmd, timeout=90):
        """A quick lookup that Stop can still interrupt. Returns (code, out, err)."""
        proc = self.popen(cmd, stderr=subprocess.PIPE)
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            kill_tree(proc)
            raise RuntimeError("the site took too long to answer")
        return proc.returncode, out, err

    def work(self, explain):
        tail = []
        try:
            os.makedirs(self.out_dir, exist_ok=True)
            self.staging = tempfile.mkdtemp(prefix=".partial-", dir=None if self.direct else self.out_dir)
            cmd, self.note, self.live = self.prepare(self)
            if self.stop:
                return
            proc = self.popen(cmd, stderr=subprocess.STDOUT)
            for line in proc.stdout:
                line = line.strip()
                if line.startswith("PCT "):
                    try:
                        self.pct = float(line[4:].strip().rstrip("%"))
                    except ValueError:
                        pass
                elif line.startswith("STATUS "):
                    self.info = line[7:]
                elif line.startswith("NOTE "):
                    self.note = line[5:]
                elif line.startswith("SAVED "):
                    if not line[6:].startswith(self.staging):
                        self.saved.append(line[6:])
                elif line:
                    tail = (tail + [line])[-30:]
            proc.wait()
            keep = self.stop == "keep"
            if keep or (not self.stop and proc.returncode == 0):
                self.saved += collect(self.staging, self.out_dir, salvage=keep)
            if not self.stop and (proc.returncode or not self.saved):
                raise RuntimeError("\n".join(tail) or "nothing was saved")
            self.state = "done" if self.saved else "stopped"
        except Exception as exc:
            if not self.stop:
                self.state, self.info = "failed", explain(str(exc))
        finally:
            if self.staging:
                shutil.rmtree(self.staging, ignore_errors=True)
            if self.stop:
                self.state = "done" if self.saved else "stopped"

    def line(self):
        if self.state == "done":
            if len(self.saved) > 6:
                return f"✓ {len(self.saved)} files: {self.label[:60]}{self.note}"
            names = ", ".join(os.path.basename(p) for p in self.saved)
            return f"✓ {names}{self.note}"
        if self.state == "failed":
            return f"✗ {self.label[:50]} — {self.info}"
        if self.state == "running":
            pct = f"  {self.pct:.0f}%" if self.pct is not None and not self.live else ""
            return f"▶ {self.label}{pct}"
        return ("■ stopped: " if self.state == "stopped" else "⏳ waiting: ") + self.label


class JobQueue:
    def __init__(self, root, frame, listbox, status, progress, actions, add_text, on_add,
                 explain=lambda text: (text.splitlines() or ["failed"])[-1][:200], keep=False,
                 send_skip=None):
        self.root, self.frame, self.list = root, frame, listbox
        self.status, self.progress, self.explain = status, progress, explain
        self.jobs, self.current, self.thread, self.paused, self.shown = [], None, None, False, []
        theme.Button(actions, add_text, command=on_add, kind="primary").pack(side="right")
        self.stop_btn = theme.Button(actions, "Stop", command=self.stop, kind="danger")
        self.stop_btn.pack(side="right", padx=(0, 8))
        self.keep_btn = None
        if keep:
            self.keep_btn = theme.Button(actions, "Stop & Keep", command=lambda: self.stop("keep"))
            self.keep_btn.pack(side="right", padx=(0, 8))
        self.resume_btn = theme.Button(actions, "Resume", command=self.resume)
        self.resume_btn.pack(side="right", padx=(0, 8))
        theme.Button(actions, "Remove", command=self.remove).pack(side="right", padx=(0, 8))
        aio_sendto.send_button(actions, self._send_paths, text="Send to…",
                               skip=send_skip).pack(side="right", padx=(0, 8))
        self._tick()

    def add(self, label, out_dir, prepare, direct=False):
        self.jobs.append(Job(label, out_dir, prepare, direct))
        self.paused = False

    def stop(self, how="drop"):
        job = self.current
        if not job or job.state != "running" or job.stop:
            return
        self.paused = True  # waiting items stay put until Resume
        job.stop = how
        if job.proc and job.proc.poll() is None:
            if how == "drop":
                kill_tree(job.proc)
            else:  # let yt-dlp and FFmpeg close the recording
                job.proc.send_signal(signal.CTRL_BREAK_EVENT if os.name == "nt" else signal.SIGINT)

    def resume(self):
        self.paused = False

    def _send_paths(self):
        """The files of the selected jobs, or of every finished job when none is selected."""
        picked = [self.jobs[i] for i in self.list.curselection() if i < len(self.jobs)]
        return [p for job in (picked or self.jobs) for p in job.saved]

    def remove(self):
        for i in sorted(self.list.curselection(), reverse=True):
            if i < len(self.jobs) and self.jobs[i].state != "running":
                del self.jobs[i]

    def clear_finished(self):
        self.jobs = [j for j in self.jobs if j.state == "running"]

    def close(self):
        """Leaving the tool: keep a live recording, otherwise stop and delete."""
        self.paused = True
        job = self.current
        if job and job.state == "running":
            self.stop("keep" if job.live is True else "drop")
            self.thread.join(timeout=60)  # let it save or delete before the app goes

    def _tick(self):
        if not self.frame.winfo_exists():
            return
        busy = self.thread is not None and self.thread.is_alive()
        if not busy and not self.paused:
            job = next((j for j in self.jobs if j.state == "waiting"), None)
            if job:
                job.state, self.current = "running", job
                self.thread = threading.Thread(target=job.work, args=(self.explain,), daemon=True)
                self.thread.start()
                busy = True
        lines = [(j.line(), j.state == "failed") for j in self.jobs]
        if lines != self.shown:
            picked = self.list.curselection()
            self.list.delete(0, "end")
            for text, bad in lines:
                self.list.insert("end", text)
                self.list.itemconfig("end", fg=theme.DANGER if bad else theme.FG)
            for i in picked:
                self.list.selection_set(i)
            self.shown = lines
        job = self.current
        waiting = sum(j.state == "waiting" for j in self.jobs)
        self.progress.configure(value=(job.pct or 0) if busy else 0)
        if busy:
            text = "Stopping…" if job.stop else job.info or "Working…"
            if job.live is True and not job.stop and job.staging:
                size = sum(os.path.getsize(p) for p in glob.glob(
                    os.path.join(glob.escape(job.staging), "*")) if os.path.isfile(p))
                text = f"Recording: {size / 1e6:.1f} MB"
            self.status.info(f"{text}  ({waiting} waiting)")
        elif job:
            self.current = None
            if self.paused and waiting:
                self.status.warning(f"Stopped. {waiting} waiting: press Resume.")
            else:
                self.status.info("Queue finished." if job.state != "stopped" else "Stopped.")
        self.stop_btn.config(state="normal" if busy else "disabled")
        self.resume_btn.config(state="normal" if self.paused and waiting else "disabled")
        if self.keep_btn:
            self.keep_btn.config(state="normal" if busy and job.live else "disabled")
        self.root.after(300, self._tick)


def spawn(cmd, stdin=None):
    """Start a helper process in its own group so kill_tree can end it and everything under it."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    # the helper must find the same modules the hub does (theme.py, aio_paths, ...)
    env["PYTHONPATH"] = os.pathsep.join(p for p in sys.path if p)
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    else:
        kw["start_new_session"] = True
    return subprocess.Popen(cmd, cwd=AIO_ROOT, stdin=stdin, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                            errors="replace", env=env, **kw)


def rmtree(path):
    """Delete a folder, retrying briefly in case a just-killed process still holds a file."""
    for _ in range(30):
        shutil.rmtree(path, ignore_errors=True)
        if not os.path.exists(path):
            return
        time.sleep(0.1)


class Worker:
    """One helper process that handles file after file, so a model loads only once.

    Stop kills it on the spot. The next file then starts a fresh one."""

    def __init__(self, tool, setup, key):
        self.key = key
        self.proc = spawn([sys.executable, "-u", "-m", "job_queue", "--serve", tool,
                           json.dumps(setup)], stdin=subprocess.PIPE)

    def send(self, job):
        self.proc.stdin.write(json.dumps(job) + "\n")
        self.proc.stdin.flush()

    def kill(self):
        kill_tree(self.proc)
        for pipe in (self.proc.stdin, self.proc.stdout):
            try:
                pipe.close()
            except Exception:
                pass

    def close(self):
        """Nothing left to do: let it finish and exit by itself."""
        try:
            self.proc.stdin.close()
        except Exception:
            pass


class Item:
    """One file in a FileBatch."""

    def __init__(self, path, **extra):
        self.path = path
        self.opts = None          # this file's settings, fixed when it is started (or added during a run)
        self.state = "queued"     # queued, running, done, failed, stopped
        self.info, self.pct, self.saved, self.stopping, self.note = "", None, [], False, ""
        self.__dict__.update(extra)


class FileBatch:
    """A queue of files for the tools that process files one by one.

    Files can be added at any time, even while it runs. Each file is handled by a helper
    process (see Worker) that writes into a hidden ".partial-" folder; only finished files
    are moved out. Stop kills the helper at once and deletes that folder, so a file that
    was cut off never appears. Files that were already finished stay.

    The tool module needs open_worker(**setup) -> process(**job), which runs in the helper
    and prints PCT / STATUS / NOTE / SAVED lines, like the link tools' run_job.
    """

    SYMBOLS = {"queued": "⏳", "running": "▶", "done": "✓", "failed": "✗", "stopped": "■"}

    def __init__(self, tool, setup_of, job_of, out_dir_of, place=None, skip=None,
                 on_line=None, after_kill=None, explain=None):
        self.tool, self.setup_of, self.job_of, self.out_dir_of = tool, setup_of, job_of, out_dir_of
        self.place, self.skip, self.on_line, self.after_kill = place, skip, on_line, after_kill
        self.explain = explain or (lambda text: (text.splitlines() or ["failed"])[-1][:200])
        self.items, self.current, self.thread, self.worker = [], None, None, None
        self.paused, self.ran, self.shown = True, False, None

    # -- controls (called from the Tk thread) -------------------------------------------
    @property
    def active(self):
        return not self.paused

    def busy(self):
        return self.thread is not None and self.thread.is_alive()

    def add(self, item):
        self.items.append(item)

    def start(self):
        for item in self.items:
            if item.state == "stopped":
                item.state, item.info, item.pct, item.stopping = "queued", "", None, False
        self.paused, self.ran = False, True

    def stop(self):
        """Kill the current file's helper right now and throw its unfinished output away."""
        self.paused = True
        item = self.current
        if item is not None and item.state == "running" and not item.stopping:
            item.stopping = True
            if self.worker:
                self.worker.kill()

    def remove(self, indexes):
        for i in sorted(indexes, reverse=True):
            if i < len(self.items) and self.items[i].state != "running":
                del self.items[i]

    def clear(self):
        self.items = [i for i in self.items if i.state == "running"]

    def close(self):
        """Leaving the tool or closing the hub: stop, delete the half-made file, free the helper."""
        self.paused = True
        self.stop()
        if self.thread is not None:
            self.thread.join(timeout=10)
        if self.worker:
            self.worker.kill()
            self.worker = None

    # -- the work, on its own thread ------------------------------------------------------
    def _work(self, item):
        staging, produced, result, tail, fatal, created, out_dir = None, [], None, [], False, False, None
        try:
            reason = self.skip(item) if self.skip else None
            if reason:
                item.info, result = reason, "SKIP"
                return
            out_dir = self.out_dir_of(item)
            created = not os.path.isdir(out_dir)
            os.makedirs(out_dir, exist_ok=True)
            staging = tempfile.mkdtemp(prefix=".partial-", dir=out_dir)
            setup = self.setup_of(item)
            key = json.dumps(setup, sort_keys=True)
            if self.worker and (self.worker.key != key or self.worker.proc.poll() is not None):
                self.worker.kill()
                self.worker = None
            if item.stopping:
                return
            if self.worker is None:
                item.info = "Loading…"
                self.worker = Worker(self.tool, setup, key)
                if item.stopping:
                    self.worker.kill()
            worker = self.worker
            try:
                worker.send(dict(self.job_of(item), staging=staging))
            except OSError:
                return
            for line in worker.proc.stdout:
                line = line.rstrip("\r\n")
                if line == "READY":
                    item.info = "Working…"
                elif line.startswith("PCT "):
                    try:
                        item.pct = float(line[4:].strip().rstrip("%"))
                    except ValueError:
                        pass
                elif line.startswith("STATUS "):
                    item.info = line[7:]
                elif line.startswith("NOTE "):
                    item.note = line[5:]
                elif line.startswith("SAVED "):
                    produced.append(line[6:])
                elif line == "DONE":
                    result = "DONE"
                    break
                elif line.startswith("FAIL ") or line.startswith("FATAL "):
                    result, fatal = "FAIL", line.startswith("FATAL ")
                    tail = [line.split(" ", 1)[1]]
                    break
                elif not (self.on_line and self.on_line(item, line)) and line:
                    tail = (tail + [line])[-30:]
            if result == "DONE":
                for path in produced:  # finished: keep it, even if Stop was pressed just now
                    item.saved.append(self.place(item, path) if self.place else move_file(
                        path, os.path.dirname(path), out_dir))
            elif fatal:  # it could not even set itself up
                self.worker.kill()
                self.worker = None
            elif result is None and not item.stopping:
                self.worker.kill()   # it died on its own
                self.worker = None
                tail = tail or ["the helper process stopped unexpectedly"]
        except Exception as exc:
            if not item.stopping:
                result, tail = "FAIL", [str(exc)]
        finally:
            if staging:
                rmtree(staging)
            if created and out_dir:
                try:
                    os.rmdir(out_dir)  # a folder we made just for this file, and nothing came of it
                except OSError:
                    pass
            if item.stopping:
                self.worker = None
                if self.after_kill:
                    try:
                        self.after_kill()
                    except Exception:
                        pass
                item.state = "done" if item.saved else "stopped"
            elif result in ("DONE", "SKIP"):
                item.state = "done"
                if result == "DONE":
                    item.info = item.note
            else:
                item.state = "failed"
                item.info = self.explain("\n".join(tail) or "nothing was saved")

    # -- the Tk side ---------------------------------------------------------------------
    def label(self, item):
        name = os.path.basename(item.path)
        if item.state == "done":
            made = ", ".join(os.path.basename(p) for p in item.saved)
            return f"✓ {name}" + (f" → {made}" if made else "") + (f"  ({item.info})" if item.info else "")
        if item.state == "failed":
            return f"✗ {name} — {item.info}"
        if item.state == "running":
            pct = f"  {item.pct:.0f}%" if item.pct is not None else ""
            return f"▶ {name}{pct}" + (f"  {item.info}" if item.info else "")
        if item.state == "stopped":
            return f"■ stopped: {name}"
        return f"⏳ {name}"

    def counts(self):
        n = {s: 0 for s in self.SYMBOLS}
        for item in self.items:
            n[item.state] += 1
        return n

    def status(self):
        """(text, kind) for the tool's status line."""
        n, item = self.counts(), self.current
        waiting = n["queued"] + n["stopped"]
        if self.busy() and item is not None:
            if item.stopping:
                return "Stopping…", "info"
            where = n["done"] + n["failed"] + 1
            text = f"File {where} of {where + n['queued']}: {os.path.basename(item.path)}"
            return text + (f" — {item.info}" if item.info else ""), "info"
        if self.paused and waiting and self.ran:
            return f"Stopped. {waiting} waiting: press Start to carry on.", "warning"
        if self.ran and not waiting:
            parts = [f"{n['done']} done"] + ([f"{n['failed']} failed"] if n["failed"] else [])
            return "Finished: " + ", ".join(parts) + ".", "warning" if n["failed"] else "success"
        return "", "muted"

    def progress(self):
        n = self.counts()
        total = len(self.items) - n["stopped"]
        if not total or not self.busy():
            return 0
        part = (self.current.pct or 0) / 100 if self.current else 0
        return (n["done"] + n["failed"] + part) / total * 100

    def attach(self, root, frame, listbox, set_status, set_progress, on_idle=None):
        """Run the queue from the Tk loop: start the next file, redraw the list, update the status."""
        theme_fg, theme_bad = theme.FG, theme.DANGER

        def tick():
            if not frame.winfo_exists():
                return
            if not self.busy() and not self.paused:
                item = next((i for i in self.items if i.state == "queued" and i.opts is not None), None)
                if item:
                    item.state, self.current = "running", item
                    self.thread = threading.Thread(target=self._work, args=(item,), daemon=True)
                    self.thread.start()
                else:  # nothing left to do
                    self.paused = True
                    if self.worker:
                        self.worker.close()
                        self.worker = None
            lines = [(self.label(i), i.state == "failed") for i in self.items]
            if lines != self.shown:
                picked = listbox.curselection()
                listbox.delete(0, "end")
                for text, bad in lines:
                    listbox.insert("end", text)
                    listbox.itemconfig("end", fg=theme_bad if bad else theme_fg)
                for i in picked:
                    listbox.selection_set(i)
                self.shown = lines
            text, kind = self.status()
            if text:
                set_status(text, kind)
            set_progress(self.progress())
            if on_idle:
                on_idle(self.busy())
            root.after(200, tick)

        tick()


def _serve(tool, setup):
    """The helper process behind Worker: set up once, then handle one file per input line."""
    module = importlib.import_module(f"tools.{tool}")
    explain = getattr(module, "explain", str)
    try:
        process = module.open_worker(**setup)
    except Exception as exc:
        print("FATAL " + explain(exc), flush=True)
        sys.exit(1)
    print("READY", flush=True)
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            process(**json.loads(line))
            print("DONE", flush=True)
        except Exception as exc:
            print("FAIL " + " ".join(explain(exc).split()), flush=True)


if __name__ == "__main__":  # the child process for one job
    if sys.argv[1] == "--serve":
        _serve(sys.argv[2], json.loads(sys.argv[3]))
        sys.exit(0)
    tool, params = sys.argv[1], json.loads(sys.argv[2])
    module = importlib.import_module(f"tools.{tool}")
    try:
        module.run_job(**params)
    except Exception as exc:
        explain = getattr(module, "explain", str)
        print(explain(exc), flush=True)
        sys.exit(1)
