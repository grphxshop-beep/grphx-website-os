with open("generate_cards.py") as f:
    code = f.read()

# Replace website and instagram handles with grphx.in and @grphx.in
code = code.replace("STUDIO ARCHIVE: GRPHX.CO", "OFFICIAL STORE: GRPHX.IN")
code = code.replace("COMMUNITY: @GRPHX.ARCHIVE", "INSTAGRAM: @GRPHX.IN")
code = code.replace("grphx.co/sound", "grphx.in/sound")
code = code.replace("*GRPHX-W26-ARCHIVE-255*", "*GRPHX-IN-DROP01-255*")

with open("generate_cards.py", "w") as f:
    f.write(code)

print("Updated generate_cards.py with exact handles!")
