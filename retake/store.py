"""Projects, videos, versions and notes, all as plain files on disk.

Layout
------
~/.retake/projects.json            registry of projects (title, folder, secret token)
<project folder>/                  your videos; versions are grouped by name: reel_v1.mp4, reel_v2.mp4 -> "reel"
<project folder>/review/<video>.json        notes for every version of that video (read and answer these)
<project folder>/review/<video>/note_<n>.jpg the frame each note was written on, with the drawing
<project folder>/review/_media/             light copies and thumbnails for the browser (safe to delete)

Every writer (web server, CLI, MCP, an agent editing by hand) takes the same file lock, so nobody
overwrites anybody.
"""
from __future__ import annotations

import base64
import contextlib
import fcntl
import hashlib
import hmac
import json
import math
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
import unicodedata

HOME = os.path.expanduser(os.environ.get('RETAKE_HOME', '~/.retake'))
REGISTRY = os.path.join(HOME, 'projects.json')
VIDEO_EXT = ('.mp4', '.mov', '.m4v', '.webm')
SKIP_DIRS = {'review', 'node_modules', '__pycache__'}
MAX_DEPTH = 3
STATUSES = ('open', 'fixed', 'approved', 'still_there')
OWNER_KEY = os.path.join(HOME, 'owner.key')
MAX_IMAGE_BYTES = 3_000_000           # one frame picture (the page sends ~100-400 KB)
MAX_NOTES_PER_VIDEO = 500
MAX_IMAGES_MB_PER_PROJECT = 500       # past this, notes are still saved, without the picture
VERSION_RE = re.compile(r'^(?P<base>.*?)[\s_.-]*v(?P<n>\d{1,3})$', re.I)
EXAMPLE_FILE = 'reel_v2.mp4'            # shown to the owner of an empty project; split_version must read it

NOTES_README = (
    'Retake review notes. One file per video, covering all its versions. '
    'Each note: id, version (the version the person was watching), t/t2 = seconds (t2 = end of a range or null), '
    'frame/frame2 = frame numbers at that version\'s fps, text, author, pin = [x, y] and drawing = shapes, '
    'all in 0..1 of the video frame (0,0 = top left). image = the frame with the drawing, relative to the project folder. '
    'status: open -> fixed (by the editor/agent, with a reply and fixed_in = the version that has the fix) -> '
    'approved, or still_there if the fix did not work. replies = the conversation on the note. '
    'browser = a one-way hash of the guest\'s browser, only used to let them delete their own note. '
    'To answer: `retake reply <project> <video> <id> "what you changed" --fixed --version <n>` or the MCP tool reply_note. '
    'If you edit this file by hand, keep it valid JSON; the review page picks up changes by itself.'
)


# ---------------------------------------------------------------- helpers
def now_iso() -> str:
    return time.strftime('%Y-%m-%dT%H:%M:%S%z')


def slugify(s: str) -> str:
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    s = re.sub(r'[^a-zA-Z0-9]+', '-', s).strip('-').lower()
    return s or 'video'


