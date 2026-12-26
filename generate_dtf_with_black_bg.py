import os
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from PIL import Image, ImageDraw, ImageFont

WORKSPACE_DIR = "/Users/abhiknandy/Documents/GRPHX-Website"
ROLL_DIR = os.path.join(WORKSPACE_DIR, "GRPHX_DTF_Roll_Files")
os.makedirs(ROLL_DIR, exist_ok=True)

# Exact label dimensions: 55mm x 75mm
LABEL_W_MM = 55
LABEL_H_MM = 75
PT_PER_MM = 72 / 25.4
W_PT = LABEL_W_MM * PT_PER_MM # ~155.9 pt
H_PT = LABEL_H_MM * PT_PER_MM # ~212.6 pt

# 300 DPI dimensions
DPI = 300
PX_PER_MM = DPI / 25.4
W_PX = int(LABEL_W_MM * PX_PER_MM) # ~649 px
H_PX = int(LABEL_H_MM * PX_PER_MM) # ~885 px

SIZES = ["S", "M", "L", "XL"]

def draw_label_canvas(c, w_pt, h_pt, size_letter, bg_type="black"):
    """
    bg_type can be:
    - 'black': solid dark background (#0A0A0A)
    - 'white': solid white background (#FFFFFF)
    - 'transparent': no background fill
    """
    cx = w_pt / 2

    if bg_type == "black":
        c.setFillColor(colors.HexColor("#0A0A0A"))
        c.rect(0, 0, w_pt, h_pt, fill=1, stroke=0)
        text_primary = colors.HexColor("#FFFFFF")
        text_secondary = colors.HexColor("#E5E7EB")
        text_subtle = colors.HexColor("#9CA3AF")
        sym_color = colors.HexColor("#D1D5DB")
    elif bg_type == "white":
        c.setFillColor(colors.HexColor("#FFFFFF"))
        c.rect(0, 0, w_pt, h_pt, fill=1, stroke=0)
        text_primary = colors.HexColor("#0A0A0A")
        text_secondary = colors.HexColor("#374151")
        text_subtle = colors.HexColor("#6B7280")
        sym_color = colors.HexColor("#4B5563")
    else: # transparent
        text_primary = colors.HexColor("#FFFFFF")
        text_secondary = colors.HexColor("#E5E7EB")
        text_subtle = colors.HexColor("#9CA3AF")
        sym_color = colors.HexColor("#D1D5DB")

    # 1. G R P H X Brand Logotype
    c.setFont("Helvetica-Bold", 13.5)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, h_pt - 24, "G R P H X")

    c.setFont("Helvetica-Bold", 6.2)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, h_pt - 33, "STUDIO ARCHIVE // INDIA")

    # 2. Hero Size Letter
    c.setFont("Helvetica-Bold", 24 if len(size_letter) == 1 else 20)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, h_pt - 65, size_letter)

    # 3. Collection Specification
    c.setFont("Helvetica-Bold", 6.8)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, h_pt - 83, "DROP 01 // FOUNDATION")

    c.setFont("Helvetica", 6.0)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, h_pt - 92, "AUTHENTIC STUDIO ARTIFACT")

    # 4. Universal Textile Matrix
    c.setFont("Helvetica-Bold", 6.2)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, h_pt - 108, "PREMIUM TEXTILE MATRIX")

    c.setFont("Helvetica", 5.6)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, h_pt - 116, "BESPOKE CUT & SEW CONSTRUCTION")

    # 5. Care Discipline
    c.setFont("Helvetica-Bold", 5.8)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, h_pt - 131, "WASH CARE DISCIPLINE")

    c.setFont("Helvetica", 5.2)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, h_pt - 140, "COLD MACHINE WASH 30°C // INSIDE OUT")
    c.drawCentredString(cx, h_pt - 148, "DO NOT TUMBLE DRY // AIR DRY IN SHADE")
    c.drawCentredString(cx, h_pt - 156, "WARM IRON ON REVERSE // ZERO BLEACH")

    # 6. Care Symbols
    c.setStrokeColor(sym_color)
    c.setLineWidth(0.65)
    sym_y = h_pt - 169
    # Circle (gentle wash)
    c.circle(cx - 32, sym_y, 3.2, fill=0, stroke=1)
    # Triangle (no bleach)
    c.line(cx - 13, sym_y - 3.2, cx - 9.5, sym_y + 3.2)
    c.line(cx - 9.5, sym_y + 3.2, cx - 6, sym_y - 3.2)
    c.line(cx - 6, sym_y - 3.2, cx - 13, sym_y - 3.2)
    # Iron
    c.line(cx + 7, sym_y - 3.2, cx + 16, sym_y - 3.2)
    c.line(cx + 7, sym_y - 3.2, cx + 9, sym_y + 1.2)
    c.line(cx + 9, sym_y + 1.2, cx + 16, sym_y - 3.2)
    # Square (hang dry)
    c.rect(cx + 25, sym_y - 3.2, 6.4, 6.4, fill=0, stroke=1)

    # 7. Origin & Web
    c.setFont("Helvetica-Bold", 6.0)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, 19, "DESIGNED IN INDIA // GRPHX.IN")

    c.setFont("Helvetica", 5.0)
    c.setFillColor(text_subtle)
    c.drawCentredString(cx, 11, "ENGINEERED TO AGE WITH INTENTION")

