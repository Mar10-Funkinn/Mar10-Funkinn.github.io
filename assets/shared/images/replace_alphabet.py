r"""
Mar10 Funkin - Automatic Psych Engine alphabet.png Font Replacer
----------------------------------------------------------------
Slices your 4-row hand-drawn font sheet (A-Z, 0-9, !, ?) and stamps every
character cleanly into the exact bounding boxes defined in alphabet.xml.

Requirements:
    pip install pillow

Usage:
    1. Put this script and your font sheet image (renamed to "my_font.png" or
       "my_font.jpg") inside your Psych Engine folder:
       FNF-PsychEngine-1.0.4\assets\shared\images\
    2. Open Command Prompt in that folder and run:
       python replace_alphabet.py
"""

import os
import re
import shutil
from collections import deque
from PIL import Image, ImageFilter

# --- SETTINGS ---
# Looks for my_font.png, my_font.jpg, or my_font.jpeg in the same folder
FONT_SHEET_CANDIDATES = [
    "my_font.png",
    "my_font.jpg",
    "my_font.jpeg",
    "Gemini_Generated_Image_ll6216ll6216ll62-transparent.jpg",
    "Gemini_Generated_Image_ll6216ll6216ll62-transparent.png",
]
ALPHABET_PNG = "alphabet.png"
ALPHABET_XML = "alphabet.xml"
BACKUP_PNG = "alphabet_backup.png"

# Set to True to also replace non-bold (uppercase/lowercase/normal) letters
REPLACE_NORMAL_GLYPHS = True

# Subtle FNF-style wobble across animation frames (0000..0003)
FRAME_WOBBLE_ANGLES = [0.0, -2.2, 1.8, -1.2]

# Exact 4-row layout of your hand-drawn font sheet
EXPECTED_ROWS = [
    "ABCDEFGHIJ",
    "KLMNOPQRST",
    "UVWXYZ",
    "0123456789!?",
]

# Psych Engine 1.0.4 XML name mappings for punctuation
SYMBOL_NAME_MAP = {
    "exclamation": "!",
    "exclamation mark": "!",
    "exclamation point": "!",
    "!": "!",
    "question": "?",
    "question mark": "?",
    "?": "?",
}


def find_font_sheet():
    for path in FONT_SHEET_CANDIDATES:
        if os.path.exists(path):
            return path
    raise FileNotFoundError(
        "Could not find your font sheet image!\n"
        "Rename your 4-row font image to 'my_font.png' or 'my_font.jpg' "
        "and place it in the same folder as this script."
    )


