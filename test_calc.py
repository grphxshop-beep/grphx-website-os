# Financial calculation for the 255-unit final drop
skus = [
    # Bottoms (4 SKUs x 13 units)
    {"name": "Velocity 3-Stripe Trackpants (Black)", "cat": "Bottoms", "qty": 13, "cogs": 890, "mrp": 3299},
    {"name": "Static Balloon Cargo Sweats (Grey)", "cat": "Bottoms", "qty": 13, "cogs": 1050, "mrp": 3299},
    {"name": "Tactical Parachute Cargo (Olive)", "cat": "Bottoms", "qty": 13, "cogs": 980, "mrp": 3299},
    {"name": "Static Balloon Cargo Sweats (Black)", "cat": "Bottoms", "qty": 13, "cogs": 1050, "mrp": 3299},

    # Overshirts (4 SKUs x 13 units)
    {"name": "Alabaster Vegan Leather Shirt", "cat": "Overshirts", "qty": 13, "cogs": 1450, "mrp": 3999},
    {"name": "Tactic Multi-Pocket Shirt (Black)", "cat": "Overshirts", "qty": 13, "cogs": 980, "mrp": 3299},
    {"name": "Tactic Multi-Pocket Shirt (White)", "cat": "Overshirts", "qty": 13, "cogs": 980, "mrp": 3299},
    {"name": "Grid Boxy Camp-Collar Shirt", "cat": "Overshirts", "qty": 13, "cogs": 880, "mrp": 2999},

    # Statement Tops & Knits (4 SKUs x 13 units)
    {"name": "Aether Tencel™ Fluid Knit", "cat": "Tops & Knits", "qty": 13, "cogs": 1550, "mrp": 3499},
    {"name": "Apex Ergonomic Half-Zip", "cat": "Tops & Knits", "qty": 13, "cogs": 1392, "mrp": 2999},
    {"name": "Aura Padded Bra-Tank (Black)", "cat": "Tops & Knits", "qty": 13, "cogs": 780, "mrp": 1699},
    {"name": "Aura Padded Bra-Tank (Grey)", "cat": "Tops & Knits", "qty": 13, "cogs": 780, "mrp": 1699},

    # Base Layers (3 SKUs x 13 units)
    {"name": "Second-Skin Mock-Neck (Black)", "cat": "Base Layers", "qty": 13, "cogs": 840, "mrp": 1999},
    {"name": "Second-Skin Mock-Neck (Slate)", "cat": "Base Layers", "qty": 13, "cogs": 840, "mrp": 1999},
    {"name": "Second-Skin Mock-Neck (White)", "cat": "Base Layers", "qty": 13, "cogs": 840, "mrp": 1999},

    # Accessories (3 SKUs x 20 units)
    {"name": "Distressed Washed Dad Cap", "cat": "Accessories", "qty": 20, "cogs": 310, "mrp": 1499},
    {"name": "Liquid Chrome Razor Ring Set", "cat": "Accessories", "qty": 20, "cogs": 260, "mrp": 1299},
    {"name": "Heatmap Infrared Balaclava", "cat": "Accessories", "qty": 20, "cogs": 270, "mrp": 1299},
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

