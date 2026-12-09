"""Frame one original recording as a vertical review draft."""
import argparse
import os
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief", type=Path, help="Path printed by shorts.py")
    parser.add_argument("clip", help="Recording filename in the job's rawmaterial folder")
    args = parser.parse_args()
    brief = args.brief.resolve()
    try:
        relative = brief.parent.relative_to(ROOT / "jobs")
    except ValueError:
        parser.error("Choose a prepared brief in jobs/")
    if len(relative.parts) != 3 or brief.name != "brief.md" or not brief.is_file():
        parser.error("Choose a prepared job's brief.md")
    if Path(args.clip).name != args.clip:
        parser.error("Supply the recording filename without a directory")
    clip = ROOT / "rawmaterial" / relative / args.clip
    if not clip.is_file():
        parser.error(f"Missing recording: {clip}")
    dest = ROOT / "outputvid" / relative / "draft.mp4"
    if dest.exists():
        parser.error("draft.mp4 exists. Rename it to keep that version before rendering again.")
    try:
        with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
            preview = Path(temp) / "preview.mp4"
            subprocess.run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-i", str(clip),
                "-map", "0:v:0", "-map", "0:a:0?", "-vf",
                "scale=720:1280:force_original_aspect_ratio=decrease:force_divisible_by=2,"
                "pad=720:1280:(ow-iw)/2:(oh-ih)/2,setsar=1",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                "-movflags", "+faststart", str(preview)
            ], check=True)
            os.link(preview, dest)
        print(dest.relative_to(ROOT))
    except (OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Draft render failed: {exc}\n")


if __name__ == "__main__":
    main()
