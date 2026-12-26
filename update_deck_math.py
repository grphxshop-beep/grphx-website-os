import re

file_path = "/Users/abhiknandy/Documents/GRPHX-Website/build_20sku_deck.py"
with open(file_path, "r") as f:
    code = f.read()

# Let's inspect the math and replace in build_20sku_deck.py
print("Read successfully, size:", len(code))
