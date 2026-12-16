"""Render a high-retention narrated Short beside its job's other exports."""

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

from editorial_visuals import (
    draw_kinetic_caption,
    is_editorial_story,
    render_editorial_scene_base,
    resolve_editorial_artwork,
)
from short_visuals import SIZE, draw_frame, load_artwork, select_fonts

ROOT = Path(__file__).resolve().parent
FPS = 30
SAMPLE_RATE = 24000
EXPORT_SAMPLE_RATE = 48000
SAMPLES_PER_FRAME = SAMPLE_RATE // FPS
MAX_FRAMES = 180 * FPS
DEFAULT_BLENDS = {
    "en": ({"am_michael": 0.60, "am_adam": 0.40}, 1.10, "en-us"),
    "en-us": ({"am_michael": 0.60, "am_adam": 0.40}, 1.10, "en-us"),
    "hi": ({"hm_omega": 0.55, "hm_psi": 0.45}, 1.08, "hi"),
}
DEFAULT_REFS = [
    "rawmaterial/kaustubh-mani/2026-12-10/chidori-walkthrough/voice-adaptation/reference-0.wav",
    "rawmaterial/kaustubh-mani/2026-12-10/chidori-walkthrough/voice-adaptation/reference-1.wav",
    "rawmaterial/kaustubh-mani/2026-12-10/chidori-walkthrough/voice-adaptation/reference-2.wav",
]


