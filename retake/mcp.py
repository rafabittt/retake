"""Retake MCP server (stdio, JSON-RPC 2.0, one message per line). No dependencies.

Add to Claude Code:   claude mcp add retake -- python3 -m retake mcp
(or with the wrapper:  claude mcp add retake -- /path/to/retake/bin/retake mcp)
"""
from __future__ import annotations

import base64
import json
import os
import shlex
import shutil
import sys
import traceback

from . import __version__, store, tunnel

PROTOCOL = '2025-06-18'

INSTRUCTIONS = (
    'Retake is a video review app on this computer. You control it fully with these tools: never click its window. '
    'To send videos to someone for review: create_project with a folder (and optionally files to copy in), or use an '
    'existing project, then get_link and send that link; the outside link turns on by itself. new_link replaces a '
    'link that leaked (the old one stops working). '
    'Retake holds review notes that people (clients, teammates) left on video frames. Typical loop: '
    '1) list_notes to see what is open; 2) get_note to read one note with the picture of the frame '
    '(the drawing shows exactly what they mean; pin/drawing coordinates are 0..1 of the frame, frame numbers are exact); '
    '3) edit the video; 4) publish_version with the new file; 5) reply_note with what you changed and fixed=true. '
    'The person then approves or says it is still there. Never mark a note approved yourself.'
)

S = {'type': 'string'}
I = {'type': 'integer'}
TOOLS = [
    {'name': 'list_projects',
     'description': 'List review projects with their videos, how many notes are open, and their links '
                    '(client link is null while the outside link is off; get_link turns it on).',
     'inputSchema': {'type': 'object', 'properties': {}}},
    {'name': 'create_project',
     'description': 'Make a review project from a folder of videos and return the link to send for review. '
                    'Everything in the folder shows up in the link; reel_v2.mp4 becomes version 2 of "reel". '
                    'Give `files` (absolute paths) to copy videos into the folder first; the folder is created if '
                    'needed. If the folder already is a project, returns that project. share=false keeps the '
                    'outside link off (only the local link).',
     'inputSchema': {'type': 'object', 'required': ['title', 'folder'],
                     'properties': {'title': S, 'folder': {'type': 'string', 'description': 'absolute path'},
                                    'files': {'type': 'array', 'items': S, 'description': 'videos to copy in'},
                                    'move': {'type': 'boolean', 'description': 'move the files instead of copying'},
                                    'share': {'type': 'boolean'}}}},
    {'name': 'list_notes',
     'description': 'List notes of a project (optionally one video). status: todo (open + still_there, default), '
                    'open, fixed, approved, still_there or all. Each note has time, exact frame, the version it was '
                    'written on, text, author, pin/drawing and the path of the frame picture.',
     'inputSchema': {'type': 'object', 'required': ['project'],
                     'properties': {'project': S, 'video': S, 'status': S}}},
    {'name': 'get_note', 'description': 'One note with its replies and the picture of the frame (with the drawing).',
     'inputSchema': {'type': 'object', 'required': ['project', 'video', 'note'],
                     'properties': {'project': S, 'video': S, 'note': I}}},
    {'name': 'reply_note',
     'description': 'Answer a note. Set fixed=true when the new version fixes it (fixed_in defaults to the latest '
                    'version). Say plainly what you changed, so a non-technical person can check it.',
     'inputSchema': {'type': 'object', 'required': ['project', 'video', 'note', 'text'],
                     'properties': {'project': S, 'video': S, 'note': I, 'text': S, 'fixed': {'type': 'boolean'},
                                    'fixed_in': I, 'author': S}}},
    {'name': 'set_note_status', 'description': 'Change a note status to open or fixed (people approve, not agents).',
     'inputSchema': {'type': 'object', 'required': ['project', 'video', 'note', 'status'],
                     'properties': {'project': S, 'video': S, 'note': I, 'status': {'type': 'string', 'enum': ['open', 'fixed']}}}},
    {'name': 'publish_version',
     'description': 'Add a rendered file to the project as the next version of a video (or a new video). '
                    'It shows up in the client link right away, with the previous version to compare.',
     'inputSchema': {'type': 'object', 'required': ['project', 'file'],
                     'properties': {'project': S, 'file': {'type': 'string', 'description': 'absolute path'},
                                    'video': S, 'move': {'type': 'boolean'}}}},
    {'name': 'get_link',
     'description': 'The link to send to the reviewer for a project. Starts Retake and turns on the outside link '
                    'if needed (can take up to a minute). share=false only returns the local link.',
     'inputSchema': {'type': 'object', 'required': ['project'], 'properties': {'project': S, 'share': {'type': 'boolean'}}}},
    {'name': 'new_link',
     'description': 'Replace a project\'s secret link with a new one. The old link stops working at once, so only '
                    'do this when the person asks or the link leaked.',
     'inputSchema': {'type': 'object', 'required': ['project'], 'properties': {'project': S}}},
    {'name': 'sharing_status', 'description': 'Is Retake running here, and is the outside link on (with its address)?',
     'inputSchema': {'type': 'object', 'properties': {}}},
]


