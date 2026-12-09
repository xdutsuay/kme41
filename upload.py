"""Prepare Studio fields for a Short and record a verified upload locally."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from shorts import ROOT, SAFE_ID


VISIBILITIES = ("private", "unlisted", "public")
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")


def read_copy(path):
    sections = re.split(r"^##\s+(.+?)\s*$", path.read_text(encoding="utf-8"), flags=re.MULTILINE)
    fields = {name.strip().lower(): body.strip() for name, body in zip(sections[1::2], sections[2::2])}
    title, description = fields.get("title", ""), fields.get("description", "")
    if not title or len(title) > 100 or "\n" in title:
        raise ValueError("The upload notes need a one-line title of up to 100 characters.")
    if len(description) > 5000:
        raise ValueError("The upload description exceeds 5,000 characters.")
    return title, description


def inspect_export(video):
    probe = subprocess.run([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_type,width,height", "-of", "json", str(video)
    ], capture_output=True, text=True)
    if probe.returncode:
        raise ValueError(probe.stderr.strip() or "FFprobe could not read the export.")
    info = json.loads(probe.stdout)
    picture = next((s for s in info["streams"] if s["codec_type"] == "video"), {})
    duration = float(info["format"]["duration"])
    if not 0 < picture.get("width", 0) <= picture.get("height", 0) or not 0 < duration <= 180:
        raise ValueError("A Short needs a square or vertical video up to three minutes long.")
    digest = hashlib.sha256()
    with video.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return {"path": str(video), "sha256": digest.hexdigest(), "duration_seconds": duration,
            "width": picture["width"], "height": picture["height"]}


def record_upload(tracking, export, video_id, visibility):
    lock = tracking.with_name(".upload-lock")
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError("This job's upload record is locked. See README for recovery.") from None
    try:
        state = json.loads(tracking.read_text(encoding="utf-8"))
        uploads = state.setdefault("uploads", {})
        key = export["sha256"]
        existing = uploads.get(key)
        if existing and existing["video_id"] != video_id:
            raise ValueError(f"This export is already linked to {existing['video_id']}. Review it in Studio.")
        if any(receipt["video_id"] == video_id for digest, receipt in uploads.items() if digest != key):
            raise ValueError("This YouTube ID is already linked to a different export in the job.")
        receipt = {
            "export": Path(export["path"]).name,
            "video_id": video_id,
            "studio_url": f"https://studio.youtube.com/video/{video_id}/edit",
            "visibility": visibility,
        }
        if existing and all(existing.get(name) == value for name, value in receipt.items()):
            return existing
        receipt["recorded_at"] = datetime.now(timezone.utc).isoformat()
        uploads[key] = receipt
        with tempfile.TemporaryDirectory(dir=tracking.parent) as stage:
            temporary = Path(stage) / tracking.name
            temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            os.replace(temporary, tracking)
        return receipt
    finally:
        lock.rmdir()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--idea", required=True, help="ID of a prepared Short")
    parser.add_argument("--channel", default="kaustubh-mani")
    parser.add_argument("--file", default="final.mp4", help="Export filename, relative to the job's output folder")
    parser.add_argument("--record", metavar="VIDEO_ID", help="YouTube video ID verified in Studio")
    parser.add_argument("--visibility", choices=VISIBILITIES, help="Visibility observed in Studio")
    args = parser.parse_args()
    if not all(SAFE_ID.fullmatch(value) for value in (args.idea, args.channel)):
        parser.error("Use lowercase, hyphen-separated idea and channel IDs.")
    filename = Path(args.file)
    if filename.name != args.file or filename.suffix.lower() != ".mp4":
        parser.error("--file needs an MP4 filename from the job's output folder.")
    if bool(args.record) != bool(args.visibility) or (args.record and not VIDEO_ID.fullmatch(args.record)):
        parser.error("Use --record with an 11-character YouTube video ID and --visibility.")
    try:
        channel_dir = ROOT / "channels" / args.channel
        channel = json.loads((channel_dir / "channel.json").read_text(encoding="utf-8"))
        matches = [path for path in (ROOT / "jobs" / args.channel).glob(f"*/{args.idea}")
                   if (path / "tracking.json").is_file()]
        if len(matches) != 1:
            raise ValueError(f"Expected one prepared job for {args.idea!r}, found {len(matches)}.")
        job = matches[0]
        output = ROOT / "outputvid" / job.relative_to(ROOT / "jobs")
        video = output / filename
        if not video.is_file() or video.resolve().parent != output.resolve():
            raise ValueError(f"Export is missing from the job: {video}")
        export = inspect_export(video)
        tracking = job / "tracking.json"
        if args.record:
            result = record_upload(tracking, export, args.record, args.visibility)
        else:
            copy = job / ("upload.md" if args.file == "final.mp4" else f"{filename.stem}.upload.md")
            title, description = read_copy(copy)
            storyboard = job / "storyboard.json"
            language = json.loads(storyboard.read_text(encoding="utf-8")).get("language") if storyboard.is_file() else None
            state = json.loads(tracking.read_text(encoding="utf-8"))
            receipt = state.get("uploads", {}).get(export["sha256"])
            result = {
                "idea": args.idea,
                "channel": {"name": channel["name"], "url": channel["url"]},
                "export": export,
                "title": title,
                "description": description,
                "language": language,
                "suggested_visibility": "private",
                "made_for_kids": None,
                "ai_disclosure": None,
                "recorded_upload": receipt,
                "studio_next_step": "Open the recorded video in Studio." if receipt else
                    "Check Studio for an existing draft or upload before selecting the file.",
            }
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f"Upload handoff failed: {error}\n")


if __name__ == "__main__":
    main()
