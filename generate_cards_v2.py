import os
import sys
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.pdfgen import canvas

OUTPUT_EDITABLE = "/Users/abhiknandy/Documents/GRPHX-Website/GRPHX_ThankYou_Card_Editable.pdf"
OUTPUT_BLANK = "/Users/abhiknandy/Documents/GRPHX-Website/GRPHX_ThankYou_Card_Blank.pdf"

PAGE_W, PAGE_H = A4 # 595.27 x 841.89 points
CARD_W = PAGE_W / 2  # 297.63 pt (~105 mm)
CARD_H = PAGE_H / 2  # 420.94 pt (~148 mm)

def draw_single_card(c, x, y, w, h, edition_str="", is_interactive=False, field_name=""):
    margin = 16
    cx = x + margin
    cy = y + margin
    cw = w - (margin * 2)
    ch = h - (margin * 2)

    c.saveState()

    # Outer fine border
    c.setStrokeColor(colors.HexColor("#111827"))
    c.setLineWidth(0.75)
    c.rect(cx, cy, cw, ch, fill=0, stroke=1)

    # Corner crosshairs
    ch_len = 6
    c.setLineWidth(1)
    # top-left
    c.line(cx + 4, cy + ch - 4, cx + 4 + ch_len, cy + ch - 4)
    c.line(cx + 4, cy + ch - 4, cx + 4, cy + ch - 4 - ch_len)
    # top-right
    c.line(cx + cw - 4, cy + ch - 4, cx + cw - 4 - ch_len, cy + ch - 4)
    c.line(cx + cw - 4, cy + ch - 4, cx + cw - 4, cy + ch - 4 - ch_len)
    # bottom-left
    c.line(cx + 4, cy + 4, cx + 4 + ch_len, cy + 4)
    c.line(cx + 4, cy + 4, cx + 4, cy + 4 + ch_len)
    # bottom-right
    c.line(cx + cw - 4, cy + 4, cx + cw - 4 - ch_len, cy + 4)
    c.line(cx + cw - 4, cy + 4, cx + cw - 4, cy + 4 + ch_len)

    # Header section
    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(colors.HexColor("#0A0A0A"))
    c.drawString(cx + 14, cy + ch - 26, "G R P H X")

    c.setFont("Helvetica-Bold", 7)
    c.setFillColor(colors.HexColor("#4B5563"))
    c.drawRightString(cx + cw - 14, cy + ch - 22, "DROP 01 // FOUNDATION")
    c.setFont("Helvetica", 6.5)
    c.drawRightString(cx + cw - 14, cy + ch - 30, "STUDIO ARCHIVE // INDIA")

    # Hairline divider
    c.setStrokeColor(colors.HexColor("#E5E7EB"))
    c.setLineWidth(0.5)
    c.line(cx + 14, cy + ch - 36, cx + cw - 14, cy + ch - 36)

    # Document Title
    c.setFont("Helvetica-Bold", 7.5)
    c.setFillColor(colors.HexColor("#1F2937"))
    c.drawString(cx + 14, cy + ch - 48, "CERTIFICATE OF AUTHENTICITY & OWNERSHIP")

    # Edition Box (WITHOUT / 255)
    box_w = cw - 28
    box_h = 42
    box_x = cx + 14
    box_y = cy + ch - 98

    c.setFillColor(colors.HexColor("#F9FAFB"))
    c.setStrokeColor(colors.HexColor("#111827"))
    c.setLineWidth(0.8)
    c.rect(box_x, box_y, box_w, box_h, fill=1, stroke=1)

    c.setFont("Helvetica-Bold", 6.5)
    c.setFillColor(colors.HexColor("#6B7280"))
    c.drawString(box_x + 8, box_y + box_h - 11, "ARCHIVE SPECIFICATION // LIMITED LAUNCH")

    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(colors.HexColor("#111827"))
    c.drawString(box_x + 8, box_y + 13, "EDITION NO :")

    # Number slot
    if is_interactive:
        # Interactive PDF form field where user can click and type!
        form = c.acroForm
        form.textfield(
            name=field_name,
            x=box_x + 85,
            y=box_y + 8,
            width=120,
            height=20,
            value=edition_str if edition_str else "",
            fontName="Helvetica-Bold",
            fontSize=12,
            textColor=colors.HexColor("#0A0A0A"),
            borderWidth=0.5,
            borderColor=colors.HexColor("#9CA3AF"),
            fillColor=colors.HexColor("#FFFFFF")
        )
    elif edition_str:
        c.setFont("Helvetica-Bold", 14)
        c.setFillColor(colors.HexColor("#0A0A0A"))
        c.drawString(box_x + 90, box_y + 12, edition_str)
    else:
        # Clean blank line
        c.setStrokeColor(colors.HexColor("#111827"))
        c.setLineWidth(1)
        c.line(box_x + 85, box_y + 11, box_x + 190, box_y + 11)
        # Clean open line with no hint text
        pass

    # Body message
    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(colors.HexColor("#111827"))
    c.drawString(cx + 14, cy + ch - 114, "YOU ARE IN POSSESSION OF AN ORIGINAL ARTIFACT.")

    c.setFont("Helvetica", 7.2)
    c.setFillColor(colors.HexColor("#374151"))
    lines = [
        "Constructed with architectural volume and technical textiles.",
        "Engineered for fluid nightwear movement and enduring utility.",
        "Wear it into the dark. Break it in. Make it yours."
    ]
    cur_y = cy + ch - 128
    for line in lines:
        c.drawString(cx + 14, cur_y, line)
        cur_y -= 10

    # Care reminder
    c.setFont("Helvetica-Bold", 6.5)
    c.setFillColor(colors.HexColor("#4B5563"))
    c.drawString(cx + 14, cur_y - 4, "GARMENT DISCIPLINE:")
    c.setFont("Helvetica", 6.5)
    c.drawString(cx + 98, cur_y - 4, "Cold Wash Inside-Out  //  Air Dry  //  Zero Bleach")

    # Divider before footer
    c.setStrokeColor(colors.HexColor("#E5E7EB"))
    c.setLineWidth(0.5)
    c.line(cx + 14, cy + 50, cx + cw - 14, cy + 50)

    # Barcode pseudo lines
    bc_x = cx + 14
    bc_y = cy + 18
    c.setStrokeColor(colors.HexColor("#111827"))
    widths = [1, 2, 0.5, 1.5, 0.5, 3, 1, 0.5, 2, 1, 0.5, 2.5, 1, 3, 0.5, 1.5, 2, 0.5, 1, 2.5, 1, 0.5, 2, 1.5, 1, 0.5, 3, 1, 2, 0.5, 1.5]
    bx = bc_x
    for bw in widths:
        c.setLineWidth(bw)
        c.line(bx, bc_y, bx, bc_y + 18)
        bx += bw + 1.2

    c.setFont("Helvetica", 5.5)
    c.setFillColor(colors.HexColor("#6B7280"))
    c.drawString(bc_x, bc_y - 7, "*GRPHX-IN-DROP01-ARCHIVE*")

    # Links on right
    c.setFont("Helvetica-Bold", 6.5)
    c.setFillColor(colors.HexColor("#111827"))
    c.drawRightString(cx + cw - 14, cy + 32, "OFFICIAL STORE: GRPHX.IN")
    c.setFont("Helvetica", 6.5)
    c.setFillColor(colors.HexColor("#4B5563"))
    c.drawRightString(cx + cw - 14, cy + 22, "INSTAGRAM: @GRPHX.IN")
    c.setFont("Helvetica-Oblique", 6)
    c.setFillColor(colors.HexColor("#9CA3AF"))
    c.drawRightString(cx + cw - 14, cy + 12, "Curated Audio: grphx.in/sound")

    c.restoreState()

