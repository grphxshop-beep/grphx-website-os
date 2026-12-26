import os
import math
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUTPUT_PDF = "/Users/abhiknandy/Documents/GRPHX-Website/GRPHX_DTF_Neck_Labels_S_M_L_XL.pdf"
DOCS_PDF = "/Users/abhiknandy/Documents/GRPHX_DTF_Neck_Labels_S_M_L_XL.pdf"
MOCKUP_DIR = "/Users/abhiknandy/Documents/GRPHX-Website/scratch/mockups"
DOCS_DIR = "/Users/abhiknandy/Documents"
ARTIFACT_DIR = "/Users/abhiknandy/.gemini/antigravity/brain/59111298-d17f-4661-aab0-a9ff9699815a"

PAGE_W, PAGE_H = A4

def draw_borderless_dtf_label(c, cx, cy, size_letter="M", is_dark_bg=True):
    # Pure floating typography - NO outer border box, NO thin corner lines
    w = 175
    h = 230
    x = cx - (w / 2)
    y = cy - (h / 2)

    c.saveState()

    # Contrast color setup
    if is_dark_bg:
        # Background preview card for vendor visualization
        c.setFillColor(colors.HexColor("#0D0D0D"))
        c.setStrokeColor(colors.HexColor("#1F1F1F"))
        c.setLineWidth(0.5)
        c.rect(x, y, w, h, fill=1, stroke=1)
        
        text_primary = colors.HexColor("#FFFFFF")
        text_secondary = colors.HexColor("#9CA3AF")
        text_subtle = colors.HexColor("#6B7280")
    else:
        c.setFillColor(colors.HexColor("#FAFAFA"))
        c.setStrokeColor(colors.HexColor("#E5E7EB"))
        c.setLineWidth(0.5)
        c.rect(x, y, w, h, fill=1, stroke=1)
        
        text_primary = colors.HexColor("#0A0A0A")
        text_secondary = colors.HexColor("#4B5563")
        text_subtle = colors.HexColor("#9CA3AF")

    # 1. Brand Logotype
    c.setFont("Helvetica-Bold", 15)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 28, "G R P H X")

    c.setFont("Helvetica-Bold", 6.8)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + h - 39, "STUDIO ARCHIVE // INDIA")

    # 2. Bold Hero Size Display (Floating - no box)
    c.setFont("Helvetica-Bold", 26 if len(size_letter) == 1 else 23)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 74, size_letter)

    # 3. Collection & Drop Spec
    c.setFont("Helvetica-Bold", 7.5)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 94, "DROP 01 // FOUNDATION")

    c.setFont("Helvetica", 6.8)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + h - 105, "AUTHENTIC STUDIO ARTIFACT")

    # 4. Universal Fabric & Cut
    c.setFont("Helvetica-Bold", 6.8)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 124, "PREMIUM TEXTILE MATRIX")

    c.setFont("Helvetica", 6.2)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + h - 134, "BESPOKE CUT & SEW CONSTRUCTION")

    # 5. Care Instructions
    c.setFont("Helvetica-Bold", 6.5)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 152, "WASH CARE DISCIPLINE")

    c.setFont("Helvetica", 5.8)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + h - 163, "COLD MACHINE WASH 30°C // INSIDE OUT")
    c.drawCentredString(cx, y + h - 172, "DO NOT TUMBLE DRY // AIR DRY IN SHADE")
    c.drawCentredString(cx, y + h - 181, "WARM IRON ON REVERSE // ZERO BLEACH")

    # 6. Care Symbols (Bold, rounded icons that don't peel)
    c.setStrokeColor(text_secondary)
    c.setLineWidth(0.8)
    sym_y = y + h - 195
    c.circle(cx - 36, sym_y, 4, fill=0, stroke=1)
    c.line(cx - 15, sym_y - 4, cx - 11, sym_y + 4)
    c.line(cx - 11, sym_y + 4, cx - 7, sym_y - 4)
    c.line(cx - 7, sym_y - 4, cx - 15, sym_y - 4)
    c.line(cx + 8, sym_y - 4, cx + 18, sym_y - 4)
    c.line(cx + 8, sym_y - 4, cx + 10, sym_y + 2)
    c.line(cx + 10, sym_y + 2, cx + 18, sym_y - 4)
    c.rect(cx + 28, sym_y - 4, 8, 8, fill=0, stroke=1)

    # 7. Origin & Website
    c.setFont("Helvetica-Bold", 6.5)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + 20, "DESIGNED IN INDIA // GRPHX.IN")

    c.setFont("Helvetica", 5.5)
    c.setFillColor(text_subtle)
    c.drawCentredString(cx, y + 10, "ENGINEERED TO AGE WITH INTENTION")

    c.restoreState()

