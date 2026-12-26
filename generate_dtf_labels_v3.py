import os
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.pdfgen import canvas

OUTPUT_PDF = "/Users/abhiknandy/Documents/GRPHX-Website/GRPHX_DTF_Neck_Labels_S_M_L_XL.pdf"
DOCS_PDF = "/Users/abhiknandy/Documents/GRPHX_DTF_Neck_Labels_S_M_L_XL.pdf"

PAGE_W, PAGE_H = A4 # 595.27 x 841.89 points

def draw_universal_dtf_label(c, cx, cy, size_letter="M", is_dark_bg=True):
    # Standard label dimensions: 65mm x 85mm -> 184pt x 240pt
    w = 175
    h = 230
    x = cx - (w / 2)
    y = cy - (h / 2)

    c.saveState()

    # Preview background
    if is_dark_bg:
        c.setFillColor(colors.HexColor("#0A0A0A"))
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
    c.line(x + 6, y + h - 6, x + 6 + ch_len, y + h - 6)
    c.line(x + 6, y + h - 6, x + 6, y + h - 6 - ch_len)
    c.line(x + w - 6, y + h - 6, x + w - 6 - ch_len, y + h - 6)
    c.line(x + w - 6, y + h - 6, x + w - 6, y + h - 6 - ch_len)
    c.line(x + 6, y + 6, x + 6 + ch_len, y + 6)
    c.line(x + 6, y + 6, x + 6, y + 6 + ch_len)
    c.line(x + w - 6, y + 6, x + w - 6 - ch_len, y + 6)
    c.line(x + w - 6, y + 6, x + w - 6, y + 6 + ch_len)

    # 1. Brand Header (MUMBAI REMOVED)
    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 25, "G R P H X")

    c.setFont("Helvetica-Bold", 6.8)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + h - 35, "STUDIO ARCHIVE // INDIA")

    # Divider line
    c.setStrokeColor(border_color)
    c.setLineWidth(0.5)
    c.line(x + 18, y + h - 41, x + w - 18, y + h - 41)

    # 2. Hero Size Box
    size_box_w = 44
    size_box_h = 44
    sb_x = cx - (size_box_w / 2)
    sb_y = y + h - 93

    c.setStrokeColor(accent_color)
    c.setLineWidth(1.2)
    c.rect(sb_x, sb_y, size_box_w, size_box_h, fill=0, stroke=1)

    c.setFont("Helvetica-Bold", 22 if len(size_letter) > 1 else 24)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, sb_y + 12, size_letter)

    # 3. Universal Drop Specification (NO "UNISEX")
    c.setFont("Helvetica-Bold", 7.2)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 106, "DROP 01 // FOUNDATION")

    c.setFont("Helvetica", 6.5)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + h - 116, "AUTHENTIC STUDIO ARTIFACT")

    # 4. Universal Fabric & Cut Specification (COTTON/MODAL REMOVED - Completely Material Agnostic)
    c.setFont("Helvetica-Bold", 6.8)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 130, "PREMIUM TEXTILE MATRIX")

    c.setFont("Helvetica", 6.2)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + h - 138, "BESPOKE CUT & SEW CONSTRUCTION")

    # Divider
    c.setStrokeColor(border_color)
    c.setLineWidth(0.5)
    c.line(x + 22, y + h - 146, x + w - 22, y + h - 146)

    # 5. Universal Care Instructions
    c.setFont("Helvetica-Bold", 6.2)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 158, "WASH CARE DISCIPLINE")

    c.setFont("Helvetica", 5.8)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + h - 168, "COLD MACHINE WASH 30°C // INSIDE OUT")
    c.drawCentredString(cx, y + h - 176, "DO NOT TUMBLE DRY // AIR DRY IN SHADE")
    c.drawCentredString(cx, y + h - 184, "WARM IRON ON REVERSE // ZERO BLEACH")

    # Care Symbols
    c.setStrokeColor(text_secondary)
    c.setLineWidth(0.7)
    sym_y = y + h - 198
    c.circle(cx - 36, sym_y, 4, fill=0, stroke=1)
    c.line(cx - 15, sym_y - 4, cx - 11, sym_y + 4)
    c.line(cx - 11, sym_y + 4, cx - 7, sym_y - 4)
    c.line(cx - 7, sym_y - 4, cx - 15, sym_y - 4)
    c.line(cx + 8, sym_y - 4, cx + 18, sym_y - 4)
    c.line(cx + 8, sym_y - 4, cx + 10, sym_y + 2)
    c.line(cx + 10, sym_y + 2, cx + 18, sym_y - 4)
    c.rect(cx + 28, sym_y - 4, 8, 8, fill=0, stroke=1)

    # 6. Origin & Website
    c.setFont("Helvetica-Bold", 6.2)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + 16, "DESIGNED IN INDIA // GRPHX.IN")

    c.setFont("Helvetica", 5.2)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + 8, "ENGINEERED TO AGE WITH INTENTION")

    c.restoreState()

