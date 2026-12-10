"""Run: python3 -m unittest discover -s tests   (needs ffmpeg for the video fixtures)"""
import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

TMP = tempfile.mkdtemp(prefix='retake-test-')
os.environ['RETAKE_HOME'] = os.path.join(TMP, 'home')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from retake import mcp, store  # noqa: E402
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

    def test_only_author_deletes(self):
        n = store.add_note(self.p, 'intro', text='x', author='Ana', t=0.5)
        with self.assertRaises(store.RetakeError):
            store.delete_note(self.p, 'intro', n['id'], author='Bob')
        store.delete_note(self.p, 'intro', n['id'], author='Ana')
        self.assertFalse(any(x['id'] == n['id'] for x in store.read_notes(self.p, 'intro')['notes']))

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

    def test_guest_cannot_see_owner_pages(self):
        st, _ = self.req('GET', '/api/projects', headers={'Cf-Connecting-Ip': '1.2.3.4'})
        self.assertEqual(st, 404)
        st, _ = self.req('GET', '/api/projects', headers={'Host': 'evil.example'})
        self.assertEqual(st, 403)

    def test_guest_delete_rules(self):
        base = f'/p/{self.p["token"]}'
        tunnel = {'Cf-Connecting-Ip': '1.2.3.4'}
        st, body = self.req('POST', base + '/api/notes/intro', {'text': 'hi', 'author': 'Ana', 't': 1}, tunnel)
        nid = json.loads(body)['note']['id']
        st, _ = self.req('POST', f'{base}/api/notes/intro/{nid}', {'action': 'delete', 'author': 'Bob'}, tunnel)
        self.assertEqual(st, 400)
        st, _ = self.req('POST', f'{base}/api/notes/intro/{nid}', {'action': 'delete', 'author': 'Ana'}, tunnel)
        self.assertEqual(st, 200)

    def test_cross_origin_post_refused(self):
        base = f'/p/{self.p["token"]}'
        st, _ = self.req('POST', base + '/api/notes/intro', {'text': 'hi', 'author': 'Ana'}, {'Origin': 'https://evil.example'})
        self.assertEqual(st, 403)

    # ---------------------------------------------------------------- mcp
    def test_mcp(self):
        r = mcp.handle({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/list'})
        self.assertIn('reply_note', [t['name'] for t in r['tools']])
        n = store.add_note(self.p, 'reel', text='mcp', author='Ana', t=0.2)
        r = mcp.handle({'id': 2, 'method': 'tools/call', 'params': {'name': 'get_note', 'arguments': {'project': self.p['id'], 'video': 'reel', 'note': n['id']}}})
        self.assertFalse(r['isError'])
        r = mcp.handle({'id': 3, 'method': 'tools/call', 'params': {'name': 'set_note_status', 'arguments': {'project': self.p['id'], 'video': 'reel', 'note': n['id'], 'status': 'approved'}}})
        self.assertTrue(r['isError'])


if __name__ == '__main__':
    unittest.main()