def draw_sheet_cut_marks(c):
    c.saveState()
    c.setStrokeColor(colors.HexColor("#D1D5DB"))
    c.setLineWidth(0.5)
    c.setDash(3, 3)
    c.line(PAGE_W / 2, 10, PAGE_W / 2, PAGE_H - 10)
    c.line(10, PAGE_H / 2, PAGE_W - 10, PAGE_H / 2)
    c.restoreState()

def build_interactive_pdf():
    c = canvas.Canvas(OUTPUT_EDITABLE, pagesize=A4)
    draw_sheet_cut_marks(c)
    # 4 interactive cards on the page
    draw_single_card(c, 0, CARD_H, CARD_W, CARD_H, edition_str="001", is_interactive=True, field_name="card_top_left")
    draw_single_card(c, CARD_W, CARD_H, CARD_W, CARD_H, edition_str="002", is_interactive=True, field_name="card_top_right")
    draw_single_card(c, 0, 0, CARD_W, CARD_H, edition_str="003", is_interactive=True, field_name="card_bottom_left")
    draw_single_card(c, CARD_W, 0, CARD_W, CARD_H, edition_str="004", is_interactive=True, field_name="card_bottom_right")
    c.showPage()
    c.save()
    print("Interactive Editable PDF built:", OUTPUT_EDITABLE)

def build_blank_pdf(num_pages=5):
    c = canvas.Canvas(OUTPUT_BLANK, pagesize=A4)
    for p in range(num_pages):
        draw_sheet_cut_marks(c)
        draw_single_card(c, 0, CARD_H, CARD_W, CARD_H, edition_str="")
        draw_single_card(c, CARD_W, CARD_H, CARD_W, CARD_H, edition_str="")
        draw_single_card(c, 0, 0, CARD_W, CARD_H, edition_str="")
        draw_single_card(c, CARD_W, 0, CARD_W, CARD_H, edition_str="")
        c.showPage()
    c.save()
    print("Blank template PDF built:", OUTPUT_BLANK)

if __name__ == "__main__":
    build_interactive_pdf()
    build_blank_pdf()
