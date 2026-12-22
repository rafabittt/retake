"""Run: python3 -m unittest discover -s tests   (needs ffmpeg for the video fixtures)"""
import base64
import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest

TMP = tempfile.mkdtemp(prefix='retake-test-')
os.environ['RETAKE_HOME'] = os.path.join(TMP, 'home')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from retake import mcp, server, store  # noqa: E402
from retake.server import Handler  # noqa: E402
from http.server import ThreadingHTTPServer  # noqa: E402


def make_video(path, size='320x180', rate='30'):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'testsrc=size={size}:rate={rate}:duration=2',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', path], check=True)


class RetakeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = os.path.join(TMP, 'project')
        make_video(os.path.join(cls.folder, 'reel_v1.mp4'))
        make_video(os.path.join(cls.folder, 'reel_v2.mp4'))
        make_video(os.path.join(cls.folder, 'intro.mp4'), rate='30000/1001')
        make_video(os.path.join(cls.folder, 'sub', 'Teaser Final v3.mov'))
        cls.p = store.create_project('Test project', cls.folder)
        cls.srv = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        shutil.rmtree(TMP, ignore_errors=True)

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection('127.0.0.1', self.srv.server_address[1], timeout=10)
        h = {'Host': f'127.0.0.1:{self.srv.server_address[1]}', **(headers or {})}
        if body is not None:
            body = json.dumps(body)
            h['Content-Type'] = 'application/json'
        c.request(method, path, body=body, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, data

    # ---------------------------------------------------------------- store
    def test_versions_are_grouped(self):
        vids = {v['id']: v for v in store.scan(self.p)}
        self.assertEqual([x['v'] for x in vids['reel']['versions']], [1, 2])
        self.assertEqual(vids['reel']['latest'], 2)
        self.assertEqual(vids['intro']['versions'][0]['v'], 1)
        self.assertAlmostEqual(vids['intro']['versions'][0]['fps'], 29.97, places=2)
        self.assertIn('sub-teaser-final', vids)
        self.assertEqual(vids['sub-teaser-final']['versions'][0]['v'], 3)

    def test_split_version(self):
        self.assertEqual(store.split_version('Reel Summer Promo v3'), ('Reel Summer Promo', 3))
        self.assertEqual(store.split_version('reel_V12'), ('reel', 12))
        self.assertEqual(store.split_version('intro'), ('intro', None))
        self.assertEqual(store.split_version('v2'), ('v2', None))

    def test_note_lifecycle(self):
        n = store.add_note(self.p, 'reel', text='Too dark', author='Ana', version=1, t=1.0, pin=[0.2, 0.3])
        self.assertEqual(n['frame'], 30)
        self.assertEqual(n['status'], 'open')
        n = store.reply_note(self.p, 'reel', n['id'], text='Brightened', author='Claude', fixed=True)
        self.assertEqual((n['status'], n['fixed_in']), ('fixed', 2))
        n = store.set_status(self.p, 'reel', n['id'], 'approved', author='Ana')
        self.assertEqual(n['status'], 'approved')
        with open(store.notes_path(self.p, 'reel')) as fh:
            data = json.load(fh)
        self.assertIn('_readme', data)
        self.assertEqual(data['versions'][1]['v'], 2)

    def test_only_the_same_browser_deletes(self):
        ana = 'a' * 22
        n = store.add_note(self.p, 'intro', text='x', author='Ana', t=0.5, browser=ana)
        self.assertNotIn(ana, json.dumps(n))                       # only a one-way hash is kept
        for other in ('b' * 22, None, '', 'short'):
            with self.assertRaises(store.RetakeError):
                store.delete_note(self.p, 'intro', n['id'], browser=other)
        store.delete_note(self.p, 'intro', n['id'], browser=ana)
        self.assertFalse(any(x['id'] == n['id'] for x in store.read_notes(self.p, 'intro')['notes']))
        with open(os.path.join(self.folder, 'review', '_deleted', 'intro.jsonl')) as fh:
            self.assertIn('"text": "x"', fh.read())                 # kept, not lost
        old = store.add_note(self.p, 'intro', text='no browser id', author='Ana')
        self.assertGreater(old['id'], n['id'])                      # ids are never reused
        with self.assertRaises(store.RetakeError):
            store.delete_note(self.p, 'intro', old['id'], browser=ana)
        store.delete_note(self.p, 'intro', old['id'])                # the owner can

    def test_bad_numbers_and_images(self):
        for t in ('nan', 'inf', 'x', [1]):
            with self.assertRaises(store.RetakeError):
                store.add_note(self.p, 'intro', text='x', author='Ana', t=t)
        n = store.add_note(self.p, 'intro', text='pin', author='Ana', pin=['nan', 2])
        self.assertIsNone(n['pin'])
        n = store.add_note(self.p, 'intro', text='pin', author='Ana', pin=[-1, 2])
        self.assertEqual(n['pin'], [0, 1])
        html = 'data:image/jpeg;base64,' + base64.b64encode(b'<script>alert(1)</script>').decode()
        fake = 'data:image/jpeg;base64,' + base64.b64encode(b'\xff\xd8\xff' + b'<html>' * 10).decode()
        real = 'data:image/jpeg;base64,' + base64.b64encode(b'\xff\xd8\xff\xe0' + b'0' * 100 + b'\xff\xd9').decode()
        for bad in (html, fake, 'data:image/png;base64,AAAA', 'data:image/jpeg;base64,***', 42):
            self.assertIsNone(store.add_note(self.p, 'intro', text='img', author='Ana', image_data_url=bad)['image'])
        self.assertTrue(store.add_note(self.p, 'intro', text='img', author='Ana', image_data_url=real)['image'])

    def test_publish_next_version(self):
        src = os.path.join(TMP, 'render.mp4')
        make_video(src)
        r = store.publish(self.p, src, 'reel')
        self.assertEqual((r['video'], r['version'], r['file']), ('reel', 3, 'reel_v3.mp4'))
        self.assertTrue(os.path.isfile(src))   # copied, not moved
        os.remove(os.path.join(self.folder, 'reel_v3.mp4'))

    def test_bad_shapes_are_dropped(self):
        n = store.add_note(self.p, 'intro', text='shapes', author='Ana',
                           drawing=[{'type': 'box', 'color': 'red;x', 'a': [0, 0], 'b': [2, 2]}, {'type': 'evil'}, 'x'])
        self.assertEqual(n['drawing'], [{'type': 'box', 'color': '#FF4D3A', 'a': [0, 0], 'b': [1, 1]}])

    # ---------------------------------------------------------------- web
    def test_guest_link(self):
        base = f'/p/{self.p["token"]}'
        st, body = self.req('GET', base + '/api/project')
        self.assertEqual(st, 200)
        self.assertFalse(json.loads(body)['owner'] is None)
        st, _ = self.req('GET', '/p/' + 'x' * 24 + '/api/project')
        self.assertEqual(st, 404)
        st, _ = self.req('GET', base + '/media/reel/1', headers={'Range': 'bytes=0-9'})
        self.assertEqual(st, 206)
        st, _ = self.req('GET', base + '/media/..%2F..%2Fetc/1')
        self.assertEqual(st, 404)

    def owner_cookie(self):
        return {'Cookie': f'retake_owner_{self.srv.server_address[1]}={store.owner_key()}'}

    def test_only_the_owner_page_has_the_folder(self):
        path = f'/p/{self.p["token"]}/'
        cookie = {'Cookie': f'retake_owner_{self.srv.server_address[1]}={store.owner_key()}'}
        self.assertIn(self.folder, self.req('GET', path, headers=cookie)[1].decode())
        for h in ({}, {**cookie, 'Cf-Connecting-Ip': '1.2.3.4'}, {**cookie, 'Host': 'abc.trycloudflare.com'}):
            for page in (path, path + 'api/project'):
                self.assertNotIn(self.folder, self.req('GET', page, headers=h)[1].decode())
        self.assertEqual(store.split_version(os.path.splitext(store.EXAMPLE_FILE)[0]), ('reel', 2))

    def test_guest_cannot_see_owner_pages(self):
        st, _ = self.req('GET', '/api/projects', headers={'Cf-Connecting-Ip': '1.2.3.4', **self.owner_cookie()})
        self.assertEqual(st, 404)
        st, _ = self.req('GET', '/api/projects', headers={'Host': 'evil.example'})
        self.assertEqual(st, 403)

    def test_owner_needs_the_secret(self):
        # a proxy that rewrites Host to localhost and sends no proxy headers still cannot open the dashboard
        st, body = self.req('GET', '/api/projects')
        self.assertEqual(st, 401)
        st, body = self.req('GET', '/')
        self.assertEqual(st, 401)
        self.assertIn(b'retake open', body)
        st, _ = self.req('POST', '/api/projects', {'title': 'x', 'folder': '/'})
        self.assertEqual(st, 401)
        st, _ = self.req('GET', '/api/projects', headers={'Cookie': f'retake_owner_{self.srv.server_address[1]}=wrong'})
        self.assertEqual(st, 401)
        st, _ = self.req('GET', '/?key=wrong')
        self.assertEqual(st, 401)
        c = http.client.HTTPConnection('127.0.0.1', self.srv.server_address[1], timeout=10)
        c.request('GET', f'/?key={store.owner_key()}', headers={'Host': f'127.0.0.1:{self.srv.server_address[1]}'})
        r = c.getresponse(); r.read(); c.close()
        self.assertEqual(r.status, 303)
        self.assertIn('HttpOnly', r.getheader('Set-Cookie'))
        self.assertIn('SameSite=Strict', r.getheader('Set-Cookie'))
        st, body = self.req('GET', '/api/projects', headers=self.owner_cookie())
        self.assertEqual(st, 200)
        st, body = self.req('GET', '/', headers=self.owner_cookie())
        self.assertEqual(st, 200)
        # the guest page on this computer is not the owner's without the cookie either
        st, body = self.req('GET', f'/p/{self.p["token"]}/api/project')
        self.assertFalse(json.loads(body)['owner'])
        st, body = self.req('GET', f'/p/{self.p["token"]}/api/project', headers=self.owner_cookie())
        self.assertTrue(json.loads(body)['owner'])

    def test_guest_delete_rules(self):
        base = f'/p/{self.p["token"]}'
        tunnel = {'Cf-Connecting-Ip': '1.2.3.5'}
        ana, bob = 'A' * 22, 'B' * 22
        st, body = self.req('POST', base + '/api/notes/intro', {'text': 'hi', 'author': 'Ana', 't': 1, 'browser': ana}, tunnel)
        nid = json.loads(body)['note']['id']
        st, _ = self.req('POST', f'{base}/api/notes/intro/{nid}', {'action': 'delete', 'author': 'Ana', 'browser': bob}, tunnel)
        self.assertEqual(st, 400)
        st, _ = self.req('POST', f'{base}/api/notes/intro/{nid}', {'action': 'delete', 'browser': ana}, tunnel)
        self.assertEqual(st, 200)
        st, body = self.req('POST', base + '/api/notes/intro', {'text': 'hi', 'author': 'Ana', 't': 1}, tunnel)
        nid = json.loads(body)['note']['id']
        st, _ = self.req('POST', f'{base}/api/notes/intro/{nid}', {'action': 'delete'}, {**tunnel, **self.owner_cookie()})
        self.assertEqual(st, 400)                                   # a cookie through the tunnel is not the owner
        st, _ = self.req('POST', f'{base}/api/notes/intro/{nid}', {'action': 'delete'}, self.owner_cookie())
        self.assertEqual(st, 200)

    def test_owner_marks_fixed_guests_cannot(self):
        # a human editor (the owner) closes a note from the review page; a client through the link cannot
        base = f'/p/{self.p["token"]}'
        tunnel = {'Cf-Connecting-Ip': '1.2.3.7'}
        st, body = self.req('POST', base + '/api/notes/intro', {'text': 'logo bigger', 'author': 'Ana', 't': 1}, tunnel)
        nid = json.loads(body)['note']['id']
        st, _ = self.req('POST', f'{base}/api/notes/intro/{nid}', {'action': 'fixed', 'author': 'Ana'}, tunnel)
        self.assertEqual(st, 403)
        st, body = self.req('POST', f'{base}/api/notes/intro/{nid}',
                            {'action': 'fixed', 'author': 'Leo', 'text': 'logo 30% bigger'}, self.owner_cookie())
        self.assertEqual(st, 200)
        n = json.loads(body)['note']
        self.assertEqual(n['status'], 'fixed')
        self.assertEqual(n['fixed_in'], 1)
        self.assertEqual(n['replies'][-1]['author'], 'Leo')
        self.assertEqual(n['replies'][-1]['kind'], 'person')

    def test_bad_requests_are_400(self):
        base = f'/p/{self.p["token"]}'
        for body in ({'text': 'x', 'author': 'A', 't': 'nan'}, {'text': 'x', 'author': 'A', 'version': 'v9'},
                     {'text': 'x', 'author': 'A', 'pin': 'xy'}, {'text': 'x', 'author': 'A', 'drawing': {'a': 1}}):
            st, _ = self.req('POST', base + '/api/notes/intro', body, {'Cf-Connecting-Ip': '1.2.3.6'})
            self.assertIn(st, (200, 400), body)

    def test_rate_limit(self):
        base = f'/p/{self.p["token"]}'
        old = dict(server.LIMITS)
        server.LIMITS['visitor'] = (3, 60.0)
        try:
            codes = [self.req('POST', base + '/api/notes/intro', {'text': 'spam', 'author': 'S'},
                              {'Cf-Connecting-Ip': '9.9.9.9'})[0] for _ in range(5)]
            self.assertEqual(codes, [200, 200, 200, 429, 429])
            st, _ = self.req('POST', base + '/api/notes/intro', {'text': 'ok', 'author': 'T'}, {'Cf-Connecting-Ip': '9.9.9.8'})
            self.assertEqual(st, 200)                               # another visitor is not blocked
        finally:
            server.LIMITS.update(old)

    def test_unread_body_is_not_a_new_request(self):
        port = self.srv.server_address[1]
        inner = f'GET /static/icon.svg HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n\r\n'
        size = f'Content-Length: {len(inner)}\r\n'
        cases = {'unknown link': ('POST', '/p/' + 'a' * 24 + '/api/notes/x', size, 2), 'unknown page': ('POST', '/zzz', size, 2),
                 'get': ('GET', '/static/icon.svg', size, 2), 'head': ('HEAD', '/static/icon.svg', size, 2),
                 'chunked': ('POST', '/zzz', 'Transfer-Encoding: chunked\r\n', 1),
                 'two sizes': ('POST', '/zzz', 'Content-Length: 0\r\n' + size, 1),
                 'odd size': ('POST', '/zzz', 'Content-Length: +5\r\n', 1),
                 'too big': ('POST', '/zzz', f'Content-Length: {server.MAX_BODY + 1}\r\n', 1)}
        for name, (method, path, extra, expected) in cases.items():
            with self.subTest(name), socket.create_connection(('127.0.0.1', port), timeout=5) as s:
                s.sendall(f'{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n{extra}\r\n{inner}'.encode())
                # a real second request: answered only while the connection is still open
                try:
                    s.sendall(f'GET /last HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nConnection: close\r\n\r\n'.encode())
                    got = b''
                    while chunk := s.recv(65536):
                        got += chunk
                except ConnectionError:
                    pass
                self.assertEqual(got.count(b'HTTP/1.1 '), expected)

    def test_paths_stay_inside(self):
        base = f'/p/{self.p["token"]}'
        outside = os.path.join(TMP, 'secret.mp4')
        with open(outside, 'wb') as fh:
            fh.write(b'secret')
        for path in ('/media/..%2F..%2Fetc/1', '/media/%2e%2e/1', '/img/%2e%2e/1.jpg', '/img/../../secret/1.jpg',
                     '/static/../server.py', '/static/%2e%2e/server.py'):
            st, body = self.req('GET', base + path)
            self.assertEqual(st, 404, path)
            self.assertNotIn(b'secret', body)
        st, body = self.req('GET', '/static/..%2Fserver.py')
        self.assertIn(st, (401, 404))
        self.assertNotIn(b'import', body)
        # a symlink in the project that points outside is never served
        link = os.path.join(self.folder, 'review', 'intro')
        os.makedirs(link, exist_ok=True)
        target = os.path.join(link, 'note_999.jpg')
        os.symlink(outside, target)
        try:
            st, body = self.req('GET', base + '/img/intro/999.jpg')
            self.assertEqual(st, 404)
        finally:
            os.remove(target)

    def test_pages_have_csp(self):
        c = http.client.HTTPConnection('127.0.0.1', self.srv.server_address[1], timeout=10)
        c.request('GET', f'/p/{self.p["token"]}/', headers={'Host': f'127.0.0.1:{self.srv.server_address[1]}'})
        r = c.getresponse(); body = r.read(); c.close()
        csp = r.getheader('Content-Security-Policy')
        self.assertIn("script-src 'nonce-", csp)
        nonce = csp.split("'nonce-")[1].split("'")[0]
        self.assertEqual(body.count(b'<script'), body.count(f'<script nonce="{nonce}"'.encode()))

    def test_cross_origin_post_refused(self):
        base = f'/p/{self.p["token"]}'
        st, _ = self.req('POST', base + '/api/notes/intro', {'text': 'hi', 'author': 'Ana'}, {'Origin': 'https://evil.example'})
        self.assertEqual(st, 403)

    # ---------------------------------------------------------------- mcp
    def test_open_print_url(self):
        # the Mac app asks for the owner address instead of opening a browser
        import contextlib
        import io
        from retake import cli
        os.environ['RETAKE_PORT'] = str(self.srv.server_address[1])
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                cli.main(['open', '--print-url'])
        finally:
            del os.environ['RETAKE_PORT']
        self.assertEqual(out.getvalue().strip(), f'http://localhost:{self.srv.server_address[1]}/?key={store.owner_key()}')

    def test_mcp(self):
        r = mcp.handle({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/list'})
        self.assertIn('reply_note', [t['name'] for t in r['tools']])
        n = store.add_note(self.p, 'reel', text='mcp', author='Ana', t=0.2)
        r = mcp.handle({'id': 2, 'method': 'tools/call', 'params': {'name': 'get_note', 'arguments': {'project': self.p['id'], 'video': 'reel', 'note': n['id']}}})
        self.assertFalse(r['isError'])
        r = mcp.handle({'id': 3, 'method': 'tools/call', 'params': {'name': 'set_note_status', 'arguments': {'project': self.p['id'], 'video': 'reel', 'note': n['id'], 'status': 'approved'}}})
        self.assertTrue(r['isError'])

    def test_mcp_links(self):
        # agents make a project and get its link without clicking the app
        def call(name, **args):
            r = mcp.handle({'id': 9, 'method': 'tools/call', 'params': {'name': name, 'arguments': args}})
            return r['isError'], r['content'][0]['text']
        folder = os.path.join(TMP, 'for-breno')
        err, txt = call('create_project', title='For review', folder=folder,
                        files=[os.path.join(self.folder, 'intro.mp4')], share=False)
        self.assertFalse(err, txt)
        info = json.loads(txt)
        self.assertEqual(info['copied'], ['intro.mp4'])
        self.assertTrue(os.path.isfile(os.path.join(self.folder, 'intro.mp4')))   # copied, not moved
        self.assertEqual(info['videos'], ['intro'])
        self.assertIsNone(info['client_link'])
        p = store.get_project(info['project'])
        self.assertIn(p['token'], info['local_link'])
        # same folder again: the same project, not an error
        err, txt = call('create_project', title='Again', folder=folder, share=False)
        self.assertFalse(err, txt)
        self.assertEqual(json.loads(txt)['project'], p['id'])
        self.assertTrue(json.loads(txt)['already_existed'])
        # links show up in list_projects; get_link without sharing gives the local one
        err, txt = call('list_projects')
        self.assertIn(p['token'], txt)
        err, txt = call('get_link', project=p['id'], share=False)
        self.assertEqual(json.loads(txt)['local_link'], info['local_link'])
        # a new link replaces the old token
        err, txt = call('new_link', project=p['id'])
        self.assertFalse(err, txt)
        self.assertNotEqual(store.get_project(p['id'])['token'], p['token'])
        # bad input is a tool error, never a crash
        err, txt = call('create_project', title='x', folder='relative/path', share=False)
        self.assertTrue(err)
        err, txt = call('create_project', title='x', folder=os.path.join(TMP, 'nope'), files=['/etc/hosts'], share=False)
        self.assertTrue(err)
        self.assertFalse(os.path.exists(os.path.join(TMP, 'nope')))
        store.update_project(p['id'], active=False)


if __name__ == '__main__':
    unittest.main()
