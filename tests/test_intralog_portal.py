"""HTTP regression checks for INTRALOG views and existing access boundaries."""
import copy
import importlib.util
import json
import sys
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'ui_portale'))
spec = importlib.util.spec_from_file_location('intralog_portal_under_test', ROOT / 'ui_portale/server.py')
portal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(portal)
from interfacce_2_3 import render_record

ASSET = 'intralog-missioni-agv'


class PortalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.identity = patch.object(portal, 'current_identity', return_value='logistics_operator_01')
        cls.identity.start()
        cls.httpd = portal.ThreadingHTTPServer(('127.0.0.1', 0), portal.Handler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join()
        cls.identity.stop()

    def setUp(self):
        portal.clear('identity')
        portal.state.update(identity='logistics_operator_01', events=[])
        portal.PROVIDER_SESSIONS.clear()

    def request(self, path, body=None, cookie=None, **extra):
        conn = HTTPConnection('127.0.0.1', self.httpd.server_port, timeout=5)
        headers = dict(extra)
        if cookie:
            headers['Cookie'] = cookie
        if body is not None:
            headers.update({'Content-Type': 'application/json', 'X-Portal-Token': portal.TOKEN})
        conn.request('POST' if body is not None else 'GET', path,
                     json.dumps(body) if body is not None else None, headers)
        response = conn.getresponse()
        result = response.status, dict(response.getheaders()), response.read().decode()
        conn.close()
        return result

    def test_home_assets_and_unverified_consumer_boundaries(self):
        self.assertIn('INTRALOG', self.request('/')[2])
        for name in ('intralog-flow', 'intralog-mark', 'intralog-record'):
            status, headers, body = self.request('/assets/' + name + '.svg')
            self.assertEqual(status, 200)
            self.assertEqual(headers['Content-Type'], 'image/svg+xml')
            self.assertIn('<svg', body)
        for path in ('/gallery', '/record/0', '/opera/0', '/image/0',
                     '/provider/gallery/' + ASSET, '/provider/record/' + ASSET + '/0'):
            self.assertEqual(self.request(path)[0], 403, path)
        for path in ('/data/intralog/intralog_missioni_agv.json',
                     '/assets/../../config/attestazioni.json', '/config/edc-assets.json'):
            self.assertEqual(self.request(path)[0], 404, path)

    def test_provider_login_record_navigation_and_logout(self):
        # Test-only credential supplied in memory, never written to the project.
        with patch.object(portal.Handler, 'provider_secret', return_value='test-only-password'):
            self.assertEqual(self.request('/api/provider/login', {'password': 'wrong'})[0], 403)
            status, headers, _ = self.request('/api/provider/login', {'password': 'test-only-password'})
        self.assertEqual(status, 200)
        cookie = headers['Set-Cookie'].split(';')[0]
        status, _, gallery = self.request('/provider/gallery/' + ASSET, cookie=cookie)
        self.assertEqual(status, 200)
        self.assertIn('href="/provider/record/' + ASSET + '/0"', gallery)
        self.assertIn('Dati dimostrativi', gallery)
        for view in ('record', 'opera'):
            status, _, record = self.request('/provider/' + view + '/' + ASSET + '/0', cookie=cookie)
            self.assertEqual(status, 200)
            self.assertIn('href="/provider/gallery/' + ASSET + '"', record)
            self.assertIn('Misure e indicatori', record)
            self.assertIn('AGV-001', record)
        self.assertEqual(self.request('/api/provider/logout', {}, cookie=cookie)[0], 200)
        self.assertEqual(self.request('/provider/gallery/' + ASSET, cookie=cookie)[0], 403)

    def test_verified_consumer_record_and_identity_invalidation(self):
        portal.state.update(offer={'asset_id': ASSET}, verified={'state': 'TRANSFER_VERIFIED'},
                            objects=json.loads((ROOT / 'data/intralog/intralog_missioni_agv.json').read_text()))
        self.assertEqual(self.request('/gallery')[0], 200)
        status, _, record = self.request('/record/0')
        self.assertEqual(status, 200)
        self.assertIn('AGV-001', record)
        with patch.object(portal, 'current_identity', return_value='research_partner_01'):
            self.assertEqual(self.request('/record/0')[0], 403)
        self.assertIsNone(portal.state['objects'])

    def test_catalog_uses_logistics_ids_without_bypassing_edc(self):
        output = ('Asset annunciati dal Provider: 1\nOfferte per asset previsto: 1\n'
                  ' - intralog-missioni-agv | OFFERTA\n')
        with patch.object(portal, 'cli', return_value=output) as cli:
            result = portal.execute('discover', {})
        cli.assert_called_once_with('catalogo')
        self.assertEqual(result['catalog']['assets'][0]['id'], ASSET)
        self.assertIsNone(result['verified'])
        with self.assertRaises(ValueError):
            portal.execute('transfer', {})

    def test_nested_measurements_escape_and_preserve_zero_false_units(self):
        obj = json.loads((ROOT / 'data/intralog/intralog_missioni_agv.json').read_text())[0]
        obj = copy.deepcopy(obj)
        obj['title'] = '<script>alert(1)</script>'
        obj['measurements'] = {'value': 0, 'unit': 'kg', 'alarm': False}
        obj['extra'] = {'message': '<img src=x onerror=alert(1)>'}
        markup = render_record(obj, 0)
        self.assertNotIn('<script>alert', markup)
        self.assertNotIn('<img src=x', markup)
        self.assertIn('&lt;script&gt;', markup)
        self.assertIn('<dd>0</dd>', markup)
        self.assertIn('<dd>No</dd>', markup)
        self.assertIn('<dd>kg</dd>', markup)
        self.assertIn('Altri attributi', markup)


if __name__ == '__main__':
    unittest.main()
