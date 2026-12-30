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
