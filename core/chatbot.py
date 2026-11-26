"""
Nestora chatbot - free, local, rule-based (no AI service, no API key).

It understands room names, styles, budgets ("50k", "1 lakh", "₹50,000"),
colour questions and small-room questions, and answers from the same data
used by the Budget Planner and Palette Generator.

The returned text is shown with innerHTML by the existing chat widget, so
this module NEVER echoes the visitor's own words back. Only fixed text and
links built here are returned.
"""

import re

from .design_engine import (
    ROOMS, STYLES, MIN_BUDGET, MAX_BUDGET, build_budget, build_palette,
    format_inr, recommend_products,
)

ROOM_WORDS = {
    "bedroom": ["bedroom", "bed room", "master room"],
    "living_room": ["living room", "livingroom", "living", "hall", "lounge", "drawing room"],
    "kitchen": ["kitchen", "modular kitchen"],
    "bathroom": ["bathroom", "washroom", "bath room", "toilet"],
    "dining_room": ["dining room", "dining", "dining area"],
}

STYLE_WORDS = {
    "modern": ["modern"],
    "minimalist": ["minimalist", "minimal", "minimalism"],
    "luxury": ["luxury", "luxurious", "premium", "royal"],
    "traditional_indian": ["traditional", "indian", "ethnic"],
    "scandinavian": ["scandinavian", "scandi", "nordic"],
    "contemporary": ["contemporary"],
    "bohemian": ["bohemian", "boho"],
}

ROOM_TIPS = {
    "bedroom": [
        "Choose calm wall colours and warm, dimmable bedside lighting.",
        "Put the bed on the wall opposite the door if the layout allows it.",
        "A wardrobe up to the ceiling gives the most storage for the floor space.",
    ],
    "living_room": [
        "Keep the centre open and group seating around one coffee table.",
        "Layer lighting: one ceiling light, one floor lamp and one table lamp.",
        "A rug under the front legs of the sofa makes the seating area feel joined up.",
    ],
    "kitchen": [
        "Plan the work triangle: hob, sink and fridge close together.",
        "Add under-cabinet lighting so the counter is well lit.",
        "Closed storage keeps the kitchen looking calm and uncluttered.",
    ],
    "bathroom": [
        "Use moisture-resistant materials and good ventilation.",
        "A lit mirror and a wall shelf add function without using floor space.",
        "Light wall tiles make a small bathroom feel larger.",
    ],
    "dining_room": [
        "Hang a pendant light about 75 cm above the table.",
        "Leave around 90 cm behind each chair so people can move easily.",
        "Pick chairs you can sit on comfortably for an hour.",
    ],
}

SMALL_ROOM_TIPS = [
    "Use light wall colours and one large mirror to bounce light around.",
    "Choose furniture with storage inside: a lift-up bed, ottoman or bench.",
    "Go vertical: tall shelves and wall-mounted lamps free up floor space.",
    "Pick pieces with visible legs so you can see more floor, which feels bigger.",
    "Keep to two or three main colours to stop the room feeling busy.",
]

COLOUR_COMBOS = [
    ("Cream walls + olive green + warm wood", "calm and natural"),
    ("White + charcoal + one mustard accent", "crisp and modern"),
    ("Beige + terracotta + deep brown", "warm and earthy"),
    ("Soft grey + navy + brass", "elegant and balanced"),
    ("Sage green + off-white + pale oak", "fresh and peaceful"),
    ("Blush pink + grey + gold", "soft and refined"),
]


def _find(message, table):
    for key, words in table.items():
        for w in words:
            if re.search(r"\b" + re.escape(w) + r"\b", message):
                return key
    return None


def parse_amount(message):
    """Pull a rupee amount from text. Understands 50k, 1.5 lakh, 1,00,000, 50000."""
    text = message.lower().replace(",", "").replace("₹", " ").replace("rs.", " ").replace("rs", " ")
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakhs?|lacs?)\b", text)
    if m:
        return int(float(m.group(1)) * 100000)
    m = re.search(r"(\d+(?:\.\d+)?)\s*k\b", text)
    if m:
        return int(float(m.group(1)) * 1000)
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:crore|cr)\b", text)
    if m:
        return int(float(m.group(1)) * 10000000)
    for n in re.findall(r"\d+", text):
        if int(n) >= MIN_BUDGET:
            return int(n)
    return None


def _link(url, text):
    return f'<a href="{url}" target="_blank" rel="noopener noreferrer">{text}</a>'


def _products_block(room, style, budget):
    items = recommend_products(room, style, budget, limit=5)
    if not items:
        return ""
    lines = ["", "🛍️ Ideas to look at (approximate prices, not live):"]
    for it in items:
        lines.append(
            f"{it['icon']} {it['name']} - about ₹{format_inr(it['price'])} "
            f"({_link(it['links']['amazon'], 'Amazon')} | {_link(it['links']['ikea'], 'IKEA')})"
        )
    return "\n".join(lines)


