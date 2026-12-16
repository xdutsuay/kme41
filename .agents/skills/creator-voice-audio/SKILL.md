---
name: creator-voice-audio
description: >-
  Retention-focused audio pipeline for kme41 Shorts, covering both creator
  voice cleanup/gap-tightening (v3) and blended Kokoro + OpenVoice v2 synthesis
  (v2), plus -16 LUFS broadcast mastering. Use whenever producing or tuning
  narration for any Hindi or English video.
---

# Creator Voice & Retention Audio Pipeline (`kme41`)

Dead air and monotone TTS drop Shorts swipe-away rates in the first 3 seconds. Every Short must use tight pacing and warm vocal mastering.

## 1. Path A — Creator's Own Recording (`raw_audio` + `"clips"` in `render_short.py`)

When the user supplies a voice recording (`.m4a`, `.wav`, `.mp3`):
1. Store the raw audio in `rawmaterial/<channel>/<date>/<idea>/creator_voice_raw.<ext>`.
2. Measure exact loudness and silence runs using `ffprobe`, `volumedetect`, and `20 ms` RMS speech segmentation on a pre-cleaned WAV (`highpass=f=80,afftdn=nf=-30,equalizer=f=220:t=q:w=1.2:g=1.8,equalizer=f=3200:t=q:w=1.4:g=2.3,acompressor=threshold=-28dB:ratio=2.8:attack=10:release=120`).
3. Map `"clips": [[start_s, end_s, gap_after], ...]` per beat in `storyboard.json`:
   - Trim leading/trailing dead air to `0.10–0.12s`.
   - Cut mid-sentence hesitation pauses (`> 0.5s`) down to `0.06–0.12s` and inter-phrase pauses down to `0.10–0.22s` (keeping `~0.24s` only for intentional comedic/lyrical beats).
   - Keep `>= 0.05s` right padding on quiet Hindi/English trailing words (`"देती है"`, `"देता है"`, `"लेते हैं"`) so endings are never clipped; `render_short.py` applies `18 ms` zero-cross fades automatically.
4. Before finishing, extract boundary slices or the full rendered WAV via `ffmpeg` and listen directly with `read_file` to confirm zero clipped consonants or clicks.

## 2. Path B — Blended TTS + Creator Timbre (`v2` Default in `render_short.py`)

When synthesizing speech in `render_short.py`:
- **Hindi (`language: "hi"`):** Defaults to `"voice_blend": {"hm_omega": 0.55, "hm_psi": 0.45}` at `voice_speed: 1.08`. Spell English tech terms phonetically in Devanagari inside `"spoken"` (`"सोलर रेडिएशन"`, `"बिट फ्लिप"`, `"ईसीसी मेमोरी"`) while keeping clean code/English spelling inside `"caption"`.
- **English (`language: "en"` / `"en-us"`):** Defaults to `"voice_blend": {"am_michael": 0.60, "am_adam": 0.40}` at `voice_speed: 1.10`.
- **Creator Voice Adaptation:** Add `"openvoice_tau": 0.35` to convert blended TTS beats onto `reference-{0,1,2}.wav` via `.video-models/openvoice-v2/`.

## 3. Broadcast Mastering Targets (`render_short.py`)

- Target pacing padding: `before=0.11s`, intra-scene `after=0.10s`, scene-end `after=0.22s`.
- Final FFmpeg audio chain enforces `highpass=f=80`, `220 Hz` body warmth, `3.2 kHz` clarity, `2.5:1` gentle compression, and `loudnorm=I=-16:TP=-1.5:LRA=7` at `48 kHz` stereo AAC (`192 kb/s`).
- Verify `volumedetect` shows `mean_volume` near `-19 to -16 dB` with peak headroom (`max_volume <= -1.0 dB`).
