# Kaustubh Mani’s Shorts workspace

Make one original English or Hindi Short per day on the existing [Kaustubh Mani channel](https://www.youtube.com/@KaustubhMani-e4i). A second daily slot is available. The first pilot tests practical data, AI and developer-tool demos for early-career developers. The audience, language mix and topic choices are experiments.

## Git and local files

Git tracks the workflow scripts, requirements, this README, [agent instructions](AGENTS.md), and each channel's `channel.json`. Idea queues, prepared jobs, raw materials, reference videos, exports, model files, and local Python environments stay on this machine. Pilot paths in the examples refer to the local workspace.

In a fresh checkout, create `channels/kaustubh-mani/ideas.csv` with this header and add your own idea rows:

```csv
id,language,format,title,hook,demo,source
```

## Prepare a daily batch

Run these commands from this folder with Python 3.9+ and your system time zone data. The first uses today's date in the channel's configured time zone (India Standard Time). The second expands the same batch to two jobs.

```sh
python3 shorts.py
python3 shorts.py --count 2
```

For a specific day, use `python3 shorts.py --date 2026-12-10`. Each line printed points to a brief. Running again keeps existing jobs and creator edits. A smaller count leaves an already larger batch in place.

To work on a specific video, add it to the queue with its own ID and run `python3 shorts.py --idea <id> --date YYYY-MM-DD`. This prepares the named idea independently of the automatic batch size. Repeating the command returns its existing brief.

The [first pilot brief](jobs/kaustubh-mani/2026-12-09/sql-null-count/brief.md) includes a timed script and a runnable SQLite demo about how `COUNT` handles missing values.

1. **Choose ideas.** Edit `channels/kaustubh-mani/ideas.csv`. Each new job takes the first unused idea in file order. Reorder unused rows to change the pilot mix. Keep IDs stable and unique. Extend the queue when it runs low. The first two slots are a SQL demo in English and a video-editing demo in Hindi.
2. **Prepare.** Run the batch command and open the printed `brief.md`. Review the source and real result, then write the script and shot list directly or give the brief to your preferred AI writer. Replace the handoff text with the reviewed script.
3. **Record and edit.** All paths share `<channel>/<date>/<idea-id>/`. Place original screen captures and voice tracks in `rawmaterial/` under that path. Place references in the matching `referencevid/` folder. Record the source and rights for each asset in the brief. Give the brief and recordings to your preferred editor. Save the reviewed export in the matching `outputvid/` folder as `final.mp4`.
4. **Track.** Edit the job's `tracking.json` as you work. Use statuses such as `prepared`, `recorded`, `rendered`, `published` or `parked`. Record hands-on minutes separately from waiting, along with actual spend and currency. After publishing, add the public URL and publication time. Append a metrics snapshot at comparable ages, for example after seven days.

For each reference, note the link, a useful timestamp, and the technique you want to learn from. Keep those notes in the brief. When you need editable footage, prefer your local master, a YouTube Studio download of your own upload, or a licensed file supplied by the rights holder. [YouTube Studio downloads](https://support.google.com/youtube/answer/56100)

## Render a narrated Short

Install FFmpeg with `libx264` and `ffprobe` (on macOS use `brew install ffmpeg`). The Python renderer was tested with Python 3.12. Set up the project-local environment and [Kokoro voice files](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0) once:

```sh
uv venv --python 3.12 .venv-video
uv pip install --python .venv-video/bin/python -r requirements-video.txt
mkdir -p .video-models
curl -fL --retry 2 -C - -o .video-models/kokoro-v1.0.int8.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx
curl -fL --retry 2 -C - -o .video-models/voices-v1.0.bin https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
```

Render the first pilot from the workspace root:

```sh
.venv-video/bin/python render_short.py jobs/kaustubh-mani/2026-12-09/sql-null-count/storyboard.json
```

The command writes `outputvid/<channel>/<date>/<idea-id>/final.mp4` after inspecting the encoded streams and decoding the entire file. Use `--output /path/to/revision.mp4` for a separate revision. The first pilot has [YouTube upload details](jobs/kaustubh-mani/2026-12-09/sql-null-count/upload.md).

For a new Short, use the [pilot storyboard](jobs/kaustubh-mani/2026-12-09/sql-null-count/storyboard.json) as an example. Each scene defines a headline, a comparison, table or code panel, and short caption beats. `focus` highlights a zero-based comparison entry, data row or code line. Captions follow the duration of each spoken beat. Use `spoken` for pronunciation or `audio` for a recorded or externally generated narration file relative to that job's raw-media folder. Select `language` per job. For Hindi text, use a Devanagari font and Pillow with libraqm shaping. To use custom fonts, pass `--font-dir` with `regular.ttf`, `bold.ttf`, and `mono.ttf`.

The [Chidori storyboard](jobs/kaustubh-mani/2026-12-10/chidori-task/storyboard.json) adds a two-destination `diagram` and a `project` card. A diagram beat can highlight one or both routes using a list of zero-based destination indices in `focus`. A project card loads its icon from the job's raw-media folder.

For high-retention Shorts (`editorial_visuals.py`), set `"layout": "editorial"` (or use scene `"kind"` values `crimson_hook`, `tool_card`, `framed_art`, `compare_verdict`) to render 0–3s hook cards, top progress bars, and synced kinetic word-pill captions. `render_short.py` also defaults Hindi and English TTS to expressive speaker blends (`voice_blend`), supports OpenVoice v2 creator timbre adaptation (`openvoice_tau`) or gap-tightened creator recordings (`raw_audio` + beat `"clips"`), applies broadcast vocal EQ + `-16 LUFS` loudnorm, and supports `--preview <dir>` for fast layout checks before full MP4 encoding. See `.agents/skills/high-retention-shorts/SKILL.md` and `.agents/skills/creator-voice-audio/SKILL.md`.

### Tool research

- **FFmpeg and FFprobe** handle encoding, loudness normalization, and stream verification. The export is a vertical 1080 × 1920 H.264 MP4 with AAC stereo, fast start, and burned-in captions. YouTube documents the upload encoding recommendations and accepts vertical Shorts up to three minutes. [FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html) · [FFprobe](https://ffmpeg.org/ffprobe.html) · [YouTube encoding](https://support.google.com/youtube/answer/1722171) · [Shorts upload requirements](https://support.google.com/youtube/answer/12779649)
- **Pillow and Kokoro ONNX** render readable text and generate narration locally. This machine's FFmpeg build lacks the `drawtext` and `subtitles` filters, so Pillow draws captions directly into the frames. Kokoro uses Apache-licensed weights and offers English and Hindi voices. [Pillow fonts](https://pillow.readthedocs.io/en/stable/reference/ImageFont.html) · [Kokoro license and model card](https://huggingface.co/hexgrad/Kokoro-82M) · [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx)
- **Remotion and Piper** are options if you move to a React motion-graphics workflow or need a different offline voice. Check the specific Piper voice's training-data terms before using it for monetized videos. [Remotion](https://www.remotion.dev/docs/) · [Piper voice licensing](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/COMMERCIAL_USE.md)

## Render an optional recording draft

If FFmpeg with libx264 is installed, put a recording named `demo.mp4` in the job's raw folder and pass the printed brief path to the helper. For the first pilot:

```sh
python3 draft.py jobs/kaustubh-mani/2026-12-09/sql-null-count/brief.md demo.mp4
```

This writes a 720 × 1280 H.264 review draft beside the intended final export. It fits the entire input, pads the background and keeps the first audio track when present. Zoom important UI elements during capture. The editor handles cuts, captioning and any separate narration. Rename an existing draft to retain it before rendering a revision.

## Prepare and record a YouTube upload

Put the approved title and description under `## Title` and `## Description` in the job's `upload.md`. Run the handoff for the exact job:

```sh
python3 upload.py --idea chidori-inspect
```

The command prints the exact export path, channel, copy, and known language from the storyboard. It checks the video dimensions and duration using FFprobe, displays a matching saved upload when available, and suggests Private visibility. Set the audience and AI disclosure in Studio based on the actual content. For a different export, use `--file revision.mp4` and put its copy in `revision.upload.md`. Select another channel with `--channel <id>`.

If a prior attempt was interrupted, check Studio for a matching draft before sending the file again. Once Studio shows the correct video and visibility, record its 11-character ID:

```sh
python3 upload.py --idea chidori-inspect --record VIDEO_ID --visibility private
```

The receipt lives in the local `tracking.json` and is keyed by the export's SHA-256. Repeat the record command when you verify a visibility change. The command records the visibility you provide and leaves publication milestones and metrics intact. For a stale `.upload-lock`, verify no recording command is still running, then remove the empty lock directory.

## Evaluate the pilot

Append observations to the `metrics` list in each tracking file, using a consistent observation window. Example values below illustrate the format.

```json
{"age_days": 7, "engaged_views": 120, "stayed_to_watch_pct": 61.2,
 "average_percentage_viewed": 82.5, "subscribers_gained": 2}
```

Compare clips by language and topic at the same age, alongside creator minutes and spend. Once monetized, record estimated revenue and currency for the same period. Use those figures to choose the next batch and decide whether paid tools or AWS would save enough time. Analytics entry, spend tracking and publishing are manual. [YouTube Shorts analytics](https://support.google.com/youtube/answer/12220281)

For each pilot, show your own test, recording or engineering decision and explain what the viewer can learn from it. Log third-party material and permissions in the brief. YouTube reviews original contribution and may exclude repetitive or mass-produced content from monetization. [YouTube monetization policies](https://support.google.com/youtube/answer/1311392)

## Extend or recover

Change the audience hypothesis, permitted languages or formats, time zone, and daily target or maximum in `channel.json`. Add a second channel by copying the configuration and idea queue into `channels/<channel-id>/` and passing `--channel <channel-id>`. The draft helper exports vertical video. Other formats can use their own editor settings.

Prepared jobs under `jobs/` are the record of consumed idea IDs. Keep their folders and tracking files, including parked jobs. A channel lock prevents two simultaneous batches from selecting the same idea. If a process was killed, first verify no batch is running, then remove its empty `channels/<channel-id>/.batch-lock` directory with `rmdir` and rerun. Completed jobs are reused. Move the whole workspace together to keep paths portable.
