import re

file_path = "/Users/abhiknandy/Documents/GRPHX-Website/generate_updated_deck.py"
with open(file_path, "r") as f:
    code = f.read()

# Replace b1_img with the new denim image
code = code.replace(
    'b1_img = fit_image("media_1795221426230_6642c13c.jpg", 145, 175)',
    'b1_img = fit_image("media_1795233090770_6687646c.jpg", 145, 175)'
)

# Replace card_b1 title and bullet
old_card_b1 = """card_b1 = make_product_card(
        Image(b1_img, width=130, height=155) if b1_img else Paragraph("IMG", body_text),
        "01. Petal Balloon Denim",
        "• 13.5 oz stone wash<br/>• Spiral petal seams with rivets<br/>• Horseshoe curve silhouette<br/>• 13 units (28:3, 30:4, 32:4, 34:2)",
        "MSRP: ₹4,499 | Margin: 72%"
    )"""

new_card_b1 = """card_b1 = make_product_card(
        Image(b1_img, width=130, height=155) if b1_img else Paragraph("IMG", body_text),
        "01. Origami Skater Denim",
        "• 13.5 oz vintage whisker wash<br/>• 3D folded origami side pocket<br/>• Ultra-wide deconstructed drape<br/>• 13 units (28:3, 30:4, 32:4, 34:2)",
        "MSRP: ₹4,499 | Margin: 72%"
    )"""

code = code.replace(old_card_b1, new_card_b1)

# In financial table and roster
code = code.replace("01. Petal Curved Balloon Denim", "01. Origami Deconstructed Denim")

with open(file_path, "w") as f:
    f.write(code)

print("Updated generate_updated_deck.py with new origami denim.")