def build_universal_four_sizes():
    c = canvas.Canvas(OUTPUT_PDF, pagesize=A4)

    # 2x2 Grid Positions on A4 (595.27 x 841.89)
    col1_x = 165
    col2_x = 430
    row1_y = 590  # Top row
    row2_y = 310  # Bottom row

    # =========================================================================
    # PAGE 1: DARK GARMENTS (White Vector on Black) - S, M, L, XL
    # =========================================================================
    c.setFont("Helvetica-Bold", 13)
    c.setFillColor(colors.HexColor("#0A0A0A"))
    c.drawString(35, PAGE_H - 34, "GRPHX // UNIVERSAL DTF NECK LABELS — DARK GARMENTS")
    
    c.setFont("Helvetica", 7.5)
    c.setFillColor(colors.HexColor("#6B7280"))
    c.drawString(35, PAGE_H - 45, "SPECIFICATION: 65mm x 85mm // S, M, L, XL SIZES // COMMON UNIVERSAL SPEC")

    c.setStrokeColor(colors.HexColor("#E5E7EB"))
    c.setLineWidth(0.75)
    c.line(35, PAGE_H - 52, PAGE_W - 35, PAGE_H - 52)

    # 4 Labels (2x2 Grid)
    draw_universal_dtf_label(c, col1_x, row1_y, size_letter="S", is_dark_bg=True)
    draw_universal_dtf_label(c, col2_x, row1_y, size_letter="M", is_dark_bg=True)
    draw_universal_dtf_label(c, col1_x, row2_y, size_letter="L", is_dark_bg=True)
    draw_universal_dtf_label(c, col2_x, row2_y, size_letter="XL", is_dark_bg=True)

    # Footer Production Notes
    c.setStrokeColor(colors.HexColor("#E5E7EB"))
    c.setLineWidth(0.75)
    c.line(35, 140, PAGE_W - 35, 140)

    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(colors.HexColor("#111827"))
    c.drawString(35, 125, "DTF VENDOR HEAT-PRESS PARAMETERS:")

    c.setFont("Helvetica", 7)
    c.setFillColor(colors.HexColor("#4B5563"))
    c.drawString(35, 112, "• Temp & Time: 155°C (310°F) for 10–12 sec under 4–5 bar pressure  |  Peel: Cold Peel for sharp typography.")
    c.drawString(35, 100, "• Second Press: 4 sec post-press with Teflon sheet to embed ink flush into fibers for zero neck-itch feel.")
    c.drawString(35, 88, "• Universal Compatibility: 100% material-agnostic (Cotton, French Terry, Tencel™, Ribbed Knits, Nylon).")

    c.showPage()

    # =========================================================================
    # PAGE 2: LIGHT GARMENTS (Black Vector on White) - S, M, L, XL
    # =========================================================================
    c.setFont("Helvetica-Bold", 13)
    c.setFillColor(colors.HexColor("#0A0A0A"))
    c.drawString(35, PAGE_H - 34, "GRPHX // UNIVERSAL DTF NECK LABELS — LIGHT GARMENTS")
    
    c.setFont("Helvetica", 7.5)
    c.setFillColor(colors.HexColor("#6B7280"))
    c.drawString(35, PAGE_H - 45, "SPECIFICATION: 65mm x 85mm // S, M, L, XL SIZES // MATTE BLACK INK")

    c.setStrokeColor(colors.HexColor("#E5E7EB"))
    c.setLineWidth(0.75)
    c.line(35, PAGE_H - 52, PAGE_W - 35, PAGE_H - 52)

    draw_universal_dtf_label(c, col1_x, row1_y, size_letter="S", is_dark_bg=False)
    draw_universal_dtf_label(c, col2_x, row1_y, size_letter="M", is_dark_bg=False)
    draw_universal_dtf_label(c, col1_x, row2_y, size_letter="L", is_dark_bg=False)
    draw_universal_dtf_label(c, col2_x, row2_y, size_letter="XL", is_dark_bg=False)

    c.setStrokeColor(colors.HexColor("#E5E7EB"))
    c.setLineWidth(0.75)
    c.line(35, 140, PAGE_W - 35, 140)

    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(colors.HexColor("#111827"))
    c.drawString(35, 125, "DTF VENDOR HEAT-PRESS PARAMETERS:")

    c.setFont("Helvetica", 7)
    c.setFillColor(colors.HexColor("#4B5563"))
    c.drawString(35, 112, "• Temp & Time: 155°C (310°F) for 10–12 sec under 4–5 bar pressure  |  Peel: Cold Peel for sharp typography.")
    c.drawString(35, 100, "• Second Press: 4 sec post-press with Teflon sheet to embed ink flush into fibers for zero neck-itch feel.")
    c.drawString(35, 88, "• Universal Compatibility: 100% material-agnostic (Cotton, French Terry, Tencel™, Ribbed Knits, Nylon).")

    c.showPage()
    c.save()
    print("Saved 4-size universal DTF labels PDF:", OUTPUT_PDF)

if __name__ == "__main__":
    build_universal_four_sizes()
