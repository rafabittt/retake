"""retake: frame-accurate video review between people and AI agents.

  retake new "Acme launch" ~/Videos/acme      make a project from a folder of videos
  retake start [--share]                       run the server in the background (and the outside link)
  retake open                                  open your projects in the browser (lets this browser in)
  retake share | unshare                       turn the outside link on / off
  retake link <project>                        the link to send to the client
  retake projects | videos <project>
  retake notes <project> [--video V] [--status todo|open|fixed|approved|still_there|all] [--json]
  retake reply <project> <video> <note> "what changed" [--fixed] [--version N] [--as Claude]
  retake status <project> <video> <note> open|fixed|approved|still_there
  retake publish <file> --project P [--video V] [--move]   add a file as the next version
  retake serve [--port 8780] [--share]         run the server in this terminal
  retake stop                                  stop the background server and the outside link
  retake mcp                                   MCP server on stdio, for Claude Code and other agents
  retake service install|uninstall             start Retake when you log in (macOS only)
"""
from __future__ import annotations

import argparse
import json
import os
import plistlib
import subprocess
import sys
import time
import urllib.request
import webbrowser

from . import __version__, store, tunnel

LABEL = 'net.marcai.retake'


def port() -> int:
    return int(tunnel.config().get('port') or os.environ.get('RETAKE_PORT') or 8780)


def running(p: int | None = None) -> bool:
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{p or port()}/static/icon.svg', timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def start_background(share=False) -> None:
    if running():
        if share:
            tunnel.start(port())
        return
    os.makedirs(tunnel.LOGDIR, exist_ok=True)
    log = open(os.path.join(tunnel.LOGDIR, 'server.log'), 'a')
    pkg_parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = dict(os.environ, PYTHONPATH=pkg_parent + os.pathsep + os.environ.get('PYTHONPATH', ''))
    subprocess.Popen([sys.executable, '-m', 'retake', 'serve', '--port', str(port())], stdout=log, stderr=log,
                     stdin=subprocess.DEVNULL, start_new_session=True, env=env)
    for _ in range(40):
        if running():
            break
        time.sleep(0.25)
    else:
        raise store.RetakeError(f'The server did not start. Log: {os.path.join(tunnel.LOGDIR, "server.log")}')
    if share:
        tunnel.start(port())


def links(p: dict) -> dict:
    st = tunnel.status()
    return {'local': f'http://localhost:{port()}/p/{p["token"]}/',
            'outside': f'{st["url"]}/p/{p["token"]}/' if st['on'] else None}


