with open("generate_cards_v2.py") as f:
    code = f.read()

# Remove the (TYPE OR WRITE NUMBER) text
old_block = """        c.setFont("Helvetica-Oblique", 6.5)
        c.setFillColor(colors.HexColor("#9CA3AF"))
        c.drawString(box_x + 95, box_y + 3, "(TYPE OR WRITE NUMBER)")"""

new_block = """        # Clean open line with no hint text
        pass"""

code = code.replace(old_block, new_block)

# In interactive form, set default value to empty string "" so it starts completely blank
code = code.replace('value=edition_str if edition_str else "001"', 'value=edition_str if edition_str else ""')

with open("generate_cards_v2.py", "w") as f:
    f.write(code)

print("Updated script to remove '(TYPE OR WRITE NUMBER)' completely!")
