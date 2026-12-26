skus = [
    # Category 1: 2 Jeans + 2 Trackpants (4 SKUs x 13 units)
    {"name": "01. Origami Skater Denim", "cat": "Bottoms", "qty": 13, "cogs": 1350, "mrp": 4499},
    {"name": "02. Abyss 3D Wave Balloon Denim", "cat": "Bottoms", "qty": 13, "cogs": 2592, "mrp": 6499},
    {"name": "03. Velocity 3-Stripe Trackpant (Black)", "cat": "Bottoms", "qty": 13, "cogs": 890, "mrp": 3299},
    {"name": "04. Static Balloon Cargo Sweat (Grey)", "cat": "Bottoms", "qty": 13, "cogs": 1050, "mrp": 3299},

    # Category 2: 4 Overshirts (4 SKUs x 13 units)
    {"name": "05. Alabaster Vegan Leather Shirt", "cat": "Overshirts", "qty": 13, "cogs": 1450, "mrp": 3999},
    {"name": "06. Tactic Multi-Pocket Shirt (Black)", "cat": "Overshirts", "qty": 13, "cogs": 980, "mrp": 3299},
    {"name": "07. Tactic Multi-Pocket Shirt (White)", "cat": "Overshirts", "qty": 13, "cogs": 980, "mrp": 3299},
    {"name": "08. Grid Boxy Camp-Collar Shirt", "cat": "Overshirts", "qty": 13, "cogs": 880, "mrp": 2999},

    # Category 3: 4 Tops & Knits (4 SKUs x 13 units)
    {"name": "09. Aether Asymmetric Tencel™ Knit", "cat": "Tops & Knits", "qty": 13, "cogs": 1550, "mrp": 3499},
    {"name": "10. Apex Ergonomic Half-Zip", "cat": "Tops & Knits", "qty": 13, "cogs": 1392, "mrp": 2999},
    {"name": "11. Aura Double-Strap Tank (Black)", "cat": "Tops & Knits", "qty": 13, "cogs": 780, "mrp": 1699},
    {"name": "12. Aura Double-Strap Tank (Grey)", "cat": "Tops & Knits", "qty": 13, "cogs": 780, "mrp": 1699},

    # Category 4: 3 Base Layers (3 SKUs x 13 units)
    {"name": "13. Second-Skin Mock-Neck (Black)", "cat": "Base Layers", "qty": 13, "cogs": 840, "mrp": 1999},
    {"name": "14. Second-Skin Mock-Neck (Slate)", "cat": "Base Layers", "qty": 13, "cogs": 840, "mrp": 1999},
    {"name": "15. Second-Skin Mock-Neck (White)", "cat": "Base Layers", "qty": 13, "cogs": 840, "mrp": 1999},

    # Category 5: 3 Accessories (3 SKUs x 20 units)
    {"name": "16. Distressed Washed Dad Cap", "cat": "Accessories", "qty": 20, "cogs": 310, "mrp": 1499},
    {"name": "17. Liquid Chrome Razor Ring Set", "cat": "Accessories", "qty": 20, "cogs": 260, "mrp": 1299},
    {"name": "18. Heatmap Infrared Balaclava", "cat": "Accessories", "qty": 20, "cogs": 270, "mrp": 1299},
]

total_units = sum(s["qty"] for s in skus)
total_cogs = sum(s["qty"] * s["cogs"] for s in skus)
total_rev = sum(s["qty"] * s["mrp"] for s in skus)
gross_margin = total_rev - total_cogs
margin_pct = (gross_margin / total_rev) * 100

print(f"Total Units: {total_units}")
print(f"Total COGS: Rs. {total_cogs:,.2f}")
print(f"Total Projected Revenue: Rs. {total_rev:,.2f}")
print(f"Total Gross Margin: Rs. {gross_margin:,.2f} ({margin_pct:.1f}%)")
