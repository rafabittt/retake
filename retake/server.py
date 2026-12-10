"""Retake web server. Listens only on 127.0.0.1; the outside world reaches it through the tunnel.

Two kinds of visitor:
- the owner, on this computer (http://localhost:<port>/): sees every project, turns the outside link on and off,
  can delete any note.
- a guest with a project link (/p/<secret token>/): sees only that project's videos, writes notes,
  deletes only their own notes, approves or reopens fixes.
"""
from __future__ import annotations

import json
import mimetypes
import os
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

from . import media, store, tunnel

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web')
DEFAULT_PORT = 8780
MAX_BODY = 12 * 1024 * 1024
TOKEN_PATH = re.compile(r'^/p/([A-Za-z0-9_-]{16,64})(/.*)?$')
STATIC = {'grafite.css', 'review.js', 'review.css', 'icon.svg'}


def project_payload(p: dict, outside: str | None) -> dict:
    vids = store.scan(p, with_probe=False)
    out = {'id': p['id'], 'title': p['title'], 'folder': p['folder'], 'videos': len(vids),
           'local': f'/p/{p["token"]}/', 'link': f'{outside}/p/{p["token"]}/' if outside else None,
           'pending': 0, 'fixed': 0, 'updated': max([v['updated'] for v in vids] + [0])}
    for v in vids:
        s = store.summary(p, v['id'])
        out['pending'] += s['pending']
        out['fixed'] += s['fixed']
    return out


