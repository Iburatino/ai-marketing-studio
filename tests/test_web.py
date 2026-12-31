import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import studio
import studio_web

ROOT = Path(__file__).resolve().parent.parent


class ControlPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.work = Path(cls.tmp.name) / 'work'
        cls.work.mkdir()
        cls.patch = patch.object(studio_web, 'work_dir', lambda: cls.work)
        cls.patch.start()
        cls.server = studio_web.make_server(port=0)
        cls.base = f'http://127.0.0.1:{cls.server.server_address[1]}'
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.patch.stop()
        cls.tmp.cleanup()

    def call(self, route, body=None, headers=None, method=None):
        data = json.dumps(body).encode() if body is not None else None
        req = Request(self.base + route, data=data, method=method or ('POST' if data else 'GET'))
        req.add_header('Content-Type', 'application/json')
        for key, value in (headers or {}).items():
            req.add_header(key, value)
        try:
            with urlopen(req, timeout=5) as res:
                return res.status, json.loads(res.read().decode()), res.headers
        except HTTPError as err:
            return err.code, json.loads(err.read().decode()), err.headers

    def test_page_and_status(self):
        with urlopen(self.base + '/', timeout=5) as res:
            self.assertEqual(res.status, 200)
            self.assertIn('text/html', res.headers['Content-Type'])
            self.assertIn("connect-src 'self'", res.headers['Content-Security-Policy'])
            self.assertIn(b'AI Marketing Studio', res.read())
        status, payload, _ = self.call('/api/status')
        self.assertEqual(status, 200)
        self.assertEqual(payload['handoff_tools'], list(studio.HANDOFF_TOOLS))
        self.assertIn('mint-air', payload['profiles'])
        self.assertEqual([c['id'] for c in payload['review_checks']], [c for c, _ in studio.REVIEW_CHECKS])

    def test_rejects_non_local_host_and_foreign_origin(self):
        for headers in ({'Host': 'evil.example'}, {'Origin': 'https://evil.example'}, {'Sec-Fetch-Site': 'cross-site'}):
            with self.subTest(headers=headers):
                status, payload, _ = self.call('/api/status', headers=headers)
                self.assertEqual(status, 403)
                self.assertIn('Local browser', payload['error'])

    def test_file_access_is_confined(self):
        for path in ('../studio.py', 'profiles/mint-air.json', '/etc/hosts', 'examples/../studio.py', 'examples/nope.json'):
            with self.subTest(path=path):
                status, payload, _ = self.call('/api/file?path=' + path)
                self.assertIn(status, (400, 404))
                self.assertIn('error', payload)
        status, payload, _ = self.call('/api/file?path=examples/signature-demo.json')
        self.assertEqual(status, 200)
        self.assertEqual(payload['data']['kind'], 'video')
        self.assertEqual(payload['validation']['errors'], [])

    def test_files_lists_kinds_and_validity(self):
        status, payload, _ = self.call('/api/files')
        self.assertEqual(status, 200)
        by_path = {f['path']: f for f in payload['files']}
        self.assertEqual(by_path['examples/mint-air-market.json']['kind'], 'market-intelligence')
        self.assertTrue(by_path['examples/mint-air-launch-review.json']['valid'])
        self.assertFalse(by_path['examples/synthetic-meta-response.json']['valid'])

    def test_validate_routes_by_kind(self):
        market = studio.load(ROOT / 'examples/mint-air-market.json')
        status, payload, _ = self.call('/api/validate', {'data': market})
        self.assertEqual((status, payload['validator'], payload['errors']), (200, 'market', []))
        status, payload, _ = self.call('/api/validate', {'data': {'kind': 'ad-snapshot'}})
        self.assertEqual(payload['validator'], 'ads')
        self.assertTrue(payload['errors'])
        status, payload, _ = self.call('/api/validate', {'data': studio.campaign('g', 'a')})
        self.assertEqual((payload['validator'], payload['errors']), ('studio', []))

    def test_draft_save_handoff_review_flow(self):
        status, created, _ = self.call('/api/video', {'concept': 'c', 'duration': 30, 'format': '9:16', 'style': 'night-drive'})
        self.assertEqual(status, 200)
        self.assertEqual(created['validation']['errors'], [])
        status, saved, _ = self.call('/api/save', {'name': 'flow-video', 'data': created['data']})
        self.assertEqual((status, saved['path'], saved['overwritten']), (200, 'work/flow-video.json', False))
        self.assertTrue((self.work / 'flow-video.json').is_file())

        status, conflict, _ = self.call('/api/save', {'name': 'flow-video', 'data': created['data']})
        self.assertEqual(status, 409)
        edited = dict(created['data'], concept='edited')
        status, replaced, _ = self.call('/api/save', {'name': 'flow-video', 'data': edited, 'overwrite': True})
        self.assertEqual((status, replaced['overwritten']), (200, True))
        self.assertEqual(json.loads((self.work / 'flow-video.json').read_text())['concept'], 'edited')

        status, handoff, _ = self.call('/api/handoff', {'path': 'work/flow-video.json', 'tool': 'descript'})
        self.assertEqual(status, 200)
        self.assertFalse(handoff['data']['executed'])
        self.assertEqual(handoff['validation']['errors'], [])

        status, review, _ = self.call('/api/review', {'path': 'work/flow-video.json'})
        self.assertEqual(status, 200)
        self.assertEqual(review['data']['subject'], {'path': 'work/flow-video.json', 'kind': 'video'})
        self.assertEqual(review['data']['checks'][0]['status'], 'PASS')

        broken = dict(review['data'], publication_ready=True)
        status, payload, _ = self.call('/api/save', {'name': 'flow-review', 'data': broken})
        self.assertEqual(status, 400)
        self.assertIn('publication_ready requires', payload['error'])

    def test_save_rejects_bad_names_and_invalid_documents(self):
        for name in ('../evil', 'a b', ''):
            with self.subTest(name=name):
                status, payload, _ = self.call('/api/save', {'name': name, 'data': studio.campaign('g', 'a')})
                self.assertEqual(status, 400)
        status, payload, _ = self.call('/api/save', {'name': 'bad', 'data': {'kind': 'campaign'}})
        self.assertEqual(status, 400)
        self.assertIn('Fix validation errors', payload['error'])
        self.assertFalse((self.work / 'bad.json').exists())

    def test_market_report_and_ads(self):
        status, payload, _ = self.call('/api/market-report', {'path': 'examples/mint-air-market.json'})
        self.assertEqual(status, 200)
        self.assertTrue(payload['markdown'].startswith('# Market intelligence'))
        response = studio.load(ROOT / 'examples/synthetic-meta-response.json')
        body = {'platform': 'meta', 'advertiser_id': '42', 'country': 'US', 'competitor': 'Example HVAC',
                'observed_on': '2026-12-30', 'payload': response}
        status, snapshot, _ = self.call('/api/ads/import', body)
        self.assertEqual(status, 200)
        self.assertEqual(snapshot['data']['collection'], 'local-import')
        self.assertEqual(snapshot['validation']['errors'], [])
        status, analysis, _ = self.call('/api/ads/analyze', {'data': snapshot['data']})
        self.assertEqual(status, 200)
        self.assertEqual(analysis['analysis']['ad_count'], len(snapshot['data']['ads']))
        status, payload, _ = self.call('/api/ads/import', dict(body, platform='google'))
        self.assertEqual(status, 400)

    def test_malformed_requests(self):
        req = Request(self.base + '/api/validate', data=b'nope', method='POST')
        req.add_header('Content-Type', 'application/json')
        with self.assertRaises(HTTPError) as ctx:
            urlopen(req, timeout=5)
        self.assertEqual(ctx.exception.code, 400)
        status, payload, _ = self.call('/api/unknown')
        self.assertEqual(status, 404)
        status, payload, _ = self.call('/api/campaign', {'goal': '', 'audience': 'a'})
        self.assertEqual(status, 400)
        status, payload, _ = self.call('/api/video', {'concept': 'c', 'duration': '30'})
        self.assertEqual(status, 400)

    def test_server_refuses_non_loopback_bind(self):
        with self.assertRaises(ValueError):
            studio_web.make_server(host='0.0.0.0', port=0)


if __name__ == '__main__':
    unittest.main()
