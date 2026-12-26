import os
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.pdfgen import canvas

OUTPUT_PDF = "/Users/abhiknandy/Documents/GRPHX-Website/GRPHX_DTF_Neck_Labels_S_M_L.pdf"
DOCS_PDF = "/Users/abhiknandy/Documents/GRPHX_DTF_Neck_Labels_S_M_L.pdf"

PAGE_W, PAGE_H = A4

def draw_dtf_label(c, cx, cy, size_letter="M", is_dark_bg=True):
    # Standard label size: 65mm x 85mm -> ~184pt x 240pt
    w = 175
    h = 230
    x = cx - (w / 2)
    y = cy - (h / 2)

    c.saveState()

    # Draw preview background card
    if is_dark_bg:
        c.setFillColor(colors.HexColor("#0D0D0D"))
        c.setStrokeColor(colors.HexColor("#262626"))
        text_primary = colors.HexColor("#FFFFFF")
        text_secondary = colors.HexColor("#9CA3AF")
        border_color = colors.HexColor("#374151")
        accent_color = colors.HexColor("#E5E7EB")
    else:
        c.setFillColor(colors.HexColor("#FFFFFF"))
        c.setStrokeColor(colors.HexColor("#E5E7EB"))
        text_primary = colors.HexColor("#0A0A0A")
        text_secondary = colors.HexColor("#4B5563")
        border_color = colors.HexColor("#111827")
        accent_color = colors.HexColor("#111827")

    c.setLineWidth(1)
    c.rect(x, y, w, h, fill=1, stroke=1)

    # Hairline outer crosshairs
    c.setStrokeColor(border_color)
    c.setLineWidth(0.75)
    ch_len = 5
    # Corner markers
    c.line(x + 6, y + h - 6, x + 6 + ch_len, y + h - 6)
    c.line(x + 6, y + h - 6, x + 6, y + h - 6 - ch_len)
    c.line(x + w - 6, y + h - 6, x + w - 6 - ch_len, y + h - 6)
    c.line(x + w - 6, y + h - 6, x + w - 6, y + h - 6 - ch_len)
    c.line(x + 6, y + 6, x + 6 + ch_len, y + 6)
    c.line(x + 6, y + 6, x + 6, y + 6 + ch_len)
    c.line(x + w - 6, y + 6, x + w - 6 - ch_len, y + 6)
    c.line(x + w - 6, y + 6, x + w - 6, y + 6 + ch_len)

    # 1. Brand Header
    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 26, "G R P H X")

    c.setFont("Helvetica-Bold", 6.5)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + h - 36, "STUDIO ARCHIVE // MUMBAI")

    # Divider line
    c.setStrokeColor(border_color)
    c.setLineWidth(0.5)
    c.line(x + 18, y + h - 42, x + w - 18, y + h - 42)

    # 2. Hero Size Box
    size_box_w = 44
    size_box_h = 44
    sb_x = cx - (size_box_w / 2)
    sb_y = y + h - 94

    c.setStrokeColor(accent_color)
    c.setLineWidth(1.2)
    c.rect(sb_x, sb_y, size_box_w, size_box_h, fill=0, stroke=1)

    c.setFont("Helvetica-Bold", 24)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, sb_y + 12, size_letter)

    # 3. Collection & Specification
    c.setFont("Helvetica-Bold", 7)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 106, "DROP 01 : FOUNDATION")

    c.setFont("Helvetica", 6.5)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + h - 116, "AUTHENTIC UNISEX CUT")

    # 4. Fabric Details
    c.setFont("Helvetica-Bold", 6.5)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 130, "PREMIUM TEXTILE MATRIX")

    c.setFont("Helvetica", 6)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + h - 138, "100% BESPOKE COTTON / MODAL BLEND")

    # Divider
    c.setStrokeColor(border_color)
    c.setLineWidth(0.5)
    c.line(x + 22, y + h - 146, x + w - 22, y + h - 146)

    # 5. Care Instructions (Brutalist text)
    c.setFont("Helvetica-Bold", 6.2)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 158, "WASH CARE DISCIPLINE")

    c.setFont("Helvetica", 5.8)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + h - 168, "COLD MACHINE WASH 30°C // INSIDE OUT")
    c.drawCentredString(cx, y + h - 176, "DO NOT TUMBLE DRY // AIR DRY IN SHADE")
    c.drawCentredString(cx, y + h - 184, "WARM IRON ON REVERSE // ZERO BLEACH")

    # Care Symbols mockup
    c.setStrokeColor(text_secondary)
    c.setLineWidth(0.7)
    sym_y = y + h - 198
    # 30° wash symbol
    c.circle(cx - 36, sym_y, 4, fill=0, stroke=1)
    # Triangle (bleach)
    c.line(cx - 15, sym_y - 4, cx - 11, sym_y + 4)
    c.line(cx - 11, sym_y + 4, cx - 7, sym_y - 4)
    c.line(cx - 7, sym_y - 4, cx - 15, sym_y - 4)
    # Iron symbol
    c.line(cx + 8, sym_y - 4, cx + 18, sym_y - 4)
    c.line(cx + 8, sym_y - 4, cx + 10, sym_y + 2)
    c.line(cx + 10, sym_y + 2, cx + 18, sym_y - 4)
    # Circle (dry clean)
    c.rect(cx + 28, sym_y - 4, 8, 8, fill=0, stroke=1)

    # 6. Origin & Website
    c.setFont("Helvetica-Bold", 6)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + 16, "CRAFTED IN INDIA // GRPHX.IN")

    c.setFont("Helvetica", 5)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + 8, "ENGINEERED TO AGE WITH INTENTION")

    c.restoreState()