def parse_alphabet_xml_lenient(xml_path: str):
    """
    Leniently parses Psych Engine's alphabet.xml without crashing on unescaped
    XML characters like '&', '<', '>', or '"' inside SubTexture name attributes.
    Returns a list of dicts: {name, x, y, width, height, rotated}.
    """
    with open(xml_path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()

    subtextures = []
    # Split on <SubTexture so raw '>' or '<' inside name="..." cannot break parsing
    chunks = re.split(r"<SubTexture\s+", text)[1:]
    for chunk in chunks:
        end_idx = chunk.find("/>")
        if end_idx != -1:
            tag = chunk[:end_idx]
        else:
            tag = chunk.splitlines()[0]

        name_m = re.search(
            r'name="(.*?)"\s+(?:x|y|width|height|frameX|frameY|rotated)=', tag
        )
        x_m = re.search(r'\bx="(-?\d+)"', tag)
        y_m = re.search(r'\by="(-?\d+)"', tag)
        w_m = re.search(r'\bwidth="(\d+)"', tag)
        h_m = re.search(r'\bheight="(\d+)"', tag)
        rot_m = re.search(r'\brotated="(true|false)"', tag, re.IGNORECASE)

        if not (name_m and x_m and y_m and w_m and h_m):
            continue

        raw_name = (
            name_m.group(1)
            .replace("&amp;", "&")
            .replace("&lt;", "<")
            .replace("&gt;", ">")
            .replace("&quot;", '"')
            .replace("&apos;", "'")
        )

        subtextures.append(
            {
                "name": raw_name,
                "x": int(x_m.group(1)),
                "y": int(y_m.group(1)),
                "width": int(w_m.group(1)),
                "height": int(h_m.group(1)),
                "rotated": bool(rot_m and rot_m.group(1).lower() == "true"),
            }
        )

    return subtextures


def convert_sheet_to_rgba(img: Image.Image) -> Image.Image:
    """
    Turns the outer background of the 4-row font sheet into real transparency.
    Supports:
      - Already-transparent PNGs
      - White-background sheets (flood-fills outer white, keeps black outlines + white fills)
      - Black-background JPGs (extracts white interiors and restores chunky black outlines)
    """
    rgba = img.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()

    alpha_band = rgba.getchannel("A")
    min_alpha, _ = alpha_band.getextrema()
    if min_alpha < 200:
        return rgba

    corners = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
    avg_lum = sum((r + g + b) / 3.0 for r, g, b, _ in corners) / 4.0

    if avg_lum > 180:
        visited = bytearray(w * h)
        queue = deque()

        def try_push(x, y):
            idx = y * w + x
            if not visited[idx]:
                r, g, b, _ = px[x, y]
                if r > 215 and g > 215 and b > 215:
                    visited[idx] = 1
                    queue.append((x, y))

        for x in range(w):
            try_push(x, 0)
            try_push(x, h - 1)
        for y in range(h):
            try_push(0, y)
            try_push(w - 1, y)

        while queue:
            cx, cy = queue.popleft()
            px[cx, cy] = (0, 0, 0, 0)
            if cx > 0:
                try_push(cx - 1, cy)
            if cx + 1 < w:
                try_push(cx + 1, cy)
            if cy > 0:
                try_push(cx, cy - 1)
            if cy + 1 < h:
                try_push(cx, cy + 1)

        for y in range(1, h - 1):
            for x in range(1, w - 1):
                r, g, b, a = px[x, y]
                if a > 0 and r > 170 and g > 170 and b > 170:
                    if (
                        px[x - 1, y][3] == 0
                        or px[x + 1, y][3] == 0
                        or px[x, y - 1][3] == 0
                        or px[x, y + 1][3] == 0
                    ):
                        px[x, y] = (0, 0, 0, 0)

        return rgba
    else:
        gray = img.convert("L")
        white_mask = gray.point(lambda p: 255 if p > 120 else 0)

        outline_radius = max(3, int(round(h * 0.011)))
        outline_mask = white_mask.filter(ImageFilter.MaxFilter(outline_radius * 2 + 1))

        out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        black_layer = Image.new("RGBA", (w, h), (0, 0, 0, 255))
        white_layer = Image.new("RGBA", (w, h), (255, 255, 255, 255))

        out.paste(black_layer, (0, 0), outline_mask)
        out.paste(white_layer, (0, 0), white_mask)
        return out


def find_spans(occupied, min_size=5, merge_gap=0):
    """Finds contiguous True spans in a boolean list."""
    spans = []
    start = None
    for i, val in enumerate(occupied):
        if val and start is None:
            start = i
        elif not val and start is not None:
            if i - start >= min_size:
                spans.append([start, i])
            start = None
    if start is not None and len(occupied) - start >= min_size:
        spans.append([start, len(occupied)])

    if merge_gap > 0 and len(spans) > 1:
        merged = [spans[0]]
        for s, e in spans[1:]:
            if s - merged[-1][1] <= merge_gap:
                merged[-1][1] = e
            else:
                merged.append([s, e])
        spans = merged

    return [(s, e) for s, e in spans]


def slice_font_sheet(rgba: Image.Image) -> dict:
    """Slices the 4-row sheet into individual RGBA sprites keyed by character."""
    w, h = rgba.size
    alpha = rgba.getchannel("A")
    apx = alpha.load()

    row_occ = [any(apx[x, y] > 30 for x in range(w)) for y in range(h)]
    row_spans = find_spans(row_occ, min_size=max(10, h // 30), merge_gap=max(2, h // 100))

    if len(row_spans) != len(EXPECTED_ROWS):
        raise ValueError(
            f"Expected {len(EXPECTED_ROWS)} rows of text, but detected {len(row_spans)} rows.\n"
            "Make sure the image is the clean 4-row font sheet with no extra border or text."
        )

    glyphs = {}
    for row_idx, (y0, y1) in enumerate(row_spans):
        expected_chars = EXPECTED_ROWS[row_idx]

        col_occ = [any(apx[x, y] > 30 for y in range(y0, y1)) for x in range(w)]
        col_spans = find_spans(col_occ, min_size=max(4, w // 120), merge_gap=1)

        if len(col_spans) != len(expected_chars):
            raise ValueError(
                f"Row {row_idx + 1} expected {len(expected_chars)} characters "
                f"('{expected_chars}'), but found {len(col_spans)}."
            )

        for char, (x0, x1) in zip(expected_chars, col_spans):
            crop = rgba.crop((x0, y0, x1, y1))
            bbox = crop.getbbox()
            if bbox:
                crop = crop.crop(bbox)
            glyphs[char] = crop

    return glyphs


def parse_subtexture_name(name: str):
    """
    Parses a Psych Engine alphabet.xml SubTexture name (including Adobe Animate
    'instance 1' suffixes).
    Returns (char_upper, style, frame_index) or None if not in our 38-char set.
    """
    m = re.match(r"^(.*?)(\d{4})$", name.strip())
    if not m:
        return None
    base, frame_str = m.group(1).strip(), m.group(2)
    frame_idx = int(frame_str)

    # Strip Adobe Animate's "instance 1" suffix (e.g. "A bold instance 1" -> "A bold")
    base = re.sub(r"\s+instance\s*\d*$", "", base, flags=re.IGNORECASE).strip()
    low = base.lower()

    style = "normal"
    for candidate_style in ("bold", "uppercase", "lowercase", "capital", "normal"):
        if low.endswith(" " + candidate_style):
            style = candidate_style
            low = low[: -(len(candidate_style) + 1)].strip()
            break
        if low.startswith(candidate_style + " "):
            style = candidate_style
            low = low[len(candidate_style) + 1 :].strip()
            break

    if low in SYMBOL_NAME_MAP:
        return (SYMBOL_NAME_MAP[low], style, frame_idx)
    if len(low) == 1 and (low.isalnum() or low in ("!", "?")):
        return (low.upper(), style, frame_idx)

    return None


def make_solid_tint(glyph: Image.Image, color=(0, 0, 0)) -> Image.Image:
    """Converts a glyph silhouette into a solid color (for non-bold dark text)."""
    alpha = glyph.getchannel("A")
    solid = Image.new("RGBA", glyph.size, (*color, 255))
    out = Image.new("RGBA", glyph.size, (0, 0, 0, 0))
    out.paste(solid, (0, 0), alpha)
    return out


def detect_original_is_dark(region: Image.Image) -> bool:
    """Checks if the original non-transparent pixels in a SubTexture box are dark ink."""
    pixels = [p for p in region.getdata() if p[3] > 80]
    if not pixels:
        return False
    avg_lum = sum((r + g + b) / 3.0 for r, g, b, _ in pixels) / len(pixels)
    return avg_lum < 120


def fit_glyph_to_box(glyph: Image.Image, target_w: int, target_h: int, angle: float, rotated: bool) -> Image.Image:
    """Rotates slightly for FNF wobble, handles Sparrow rotation, and fits centered in box."""
    work = glyph.copy()
    if angle != 0.0:
        work = work.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    if rotated:
        work = work.rotate(-90, expand=True)

    bbox = work.getbbox()
    if bbox:
        work = work.crop(bbox)

    gw, gh = work.size
    if gw == 0 or gh == 0:
        return Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))

    pad = 2 if (target_w > 12 and target_h > 12) else 0
    scale = min((target_w - pad) / gw, (target_h - pad) / gh)
    new_w = max(1, int(round(gw * scale)))
    new_h = max(1, int(round(gh * scale)))

    resized = work.resize((new_w, new_h), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    offset_x = (target_w - new_w) // 2
    offset_y = (target_h - new_h) // 2
    canvas.paste(resized, (offset_x, offset_y), resized)
    return canvas


def main():
    sheet_path = find_font_sheet()
    if not os.path.exists(ALPHABET_PNG) or not os.path.exists(ALPHABET_XML):
        raise FileNotFoundError(
            f"Run this script inside your assets\\shared\\images\\ folder "
            f"right next to '{ALPHABET_PNG}' and '{ALPHABET_XML}'!"
        )

    if not os.path.exists(BACKUP_PNG):
        shutil.copy2(ALPHABET_PNG, BACKUP_PNG)
        print(f"Saved backup of original spritesheet to: {BACKUP_PNG}")
    else:
        print(f"Using existing backup: {BACKUP_PNG}")

    print(f"Loading font sheet: {sheet_path}")
    sheet_rgba = convert_sheet_to_rgba(Image.open(sheet_path))
    glyphs = slice_font_sheet(sheet_rgba)
    print(f"Successfully sliced {len(glyphs)} characters: {''.join(glyphs.keys())}")

    atlas = Image.open(BACKUP_PNG).convert("RGBA")
    subtextures = parse_alphabet_xml_lenient(ALPHABET_XML)
    print(f"Parsed {len(subtextures)} SubTexture entries from '{ALPHABET_XML}'.")

    replaced_bold = 0
    replaced_normal = 0

    for item in subtextures:
        name = item["name"]
        parsed = parse_subtexture_name(name)
        if not parsed:
            continue

        char, style, frame_idx = parsed
        if char not in glyphs:
            continue

        is_bold = (style == "bold")
        if not is_bold and not REPLACE_NORMAL_GLYPHS:
            continue

        x = item["x"]
        y = item["y"]
        w = item["width"]
        h = item["height"]
        rotated = item["rotated"]

        if w <= 0 or h <= 0:
            continue

        orig_region = atlas.crop((x, y, x + w, y + h))
        glyph_img = glyphs[char]

        if not is_bold and detect_original_is_dark(orig_region):
            glyph_img = make_solid_tint(glyph_img, (0, 0, 0))

        angle = FRAME_WOBBLE_ANGLES[frame_idx % len(FRAME_WOBBLE_ANGLES)]
        fitted = fit_glyph_to_box(glyph_img, w, h, angle, rotated)

        blank = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        atlas.paste(blank, (x, y))
        atlas.paste(fitted, (x, y), fitted)

        if is_bold:
            replaced_bold += 1
        else:
            replaced_normal += 1

    atlas.save(ALPHABET_PNG)
    print(f"Done! Replaced {replaced_bold} bold frames and {replaced_normal} normal frames in '{ALPHABET_PNG}'.")
    if replaced_bold == 0 and replaced_normal == 0 and subtextures:
        sample = [s["name"] for s in subtextures[:10]]
        print("Heads-up: 0 frames matched! Sample XML names:", sample)
    else:
        print("Now rebuild with: haxelib run lime test windows")


if __name__ == "__main__":
    main()