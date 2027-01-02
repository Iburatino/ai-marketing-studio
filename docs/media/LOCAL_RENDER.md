# Local render MVP
On macOS install FFmpeg separately (e.g. brew install ffmpeg if you use Homebrew). Review the installed build's license for your intended distribution. No bundled binaries or Python package dependencies.

From the repository root:
```sh
python3 media.py doctor
python3 media.py probe "/path/to/clip.mov"
python3 media.py analyze "/path/to/clip.mov"
python3 media.py enhance "/path/to/clip.mov" --preset midnight-signature-v1 --aspect 9:16
python3 media.py enhance "/path/to/photo.jpg" --preset premium-brand-v1
python3 -m unittest discover -s tests -v
```

The local CLI produces a separate PNG or MP4 and report.json under ignored work/media/job-* directories. It applies conservative contrast/saturation and optional padded aspect conversion, preserves originals, retains first audio track for video, and checks decoding, output dimensions, audio presence and source hash. Audio is re-encoded; visual/audio quality is NOT TESTED. No semantic analysis, trimming, gesture tracking, AI generation, browser upload, or CapCut automation yet. Presets are illustrative deterministic grades, not full creative styles. Local tools may need to be installed before real-media tests run. Do not distribute media or publish without authorization.

## V1.2.1 video analysis

Run `python3 media.py analyze "/path/to/clip.mov" --scene-threshold 0.25` with FFmpeg 5.1+ and ffprobe. The default threshold is 0.25 (range greater than 0 through 1). Lower values flag more changes. Flashes can trigger false cuts; gradual transitions may be missed.

Open `analysis.md` in the new `work/media/analysis-*` directory. It links the chronological `contact-sheet.jpg` to timestamped JPEGs in `frames/`. Up to 12 frames cover scene starts, adding timeline samples when space permits. With more scenes, the preview samples across them; `analysis.json` retains all detected boundaries and scene ranges in seconds. Very short clips can yield just one frame.

Silence and scene changes are measurements, not dialogue understanding or proof of a correct cut. Editing suggestions are proposals only. No transcription, uploads or edits are performed. Keep reports private: they include local paths and visual evidence.

Use the existing media Markdown prompt for creative analysis and manual handoff. Kling/Descript remain host-dependent; doctor accurately reports no runtime adapters. Next: validated edit-plan execution, browser UI, and authorized provider adapters.