def _budget_reply(room, budget, style):
    plan = build_budget(room, budget)
    lines = [f"Budget plan for your {plan['room'].lower()}: ₹{format_inr(budget)}", ""]
    icons = {"Furniture": "🛋️", "Lighting": "💡", "Décor": "🪴", "Storage": "🗄️", "Other": "🧾"}
    for r in plan["rows"]:
        lines.append(f"{icons[r['name']]} {r['name']}: ₹{format_inr(r['amount'])} ({r['percent']}%)")
    lines.append("")
    lines.append("These are estimated splits, not quotes.")
    lines.append(_products_block(room, style or "modern", budget))
    lines.append("")
    lines.append(f"Try the full {_link('/budget-planner/', 'Budget Planner')} for a chart.")
    return "\n".join(lines)


def reply_for(message):
    message = (message or "").lower().strip()[:500]
    if not message:
        return "Please type a question, for example: Suggest bedroom decoration."

    room = _find(message, ROOM_WORDS)
    style = _find(message, STYLE_WORDS)
    amount = parse_amount(message)

    if amount is not None and amount > MAX_BUDGET:
        return "That budget is larger than I can plan for. Please try an amount below ₹10 crore."

    asks_colour = re.search(r"\b(colou?rs?|palette|shades?|combination|combinations|paint)\b", message)
    asks_small = re.search(r"\b(small|tiny|compact|studio|cramped|little)\b", message)

    # Colours
    if asks_colour:
        p = build_palette(room or "living_room", style or "modern")
        lines = []
        if room or style:
            lines.append(f"Colour ideas for a {(style and STYLES[style]['label'].lower() + ' ') or ''}{(room and ROOMS[room].lower()) or 'room'}:")
            lines.append("Walls: " + ", ".join(c["hex"] for c in p["walls"]))
            lines.append("Furniture: " + ", ".join(c["hex"] for c in p["furniture"]))
            lines.append("")
        lines.append("Combinations that work well together:")
        for combo, mood in COLOUR_COMBOS[:4]:
            lines.append(f"🎨 {combo} ({mood})")
        lines.append("")
        lines.append(f"Use the {_link('/colour-palette/', 'Colour Palette Generator')} for HEX codes.")
        return "\n".join(lines)

    # Small room
    if asks_small:
        lines = ["Ideas for a small space:"] + [f"• {t}" for t in SMALL_ROOM_TIPS]
        if amount:
            lines.append("")
            lines.append(_budget_reply(room or "bedroom", amount, style))
        return "\n".join(lines)

    # Budget (with or without a room)
    if amount is not None:
        if amount < MIN_BUDGET:
            return f"The smallest budget I can plan is ₹{format_inr(MIN_BUDGET)}. Please enter a higher amount."
        if room:
            return _budget_reply(room, amount, style)
        lines = [f"Here is a general split for ₹{format_inr(amount)} (tell me the room for a specific plan):", ""]
        plan = build_budget("living_room", amount)
        for r in plan["rows"]:
            lines.append(f"• {r['name']}: ₹{format_inr(r['amount'])}")
        lines.append("")
        lines.append("Example: 'Bedroom budget 50k'")
        return "\n".join(lines)

    # Room advice
    if room:
        label = ROOMS[room]
        lines = [f"Ideas for your {label.lower()}:"] + [f"• {t}" for t in ROOM_TIPS[room]]
        sty = style or "modern"
        pal = build_palette(room, sty)
        lines.append("")
        lines.append(f"Suggested {STYLES[sty]['label']} wall colours: " + ", ".join(c["hex"] for c in pal["walls"]))
        lines.append(_products_block(room, sty, None))
        lines.append("")
        lines.append("Add a budget (like 'bedroom 50k') and I will plan the spending.")
        return "\n".join(lines)

    # Style info
    if style:
        s = STYLES[style]
        return (
            f"{s['label']} style: {s['about']}\n\n"
            f"Typical wall colours: {', '.join(s['wall'])}\n"
            f"Try it on your own room photo in the {_link('/studio/', 'Design Studio')}."
        )

    if re.search(r"\b(hi|hello|hey|help|namaste)\b", message):
        return (
            "Hello! I'm the Nestora design helper 🏠\n\n"
            "You can ask me things like:\n"
            "• Suggest bedroom decoration\n"
            "• I have a budget of ₹50,000\n"
            "• Suggest modern kitchen ideas\n"
            "• Which colours look good together?\n"
            "• Suggest furniture for a small room"
        )

    return (
        "I can help with room ideas, furniture, colours and budgets.\n\n"
        "Try: 'Suggest living room furniture', 'Bedroom budget 50k' or "
        "'Which colours look good together?'"
    )
