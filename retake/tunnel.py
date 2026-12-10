"""The outside link: a free Cloudflare quick tunnel (no account) pointing at the local server.

- The address looks like https://<words>.trycloudflare.com and changes every time the tunnel restarts.
- For a fixed address, put it in ~/.retake/config.json as {"public_url": "https://review.example.com"} and run
  your own tunnel (Cloudflare named tunnel, Tailscale Funnel...) to http://127.0.0.1:<port>. Retake then uses
  that address and does not start a quick tunnel.
"""
from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import threading
import time
import urllib.request

from . import store

STATE = os.path.join(store.HOME, 'state.json')
CONFIG = os.path.join(store.HOME, 'config.json')
LOGDIR = os.path.join(store.HOME, 'logs')
_lock = threading.Lock()


def _set_state(**kv):
    st = store.jload(STATE, {})
    st.update(kv)
    store.jsave(STATE, st)


def config() -> dict:
    return store.jload(CONFIG, {})


def alive(pid) -> bool:
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, TypeError, ValueError):
        return False


def cloudflared() -> str | None:
    return shutil.which('cloudflared') or (
        '/opt/homebrew/bin/cloudflared' if os.path.exists('/opt/homebrew/bin/cloudflared') else None)


def status() -> dict:
    fixed = (config().get('public_url') or '').rstrip('/')
    if fixed:
        return {'on': True, 'url': fixed, 'fixed': True}
    st = store.jload(STATE, {})
    on = bool(st.get('url')) and alive(st.get('tunnel_pid'))
    return {'on': on, 'url': st.get('url') if on else None, 'fixed': False}


def _answers(url: str) -> bool:
    """The address reaches our server (it answers our 'unknown link' page)."""
    probe = url.rstrip('/') + '/p/' + 'x' * 24 + '/'
    try:
        # ask Cloudflare's DNS directly: the Mac may have cached "does not exist" for a brand-new name
        r = subprocess.run(['curl', '-s', '-m', '8', '--doh-url', 'https://1.1.1.1/dns-query', probe],
                           capture_output=True, timeout=12)
        if b'Retake' in r.stdout:
            return True
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        with urllib.request.urlopen(probe, timeout=8) as resp:
            return b'Retake' in resp.read(400)
    except urllib.error.HTTPError as e:
        return b'Retake' in e.read(400)
    except Exception:
        return False


def start(port: int, wait: bool = True) -> dict:
    with _lock:
        cur = status()
        if cur['on']:
            return cur
        cf = cloudflared()
        if not cf:
            raise store.RetakeError('cloudflared is not installed. On a Mac: brew install cloudflared')
        os.makedirs(LOGDIR, exist_ok=True)
        logp = os.path.join(LOGDIR, 'tunnel.log')
        log = open(logp, 'w')
        p = subprocess.Popen([cf, 'tunnel', '--no-autoupdate', '--url', f'http://127.0.0.1:{port}'],
                             stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True)
        _set_state(tunnel_pid=p.pid, url=None, started=store.now_iso())
        url = None
        for _ in range(120):
            txt = open(logp, encoding='utf-8', errors='ignore').read()
            m = re.search(r'https://[a-z0-9-]+\.trycloudflare\.com', txt)
            if m and 'Registered tunnel connection' in txt:
                url = m.group(0)
                break
            if p.poll() is not None:
                break
            time.sleep(0.5)
        if not url:
            with_kill(p.pid)
            _set_state(tunnel_pid=None, url=None)
            raise store.RetakeError(f'The Cloudflare tunnel did not open (internet?). Log: {logp}')
        _set_state(tunnel_pid=p.pid, url=url, started=store.now_iso())
        # keep the Mac awake while the tunnel runs (closing the lid still sleeps it)
        if shutil.which('caffeinate'):
            subprocess.Popen(['caffeinate', '-i', '-w', str(p.pid)], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    if wait:
        for _ in range(45):        # a new address takes a few seconds to work
            if _answers(url):
                break
            time.sleep(1)
    return status()


def with_kill(pid):
    try:
        os.kill(int(pid), signal.SIGTERM)
    except (OSError, TypeError, ValueError):
        pass


def stop() -> dict:
    with _lock:
        st = store.jload(STATE, {})
        if alive(st.get('tunnel_pid')):
            with_kill(st['tunnel_pid'])
        _set_state(tunnel_pid=None, url=None)
    return status()
