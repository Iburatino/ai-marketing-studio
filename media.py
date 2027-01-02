"""Local media rendering MVP; no network or paid providers."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PRESETS = {
    "natural-documentary-v1": "eq=contrast=1.03:saturation=1.0",
    "premium-brand-v1": "eq=contrast=1.06:saturation=1.03",
    "midnight-signature-v1": "eq=contrast=1.08:saturation=0.95",
}
FORMATS = {"source": None, "9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080)}
EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".jpg", ".jpeg", ".png", ".webp"}
IMAGES = {".jpg", ".jpeg", ".png", ".webp"}

def capabilities():
    return {
        "ffmpeg": {"available": bool(shutil.which("ffmpeg") and shutil.which("ffprobe")), "external_transfer": False},
        "kling": {"available": False, "reason": "External runtime adapter not implemented"},
        "descript": {"available": False, "reason": "External runtime adapter not implemented"},
        "capcut": {"available": False, "reason": "Manual handoff only"},
    }

def run(args, timeout=300):
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    if result.returncode:
        raise ValueError("Media tool failed: " + result.stderr[-1800:])
    return result.stdout

def local_source(path):
    path = Path(path).resolve(strict=True)
    if not path.is_file() or path.suffix.lower() not in EXTENSIONS:
        raise ValueError("Expected a supported local image or video file")
    return path

def probe(path):
    path = local_source(path)
    data = json.loads(run(["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-show_format", "-show_streams", "-of", "json", str(path)], 30))
    if not any(s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic") for s in data.get("streams", [])):
        raise ValueError("No image or video stream found")
    return data

def stream(data, kind):
    return next((s for s in data.get("streams", []) if s.get("codec_type") == kind and not s.get("disposition", {}).get("attached_pic")), None)

def filters(preset, aspect, image=False):
    if preset not in PRESETS or aspect not in FORMATS:
        raise ValueError("Unknown preset or aspect ratio")
    result = [PRESETS[preset]]
    if FORMATS[aspect]:
        w, h = FORMATS[aspect]
        result += [f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2", f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2", "setsar=1"]
    elif not image:
        result += ["scale=trunc(iw/2)*2:trunc(ih/2)*2"]
    return ",".join(result)

def digest(path):
    with Path(path).open("rb") as f:
        h = hashlib.sha256()
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
        return h.hexdigest()

def render(source, preset="natural-documentary-v1", aspect="source", work=None):
    if not capabilities()["ffmpeg"]["available"]:
        raise ValueError("Install FFmpeg and ffprobe first")
    source = local_source(source)
    image = source.suffix.lower() in IMAGES
    vf = filters(preset, aspect, image)
    before = probe(source)
    source_hash = digest(source)
    root = Path(work) if work is not None else ROOT / "work" / "media"
    root.mkdir(parents=True, exist_ok=True)
    job = Path(tempfile.mkdtemp(prefix="job-", dir=root))
    output = job / ("enhanced.png" if image else "enhanced.mp4")
    report = {"status": "failed", "preset": preset, "aspect": aspect, "source": str(source),
              "operations": [{"type": "video_filter", "filter": vf}], "visual_qa": "NOT TESTED"}
    try:
        args = ["ffmpeg", "-nostdin", "-v", "error", "-n", "-protocol_whitelist", "file,pipe", "-i", str(source),
                "-map", "0:V:0", "-vf", vf, "-map_metadata", "-1"]
        if image:
            args += ["-frames:v", "1", "-c:v", "png", "-threads", "1"]
        else:
            args += ["-map", "0:a:0?", "-c:v", "libx264", "-crf", "19", "-pix_fmt", "yuv420p",
                     "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]
        run(args + [str(output)])
        after = probe(output)
        run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(output), "-map", "0:v:0", "-map", "0:a?", "-f", "null", "-"])
        if digest(source) != source_hash:
            raise ValueError("Source changed during processing")
        if not image and stream(before, "audio") and not stream(after, "audio"):
            raise ValueError("Audio stream missing from output")
        v = stream(after, "video")
        if FORMATS[aspect] and (v["width"], v["height"]) != FORMATS[aspect]:
            raise ValueError("Output dimensions do not match requested aspect")
        report.update(status="rendered", output=str(output), technical_qa="PASS", source_unchanged=True,
                      source_dimensions=[stream(before,"video")["width"], stream(before,"video")["height"]],
                      output_dimensions=[v["width"], v["height"]], source_audio=bool(stream(before,"audio")),
                      output_audio=bool(stream(after,"audio")), limitations=["Visual, speech and music quality require review; first audio track only; no semantic analysis or advanced effects."])
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        report["error"] = str(exc)
        output.unlink(missing_ok=True)
        raise
    finally:
        (job / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor")
    p = sub.add_parser("probe")
    p.add_argument("source")
    p = sub.add_parser("enhance")
    p.add_argument("source")
    p.add_argument("--preset", choices=PRESETS, default="natural-documentary-v1")
    p.add_argument("--aspect", choices=FORMATS, default="source")
    a = parser.parse_args(argv)
    try:
        data = capabilities() if a.cmd == "doctor" else probe(a.source) if a.cmd == "probe" else render(a.source, a.preset, a.aspect)
        print(json.dumps(data, indent=2))
        return 0
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
