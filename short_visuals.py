"""Mobile-first panels for original narrated Shorts."""

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps, features


SIZE = (1080, 1920)
LEFT, RIGHT = 76, 902
WIDTH = RIGHT - LEFT
INK = "#182720"
PAPER = "#EAF0E6"
PANEL = "#162621"
EDGE = "#334A40"
WHITE = "#F4F8EE"
MUTED = "#ACBEB1"
MINT = "#D0FA87"

THEMES = {
    "mint": (PAPER, INK, PANEL, EDGE, "#AECF91", "#C3D2C0", "#577B4C", "#35523E", "#C8D5C8"),
    "indigo": ("#EEEDF7", "#191C32", "#191C31", "#363B5B", "#8B85F7", "#D6D2F1",
               "#6057CB", "#403878", "#DAD7EF"),
}


def select_fonts(language, font_dir):
    if language == "hi":
        if not features.check("raqm"):
            raise ValueError("Hindi rendering needs Pillow with libraqm text shaping.")
        regular = [
            "/System/Library/Fonts/Kohinoor.ttc",
            "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        ]
        bold = regular
    else:
        regular = [
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
        bold = [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
    mono = [
        "/System/Library/Fonts/Menlo.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ]
    if language == "hi":
        mono = regular + mono
    fonts = {}
    for role, candidates in (("regular", regular), ("bold", bold), ("mono", mono)):
        if font_dir:
            candidates = [font_dir / f"{role}.ttf", *candidates]
        fonts[role] = next((str(path) for path in candidates if Path(path).is_file()), None)
        if fonts[role] is None:
            raise ValueError(f"No {role} font found. Supply {role}.ttf via --font-dir.")
    return fonts


@lru_cache(maxsize=96)
def font(path, size):
    return ImageFont.truetype(path, size)


def fitted_font(draw, lines, path, maximum, size, minimum=26):
    while size >= minimum:
        selected = font(path, size)
        if all(draw.textlength(line, font=selected) <= maximum for line in lines):
            return selected
        size -= 2
    raise ValueError(f"Text is too wide for the layout: {lines!r}")


def caption_lines(draw, caption, selected):
    # Start with word boundaries, then measure the real glyph advances.
    lines = []
    for word in caption.split():
        candidate = f"{lines[-1]} {word}" if lines else word
        if lines and draw.textlength(candidate, font=selected) <= WIDTH - 64:
            lines[-1] = candidate
        else:
            lines.append(word)
    if len(lines) > 2 or any(draw.textlength(line, font=selected) > WIDTH - 64 for line in lines):
        raise ValueError(f"Split this caption into shorter beats: {caption}")
    return lines


def draw_comparison(draw, panel, focus, assets, top):
    entries = panel["entries"]
    row_height = 460 // len(entries)
    label_font = fitted_font(draw, [entry["label"] for entry in entries], assets["mono"], 540, 42)
    for index, entry in enumerate(entries):
        y = top + 104 + index * row_height
        active = index == focus
        box = (LEFT + 30, y, RIGHT - 30, y + row_height - 18)
        draw.rounded_rectangle(box, radius=22, fill="#293E33" if active else "#20332A")
        center = y + (row_height - 18) // 2
        if entry.get("detail"):
            draw.text((LEFT + 56, center - 28), entry["detail"], font=font(assets["regular"], 32),
                      fill=MUTED, anchor="lm")
            center += 25
        draw.text((LEFT + 56, center), entry["label"], font=label_font, fill=WHITE, anchor="lm")
        if entry.get("value"):
            draw.text((RIGHT - 56, y + (row_height - 18) // 2), entry["value"],
                      font=font(assets["bold"], 124), fill=MINT if active else WHITE, anchor="rm")


def draw_table(draw, panel, focus, assets, top):
    headers, rows = panel["headers"], panel["rows"]
    columns = len(headers)
    column_width = (WIDTH - 120) // columns
    values = [str(cell) for row in [headers, *rows] for cell in row]
    selected = fitted_font(draw, values, assets["mono"], column_width - 12, 40)
    row_height = min(108, 420 // (len(rows) + 1))
    for index, row in enumerate([headers, *rows]):
        y = top + 114 + index * row_height
        highlighted = index == focus + 1 if focus is not None else False
        if index:
            draw.rounded_rectangle((LEFT + 30, y, RIGHT - 30, y + row_height - 10),
                                   radius=18, fill="#30473A" if highlighted else "#20332A")
        for column, cell in enumerate(row):
            draw.text((LEFT + 58 + column * column_width, y + (row_height - 10) // 2), str(cell),
                      font=selected, fill=MINT if highlighted and column else WHITE if index else MUTED,
                      anchor="lm")


def draw_code(draw, panel, focus, assets, top):
    lines = panel["lines"]
    selected = fitted_font(draw, lines, assets["mono"], WIDTH - 112, 39)
    step = min(74, 365 // len(lines))
    for index, line in enumerate(lines):
        y = top + 124 + index * step
        active = index == focus
        if active:
            draw.rounded_rectangle((LEFT + 29, y - 12, RIGHT - 30, y + step - 16), radius=13,
                                   fill="#30473A")
        draw.text((LEFT + 55, y), line, font=selected, fill=MINT if active else WHITE, anchor="lt")
    if focus is not None:
        draw.text((LEFT + 58, top + 520), panel.get("note", ""), font=font(assets["regular"], 32),
                  fill=MUTED, anchor="lt")


def draw_diagram(draw, panel, focus, assets, top):
    node = panel["node"]
    destinations = panel["destinations"]
    if len(destinations) != 2:
        raise ValueError("A diagram panel needs two destinations.")
    focus = focus or []
    center = (LEFT + RIGHT) // 2
    node_box = (center - 267, top + 123, center + 267, top + 278)
    branch_y = top + 407
    box_width = (WIDTH - 84) // 2
    centers = [LEFT + 31 + box_width // 2, RIGHT - 31 - box_width // 2]
    active_color = "#B8BAFF"
    draw.line((center, node_box[3], center, top + 336), fill=active_color if focus else "#545B83", width=5)
    for index, (destination, target_x) in enumerate(zip(destinations, centers)):
        active = index in focus
        color = active_color if active else "#545B83"
        draw.line([(center, top + 336), (target_x, top + 336), (target_x, branch_y)], fill=color, width=5)
        box = (target_x - box_width // 2, branch_y, target_x + box_width // 2, top + 560)
        draw.rounded_rectangle(box, radius=18, fill="#34365E" if active else "#23263D",
                               outline=color, width=2)
        label_font = fitted_font(draw, [destination["label"]], assets["bold"], box_width - 32, 44)
        detail_font = fitted_font(draw, [destination["detail"]], assets["regular"], box_width - 30, 32)
        draw.text((target_x, branch_y + 29), destination["label"], font=label_font, fill=WHITE, anchor="mt")
        draw.text((target_x, branch_y + 91), destination["detail"], font=detail_font,
                  fill=active_color if active else "#C2C4DE", anchor="mt")

    draw.rounded_rectangle(node_box, radius=22, fill="#292D4B", outline="#6D70A0", width=2)
    label_font = fitted_font(draw, [node["label"]], assets["bold"], 500, 43)
    detail_font = fitted_font(draw, [node["detail"]], assets["regular"], 500, 32)
    draw.text((center, top + 154), node["label"], font=label_font, fill=WHITE, anchor="mt")
    draw.text((center, top + 214), node["detail"], font=detail_font, fill="#CED0EA", anchor="mt")


def draw_project(image, draw, panel, assets, artwork, top):
    center = (LEFT + RIGHT) // 2
    icon = artwork[panel["icon"]]
    image.paste(icon, (center - icon.width // 2, top + 125), icon)
    title = fitted_font(draw, [panel["title"]], assets["bold"], WIDTH - 68, 45)
    detail = fitted_font(draw, [panel["detail"]], assets["mono"], WIDTH - 68, 34)
    draw.text((center, top + 421), panel["title"], font=title, fill=WHITE, anchor="mt")
    draw.text((center, top + 501), panel["detail"], font=detail, fill="#BABDF6", anchor="mt")


def load_artwork(story, raw_dir):
    """Load and validate project icons and UI screenshots from rawmaterial."""
    icons = {scene["panel"]["icon"] for scene in story["scenes"] if scene["panel"]["kind"] == "project"}
    screens = set()
    for scene in story["scenes"]:
        if scene["panel"].get("image"):
            screens.add(scene["panel"]["image"])
        for beat in scene.get("beats", []):
            if beat.get("image"):
                screens.add(beat["image"])
    artwork = {}
    for kind, names in (("icon", icons), ("screen", screens)):
        for name in names:
            path = (raw_dir / name).resolve()
            if not path.is_relative_to(raw_dir.resolve()) or not path.is_file():
                raise ValueError(f"Artwork is missing from the job's rawmaterial directory: {name}")
            with Image.open(path) as image:
                rgba = image.convert("RGBA")
                artwork[name] = ImageOps.contain(rgba, (258, 258)) if kind == "icon" else rgba
    return artwork


BADGE_STYLES = {
    "VERIFIED": ("#1B3B2B", "#6EE79D", "#3B7A57"),
    "ILLUSTRATION": ("#3A2B14", "#F5C451", "#856224"),
    "UPCOMING": ("#2C2858", "#B8BAFF", "#6057CB"),
    "PREVIEW": ("#232B4A", "#93C5FD", "#4B6CB7"),
}


def draw_badge(draw, label, assets, right_x, center_y):
    """Draw a compact status pill badge on the right side of the panel header."""
    if not label:
        return
    key = next((k for k in BADGE_STYLES if k in label.upper()), "PREVIEW")
    bg, fg, border = BADGE_STYLES[key]
    badge_font = fitted_font(draw, [label], assets["mono"], 300, 22, minimum=18)
    text_w = draw.textlength(label, font=badge_font)
    pad_x = 16
    box = (right_x - text_w - pad_x * 2, center_y - 18, right_x, center_y + 18)
    draw.rounded_rectangle(box, radius=18, fill=bg, outline=border, width=2)
    draw.text((right_x - pad_x, center_y), label, font=badge_font, fill=fg, anchor="rm")


def draw_screenshot(image, draw, panel, beat, assets, artwork, top):
    """Render a framed real-UI screenshot with optional footer note."""
    name = beat.get("image") or panel["image"]
    shot = ImageOps.contain(artwork[name], (WIDTH - 56, 430))
    x = (LEFT + RIGHT - shot.width) // 2
    y = top + 104 + (430 - shot.height) // 2
    draw.rounded_rectangle((x - 3, y - 3, x + shot.width + 3, y + shot.height + 3),
                           radius=14, outline="#454A73", width=2)
    image.paste(shot, (x, y), shot)
    note = beat.get("note") or panel.get("note", "")
    if note:
        note_font = fitted_font(draw, [note], assets["mono"], WIDTH - 68, 25, minimum=18)
        draw.text(((LEFT + RIGHT) // 2, top + 566), note, font=note_font, fill="#C2C4DE", anchor="mm")


def draw_counter(image, draw, panel, beat, assets, artwork, top, progress=1.0):
    """Render either a real Diagnostics capture or a labeled animated counter illustration."""
    if beat.get("image"):
        draw_screenshot(image, draw, panel, beat, assets, artwork, top)
        return
    start, end = beat.get("animate_count", [0, 4])
    events = beat.get("events", [])
    step_span = max(1, end - start)
    idx = min(step_span, int(progress * (step_span + 0.99)))
    count = start + idx
    current_event = events[min(len(events) - 1, idx - 1)] if (events and idx > 0) else "waiting for tool..."
    stage = "tool_call" if "tool_call" in current_event else ("tool_result" if "tool_result" in current_event else "planning")

    card = (LEFT + 32, top + 112, RIGHT - 32, top + 340)
    draw.rounded_rectangle(card, radius=20, fill="#23263D", outline="#6057CB", width=2)
    small = font(assets["regular"], 28)
    mono = font(assets["mono"], 26)
    draw.text((LEFT + 58, top + 150), "Mode agent · State running", font=small, fill="#CED0EA", anchor="lm")
    draw.text((LEFT + 58, top + 204), f"Stage {stage} ·", font=small, fill="#CED0EA", anchor="lm")
    draw.text((LEFT + 58, top + 276), "Tools run", font=font(assets["bold"], 40), fill=WHITE, anchor="lm")
    draw.text((RIGHT - 64, top + 242), str(count), font=font(assets["bold"], 124), fill="#B8BAFF", anchor="rm")

    summary = f"planning 2 · inference 4 · tools {count} · errors 0 · done 0"
    summary_font = fitted_font(draw, [summary], assets["mono"], WIDTH - 72, 24, minimum=18)
    draw.text((LEFT + 36, top + 378), summary, font=summary_font, fill="#C2C4DE", anchor="lm")

    ev_box = (LEFT + 32, top + 418, RIGHT - 32, top + 510)
    draw.rounded_rectangle(ev_box, radius=16, fill="#2A2D4A", outline="#484C7A", width=2)
    draw.ellipse((LEFT + 56, top + 455, LEFT + 74, top + 473), fill="#F5C451")
    ev_font = fitted_font(draw, [current_event], mono.path, WIDTH - 140, 28, minimum=20)
    draw.text((LEFT + 94, top + 464), current_event, font=ev_font, fill=WHITE, anchor="lm")

    note = beat.get("note") or panel.get("note", "")
    if note:
        note_font = fitted_font(draw, [note], assets["mono"], WIDTH - 68, 25, minimum=18)
        draw.text(((LEFT + RIGHT) // 2, top + 564), note, font=note_font, fill="#F5C451", anchor="mm")


def draw_pipeline(draw, panel, focus, assets, top):
    """Render a three-step horizontal workflow preview diagram."""
    nodes = panel["nodes"]
    focus = set(focus or [])
    count = len(nodes)
    gap = 34
    margin = 30
    box_w = (WIDTH - margin * 2 - gap * (count - 1)) // count
    y0, y1 = top + 165, top + 435
    for i, node in enumerate(nodes):
        x0 = LEFT + margin + i * (box_w + gap)
        x1 = x0 + box_w
        cx = (x0 + x1) // 2
        active = i in focus
        fill = "#313462" if active else "#23263D"
        outline = "#B8BAFF" if active else "#545B83"
        draw.rounded_rectangle((x0, y0, x1, y1), radius=20, fill=fill, outline=outline, width=3 if active else 2)
        step_font = font(assets["mono"], 22)
        draw.text((cx, y0 + 36), f"STEP {i + 1}", font=step_font, fill="#B8BAFF", anchor="mm")
        title_font = fitted_font(draw, [node["title"]], assets["bold"], box_w - 24, 32, minimum=20)
        detail_font = fitted_font(draw, [node["detail"]], assets["regular"], box_w - 24, 24, minimum=17)
        draw.text((cx, y0 + 118), node["title"], font=title_font, fill=WHITE, anchor="mm")
        draw.text((cx, y0 + 188), node["detail"], font=detail_font, fill="#CED0EA", anchor="mm")
        if i < count - 1:
            ax0, ax1, ay = x1 + 4, x1 + gap - 4, (y0 + y1) // 2
            draw.line((ax0, ay, ax1 - 6, ay), fill="#B8BAFF", width=4)
            draw.polygon([(ax1, ay), (ax1 - 11, ay - 8), (ax1 - 11, ay + 8)], fill="#B8BAFF")
    note = panel.get("note", "")
    if note:
        note_font = fitted_font(draw, [note], assets["mono"], WIDTH - 68, 24, minimum=18)
        draw.text(((LEFT + RIGHT) // 2, top + 545), note, font=note_font, fill="#C2C4DE", anchor="mm")


PANELS = {
    "comparison": draw_comparison,
    "table": draw_table,
    "code": draw_code,
    "diagram": draw_diagram,
    "pipeline": draw_pipeline,
}


def draw_frame(story, scene, beat, assets, artwork, panel_offset=0, progress=1.0):
    paper, ink, surface, edge, strip, rule, marker, topic_color, shadow = THEMES[story.get("theme", "mint")]
    image = Image.new("RGB", SIZE, paper)
    draw = ImageDraw.Draw(image)
    topic = story["topic"]
    draw.rectangle((0, 0, 1080, 20), fill=strip)
    draw.line((LEFT, 145, RIGHT, 145), fill=rule, width=2)
    topic_font = fitted_font(draw, [topic], assets["mono"], WIDTH - 32, 30)
    draw.rounded_rectangle((LEFT, 185, LEFT + 18, 203), radius=5, fill=marker)
    draw.text((LEFT + 34, 183), topic, font=topic_font, fill=topic_color, anchor="lt")

    headline = scene["headline"].split("\n")
    selected = fitted_font(draw, headline, assets["bold"], WIDTH, 98, minimum=52)
    for index, line in enumerate(headline):
        draw.text((LEFT, 285 + index * 115), line, font=selected, fill=ink, anchor="lt")

    panel = scene["panel"]
    top = 617 + panel_offset
    draw.rounded_rectangle((LEFT + 5, top + 9, RIGHT + 5, top + 621), radius=32, fill=shadow)
    draw.rounded_rectangle((LEFT, top, RIGHT, top + 612), radius=32, fill=surface)
    badge = beat.get("badge") or panel.get("badge")
    label_limit = WIDTH - 360 if badge else WIDTH - 96
    label_font = fitted_font(draw, [panel["label"]], assets["mono"], label_limit, 30, minimum=20)
    draw.text((LEFT + 34, top + 39), panel["label"], font=label_font, fill=MUTED, anchor="lt")
    if badge:
        draw_badge(draw, badge, assets, RIGHT - 30, top + 46)
    draw.line((LEFT + 32, top + 89, RIGHT - 32, top + 89), fill=edge, width=2)
    if panel["kind"] == "project":
        draw_project(image, draw, panel, assets, artwork, top)
    elif panel["kind"] == "screenshot":
        draw_screenshot(image, draw, panel, beat, assets, artwork, top)
    elif panel["kind"] == "counter":
        draw_counter(image, draw, panel, beat, assets, artwork, top, progress)
    else:
        PANELS[panel["kind"]](draw, panel, beat.get("focus"), assets, top)

    caption_font = font(assets["bold"], 44)
    lines = caption_lines(draw, beat["caption"], caption_font)
    box_top = 1350
    box_bottom = box_top + 70 + len(lines) * 61
    draw.rounded_rectangle((LEFT, box_top, RIGHT, box_bottom), radius=24, fill=ink)
    for index, line in enumerate(lines):
        draw.text(((LEFT + RIGHT) // 2, box_top + 34 + index * 61), line, font=caption_font,
                  fill=WHITE, anchor="mt")
    return image
