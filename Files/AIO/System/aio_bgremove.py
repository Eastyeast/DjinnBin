"""Shared background removal for the Background Remover, GIF Maker, Video Trimmer and Video Editor.

One place that knows how to load the AI model once, cut the background out of a
single frame, and turn a whole video or GIF into a result with no background.

Backgrounds: "Transparent" keeps see-through pixels (GIF for GIFs, WebM for
videos, since MP4 can't be see-through); the colours fill the gap instead.
"""
import os
import subprocess
import tempfile
import threading

from aio_paths import FILES_ROOT

BG_REMOVER_ROOT = os.path.join(str(FILES_ROOT), "Background_remover")
MODEL_CACHE_DIR = os.path.join(BG_REMOVER_ROOT, "rembg")

MODEL_LABELS = ["General (u2net)", "General - Fast (u2netp)", "People (u2net_human_seg)"]
MODEL_KEYS = {
    "General (u2net)": "u2net",
    "General - Fast (u2netp)": "u2netp",
    "People (u2net_human_seg)": "u2net_human_seg",
}
# Colours are RGB. None means see-through.
BACKGROUNDS = {
    "Transparent": None,
    "Black": (0, 0, 0),
    "White": (255, 255, 255),
    "Green screen": (0, 177, 64),
}
BACKGROUND_LABELS = list(BACKGROUNDS)

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def available():
    """True when the rembg package is installed."""
    import importlib.util
    return importlib.util.find_spec("rembg") is not None


MISSING_MESSAGE = "Background removal needs the rembg package. Install it with: pip install rembg"


# ---------------------------------------------------------------------------
# The AI model: one session per model, kept for the life of the program.
# ---------------------------------------------------------------------------
class _SessionCache:
    """Creates and caches one rembg session per model, so hundreds of frames don't
    reload the model each time. Prefers a GPU provider when one is installed
    (DirectML on Windows, ROCm / MIGraphX on Linux) and falls back to the CPU."""

    def __init__(self):
        self._cache = {}
        self._lock = threading.Lock()

    @staticmethod
    def _providers():
        try:
            import onnxruntime as ort
            available_ = ort.get_available_providers()
        except Exception:
            return None
        for name in ("DmlExecutionProvider", "MIGraphXExecutionProvider", "ROCMExecutionProvider"):
            if name in available_:
                return [name, "CPUExecutionProvider"]
        return None

    def ready(self, model_key):
        return model_key in self._cache

    def get(self, model_key):
        with self._lock:
            if model_key in self._cache:
                return self._cache[model_key]
            os.makedirs(MODEL_CACHE_DIR, exist_ok=True)
            os.environ["U2NET_HOME"] = MODEL_CACHE_DIR
            try:
                from rembg import new_session
            except SystemExit:  # rembg quits, instead of raising, when onnxruntime is missing
                raise RuntimeError("Background removal needs onnxruntime. "
                                   "Install it with: pip install onnxruntime") from None
            providers = self._providers()
            try:
                session = new_session(model_key, providers=providers) if providers else new_session(model_key)
            except Exception:
                session = new_session(model_key, providers=["CPUExecutionProvider"])
            self._cache[model_key] = session
            return session


sessions = _SessionCache()


def is_loaded(model_key):
    return sessions.ready(model_key)


def warm_up(model_key, done=None):
    """Load (and, the first time, download) the model on a background thread, so a
    window doesn't freeze while that happens. done(error_or_None) runs on that thread."""
    def work():
        error = None
        try:
            sessions.get(model_key)
        except Exception as exc:  # noqa: BLE001
            error = exc
        if done:
            done(error)
    threading.Thread(target=work, daemon=True).start()


# ---------------------------------------------------------------------------
# One frame
# ---------------------------------------------------------------------------
def alpha_of(rgb_image, model_key):
    """The cut-out mask of a PIL image: an 'L' image, 255 = keep, 0 = background."""
    from rembg import remove
    return remove(rgb_image.convert("RGB"), session=sessions.get(model_key), only_mask=True)


def remove_pil(image, model_key, background=None):
    """A PIL image with the background gone: RGBA when background is None, else RGB
    filled with that colour."""
    from PIL import Image
    rgb = image.convert("RGB")
    mask = alpha_of(rgb, model_key)
    if background is None:
        out = rgb.convert("RGBA")
        out.putalpha(mask)
        return out
    fill = Image.new("RGB", rgb.size, tuple(background))
    return Image.composite(rgb, fill, mask)


def alpha_of_bgr(frame_bgr, model_key):
    """The mask of an OpenCV (BGR) frame as a uint8 array (H x W), 255 = keep."""
    import cv2
    import numpy as np
    from PIL import Image
    mask = alpha_of(Image.fromarray(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)), model_key)
    return np.asarray(mask, dtype=np.uint8)


def paste_with_alpha(canvas_bgr, frame_bgr, alpha, x0, y0):
    """Blend frame_bgr onto canvas_bgr at (x0, y0), more of the frame where alpha is high."""
    import numpy as np
    h, w = frame_bgr.shape[:2]
    region = canvas_bgr[y0:y0 + h, x0:x0 + w]
    a = (alpha.astype(np.float32) / 255.0)[:, :, None]
    region[:] = (frame_bgr * a + region * (1.0 - a)).astype(np.uint8)


# ---------------------------------------------------------------------------
# A whole video
# ---------------------------------------------------------------------------
def video_extension(background):
    return ".webm" if background is None else ".mp4"


def _ffmpeg():
    import ffmpeg_locate
    return ffmpeg_locate.get_ffmpeg()