def build_dtf_sheet():
    c = canvas.Canvas(OUTPUT_PDF, pagesize=A4)

    # =========================================================================
    # PAGE 1: DARK GARMENTS (White on Matte Charcoal/Black) - S, M, L
    # =========================================================================
    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(colors.HexColor("#0A0A0A"))
    c.drawString(40, PAGE_H - 40, "GRPHX // DTF HEAT-TRANSFER NECK LABELS (DARK GARMENTS)")
    
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.HexColor("#6B7280"))
    c.drawString(40, PAGE_H - 52, "DIRECT-TO-FILM (DTF) SPECIFICATION: 65mm x 85mm // S, M, L SIZES // MATTE WHITE INK")

    c.setStrokeColor(colors.HexColor("#E5E7EB"))
    c.setLineWidth(0.75)
    c.line(40, PAGE_H - 60, PAGE_W - 40, PAGE_H - 60)

    # 3 Labels horizontally across the page
    center_y = PAGE_H / 2 + 30
    draw_dtf_label(c, 115, center_y, size_letter="S", is_dark_bg=True)
    draw_dtf_label(c, 297, center_y, size_letter="M", is_dark_bg=True)
    draw_dtf_label(c, 480, center_y, size_letter="L", is_dark_bg=True)

    # Vendor production notes at bottom
    c.setStrokeColor(colors.HexColor("#E5E7EB"))
    c.setLineWidth(0.75)
    c.line(40, 160, PAGE_W - 40, 160)

    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(colors.HexColor("#111827"))
    c.drawString(40, 142, "DTF VENDOR PRODUCTION GUIDELINES:")

    c.setFont("Helvetica", 7.5)
    c.setFillColor(colors.HexColor("#4B5563"))
    notes = [
        "• <b>Application:</b> Heat press at 150°C–160°C (300°F–320°F) for 10–12 seconds under medium/firm pressure (4–5 bar).",
        "• <b>Peel Type:</b> Cold Peel recommended for crisp razor-sharp vector line definition on combed cotton / modal.",
        "• <b>Second Press:</b> Post-press for 4 seconds with teflon / parchment sheet to embed ink into the fabric fibers for zero neck-feel.",
        "• <b>Ink Density:</b> Double white underbase with matte finish to prevent dye migration on washed black garments."
    ]
    cur_ny = 126
    for note in notes:
        # Simple plain text replacement for bold
        txt = note.replace("<b>", "").replace("</b>", "")
        c.drawString(40, cur_ny, txt)
        cur_ny -= 13

    c.showPage()

    # =========================================================================
    # PAGE 2: LIGHT GARMENTS (Black on White/Off-White) - S, M, L
    # =========================================================================
    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(colors.HexColor("#0A0A0A"))
    c.drawString(40, PAGE_H - 40, "GRPHX // DTF HEAT-TRANSFER NECK LABELS (LIGHT GARMENTS)")
    
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.HexColor("#6B7280"))
    c.drawString(40, PAGE_H - 52, "DIRECT-TO-FILM (DTF) SPECIFICATION: 65mm x 85mm // S, M, L SIZES // MATTE BLACK INK")

    c.setStrokeColor(colors.HexColor("#E5E7EB"))
    c.setLineWidth(0.75)
    c.line(40, PAGE_H - 60, PAGE_W - 40, PAGE_H - 60)

    draw_dtf_label(c, 115, center_y, size_letter="S", is_dark_bg=False)
    draw_dtf_label(c, 297, center_y, size_letter="M", is_dark_bg=False)
    draw_dtf_label(c, 480, center_y, size_letter="L", is_dark_bg=False)

    # Vendor production notes at bottom
    c.setStrokeColor(colors.HexColor("#E5E7EB"))
    c.setLineWidth(0.75)
    c.line(40, 160, PAGE_W - 40, 160)

    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(colors.HexColor("#111827"))
    c.drawString(40, 142, "DTF VENDOR PRODUCTION GUIDELINES:")

    cur_ny = 126
    for note in notes:
        txt = note.replace("<b>", "").replace("</b>", "")
        c.drawString(40, cur_ny, txt)
        cur_ny -= 13

    c.showPage()
    c.save()
    print("DTF Neck Labels PDF generated successfully:", OUTPUT_PDF)

if __name__ == "__main__":
    build_dtf_sheet()
