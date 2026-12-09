"""Render a narrated storyboard beside its Short job's other exports."""

import argparse
import json
import math
import os
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

from short_visuals import SIZE, draw_frame, load_artwork, select_fonts


ROOT = Path(__file__).resolve().parent
FPS = 30
SAMPLE_RATE = 24000
EXPORT_SAMPLE_RATE = 48000
SAMPLES_PER_FRAME = SAMPLE_RATE // FPS
MAX_FRAMES = 180 * FPS
DEFAULT_VOICES = {"en": ("af_heart", "en-us"), "hi": ("hf_alpha", "hi")}


def read_narration(scene, beat, synthesize, raw_dir, first_in_scene):
    if beat.get("audio"):
        asset = (raw_dir / beat["audio"]).resolve()
        if not asset.is_relative_to(raw_dir.resolve()) or not asset.is_file():
            raise ValueError(f"Narration file is missing from the job's rawmaterial directory: {beat['audio']}")
        samples = subprocess.check_output([
            "ffmpeg", "-v", "error", "-nostdin", "-i", str(asset), "-vn", "-ac", "1",
            "-ar", str(SAMPLE_RATE), "-f", "f32le", "-"
        ])
        audio = np.frombuffer(samples, dtype="<f4")
    else:
        audio, rate = synthesize(beat.get("spoken", beat["caption"]))
        if rate != SAMPLE_RATE:
            raise ValueError(f"Unexpected narration sample rate {rate} for {scene['headline']!r}")
    if not np.isfinite(audio).all():
        raise ValueError(f"Narration contains invalid samples: {beat['caption']}")
    audible = np.flatnonzero(np.abs(audio) > 0.007)
    if not len(audible):
        raise ValueError(f"No audible narration for {beat['caption']!r}")
    start = max(0, audible[0] - int(SAMPLE_RATE * 0.045))
    end = min(len(audio), audible[-1] + int(SAMPLE_RATE * 0.075))
    voice = audio[start:end]
    after = 0.27 if beat is scene["beats"][-1] else 0.13
    before = int(SAMPLE_RATE * (0.14 if first_in_scene else 0.0))
    frames = math.ceil((before + len(voice) + SAMPLE_RATE * after) / SAMPLES_PER_FRAME)
    return frames, np.pad(voice, (before, frames * SAMPLES_PER_FRAME - len(voice) - before))


def prepare_narration(story, raw_dir, model_dir, wav_path):
    voice, language = DEFAULT_VOICES[story["language"]]
    voice = story.get("voice", voice)
    synth = None

    def synthesize(text):
        nonlocal synth
        if synth is None:
            from kokoro_onnx import Kokoro

            model = model_dir / "kokoro-v1.0.int8.onnx"
            bank = model_dir / "voices-v1.0.bin"
            if not model.is_file() or not bank.is_file():
                raise ValueError(f"Kokoro files are missing from {model_dir}. See README for setup.")
            synth = Kokoro(str(model), str(bank))
        return synth.create(text, voice=voice, lang=language, speed=story.get("voice_speed", 1.0))

    timeline = []
    total_frames = 0
    with wave.open(str(wav_path), "wb") as wav:
        wav.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        for scene in story["scenes"]:
            for index, beat in enumerate(scene["beats"]):
                first_in_scene = index == 0
                frames, samples = read_narration(scene, beat, synthesize, raw_dir, first_in_scene)
                total_frames += frames
                if total_frames > MAX_FRAMES:
                    raise ValueError("Narration exceeds the three-minute Shorts limit.")
                wav.writeframes((np.clip(samples, -1.0, 1.0) * 32767).astype("<i2").tobytes())
                timeline.append((scene, beat, frames, first_in_scene))
    if not total_frames:
        raise ValueError("The storyboard needs at least one narrated beat.")
    return timeline, total_frames