class Handler(BaseHTTPRequestHandler):
    server_version = 'Retake'
    sys_version = ''
    protocol_version = 'HTTP/1.1'

    # ------------------------------------------------------------ basics
    def log_message(self, fmt, *args):
        if len(args) > 1 and str(args[1])[:1] in '45':
            sys.stderr.write('%s %s\n' % (time.strftime('%d/%m %H:%M:%S'), fmt % args))

    @property
    def port(self):
        return self.server.server_address[1]

    def local_host(self):
        return self.headers.get('Host', '') in {f'127.0.0.1:{self.port}', f'localhost:{self.port}'}

    def is_owner(self):
        # requests that come through a tunnel carry these headers; local ones do not
        return self.local_host() and not (self.headers.get('Cf-Connecting-Ip') or self.headers.get('X-Forwarded-For'))

    def host_ok(self):
        h = self.headers.get('Host', '')
        if self.local_host() or re.fullmatch(r'[a-z0-9-]+\.trycloudflare\.com', h):
            return True
        fixed = urlparse(tunnel.config().get('public_url') or '').netloc
        return bool(fixed) and h == fixed

    def origin_ok(self):
        o = self.headers.get('Origin')
        h = self.headers.get('Host', '')
        return o is None or o in {f'https://{h}', f'http://{h}'}

    def end_headers(self):
        self.send_header('X-Robots-Tag', 'noindex, nofollow')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        super().end_headers()

    def send_bytes(self, b: bytes, ctype: str, code=200, cache='no-store'):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(b)))
        self.send_header('Cache-Control', cache)
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(b)

    def send_json(self, obj, code=200):
        self.send_bytes(json.dumps(obj, ensure_ascii=False).encode(), 'application/json; charset=utf-8', code)

    def fail(self, msg, code=400):
        self.send_json({'error': msg}, code)

    def not_found(self):
        page = ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                '<title>Retake</title><body style="font:16px/1.5 -apple-system,system-ui,sans-serif;background:#F0F0F3;'
                'color:#1D1D1F;display:grid;place-items:center;min-height:90vh;margin:0;padding:16px;text-align:center">'
                '<div><p style="font-weight:600;font-size:20px;margin:0 0 6px">Retake</p>'
                '<p style="margin:0;color:#5E5E63">This link is not valid or was turned off. Ask for a new one.<br>'
                'Este link não vale mais ou foi desligado. Peça um novo.</p></div>')
        self.send_bytes(page.encode(), 'text/html; charset=utf-8', 404)

    def body_json(self):
        n = int(self.headers.get('Content-Length') or 0)
        if n <= 0 or n > MAX_BODY:
            raise store.RetakeError('Invalid size.')
        try:
            data = json.loads(self.rfile.read(n))
        except ValueError:
            raise store.RetakeError('Invalid JSON.')
        if not isinstance(data, dict):
            raise store.RetakeError('Invalid JSON.')
        return data

    def serve_file(self, p: str | None, inside: str, cache='no-cache'):
        if not p:
            return self.not_found()
        p = os.path.realpath(p)
        inside = os.path.realpath(inside)
        if not (p.startswith(inside + os.sep)) or not os.path.isfile(p):
            return self.not_found()
        size = os.path.getsize(p)
        ctype = mimetypes.guess_type(p)[0] or 'application/octet-stream'
        if p.lower().endswith(('.mov', '.m4v')):
            ctype = 'video/mp4'   # browsers play H.264 .mov files when told it is mp4
        start, end = 0, size - 1
        m = re.match(r'bytes=(\d*)-(\d*)$', self.headers.get('Range') or '')
        if m and size and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else size - 1
            else:
                start = max(0, size - int(m.group(2)))
            end = min(end, size - 1)
            if start > end:
                self.send_response(416)
                self.send_header('Content-Range', f'bytes */{size}')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            self.send_response(206)
            self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        else:
            self.send_response(200)
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(end - start + 1))
        self.send_header('Cache-Control', cache)
        self.end_headers()
        if self.command == 'HEAD':
            return
        try:
            with open(p, 'rb') as fh:
                fh.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = fh.read(min(1 << 20, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def page(self, name: str, cfg: dict):
        with open(os.path.join(WEB, name), encoding='utf-8') as fh:
            html = fh.read()
        inj = '<script>window.RETAKE = ' + json.dumps(cfg, ensure_ascii=False).replace('</', '<\\/') + ';</script>'
        self.send_bytes(html.replace('<!--RETAKE-CONFIG-->', inj, 1).encode(), 'text/html; charset=utf-8')

    # ------------------------------------------------------------ routing
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self.host_ok():
            return self.send_error(403)
        try:
            self.route_get()
        except store.RetakeError as e:
            self.fail(str(e), 404)

    def do_POST(self):
        if not self.host_ok() or not self.origin_ok():
            return self.send_error(403)
        try:
            self.route_post()
        except store.RetakeError as e:
            self.fail(str(e), 400)

    def route_get(self):
        path = urlparse(self.path).path
        if path.startswith('/static/') and path[8:] in STATIC:
            return self.serve_file(os.path.join(WEB, path[8:]), WEB, cache='no-cache')
        m = TOKEN_PATH.match(path)
        if m:
            return self.project_get(m.group(1), m.group(2) or '/')
        if not self.is_owner():
            return self.not_found()
        if path in ('/', '/index.html'):
            return self.page('home.html', {'port': self.port})
        if path == '/api/projects':
            outside = tunnel.status()
            items = [project_payload(p, outside['url']) for p in store.load_projects().values() if p.get('active', True)]
            items.sort(key=lambda x: -x['updated'])
            return self.send_json({'projects': items, 'share': outside})
        if path == '/api/share':
            return self.send_json(tunnel.status())
        return self.not_found()

    def route_post(self):
        path = urlparse(self.path).path
        m = TOKEN_PATH.match(path)
        if m:
            return self.project_post(m.group(1), m.group(2) or '/')
        if not self.is_owner():
            return self.not_found()
        data = self.body_json()
        if path == '/api/share':
            st = tunnel.start(self.port) if data.get('on') else tunnel.stop()
            return self.send_json(st)
        if path == '/api/projects':
            p = store.create_project(str(data.get('title') or ''), str(data.get('folder') or ''))
            return self.send_json(project_payload(p, tunnel.status()['url']))
        return self.not_found()

    # ------------------------------------------------------------ one project (guest link)
    def project_get(self, token, rest):
        p = store.project_by_token(token)
        if not p:
            return self.not_found()
        if rest in ('/', ''):
            if not self.path.split('?')[0].endswith('/'):
                self.send_response(301)
                self.send_header('Location', f'/p/{token}/')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            return self.page('review.html', {'base': f'/p/{token}', 'title': p['title'], 'owner': self.is_owner()})
        if rest == '/api/project':
            vids = store.scan(p)
            out = []
            for v in vids:
                vers = [{k: x.get(k) for k in ('v', 'fps', 'width', 'height', 'duration', 'added', 'audio')} |
                        {'ready': media.playable(p, v['id'], x) is not None} for x in v['versions']]
                for x in v['versions']:
                    media.thumb(p, v['id'], x)
                out.append({'id': v['id'], 'title': v['title'], 'latest': v['latest'], 'versions': vers,
                            'notes': store.summary(p, v['id']), 'notes_mtime': store.notes_mtime(p, v['id'])})
            return self.send_json({'title': p['title'], 'videos': out, 'owner': self.is_owner()})
        m = re.fullmatch(r'/(media|thumb)/([a-z0-9-]{1,120})/(\d{1,4})', rest)
        if m:
            video = store.get_video(p, m.group(2))
            ver = store.version_of(video, int(m.group(3)))
            f = media.playable(p, video['id'], ver) if m.group(1) == 'media' else media.thumb(p, video['id'], ver)
            return self.serve_file(f, p['folder'], cache='no-cache' if m.group(1) == 'media' else 'max-age=60')
        m = re.fullmatch(r'/api/notes/([a-z0-9-]{1,120})', rest)
        if m:
            data = store.read_notes(p, m.group(1))
            return self.send_json({'notes': data['notes'], 'mtime': store.notes_mtime(p, m.group(1))})
        m = re.fullmatch(r'/img/([a-z0-9-]{1,120})/(\d{1,6})\.jpg', rest)
        if m:
            return self.serve_file(os.path.join(p['folder'], store.image_rel(m.group(1), int(m.group(2)))),
                                   os.path.join(p['folder'], 'review'), cache='max-age=30')
        return self.not_found()

    def project_post(self, token, rest):
        p = store.project_by_token(token)
        if not p:
            return self.not_found()
        data = self.body_json()
        m = re.fullmatch(r'/api/notes/([a-z0-9-]{1,120})', rest)
        if m:
            n = store.add_note(p, m.group(1), text=str(data.get('text') or ''), author=str(data.get('author') or ''),
                               version=data.get('version'), t=float(data.get('t') or 0), t2=data.get('t2'),
                               pin=data.get('pin'), drawing=data.get('drawing'), image_data_url=data.get('image'))
            return self.send_json({'note': n, 'mtime': store.notes_mtime(p, m.group(1))})
        m = re.fullmatch(r'/api/notes/([a-z0-9-]{1,120})/(\d{1,6})', rest)
        if m:
            vid, nid = m.group(1), int(m.group(2))
            action = data.get('action')
            author = str(data.get('author') or '').strip()[:60]
            if action == 'status':
                st = str(data.get('status') or '')
                if st not in ('approved', 'still_there', 'open'):
                    raise store.RetakeError('Invalid status.')
                n = store.set_status(p, vid, nid, st, author=author, comment=str(data.get('comment') or ''))
            elif action == 'reply':
                if not author:
                    raise store.RetakeError('Missing author name.')
                n = store.reply_note(p, vid, nid, text=str(data.get('text') or ''), author=author, kind='person')
            elif action == 'delete':
                store.delete_note(p, vid, nid, author=None if self.is_owner() else author)
                n = None
            else:
                raise store.RetakeError('Unknown action.')
            return self.send_json({'note': n, 'mtime': store.notes_mtime(p, vid)})
        return self.not_found()


def serve(port: int = DEFAULT_PORT, share: bool = False):
    srv = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    srv.daemon_threads = True
    st = store.jload(tunnel.STATE, {})
    st['server_pid'], st['port'] = os.getpid(), port
    store.jsave(tunnel.STATE, st)
    print(f'Retake is running: http://localhost:{port}/  (Ctrl+C to stop)', flush=True)
    if share:
        try:
            s = tunnel.start(port, wait=False)
            print(f'Outside link: {s["url"]}', flush=True)
        except store.RetakeError as e:
            print(f'Outside link failed: {e}', flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if share and not tunnel.status().get('fixed'):
            tunnel.stop()
