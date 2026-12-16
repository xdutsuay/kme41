"""Prepare editor-ready job folders from an ordered channel queue."""
import argparse
import csv
import json
import re
import tempfile
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


ROOT = Path(__file__).resolve().parent
SAFE_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
MEDIA = ("rawmaterial", "referencevid", "outputvid")


def read_queue(channel, config):
    with (channel / "ideas.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    ids = set()
    for row in rows:
        key = row["id"]
        if not SAFE_ID.fullmatch(key) or key in ids:
            raise ValueError(f"Invalid or duplicate idea ID: {key}")
        ids.add(key)
        if row["language"] not in config["languages"] or row["format"] not in config["formats"]:
            raise ValueError(f"Unsupported language or format for {key}")
    return rows


def prepare(channel, config, idea, day):
    relative = Path(channel.name) / day / idea["id"]
    job = ROOT / "jobs" / relative
    job.parent.mkdir(parents=True, exist_ok=True)
    for name in MEDIA:
        (ROOT / name / relative).mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=job.parent) as temp:
        stage = Path(temp) / "job"
        stage.mkdir()
        script_length = "roughly 30 seconds" if idea["format"] == "short" else "the length appropriate for the format"
        brief = f"""# {idea['title']}

Channel: {config['name']} | Language: {idea['language']} | Format: {idea['format']}
Audience hypothesis: {config['audience_hypothesis']}

## Editorial brief

Opening line: {idea['hook']}
Original demonstration: {idea['demo']}
Background to check: {idea['source']}

## Writer or AI handoff

Write a spoken script in {idea['language']}. Aim for {script_length}.
- **0–3s Hook:** Open on a sharp contrarian question, failure claim, or 3D stat (`crimson_hook`)—zero filler greetings.
- **Visual Rhythm (4–9s per scene):** Plan pattern interrupts (`tool_card`, `framed_art` SVG/PNG diagrams, or `compare_verdict`) with a persistent top progress bar and kinetic word-pill captions.
- **Audio Pacing:** Write natural spoken phrasing in `"spoken"` (phonetic Devanagari for Hindi tech terms when using TTS) and keep concise screen text in `"caption"`. Target `< 0.25s` inter-beat gaps.
- Replace this block with the reviewed script, shot list, and creator recording notes.

## Editor handoff

Find original recordings and narration in rawmaterial/{relative}/.
Use referencevid/{relative}/ for examples and source notes.
Save the edited export to outputvid/{relative}/final.mp4.
For a Short, frame the demonstration vertically and verify text readability.

## Asset provenance

Record each asset's filename, creator or source URL, and rights or permission.
Record the original observation or commentary added in this video.
"""
        (stage / "brief.md").write_text(brief, encoding="utf-8")
        state = {"status": "prepared", "creator_minutes": None, "spend": None,
                 "currency": None, "video_url": None, "published_at": None,
                 "metrics": []}
        (stage / "tracking.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        stage.rename(job)
    return job


def prepare_named_idea(channel, config, rows, jobs, idea_id, day):
    existing = next((job for job in jobs if job.name == idea_id), None)
    if existing is not None:
        if existing.parent.name != day:
            raise ValueError(f"Idea {idea_id!r} already has a job on {existing.parent.name}. "
                             "Use that date or choose a new ID for a different video.")
        return existing
    idea = next((row for row in rows if row["id"] == idea_id), None)
    if idea is None:
        raise ValueError(f"Add idea {idea_id!r} to {channel / 'ideas.csv'} first.")
    return prepare(channel, config, idea, day)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", default="kaustubh-mani")
    parser.add_argument("--date", type=date.fromisoformat, help="Batch date, defaulting to today in the channel's time zone")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--count", type=int, help="Desired total for this date")
    selection.add_argument("--idea", help="Prepare one specific idea ID from the channel queue")
    args = parser.parse_args()
    if not SAFE_ID.fullmatch(args.channel):
        parser.error("Use a lowercase, hyphen-separated channel ID")
    channel = ROOT / "channels" / args.channel
    try:
        config = json.loads((channel / "channel.json").read_text(encoding="utf-8"))
        rows = read_queue(channel, config)
        count = config["daily_target"] if args.count is None else args.count
        if not 1 <= count <= config["daily_max"]:
            parser.error(f"Count must be between 1 and {config['daily_max']}")
        try:
            zone = ZoneInfo(config.get("timezone", "Asia/Kolkata"))
        except ZoneInfoNotFoundError as exc:
            parser.error(f"Channel time zone unavailable: {exc}. Check channel.json or install time zone data.")
        day = (args.date or datetime.now(zone).date()).isoformat()
        # A directory lock works across local processes without extra packages.
        lock = channel / ".batch-lock"
        try:
            lock.mkdir()
        except FileExistsError:
            parser.exit(1, "Channel is busy. See README for interrupted runs.\n")
        try:
            base = ROOT / "jobs" / channel.name
            jobs = [p for p in base.glob("*/*") if SAFE_ID.fullmatch(p.name)
                    and (p / "tracking.json").is_file()]
            if args.idea is not None:
                job = prepare_named_idea(channel, config, rows, jobs, args.idea, day)
                print((job / "brief.md").relative_to(ROOT))
                return
            today = [p for p in jobs if p.parent.name == day]
            used = {p.name for p in jobs}
            available = [row for row in rows if row["id"] not in used]
            needed = max(0, count - len(today))
            if len(available) < needed:
                parser.error(f"Need {needed} unused ideas, found {len(available)}. Add rows to ideas.csv.")
            for idea in available[:needed]:
                today.append(prepare(channel, config, idea, day))
            for path in sorted(today):
                print((path / "brief.md").relative_to(ROOT))
        finally:
            lock.rmdir()
    except (ValueError, KeyError, OSError) as exc:
        parser.exit(1, f"Batch preparation failed: {exc}\n")


if __name__ == "__main__":
    main()
