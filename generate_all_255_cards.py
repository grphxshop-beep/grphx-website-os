from generate_cards import draw_single_card, draw_sheet_cut_marks, CARD_W, CARD_H, A4
from reportlab.pdfgen import canvas
import math

OUTPUT_FULL_255 = "/Users/abhiknandy/Documents/GRPHX-Website/GRPHX_ThankYou_Cards_Full_255_Numbered.pdf"

def generate_all_255():
    total_units = 255
    total_pages = math.ceil(total_units / 4)
    c = canvas.Canvas(OUTPUT_FULL_255, pagesize=A4)
    
    current_num = 1
    for page in range(total_pages):
        draw_sheet_cut_marks(c)
        positions = [
            (0, CARD_H),       # Top-Left
            (CARD_W, CARD_H),  # Top-Right
            (0, 0),            # Bottom-Left
            (CARD_W, 0)        # Bottom-Right
        ]
        for (x, y) in positions:
            if current_num <= total_units:
                draw_single_card(c, x, y, CARD_W, CARD_H, edition_str=f"{current_num:03d}")
                current_num += 1
            else:
                # Blank if beyond 255
                draw_single_card(c, x, y, CARD_W, CARD_H, edition_str="---")
        c.showPage()
    c.save()
    print(f"Generated {total_units} numbered cards across {total_pages} pages: {OUTPUT_FULL_255}")

if __name__ == "__main__":
    generate_all_255()
