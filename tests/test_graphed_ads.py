import json
import subprocess
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import graphed_ads


TOOL = graphed_ads.CAPTURE_TOOLS['meta']
BODY = {'pageId': '42', 'country': 'US', 'status': 'ALL', 'trim': False}
RATE = {'tools': [{'id': TOOL, 'pricing': {'baseCredits': 0.2162, 'unit': 'call', 'perItemCredits': None}}]}


class GraphedAdapterTests(unittest.TestCase):
    def test_fixed_rate_catalog_labels(self):
        google = graphed_ads.CAPTURE_TOOLS['google']
        rate = {'tools': [{'id': google, 'cost': '0.2162 credits / call (25 with ad details)'}]}
        self.assertEqual(graphed_ads.catalog_price(rate, google), Decimal('0.2162'))

    def test_unknown_variable_or_over_budget_prices_never_start_paid_run(self):
        variable = {'tools': [{'id': TOOL, 'cost': '0.2162 credits / call + 0.5 credits / item'}]}
        for catalog in (RATE, variable, {'tools': [{'id': 'different-tool', 'cost': '0 credits / call'}]}):
            with self.subTest(catalog=catalog), patch.object(graphed_ads, 'invoke', return_value=json.dumps(catalog)) as invoke:
                with self.assertRaises(ValueError):
                    graphed_ads.retrieve(TOOL, BODY, 'account', None, '0.1', 'once')
                invoke.assert_called_once_with(['catalog', 'detail', TOOL], 30)

    def test_non_finite_limit_and_unlisted_tool_are_rejected_offline(self):
        with patch.object(graphed_ads, 'invoke') as invoke:
            for tool, limit in ((TOOL, 'Infinity'), (TOOL, 'NaN'), ('not-allowed', '1')):
                with self.subTest(tool=tool, limit=limit), self.assertRaises(ValueError):
                    graphed_ads.retrieve(tool, BODY, 'account', None, limit, 'once')
            invoke.assert_not_called()

    def test_live_cli_contract_receipt_and_stable_idempotency_key(self):
        runs = []

        def fake_cli(argv, **kwargs):
            self.assertEqual(argv[:4], ['graphed', '--format', 'json', 'tools'])
            if argv[4] == 'catalog':
                return subprocess.CompletedProcess(argv, 0, json.dumps(RATE), '')
            if argv[4] == 'get':
                self.assertEqual(argv[5:], ['trn_mock', '--account', 'sample', '--project', 'project'])
                return subprocess.CompletedProcess(argv, 0, '{"id":"trn_mock","billedCredits":0.2162}', '')
            self.assertEqual(argv[4:10], ['run', TOOL, '--account', 'sample', '--project', 'project'])
            self.assertEqual(json.loads(kwargs['input']), BODY)
            self.assertEqual(argv[argv.index('--body') + 1], '-')
            self.assertIn('--wait', argv)
            runs.append(argv[argv.index('--idempotency-key') + 1])
            Path(argv[argv.index('--out') + 1]).write_text('{"results":[]}', encoding='utf-8')
            Path(argv[argv.index('--run-id-file') + 1]).write_text('trn_mock\n', encoding='utf-8')
            return subprocess.CompletedProcess(argv, 0, '', '')

        with patch('graphed_ads.subprocess.run', side_effect=fake_cli):
            for request_id in ('same-request', 'same-request', 'new-sample'):
                output, receipt = graphed_ads.retrieve(TOOL, BODY, 'sample', 'project', '0.3', request_id)
                self.assertEqual(output, {'results': []})
                self.assertEqual(receipt, {
                    'run_id': 'trn_mock', 'estimate_limit_credits': '0.3', 'estimated_credits': '0.2162',
                    'billed_credits': '0.2162', 'billing_exceeded_estimate_limit': False,
                })
        self.assertEqual(runs[0], runs[1])
        self.assertNotEqual(runs[1], runs[2])

    def test_timeout_reports_run_id_and_does_not_retry_paid_action(self):
        def fake_cli(argv, **kwargs):
            if argv[4] == 'catalog':
                return subprocess.CompletedProcess(argv, 0, json.dumps(RATE), '')
            Path(argv[argv.index('--run-id-file') + 1]).write_text('trn_pending', encoding='utf-8')
            raise subprocess.TimeoutExpired(argv, kwargs['timeout'])

        with patch('graphed_ads.subprocess.run', side_effect=fake_cli) as run:
            with self.assertRaisesRegex(ValueError, 'trn_pending.*same request ID'):
                graphed_ads.retrieve(TOOL, BODY, 'account', None, '1', 'once')
        self.assertEqual(run.call_count, 2)

    def test_billing_lookup_failure_preserves_result_with_unsettled_charge(self):
        def fake_cli(argv, **kwargs):
            if argv[4] == 'catalog':
                return subprocess.CompletedProcess(argv, 0, json.dumps(RATE), '')
            if argv[4] == 'get':
                return subprocess.CompletedProcess(argv, 1, '', 'sensitive diagnostic')
            Path(argv[argv.index('--out') + 1]).write_text('{"results":[]}', encoding='utf-8')
            Path(argv[argv.index('--run-id-file') + 1]).write_text('trn_mock', encoding='utf-8')
            return subprocess.CompletedProcess(argv, 0, '', '')

        with patch('graphed_ads.subprocess.run', side_effect=fake_cli):
            output, receipt = graphed_ads.retrieve(TOOL, BODY, 'account', None, '1', 'once')
        self.assertEqual(output, {'results': []})
        self.assertIsNone(receipt['billed_credits'])