def build_pdf():
    c = canvas.Canvas(OUTPUT_PDF, pagesize=A4)

    col1_x = 165
    col2_x = 430
    row1_y = 590
    row2_y = 310

    # PAGE 1: DARK GARMENTS (WHITE FLOATING INK)
    c.setFont("Helvetica-Bold", 13)
    c.setFillColor(colors.HexColor("#0A0A0A"))
    c.drawString(35, PAGE_H - 34, "GRPHX // BORDERLESS DTF NECK LABELS — DARK GARMENTS")
    
    c.setFont("Helvetica", 7.5)
    c.setFillColor(colors.HexColor("#6B7280"))
    c.drawString(35, PAGE_H - 45, "ZERO-BORDER FLOATING TYPOGRAPHY // S, M, L, XL // 100% TRANSPARENT FILM TRANSFER")

    c.setStrokeColor(colors.HexColor("#E5E7EB"))
    c.setLineWidth(0.75)
    c.line(35, PAGE_H - 52, PAGE_W - 35, PAGE_H - 52)

    draw_borderless_dtf_label(c, col1_x, row1_y, size_letter="S", is_dark_bg=True)
    draw_borderless_dtf_label(c, col2_x, row1_y, size_letter="M", is_dark_bg=True)
    draw_borderless_dtf_label(c, col1_x, row2_y, size_letter="L", is_dark_bg=True)
    draw_borderless_dtf_label(c, col2_x, row2_y, size_letter="XL", is_dark_bg=True)

    # Production guidelines
    c.setStrokeColor(colors.HexColor("#E5E7EB"))
    c.setLineWidth(0.75)
    c.line(35, 140, PAGE_W - 35, 140)

    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(colors.HexColor("#111827"))
    c.drawString(35, 125, "PRODUCTION & PRINTING DIRECTIVES (ZERO BORDER DEFECTS):")

    c.setFont("Helvetica", 7)
    c.setFillColor(colors.HexColor("#4B5563"))
    c.drawString(35, 112, "• Zero Outer Border Box: Prevents crooked lines and eliminates wash-peel along corners. Only the text and logos are transferred.")
    c.drawString(35, 100, "• Heat Press: 155°C (310°F) for 10–12 sec at 4–5 bar pressure  |  Peel: Cold Peel for crisp vector edges.")
    c.drawString(35, 88, "• Post-Press: 4 sec with Teflon sheet so ink sinks flush into fabric fibers for 100% zero neck-itch feel.")

    c.showPage()

    # PAGE 2: LIGHT GARMENTS (BLACK FLOATING INK)
    c.setFont("Helvetica-Bold", 13)
    c.setFillColor(colors.HexColor("#0A0A0A"))
    c.drawString(35, PAGE_H - 34, "GRPHX // BORDERLESS DTF NECK LABELS — LIGHT GARMENTS")
    
    c.setFont("Helvetica", 7.5)
    c.setFillColor(colors.HexColor("#6B7280"))
    c.drawString(35, PAGE_H - 45, "ZERO-BORDER FLOATING TYPOGRAPHY // S, M, L, XL // 100% TRANSPARENT FILM TRANSFER")

    c.setStrokeColor(colors.HexColor("#E5E7EB"))
    c.setLineWidth(0.75)
    c.line(35, PAGE_H - 52, PAGE_W - 35, PAGE_H - 52)

    draw_borderless_dtf_label(c, col1_x, row1_y, size_letter="S", is_dark_bg=False)
    draw_borderless_dtf_label(c, col2_x, row1_y, size_letter="M", is_dark_bg=False)
    draw_borderless_dtf_label(c, col1_x, row2_y, size_letter="L", is_dark_bg=False)
    draw_borderless_dtf_label(c, col2_x, row2_y, size_letter="XL", is_dark_bg=False)

    c.setStrokeColor(colors.HexColor("#E5E7EB"))
    c.setLineWidth(0.75)
    c.line(35, 140, PAGE_W - 35, 140)

    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(colors.HexColor("#111827"))
    c.drawString(35, 125, "PRODUCTION & PRINTING DIRECTIVES (ZERO BORDER DEFECTS):")

    c.setFont("Helvetica", 7)
    c.setFillColor(colors.HexColor("#4B5563"))
    c.drawString(35, 112, "• Zero Outer Border Box: Prevents crooked lines and eliminates wash-peel along corners. Only the text and logos are transferred.")
    c.drawString(35, 100, "• Heat Press: 155°C (310°F) for 10–12 sec at 4–5 bar pressure  |  Peel: Cold Peel for crisp vector edges.")
    c.drawString(35, 88, "• Post-Press: 4 sec with Teflon sheet so ink sinks flush into fabric fibers for 100% zero neck-itch feel.")

    c.showPage()
    c.save()
    print("Updated borderless DTF PDF:", OUTPUT_PDF)

if __name__ == "__main__":
    build_pdf()
