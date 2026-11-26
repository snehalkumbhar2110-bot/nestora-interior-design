"""
Nestora design engine
=====================
All logic here is free and runs locally (no paid API, no API key).

* Palette generator        -> build_palette()
* Budget planner           -> build_budget()
* Product recommendations  -> recommend_products()
* Room photo "preview"     -> generate_preview()   (REAL image processing, NOT AI)
* Optional local AI        -> generate_ai_image()  (Stable Diffusion img2img,
                                                    only if the user installs it)

HONESTY NOTE
------------
generate_preview() recolours the walls and adjusts the mood (warmth, contrast,
saturation) of the user's OWN photo. It does not add or change furniture.
It is labelled "Colour & mood preview" everywhere in the UI and is never
presented as an AI-generated redesign.
"""

import colorsys
import io
import re
from urllib.parse import quote_plus

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

try:  # numpy is installed together with Pillow-based setups in most cases
    import numpy as np
except ImportError:  # pragma: no cover - requirements.txt installs numpy
    np = None

# --------------------------------------------------------------------------
# Reference data
# --------------------------------------------------------------------------

ROOMS = {
    "bedroom": "Bedroom",
    "living_room": "Living Room",
    "kitchen": "Kitchen",
    "bathroom": "Bathroom",
    "dining_room": "Dining Room",
}

STYLES = {
    "modern": {
        "label": "Modern",
        "about": "Clean lines, neutral tones and a few confident accents.",
        "wall": ["#EDEAE4", "#D9D5CC", "#F4F1EA"],
        "furniture": ["#3B3B3B", "#8A7F72", "#B9B2A6"],
        "accent": ["#C97B4A", "#5E7A6B"],
        "grade": {"warmth": 0.02, "contrast": 1.06, "saturation": 0.95, "brightness": 1.0},
    },
    "minimalist": {
        "label": "Minimalist",
        "about": "Calm, uncluttered and light, with very few colours.",
        "wall": ["#F5F3EE", "#E8E5DE", "#FFFFFF"],
        "furniture": ["#CFC8BA", "#7C756A", "#2F2F2F"],
        "accent": ["#A3B18A", "#B08968"],
        "grade": {"warmth": 0.0, "contrast": 0.98, "saturation": 0.85, "brightness": 1.05},
    },
    "luxury": {
        "label": "Luxury",
        "about": "Rich textures, deep tones and warm metallic highlights.",
        "wall": ["#E7DCC8", "#CBB89A", "#3E2F2A"],
        "furniture": ["#2B2118", "#6B4E3D", "#B08D57"],
        "accent": ["#B08D57", "#1F3D36"],
        "grade": {"warmth": 0.05, "contrast": 1.1, "saturation": 1.0, "brightness": 0.97},
    },
    "traditional_indian": {
        "label": "Traditional Indian",
        "about": "Warm woods, jewel tones, carved details and handcrafted textiles.",
        "wall": ["#F2E2C4", "#E3C28A", "#C9783E"],
        "furniture": ["#5A3A22", "#8C5A2B", "#A63D2F"],
        "accent": ["#D4A017", "#1F6F6B"],
        "grade": {"warmth": 0.07, "contrast": 1.05, "saturation": 1.12, "brightness": 1.0},
    },
    "scandinavian": {
        "label": "Scandinavian",
        "about": "Bright, airy rooms with pale wood, white walls and soft textiles.",
        "wall": ["#FAFAF7", "#E9EEF0", "#DDE5E0"],
        "furniture": ["#D8B98E", "#9AA5A8", "#4A4A4A"],
        "accent": ["#7F9C96", "#E0A899"],
        "grade": {"warmth": -0.02, "contrast": 0.98, "saturation": 0.9, "brightness": 1.07},
    },
    "contemporary": {
        "label": "Contemporary",
        "about": "Current trends, bold shapes and a balanced mix of materials.",
        "wall": ["#E4E0DA", "#C9CFCB", "#F2EFEA"],
        "furniture": ["#2F3A3A", "#7B8B86", "#C2A27C"],
        "accent": ["#D17A5B", "#3E6B73"],
        "grade": {"warmth": 0.01, "contrast": 1.08, "saturation": 1.0, "brightness": 1.0},
    },
    "bohemian": {
        "label": "Bohemian",
        "about": "Layered patterns, plants, natural fibres and earthy colour.",
        "wall": ["#F1E3CF", "#D9A66B", "#B5654A"],
        "furniture": ["#7A5230", "#A9744F", "#5D7A5A"],
        "accent": ["#C8553D", "#2F7F79"],
        "grade": {"warmth": 0.06, "contrast": 1.02, "saturation": 1.15, "brightness": 1.0},
    },
}

