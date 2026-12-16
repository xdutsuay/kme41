"""High-retention editorial motion cards and kinetic word-pill captions for Shorts."""

from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

SIZE = (1080, 1920)
WIDTH, HEIGHT = SIZE

CREAM_TOP = (250, 245, 240)
CREAM_BOT = (242, 232, 223)
CRIMSON_A = (138, 22, 26)
CRIMSON_B = (98, 14, 18)

INK = "#191817"
MUTED = "#6B625B"
RUST = "#C24E1E"
YELLOW = "#FDE047"
GREEN = "#15803D"
GREEN_BG = "#DCFCE7"
RED = "#DC2626"
RED_BG = "#FEE2E2"
WHITE = "#FFFFFF"

EDITORIAL_KINDS = {"crimson_hook", "framed_art", "tool_card", "compare_verdict", "compare_ecc", "outro_verdict"}


def is_editorial_story(story: dict) -> bool:
    """Return True if a storyboard uses the retention-focused editorial card layout."""
    if story.get("layout") == "editorial":
        return True
    return any(scene.get("kind") in EDITORIAL_KINDS for scene in story.get("scenes", []))


@lru_cache(maxsize=128)
def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def wrap_lines(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    """Wrap text onto lines whose pixel advance stays within max_w."""
    lines, cur = [], ""
    for word in text.split():
        cand = f"{cur} {word}".strip()
        if draw.textlength(cand, font=fnt) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def _make_cream_bg() -> Image.Image:
    arr = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    t = np.linspace(0, 1, HEIGHT)[:, None, None]
    top = np.array(CREAM_TOP, dtype=np.float32)[None, None, :]
    bot = np.array(CREAM_BOT, dtype=np.float32)[None, None, :]
    arr[:] = (top * (1 - t) + bot * t).astype(np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    draw = ImageDraw.Draw(img, "RGBA")
    draw.polygon([(0, 0), (420, 0), (880, 1920), (380, 1920)], fill=(255, 255, 255, 45))
    draw.polygon([(620, 0), (960, 0), (1080, 740), (1080, 1280)], fill=(235, 218, 204, 55))
    for cx in range(90, WIDTH, 84):
        for cy in range(220, 1420, 84):
            draw.ellipse((cx - 2, cy - 2, cx + 2, cy + 2), fill=(194, 78, 30, 32))
    for r in (210, 320, 430):
        draw.ellipse((540 - r, 860 - r, 540 + r, 860 + r), outline=(194, 78, 30, 26), width=2)
    return img


def _make_crimson_bg() -> Image.Image:
    img = Image.new("RGB", SIZE, CRIMSON_B)
    draw = ImageDraw.Draw(img, "RGBA")
    for x in range(-HEIGHT, WIDTH + HEIGHT, 120):
        draw.polygon([(x, 0), (x + 62, 0), (x + 62 - 520, HEIGHT), (x - 520, HEIGHT)], fill=(*CRIMSON_A, 175))
    draw.rectangle((0, 0, WIDTH, 260), fill=(20, 5, 8, 95))
    draw.rectangle((0, 1420, WIDTH, HEIGHT), fill=(20, 5, 8, 120))
    return img


def _draw_header(draw: ImageDraw.ImageDraw, text: str, fonts: dict, dark: bool) -> None:
    dot_col = YELLOW if dark else RUST
    txt_col = "#F5E6DF" if dark else "#4A433E"
    line_col = "#6E2326" if dark else "#DDD1C6"
    draw.ellipse((78, 122, 94, 138), fill=dot_col)
    draw.text((110, 130), text, font=_font(fonts["regular"], 24), fill=txt_col, anchor="lm")
    draw.line((76, 166, WIDTH - 76, 166), fill=line_col, width=2)


def _draw_headline(draw: ImageDraw.ImageDraw, lines: list[str], accent: str, fonts: dict, dark: bool, y: int = 224, size: int = 72) -> None:
    fnt = _font(fonts["bold"], size)
    for line in lines:
        col = YELLOW if (dark and line == accent) else (RUST if (not dark and line == accent) else (WHITE if dark else INK))
        draw.text((WIDTH // 2, y), line, font=fnt, fill=col, anchor="mt")
        y += int(size * 1.28)


def _draw_3d_text(draw: ImageDraw.ImageDraw, center: tuple[int, int], text: str, size: int, fonts: dict, fg: str, depth_col: str) -> None:
    fnt = _font(fonts["bold"], size)
    cx, cy = center
    for d in range(12, 0, -1):
        draw.text((cx + d, cy + d), text, font=fnt, fill=depth_col, anchor="mm")
    draw.text((cx, cy), text, font=fnt, fill=fg, anchor="mm")


def _paste_tilted_card(canvas: Image.Image, w: int, h: int, tilt: float, pos: tuple[int, int], builder) -> None:
    pad = 40
    card = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", card.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh, "RGBA")
    sd.rounded_rectangle((pad + 6, pad + 14, pad + w + 6, pad + h + 14), radius=28, fill=(28, 20, 15, 55))
    card = Image.alpha_composite(card, sh.filter(ImageFilter.GaussianBlur(14)))
    cd = ImageDraw.Draw(card, "RGBA")
    cd.rounded_rectangle((pad, pad, pad + w, pad + h), radius=28, fill=(255, 255, 255, 255), outline=(228, 216, 205, 255), width=3)
    builder(cd, pad, pad, w, h)
    rot = card.rotate(tilt, resample=Image.Resampling.BICUBIC, expand=True)
    x, y = pos
    canvas.paste(rot, (x - rot.width // 2, y - rot.height // 2), rot)


def _draw_bullet_cards(draw: ImageDraw.ImageDraw, points: list[str], x0: int, x1: int, y: int, fnt: ImageFont.FreeTypeFont,
                       bg: str, outline: str, dot: str, text_col: str) -> int:
    for pt in points:
        lines = wrap_lines(draw, pt, fnt, (x1 - x0) - 96)
        box_h = 36 + len(lines) * 44
        draw.rounded_rectangle((x0, y, x1, y + box_h), radius=20, fill=bg, outline=outline, width=3)
        draw.ellipse((x0 + 26, y + 24, x0 + 46, y + 44), fill=dot)
        ly = y + 20
        for ln in lines:
            draw.text((x0 + 66, ly), ln, font=fnt, fill=text_col, anchor="lt")
            ly += 44
        y += box_h + 22
    return y


def _draw_tools_bar(draw: ImageDraw.ImageDraw, tools: list[str], active: int, fonts: dict) -> None:
    y0, y1, total_w = 186, 236, 928
    x0 = (WIDTH - total_w) // 2
    gap = 12
    pill_w = (total_w - gap * (len(tools) - 1)) // len(tools)
    fnt = _font(fonts["mono"], 21)
    for idx, label in enumerate(tools):
        px = x0 + idx * (pill_w + gap)
        is_act = idx == active
        draw.rounded_rectangle((px, y0, px + pill_w, y1), radius=14,
                               fill=INK if is_act else "#EFE4DA", outline=RUST if is_act else "#D6C6B8", width=2)
        draw.text((px + pill_w // 2, (y0 + y1) // 2), f"{idx + 1}. {label}", font=fnt,
                  fill=YELLOW if is_act else MUTED, anchor="mm")


def render_editorial_scene_base(story: dict, scene: dict, fonts: dict, artwork: dict[str, Image.Image]) -> Image.Image:
    """Render the reusable background card canvas for one editorial Short scene."""
    kind = scene["kind"]
    dark = kind == "crimson_hook"
    img = _make_crimson_bg() if dark else _make_cream_bg()
    draw = ImageDraw.Draw(img, "RGBA")
    header = story.get("header") or story.get("topic") or ""
    if header:
        _draw_header(draw, header, fonts, dark=dark)

    if kind == "crimson_hook":
        _draw_headline(draw, scene["headline"], scene.get("accent_word", ""), fonts, dark=True)
        _draw_3d_text(draw, (WIDTH // 2, 600), scene["stat_big"], 148, fonts, YELLOW, "#4C070B")
        draw.rounded_rectangle((170, 725, 910, 795), radius=24, fill="#220608", outline=YELLOW, width=3)
        draw.text((WIDTH // 2, 760), scene["stat_label"], font=_font(fonts["mono"], 24), fill=WHITE, anchor="mm")

        def build_hook_card(cd, px, py, _w, _h):
            cd.rounded_rectangle((px + 28, py + 24, px + 360, py + 62), radius=14, fill="#FCE7E7")
            cd.text((px + 44, py + 43), scene["card_tag"], font=_font(fonts["mono"], 20), fill=RED, anchor="lm")
            cd.text((px + 30, py + 114), scene["card_title"], font=_font(fonts["regular"], 32), fill=INK, anchor="lm")
            cd.text((px + 30, py + 168), scene["card_sub"], font=_font(fonts["regular"], 26), fill=MUTED, anchor="lm")

        _paste_tilted_card(img, 810, 215, -2.5, (WIDTH // 2, 1020), build_hook_card)
        return img

    if kind == "framed_art":
        _draw_headline(draw, scene["headline"], scene.get("accent_word", ""), fonts, dark=False)
        draw.text((WIDTH // 2, 434), scene.get("sublabel", ""), font=_font(fonts["mono"], 24), fill=RUST, anchor="mt")
        fx0, fy0, fx1, fy1 = 84, 515, WIDTH - 84, 1135
        sh = Image.new("RGBA", SIZE, (0, 0, 0, 0))
        ImageDraw.Draw(sh, "RGBA").rounded_rectangle((fx0 + 6, fy0 + 16, fx1 + 6, fy1 + 16), radius=30, fill=(20, 14, 10, 85))
        img = Image.alpha_composite(img.convert("RGBA"), sh.filter(ImageFilter.GaussianBlur(14))).convert("RGB")
        draw = ImageDraw.Draw(img, "RGBA")
        draw.rounded_rectangle((fx0, fy0, fx1, fy1), radius=28, fill="#111524", outline="#2E364F", width=3)
        for i, col in enumerate(("#FF5F56", "#FFBD2E", "#27C93F")):
            draw.ellipse((fx0 + 24 + i * 26, fy0 + 22, fx0 + 40 + i * 26, fy0 + 38), fill=col)
        draw.text((WIDTH // 2, fy0 + 30), scene.get("frame_title", ""), font=_font(fonts["mono"], 21), fill="#94A3B8", anchor="mm")
        art = artwork[scene["art"]].copy()
        art = ImageOps.contain(art, (fx1 - fx0 - 44, fy1 - fy0 - 82))
        img.paste(art, (fx0 + (fx1 - fx0 - art.width) // 2, fy0 + 62), art if art.mode == "RGBA" else None)
        if scene.get("badge"):
            draw.rounded_rectangle((270, 1168, 810, 1222), radius=26, fill="#0D3B1E", outline="#22C55E", width=2)
            draw.text((WIDTH // 2, 1195), scene["badge"], font=_font(fonts["mono"], 22), fill="#86EFAC", anchor="mm")
        return img

    if kind == "tool_card":
        if story.get("tools_bar"):
            _draw_tools_bar(draw, story["tools_bar"], scene.get("active_tool", 0), fonts)
        _draw_headline(draw, scene["headline"], scene.get("accent_word", ""), fonts, dark=False, y=276, size=64)
        draw.text((WIDTH // 2, 452), scene.get("sublabel", ""), font=_font(fonts["mono"], 22), fill=RUST, anchor="mt")
        cx0, cy0, cx1, cy1 = 76, 515, WIDTH - 76, 1295
        draw.rounded_rectangle((cx0, cy0, cx1, cy1), radius=30, fill=WHITE, outline="#DECFC2", width=3)
        draw.rounded_rectangle((cx0 + 36, cy0 + 34, cx1 - 36, cy0 + 106), radius=18, fill="#191B23")
        draw.text((WIDTH // 2, cy0 + 70), scene["claim_title"], font=_font(fonts["mono"], 24), fill=YELLOW, anchor="mm")

        f_body = _font(fonts["regular"], 33)
        ry = _draw_bullet_cards(draw, scene.get("red_rows", []), cx0 + 36, cx1 - 36, cy0 + 136, f_body, RED_BG, RED, RED, "#7F1D1D")
        vy0 = ry + 12
        draw.text((cx0 + 42, vy0), scene.get("green_title", "WHAT ACTUALLY WORKS"), font=_font(fonts["mono"], 21), fill=GREEN, anchor="lt")
        _draw_bullet_cards(draw, scene.get("green_rows", []), cx0 + 36, cx1 - 36, vy0 + 36, f_body, GREEN_BG, GREEN, GREEN, "#14532D")
        return img

    # compare_verdict / compare_ecc / outro_verdict
    _draw_headline(draw, scene["headline"], scene.get("accent_word", ""), fonts, dark=False)
    draw.text((WIDTH // 2, 434), scene.get("sublabel", ""), font=_font(fonts["mono"], 24), fill=RUST, anchor="mt")
    _draw_3d_text(draw, (WIDTH // 2, 625), scene["hero_num"], 180, fonts, RUST, "#6B220B")
    draw.text((WIDTH // 2, 760), scene["hero_caption"], font=_font(fonts["mono"], 23), fill=MUTED, anchor="mm")

    lx0, ly0, lx1, ly1 = 96, 845, 984, 985
    draw.rounded_rectangle((lx0, ly0, lx1, ly1), radius=24, fill=RED_BG, outline=RED, width=3)
    draw.text((WIDTH // 2, (ly0 + ly1) // 2), scene["lose_pill"], font=_font(fonts["regular"], 34), fill="#7F1D1D", anchor="mm")
    draw.line((lx0 + 60, (ly0 + ly1) // 2, lx1 - 60, (ly0 + ly1) // 2), fill=RED, width=4)

    wx0, wy0, wx1, wy1 = 96, 1020, 984, 1185
    draw.rounded_rectangle((wx0, wy0, wx1, wy1), radius=24, fill=GREEN_BG, outline=GREEN, width=4)
    draw.text((WIDTH // 2, (wy0 + wy1) // 2), scene["win_pill"], font=_font(fonts["regular"], 34), fill="#14532D", anchor="mm")
    return img


def draw_kinetic_caption(base: Image.Image, caption: str, beat_progress: float, total_progress: float,
                         fonts: dict, dark: bool = False) -> Image.Image:
    """Overlay word-by-word active-pill captions and a subtle top retention progress bar."""
    frame = base.copy()
    draw = ImageDraw.Draw(frame)
    bar_w = max(8, int(WIDTH * max(0.0, min(1.0, total_progress))))
    draw.rectangle((0, 0, WIDTH, 8), fill="#2A090C" if dark else "#E6D9CE")
    draw.rectangle((0, 0, bar_w, 8), fill=YELLOW if dark else RUST)

    words = caption.split()
    if not words:
        return frame
    active_idx = min(len(words) - 1, int(beat_progress * len(words)))
    fnt = _font(fonts["bold"], 46)
    space_w = draw.textlength(" ", font=fnt)

    rows: list[list[tuple[int, str]]] = [[]]
    cur_w = 0.0
    for idx, word in enumerate(words):
        ww = draw.textlength(word, font=fnt) + 24
        if rows[-1] and cur_w + space_w + ww > 910:
            rows.append([])
            cur_w = 0.0
        rows[-1].append((idx, word))
        cur_w += ww + (space_w if len(rows[-1]) > 1 else 0)

    start_y = 1430 if len(rows) == 2 else 1470
    for r_i, row in enumerate(rows):
        row_y = start_y + r_i * 86
        widths = [draw.textlength(w, font=fnt) + 24 for _, w in row]
        total_w = sum(widths) + space_w * max(0, len(row) - 1)
        x = (WIDTH - total_w) / 2.0
        for (w_idx, word), bw in zip(row, widths):
            cx = x + bw / 2.0
            if w_idx == active_idx:
                pw, ph = int(bw + 10), 68
                pill = Image.new("RGBA", (pw + 20, ph + 20), (0, 0, 0, 0))
                pd = ImageDraw.Draw(pill, "RGBA")
                pd.rounded_rectangle((10, 10, 10 + pw, 10 + ph), radius=16, fill=RUST)
                pd.text((10 + pw // 2, 10 + ph // 2), word, font=fnt, fill=WHITE, anchor="mm")
                rot = pill.rotate(2.0 if w_idx % 2 == 0 else -2.0, resample=Image.Resampling.BICUBIC, expand=True)
                frame.paste(rot, (int(cx - rot.width // 2), int(row_y - rot.height // 2)), rot)
            else:
                if dark:
                    draw.text((cx + 2, row_y + 2), word, font=fnt, fill="#2A080A", anchor="mm")
                draw.text((cx, row_y), word, font=fnt, fill=WHITE if dark else INK, anchor="mm")
            x += bw + space_w
    return frame


def resolve_editorial_artwork(story: dict, root: Path, raw_dir: Path) -> dict[str, Image.Image]:
    """Load scene art assets relative to raw_dir or workspace root."""
    loaded = {}
    for scene in story.get("scenes", []):
        art = scene.get("art")
        if not art or art in loaded:
            continue
        candidate = (raw_dir / art) if (raw_dir / art).is_file() else (root / art)
        resolved = candidate.resolve()
        if not resolved.is_relative_to(root.resolve()) or not resolved.is_file():
            raise ValueError(f"Missing editorial artwork asset: {art}")
        loaded[art] = Image.open(resolved)
    return loaded
