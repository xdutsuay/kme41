---
name: high-retention-shorts
description: >-
  Retention-first visual layout, pacing, and adaptive-debunk production workflow
  for vertical YouTube Shorts in kme41. Use whenever scripting, designing
  storyboards, illustrating diagrams, or rendering Shorts to maximize 0-3s hook
  hold and completion rate.
---

# High-Retention Shorts Production (`kme41`)

Follow this checklist whenever creating a new Short in `/Users/nehatiwari/kme41` so both visuals and pacing optimize viewer attention from second zero.

## 1. Visual Architecture (`editorial_visuals.py` + `render_short.py`)

Prefer the editorial layout (`"layout": "editorial"` in `storyboard.json`) over static single-card decks:

1. **0–3s Pattern-Interrupt Hook (`kind: "crimson_hook"`):**
   - High-contrast crimson striped canvas with `headline` (short accent line in yellow), giant `3D` hero callout (`stat_big`, e.g. `0 -> 1`, `45% OFF?`), bordered dark pill (`stat_label`), and tilted white proof card (`card_tag`, `card_title`, `card_sub`).
   - Never start with `"Hey guys"` or slow logo intros; land the tension or claim in frame 1.
2. **Visual Pattern Interrupts Every 4–9 Seconds:**
   - **Multi-item rankings / debunks (`kind: "tool_card"`):** Use a persistent `"tools_bar"` switcher pill row (`active_tool: 0..3`) at top, a dark claim banner (`claim_title`), wrapped red failure pills (`red_rows`), and a green actionable fix card (`green_title`, `green_rows`).
   - **Concepts / Flows / Proofs (`kind: "framed_art"`):** Place custom SVG→PNG technical diagrams (rendered clean via `rsvg-convert` / `cairosvg` or Pillow into `rawmaterial/<channel>/<date>/<idea>/`) inside a shadowed dark macOS window (`frame_title`) + green takeaway badge (`badge`).
   - **Closing Resolution & CTA (`kind: "compare_verdict"`):** Big `3D` hero word (`ECC`, `BUILD`), strikethrough red pill (`lose_pill`), and bold green takeaway/follow pill (`win_pill`).
3. **Top Retention Bar & Kinetic Captions:**
   - `render_short.py` renders a continuous top progress bar (`0% -> 100%`) and word-by-word active orange/rust pill highlights (`draw_kinetic_caption`) across every frame, keeping eyes locked above YouTube Shorts bottom UI overlays.

## 2. Adaptive Debunk & Storytelling Formula

When responding to a trend, video, or claim:
- **Steelman first:** Acknowledge what makes the tool/idea appealing in toy demos (avoid angry/direct attacks).
- **Show concrete failure modes:** Contrast toy demos against real engineering stress (multi-repo workspaces, large codebases, hook/node token overhead, harness/LLM staleness, routing friction).
- **Earn the takeaway:** End with a clear principle + builder CTA (e.g., *"Follow to understand AI from someone who has built AI tools from scratch"*).

## 3. Fast Visual QA & Delivery Steps

1. Inspect layout before full encoding:
   ```sh
   .venv-video/bin/python render_short.py jobs/<channel>/<date>/<idea>/storyboard.json --preview /tmp/preview_<idea>
   ```
   Open every generated PNG via `read_file` to verify zero wrapping overflows, Devanagari `libraqm` shaping, and margin balance.
2. Render final MP4:
   ```sh
   .venv-video/bin/python render_short.py jobs/<channel>/<date>/<idea>/storyboard.json
   ```
3. Run `ffmpeg -v error -xerror -nostdin -i <final.mp4> -f null -`, inspect extracted MP4 frames + audio via `read_file`, validate via `python3 upload.py --idea <id>`, and link a **Related video** in YouTube Studio when uploading.