PREFERRED_COLOURS = {
    "white": "#F5F3EE",
    "beige": "#D8C9B0",
    "cream": "#F1E6CC",
    "grey": "#B8B8B4",
    "olive green": "#8A8F5C",
    "sage green": "#A3B18A",
    "sky blue": "#A9C7D8",
    "navy blue": "#2F4468",
    "terracotta": "#C4724A",
    "mustard": "#D4A22C",
    "blush pink": "#E8C4BC",
    "charcoal": "#3A3A3A",
}

# How a total budget is split for each room (each row adds up to 100).
BUDGET_SPLITS = {
    "bedroom":     {"Furniture": 45, "Lighting": 10, "Décor": 15, "Storage": 20, "Other": 10},
    "living_room": {"Furniture": 50, "Lighting": 12, "Décor": 18, "Storage": 10, "Other": 10},
    "kitchen":     {"Furniture": 25, "Lighting": 10, "Décor": 5,  "Storage": 45, "Other": 15},
    "bathroom":    {"Furniture": 15, "Lighting": 15, "Décor": 10, "Storage": 30, "Other": 30},
    "dining_room": {"Furniture": 55, "Lighting": 15, "Décor": 12, "Storage": 8,  "Other": 10},
}

BUDGET_NOTES = {
    "Furniture": "Main pieces such as bed, sofa, tables and chairs.",
    "Lighting": "Lamps, ceiling lights and warm accent lighting.",
    "Décor": "Curtains, cushions, wall art, plants and rugs.",
    "Storage": "Wardrobes, shelves, cabinets and organisers.",
    "Other": "Delivery, assembly, small repairs and a safety buffer.",
}

MIN_BUDGET = 5000
MAX_BUDGET = 10_00_00_000  # 10 crore: guards against absurd input

# --------------------------------------------------------------------------
# Product ideas. These are SEARCH links to Amazon India and IKEA India, so they
# always resolve. Prices are rough estimates, never live prices.
# --------------------------------------------------------------------------