def _links(p: dict, share: bool) -> dict:
    """Local and client links of a project. share=True starts the server and the outside link when they are off."""
    from . import cli
    if share:
        cli.start_background(share=True)
    l = cli.links(p)
    out = {'project': p['id'], 'title': p['title'], 'folder': p['folder'], 'local_link': l['local'],
           'client_link': l['outside']}
    if not l['outside']:
        out['note'] = 'Outside link is off: this link only opens on this computer.'
    elif not tunnel.status().get('fixed'):
        out['note'] = 'Send client_link. Its address changes if the outside link restarts (for example after a reboot).'
    return out


def _copy_in(folder: str, files: list, move: bool) -> list:
    folder = os.path.realpath(os.path.expanduser(folder))
    srcs = []
    for f in files:
        src = os.path.realpath(os.path.expanduser(str(f)))
        if not os.path.isfile(src) or not src.lower().endswith(store.VIDEO_EXT):
            raise store.RetakeError(f'Not a video file: {src}')
        dest = os.path.join(folder, os.path.basename(src))
        if os.path.exists(dest) and not os.path.samefile(src, dest):
            raise store.RetakeError(f'Already exists: {dest}')
        srcs.append((src, dest))
    os.makedirs(folder, exist_ok=True)
    done = []
    for src, dest in srcs:
        if src != dest:
            (shutil.move if move else shutil.copy2)(src, dest)
        done.append(os.path.basename(dest))
    return done


def command() -> str:
    """How an agent starts this Retake's MCP server (shown in the dashboard and the Mac app)."""
    pkg_parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if pkg_parent.endswith('.app/Contents/Resources/engine'):
        return shlex.quote(os.path.join(os.path.dirname(pkg_parent), 'bin', 'retake')) + ' mcp'
    wrapper = os.path.join(pkg_parent, 'bin', 'retake')
    if os.path.isfile(wrapper):
        return f'{shlex.quote(wrapper)} mcp'
    return 'retake mcp' if shutil.which('retake') else 'python3 -m retake mcp'


def _note_out(p, vid, n):
    n = dict(n, video=vid)
    if n.get('image'):
        n['image_path'] = os.path.join(p['folder'], n['image'])
    return n


