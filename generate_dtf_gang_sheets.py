import os
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.pdfgen import canvas

PAGE_W, PAGE_H = A4 # 595.27 x 841.89 pt (210mm x 297mm)

MASTER_PDF = "/Users/abhiknandy/Documents/GRPHX-Website/GRPHX_DTF_Master_GangSheet_By_Size.pdf"
DOCS_DIR = "/Users/abhiknandy/Documents"

def draw_single_dtf_label(c, cx, cy, size_letter="M", is_dark_bg=True):
    # Pure floating typography vector label
    # Width: 55mm (~156pt), Height: 75mm (~212pt)
    c.saveState()

    if is_dark_bg:
        # Subtle guide box for cutting/visualization
        c.setStrokeColor(colors.HexColor("#374151"))
        c.setFillColor(colors.HexColor("#0F0F11"))
        text_primary = colors.HexColor("#FFFFFF")
        text_secondary = colors.HexColor("#9CA3AF")
        text_subtle = colors.HexColor("#6B7280")
    else:
        c.setStrokeColor(colors.HexColor("#E5E7EB"))
        c.setFillColor(colors.HexColor("#FAFAFA"))
        text_primary = colors.HexColor("#0A0A0A")
        text_secondary = colors.HexColor("#4B5563")
        text_subtle = colors.HexColor("#9CA3AF")

    # Outer cut guideline (dashed box)
    w = 175
    h = 225
    x = cx - (w / 2)
    y = cy - (h / 2)

    c.setLineWidth(0.5)
    c.setDash(2, 3)
    c.rect(x, y, w, h, fill=1, stroke=1)
    c.setDash([]) # Reset dash

    # 1. G R P H X Brand Logotype
    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 26, "G R P H X")

    c.setFont("Helvetica-Bold", 6.5)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + h - 36, "STUDIO ARCHIVE // INDIA")

    # 2. Hero Size Letter (Bold Floating)
    c.setFont("Helvetica-Bold", 26 if len(size_letter) == 1 else 22)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 72, size_letter)

    # 3. Collection Specification
    c.setFont("Helvetica-Bold", 7.2)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 92, "DROP 01 // FOUNDATION")

    c.setFont("Helvetica", 6.5)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + h - 102, "AUTHENTIC STUDIO ARTIFACT")

    # 4. Universal Textile
    c.setFont("Helvetica-Bold", 6.5)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 120, "PREMIUM TEXTILE MATRIX")

    c.setFont("Helvetica", 6)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + h - 129, "BESPOKE CUT & SEW CONSTRUCTION")

    # 5. Care Discipline
    c.setFont("Helvetica-Bold", 6.2)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + h - 146, "WASH CARE DISCIPLINE")

    c.setFont("Helvetica", 5.6)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, y + h - 156, "COLD MACHINE WASH 30°C // INSIDE OUT")
    c.drawCentredString(cx, y + h - 165, "DO NOT TUMBLE DRY // AIR DRY IN SHADE")
    c.drawCentredString(cx, y + h - 174, "WARM IRON ON REVERSE // ZERO BLEACH")

    # 6. Rounded Care Symbols
    c.setStrokeColor(text_secondary)
    c.setLineWidth(0.7)
    sym_y = y + h - 188
    c.circle(cx - 36, sym_y, 3.5, fill=0, stroke=1)
    c.line(cx - 15, sym_y - 3.5, cx - 11, sym_y + 3.5)
    c.line(cx - 11, sym_y + 3.5, cx - 7, sym_y - 3.5)
    c.line(cx - 7, sym_y - 3.5, cx - 15, sym_y - 3.5)
    c.line(cx + 8, sym_y - 3.5, cx + 18, sym_y - 3.5)
    c.line(cx + 8, sym_y - 3.5, cx + 10, sym_y + 1.5)
    c.line(cx + 10, sym_y + 1.5, cx + 18, sym_y - 3.5)
    c.rect(cx + 28, sym_y - 3.5, 7, 7, fill=0, stroke=1)

    # 7. Origin & Web
    c.setFont("Helvetica-Bold", 6.2)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, y + 18, "DESIGNED IN INDIA // GRPHX.IN")

    c.setFont("Helvetica", 5.2)
    c.setFillColor(text_subtle)
    c.drawCentredString(cx, y + 9, "ENGINEERED TO AGE WITH INTENTION")

    c.restoreState()