_CATALOG = [
    # name, category, rooms, styles, approx price (INR), search term
    ("Upholstered double bed", "Beds", ["bedroom"], ["modern", "luxury", "contemporary", "minimalist"], 18000, "upholstered double bed"),
    ("Solid wood bed", "Beds", ["bedroom"], ["traditional_indian", "bohemian", "scandinavian"], 22000, "sheesham wood bed"),
    ("Bedside table", "Tables", ["bedroom"], ["modern", "minimalist", "scandinavian", "contemporary", "luxury", "bohemian", "traditional_indian"], 2500, "bedside table"),
    ("Sliding-door wardrobe", "Wardrobes", ["bedroom"], ["modern", "minimalist", "contemporary", "scandinavian"], 14000, "wardrobe 2 door"),
    ("Carved wood wardrobe", "Wardrobes", ["bedroom"], ["traditional_indian", "luxury"], 20000, "wooden wardrobe"),
    ("Fabric 3-seater sofa", "Sofas", ["living_room"], ["modern", "minimalist", "scandinavian", "contemporary"], 22000, "3 seater sofa"),
    ("Velvet sofa", "Sofas", ["living_room"], ["luxury", "contemporary", "bohemian"], 28000, "velvet sofa"),
    ("Wooden sofa set", "Sofas", ["living_room"], ["traditional_indian"], 30000, "wooden sofa set"),
    ("Coffee table", "Tables", ["living_room"], ["modern", "minimalist", "scandinavian", "contemporary", "luxury", "bohemian", "traditional_indian"], 4000, "coffee table"),
    ("TV unit", "Storage Solutions", ["living_room"], ["modern", "minimalist", "contemporary", "scandinavian", "luxury"], 9000, "tv unit"),
    ("Dining table set (4 seater)", "Tables", ["dining_room", "kitchen"], ["modern", "minimalist", "scandinavian", "contemporary"], 14000, "4 seater dining table set"),
    ("Dining table set (6 seater)", "Tables", ["dining_room"], ["luxury", "traditional_indian", "bohemian"], 26000, "6 seater dining table set"),
    ("Dining chairs (set of 2)", "Chairs", ["dining_room", "kitchen"], ["modern", "minimalist", "scandinavian", "contemporary", "luxury", "bohemian", "traditional_indian"], 4500, "dining chairs"),
    ("Kitchen storage rack", "Storage Solutions", ["kitchen"], ["modern", "minimalist", "scandinavian", "contemporary", "luxury", "bohemian", "traditional_indian"], 2800, "kitchen storage rack"),
    ("Under-cabinet LED light", "Lamps", ["kitchen"], ["modern", "minimalist", "scandinavian", "contemporary", "luxury"], 1200, "under cabinet led light"),
    ("Spice jar organiser", "Storage Solutions", ["kitchen"], ["modern", "minimalist", "scandinavian", "contemporary", "luxury", "bohemian", "traditional_indian"], 900, "spice rack organiser"),
    ("Bathroom mirror with light", "Decorative Items", ["bathroom"], ["modern", "minimalist", "luxury", "contemporary", "scandinavian"], 3500, "bathroom led mirror"),
    ("Bathroom storage shelf", "Storage Solutions", ["bathroom"], ["modern", "minimalist", "scandinavian", "contemporary", "luxury", "bohemian", "traditional_indian"], 1500, "bathroom shelf"),
    ("Bath mat set", "Carpets", ["bathroom"], ["modern", "minimalist", "scandinavian", "contemporary", "luxury", "bohemian", "traditional_indian"], 800, "bath mat set"),
    ("Bedside table lamp", "Lamps", ["bedroom", "living_room"], ["modern", "minimalist", "scandinavian", "contemporary", "luxury", "bohemian", "traditional_indian"], 1500, "table lamp"),
    ("Floor lamp", "Lamps", ["living_room", "bedroom"], ["modern", "contemporary", "scandinavian", "luxury", "minimalist"], 3200, "floor lamp"),
    ("Pendant light", "Lamps", ["dining_room", "kitchen", "living_room"], ["modern", "contemporary", "luxury", "scandinavian", "minimalist"], 2800, "pendant light"),
    ("Brass lantern lamp", "Lamps", ["living_room", "dining_room", "bedroom"], ["traditional_indian", "bohemian"], 2600, "brass lantern hanging lamp"),
    ("Area rug", "Carpets", ["living_room", "bedroom", "dining_room"], ["modern", "minimalist", "scandinavian", "contemporary", "luxury", "bohemian", "traditional_indian"], 5000, "area rug"),
    ("Curtains (pair)", "Curtains", ["bedroom", "living_room", "dining_room"], ["modern", "minimalist", "scandinavian", "contemporary", "luxury", "bohemian", "traditional_indian"], 2200, "curtains for door window"),
    ("Framed wall art set", "Wall Art", ["bedroom", "living_room", "dining_room"], ["modern", "minimalist", "scandinavian", "contemporary", "luxury"], 2500, "wall art frames set"),
    ("Madhubani / folk wall art", "Wall Art", ["living_room", "bedroom", "dining_room"], ["traditional_indian", "bohemian"], 2200, "madhubani painting wall art"),
    ("Indoor plants (set)", "Indoor Plants", ["living_room", "bedroom", "dining_room", "kitchen", "bathroom"], ["modern", "minimalist", "scandinavian", "contemporary", "luxury", "bohemian", "traditional_indian"], 1200, "indoor plants with pot"),
    ("Cushion covers (set of 5)", "Decorative Items", ["living_room", "bedroom"], ["modern", "minimalist", "scandinavian", "contemporary", "luxury", "bohemian", "traditional_indian"], 900, "cushion covers set of 5"),
    ("Storage ottoman", "Storage Solutions", ["bedroom", "living_room"], ["modern", "minimalist", "scandinavian", "contemporary", "luxury", "bohemian"], 3200, "storage ottoman"),
]

