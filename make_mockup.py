import os
import math
from PIL import Image, ImageDraw, ImageFont, ImageFilter

MOCKUP_DIR = "/Users/abhiknandy/Documents/GRPHX-Website/scratch/mockups"
os.makedirs(MOCKUP_DIR, exist_ok=True)

DOCS_DIR = "/Users/abhiknandy/Documents"

def create_garment_collar_mockup(is_dark=True, size_letter="M", output_path="mockup.png"):
    W, H = 1400, 1600
    
    # Base fabric color
    if is_dark:
        bg_col = (18, 18, 20)      # Washed black / dark charcoal
        rib_col = (25, 25, 28)     # Collar ribbing
        stitch_col = (35, 35, 40)
        shadow_col = (8, 8, 10)
        ink_col = (245, 245, 248)  # Matte white DTF ink
        sub_ink_col = (180, 185, 192)
    else:
        bg_col = (242, 240, 236)   # Alabaster / Off-white cotton
        rib_col = (232, 230, 224)  # Collar ribbing
        stitch_col = (210, 208, 202)
        shadow_col = (190, 188, 180)
        ink_col = (22, 22, 26)     # Matte black DTF ink
        sub_ink_col = (85, 90, 100)

    # 1. Base canvas
    img = Image.new("RGB", (W, H), bg_col)
    draw = ImageDraw.Draw(img)

    # 2. Add subtle fabric weave texture (slub / heather)
    import random
    random.seed(42)
    tex = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    t_draw = ImageDraw.Draw(tex)
    
    # Horizontal/vertical microscopic weave lines
    step = 4
    for y in range(0, H, step):
        alpha = random.randint(3, 8) if is_dark else random.randint(4, 10)
        col = (255, 255, 255, alpha) if is_dark else (0, 0, 0, alpha)
        t_draw.line([(0, y), (W, y)], fill=col, width=1)
    for x in range(0, W, step):
        alpha = random.randint(2, 6) if is_dark else random.randint(3, 8)
        col = (255, 255, 255, alpha) if is_dark else (0, 0, 0, alpha)
        t_draw.line([(x, 0), (x, H)], fill=col, width=1)
    
    img = Image.alpha_composite(img.convert("RGBA"), tex).convert("RGB")
    draw = ImageDraw.Draw(img)

    # 3. Draw realistic curved collar opening (Rear neckline & shoulder seams)
    # The back neck curve arches across the top
    # Collar band
    collar_y = 380
    c_center_x = W / 2
    
    # Shadow under the inner collar
    for i in range(40, 0, -2):
        alpha = int(40 * (1 - i/40))
        y_offset = collar_y - 20 - i
        s_col = (shadow_col[0], shadow_col[1], shadow_col[2])
        draw.arc([150, y_offset, W - 150, y_offset + 300], start=200, end=340, fill=s_col, width=3)

    # Ribbed collar band (heavy 1.25" crewneck rib)
    rib_h = 75
    for r in range(rib_h):
        y_pos = collar_y - 120 + r
        ratio = r / rib_h
        # Blend color
        r_col = tuple(int(rib_col[c] * (0.85 + 0.3 * math.sin(ratio * math.pi))) for c in range(3))
        draw.arc([140, y_pos, W - 140, y_pos + 320], start=195, end=345, fill=r_col, width=2)
    
    # Collar ribbing vertical knit ribs
    for angle_deg in range(200, 340, 2):
        rad = math.radians(angle_deg)
        rx = 480
        ry = 160
        x1 = c_center_x + rx * math.cos(rad)
        y1 = collar_y + 40 + ry * math.sin(rad)
        x2 = c_center_x + (rx + 65) * math.cos(rad)
        y2 = collar_y + 40 + (ry + 65) * math.sin(rad)
        rib_line_col = tuple(max(0, min(255, rib_col[c] + (-15 if angle_deg % 4 == 0 else 12))) for c in range(3))
        draw.line([(x1, y1), (x2, y2)], fill=rib_line_col, width=1)

    # Twin needle coverstitch along collar base
    draw.arc([145, collar_y + 42, W - 145, collar_y + 362], start=198, end=342, fill=stitch_col, width=2)
    draw.arc([143, collar_y + 48, W - 143, collar_y + 368], start=198, end=342, fill=stitch_col, width=2)

    # Shoulder tape / neck tape seam going left and right
    draw.line([(0, collar_y - 40), (220, collar_y + 60)], fill=stitch_col, width=3)
    draw.line([(W, collar_y - 40), (W - 220, collar_y + 60)], fill=stitch_col, width=3)

    # 4. Now render the DTF Label directly onto the inner neck center!
    # DTF dimensions: approx 480px wide by 620px tall
    label_cx = W // 2
    label_top_y = 540
    
    # Try system fonts
    font_bold_path = "/System/Library/Fonts/HelveticaNeue.ttc"
    if not os.path.exists(font_bold_path):
        font_bold_path = "/System/Library/Fonts/SFNS.ttf"
    
    def get_font(size, bold=False):
        try:
            return ImageFont.truetype(font_bold_path, size, index=1 if bold else 0)
        except:
            try:
                return ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", size, index=1 if bold else 0)
            except:
                return ImageFont.load_default()

    f_brand = get_font(42, bold=True)
    f_sub = get_font(18, bold=True)
    f_size = get_font(68, bold=True)
    f_drop = get_font(19, bold=True)
    f_body = get_font(16, bold=False)
    f_body_bold = get_font(17, bold=True)
    f_care = get_font(15, bold=False)
    f_care_bold = get_font(16, bold=True)
    f_footer = get_font(16, bold=True)
    f_tagline = get_font(14, bold=False)

    # Transparent layer for DTF print
    dtf_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d_draw = ImageDraw.Draw(dtf_layer)

    # Bounding box
    lw = 460
    lh = 600
    lx1 = label_cx - lw // 2
    ly1 = label_top_y
    lx2 = label_cx + lw // 2
    ly2 = label_top_y + lh

    # Hairline outer border & crosshairs
    b_col = ink_col + (70,)
    d_draw.rectangle([lx1, ly1, lx2, ly2], outline=b_col, width=2)
    
    # Crosshairs at corners
    c_len = 14
    d_draw.line([(lx1 + 10, ly1 + 10), (lx1 + 10 + c_len, ly1 + 10)], fill=ink_col + (180,), width=2)
    d_draw.line([(lx1 + 10, ly1 + 10), (lx1 + 10, ly1 + 10 + c_len)], fill=ink_col + (180,), width=2)
    d_draw.line([(lx2 - 10, ly1 + 10), (lx2 - 10 - c_len, ly1 + 10)], fill=ink_col + (180,), width=2)
    d_draw.line([(lx2 - 10, ly1 + 10), (lx2 - 10, ly1 + 10 + c_len)], fill=ink_col + (180,), width=2)
    d_draw.line([(lx1 + 10, ly2 - 10), (lx1 + 10 + c_len, ly2 - 10)], fill=ink_col + (180,), width=2)
    d_draw.line([(lx1 + 10, ly2 - 10), (lx1 + 10, ly2 - 10 - c_len)], fill=ink_col + (180,), width=2)
    d_draw.line([(lx2 - 10, ly2 - 10), (lx2 - 10 - c_len, ly2 - 10)], fill=ink_col + (180,), width=2)
    d_draw.line([(lx2 - 10, ly2 - 10), (lx2 - 10, ly2 - 10 - c_len)], fill=ink_col + (180,), width=2)

    # 1. G R P H X
    brand_txt = "G R P H X"
    d_draw.text((label_cx, ly1 + 35), brand_txt, fill=ink_col + (240,), font=f_brand, anchor="mt")
    d_draw.text((label_cx, ly1 + 85), "STUDIO ARCHIVE // INDIA", fill=sub_ink_col + (200,), font=f_sub, anchor="mt")

    # Divider
    d_draw.line([(lx1 + 40, ly1 + 115), (lx2 - 40, ly1 + 115)], fill=b_col, width=1)

    # 2. Hero Size Box
    sb_size = 90
    sb_x1 = label_cx - sb_size // 2
    sb_y1 = ly1 + 135
    sb_x2 = label_cx + sb_size // 2
    sb_y2 = sb_y1 + sb_size
    d_draw.rectangle([sb_x1, sb_y1, sb_x2, sb_y2], outline=ink_col + (220,), width=3)
    d_draw.text((label_cx, sb_y1 + 45), size_letter, fill=ink_col + (255,), font=f_size, anchor="mm")

    # 3. Collection & Specification
    d_draw.text((label_cx, sb_y2 + 22), "DROP 01 // FOUNDATION", fill=ink_col + (230,), font=f_drop, anchor="mt")
    d_draw.text((label_cx, sb_y2 + 48), "AUTHENTIC STUDIO ARTIFACT", fill=sub_ink_col + (200,), font=f_body, anchor="mt")

    # 4. Fabric Details
    d_draw.text((label_cx, sb_y2 + 78), "PREMIUM TEXTILE MATRIX", fill=ink_col + (220,), font=f_body_bold, anchor="mt")
    d_draw.text((label_cx, sb_y2 + 102), "BESPOKE CUT & SEW CONSTRUCTION", fill=sub_ink_col + (190,), font=f_body, anchor="mt")

    # Divider
    d_draw.line([(lx1 + 50, sb_y2 + 128), (lx2 - 50, sb_y2 + 128)], fill=b_col, width=1)

    # 5. Care instructions
    d_draw.text((label_cx, sb_y2 + 144), "WASH CARE DISCIPLINE", fill=ink_col + (220,), font=f_care_bold, anchor="mt")
    d_draw.text((label_cx, sb_y2 + 168), "COLD MACHINE WASH 30°C // INSIDE OUT", fill=sub_ink_col + (190,), font=f_care, anchor="mt")
    d_draw.text((label_cx, sb_y2 + 188), "DO NOT TUMBLE DRY // AIR DRY IN SHADE", fill=sub_ink_col + (190,), font=f_care, anchor="mt")
    d_draw.text((label_cx, sb_y2 + 208), "WARM IRON ON REVERSE // ZERO BLEACH", fill=sub_ink_col + (190,), font=f_care, anchor="mt")

    # Care icons
    ic_y = sb_y2 + 238
    d_draw.ellipse([label_cx - 90, ic_y - 8, label_cx - 74, ic_y + 8], outline=sub_ink_col + (190,), width=2)
    # triangle
    d_draw.polygon([(label_cx - 35, ic_y + 8), (label_cx - 25, ic_y - 8), (label_cx - 15, ic_y + 8)], outline=sub_ink_col + (190,))
    # iron
    d_draw.line([(label_cx + 15, ic_y + 8), (label_cx + 35, ic_y + 8)], fill=sub_ink_col + (190,), width=2)
    d_draw.line([(label_cx + 15, ic_y + 8), (label_cx + 20, ic_y - 4)], fill=sub_ink_col + (190,), width=2)
    d_draw.line([(label_cx + 20, ic_y - 4), (label_cx + 35, ic_y + 8)], fill=sub_ink_col + (190,), width=2)
    # circle
    d_draw.rectangle([label_cx + 74, ic_y - 8, label_cx + 90, ic_y + 8], outline=sub_ink_col + (190,), width=2)

    # 6. Origin & Website
    d_draw.text((label_cx, ly2 - 44), "DESIGNED IN INDIA // GRPHX.IN", fill=ink_col + (230,), font=f_footer, anchor="mt")
    d_draw.text((label_cx, ly2 - 22), "ENGINEERED TO AGE WITH INTENTION", fill=sub_ink_col + (180,), font=f_tagline, anchor="mt")

    # Subtle matte print texture over ink (soft blur and blend)
    dtf_layer_blurred = dtf_layer.filter(ImageFilter.GaussianBlur(radius=0.4))

    # Composite print on garment
    final_img = Image.alpha_composite(img.convert("RGBA"), dtf_layer_blurred)
    final_img.convert("RGB").save(output_path, quality=95)
    print("Mockup saved:", output_path)

if __name__ == "__main__":
    create_garment_collar_mockup(is_dark=True, size_letter="L", output_path=os.path.join(MOCKUP_DIR, "GRPHX_DTF_Black_Garment_Mockup.jpg"))
    create_garment_collar_mockup(is_dark=False, size_letter="M", output_path=os.path.join(MOCKUP_DIR, "GRPHX_DTF_White_Garment_Mockup.jpg"))
    # Also save to Documents
    create_garment_collar_mockup(is_dark=True, size_letter="L", output_path=os.path.join(DOCS_DIR, "GRPHX_DTF_Black_Garment_Mockup.jpg"))
    create_garment_collar_mockup(is_dark=False, size_letter="M", output_path=os.path.join(DOCS_DIR, "GRPHX_DTF_White_Garment_Mockup.jpg"))