def jload(path, default):
    try:
        with open(path, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def jsave(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f'{path}.{os.getpid()}.{threading.get_ident()}.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    os.replace(tmp, path)


@contextlib.contextmanager
def locked(path):
    """Exclusive lock shared by every process that writes `path`."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.lock', 'a') as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


class RetakeError(Exception):
    """A problem the person can fix (shown as-is)."""


# ---------------------------------------------------------------- projects
def load_projects() -> dict:
    return jload(REGISTRY, {}).get('projects', {})


def save_projects(projects: dict):
    jsave(REGISTRY, {'_readme': 'Retake projects. token = the secret part of the client link. Keep it private.',
                     'projects': projects})


def create_project(title: str, folder: str, pid: str | None = None) -> dict:
    folder = os.path.realpath(os.path.expanduser(folder))
    if not os.path.isdir(folder):
        raise RetakeError(f'Folder not found: {folder}')
    with locked(REGISTRY):
        projects = load_projects()
        for p in projects.values():
            if p['folder'] == folder:
                raise RetakeError(f'This folder is already the project "{p["id"]}".')
        base = slugify(pid or title)
        pid, i = base, 2
        while pid in projects:
            pid, i = f'{base}-{i}', i + 1
        p = {'id': pid, 'title': title.strip() or pid, 'folder': folder,
             'token': secrets.token_urlsafe(18), 'created': now_iso(), 'active': True}
        projects[pid] = p
        save_projects(projects)
    return p


def get_project(ref: str) -> dict:
    """Find a project by id, title or token."""
    projects = load_projects()
    if ref in projects:
        return projects[ref]
    for p in projects.values():
        if ref and (p['token'] == ref or p['title'].lower() == ref.lower() or slugify(ref) == p['id']):
            return p
    raise RetakeError(f'No project "{ref}". Projects: {", ".join(projects) or "(none yet)"}')


def project_by_token(token: str) -> dict | None:
    for p in load_projects().values():
        if hmac.compare_digest(str(p.get('token', '')), token) and p.get('active', True):
            return p
    return None


def owner_key() -> str:
    """The owner's secret. The dashboard opens only in a browser that has it (see `retake open`)."""
    key = (jload(OWNER_KEY, None) or {}).get('key') if os.path.isfile(OWNER_KEY) else None
    if key:
        return key
    os.makedirs(HOME, mode=0o700, exist_ok=True)
    with contextlib.suppress(OSError):
        os.chmod(HOME, 0o700)
    with locked(OWNER_KEY):
        key = (jload(OWNER_KEY, None) or {}).get('key')
        if not key:
            key = secrets.token_urlsafe(32)
            tmp = OWNER_KEY + '.tmp'
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, 'w') as fh:
                json.dump({'_readme': 'Retake owner secret: opens the dashboard. Never share it.', 'key': key}, fh)
            os.replace(tmp, OWNER_KEY)
    return key


def browser_hash(browser_id) -> str | None:
    """One-way hash of the random id a guest's browser keeps, so only that browser deletes its notes."""
    b = str(browser_id or '').strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,64}', b):
        return None
    return hashlib.sha256(('retake:' + b).encode()).hexdigest()[:32]


def update_project(pid: str, **changes) -> dict:
    with locked(REGISTRY):
        projects = load_projects()
        if pid not in projects:
            raise RetakeError(f'No project "{pid}".')
        projects[pid].update(changes)
        save_projects(projects)
        return projects[pid]


def new_token(pid: str) -> dict:
    return update_project(pid, token=secrets.token_urlsafe(18))


# ---------------------------------------------------------------- probing (ffprobe), cached
_probe_cache: dict = {}
_probe_lock = threading.Lock()
PROBE_FILE = os.path.join(HOME, 'cache', 'probe.json')


def probe(path: str) -> dict:
    st = os.stat(path)
    key = f'{path}|{st.st_size}|{int(st.st_mtime)}'
    with _probe_lock:
        if not _probe_cache:
            _probe_cache.update(jload(PROBE_FILE, {}))
        if key in _probe_cache:
            return _probe_cache[key]
    info = {'fps': 30.0, 'width': 0, 'height': 0, 'duration': 0.0, 'codec': '', 'audio': False}
    ffprobe = shutil.which('ffprobe') or '/opt/homebrew/bin/ffprobe'
    try:
        out = subprocess.run([ffprobe, '-v', 'error', '-show_entries',
                              'stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate:format=duration',
                              '-of', 'json', path], capture_output=True, text=True, timeout=30)
        data = json.loads(out.stdout or '{}')
        for s in data.get('streams', []):
            if s.get('codec_type') == 'video' and not info['width']:
                info.update(width=s.get('width', 0), height=s.get('height', 0), codec=s.get('codec_name', ''))
                for k in ('avg_frame_rate', 'r_frame_rate'):
                    num, _, den = (s.get(k) or '0/0').partition('/')
                    if num and den and float(den) > 0 and float(num) > 0:
                        info['fps'] = round(float(num) / float(den), 3)
                        break
            elif s.get('codec_type') == 'audio':
                info['audio'] = True
        info['duration'] = round(float(data.get('format', {}).get('duration') or 0), 3)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    with _probe_lock:
        _probe_cache[key] = info
        with contextlib.suppress(OSError):
            jsave(PROBE_FILE, _probe_cache)
    return info


# ---------------------------------------------------------------- videos and versions
def split_version(stem: str):
    """'Reel Summer Promo v3' -> ('Reel Summer Promo', 3); 'intro' -> ('intro', None)"""
    m = VERSION_RE.match(stem)
    if m and m.group('base').strip(' _.-'):
        return m.group('base').strip(' _.-'), int(m.group('n'))
    return stem, None