CATEGORY_ICONS = {
    "Beds": "🛏️", "Sofas": "🛋️", "Wardrobes": "🚪", "Tables": "🪵", "Chairs": "🪑",
    "Curtains": "🪟", "Lamps": "💡", "Carpets": "🟫", "Wall Art": "🖼️",
    "Indoor Plants": "🪴", "Decorative Items": "✨", "Storage Solutions": "🗄️",
}


def _links(term):
    q = quote_plus(term)
    return {
        "amazon": f"https://www.amazon.in/s?k={q}",
        "ikea": f"https://www.ikea.com/in/en/search/?q={q}",
    }


def recommend_products(room, style, budget=None, limit=8):
    """Return product ideas for a room + style that fit inside the budget.

    Items are added cheapest-first-by-relevance until about 85% of the budget
    is used, so the list is always affordable. Prices are estimates only.
    """
    room = room if room in ROOMS else "living_room"
    style = style if style in STYLES else "modern"

    matches = [row for row in _CATALOG if room in row[2] and style in row[3]]
    # Show style-specific pieces first, then generic ones.
    matches.sort(key=lambda r: (len(r[3]), r[4]))

    picked, spent = [], 0
    cap = budget * 0.85 if budget else None
    for name, category, _rooms, _styles, price, term in matches:
        if cap is not None and spent + price > cap:
            continue
        picked.append({
            "name": name,
            "category": category,
            "icon": CATEGORY_ICONS.get(category, "🏠"),
            "price": price,
            "links": _links(term),
        })
        spent += price
        if len(picked) >= limit:
            break
    return picked


# --------------------------------------------------------------------------
# Colour helpers
# --------------------------------------------------------------------------

_HEX_RE = re.compile(r"^#?([0-9a-fA-F]{6})$")


def normalise_hex(value, default=None):
    """Return '#RRGGBB' for a hex string or a known colour name, else default."""
    if not value:
        return default
    value = str(value).strip()
    if value.lower() in PREFERRED_COLOURS:
        return PREFERRED_COLOURS[value.lower()].upper()
    match = _HEX_RE.match(value)
    return "#" + match.group(1).upper() if match else default


def _hex_to_rgb(hex_value):
    h = hex_value.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _rgb_to_hex(rgb):
    return "#%02X%02X%02X" % tuple(max(0, min(255, int(round(c)))) for c in rgb)


def _shift_hsl(hex_value, hue_deg=0, sat_mul=1.0, light_delta=0.0):
    r, g, b = [c / 255 for c in _hex_to_rgb(hex_value)]
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    h = (h + hue_deg / 360.0) % 1.0
    s = max(0.0, min(1.0, s * sat_mul))
    l = max(0.05, min(0.97, l + light_delta))
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return _rgb_to_hex((r * 255, g * 255, b * 255))


def _colour_item(hex_value, label):
    return {"hex": hex_value, "label": label}


def build_palette(room, style, preferred=None):
    """Colour suggestions for a room. Everything is plain arithmetic, no AI."""
    room = room if room in ROOMS else "living_room"
    style = style if style in STYLES else "modern"
    data = STYLES[style]
    pref = normalise_hex(preferred)

    walls = [_colour_item(h, n) for h, n in zip(data["wall"], ["Main wall", "Alternate wall", "Ceiling / trim"])]
    furniture = [_colour_item(h, n) for h, n in zip(data["furniture"], ["Large furniture", "Mid-tone pieces", "Small accents"])]
    base = pref or data["wall"][0]

    if pref:
        # Put the preferred colour first on the walls, softened to a wall-friendly tone.
        walls = [
            _colour_item(_shift_hsl(pref, sat_mul=0.55, light_delta=0.12), "Main wall (from your colour)"),
            _colour_item(_shift_hsl(pref, sat_mul=0.35, light_delta=0.22), "Soft alternate wall"),
            walls[2],
        ]
        furniture[1] = _colour_item(_shift_hsl(pref, sat_mul=0.8, light_delta=-0.18), "Furniture (from your colour)")

    complementary = [
        _colour_item(_shift_hsl(base, hue_deg=180, sat_mul=0.7), "Complementary"),
        _colour_item(_shift_hsl(base, hue_deg=30, sat_mul=0.8), "Analogous warm"),
        _colour_item(_shift_hsl(base, hue_deg=-30, sat_mul=0.8), "Analogous cool"),
    ]
    accents = [_colour_item(h, "Accent") for h in data["accent"]]
    return {
        "room": ROOMS[room], "style": data["label"], "preferred": pref,
        "walls": walls, "furniture": furniture,
        "complementary": complementary, "accents": accents,
    }