def create_single_pdf(size_letter, bg_type="black"):
    name_suffix = "Black_Background" if bg_type == "black" else ("White_Background" if bg_type == "white" else "Transparent")
    filepath = os.path.join(ROLL_DIR, f"GRPHX_DTF_{size_letter}_{name_suffix}.pdf")
    c = canvas.Canvas(filepath, pagesize=(W_PT, H_PT))
    draw_label_canvas(c, W_PT, H_PT, size_letter, bg_type)
    c.showPage()
    c.save()
    return filepath

def create_master_pdf(bg_type="black"):
    name_suffix = "Black_Background" if bg_type == "black" else "White_Background"
    filepath = os.path.join(ROLL_DIR, f"GRPHX_DTF_Master_All_Sizes_{name_suffix}.pdf")
    c = canvas.Canvas(filepath, pagesize=(W_PT, H_PT))
    for s in SIZES:
        draw_label_canvas(c, W_PT, H_PT, s, bg_type)
        c.showPage()
    c.save()
    return filepath

def create_png_image(size_letter, bg_type="black"):
    name_suffix = "Black_Background" if bg_type == "black" else ("White_Background" if bg_type == "white" else "Transparent")
    filepath = os.path.join(ROLL_DIR, f"GRPHX_DTF_{size_letter}_{name_suffix}_300DPI.png")

    if bg_type == "black":
        img = Image.new("RGB", (W_PX, H_PX), (10, 10, 10))
        c_prim = (255, 255, 255)
        c_sec = (229, 231, 235)
        c_sub = (156, 163, 175)
        c_sym = (209, 213, 219)
    elif bg_type == "white":
        img = Image.new("RGB", (W_PX, H_PX), (255, 255, 255))
        c_prim = (10, 10, 10)
        c_sec = (55, 65, 81)
        c_sub = (107, 114, 128)
        c_sym = (75, 85, 99)
    else:
        img = Image.new("RGBA", (W_PX, H_PX), (0, 0, 0, 0))
        c_prim = (255, 255, 255, 255)
        c_sec = (229, 231, 235, 255)
        c_sub = (156, 163, 175, 255)
        c_sym = (209, 213, 219, 255)

    draw = ImageDraw.Draw(img)

    helv_bold = "/System/Library/Fonts/HelveticaNeue.ttc"
    helv_reg = "/System/Library/Fonts/HelveticaNeue.ttc"
    
    try:
        f_brand = ImageFont.truetype(helv_bold, int(13.5 * 300 / 72), index=1)
        f_subbrand = ImageFont.truetype(helv_bold, int(6.2 * 300 / 72), index=1)
        f_size = ImageFont.truetype(helv_bold, int((24 if len(size_letter)==1 else 20) * 300 / 72), index=1)
        f_sec_b = ImageFont.truetype(helv_bold, int(6.8 * 300 / 72), index=1)
        f_sec_r = ImageFont.truetype(helv_reg, int(6.0 * 300 / 72), index=0)
        f_care_b = ImageFont.truetype(helv_bold, int(5.8 * 300 / 72), index=1)
        f_care_r = ImageFont.truetype(helv_reg, int(5.2 * 300 / 72), index=0)
        f_foot_b = ImageFont.truetype(helv_bold, int(6.0 * 300 / 72), index=1)
        f_foot_r = ImageFont.truetype(helv_reg, int(5.0 * 300 / 72), index=0)
    except Exception as e:
        f_brand = f_subbrand = f_size = f_sec_b = f_sec_r = f_care_b = f_care_r = f_foot_b = f_foot_r = ImageFont.load_default()

    cx = W_PX / 2

    def draw_c(y_px, text, font, fill):
        bbox = font.getbbox(text)
        w_t = bbox[2] - bbox[0]
        draw.text((cx - w_t / 2, y_px), text, font=font, fill=fill)

    # 1. Brand
    draw_c(int(H_PX * 0.08), "G R P H X", f_brand, c_prim)
    draw_c(int(H_PX * 0.14), "STUDIO ARCHIVE // INDIA", f_subbrand, c_sec)

    # 2. Hero Size
    draw_c(int(H_PX * 0.23), size_letter, f_size, c_prim)

    # 3. Collection
    draw_c(int(H_PX * 0.38), "DROP 01 // FOUNDATION", f_sec_b, c_prim)
    draw_c(int(H_PX * 0.42), "AUTHENTIC STUDIO ARTIFACT", f_sec_r, c_sec)

    # 4. Universal Textile
    draw_c(int(H_PX * 0.49), "PREMIUM TEXTILE MATRIX", f_sec_b, c_prim)
    draw_c(int(H_PX * 0.53), "BESPOKE CUT & SEW CONSTRUCTION", f_sec_r, c_sec)

    # 5. Care Discipline
    draw_c(int(H_PX * 0.60), "WASH CARE DISCIPLINE", f_care_b, c_prim)
    draw_c(int(H_PX * 0.64), "COLD MACHINE WASH 30°C // INSIDE OUT", f_care_r, c_sec)
    draw_c(int(H_PX * 0.675), "DO NOT TUMBLE DRY // AIR DRY IN SHADE", f_care_r, c_sec)
    draw_c(int(H_PX * 0.71), "WARM IRON ON REVERSE // ZERO BLEACH", f_care_r, c_sec)

    # 6. Care Symbols
    sym_y = int(H_PX * 0.78)
    r_sym = int(14 * 300 / 72)
    # Circle
    draw.ellipse([cx - 130 - r_sym, sym_y - r_sym, cx - 130 + r_sym, sym_y + r_sym], outline=c_sym, width=3)
    # Triangle
    draw.polygon([(cx - 40, sym_y - r_sym), (cx - 55, sym_y + r_sym), (cx - 25, sym_y + r_sym)], outline=c_sym, width=3)
    # Iron
    draw.line([(cx + 25, sym_y + r_sym), (cx + 60, sym_y + r_sym)], fill=c_sym, width=3)
    draw.line([(cx + 25, sym_y + r_sym), (cx + 35, sym_y - r_sym / 2)], fill=c_sym, width=3)
    draw.line([(cx + 35, sym_y - r_sym / 2), (cx + 60, sym_y + r_sym)], fill=c_sym, width=3)
    # Square
    draw.rectangle([cx + 105, sym_y - r_sym, cx + 105 + 2 * r_sym, sym_y + r_sym], outline=c_sym, width=3)

    # 7. Origin
    draw_c(int(H_PX * 0.88), "DESIGNED IN INDIA // GRPHX.IN", f_foot_b, c_prim)
    draw_c(int(H_PX * 0.92), "ENGINEERED TO AGE WITH INTENTION", f_foot_r, c_sub)

    img.save(filepath, "PNG")
    return filepath

if __name__ == "__main__":
    print("Generating Black Background & White Background Files...")
    create_master_pdf("black")
    create_master_pdf("white")
    for s in SIZES:
        create_single_pdf(s, "black")
        create_single_pdf(s, "white")
        create_png_image(s, "black")
        create_png_image(s, "white")
    print("Done!")
