import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import market

ROOT = Path(__file__).resolve().parents[1]


class MarketTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / 'examples/mint-air-market.json').read_text())

    def test_example(self):
        self.assertEqual(market.validate(self.data), [])

    def test_missing_source(self):
        self.data['evidence'][0]['url'] = 'not a URL'
        self.assertTrue(market.validate(self.data))

    def test_invalid_date(self):
        self.data['evidence'][0]['observed_on'] = '2026-99-99'
        self.assertTrue(market.validate(self.data))

    def test_duplicate_id(self):
        self.data['evidence'][1]['id'] = 'E1'
        self.assertTrue(market.validate(self.data))

    def test_dangling_reference(self):
        self.data['opportunities'][0]['evidence_ids'] = ['missing']
        self.assertTrue(market.validate(self.data))

    def test_invalid_score(self):
        for value in (True, 0, 6, '3'):
            self.data['opportunities'][0]['effort'] = value
            self.assertTrue(market.validate(self.data))

    def test_unsupported_ad_status(self):
        self.data['evidence'][0]['ad_status'] = 'active'
        self.assertTrue(market.validate(self.data))

    def test_ad_fields(self):
        row = self.data['evidence'][0]
        row['source_type'] = 'ad_library'
        self.assertTrue(market.validate(self.data))
        row.update(platform='Example', ad_id='123', format='video')
        self.assertEqual(market.validate(self.data), [])

    def test_approval_gate(self):
        self.data['approval_required'] = False
        self.assertTrue(market.validate(self.data))

    def test_malformed(self):
        self.assertTrue(market.validate([]))
        self.data['evidence'] = [None, {'id': []}]
        self.assertTrue(market.validate(self.data))

    def test_report(self):
        output = market.report(self.data)
        self.assertIn('not measured ROI', output)
        self.assertLess(output.index('Consultation-first'), output.index('Room-by-room'))
        self.assertIn('https://www.armada-air.com/about-us', output)

    def test_cli_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'report.md'
            cmd = [sys.executable, str(ROOT / 'market.py'), 'report', str(ROOT / 'examples/mint-air-market.json'), '--output', str(path)]
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            before = path.read_text()
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 1)
            self.assertEqual(path.read_text(), before)
