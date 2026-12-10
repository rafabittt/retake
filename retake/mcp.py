"""Retake MCP server (stdio, JSON-RPC 2.0, one message per line). No dependencies.

Add to Claude Code:   claude mcp add retake -- python3 -m retake mcp
(or with the wrapper:  claude mcp add retake -- /path/to/retake/bin/retake mcp)
"""
from __future__ import annotations

import base64
import json
import os
import sys
import traceback

from . import __version__, store, tunnel

PROTOCOL = '2025-06-18'

INSTRUCTIONS = (
    'Retake holds review notes that people (clients, teammates) left on video frames. Typical loop: '
    '1) list_notes to see what is open; 2) get_note to read one note with the picture of the frame '
    '(the drawing shows exactly what they mean; pin/drawing coordinates are 0..1 of the frame, frame numbers are exact); '
    '3) edit the video; 4) publish_version with the new file; 5) reply_note with what you changed and fixed=true. '
    'The person then approves or says it is still there. Never mark a note approved yourself.'
)

S = {'type': 'string'}
I = {'type': 'integer'}
TOOLS = [
    {'name': 'list_projects', 'description': 'List review projects with their videos and how many notes are open.',
     'inputSchema': {'type': 'object', 'properties': {}}},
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
    {'name': 'get_link', 'description': 'The link to send to the client for a project (needs the outside link on).',
     'inputSchema': {'type': 'object', 'required': ['project'], 'properties': {'project': S}}},
]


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
            out.append({'id': p['id'], 'title': p['title'], 'folder': p['folder'], 'videos': vids})
        return [{'type': 'text', 'text': json.dumps(out, ensure_ascii=False, indent=1)}]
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
        st = tunnel.status()
        if not st['on']:
            return [{'type': 'text', 'text': 'The outside link is off. Ask the person to run `retake share` '
                                             '(or turn it on at http://localhost:8780/).'}]
        return [{'type': 'text', 'text': f'{st["url"]}/p/{p["token"]}/'}]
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