# --------------------------------------------------------------------------
# Budget planner
# --------------------------------------------------------------------------

def parse_budget(raw):
    """'₹50,000' / '50000' / '1,00,000' -> int, or None if not a usable number."""
    if raw is None:
        return None
    digits = re.sub(r"[^\d]", "", str(raw))
    if not digits:
        return None
    value = int(digits)
    if value < MIN_BUDGET or value > MAX_BUDGET:
        return None
    return value


def build_budget(room, total):
    """Split `total` for the room. The parts always add up to exactly `total`."""
    room = room if room in ROOMS else "living_room"
    split = BUDGET_SPLITS[room]
    rows, used = [], 0
    for name, pct in split.items():
        if name == "Other":
            continue
        amount = int(total * pct / 100)
        used += amount
        rows.append({"name": name, "percent": pct, "amount": amount, "note": BUDGET_NOTES[name]})
    rows.append({
        "name": "Other", "percent": split["Other"], "amount": total - used,
        "note": BUDGET_NOTES["Other"],
    })
    return {"room": ROOMS[room], "total": total, "rows": rows}


def format_inr(value):
    """Indian digit grouping: 1234567 -> 12,34,567"""
    s = str(int(value))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups + [tail])


# --------------------------------------------------------------------------
# Photo preview (real image processing, clearly NOT AI)
# --------------------------------------------------------------------------

MAX_SIDE = 1280


def _open_oriented(source, max_side=MAX_SIDE):
    img = Image.open(source)
    img = ImageOps.exif_transpose(img)
    img = img.convert("RGB")
    if max(img.size) > max_side:
        img.thumbnail((max_side, max_side), Image.LANCZOS)
    return img