def scan(project: dict, with_probe: bool = True) -> list[dict]:
    """All videos of a project, each with its versions (oldest first)."""
    root = project['folder']
    groups: dict = {}
    for d, dirs, files in os.walk(root):
        depth = os.path.relpath(d, root).count(os.sep) + (0 if d == root else 1)
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not x.startswith(('.', '_')) and depth < MAX_DEPTH)
        for fn in files:
            if fn.startswith('.') or not fn.lower().endswith(VIDEO_EXT):
                continue
            path = os.path.join(d, fn)
            rel = os.path.relpath(path, root)
            base, n = split_version(os.path.splitext(fn)[0])
            reldir = os.path.relpath(d, root)
            key = base if reldir == '.' else f'{reldir}/{base}'
            groups.setdefault(slugify(key), {'title': base.replace('_', ' ').strip(), 'files': []})['files'].append(
                (n, os.path.getmtime(path), rel, path))
    videos = []
    for vid, g in groups.items():
        files = sorted(g['files'], key=lambda x: ((x[0] if x[0] is not None else 1), x[1]))
        versions, used = [], set()
        for n, mtime, rel, path in files:
            num = n if n is not None and n not in used else (max(used) + 1 if used else 1)
            used.add(num)
            v = {'v': num, 'file': rel, 'mtime': mtime, 'added': time.strftime('%Y-%m-%dT%H:%M:%S', time.localtime(mtime)),
                 'size_mb': round(os.path.getsize(path) / 1e6, 1)}
            if with_probe:
                v.update(probe(path))
            versions.append(v)
        versions.sort(key=lambda x: x['v'])
        videos.append({'id': vid, 'title': g['title'], 'versions': versions,
                       'latest': versions[-1]['v'], 'updated': max(x['mtime'] for x in versions)})
    videos.sort(key=lambda x: -x['updated'])
    return videos


def get_video(project: dict, vid: str, with_probe: bool = True) -> dict:
    for v in scan(project, with_probe):
        if v['id'] == vid or slugify(vid) == v['id'] or v['title'].lower() == vid.lower():
            return v
    raise RetakeError(f'No video "{vid}" in project "{project["id"]}".')


def version_of(video: dict, n: int | None) -> dict:
    if n is None:
        return video['versions'][-1]
    for v in video['versions']:
        if v['v'] == int(n):
            return v
    raise RetakeError(f'Video "{video["id"]}" has no version {n}.')


# ---------------------------------------------------------------- notes
def notes_path(project: dict, vid: str) -> str:
    return os.path.join(project['folder'], 'review', f'{vid}.json')


def image_rel(vid: str, nid: int) -> str:
    return f'review/{vid}/note_{nid}.jpg'


def read_notes(project: dict, vid: str) -> dict:
    data = jload(notes_path(project, vid), None) or {}
    data.setdefault('notes', [])
    for n in data['notes']:
        n.setdefault('replies', [])
        n.setdefault('status', 'open')
    return data


def notes_mtime(project: dict, vid: str) -> float:
    try:
        return os.path.getmtime(notes_path(project, vid))
    except OSError:
        return 0.0


@contextlib.contextmanager
def editing_notes(project: dict, vid: str, video: dict | None = None):
    """Read-modify-write the notes of one video under the shared lock."""
    path = notes_path(project, vid)
    with locked(path):
        data = read_notes(project, vid)
        yield data
        data['_readme'] = NOTES_README
        data['project'] = project['id']
        data['video'] = vid
        if video:
            data['title'] = video['title']
            data['versions'] = [{'v': x['v'], 'file': x['file'], 'fps': x.get('fps')} for x in video['versions']]
        data['updated'] = now_iso()
        order = ['_readme', 'project', 'video', 'title', 'versions', 'updated', 'notes']
        ordered = {k: data[k] for k in order if k in data}
        ordered.update({k: v for k, v in data.items() if k not in ordered})
        jsave(path, ordered)


def _num(x, what='time') -> float:
    try:
        f = float(x)
    except (TypeError, ValueError):
        raise RetakeError(f'Invalid {what}.')
    if not math.isfinite(f):
        raise RetakeError(f'Invalid {what}.')
    return f


def _unit(x) -> float:
    return round(min(1.0, max(0.0, _num(x, 'point'))), 4)


def _clean_shapes(shapes) -> list:
    out = []
    if not isinstance(shapes, list):
        return out
    for s in shapes[:40]:
        if not isinstance(s, dict) or s.get('type') not in ('pen', 'arrow', 'box', 'circle'):
            continue
        color = s.get('color') if isinstance(s.get('color'), str) and re.fullmatch(r'#[0-9A-Fa-f]{6}', s.get('color', '')) else '#FF4D3A'
        r4 = lambda p: [_unit(p[0]), _unit(p[1])]
        try:
            if s['type'] == 'pen':
                pts = [r4(p) for p in list(s.get('pts') or [])[:2000]]
                if len(pts) >= 2:
                    out.append({'type': 'pen', 'color': color, 'pts': pts})
            else:
                out.append({'type': s['type'], 'color': color, 'a': r4(s['a']), 'b': r4(s['b'])})
        except (KeyError, TypeError, ValueError, IndexError, RetakeError):
            continue
    return out