def fmt_t(t):
    if t is None:
        return ''
    m = int(t // 60)
    return f'{m:02d}:{t - m * 60:05.2f}'


def print_notes(p: dict, videos: list, status: str, as_json: bool):
    out, shown = [], 0
    for v in videos:
        data = store.read_notes(p, v['id'])
        ns = [n for n in data['notes'] if status == 'all' or n['status'] == status or
              (status == 'todo' and n['status'] in ('open', 'still_there'))]
        if not ns:
            continue
        shown += len(ns)
        if as_json:
            for n in ns:
                n = dict(n, video=v['id'], image_path=os.path.join(p['folder'], n['image']) if n.get('image') else None)
                out.append(n)
            continue
        print(f'\n{p["title"]} · {v["title"]}  [{v["id"]}]  latest: v{v["latest"]}')
        for n in ns:
            when = fmt_t(n['t']) + (f' → {fmt_t(n["t2"])}' if n.get('t2') is not None else '')
            fr = f'frame {n.get("frame")}' + (f'–{n.get("frame2")}' if n.get('frame2') is not None else '')
            extra = []
            if n.get('pin'):
                extra.append(f'point {round(n["pin"][0] * 100)}% from left, {round(n["pin"][1] * 100)}% from top')
            if n.get('drawing'):
                extra.append(f'{len(n["drawing"])} drawing(s)')
            print(f'  #{n["id"]} [{when} · {fr} · on v{n["version"]}] {n["status"]}' +
                  (f' (fixed in v{n["fixed_in"]})' if n.get('fixed_in') else '') + f' · {n.get("author", "")}')
            print(f'     {n["text"]}')
            if extra:
                print(f'     ({"; ".join(extra)})')
            if n.get('image'):
                print(f'     image: {os.path.join(p["folder"], n["image"])}')
            for r in n.get('replies', []):
                if r.get('text'):
                    print(f'     ↳ {r["author"]}: {r["text"]}')
    if as_json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    elif not shown:
        print(f'No {status} notes.' if status != 'todo' else 'Nothing to do: no open notes.')


def service(action: str):
    if sys.platform != 'darwin':
        raise store.RetakeError('`retake service` uses launchd, so it is macOS only. On Linux, run `retake serve --share` '
                                'from a systemd user service or similar.')
    path = os.path.expanduser(f'~/Library/LaunchAgents/{LABEL}.plist')
    if action == 'install':
        pkg_parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        os.makedirs(tunnel.LOGDIR, exist_ok=True)
        plist = {'Label': LABEL, 'RunAtLoad': True, 'KeepAlive': True,
                 'ProgramArguments': [sys.executable, '-m', 'retake', 'serve', '--port', str(port()), '--share'],
                 'EnvironmentVariables': {'PYTHONPATH': pkg_parent,
                                          'PATH': '/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin'},
                 'StandardOutPath': os.path.join(tunnel.LOGDIR, 'server.log'),
                 'StandardErrorPath': os.path.join(tunnel.LOGDIR, 'server.log')}
        subprocess.run(['launchctl', 'bootout', f'gui/{os.getuid()}', path], capture_output=True)
        if running():
            stop_server()     # the tunnel keeps running, so client links keep working
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as fh:
            plistlib.dump(plist, fh)
        subprocess.run(['launchctl', 'bootstrap', f'gui/{os.getuid()}', path], check=False)
        print('Retake now starts when you log in, with the outside link on.')
    elif action == 'uninstall':
        subprocess.run(['launchctl', 'bootout', f'gui/{os.getuid()}', path], capture_output=True)
        if os.path.exists(path):
            os.remove(path)
        print('Retake no longer starts by itself.')
    else:
        print('installed' if os.path.exists(path) else 'not installed')


def stop_server():
    st = store.jload(tunnel.STATE, {})
    if tunnel.alive(st.get('server_pid')):
        tunnel.with_kill(st['server_pid'])
        for _ in range(40):
            if not running():
                break
            time.sleep(0.25)


def stop_all():
    tunnel.stop()
    stop_server()


def main(argv=None):
    ap = argparse.ArgumentParser(prog='retake', description='Frame-accurate video review between people and AI agents.',
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument('--version', action='version', version=f'retake {__version__}')
    sub = ap.add_subparsers(dest='cmd')
    s = sub.add_parser('serve'); s.add_argument('--port', type=int); s.add_argument('--share', action='store_true')
    s = sub.add_parser('start'); s.add_argument('--share', action='store_true')
    sub.add_parser('stop'); s = sub.add_parser('open'); s.add_argument('--print-url', action='store_true', help=argparse.SUPPRESS)
    sub.add_parser('share'); sub.add_parser('unshare'); sub.add_parser('mcp')
    s = sub.add_parser('new'); s.add_argument('title'); s.add_argument('folder')
    sub.add_parser('projects')
    s = sub.add_parser('link'); s.add_argument('project')
    s = sub.add_parser('newlink', help='make a new secret link for a project (the old one stops working)'); s.add_argument('project')
    s = sub.add_parser('videos'); s.add_argument('project')
    s = sub.add_parser('notes'); s.add_argument('project'); s.add_argument('--video'); s.add_argument('--status', default='todo')
    s.add_argument('--json', action='store_true')
    s = sub.add_parser('reply'); s.add_argument('project'); s.add_argument('video'); s.add_argument('note', type=int)
    s.add_argument('text'); s.add_argument('--fixed', action='store_true'); s.add_argument('--version', type=int)
    s.add_argument('--as', dest='author', default='Agent')
    s = sub.add_parser('status'); s.add_argument('project'); s.add_argument('video'); s.add_argument('note', type=int)
    s.add_argument('status', choices=store.STATUSES)
    s = sub.add_parser('publish'); s.add_argument('file'); s.add_argument('--project', required=True)
    s.add_argument('--video'); s.add_argument('--move', action='store_true')
    s = sub.add_parser('service'); s.add_argument('action', choices=['install', 'uninstall', 'status'])
    a = ap.parse_args(argv)

    try:
        if a.cmd is None:
            ap.print_help()
        elif a.cmd == 'serve':
            from . import server
            server.serve(a.port or port(), share=a.share)
        elif a.cmd == 'mcp':
            from . import mcp
            mcp.run()
        elif a.cmd == 'start':
            start_background(a.share)
            print(f'Retake is running: http://localhost:{port()}/  (first time in a browser: retake open)')
            if a.share:
                print(f'Outside link: {tunnel.status()["url"]}')
        elif a.cmd == 'open':
            start_background(False)
            url = f'http://localhost:{port()}/?key={store.owner_key()}'
            if a.print_url:  # used by the Mac app, which shows the dashboard in its own window
                print(url)
            elif not webbrowser.open(url):
                print(f'Open this address in your browser (it is private, do not share it):\n  {url}')
            else:
                print('Opened Retake in your browser. That browser can now see your projects.')
        elif a.cmd == 'stop':
            stop_all()
            print('Stopped. No one outside can open the links now.')
        elif a.cmd == 'share':
            start_background(False)
            st = tunnel.start(port())
            print(f'Outside link is on: {st["url"]}')
            for p in store.load_projects().values():
                if p.get('active', True):
                    print(f'  {p["title"]}: {links(p)["outside"]}')
            if not st.get('fixed'):
                print('Note: this address changes when the tunnel restarts (for example after a reboot).')
        elif a.cmd == 'unshare':
            tunnel.stop()
            print('Outside link is off.')
        elif a.cmd == 'new':
            p = store.create_project(a.title, a.folder)
            l = links(p)
            print(f'Project "{p["title"]}" ({p["id"]}) ready.\n  On this computer: {l["local"]}')
            print(f'  For the client:   {l["outside"] or "turn on the outside link first: retake share"}')
        elif a.cmd == 'projects':
            for p in store.load_projects().values():
                vids = store.scan(p, with_probe=False)
                todo = sum(store.summary(p, v['id'])['pending'] for v in vids)
                print(f'{p["id"]:<24} {p["title"]}  · {len(vids)} videos · {todo} to do · {p["folder"]}')
        elif a.cmd == 'link':
            p = store.get_project(a.project)
            l = links(p)
            print(l['outside'] or f'{l["local"]}   (outside link is off: retake share)')
        elif a.cmd == 'newlink':
            p = store.new_token(store.get_project(a.project)['id'])
            print(f'New link: {links(p)["outside"] or links(p)["local"]}  (the old one no longer opens)')
        elif a.cmd == 'videos':
            p = store.get_project(a.project)
            for v in store.scan(p):
                s = store.summary(p, v['id'])
                vers = ', '.join(f'v{x["v"]} {x["file"]} ({x["fps"]} fps, {x["duration"]} s)' for x in v['versions'])
                print(f'{v["id"]:<28} {s["pending"]} to do, {s["fixed"]} fixed · {vers}')
        elif a.cmd == 'notes':
            p = store.get_project(a.project)
            vids = [store.get_video(p, a.video, with_probe=False)] if a.video else store.scan(p, with_probe=False)
            print_notes(p, vids, a.status, a.json)
        elif a.cmd == 'reply':
            p = store.get_project(a.project)
            n = store.reply_note(p, a.video, a.note, text=a.text, author=a.author, fixed=a.fixed, fixed_in=a.version)
            print(f'Note #{n["id"]}: {n["status"]}' + (f' (fixed in v{n["fixed_in"]})' if n.get('fixed_in') else ''))
        elif a.cmd == 'status':
            n = store.set_status(store.get_project(a.project), a.video, a.note, a.status)
            print(f'Note #{n["id"]}: {n["status"]}')
        elif a.cmd == 'publish':
            p = store.get_project(a.project)
            r = store.publish(p, a.file, a.video, a.move)
            print(f'Published {r["file"]} as version {r["version"]} of "{r["video"]}". It is already in the client link.')
        elif a.cmd == 'service':
            service(a.action)
    except store.RetakeError as e:
        print(f'retake: {e}', file=sys.stderr)
        return 1
    return 0
