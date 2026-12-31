import unittest, tempfile
from pathlib import Path
from unittest.mock import patch
import studio

class StudioTests(unittest.TestCase):
    def test_campaign(self): self.assertEqual(studio.validate(studio.campaign('inquiries','homeowners')),[])
    def test_video(self): self.assertEqual(studio.validate(studio.video('demo',31,'9:16')),[])
    def test_invalid_duration(self):
        with self.assertRaises(ValueError): studio.video('demo',0,'9:16')
    def test_timeline_gap(self):
        d=studio.video('demo',30,'9:16'); d['shots'][1]['start']+=1; self.assertTrue(studio.validate(d))
    def test_gate(self):
        d=studio.campaign('g','a'); d['approval_required']=False; self.assertTrue(studio.validate(d))
    def test_no_overwrite_and_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(studio,'ROOT',Path(tmp)):
            studio.save('demo',{}); 
            with self.assertRaises(FileExistsError): studio.save('demo',{})
            with self.assertRaises(ValueError): studio.save('../bad',{})
    def test_malformed(self): self.assertTrue(studio.validate([])); self.assertTrue(studio.validate({'kind':'video','shots':[None]}))

    def test_malformed_campaign_fields(self):
        draft = studio.campaign('inquiries', 'homeowners')
        draft.update(brand=True, concepts='placeholder', metrics=[None])
        self.assertEqual(studio.validate(draft), [
            'brand must be an object with a non-empty name.',
            'concepts must be a non-empty list.',
            'metrics must be a non-empty list of text entries.',
        ])

    def test_malformed_campaign_concepts(self):
        draft = studio.campaign('inquiries', 'homeowners')
        draft['concepts'] = [None, {'angle': ' ', 'evidence': {}}]
        self.assertEqual(studio.validate(draft), [
            'Concept 1 must be an object.',
            'Concept 2 needs a non-empty angle.',
            'Concept 2 evidence must be a list.',
        ])

    def test_video_requires_shot_intent(self):
        draft = studio.video('demo', 30, '9:16')
        draft['shots'][0]['intent'] = None
        self.assertEqual(studio.validate(draft), ['Shot 1 needs a non-empty intent.'])

    def test_schema_version_requires_integer(self):
        draft = studio.campaign('inquiries', 'homeowners')
        for version in (True, 1.0):
            with self.subTest(version=version):
                draft['schema_version'] = version
                self.assertEqual(studio.validate(draft), ['Unsupported schema version.'])

    def test_profile_selection(self):
        self.assertEqual(studio.campaign('g', 'a', brand='mint-air')['brand']['name'], 'Mint Air')
        self.assertEqual(studio.video('demo', 30, '9:16', style='night-drive')['style']['name'], 'Night Drive Signature')
        for bad in ('missing', '../mint-air', 'night-drive.json'):
            with self.subTest(profile=bad), self.assertRaises(ValueError):
                studio.profile(bad)

    def test_review_defaults_to_not_checked(self):
        record = studio.review(studio.campaign('g', 'a'), 'work/demo.json')
        self.assertEqual(studio.validate(record), [])
        self.assertEqual(record['subject'], {'path': 'work/demo.json', 'kind': 'campaign'})
        self.assertEqual([c['id'] for c in record['checks']], [c for c, _ in studio.REVIEW_CHECKS])
        self.assertEqual(record['checks'][0]['status'], 'PASS')
        self.assertTrue(all(c['status'] == 'NOT CHECKED' for c in record['checks'][1:]))
        self.assertFalse(record['owner_approved']); self.assertFalse(record['publication_ready'])

    def test_review_records_structure_failure(self):
        broken = studio.campaign('g', 'a'); broken['approval_required'] = False
        record = studio.review(broken, 'x.json')
        self.assertEqual(record['checks'][0]['status'], 'FAIL')
        self.assertIn('approval gate', record['checks'][0]['finding'])
        self.assertEqual(studio.validate(record), [])
        with self.assertRaises(ValueError): studio.review([], 'x.json')

    def test_review_publication_gate(self):
        record = studio.review(studio.campaign('g', 'a'), 'x.json')
        record['publication_ready'] = True
        self.assertEqual(studio.validate(record), ['publication_ready requires every check PASS or N/A and owner_approved true.'])
        for check in record['checks']:
            check['status'] = 'PASS'; check['finding'] = check['finding'] or 'reviewed'
        self.assertTrue(studio.validate(record))  # still missing owner approval
        record['owner_approved'] = True
        self.assertEqual(studio.validate(record), [])
        record['checks'][2]['status'] = 'N/A'
        self.assertEqual(studio.validate(record), [])
        record['checks'][3]['status'] = 'FAIL'
        self.assertTrue(studio.validate(record))

    def test_review_malformed(self):
        record = studio.review(studio.campaign('g', 'a'), 'x.json')
        record['checks'][1].update(status='PASS', finding='')
        record['checks'][2]['status'] = 'maybe'
        del record['checks'][-1]
        record['defects'] = None
        self.assertEqual(studio.validate(record), [
            'Check 2 needs a recorded finding for status PASS.',
            'Check 3 status must be one of: PASS, FAIL, NOT CHECKED, N/A.',
            'Missing required checks: cost_approval.',
            'defects must be a list.',
        ])

    def test_handoff_from_video(self):
        brief = studio.video('demo', 30, '9:16')
        for tool in studio.HANDOFF_TOOLS:
            with self.subTest(tool=tool):
                record = studio.handoff(brief, tool)
                self.assertEqual(studio.validate(record), [])
                self.assertEqual(record['tool'], tool); self.assertFalse(record['executed'])
                self.assertEqual(record['approvals'], {'cost': False, 'upload': False, 'scope': None})
                self.assertEqual([(i['start'], i['end']) for i in record['items']], [(s['start'], s['end']) for s in brief['shots']])
                self.assertEqual(record['source_brief']['style'], 'Night Drive Signature')
        self.assertIn('artifact_watchlist', studio.handoff(brief, 'kling')['items'][0])
        self.assertIn('transcript_edits', studio.handoff(brief, 'descript')['items'][0])

    def test_handoff_rejects_bad_input(self):
        with self.assertRaises(ValueError): studio.handoff(studio.campaign('g', 'a'), 'kling')
        with self.assertRaises(ValueError): studio.handoff(studio.video('demo', 30, '9:16'), 'runway')
        broken = studio.video('demo', 30, '9:16'); broken['shots'][1]['start'] += 1
        with self.assertRaises(ValueError): studio.handoff(broken, 'kling')

    def test_handoff_validation(self):
        record = studio.handoff(studio.video('demo', 30, '9:16'), 'kling')
        record['executed'] = True
        record['items'][-1]['end'] = 29
        record['approvals']['cost'] = 'yes'
        self.assertEqual(studio.validate(record), [
            'A handoff brief must record executed: false; execution is confirmed only by the tool itself.',
            'Timeline does not cover target duration.',
            'approvals must record cost and upload as true or false.',
        ])

    def test_load_rejects_invalid_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'bad.json'; path.write_text('{', encoding='utf-8')
            with self.assertRaises(ValueError): studio.load(path)