def _wall_mask(img):
    """Soft mask (0..1) of 'wall-like' pixels: smooth, low-colour, mid/bright.

    This is a simple heuristic, not segmentation. It works best on plain,
    evenly lit walls and will miss or over-reach on busy photographs.
    """
    arr = np.asarray(img, dtype=np.float32) / 255.0
    mx, mn = arr.max(axis=2), arr.min(axis=2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]

    gray = Image.fromarray((lum * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(1.2))
    g = np.asarray(gray, dtype=np.float32) / 255.0
    gx = np.abs(np.diff(g, axis=1, prepend=g[:, :1]))
    gy = np.abs(np.diff(g, axis=0, prepend=g[:1, :]))
    tex = Image.fromarray(np.clip((gx + gy) * 255 * 6, 0, 255).astype("uint8"))
    tex = np.asarray(tex.filter(ImageFilter.GaussianBlur(6)), dtype=np.float32) / 255.0

    mask = (
        np.clip((0.45 - sat) / 0.25, 0, 1)          # low colour
        * np.clip((lum - 0.25) / 0.2, 0, 1)         # not too dark
        * np.clip((0.985 - lum) / 0.1, 0, 1)        # not blown-out highlights
        * np.clip((0.12 - tex) / 0.08, 0, 1)        # smooth surface
    )
    soft = Image.fromarray((mask * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(5))
    return np.asarray(soft, dtype=np.float32) / 255.0


def _recolour_walls(img, tint_hex, strength=0.7):
    arr = np.asarray(img, dtype=np.float32)
    mask = _wall_mask(img)[..., None] * strength
    lum = (0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2])[..., None]
    mean_lum = max(float(lum[mask[..., 0] > 0.3].mean()) if (mask[..., 0] > 0.3).any() else 160.0, 1.0)
    tint = np.array(_hex_to_rgb(tint_hex), dtype=np.float32)
    # Keep the photo's own light and shadow, replace only the colour.
    tinted = np.clip(tint * (lum / mean_lum), 0, 255)
    out = arr * (1 - mask) + tinted * mask
    return Image.fromarray(np.clip(out, 0, 255).astype("uint8")), float(mask.mean() / max(strength, 1e-6))


def _grade(img, grade):
    img = ImageEnhance.Brightness(img).enhance(grade["brightness"])
    img = ImageEnhance.Contrast(img).enhance(grade["contrast"])
    img = ImageEnhance.Color(img).enhance(grade["saturation"])
    w = grade["warmth"]
    if w:
        arr = np.asarray(img, dtype=np.float32)
        arr[..., 0] *= 1 + w
        arr[..., 2] *= 1 - w
        img = Image.fromarray(np.clip(arr, 0, 255).astype("uint8"))
    return img


def generate_preview(source, style, preferred_colour=None, max_side=MAX_SIDE):
    """Return (PIL image, info dict) - a colour & mood preview of the photo.

    info['wall_coverage'] is roughly how much of the photo was treated as wall;
    when it is tiny the UI tells the user the preview had little to recolour.
    """
    if np is None:
        raise RuntimeError("numpy is required (pip install -r requirements.txt)")
    style = style if style in STYLES else "modern"
    data = STYLES[style]
    tint = normalise_hex(preferred_colour) or data["wall"][0]
    # A preferred colour is softened so it looks like paint, not neon.
    if normalise_hex(preferred_colour):
        tint = _shift_hsl(tint, sat_mul=0.7, light_delta=0.05)

    img = _open_oriented(source, max_side)
    img, coverage = _recolour_walls(img, tint)
    img = _grade(img, data["grade"])
    return img, {"tint": tint, "wall_coverage": round(coverage, 3), "style": data["label"]}


def image_to_jpeg_bytes(img, quality=88):
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue()


# --------------------------------------------------------------------------
# Optional: real local AI image-to-image (Stable Diffusion via diffusers)
# --------------------------------------------------------------------------

def ai_backend_status(settings_backend, model_id):
    """Return (available: bool, message: str) without loading any model."""
    if settings_backend != "diffusers":
        return False, "Local AI is switched off (NESTORA_AI_BACKEND is not 'diffusers')."
    try:
        import torch  # noqa: F401
        import diffusers  # noqa: F401
    except ImportError:
        return False, "torch / diffusers are not installed. See README section 'Optional: real AI'."
    return True, f"Local Stable Diffusion img2img ({model_id})"


_PIPELINE = None


def generate_ai_image(source, room, style, colour_name, extras, model_id, strength=0.5, steps=25):
    """Stable Diffusion img2img on the user's photo. Free, local, slow on CPU.

    Needs: pip install torch diffusers transformers accelerate safetensors
    and a one-time model download of several GB. Returns a PIL image.
    NOTE: img2img keeps the overall layout but cannot guarantee furniture
    placement or architecture. This function is OPTIONAL and was NOT run in
    the environment that built this project.
    """
    global _PIPELINE
    import torch
    from diffusers import StableDiffusionImg2ImgPipeline

    device = "cuda" if torch.cuda.is_available() else "cpu"
    if _PIPELINE is None:
        dtype = torch.float16 if device == "cuda" else torch.float32
        _PIPELINE = StableDiffusionImg2ImgPipeline.from_pretrained(model_id, torch_dtype=dtype)
        _PIPELINE = _PIPELINE.to(device)

    img = _open_oriented(source)
    img.thumbnail((640, 640), Image.LANCZOS)  # keeps CPU time bearable
    w, h = (img.width // 8) * 8, (img.height // 8) * 8
    img = img.resize((max(w, 256), max(h, 256)))

    style_label = STYLES.get(style, STYLES["modern"])["label"]
    room_label = ROOMS.get(room, "room")
    prompt = (
        f"photo of a {style_label.lower()} style {room_label.lower()} interior, "
        f"{colour_name or 'neutral'} colour scheme, {extras or ''}, "
        "professional interior design photography, natural light, realistic"
    )
    result = _PIPELINE(
        prompt=prompt,
        negative_prompt="blurry, distorted, deformed, low quality, text, watermark",
        image=img, strength=strength, guidance_scale=7.0, num_inference_steps=steps,
    ).images[0]
    return result
