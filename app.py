from flask import Flask, render_template, request, jsonify

app = Flask(__name__)


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/chat", methods=["POST"])
def chat():

    data = request.get_json()
    message = data.get("message", "").lower()

    import re

    numbers = re.findall(r'\d+', message)

    budget = None

    if numbers:
        budget = int(numbers[0])

    # --------------------------------
    # BEDROOM + BUDGET
    # --------------------------------

    if budget and "bedroom" in message:

        furniture_budget = int(budget * 0.40)
        lighting_budget = int(budget * 0.15)
        decor_budget = int(budget * 0.15)
        storage_budget = int(budget * 0.20)

        remaining_budget = budget - (
            furniture_budget
            + lighting_budget
            + decor_budget
            + storage_budget
        )

        reply = f"""
Your Nestora Bedroom Plan 🛏️

Total Budget: ₹{budget:,}

🛏️ Furniture — ₹{furniture_budget:,}
Recommended: Bed + bedside tables

💡 Lighting — ₹{lighting_budget:,}
Recommended: Warm bedside lamps

🪴 Décor — ₹{decor_budget:,}
Recommended: Curtains + cushions + wall artwork

🗄️ Storage — ₹{storage_budget:,}
Recommended: Wardrobe + storage units

💰 Remaining — ₹{remaining_budget:,}

Nestora Tip:
Use calm colours, warm lighting and keep the
bedroom clutter-free for a peaceful look.
"""

        return jsonify({"reply": reply})


    # --------------------------------
    # LIVING ROOM + BUDGET
    # --------------------------------

    elif budget and "living room" in message:

        sofa_budget = int(budget * 0.40)
        lighting_budget = int(budget * 0.15)
        decor_budget = int(budget * 0.15)
        furniture_budget = int(budget * 0.20)

        remaining_budget = budget - (
            sofa_budget
            + lighting_budget
            + decor_budget
            + furniture_budget
        )

        reply = f"""
Your Nestora Living Room Plan 🛋️

Total Budget: ₹{budget:,}

🛋️ Sofa — ₹{sofa_budget:,}
Recommended: Comfortable sofa

💡 Lighting — ₹{lighting_budget:,}
Recommended: Floor lamp + ambient lighting

🖼️ Décor — ₹{decor_budget:,}
Recommended: Wall art + plants + cushions

🪵 Other Furniture — ₹{furniture_budget:,}
Recommended: Coffee table + TV unit

💰 Remaining — ₹{remaining_budget:,}

Nestora Tip:
Keep the centre of the room open and use
a neutral colour palette with warm accents.
"""

        return jsonify({"reply": reply})


    # --------------------------------
    # KITCHEN + BUDGET
    # --------------------------------

    elif budget and "kitchen" in message:

        cabinets_budget = int(budget * 0.40)
        lighting_budget = int(budget * 0.10)
        appliances_budget = int(budget * 0.30)
        decor_budget = int(budget * 0.10)

        remaining_budget = budget - (
            cabinets_budget
            + lighting_budget
            + appliances_budget
            + decor_budget
        )

        reply = f"""
Your Nestora Kitchen Plan 🍳

Total Budget: ₹{budget:,}

🗄️ Cabinets & Storage — ₹{cabinets_budget:,}
Recommended: Modular cabinets + storage units

💡 Lighting — ₹{lighting_budget:,}
Recommended: Under-cabinet + ceiling lighting

🔌 Appliances — ₹{appliances_budget:,}
Recommended: Essential kitchen appliances

🌿 Décor — ₹{decor_budget:,}
Recommended: Small plants + simple accents

💰 Remaining — ₹{remaining_budget:,}

Nestora Tip:
Focus on practical storage and keep frequently
used kitchen items easily accessible.
"""

        return jsonify({"reply": reply})


    # --------------------------------
    # BATHROOM + BUDGET
    # --------------------------------

    elif budget and "bathroom" in message:

        vanity_budget = int(budget * 0.30)
        lighting_budget = int(budget * 0.15)
        storage_budget = int(budget * 0.20)
        accessories_budget = int(budget * 0.15)

        remaining_budget = budget - (
            vanity_budget
            + lighting_budget
            + storage_budget
            + accessories_budget
        )

        reply = f"""
Your Nestora Bathroom Plan 🛁

Total Budget: ₹{budget:,}

🪞 Vanity & Mirror — ₹{vanity_budget:,}
Recommended: Vanity unit + stylish mirror

💡 Lighting — ₹{lighting_budget:,}
Recommended: Mirror lighting + ceiling light

🗄️ Storage — ₹{storage_budget:,}
Recommended: Wall shelves + storage cabinet

🧴 Accessories — ₹{accessories_budget:,}
Recommended: Organisers + small décor

💰 Remaining — ₹{remaining_budget:,}

Nestora Tip:
Choose moisture-resistant materials and keep
the bathroom simple and uncluttered.
"""

        return jsonify({"reply": reply})


    # --------------------------------
    # GENERAL BUDGET
    # --------------------------------

    elif budget:

        furniture_budget = int(budget * 0.40)
        lighting_budget = int(budget * 0.15)
        decor_budget = int(budget * 0.15)
        storage_budget = int(budget * 0.20)

        remaining_budget = budget - (
            furniture_budget
            + lighting_budget
            + decor_budget
            + storage_budget
        )

        reply = f"""
Here is your Nestora Budget Plan 💰

🛋️ Furniture: ₹{furniture_budget:,}
💡 Lighting: ₹{lighting_budget:,}
🪴 Décor: ₹{decor_budget:,}
🗄️ Storage: ₹{storage_budget:,}
💰 Remaining: ₹{remaining_budget:,}

Total Budget: ₹{budget:,}

Tip: Keep around 10% of your budget flexible
for unexpected expenses.
"""

        return jsonify({"reply": reply})


    # --------------------------------
    # GENERAL ROOM SUGGESTIONS
    # --------------------------------

    if "bedroom" in message:

        reply = """
For a bedroom, I suggest:

🛏️ Comfortable bed
💡 Warm bedside lighting
🪴 Small indoor plant
🖼️ Minimal wall artwork
🧺 Smart storage

Keep the colours calm and the furniture uncluttered.
"""

    elif "living room" in message:

        reply = """
For your living room, consider:

🛋️ Comfortable sofa
🪵 Coffee table
💡 Floor lamp
🖼️ Wall art
🪴 Indoor plants

A neutral base with warm wooden elements can create
an elegant look.
"""

    elif "kitchen" in message:

        reply = """
For a kitchen, focus on:

🗄️ Smart storage
💡 Good lighting
🍽️ Functional dining area
🌿 Small decorative plants

Keep frequently used items easily accessible.
"""

    elif "budget" in message:

        reply = """
I can help you plan your interior according to your budget. 💰

Tell me something like:

"Bedroom budget is ₹50,000"

Then Nestora can suggest furniture and décor accordingly.
"""

    elif "sofa" in message or "furniture" in message:

        reply = """
Some furniture options you can consider:

🛋️ Sofa & seating
🪵 Coffee table
🪑 Accent chair
🗄️ Storage unit
💡 Floor lamp
"""

    elif (
        "modern" in message
        or "minimal" in message
        or "luxury" in message
        or "indian" in message
    ):

        reply = """
Great choice! ✨

Nestora can help you create an interior based on
your selected style with suitable furniture,
colours and décor elements.
"""

    elif (
        "hi" in message
        or "hello" in message
        or "hey" in message
    ):

        reply = """
Hello! 👋 Welcome to Nestora.

I can help you with:

🏠 Room ideas
🎨 Interior styles
🛋️ Furniture
💰 Budget planning
🪴 Décor
"""

    else:

        reply = """
I'd love to help you design your space! 🏠

Try asking me:

• Give me bedroom ideas
• I need living room furniture
• My budget is ₹50,000
• Suggest a modern interior
"""

    return jsonify({"reply": reply})


if __name__ == "__main__":
   app.run(debug=True, host="0.0.0.0", port=5000)