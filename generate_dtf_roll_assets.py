import os
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from PIL import Image, ImageDraw, ImageFont

OUTPUT_DIR = "/Users/abhiknandy/Documents/GRPHX-Website/GRPHX_DTF_Roll_Files"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Exact label physical dimensions
# Width: 55mm (155.9 pt), Height: 75mm (212.6 pt)
LABEL_W_MM = 55
LABEL_H_MM = 75
PT_PER_MM = 72 / 25.4
W_PT = LABEL_W_MM * PT_PER_MM
H_PT = LABEL_H_MM * PT_PER_MM

# 300 DPI dimensions for raster PNG
DPI = 300
PX_PER_MM = DPI / 25.4
W_PX = int(LABEL_W_MM * PX_PER_MM) # ~649 px
H_PX = int(LABEL_H_MM * PX_PER_MM) # ~885 px

SIZES = ["S", "M", "L", "XL"]

def create_single_vector_pdf(size_letter, color_variant="white"):
    """
    Creates a single transparent vector PDF with exact bounding box.
    Zero background fill, pure floating vector text.
    """
    filename = os.path.join(OUTPUT_DIR, f"GRPHX_DTF_{size_letter}_{color_variant.capitalize()}_Vector.pdf")
    c = canvas.Canvas(filename, pagesize=(W_PT, H_PT))
    
    # Text colors
    if color_variant.lower() == "white":
        text_primary = colors.HexColor("#FFFFFF")
        text_secondary = colors.HexColor("#D1D5DB")
        text_subtle = colors.HexColor("#9CA3AF")
    else: # Pure K black
        text_primary = colors.HexColor("#000000")
        text_secondary = colors.HexColor("#374151")
        text_subtle = colors.HexColor("#6B7280")
        
    cx = W_PT / 2
    
    # 1. G R P H X Brand Logotype
    c.setFont("Helvetica-Bold", 13.5)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, H_PT - 24, "G R P H X")
    
    c.setFont("Helvetica-Bold", 6.2)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, H_PT - 33, "STUDIO ARCHIVE // INDIA")
    
    # 2. Hero Size Letter
    c.setFont("Helvetica-Bold", 24 if len(size_letter) == 1 else 20)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, H_PT - 65, size_letter)
    
    # 3. Collection Specification
    c.setFont("Helvetica-Bold", 6.8)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, H_PT - 83, "DROP 01 // FOUNDATION")
    
    c.setFont("Helvetica", 6.0)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, H_PT - 92, "AUTHENTIC STUDIO ARTIFACT")
    
    # 4. Universal Textile Matrix
    c.setFont("Helvetica-Bold", 6.2)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, H_PT - 108, "PREMIUM TEXTILE MATRIX")
    
    c.setFont("Helvetica", 5.6)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, H_PT - 116, "BESPOKE CUT & SEW CONSTRUCTION")
    
    # 5. Care Discipline
    c.setFont("Helvetica-Bold", 5.8)
    c.setFillColor(text_primary)
    c.drawCentredString(cx, H_PT - 131, "WASH CARE DISCIPLINE")
    
    c.setFont("Helvetica", 5.2)
    c.setFillColor(text_secondary)
    c.drawCentredString(cx, H_PT - 140, "COLD MACHINE WASH 30°C // INSIDE OUT")
    c.drawCentredString(cx, H_PT - 148, "DO NOT TUMBLE DRY // AIR DRY IN SHADE")
    c.drawCentredString(cx, H_PT - 156, "WARM IRON ON REVERSE // ZERO BLEACH")
    
    # 6. Minimal Care Symbols
    c.setStrokeColor(text_secondary)
    c.setLineWidth(0.65)
    sym_y = H_PT - 169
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
    
    c.showPage()
    c.save()
    print(f"Generated Vector PDF: {filename}")

def create_single_transparent_png(size_letter, color_variant="white"):
    """
    Creates a 300 DPI Transparent PNG (RGBA) for RIP software like Maintop/AcroRIP/Photoprint.
    """
    filename = os.path.join(OUTPUT_DIR, f"GRPHX_DTF_{size_letter}_{color_variant.capitalize()}_300DPI.png")
    img = Image.new("RGBA", (W_PX, H_PX), (0, 0, 0, 0)) # Pure transparent
    draw = ImageDraw.Draw(img)
    
    # System font paths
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
        print(f"Font loading fallback: {e}")
        f_brand = f_subbrand = f_size = f_sec_b = f_sec_r = f_care_b = f_care_r = f_foot_b = f_foot_r = ImageFont.load_default()

    if color_variant.lower() == "white":
        c_prim = (255, 255, 255, 255)
        c_sec = (220, 225, 230, 255)
        c_sub = (170, 175, 185, 255)
    else:
        c_prim = (10, 10, 10, 255)
        c_sec = (60, 65, 75, 255)
        c_sub = (110, 115, 125, 255)

    cx = W_PX / 2

    # Draw centered helper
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

    # 6. Care Symbols (clean shapes)
    sym_y = int(H_PX * 0.78)
    r_sym = int(14 * 300 / 72)
    # Circle
    draw.ellipse([cx - 130 - r_sym, sym_y - r_sym, cx - 130 + r_sym, sym_y + r_sym], outline=c_sec, width=3)
    # Triangle
    draw.polygon([(cx - 40, sym_y - r_sym), (cx - 55, sym_y + r_sym), (cx - 25, sym_y + r_sym)], outline=c_sec, width=3)
    # Iron
    draw.line([(cx + 25, sym_y + r_sym), (cx + 60, sym_y + r_sym)], fill=c_sec, width=3)
    draw.line([(cx + 25, sym_y + r_sym), (cx + 35, sym_y - r_sym / 2)], fill=c_sec, width=3)
    draw.line([(cx + 35, sym_y - r_sym / 2), (cx + 60, sym_y + r_sym)], fill=c_sec, width=3)
    # Square
    draw.rectangle([cx + 105, sym_y - r_sym, cx + 105 + 2 * r_sym, sym_y + r_sym], outline=c_sec, width=3)

    # 7. Origin
    draw_c(int(H_PX * 0.88), "DESIGNED IN INDIA // GRPHX.IN", f_foot_b, c_prim)
    draw_c(int(H_PX * 0.92), "ENGINEERED TO AGE WITH INTENTION", f_foot_r, c_sub)

    img.save(filename, "PNG")
    print(f"Generated Transparent PNG: {filename}")

if __name__ == "__main__":
    for s in SIZES:
        create_single_vector_pdf(s, "white")
        create_single_vector_pdf(s, "black")
        create_single_transparent_png(s, "white")
        create_single_transparent_png(s, "black")