def _images_bytes(project: dict) -> int:
    total, review = 0, os.path.join(project['folder'], 'review')
    with contextlib.suppress(OSError):
        for d in os.scandir(review):
            if d.is_dir(follow_symlinks=False) and not d.name.startswith('_'):
                for f in os.scandir(d.path):
                    if f.is_file(follow_symlinks=False):
                        total += f.stat().st_size
    return total


def _jpeg(image_data_url) -> bytes | None:
    if not isinstance(image_data_url, str):
        return None
    m = re.match(r'^data:image/jpeg;base64,([A-Za-z0-9+/=]+)$', image_data_url.strip())
    if not m or len(m.group(1)) > MAX_IMAGE_BYTES * 4 // 3 + 4:
        return None
    try:
        raw = base64.b64decode(m.group(1), validate=True)
    except ValueError:
        return None
    # a real JPEG starts with the SOI marker and ends with EOI; it is always served as image/jpeg with nosniff
    if raw[:3] != b'\xff\xd8\xff' or b'\xff\xd9' not in raw[-1024:] or len(raw) > MAX_IMAGE_BYTES:
        return None
    return raw


def add_note(project: dict, vid: str, *, text: str, author: str, version: int | None = None, t: float = 0,
             t2: float | None = None, pin=None, drawing=None, image_data_url: str | None = None,
             browser: str | None = None) -> dict:
    video = get_video(project, vid)
    ver = version_of(video, version)
    text = str(text or '').strip()[:4000]
    author = str(author or '').strip()[:60]
    if not text:
        raise RetakeError('The note is empty.')
    if not author:
        raise RetakeError('Missing author name.')
    fps = ver.get('fps') or 30
    t = round(max(0.0, _num(t or 0)), 3)
    t2 = round(_num(t2), 3) if t2 is not None and _num(t2) > t else None
    raw = _jpeg(image_data_url)
    if raw and _images_bytes(project) + len(raw) > MAX_IMAGES_MB_PER_PROJECT * 1_000_000:
        raw = None
    with editing_notes(project, video['id'], video) as data:
        if len(data['notes']) >= MAX_NOTES_PER_VIDEO:
            raise RetakeError(f'This video already has {MAX_NOTES_PER_VIDEO} notes.')
        # ids are never reused, even after a delete, so a note number always means the same note
        nid = max([n.get('id', 0) for n in data['notes']] + [int(data.get('last_id') or 0)]) + 1
        data['last_id'] = nid
        note = {'id': nid, 'version': ver['v'], 't': t, 't2': t2, 'frame': round(t * fps),
                'frame2': round(t2 * fps) if t2 is not None else None, 'text': text, 'author': author,
                'created': now_iso(), 'pin': None, 'drawing': _clean_shapes(drawing), 'status': 'open',
                'fixed_in': None, 'replies': [], 'image': None}
        if isinstance(pin, (list, tuple)) and len(pin) == 2:
            with contextlib.suppress(RetakeError):
                note['pin'] = [_unit(pin[0]), _unit(pin[1])]
        if browser_hash(browser):
            note['browser'] = browser_hash(browser)
        if raw:
            img = os.path.join(project['folder'], image_rel(video['id'], nid))
            os.makedirs(os.path.dirname(img), exist_ok=True)
            with open(img, 'wb') as fh:
                fh.write(raw)
            note['image'] = image_rel(video['id'], nid)
        data['notes'].append(note)
        data['notes'].sort(key=lambda n: (n.get('t') or 0, n.get('id')))
    return note


def _find(data: dict, nid: int) -> dict:
    for n in data['notes']:
        if n.get('id') == int(nid):
            return n
    raise RetakeError(f'No note {nid}.')


def reply_note(project: dict, vid: str, nid: int, *, text: str, author: str = 'Agent', fixed: bool = False,
               fixed_in: int | None = None, kind: str = 'agent') -> dict:
    video = get_video(project, vid, with_probe=False)
    text = (text or '').strip()[:4000]
    if not text and not fixed:
        raise RetakeError('The reply is empty.')
    with editing_notes(project, video['id'], video) as data:
        n = _find(data, nid)
        if text:
            if len(n['replies']) >= 200:
                raise RetakeError('This note already has too many replies.')
            n['replies'].append({'author': (author or 'Agent')[:60], 'text': text, 'at': now_iso(), 'kind': kind})
        if fixed:
            n['status'] = 'fixed'
            n['fixed_in'] = int(fixed_in) if fixed_in is not None else video['latest']
    return n


