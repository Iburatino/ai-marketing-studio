import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
from unittest.mock import patch

import ads
import graphed_ads
import market


TODAY = date.today().isoformat()
META_RESPONSE = {
    'results': [{
        'ad_archive_id': '1001',
        'is_active': True,
        'snapshot': {
            'display_format': 'VIDEO',
            'title': 'Planning a replacement?',
            'body': {'text': 'Ask for a free quote and compare your options.'},
            'cta_text': 'Get Quote',
            'videos': [{'video_hd_url': 'https://example.com/synthetic.mp4'}],
        },
    }],
    'cursor': 'next',
}
GOOGLE_RESPONSE = {'ads': [{'creativeId': 'CR123', 'format': 'TEXT'}]}


def make_meta(payload=META_RESPONSE, observed_on=TODAY):
    return ads.snapshot('meta', '42', 'Example HVAC', 'US', observed_on, payload)


def run_cli(args):
    stdout, stderr = io.StringIO(), io.StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        code = ads.main(args)
    return code, stdout.getvalue(), stderr.getvalue()


class AdWorkflowTests(unittest.TestCase):
    def test_dry_runs_stay_offline(self):
        requests = [
            (['discover', 'meta', 'Example HVAC'], graphed_ads.DISCOVERY_TOOLS['meta']),
            (['capture', 'google', 'AR123', '--competitor', 'Example HVAC'], graphed_ads.CAPTURE_TOOLS['google']),
        ]
        with patch.object(graphed_ads, 'retrieve') as retrieve:
            for arguments, tool in requests:
                code, output, error = run_cli(arguments)
                self.assertEqual(code, 0, error)
                plan = json.loads(output)
                self.assertEqual((plan['mode'], plan['calls_made'], plan['tool']), ('dry-run', 0, tool))
            retrieve.assert_not_called()

    def test_discovery_returns_candidates_without_selecting_an_advertiser(self):
        cases = [
            ('meta', {'searchResults': [{'page_id': 42, 'name': 'Example'}]}, '42'),
            ('google', {'advertisers': [{'advertiser_id': 'AR42', 'name': 'Example'}]}, 'AR42'),
        ]
        for platform, payload, advertiser_id in cases:
            with self.subTest(platform=platform):
                row, = ads.advertiser_candidates(platform, 'Example', payload)['candidates']
                self.assertEqual(row['advertiser_id'], advertiser_id)
                self.assertEqual(row['library_url'], ads.library_url(platform, advertiser_id))

    def test_meta_normalizes_and_deduplicates_without_retaining_assets_or_activity_claims(self):
        data = make_meta({'results': META_RESPONSE['results'] * 2, 'cursor': 'present'})
        row, = ads.validate_snapshot(data)['ads']
        self.assertEqual(row['format'], 'video')
        self.assertEqual(row['url'], 'https://www.facebook.com/ads/library/?id=1001')
        self.assertTrue(data['provider_has_more'])
        self.assertNotIn('is_active', row)
        self.assertNotIn('synthetic.mp4', json.dumps(data))

    def test_google_preserves_missing_copy_and_does_not_allow_a_country_filter(self):
        data = ads.snapshot('google', 'AR42', 'Example', None, TODAY, GOOGLE_RESPONSE)
        analysis = ads.analyze(ads.validate_snapshot(data))
        self.assertEqual(analysis['ads_without_visible_copy'], 1)
        self.assertEqual(analysis['text_cues'], {})
        self.assertEqual(data['ads'][0]['url'], 'https://adstransparency.google.com/advertiser/AR42/creative/CR123')
        with self.assertRaisesRegex(ValueError, 'country filter'):
            ads.capture_scope('google', 'AR42', 'US')

    def test_provider_errors_and_shape_changes_do_not_become_empty_results(self):
        for response in ({}, {'results': [], 'success': False}, {'results': [None]}):
            with self.subTest(response=response), self.assertRaises(ValueError):
                make_meta(response)
        self.assertEqual(make_meta({'results': []})['ads'], [])

    def test_analysis_exports_valid_market_intelligence_evidence(self):
        result = ads.analyze(make_meta())
        self.assertEqual(result['formats'], {'video': 1})
        self.assertEqual(result['ctas'], {'get quote': 1})
        self.assertEqual(result['text_cues'], {'offer': 1, 'appointment': 1})
        example = Path(ads.__file__).parent / 'examples' / 'mint-air-market.json'
        dataset = json.loads(example.read_text(encoding='utf-8'))
        dataset['evidence'] = result['evidence']
        for row in dataset['opportunities']:
            row['evidence_ids'] = ['meta-1001']
        self.assertEqual(market.validate(dataset), [])

    def test_missing_ads_are_reported_as_unseen_in_the_sample(self):
        before = make_meta()
        after = make_meta({'results': [{'ad_archive_id': '1002'}]})
        result = ads.compare(before, after)
        self.assertEqual(result['newly_observed'], ['1002'])
        self.assertEqual(result['not_seen_in_current_sample'], ['1001'])
        with self.assertRaisesRegex(ValueError, 'same platform'):
            ads.compare(before, {**after, 'country': 'CA'})
        with self.assertRaisesRegex(ValueError, 'earlier snapshot'):
            ads.compare(before, {**after, 'observed_on': '2000-01-01'})

    def test_monitoring_rejects_an_idempotent_replay(self):
        receipt = {'run_id': 'trn_same'}
        before = {**make_meta(observed_on='2000-01-01'), 'graphed_receipt': receipt}
        after = {**make_meta(), 'graphed_receipt': receipt}
        with self.assertRaisesRegex(ValueError, 'same Graphed run'):
            ads.compare(ads.validate_snapshot(before), ads.validate_snapshot(after))

    def test_snapshot_rejects_duplicate_ids_and_non_library_urls(self):
        data = make_meta()
        duplicate = [data['ads'][0]] * 2
        wrong_url = [{**data['ads'][0], 'url': 'https://example.com/'}]
        for rows in (duplicate, wrong_url):
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, 'canonical library URL'):
                ads.validate_snapshot({**data, 'ads': rows})

    def test_import_compare_and_analyze_from_the_cli(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(graphed_ads, 'retrieve') as retrieve:
            response = Path(folder) / 'source.json'
            response.write_text(json.dumps(META_RESPONSE), encoding='utf-8')
            old = Path(folder) / 'first.json'
            current = Path(folder) / 'next.json'
            common = ['capture', 'meta', '42', '--competitor', 'Example', '--country', 'US', '--from-json', str(response)]
            for dated, output in [('2000-01-01', old), (TODAY, current)]:
                code, _, error = run_cli(common + ['--observed-on', dated, '--output', str(output)])
                self.assertEqual(code, 0, error)
            commands = [
                (['compare', str(old), str(current)], 'seen_in_both', ['1001']),
                (['analyze', str(current)], 'ad_count', 1),
            ]
            for arguments, key, expected in commands:
                code, output, error = run_cli(arguments)
                self.assertEqual(code, 0, error)
                self.assertEqual(json.loads(output)[key], expected)
            retrieve.assert_not_called()

    def test_live_requires_explicit_approval_parameters_and_new_output(self):
        args = ['capture', 'meta', '42', '--competitor', 'Example', '--country', 'US', '--execute']
        with tempfile.TemporaryDirectory() as folder, patch.object(graphed_ads, 'retrieve') as retrieve:
            output = Path(folder) / 'exists.json'
            output.write_text('original', encoding='utf-8')
            code, _, error = run_cli(args)
            self.assertEqual(code, 1)
            self.assertIn('--max-estimated-credits', error)
            code, _, error = run_cli(args + [
                '--account', 'sample', '--request-id', 'sample', '--max-estimated-credits', '1', '--output', str(output),
            ])
            self.assertEqual(code, 1)
            self.assertIn('File exists', error)
            self.assertEqual(output.read_text(encoding='utf-8'), 'original')
            retrieve.assert_not_called()

    def test_live_capture_saves_receipt_and_cleans_a_failed_output_reservation(self):
        receipt = {'run_id': 'trn_test', 'estimated_credits': '0.2162', 'billed_credits': None}
        with tempfile.TemporaryDirectory() as folder, patch.object(graphed_ads, 'retrieve') as retrieve:
            output = Path(folder) / 'capture.json'
            args = [
                'capture', 'meta', '42', '--competitor', 'Example', '--country', 'US', '--execute',
                '--account', 'sample', '--request-id', 'first', '--max-estimated-credits', '1', '--output', str(output),
            ]
            retrieve.return_value = ({'error': 'provider schema failure'}, receipt)
            code, _, error = run_cli(args)
            self.assertEqual(code, 1)
            self.assertIn('trn_test', error)
            self.assertFalse(output.exists())
            retrieve.return_value = (META_RESPONSE, receipt)
            code, _, error = run_cli(args)
            self.assertEqual(code, 0, error)
            saved = json.loads(output.read_text(encoding='utf-8'))
            self.assertEqual(saved['graphed_receipt'], receipt)
            self.assertEqual(saved['collection'], 'graphed-cli')
