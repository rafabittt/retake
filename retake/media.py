"""Light copies (720p H.264) and thumbnails, made with ffmpeg in the background.

The original file is never touched. Everything here lives in <project>/review/_media/ and can be deleted.
"""
from __future__ import annotations

import os
import queue
import shutil
import subprocess
import threading

PROXY_OVER_MB = 40          # bigger files get a light copy so phones load fast
WEB_CODECS = {'h264', 'vp8', 'vp9', 'av1'}

_jobs: queue.Queue = queue.Queue()
_pending: set = set()
_lock = threading.Lock()
_worker = None


def ffmpeg() -> str | None:
    return shutil.which('ffmpeg') or ('/opt/homebrew/bin/ffmpeg' if os.path.exists('/opt/homebrew/bin/ffmpeg') else None)


def media_dir(project: dict) -> str:
    return os.path.join(project['folder'], 'review', '_media')


def proxy_path(project, vid, v) -> str:
    return os.path.join(media_dir(project), f'{vid}_v{v}.mp4')


def thumb_path(project, vid, v) -> str:
    return os.path.join(media_dir(project), f'{vid}_v{v}.jpg')


def needs_proxy(version: dict) -> bool:
    return version.get('size_mb', 0) > PROXY_OVER_MB or (version.get('codec') or 'h264') not in WEB_CODECS


def fresh(out: str, src: str) -> bool:
    return os.path.isfile(out) and os.path.getsize(out) > 0 and os.path.getmtime(out) >= os.path.getmtime(src)


def playable(project: dict, vid: str, version: dict) -> str | None:
    """Path the browser should get, or None while the light copy is being made for a file it cannot play."""
    src = os.path.join(project['folder'], version['file'])
    if needs_proxy(version):
        out = proxy_path(project, vid, version['v'])
        if fresh(out, src):
            return out
        request(project, vid, version)
        if (version.get('codec') or 'h264') not in WEB_CODECS:
            return None
    return src


def thumb(project: dict, vid: str, version: dict) -> str | None:
    src = os.path.join(project['folder'], version['file'])
    out = thumb_path(project, vid, version['v'])
    if fresh(out, src):
        return out
    request(project, vid, version)
    return None


def request(project: dict, vid: str, version: dict):
    key = (project['folder'], vid, version['v'])
    with _lock:
        if key in _pending:
            return
        _pending.add(key)
    _jobs.put((project, vid, dict(version)))
    _ensure_worker()


def _ensure_worker():
    global _worker
    with _lock:
        if _worker and _worker.is_alive():
            return
        _worker = threading.Thread(target=_run, name='retake-media', daemon=True)
        _worker.start()


def _run():
    while True:
        project, vid, version = _jobs.get()
        try:
            make(project, vid, version)
        except Exception:   # a broken file must not stop the worker
            pass
        finally:
            with _lock:
                _pending.discard((project['folder'], vid, version['v']))


def make(project: dict, vid: str, version: dict):
    ff = ffmpeg()
    if not ff:
        return
    src = os.path.join(project['folder'], version['file'])
    os.makedirs(media_dir(project), exist_ok=True)
    th = thumb_path(project, vid, version['v'])
    if not fresh(th, src):
        at = min(1.0, (version.get('duration') or 2) / 3)
        tmp = th + '.tmp.jpg'
        subprocess.run([ff, '-nostdin', '-v', 'error', '-y', '-ss', f'{at:.2f}', '-i', src, '-frames:v', '1',
                        '-vf', "scale='if(gt(iw,ih),640,-2)':'if(gt(iw,ih),-2,640)'", '-q:v', '4', tmp],
                       check=False, timeout=120)
        if os.path.isfile(tmp):
            os.replace(tmp, th)
    if needs_proxy(version):
        out = proxy_path(project, vid, version['v'])
        if not fresh(out, src):
            tmp = out + '.tmp.mp4'
            r = subprocess.run([ff, '-nostdin', '-v', 'error', '-y', '-i', src,
                                '-vf', "scale='if(gt(iw,ih),1280,-2)':'if(gt(iw,ih),-2,1280)':flags=lanczos",
                                '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-maxrate', '3500k',
                                '-bufsize', '7000k', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k',
                                '-movflags', '+faststart', tmp], check=False, timeout=3600)
            if r.returncode == 0 and os.path.isfile(tmp):
                os.replace(tmp, out)
            elif os.path.isfile(tmp):
                os.remove(tmp)