def set_status(project: dict, vid: str, nid: int, status: str, *, author: str = '', comment: str = '') -> dict:
    if status not in STATUSES:
        raise RetakeError(f'Status must be one of: {", ".join(STATUSES)}')
    video = get_video(project, vid, with_probe=False)
    with editing_notes(project, video['id'], video) as data:
        n = _find(data, nid)
        n['status'] = status
        if status == 'open':
            n['fixed_in'] = None
        if comment.strip():
            n['replies'].append({'author': (author or 'Someone')[:60], 'text': comment.strip()[:4000], 'at': now_iso(),
                                 'kind': 'person'})
        elif author and status in ('approved', 'still_there'):
            n['replies'].append({'author': author[:60], 'text': '', 'at': now_iso(), 'kind': 'status', 'status': status})
    return n


OWNER = object()


def delete_note(project: dict, vid: str, nid: int, *, browser=OWNER) -> None:
    """browser=OWNER: the owner, deletes anything. Otherwise the guest's browser id: only notes that browser wrote.
    Nothing is lost for good: the note goes to review/_deleted/<video>.jsonl and its picture next to it."""
    video = get_video(project, vid, with_probe=False)
    with editing_notes(project, video['id'], video) as data:
        n = _find(data, nid)
        if browser is not OWNER:
            h = browser_hash(browser)
            if not h or not n.get('browser') or not hmac.compare_digest(n['browser'], h):
                raise RetakeError('You can only delete notes you wrote in this browser.')
        data['notes'] = [x for x in data['notes'] if x is not n]
        trash = os.path.join(project['folder'], 'review', '_deleted')
        os.makedirs(trash, exist_ok=True)
        stamp = int(time.time())
        if n.get('image'):
            img = os.path.join(project['folder'], n['image'])
            if os.path.isfile(img):
                os.replace(img, os.path.join(trash, f'{video["id"]}_note_{nid}_{stamp}.jpg'))
        with open(os.path.join(trash, f'{video["id"]}.jsonl'), 'a', encoding='utf-8') as fh:
            fh.write(json.dumps(dict(n, deleted=now_iso()), ensure_ascii=False) + '\n')


def summary(project: dict, vid: str) -> dict:
    notes = read_notes(project, vid)['notes']
    c = {s: 0 for s in STATUSES}
    for n in notes:
        c[n.get('status', 'open')] = c.get(n.get('status', 'open'), 0) + 1
    return {'total': len(notes), **c, 'pending': c['open'] + c['still_there']}


# ---------------------------------------------------------------- publishing a new version
def publish(project: dict, src: str, vid: str | None = None, move: bool = False) -> dict:
    """Put a file into the project as the next version of `vid` (or as a new video)."""
    src = os.path.realpath(os.path.expanduser(src))
    if not os.path.isfile(src) or not src.lower().endswith(VIDEO_EXT):
        raise RetakeError(f'Not a video file: {src}')
    ext = os.path.splitext(src)[1].lower()
    videos = scan(project, with_probe=False)
    target = None
    if vid:
        target = next((v for v in videos if v['id'] == vid or v['id'] == slugify(vid) or v['title'].lower() == vid.lower()), None)
    if target:
        latest = target['versions'][-1]
        folder = os.path.join(project['folder'], os.path.dirname(latest['file']))
        base, _ = split_version(os.path.splitext(os.path.basename(latest['file']))[0])
        n = latest['v'] + 1
        sep = '_' if '_' in os.path.basename(latest['file']) or ' ' not in base else ' '
        name = f'{base}{sep}v{n}{ext}'
    else:
        base, n0 = split_version(os.path.splitext(os.path.basename(src))[0])
        base = vid or base
        n = n0 or 1
        folder = project['folder']
        name = f'{base}_v{n}{ext}'
    dest = os.path.join(folder, name)
    if os.path.exists(dest):
        raise RetakeError(f'Already exists: {dest}')
    if move:
        shutil.move(src, dest)
    else:
        shutil.copy2(src, dest)
    os.utime(dest, None)   # newest file = shown first
    return {'video': slugify(os.path.relpath(os.path.join(folder, base), project['folder'])),
            'version': n, 'file': os.path.relpath(dest, project['folder'])}