def remove_video(src, out, model_key, background, progress=None, cancel=None,
                 start=0.0, end=None, keep_audio=True):
    """Remove the background from src (from `start` to `end` seconds) and save it to out.

    The extension of `out` should come from video_extension(background): MP4 with the
    colour filled in, or a WebM with see-through pixels. Frames are cut out one at a
    time and streamed to FFmpeg, and the original audio is attached. Returns out, or
    None if cancel() said to stop (the half-made file is deleted)."""
    import cv2
    import numpy as np

    cap = cv2.VideoCapture(src)
    if not cap.isOpened():
        raise RuntimeError("Could not open the video.")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    first = max(0, int(round(start * fps)))
    last = total if end is None else min(total, int(round(end * fps)))
    count = max(1, last - first)
    if first:
        cap.set(cv2.CAP_PROP_POS_FRAMES, first)
    even_w, even_h = width // 2 * 2, height // 2 * 2  # the encoders want even sizes

    ffmpeg = _ffmpeg()
    cmd = [ffmpeg, "-y", "-f", "rawvideo", "-pix_fmt", "rgba" if background is None else "bgr24",
           "-s", f"{even_w}x{even_h}", "-r", f"{fps:.6f}", "-i", "-"]
    with_audio = keep_audio
    if with_audio:
        cmd += ["-ss", f"{start:.3f}"]
        if end is not None:
            cmd += ["-t", f"{max(0.0, end - start):.3f}"]
        cmd += ["-i", src]
    cmd += ["-map", "0:v:0"] + (["-map", "1:a:0?"] if with_audio else [])
    if background is None:
        cmd += ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "30",
                "-auto-alt-ref", "0"]
        audio_codec = "libopus"
    else:
        cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p"]
        audio_codec = "aac"
    if with_audio:
        cmd += ["-c:a", audio_codec, "-b:a", "192k", "-shortest"]
    cmd.append(out)

    log = tempfile.TemporaryFile()
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log,
                            creationflags=_NO_WINDOW)
    stopped = False
    failed = None
    done = 0
    try:
        for _ in range(count):
            if cancel and cancel():
                stopped = True
                break
            ok, frame = cap.read()
            if not ok:
                break
            frame = frame[:even_h, :even_w]
            alpha = alpha_of_bgr(frame, model_key)
            if background is None:
                rgba = cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA)
                rgba[:, :, 3] = alpha
                data = rgba
            else:
                bgr_fill = np.array(background[::-1], dtype=np.float32)
                a = (alpha.astype(np.float32) / 255.0)[:, :, None]
                data = (frame * a + bgr_fill * (1.0 - a)).astype(np.uint8)
            try:
                proc.stdin.write(np.ascontiguousarray(data).tobytes())
            except (BrokenPipeError, OSError):
                failed = True  # FFmpeg quit early; its log says why
                break
            done += 1
            if progress:
                progress(done, count)
    finally:
        cap.release()
        try:
            proc.stdin.close()
        except OSError:
            pass
        if stopped:
            proc.kill()
        proc.wait()
    if stopped:
        log.close()
        if os.path.exists(out):
            os.remove(out)
        return None
    if proc.returncode or failed:
        log.seek(0)
        tail = log.read().decode("utf-8", "ignore").strip().splitlines()[-3:]
        log.close()
        raise RuntimeError(" ".join(tail) or "FFmpeg could not save the video.")
    log.close()
    return out


# ---------------------------------------------------------------------------
# A GIF
# ---------------------------------------------------------------------------
def rgba_to_gif_frame(rgba, colors=255):
    """An RGBA frame as a palette image whose see-through pixels use palette slot 255."""
    from PIL import Image
    alpha = rgba.getchannel("A")
    frame = rgba.convert("RGB").quantize(colors=max(2, min(255, colors)), method=Image.Quantize.FASTOCTREE)
    frame.paste(255, alpha.point(lambda a: 255 if a < 128 else 0))
    frame.info["transparency"] = 255
    return frame


def save_gif(frames, out, durations, loop=0, colors=256):
    """Save PIL frames as a GIF. Frames may be RGBA (see-through) or RGB. `colors` caps the
    palette (fewer colours: a smaller, rougher GIF)."""
    if frames[0].mode == "RGBA":
        frames = [rgba_to_gif_frame(f, min(colors, 255)) for f in frames]
        frames[0].save(out, save_all=True, append_images=frames[1:], duration=durations,
                       loop=loop, transparency=255, disposal=2)
        return
    if colors < 256:
        frames = [f.quantize(colors=colors) for f in frames]
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=durations,
                   loop=loop, disposal=2)


def remove_gif(src, out, model_key, background, progress=None, cancel=None):
    """Remove the background from every frame of a GIF and save the result to out (a .gif).
    Returns out, or None if cancel() said to stop."""
    from PIL import Image, ImageSequence
    gif = Image.open(src)
    n = getattr(gif, "n_frames", 1)
    frames, durations = [], []
    for i, frame in enumerate(ImageSequence.Iterator(gif), 1):
        if cancel and cancel():
            return None
        durations.append(frame.info.get("duration", gif.info.get("duration", 100)) or 100)
        frames.append(remove_pil(_flatten(frame), model_key, background))
        if progress:
            progress(i, n)
    save_gif(frames, out, durations, loop=gif.info.get("loop", 0))
    return out


def _flatten(frame):
    """A GIF frame with its own see-through bits put on white, since the AI model reads RGB."""
    from PIL import Image
    rgba = frame.convert("RGBA")
    base = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    return Image.alpha_composite(base, rgba).convert("RGB")