def _slice_subclip(raw: np.ndarray, start_s: float, end_s: float, pad_l: float = 0.04, pad_r: float = 0.05) -> np.ndarray:
    a = max(0, int((start_s - pad_l) * SAMPLE_RATE))
    b = min(len(raw), int((end_s + pad_r) * SAMPLE_RATE))
    chunk = raw[a:b].copy()
    fade = min(len(chunk) // 4, int(0.018 * SAMPLE_RATE))
    if fade > 0:
        chunk[:fade] *= np.linspace(0.0, 1.0, fade)
        chunk[-fade:] *= np.linspace(1.0, 0.0, fade)
    return chunk


def _load_clean_creator_source(story: dict, raw_dir: Path, tmp_dir: Path) -> np.ndarray | None:
    rel = story.get("raw_audio")
    if not rel:
        return None
    src = (raw_dir / rel) if (raw_dir / rel).is_file() else (ROOT / rel)
    src = src.resolve()
    if not src.is_relative_to(ROOT.resolve()) or not src.is_file():
        raise ValueError(f"Creator raw_audio file missing: {rel}")
    clean = tmp_dir / "clean_source.wav"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-i", str(src),
        "-af", "highpass=f=80,afftdn=nf=-30,equalizer=f=220:t=q:w=1.2:g=1.8,equalizer=f=3200:t=q:w=1.4:g=2.3,"
               "acompressor=threshold=-28dB:ratio=2.8:attack=10:release=120",
        "-ar", str(SAMPLE_RATE), "-ac", "1", str(clean),
    ], check=True)
    with wave.open(str(clean), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32767.0


def _convert_openvoice(raw_paths: list[Path], conv_dir: Path, tau: float, ref_paths: list[str]) -> None:
    ov_py = ROOT / ".video-models/openvoice-v2/venv/bin/python"
    ov_src = ROOT / ".video-models/openvoice-v2/source"
    ckpt = ROOT / ".video-models/openvoice-v2/checkpoint.pth"
    cfg = ROOT / ".video-models/openvoice-v2/config.json"
    refs = [str((ROOT / r).resolve()) for r in ref_paths if (ROOT / r).is_file()]
    if not (ov_py.is_file() and ov_src.is_dir() and ckpt.is_file() and refs):
        raise ValueError("OpenVoice v2 assets or reference WAVs are missing.")
    conv_dir.mkdir(parents=True, exist_ok=True)
    script = f"""
import math, torch, soundfile as sf, numpy as np
from pathlib import Path
from scipy.signal import resample_poly
from openvoice.api import ToneColorConverter

RATE, CTX, TAU = 24000, round(0.15 * 24000), {tau}
c = ToneColorConverter({str(cfg)!r}, device="cpu")
c.load_ckpt({str(ckpt)!r})
raws = sorted(Path({str(raw_paths[0].parent)!r}).glob("tts_*.wav"))
with torch.inference_mode():
    tgt = c.extract_se({refs!r})
    src = c.extract_se([str(r) for r in raws])
    for r in raws:
        orig, _ = sf.read(r, dtype="float32")
        pad = r.with_name("pad_" + r.name)
        sf.write(pad, np.pad(orig, CTX), RATE)
        conv = c.convert(str(pad), src, tgt, tau=TAU)
        mr = c.hps.data.sampling_rate
        g = math.gcd(mr, RATE)
        conv = resample_poly(conv, RATE // g, mr // g)[CTX:CTX + len(orig)]
        gain = min(np.sqrt(np.mean(orig**2)) / max(1e-6, np.sqrt(np.mean(conv**2))), 0.95 / max(1e-6, np.max(np.abs(conv))))
        conv *= gain
        fade = np.linspace(0, 1, RATE // 100)
        conv[:len(fade)] *= fade
        conv[-len(fade):] *= fade[::-1]
        sf.write(Path({str(conv_dir)!r}) / r.name, conv, RATE, subtype="PCM_16")
"""
    subprocess.run([str(ov_py), "-c", script],
                   env={"PYTHONPATH": str(ov_src), "PATH": os.environ.get("PATH", "/usr/bin:/bin:/opt/homebrew/bin")},
                   check=True)


def _finalize_beat_audio(audio: np.ndarray, scene: dict, beat: dict, first_in_scene: bool) -> tuple[int, np.ndarray]:
    if not np.isfinite(audio).all():
        raise ValueError(f"Narration contains invalid samples: {beat['caption']}")
    audible = np.flatnonzero(np.abs(audio) > 0.007)
    if not len(audible):
        raise ValueError(f"No audible narration for {beat['caption']!r}")
    start = max(0, audible[0] - int(SAMPLE_RATE * 0.04))
    end = min(len(audio), audible[-1] + int(SAMPLE_RATE * 0.06))
    voice = audio[start:end]
    after = 0.22 if beat is scene["beats"][-1] else 0.10
    before = int(SAMPLE_RATE * (0.11 if first_in_scene else 0.0))
    frames = math.ceil((before + len(voice) + SAMPLE_RATE * after) / SAMPLES_PER_FRAME)
    return frames, np.pad(voice, (before, frames * SAMPLES_PER_FRAME - len(voice) - before))


def prepare_narration(story, raw_dir, model_dir, wav_path, tmp_dir):
    """Build tight, normalized beat audio via creator clips, WAV overrides, or blended TTS + optional OpenVoice."""
    default_blend, default_speed, kokoro_lang = DEFAULT_BLENDS[story["language"]]
    speed = story.get("voice_speed", default_speed)
    creator_raw = _load_clean_creator_source(story, raw_dir, tmp_dir)
    flat = [(sc, bt, idx == 0) for sc in story["scenes"] for idx, bt in enumerate(sc["beats"])]
    per_beat: list[np.ndarray | None] = [None] * len(flat)
    tts_indices: list[tuple[int, Path]] = []
    synth = None

    def get_kokoro():
        nonlocal synth
        if synth is None:
            from kokoro_onnx import Kokoro
            model, bank = model_dir / "kokoro-v1.0.int8.onnx", model_dir / "voices-v1.0.bin"
            if not model.is_file() or not bank.is_file():
                raise ValueError(f"Kokoro files are missing from {model_dir}. See README for setup.")
            kok = Kokoro(str(model), str(bank))
            if "voice" in story:
                style = kok.get_voice_style(story["voice"])
            else:
                blend = story.get("voice_blend", default_blend)
                style = sum(w * kok.get_voice_style(name) for name, w in blend.items())
            synth = (kok, style)
        return synth

    for i, (scene, beat, _first) in enumerate(flat):
        if beat.get("clips") and creator_raw is not None:
            parts = []
            for start_s, end_s, gap_after in beat["clips"]:
                parts.append(_slice_subclip(creator_raw, start_s, end_s))
                if gap_after > 0:
                    parts.append(np.zeros(int(gap_after * SAMPLE_RATE), dtype=np.float32))
            per_beat[i] = np.concatenate(parts)
        elif beat.get("audio"):
            asset = (raw_dir / beat["audio"]).resolve()
            if not asset.is_relative_to(raw_dir.resolve()) or not asset.is_file():
                raise ValueError(f"Narration file missing from rawmaterial: {beat['audio']}")
            raw_bytes = subprocess.check_output([
                "ffmpeg", "-v", "error", "-nostdin", "-i", str(asset), "-vn", "-ac", "1",
                "-ar", str(SAMPLE_RATE), "-f", "f32le", "-",
            ])
            per_beat[i] = np.frombuffer(raw_bytes, dtype="<f4")
        else:
            kok, style = get_kokoro()
            samples, rate = kok.create(beat.get("spoken", beat["caption"]), voice=style, lang=kokoro_lang, speed=speed)
            if rate != SAMPLE_RATE:
                raise ValueError(f"Unexpected narration sample rate {rate}")
            p = tmp_dir / f"tts_{i:02d}.wav"
            with wave.open(str(p), "wb") as w:
                w.setparams((1, 2, sr := SAMPLE_RATE, 0, "NONE", "not compressed"))
                w.writeframes((np.clip(samples, -1.0, 1.0) * 32767).astype("<i2").tobytes())
            per_beat[i] = np.asarray(samples, dtype=np.float32)
            tts_indices.append((i, p))

    tau = story.get("openvoice_tau")
    if tts_indices and tau is not None and float(tau) > 0:
        conv_dir = tmp_dir / "conv"
        _convert_openvoice([p for _, p in tts_indices], conv_dir, float(tau), story.get("voice_refs", DEFAULT_REFS))
        for i, p in tts_indices:
            with wave.open(str(conv_dir / p.name), "rb") as w:
                per_beat[i] = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32767.0

    timeline, total_frames = [], 0
    with wave.open(str(wav_path), "wb") as wav:
        wav.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        for i, (scene, beat, first_in_scene) in enumerate(flat):
            audio = per_beat[i]
            if beat.get("clips"):
                voice = audio
                before = int(SAMPLE_RATE * (0.11 if first_in_scene else 0.0))
                after = 0.22 if beat is scene["beats"][-1] else 0.12
                frames = math.ceil((before + len(voice) + SAMPLE_RATE * after) / SAMPLES_PER_FRAME)
                samples = np.pad(voice, (before, frames * SAMPLES_PER_FRAME - len(voice) - before))
            else:
                frames, samples = _finalize_beat_audio(audio, scene, beat, first_in_scene)
            total_frames += frames
            if total_frames > MAX_FRAMES:
                raise ValueError("Narration exceeds the three-minute Shorts limit.")
            wav.writeframes((np.clip(samples, -1.0, 1.0) * 32767).astype("<i2").tobytes())
            timeline.append((scene, beat, frames, first_in_scene))
    if not total_frames:
        raise ValueError("The storyboard needs at least one narrated beat.")
    return timeline, total_frames


def encode_video(story, timeline, total_frames, fonts, artwork, narration, output):
    """Encode 1080x1920 H.264/AAC video using editorial kinetic or legacy card rendering."""
    width, height = SIZE
    editorial = is_editorial_story(story)
    audio_samples = total_frames * EXPORT_SAMPLE_RATE // FPS
    eq_chain = "" if story.get("raw_audio") else (
        "equalizer=f=220:t=q:w=1.2:g=1.8,equalizer=f=3200:t=q:w=1.4:g=2.2,"
        "acompressor=threshold=-18dB:ratio=2.5:attack=15:release=120,"
    )
    audio_filter = (
        f"aformat=channel_layouts=stereo,highpass=f=80,{eq_chain}loudnorm=I=-16:TP=-1.5:LRA=7,"
        f"aresample={EXPORT_SAMPLE_RATE},apad=whole_len={audio_samples},atrim=end_sample={audio_samples},asetpts=N/SR/TB"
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
    scene_cache = {}
    global_frame = 0
    with subprocess.Popen(command, stdin=subprocess.PIPE) as ffmpeg:
        try:
            for scene, beat, frames, first_in_scene in timeline:
                if editorial:
                    key = id(scene)
                    if key not in scene_cache:
                        scene_cache[key] = render_editorial_scene_base(story, scene, fonts, artwork)
                    base = scene_cache[key]
                    dark = scene.get("kind") == "crimson_hook"
                    for fidx in range(frames):
                        beat_prog = fidx / max(1, frames - 1)
                        tot_prog = global_frame / max(1, total_frames - 1)
                        image = draw_kinetic_caption(base, beat["caption"], beat_prog, tot_prog, fonts, dark=dark)
                        ffmpeg.stdin.write(image.tobytes())
                        global_frame += 1
                    continue

                transition = min(8, frames) if first_in_scene else 0
                animated = "animate_count" in beat
                for frame in range(transition):
                    ease = (1 - frame / transition) ** 2
                    progress = frame / max(1, frames - 1) if animated else 1.0
                    ffmpeg.stdin.write(draw_frame(story, scene, beat, fonts, artwork, round(44 * ease), progress).tobytes())
                if frames > transition:
                    if animated:
                        for frame in range(transition, frames):
                            progress = frame / max(1, frames - 1)
                            ffmpeg.stdin.write(draw_frame(story, scene, beat, fonts, artwork, 0, progress).tobytes())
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
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-i", str(output), "-f", "null", "-"], check=True)
    return duration


def render_previews(story, fonts, artwork, preview_dir: Path) -> None:
    """Save one midpoint frame per beat for fast layout/font inspection before full encoding."""
    preview_dir.mkdir(parents=True, exist_ok=True)
    editorial = is_editorial_story(story)
    flat = [(sc, bt) for sc in story["scenes"] for bt in sc["beats"]]
    for idx, (scene, beat) in enumerate(flat, 1):
        if editorial:
            base = render_editorial_scene_base(story, scene, fonts, artwork)
            img = draw_kinetic_caption(base, beat["caption"], 0.45, idx / max(1, len(flat)),
                                       fonts, dark=scene.get("kind") == "crimson_hook")
        else:
            img = draw_frame(story, scene, beat, fonts, artwork)
        out = preview_dir / f"preview_{idx:02d}.png"
        img.save(out)
        print("Saved preview:", out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("storyboard", type=Path, help="A jobs/<channel>/<date>/<idea>/storyboard.json file")
    parser.add_argument("--model-dir", type=Path, default=ROOT / ".video-models")
    parser.add_argument("--font-dir", type=Path, help="Optional directory containing regular.ttf, bold.ttf, and mono.ttf")
    parser.add_argument("--output", type=Path, help="Optional path for a separate MP4 revision")
    parser.add_argument("--preview", type=Path, help="Render one midpoint PNG per beat into this folder and exit")
    args = parser.parse_args()
    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            parser.error(f"{tool} is required. See README for installation.")
    try:
        storyboard = args.storyboard.resolve()
        relative = storyboard.parent.relative_to(ROOT / "jobs")
        if len(relative.parts) != 3 or storyboard.name != "storyboard.json":
            raise ValueError("Supply a prepared job's storyboard.json.")
        story = json.loads(storyboard.read_text(encoding="utf-8"))
        lang_key = "hi" if story["language"] == "hi" else "en"
        fonts = select_fonts(lang_key, args.font_dir)
        raw_dir = ROOT / "rawmaterial" / relative
        artwork = resolve_editorial_artwork(story, ROOT, raw_dir) if is_editorial_story(story) else load_artwork(story, raw_dir)
        if args.preview:
            render_previews(story, fonts, artwork, args.preview)
            return
        final = args.output or ROOT / "outputvid" / relative / "final.mp4"
        if final.suffix.lower() != ".mp4":
            raise ValueError("Provide an .mp4 output path.")
        if final.exists():
            raise FileExistsError(f"{final} already exists. Use --output for another revision.")
        final.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".short-render-", dir=final.parent) as temp:
            tmp_dir = Path(temp)
            narration = tmp_dir / "narration.wav"
            timeline, frames = prepare_narration(story, raw_dir, args.model_dir, narration, tmp_dir)
            output = tmp_dir / "short.mp4"
            encode_video(story, timeline, frames, fonts, artwork, narration, output)
            duration = verify_export(output, frames)
            os.link(output, final)
        print(f"{final} ({duration:.2f} seconds, {SIZE[0]} × {SIZE[1]}, {FPS} fps)")
    except (ValueError, KeyError, OSError, RuntimeError, ImportError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Short render failed: {error}\n")


if __name__ == "__main__":
    main()