def create_gang_sheet_page(c, size_letter, is_dark_bg=True):
    # 6 labels per A4 page in a 2x3 grid
    c.saveState()

    color_title = "WHITE INK (FOR DARK GARMENTS)" if is_dark_bg else "BLACK INK (FOR LIGHT GARMENTS)"
    
    # Header Banner for the DTF Printer Guy
    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(colors.HexColor("#0A0A0A"))
    c.drawString(35, PAGE_H - 30, f"GRPHX // DTF GANG SHEET — SIZE: [ {size_letter} ]")
    
    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(colors.HexColor("#059669") if is_dark_bg else colors.HexColor("#2563EB"))
    c.drawString(35, PAGE_H - 42, f"COLOR: {color_title}  |  6 LABELS PER SHEET  |  PURE VECTOR TRANSPARENT FILM")

    c.setStrokeColor(colors.HexColor("#D1D5DB"))
    c.setLineWidth(0.75)
    c.line(35, PAGE_H - 48, PAGE_W - 35, PAGE_H - 48)

    # Grid positions (2 cols x 3 rows)
    col1 = 175
    col2 = 420
    row1 = 640  # Top
    row2 = 400  # Middle
    row3 = 160  # Bottom

    positions = [
        (col1, row1), (col2, row1),
        (col1, row2), (col2, row2),
        (col1, row3), (col2, row3),
    ]

    for (gx, gy) in positions:
        draw_single_dtf_label(c, gx, gy, size_letter=size_letter, is_dark_bg=is_dark_bg)

    # Footer note for printer
    c.setFont("Helvetica-Bold", 6.5)
    c.setFillColor(colors.HexColor("#6B7280"))
    c.drawRightString(PAGE_W - 35, 15, f"GRPHX DTF SPECIFICATION // SIZE: {size_letter} // 65mm x 85mm // 155°C COLD PEEL")

    c.restoreState()
    c.showPage()

def build_all_files():
    # 1. Build Master Multi-Page PDF containing all sizes organized
    c_master = canvas.Canvas(MASTER_PDF, pagesize=A4)
    
    # Section A: White Ink (Dark Garments) for S, M, L, XL
    for s in ["S", "M", "L", "XL"]:
        create_gang_sheet_page(c_master, size_letter=s, is_dark_bg=True)
    
    # Section B: Black Ink (Light Garments) for S, M, L, XL
    for s in ["S", "M", "L", "XL"]:
        create_gang_sheet_page(c_master, size_letter=s, is_dark_bg=False)
        
    c_master.save()
    print("Master Gang Sheet PDF built:", MASTER_PDF)

    # 2. Also build 4 individual single-size PDFs (Size S, Size M, Size L, Size XL)
    # This makes it super easy to send just the 'M' file or 'L' file to the printer!
    for s in ["S", "M", "L", "XL"]:
        single_pdf = f"/Users/abhiknandy/Documents/GRPHX-Website/GRPHX_DTF_Size_{s}.pdf"
        c_single = canvas.Canvas(single_pdf, pagesize=A4)
        # Page 1: White ink
        create_gang_sheet_page(c_single, size_letter=s, is_dark_bg=True)
        # Page 2: Black ink
        create_gang_sheet_page(c_single, size_letter=s, is_dark_bg=False)
        c_single.save()
        print(f"Individual Size PDF built: {single_pdf}")

if __name__ == "__main__":
    build_all_files()