def call(name: str, a: dict):
    if name == 'list_projects':
        out = []
        for p in store.load_projects().values():
            if not p.get('active', True):
                continue
            vids = []
            for v in store.scan(p):
                vids.append({'id': v['id'], 'title': v['title'], 'latest': v['latest'], 'notes': store.summary(p, v['id']),
                             'versions': [{'v': x['v'], 'file': os.path.join(p['folder'], x['file']), 'fps': x.get('fps'),
                                           'duration': x.get('duration'), 'size': [x.get('width'), x.get('height')]}
                                          for x in v['versions']]})
            l = _links(p, share=False)
            out.append({'id': p['id'], 'title': p['title'], 'folder': p['folder'], 'local_link': l['local_link'],
                        'client_link': l['client_link'], 'videos': vids})
        return [{'type': 'text', 'text': json.dumps(out, ensure_ascii=False, indent=1) if out else
                 'No projects yet. Use create_project with a folder of videos.'}]
    if name == 'create_project':
        folder = os.path.realpath(os.path.expanduser(str(a.get('folder') or '')))
        if not os.path.isabs(str(a.get('folder') or '')) and not str(a.get('folder') or '').startswith('~'):
            raise store.RetakeError('folder must be an absolute path.')
        added = _copy_in(folder, a['files'], bool(a.get('move'))) if a.get('files') else []
        p = next((x for x in store.load_projects().values() if x['folder'] == folder), None)
        existed = bool(p)
        if p and not p.get('active', True):
            p = store.update_project(p['id'], active=True)
        if not p:
            p = store.create_project(str(a.get('title') or '').strip() or os.path.basename(folder), folder)
        info = _links(p, share=a.get('share', True) is not False)
        info['videos'] = [v['id'] for v in store.scan(p, with_probe=False)]
        if added:
            info['copied'] = added
        if existed:
            info['already_existed'] = True
        return [{'type': 'text', 'text': json.dumps(info, ensure_ascii=False, indent=1)}]
    if name == 'sharing_status':
        from . import cli
        st = tunnel.status()
        return [{'type': 'text', 'text': json.dumps({'running': cli.running(), 'port': cli.port(), 'outside_link_on': st['on'],
                                                     'address': st.get('url'), 'fixed_address': bool(st.get('fixed'))})}]
    p = store.get_project(str(a.get('project', '')))
    if name == 'list_notes':
        status = a.get('status') or 'todo'
        vids = [store.get_video(p, a['video'], with_probe=False)] if a.get('video') else store.scan(p, with_probe=False)
        out = []
        for v in vids:
            for n in store.read_notes(p, v['id'])['notes']:
                if status == 'all' or n['status'] == status or (status == 'todo' and n['status'] in ('open', 'still_there')):
                    out.append(_note_out(p, v['id'], n))
        return [{'type': 'text', 'text': json.dumps(out, ensure_ascii=False, indent=1) if out else f'No {status} notes.'}]
    if name == 'get_note':
        v = store.get_video(p, a['video'], with_probe=False)
        n = next((x for x in store.read_notes(p, v['id'])['notes'] if x['id'] == int(a['note'])), None)
        if not n:
            raise store.RetakeError(f'No note {a["note"]}.')
        ver = next((x for x in v['versions'] if x['v'] == n['version']), None)
        info = _note_out(p, v['id'], n)
        if ver:
            info['video_file'] = os.path.join(p['folder'], ver['file'])
        content = [{'type': 'text', 'text': json.dumps(info, ensure_ascii=False, indent=1)}]
        img = info.get('image_path')
        if img and os.path.isfile(img):
            with open(img, 'rb') as fh:
                content.append({'type': 'image', 'mimeType': 'image/jpeg', 'data': base64.b64encode(fh.read()).decode()})
        return content
    if name == 'reply_note':
        n = store.reply_note(p, a['video'], int(a['note']), text=a.get('text', ''), author=a.get('author') or 'Claude',
                             fixed=bool(a.get('fixed')), fixed_in=a.get('fixed_in'))
        return [{'type': 'text', 'text': f'Note #{n["id"]} is now {n["status"]}' +
                 (f' (fixed in v{n["fixed_in"]})' if n.get('fixed_in') else '') + '.'}]
    if name == 'set_note_status':
        if a.get('status') not in ('open', 'fixed'):
            raise store.RetakeError('Agents can set open or fixed. Approval is for people.')
        n = store.set_status(p, a['video'], int(a['note']), a['status'])
        return [{'type': 'text', 'text': f'Note #{n["id"]} is now {n["status"]}.'}]
    if name == 'publish_version':
        r = store.publish(p, a['file'], a.get('video'), bool(a.get('move')))
        return [{'type': 'text', 'text': f'Published {r["file"]} as version {r["version"]} of "{r["video"]}".'}]
    if name == 'get_link':
        return [{'type': 'text', 'text': json.dumps(_links(p, share=a.get('share', True) is not False), ensure_ascii=False, indent=1)}]
    if name == 'new_link':
        p = store.new_token(p['id'])
        info = _links(p, share=False)
        info['note'] = 'New link made. The old link no longer opens.' + (
            '' if info['client_link'] else ' The outside link is off: get_link turns it on.')
        return [{'type': 'text', 'text': json.dumps(info, ensure_ascii=False, indent=1)}]
    raise store.RetakeError(f'Unknown tool {name}.')


def handle(msg: dict):
    mid, method, params = msg.get('id'), msg.get('method'), msg.get('params') or {}
    if method == 'initialize':
        return {'protocolVersion': params.get('protocolVersion') or PROTOCOL,
                'capabilities': {'tools': {'listChanged': False}},
                'serverInfo': {'name': 'retake', 'version': __version__}, 'instructions': INSTRUCTIONS}
    if method == 'ping':
        return {}
    if method == 'tools/list':
        return {'tools': TOOLS}
    if method == 'tools/call':
        try:
            return {'content': call(params.get('name'), params.get('arguments') or {}), 'isError': False}
        except store.RetakeError as e:
            return {'content': [{'type': 'text', 'text': str(e)}], 'isError': True}
        except (KeyError, ValueError, TypeError) as e:
            return {'content': [{'type': 'text', 'text': f'Bad arguments: {e}'}], 'isError': True}
    if mid is None:
        return None   # notification
    raise LookupError(method)


def run():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        mid = msg.get('id')
        try:
            res = handle(msg)
            if mid is None:
                continue
            out = {'jsonrpc': '2.0', 'id': mid, 'result': res}
        except LookupError as e:
            out = {'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32601, 'message': f'Method not found: {e}'}}
        except Exception as e:   # never crash the agent's session
            traceback.print_exc(file=sys.stderr)
            out = {'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32603, 'message': str(e)}}
        sys.stdout.write(json.dumps(out, ensure_ascii=False) + '\n')
        sys.stdout.flush()
