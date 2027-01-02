import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import media

class MediaTests(unittest.TestCase):
    def test_many_scenes_sampled_across_whole_video(self):
        targets = media.sample_times(60, list(range(1, 60)))
        self.assertEqual(len(set(targets)), 12)
        self.assertEqual((targets[0], targets[-1]), (0, 59))

    @unittest.skipUnless(media.capabilities()["ffmpeg"]["available"], "FFmpeg unavailable")
    def test_known_cuts_and_contact_sheet(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "known cuts.mp4"
            media.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                       "color=black:s=160x120:r=10:d=3,drawbox=color=white:t=fill:enable='between(n,7,20)'",
                       "-c:v", "libx264", str(source)])
            report = media.analyze(source, work=tmp)
            self.assertFalse(report["audio"]["present"])
            self.assertEqual(len(report["scenes"]), 3)
            self.assertEqual([round(t, 3) for t in report["scene_changes"]], [0.7, 2.1])
            times = [round(frame["timestamp"], 3) for frame in report["frames"]]
            self.assertEqual(times, [0, 0.7, 0.8, 1.5, 2.1, 2.3, 2.7])
            sheet = media.stream(media.probe(report["contact_sheet"]), "video")
            self.assertEqual((sheet["width"], sheet["height"]), (1280, 360))
            self.assertEqual(json.loads(Path(report["analysis_json"]).read_text()), report)
            self.assertIn("](contact-sheet.jpg)", Path(report["analysis_md"]).read_text())

    def test_timestamped_edit_decisions(self):
        decisions = media.timestamped_edit_decisions(
            12.0, [4.0, 8.0], [{"start": 9.0, "end": 11.0, "duration": 2.0}], True
        )
        kinds = [decision["type"] for decision in decisions]
        self.assertIn("hook_review", kinds)
        self.assertIn("clean_cut_candidate", kinds)
        self.assertIn("dead_space_review", kinds)
        self.assertIn("audio_preservation", kinds)

    def test_analyze_rejects_invalid_scene_threshold(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "input.mp4"
            p.write_bytes(b"not a real video")
            with self.assertRaises(ValueError):
                media.analyze(p, scene_threshold=0)

    def test_filters(self):
        self.assertIn("pad=1080:1920", media.filters("midnight-signature-v1", "9:16"))
        with self.assertRaises(ValueError):
            media.filters("invalid", "source")

    def test_provider_honesty(self):
        with patch("media.shutil.which", return_value=None):
            self.assertFalse(media.capabilities()["ffmpeg"]["available"])
            with self.assertRaises(ValueError):
                media.render("missing.mp4")
        self.assertFalse(media.capabilities()["kling"]["available"])
        self.assertFalse(media.capabilities()["descript"]["available"])

    def test_reject_non_media(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "input.txt"
            p.write_text("not media")
            with self.assertRaises(ValueError):
                media.local_source(p)

    @unittest.skipUnless(media.capabilities()["ffmpeg"]["available"], "FFmpeg unavailable")
    def test_real_video_and_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "input.mp4"
            media.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=blue:s=160x120:r=10:d=1",
                       "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-c:v", "libx264",
                       "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(p)])
            original = media.digest(p)
            result = media.render(p, work=Path(tmp)/"jobs")
            self.assertEqual(result["technical_qa"], "PASS")
            self.assertEqual(result["visual_qa"], "NOT TESTED")
            self.assertTrue(result["output_audio"])
            self.assertEqual(media.digest(p), original)
            self.assertTrue(Path(result["output"]).is_file())

    @unittest.skipUnless(media.capabilities()["ffmpeg"]["available"], "FFmpeg unavailable")
    def test_real_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "input.png"
            media.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=160x120", "-frames:v", "1", "-threads", "1", str(p)])
            result = media.render(p, work=Path(tmp)/"jobs")
            self.assertEqual(result["output_dimensions"], [160, 120])
            self.assertTrue(Path(result["output"]).is_file())

    @unittest.skipUnless(media.capabilities()["ffmpeg"]["available"], "FFmpeg unavailable")
    def test_real_video_analysis(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "input.mp4"
            media.run([
                "ffmpeg", "-v", "error",
                "-f", "lavfi", "-i", "color=blue:s=160x120:r=10:d=2",
                "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono",
                "-t", "2", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-shortest", str(p)
            ])
            original = media.digest(p)
            result = media.analyze(p, work=Path(tmp)/"analysis")
            self.assertEqual(result["status"], "analyzed")
            self.assertEqual(result["audio"]["present"], True)
            self.assertEqual(result["scene_changes"], [])
            self.assertTrue(result["silence_intervals"])
            self.assertTrue(result["frames"])
            self.assertTrue(all(Path(frame["path"]).is_file() for frame in result["frames"]))
            self.assertIn("hook_review", [decision["type"] for decision in result["editing_decisions"]])
            self.assertTrue(Path(result["analysis_json"]).is_file())
            self.assertTrue(Path(result["analysis_md"]).is_file())
            self.assertEqual(media.digest(p), original)