def encode_video(story, timeline, fonts, artwork, narration, output):
    width, height = SIZE
    audio_samples = sum(frames for _, _, frames, _ in timeline) * EXPORT_SAMPLE_RATE // FPS
    audio_filter = (
        "aformat=channel_layouts=stereo,highpass=f=65,loudnorm=I=-16:TP=-1.5:LRA=7,"
        f"aresample={EXPORT_SAMPLE_RATE},apad=whole_len={audio_samples},atrim=end_sample={audio_samples},"
        "asetpts=N/SR/TB"
    )
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
        "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{width}x{height}",
        "-framerate", str(FPS), "-i", "pipe:0", "-i", str(narration),
        "-map", "0:v:0", "-map", "1:a:0",
        "-vf", "scale=out_color_matrix=bt709,format=yuv420p",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-profile:v", "high",
        "-g", "30", "-bf", "2", "-colorspace", "bt709", "-color_primaries", "bt709",
        "-color_trc", "bt709", "-color_range", "tv",
        "-af", audio_filter,
        "-c:a", "aac", "-b:a", "192k", "-ar", str(EXPORT_SAMPLE_RATE), "-ac", "2",
        "-movie_timescale", str(EXPORT_SAMPLE_RATE), "-movflags", "+faststart", str(output),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as ffmpeg:
        try:
            for scene, beat, frames, first_in_scene in timeline:
                transition = min(8, frames) if first_in_scene else 0
                animated = "animate_count" in beat
                for frame in range(transition):
                    ease = (1 - frame / transition) ** 2
                    progress = frame / max(1, frames - 1) if animated else 1.0
                    image = draw_frame(story, scene, beat, fonts, artwork, round(44 * ease), progress)
                    ffmpeg.stdin.write(image.tobytes())
                if frames > transition:
                    if animated:
                        for frame in range(transition, frames):
                            progress = frame / max(1, frames - 1)
                            image = draw_frame(story, scene, beat, fonts, artwork, 0, progress)
                            ffmpeg.stdin.write(image.tobytes())
                    else:
                        frame_data = draw_frame(story, scene, beat, fonts, artwork).tobytes()
                        for _ in range(frames - transition):
                            ffmpeg.stdin.write(frame_data)
        finally:
            ffmpeg.stdin.close()
        if ffmpeg.wait():
            raise RuntimeError("FFmpeg could not encode the Short.")


def verify_export(output, expected_frames):
    result = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(output)
    ], text=True)
    info = json.loads(result)
    video, audio = info["streams"]
    if (video["codec_name"], video["width"], video["height"], video["pix_fmt"],
            video["avg_frame_rate"], int(video["nb_frames"])) != (
            "h264", *SIZE, "yuv420p", f"{FPS}/1", expected_frames):
        raise ValueError("Unexpected video encoding, dimensions, or frame count.")
    if (audio["codec_name"], int(audio["sample_rate"]), audio["channels"]) != ("aac", EXPORT_SAMPLE_RATE, 2):
        raise ValueError("Unexpected audio encoding or sample rate.")
    duration = float(info["format"]["duration"])
    expected = expected_frames / FPS
    if any(abs(actual - expected) > 0.05 for actual in (duration, float(video["duration"]), float(audio["duration"]))):
        raise ValueError(f"Export duration does not match the storyboard's {expected:.2f} seconds.")
    subprocess.run([
        "ffmpeg", "-v", "error", "-xerror", "-nostdin", "-i", str(output), "-f", "null", "-"
    ], check=True)
    return duration


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("storyboard", type=Path, help="A jobs/<channel>/<date>/<idea>/storyboard.json file")
    parser.add_argument("--model-dir", type=Path, default=ROOT / ".video-models")
    parser.add_argument("--font-dir", type=Path, help="Optional directory containing regular.ttf, bold.ttf, and mono.ttf")
    parser.add_argument("--output", type=Path, help="Optional path for a separate MP4 revision")
    args = parser.parse_args()
    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            parser.error(f"{tool} is required. See README for installation.")
    try:
        storyboard = args.storyboard.resolve()
        relative = storyboard.parent.relative_to(ROOT / "jobs")
        if len(relative.parts) != 3 or storyboard.name != "storyboard.json":
            raise ValueError("Supply a prepared job's storyboard.json.")
        final = args.output or ROOT / "outputvid" / relative / "final.mp4"
        if final.suffix.lower() != ".mp4":
            raise ValueError("Provide an .mp4 output path.")
        if final.exists():
            raise FileExistsError(f"{final} already exists. Use --output for another revision.")
        story = json.loads(storyboard.read_text(encoding="utf-8"))
        fonts = select_fonts(story["language"], args.font_dir)
        raw_dir = ROOT / "rawmaterial" / relative
        artwork = load_artwork(story, raw_dir)
        final.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".short-render-", dir=final.parent) as temp:
            narration = Path(temp) / "narration.wav"
            timeline, frames = prepare_narration(story, raw_dir, args.model_dir, narration)
            output = Path(temp) / "short.mp4"
            encode_video(story, timeline, fonts, artwork, narration, output)
            duration = verify_export(output, frames)
            os.link(output, final)
        print(f"{final} ({duration:.2f} seconds, {SIZE[0]} × {SIZE[1]}, {FPS} fps)")
    except (ValueError, KeyError, OSError, RuntimeError, ImportError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Short render failed: {error}\n")


if __name__ == "__main__":
    main()
