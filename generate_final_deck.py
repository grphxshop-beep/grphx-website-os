import os
import sys
from PIL import Image as PILImage
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, PageBreak, KeepTogether, HRFlowable
)
from reportlab.pdfgen import canvas

MEDIA_DIR = "/Users/abhiknandy/.gemini/antigravity/brain/59111298-d17f-4661-aab0-a9ff9699815a/.user_uploaded"
OUTPUT_PDF = "/Users/abhiknandy/Documents/GRPHX-Website/GRPHX_Winter_Collection_Pitch_Deck.pdf"
DOCS_PDF = "/Users/abhiknandy/Documents/GRPHX_Winter_Collection_Pitch_Deck.pdf"
CACHE_DIR = "/Users/abhiknandy/Documents/GRPHX-Website/scratch/deck_img_cache"
os.makedirs(CACHE_DIR, exist_ok=True)

def fit_image(filename, target_w, target_h, crop_square=False):
    src = os.path.join(MEDIA_DIR, filename)
    if not os.path.exists(src):
        return None
    cache_path = os.path.join(CACHE_DIR, f"final_{int(target_w)}_{int(target_h)}_{crop_square}_{filename}")
    if os.path.exists(cache_path):
        return cache_path
    try:
        with PILImage.open(src) as img:
            img = img.convert("RGB")
            orig_w, orig_h = img.size
            if crop_square:
                min_dim = min(orig_w, orig_h)
                left = (orig_w - min_dim) / 2
                top = (orig_h - min_dim) / 2
                img = img.crop((left, top, left + min_dim, top + min_dim))
                img = img.resize((int(target_w * 2), int(target_h * 2)), PILImage.Resampling.LANCZOS)
            else:
                ratio = min((target_w * 2) / orig_w, (target_h * 2) / orig_h)
                new_size = (int(orig_w * ratio), int(orig_h * ratio))
                img = img.resize(new_size, PILImage.Resampling.LANCZOS)
            img.save(cache_path, "JPEG", quality=92)
        return cache_path
    except Exception as e:
        print(f"Error {filename}: {e}")
        return src

class EditorialCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_decorations(self, total_pages):
        w, h = 792, 612
        self.saveState()
        if self._pageNumber == 1:
            self.setStrokeColor(colors.HexColor("#E5E7EB"))
            self.setLineWidth(1)
            self.rect(25, 25, w - 50, h - 50, fill=0, stroke=1)
            self.restoreState()
            return

        self.setStrokeColor(colors.HexColor("#E5E7EB"))
        self.setLineWidth(0.75)
        self.line(35, h - 35, w - 35, h - 35)

        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(colors.HexColor("#6B7280"))
        self.drawString(35, h - 26, "GRPHX // DROP 1 LAUNCH ARCHITECTURE (255 UNITS)")
        self.drawRightString(w - 35, h - 26, "TRANSITIONAL / SUMMER '27 // 2 JEANS + 2 TRACKPANTS")

        self.line(35, 30, w - 35, 30)

        self.setFont("Helvetica", 8)
        self.drawString(35, 18, "CONFIDENTIAL // READY-STOCK SOURCING & FINANCIAL ALLOCATION")
        self.drawRightString(w - 35, 18, f"SLIDE {self._pageNumber} OF {total_pages}")
        self.restoreState()

def build_pdf():
    doc = SimpleDocTemplate(
        OUTPUT_PDF,
        pagesize=landscape(letter),
        leftMargin=35,
        rightMargin=35,
        topMargin=45,
        bottomMargin=40
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        'CoverTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=32,
        leading=36,
        textColor=colors.HexColor("#0A0A0A")
    )

    subtitle_style = ParagraphStyle(
        'CoverSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#1F2937")
    )

    body_meta = ParagraphStyle(
        'CoverMeta',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=14,
        textColor=colors.HexColor("#4B5563")
    )

    slide_title = ParagraphStyle(
        'SlideTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=16,
        leading=20,
        textColor=colors.HexColor("#0A0A0A")
    )

    slide_subtitle = ParagraphStyle(
        'SlideSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=12.5,
        textColor=colors.HexColor("#6B7280")
    )

    h2_dark = ParagraphStyle(
        'H2Dark',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=10,
        leading=13,
        textColor=colors.HexColor("#111827")
    )

    body_text = ParagraphStyle(
        'BodyDark',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7.8,
        leading=10.8,
        textColor=colors.HexColor("#374151")
    )

    body_bold = ParagraphStyle(
        'BodyBold',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=7.8,
        leading=10.8,
        textColor=colors.HexColor("#111827")
    )

    card_title = ParagraphStyle(
        'CardTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#0A0A0A")
    )

    card_meta = ParagraphStyle(
        'CardMeta',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7.2,
        leading=9.8,
        textColor=colors.HexColor("#4B5563")
    )

    card_price = ParagraphStyle(
        'CardPrice',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=7.8,
        leading=10.5,
        textColor=colors.HexColor("#059669")
    )

    def make_card(flowables, width=170, bg="#F9FAFB", border="#E5E7EB", padding=6):
        t = Table([[flowables]], colWidths=[width])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor(bg)),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor(border)),
            ('LEFTPADDING', (0,0), (-1,-1), padding),
            ('RIGHTPADDING', (0,0), (-1,-1), padding),
            ('TOPPADDING', (0,0), (-1,-1), padding),
            ('BOTTOMPADDING', (0,0), (-1,-1), padding),
        ]))
        return t

    def make_product_card(img_flowable, title_str, meta_str, price_str):
        content = [
            img_flowable,
            Spacer(1, 4),
            Paragraph(title_str, card_title),
            Spacer(1, 3),
            Paragraph(meta_str, card_meta),
            Spacer(1, 3),
            Paragraph(price_str, card_price)
        ]
        return make_card(content, width=172, bg="#FFFFFF", border="#E5E7EB", padding=5)

    story = []

    # =========================================================================
    # SLIDE 1: COVER
    # =========================================================================
    story.append(Spacer(1, 15))
    story.append(Paragraph("GRPHX", ParagraphStyle('CoverBrand', parent=title_style, fontSize=16, leading=18, textColor=colors.HexColor("#4B5563"))))
    story.append(Spacer(1, 4))
    story.append(Paragraph("THE INAUGURAL LAUNCH CAPSULE (DROP 1)", title_style))
    story.append(Spacer(1, 6))
    story.append(Paragraph("2 JEANS + 2 TRACKPANTS FOUNDATION // 18 SKUS // 255-UNIT BUFFER BATCH", subtitle_style))
    story.append(Spacer(1, 14))

    hr = HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#111827"), spaceBefore=0, spaceAfter=14)
    story.append(hr)

    c_meta1 = [
        Paragraph("<b>EXECUTIVE OVERVIEW</b>", h2_dark),
        Spacer(1, 4),
        Paragraph("• <b>Brand:</b> GRPHX (High-End D2C Streetwear Label)<br/>"
                  "• <b>Primary Markets:</b> South & West India (Mumbai, Pune, Bengaluru, Goa, Hyd)<br/>"
                  "• <b>Drop Framework:</b> The 15-Day Cadence Engine (Agile Lean Launch)<br/>"
                  "• <b>Drop 1 Foundation:</b> 2 Sculptural Denim Jeans + 2 Balloon Trackpants, Vegan Leather & Tech Overshirts, Tencel™ Knits, Built-In Bra Tanks & Silver Hardware.", body_text)
    ]

    c_meta2 = [
        Paragraph("<b>CAPITAL & UNIT ECONOMICS</b>", h2_dark),
        Spacer(1, 4),
        Paragraph("• <b>Total Production Outlay (COGS):</b> ₹2,40,322 (~₹2.40 Lakhs)<br/>"
                  "• <b>Total Projected Gross Revenue:</b> ₹6,94,045 (~₹6.94 Lakhs)<br/>"
                  "• <b>Projected Gross Profit:</b> ₹4,53,723<br/>"
                  "• <b>Blended Gross Margin:</b> <b>65.4%</b><br/>"
                  "• <b>Apparel Ratio:</b> 13 units/SKU (S:3, M:4, L:4, XL:2 or S:4, M:5, L:4) | Acc: 20 units/SKU", body_text)
    ]

    c_meta3 = [
        Paragraph("<b>BOTTOM-WEAR DYNAMICS</b>", h2_dark),
        Spacer(1, 4),
        Paragraph("• <b>2 Sculptural Jeans:</b> 'Origami' Skater Denim + 'Abyss' 3D Wave Runway Denim (Landed ₹2,592, MSRP ₹6,499).<br/>"
                  "• <b>2 Balloon Trackpants:</b> 'Velocity' 3-Stripe Trackpant (Black) + 'Static' Cargo Sweats (Grey).<br/>"
                  "• <b>Botanical Luxury:</b> Certified 100% Tencel™ knitwear at ₹3,499 retail.<br/>"
                  "• <b>Nightlife Statement:</b> Vegan PU Leather Boxy Overshirt at ₹3,999 retail.", body_text)
    ]

    t_meta = Table([[make_card(c_meta1, width=225), make_card(c_meta2, width=225), make_card(c_meta3, width=225)]], colWidths=[237, 237, 238])
    t_meta.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(t_meta)
    story.append(Spacer(1, 14))

    meta_footer = [
        Paragraph("<b>DOCUMENT CLASSIFICATION:</b> CONFIDENTIAL // INTERNAL ORDER & INVESTOR LAUNCH STRATEGY. PREPARED NOVEMBER 2026 FOR PRODUCTION DEPLOYMENT.", body_meta)
    ]
    t_mf = Table([[meta_footer]], colWidths=[712])
    t_mf.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_mf)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 2: THE 15-DAY DROP CADENCE & 90-DAY AUDIT
    # =========================================================================
    story.append(Paragraph("01 // THE OPERATING ENGINE: 15-DAY DROP CADENCE & 90-DAY AUDIT", slide_title))
    story.append(Paragraph("Why releasing tightly curated capsules every 15 days destroys inventory risk and maximizes social hype.", slide_subtitle))
    story.append(Spacer(1, 10))

    cad_1 = [
        Paragraph("1. THE 15-DAY DROP ENGINE", h2_dark),
        Spacer(1, 4),
        Paragraph("• <b>Continuous Algorithmic Hype:</b> Traditional brands launch once every 4 months and fade. Releasing a tight drop every 15 days gives Instagram and TikTok an endless content loop.<br/>"
                  "• <b>Scarcity Drives 48-Hour Sell-Outs:</b> With only 13 units per apparel SKU, customers learn that hesitation means missing out forever.<br/>"
                  "• <b>Self-Funding Cash Velocity:</b> Early customer orders fund the air freight and manufacturing of subsequent capsules, eliminating heavy bank debt.", body_text)
    ]

    cad_2 = [
        Paragraph("2. BALANCED 2 JEANS + 2 TRACKS", h2_dark),
        Spacer(1, 4),
        Paragraph("• <b>Dual Aesthetic Pillars:</b> Launching 2 denim jeans + 2 trackpants captures both heavy architectural street style and relaxed athleisure lounge.<br/>"
                  "• <b>Flagship Runway Pricing:</b> The 'Abyss' 3D Wave Denim (Landed ₹2,592) retails at ₹6,499, cementing luxury positioning.<br/>"
                  "• <b>Universal Sizing Coverage:</b> Trackpants offer drawstring ease, while jeans offer rigid, structured sculptural volume.", body_text)
    ]

    cad_3 = [
        Paragraph("3. THE 90-DAY 'TEST & VAULT' AUDIT", h2_dark),
        Spacer(1, 4),
        Paragraph("• <b>Tier 1: Core Icons (Sold Out <14 Days):</b> Domestic scale in India (Tirupur/Surat) at 100–200 units, slashing COGS by 35% and boosting margin to 70%+.<br/>"
                  "• <b>Tier 2: Vaulted Artifacts (Sold in 30–45 Days):</b> Marked 'SOLD OUT - ARCHIVED'. Never restocked to build long-term brand prestige.<br/>"
                  "• <b>Tier 3: Laggards:</b> Quietly bundled into high-value VIP orders. <b>Zero discount sales</b> to protect luxury positioning.", body_text)
    ]

    t_cad = Table([[make_card(cad_1, width=225), make_card(cad_2, width=225), make_card(cad_3, width=225)]], colWidths=[237, 237, 238])
    t_cad.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(t_cad)
    story.append(Spacer(1, 10))

    banner_cad = [
        Paragraph("<b>CAPITAL PROTECTION ADVANTAGE:</b> By capping initial sample production to 13 units/SKU across 18 styles (255 units total), total downside risk is strictly limited to <b>₹2.40 Lakhs</b>. Every rupee of profit is immediately recycled into validated bestsellers.", body_text)
    ]
    t_bc = Table([[banner_cad]], colWidths=[712])
    t_bc.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_bc)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 3: ZERO-FRICTION SIZING & REGIONAL CLIMATE ARCHITECTURE
    # =========================================================================
    story.append(Paragraph("02 // ZERO-FRICTION DESIGN & PAN-INDIA CLIMATE ALIGNMENT", slide_title))
    story.append(Paragraph("Balancing rigid sculptural denim with elastic trackpants, built-in bra cups, and breathable botanical textiles.", slide_subtitle))
    story.append(Spacer(1, 10))

    geo_1 = [
        Paragraph("1. WEST & SOUTH INDIA CLIMATE REALITY", h2_dark),
        Spacer(1, 4),
        Paragraph("• <b>Mild Winters & Endless Summer:</b> Mumbai, Pune, Bengaluru, Goa, and Hyderabad experience 25°C–32°C daytime temperatures year-round. Heavy winter puffer jackets fail commercially.<br/>"
                  "• <b>Transitional Nightwear:</b> Streetwear consumers need open, breezy outerwear (vegan leather short-sleeve shirts, technical poplin) worn over sculpted tanks.<br/>"
                  "• <b>10-Month Usability:</b> Every SKU in Drop 1 remains fully wearable through April, May, and monsoon season.", body_text)
    ]

    geo_2 = [
        Paragraph("2. SCULPTURAL BOTTOM-WEAR FIT", h2_dark),
        Spacer(1, 4),
        Paragraph("• <b>Rigid Architectural Denim:</b> Hand-washed 13.5–14 oz denim engineered with exaggerated pooling cuffs to stack over chunky sneakers.<br/>"
                  "• <b>Flexible Balloon Trackpants:</b> 100% elastic waistbands with heavy braided drawstrings. Size S fits 26–29; Size M fits 30–33; Size L fits 33–36.<br/>"
                  "• <b>Unisex Drape:</b> Oversized curved knee darts create an aggressive street silhouette for both men and women.", body_text)
    ]

    geo_3 = [
        Paragraph("3. PROBLEM-SOLVING TEXTILES", h2_dark),
        Spacer(1, 4),
        Paragraph("• <b>Built-In 1.2cm Breathable Bra Pads:</b> The 'Aura' tank eliminates the #1 frustration of strapless/racerback tops, creating an instant viral selling proposition.<br/>"
                  "• <b>Botanical Tencel™ Lyocell:</b> Naturally cooling touch, hypoallergenic, and fluid second-skin drape that thrives in tropical humidity.<br/>"
                  "• <b>Heavyweight French Terry:</b> 340–380 GSM loopback cotton that maintains a sculptural balloon drape without overheating.", body_text)
    ]

    t_geo = Table([[make_card(geo_1, width=225), make_card(geo_2, width=225), make_card(geo_3, width=225)]], colWidths=[237, 237, 238])
    t_geo.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(t_geo)
    story.append(Spacer(1, 10))

    banner_geo = [
        Paragraph("<b>UNISEX CO-ORD ENGINE:</b> Every top in Drop 1 is color-mapped to match the denim and trackpants. A female buyer pairing the Heather Grey 'Aura' Tank (₹1,699) with the Heather Grey 'Static' Cargo Sweats (₹3,299) creates an automated <b>₹4,998 Average Order Value (AOV)</b>.", body_text)
    ]
    t_bg = Table([[banner_geo]], colWidths=[712])
    t_bg.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_bg)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 4: CATEGORY 1 - SCULPTURAL BOTTOMS (2 JEANS + 2 TRACKPANTS — 52 UNITS)
    # =========================================================================
    story.append(Paragraph("03 // CATEGORY 1: SCULPTURAL BOTTOMS (2 JEANS + 2 TRACKPANTS — 52 UNITS)", slide_title))
    story.append(Paragraph("Two architectural deconstructed jeans + two heavyweight balloon trackpants. 13 units per style.", slide_subtitle))
    story.append(Spacer(1, 8))

    b1_img = fit_image("media_1795233090770_6687646c.jpg", 145, 175)
    b2_img = fit_image("media_1795234189541_8dcd628d.jpg", 145, 175)
    b3_img = fit_image("media_1795233286684_88cf3583.jpg", 145, 175)
    if not b3_img:
        b3_img = fit_image("media_1795220649080_c17a9b6d.jpg", 145, 175)
    b4_img = fit_image("media_1795234513666_b0dba665.jpg", 145, 175)

    card_b1 = make_product_card(
        Image(b1_img, width=130, height=150) if b1_img else Paragraph("IMG", body_text),
        "01. Origami Skater Denim",
        "• <b>SKU:</b> GRPHX-W24-DN01 | Washed Black<br/>"
        "• 13.5 oz vintage whisker wash denim<br/>"
        "• 3D folded origami side pocket detail<br/>"
        "• <b>Qty:</b> 13 units (28:3, 30:4, 32:4, 34:2)<br/>"
        "• <b>Landed COGS:</b> ₹1,350",
        "<b>MSRP: ₹4,499 | Margin: 70.0%</b>"
    )
    card_b2 = make_product_card(
        Image(b2_img, width=130, height=150) if b2_img else Paragraph("IMG", body_text),
        "02. Abyss 3D Wave Denim",
        "• <b>SKU:</b> GRPHX-W24-DN02 | Carbon Tint<br/>"
        "• 14 oz rigid denim, multi-wave panels<br/>"
        "• <b>Runway Flagship Statement Piece</b><br/>"
        "• <b>Qty:</b> 13 units (28:3, 30:4, 32:4, 34:2)<br/>"
        "• <b>Landed COGS:</b> ₹2,592",
        "<b>MSRP: ₹6,499 | Margin: 60.1%</b>"
    )
    card_b3 = make_product_card(
        Image(b3_img, width=130, height=150) if b3_img else Paragraph("IMG", body_text),
        "03. Velocity 3-Stripe Trackpant",
        "• <b>SKU:</b> GRPHX-W24-BT01 | Jet Black<br/>"
        "• 340 GSM heavy French terry fleece<br/>"
        "• Curved athletic side racing stripes<br/>"
        "• <b>Qty:</b> 13 units (S:3, M:4, L:4, XL:2)<br/>"
        "• <b>Landed COGS:</b> ₹890",
        "<b>MSRP: ₹3,299 | Margin: 73.0%</b>"
    )
    card_b4 = make_product_card(
        Image(b4_img, width=130, height=150) if b4_img else Paragraph("IMG", body_text),
        "04. Static Balloon Cargo Sweat",
        "• <b>SKU:</b> GRPHX-W24-BT02 | Heather Grey<br/>"
        "• 360 GSM heavyweight looped fleece<br/>"
        "• Dual 3D cargo side flap pockets<br/>"
        "• <b>Qty:</b> 13 units (S:3, M:4, L:4, XL:2)<br/>"
        "• <b>Landed COGS:</b> ₹1,050",
        "<b>MSRP: ₹3,299 | Margin: 68.2%</b>"
    )

    row_b = Table([[card_b1, card_b2, card_b3, card_b4]], colWidths=[178, 178, 178, 178])
    row_b.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(row_b)
    story.append(Spacer(1, 8))

    b_summary = [
        Paragraph("<b>CATEGORY FINANCIALS:</b> 52 total units (2 Jeans + 2 Trackpants). Total Category COGS: <b>₹76,466</b>. Projected Gross Revenue: <b>₹2,28,748</b>. Gross Profit: <b>₹1,52,282 (66.6% Margin)</b>. Combines high-ticket luxury denim with viral everyday sweats.", body_text)
    ]
    t_bs = Table([[b_summary]], colWidths=[712])
    t_bs.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t_bs)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 5: CATEGORY 2 - ARCHITECTURAL & UTILITY OVERSHIRTS (4 SKUS - 52 UNITS)
    # =========================================================================
    story.append(Paragraph("04 // CATEGORY 2: ARCHITECTURAL & UTILITY OVERSHIRTS (4 SKUS - 52 UNITS)", slide_title))
    story.append(Paragraph("High-ticket unisex outerwear designed for mild winter nights & open summer layering. 13 units per style.", slide_subtitle))
    story.append(Spacer(1, 8))

    s1_img = fit_image("media_1795236016451_a791ed10.jpg", 145, 175)
    s2_img = fit_image("media_1795235339481_756134f2.jpg", 145, 175)
    s3_img = fit_image("media_1795235339477_07656436.jpg", 145, 175)
    s4_img = fit_image("media_1795235339501_e3c3feb6.jpg", 145, 175)

    card_s1 = make_product_card(
        Image(s1_img, width=130, height=150) if s1_img else Paragraph("IMG", body_text),
        "05. Alabaster Vegan Leather Shirt",
        "• <b>SKU:</b> GRPHX-W24-SH01 | Bone Alabaster<br/>"
        "• Premium matte PU vegan leather<br/>"
        "• Architectural snap buttons, flap pockets<br/>"
        "• <b>Qty:</b> 13 units (S:3, M:4, L:4, XL:2)<br/>"
        "• <b>Landed COGS:</b> ₹1,450",
        "<b>MSRP: ₹3,999 | Margin: 63.7%</b>"
    )
    card_s2 = make_product_card(
        Image(s2_img, width=130, height=150) if s2_img else Paragraph("IMG", body_text),
        "06. Tactic Multi-Pocket Shirt",
        "• <b>SKU:</b> GRPHX-W24-SH02 | Carbon Black<br/>"
        "• Crisp technical gorpcore poplin<br/>"
        "• 4-pocket 3D cargo architecture<br/>"
        "• <b>Qty:</b> 13 units (S:3, M:4, L:4, XL:2)<br/>"
        "• <b>Landed COGS:</b> ₹980",
        "<b>MSRP: ₹3,299 | Margin: 70.3%</b>"
    )
    card_s3 = make_product_card(
        Image(s3_img, width=130, height=150) if s3_img else Paragraph("IMG", body_text),
        "07. Tactic Multi-Pocket Shirt",
        "• <b>SKU:</b> GRPHX-W24-SH03 | Bone White<br/>"
        "• Crisp technical gorpcore poplin<br/>"
        "• Relaxed Japanese City-Boy drape<br/>"
        "• <b>Qty:</b> 13 units (S:3, M:4, L:4, XL:2)<br/>"
        "• <b>Landed COGS:</b> ₹980",
        "<b>MSRP: ₹3,299 | Margin: 70.3%</b>"
    )
    card_s4 = make_product_card(
        Image(s4_img, width=130, height=150) if s4_img else Paragraph("IMG", body_text),
        "08. Grid Boxy Camp-Collar",
        "• <b>SKU:</b> GRPHX-W24-SH04 | Monochrome Grid<br/>"
        "• Breathable cotton-linen blend check<br/>"
        "• Boxy cropped workwear cut, red tag<br/>"
        "• <b>Qty:</b> 13 units (S:3, M:4, L:4, XL:2)<br/>"
        "• <b>Landed COGS:</b> ₹880",
        "<b>MSRP: ₹2,999 | Margin: 70.7%</b>"
    )

    row_s = Table([[card_s1, card_s2, card_s3, card_s4]], colWidths=[178, 178, 178, 178])
    row_s.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(row_s)
    story.append(Spacer(1, 8))

    s_summary = [
        Paragraph("<b>CATEGORY FINANCIALS:</b> 52 total units. Total Category COGS: <b>₹55,770</b>. Projected Gross Revenue: <b>₹1,76,748</b>. Gross Profit: <b>₹1,20,978 (68.4% Margin)</b>. High-ticket items driving substantial top-line revenue.", body_text)
    ]
    t_ss = Table([[s_summary]], colWidths=[712])
    t_ss.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t_ss)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 6: CATEGORY 3 - SCULPTURAL STATEMENT TOPS & KNITS (4 SKUS - 52 UNITS)
    # =========================================================================
    story.append(Paragraph("05 // CATEGORY 3: SCULPTURAL STATEMENT TOPS & KNITS (4 SKUS - 52 UNITS)", slide_title))
    story.append(Paragraph("Botanical Tencel™, cyber-sport half-zips, and viral built-in bra tanks. 13 units per style (S:4, M:5, L:4).", slide_subtitle))
    story.append(Spacer(1, 8))

    k1_img = fit_image("media_1795236909049_59375c37.jpg", 145, 175)
    k2_img = fit_image("media_1795237176138_875e72a2.jpg", 145, 175)
    k3_img = fit_image("media_1795235013285_70e40164.jpg", 145, 175)
    k4_img = fit_image("media_1795235013267_f65e1f68.jpg", 145, 175)

    card_k1 = make_product_card(
        Image(k1_img, width=130, height=150) if k1_img else Paragraph("IMG", body_text),
        "09. Aether Asymmetric Knit",
        "• <b>SKU:</b> GRPHX-W24-KN01 | Oat Dune<br/>"
        "• 100% Certified Botanical Tencel™<br/>"
        "• Fluid liquid drape, clavicle cutout<br/>"
        "• <b>Qty:</b> 13 units (S:4, M:5, L:4)<br/>"
        "• <b>Landed COGS:</b> ₹1,550",
        "<b>MSRP: ₹3,499 | Margin: 55.7%</b>"
    )
    card_k2 = make_product_card(
        Image(k2_img, width=130, height=150) if k2_img else Paragraph("IMG", body_text),
        "10. Apex Ergonomic Half-Zip",
        "• <b>SKU:</b> GRPHX-W24-HZ01 | Butter Cream<br/>"
        "• Mock-neck quarter zip, flatlock piping<br/>"
        "• Mirrors Velocity trackpant stripes<br/>"
        "• <b>Qty:</b> 13 units (S:4, M:5, L:4)<br/>"
        "• <b>Landed COGS:</b> ₹1,392",
        "<b>MSRP: ₹2,999 | Margin: 53.6%</b>"
    )
    card_k3 = make_product_card(
        Image(k3_img, width=130, height=150) if k3_img else Paragraph("IMG", body_text),
        "11. Aura Double-Strap Tank",
        "• <b>SKU:</b> GRPHX-W24-TN01 | Jet Black<br/>"
        "• Built-in 1.2cm breathable bra cups<br/>"
        "• Double cutout straps, zero-bra needed<br/>"
        "• <b>Qty:</b> 13 units (S:4, M:5, L:4)<br/>"
        "• <b>Landed COGS:</b> ₹780",
        "<b>MSRP: ₹1,699 | Margin: 54.1%</b>"
    )
    card_k4 = make_product_card(
        Image(k4_img, width=130, height=150) if k4_img else Paragraph("IMG", body_text),
        "12. Aura Double-Strap Tank",
        "• <b>SKU:</b> GRPHX-W24-TN02 | Heather Grey<br/>"
        "• Built-in 1.2cm breathable bra cups<br/>"
        "• Exact co-ord match with grey sweats<br/>"
        "• <b>Qty:</b> 13 units (S:4, M:5, L:4)<br/>"
        "• <b>Landed COGS:</b> ₹780",
        "<b>MSRP: ₹1,699 | Margin: 54.1%</b>"
    )

    row_k = Table([[card_k1, card_k2, card_k3, card_k4]], colWidths=[178, 178, 178, 178])
    row_k.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(row_k)
    story.append(Spacer(1, 8))

    k_summary = [
        Paragraph("<b>CATEGORY FINANCIALS:</b> 52 total units. Total Category COGS: <b>₹58,526</b>. Projected Gross Revenue: <b>₹1,28,648</b>. Gross Profit: <b>₹70,122 (54.5% Margin)</b>. Highly viral social hooks with high organic shareability.", body_text)
    ]
    t_ks = Table([[k_summary]], colWidths=[712])
    t_ks.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t_ks)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 7: CATEGORY 4 - SECOND-SKIN MOCK-NECK TOPS & CO-ORD BUNDLING (39 UNITS)
    # =========================================================================
    story.append(Paragraph("06 // CATEGORY 4: 'SECOND-SKIN' MOCK-NECKS & BUNDLING ARCHITECTURE", slide_title))
    story.append(Paragraph("High-margin base layers paired with automated co-ord bundles to scale Average Order Value (AOV).", slide_subtitle))
    story.append(Spacer(1, 8))

    ss1_img = fit_image("media_1795233559459_7c556490.jpg", 145, 175)
    ss2_img = fit_image("media_1795233559453_871e85c8.jpg", 145, 175)
    ss3_img = fit_image("media_1795233559433_47c48e1d.jpg", 145, 175)
    ss4_img = fit_image("media_1795235013356_8f34344a.jpg", 145, 175)

    card_ss1 = make_product_card(
        Image(ss1_img, width=130, height=150) if ss1_img else Paragraph("IMG", body_text),
        "13. Second-Skin Mock-Neck",
        "• <b>SKU:</b> GRPHX-W24-SS01 | Pitch Black<br/>"
        "• Micro-ribbed high-stretch modal blend<br/>"
        "• Subtle mock collar, flared long cuffs<br/>"
        "• <b>Qty:</b> 13 units (S:4, M:5, L:4)<br/>"
        "• <b>Landed COGS:</b> ₹840",
        "<b>MSRP: ₹1,999 | Margin: 58.0%</b>"
    )
    card_ss2 = make_product_card(
        Image(ss2_img, width=130, height=150) if ss2_img else Paragraph("IMG", body_text),
        "14. Second-Skin Mock-Neck",
        "• <b>SKU:</b> GRPHX-W24-SS02 | Heather Slate<br/>"
        "• Micro-ribbed high-stretch modal blend<br/>"
        "• High-waist crop proportion<br/>"
        "• <b>Qty:</b> 13 units (S:4, M:5, L:4)<br/>"
        "• <b>Landed COGS:</b> ₹840",
        "<b>MSRP: ₹1,999 | Margin: 58.0%</b>"
    )
    card_ss3 = make_product_card(
        Image(ss3_img, width=130, height=150) if ss3_img else Paragraph("IMG", body_text),
        "15. Second-Skin Mock-Neck",
        "• <b>SKU:</b> GRPHX-W24-SS03 | Optical White<br/>"
        "• Micro-ribbed high-stretch modal blend<br/>"
        "• Universal layering under overshirts<br/>"
        "• <b>Qty:</b> 13 units (S:4, M:5, L:4)<br/>"
        "• <b>Landed COGS:</b> ₹840",
        "<b>MSRP: ₹1,999 | Margin: 58.0%</b>"
    )
    card_ss4 = make_product_card(
        Image(ss4_img, width=130, height=150) if ss4_img else Paragraph("IMG", body_text),
        "AOV BUNDLE ENGINE",
        "• <b>The 'Nocturnal Co-Ord':</b><br/>"
        "  Heather Grey Sweat + Grey Aura Tank<br/>"
        "  <b>Bundle Price: ₹4,499</b> (Landed ₹1,830)<br/>"
        "• <b>The 'Cyber-Racer Fit':</b><br/>"
        "  Apex Half-Zip + Velocity Trackpant<br/>"
        "  <b>Bundle Price: ₹5,499</b> (Landed ₹2,282)<br/>"
        "• Drives Shopify cart size 2.5x higher.",
        "<b>Projected AOV: ₹4,200+</b>"
    )

    row_ss = Table([[card_ss1, card_ss2, card_ss3, card_ss4]], colWidths=[178, 178, 178, 178])
    row_ss.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(row_ss)
    story.append(Spacer(1, 8))

    ss_summary = [
        Paragraph("<b>CATEGORY FINANCIALS:</b> 39 total units. Total Category COGS: <b>₹32,760</b>. Projected Gross Revenue: <b>₹77,961</b>. Gross Profit: <b>₹45,201 (58.0% Margin)</b>. Essential repeat-purchase everyday drivers.", body_text)
    ]
    t_sss = Table([[ss_summary]], colWidths=[712])
    t_sss.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t_sss)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 8: CATEGORY 5 - STREETWEAR HARDWARE & ACCESSORIES (3 SKUS - 60 UNITS)
    # =========================================================================
    story.append(Paragraph("07 // CATEGORY 5: STREETWEAR HARDWARE & ACCESSORIES (3 SKUS - 60 UNITS)", slide_title))
    story.append(Paragraph("High-margin zero-size friction items (20 units per style = 60 total). Moto Bolero removed as requested.", slide_subtitle))
    story.append(Spacer(1, 8))

    a1_img = fit_image("media_1795221426233_fd8ce9e0.jpg", 145, 175)
    a2_img = fit_image("media_1795221175143_f06f0edd.jpg", 145, 175)
    a3_img = fit_image("media_1795221426244_e67d1b80.jpg", 145, 175)

    card_a1 = make_product_card(
        Image(a1_img, width=130, height=150) if a1_img else Paragraph("IMG", body_text),
        "16. Distressed Dad Cap",
        "• <b>SKU:</b> GRPHX-W24-AC01 | Washed Charcoal<br/>"
        "• Enzyme washed heavy cotton twill<br/>"
        "• Frayed shredded brim edges, brass buckle<br/>"
        "• <b>Qty:</b> 20 Units (One-Size Adjustable)<br/>"
        "• <b>Landed COGS:</b> ₹310",
        "<b>MSRP: ₹1,499 | Margin: 79.3%</b>"
    )
    card_a2 = make_product_card(
        Image(a2_img, width=130, height=150) if a2_img else Paragraph("IMG", body_text),
        "17. Liquid Chrome Ring Set",
        "• <b>SKU:</b> GRPHX-W24-AC02 | Molten Silver<br/>"
        "• Molten liquid silver zinc-alloy casting<br/>"
        "• Knuckle signet & pebble rings<br/>"
        "• <b>Qty:</b> 20 Sets (Adjustable Resizing)<br/>"
        "• <b>Landed COGS:</b> ₹260",
        "<b>MSRP: ₹1,299 | Margin: 80.0%</b>"
    )
    card_a3 = make_product_card(
        Image(a3_img, width=130, height=150) if a3_img else Paragraph("IMG", body_text),
        "18. Heatmap Balaclava",
        "• <b>SKU:</b> GRPHX-W24-AC03 | Infrared Gradient<br/>"
        "• Thermal infrared breathable gradient mesh<br/>"
        "• Multi-wear (full mask, neck gaiter, headband)<br/>"
        "• <b>Qty:</b> 20 Units (One-Size Stretch)<br/>"
        "• <b>Landed COGS:</b> ₹270",
        "<b>MSRP: ₹1,299 | Margin: 79.2%</b>"
    )

    upsell_box = [
        Paragraph("IMPULSE CHECKOUT UPSELLS", h2_dark),
        Spacer(1, 4),
        Paragraph("• <b>Zero Fit Friction:</b> Hats, rings, and balaclavas require zero size choices, resulting in <b>0.0% size returns</b>.<br/>"
                  "• <b>Cart Bump Conversion:</b> Triggered at Shopify cart checkout (*'Add a Liquid Chrome Ring set for ₹1,299'*).<br/>"
                  "• <b>80% Margin Contribution:</b> Accessories deliver ₹61,140 pure gross profit from just ₹16,800 total investment.", body_text)
    ]
    card_a4 = make_card(upsell_box, width=172, bg="#F9FAFB", border="#E5E7EB", padding=8)

    row_a = Table([[card_a1, card_a2, card_a3, card_a4]], colWidths=[178, 178, 178, 178])
    row_a.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(row_a)
    story.append(Spacer(1, 8))

    a_summary = [
        Paragraph("<b>CATEGORY FINANCIALS:</b> 60 total accessory units. Total Category COGS: <b>₹16,800</b>. Projected Gross Revenue: <b>₹81,940</b>. Gross Profit: <b>₹65,140 (79.5% Margin)</b>. Exceptional margin boosters.", body_text)
    ]
    t_as = Table([[a_summary]], colWidths=[712])
    t_as.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t_as)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 9: 4-STAGE PIPELINE: 15-DAY DROP ENGINE & ROADMAP
    # =========================================================================
    story.append(Paragraph("08 // 4-STAGE PIPELINE: THE 15-DAY DROP ENGINE & ROADMAP", slide_title))
    story.append(Paragraph("December 18-SKU launch, 15-20 day Meta learning phase, and rolling 15-day cadence starting Jan/Feb.", slide_subtitle))
    story.append(Spacer(1, 10))

    m_c1 = [
        Paragraph("PHASE 1: DECEMBER LAUNCH", h2_dark),
        Spacer(1, 4),
        Paragraph("• <b>The 255-Unit Core:</b> 18 SKUs live upfront on storefront in December.<br/>"
                  "• <b>15–20 Day Meta Learning Phase:</b> Initial weeks dedicated to training the Meta pixel, seeding 40 creators, and gathering purchase events.<br/>"
                  "• <b>Holiday Nightlife Demand:</b> Captures peak year-end party and winter streetwear appetite.<br/>"
                  "• <b>Balanced Bottoms:</b> 2 Sculptural Jeans + 2 Balloon Trackpants anchor the launch.", body_text)
    ]

    m_c2 = [
        Paragraph("PHASE 2: JAN/FEB 15-DAY CADENCE", h2_dark),
        Spacer(1, 4),
        Paragraph("• <b>1-Product Every 15 Days:</b> Starting Jan/Feb (once pixel is trained), release 1 tightly curated product or mini-capsule every 15 days.<br/>"
                  "• <b>Drop 2:</b> Heavyweight 280 GSM Graphic Tee Capsule (₹2,299) driving fresh traffic.<br/>"
                  "• <b>Co-Ord Pairing:</b> Direct cross-sell with Drop 1 balloon trackpants and denim.", body_text)
    ]

    m_c3 = [
        Paragraph("PHASE 3: +30 TO +45 DAYS", h2_dark),
        Spacer(1, 4),
        Paragraph("• <b>Drop 3 (+30d):</b> Festival Texture Drop (Geometric Lace & Open-Knits for Goa/nightlife).<br/>"
                  "• <b>Drop 4 (+45d):</b> <b>The Extended Denim Lab</b> (Wave Panel expansions, raw denim zip overshirts, carpenter cuts).<br/>"
                  "• Dedicated storytelling for each single release without diluting Drop 1.", body_text)
    ]

    m_c4 = [
        Paragraph("PHASE 4: 90-DAY AUDIT & BULK", h2_dark),
        Spacer(1, 4),
        Paragraph("• <b>Identify 80/20 Winners:</b> Top styles that sold out <14 days.<br/>"
                  "• <b>Domestic Production:</b> Scale winners in Tirupur/Surat at 100–200 units (cut COGS by 25–35%).<br/>"
                  "• <b>Vault the Rest:</b> Mark seasonal hits 'ARCHIVED - SOLD OUT' to protect luxury brand prestige.", body_text)
    ]

    four_month_table = Table([[make_card(m_c1, width=168), make_card(m_c2, width=168), make_card(m_c3, width=168), make_card(m_c4, width=168)]], colWidths=[178, 178, 178, 178])
    four_month_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(four_month_table)
    story.append(Spacer(1, 10))

    m_note = [
        Paragraph("<b>THE STRATEGIC CADENCE ADVANTAGE:</b> Launching Drop 1 in December captures peak year-end interest and gives the Meta algorithm its essential 15–20 day learning phase. Transitioning into the 15-day single-product release cadence in January/February keeps momentum compounding while recycling capital <b>3.5x to 4.0x</b> across 120 days.", body_text)
    ]
    t_mn2 = Table([[m_note]], colWidths=[712])
    t_mn2.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_mn2)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 10: FINANCIAL MODEL & UNIT ECONOMICS MATRIX (255 UNITS TOTAL)
    # =========================================================================
    story.append(Paragraph("09 // FINANCIAL ARCHITECTURE: THE 255-UNIT BUFFER-BATCH MATRIX", slide_title))
    story.append(Paragraph("18 SKUs | 255 Units | 2 Jeans + 2 Trackpants | Outlay: ₹2.40L | Gross Sales: ₹6.94L | Profit: ₹4.54L | Margin: 65.4%", slide_subtitle))
    story.append(Spacer(1, 8))

    fin_header = [
        Paragraph("<b>PRODUCT SKU & NAME</b>", ParagraphStyle('FWH', parent=body_bold, textColor=colors.HexColor("#FFFFFF"), fontSize=7)),
        Paragraph("<b>CATEGORY</b>", ParagraphStyle('FWH2', parent=body_bold, textColor=colors.HexColor("#FFFFFF"), fontSize=7)),
        Paragraph("<b>SIZE RATIO</b>", ParagraphStyle('FWH3', parent=body_bold, textColor=colors.HexColor("#FFFFFF"), fontSize=7, alignment=1)),
        Paragraph("<b>UNITS</b>", ParagraphStyle('FWH4', parent=body_bold, textColor=colors.HexColor("#FFFFFF"), fontSize=7, alignment=1)),
        Paragraph("<b>LANDED</b>", ParagraphStyle('FWH5', parent=body_bold, textColor=colors.HexColor("#FFFFFF"), fontSize=7, alignment=2)),
        Paragraph("<b>TOTAL COGS</b>", ParagraphStyle('FWH6', parent=body_bold, textColor=colors.HexColor("#FFFFFF"), fontSize=7, alignment=2)),
        Paragraph("<b>TARGET MRP</b>", ParagraphStyle('FWH7', parent=body_bold, textColor=colors.HexColor("#FFFFFF"), fontSize=7, alignment=2)),
        Paragraph("<b>GROSS SALES</b>", ParagraphStyle('FWH8', parent=body_bold, textColor=colors.HexColor("#FFFFFF"), fontSize=7, alignment=2)),
        Paragraph("<b>GROSS PROFIT</b>", ParagraphStyle('FWH9', parent=body_bold, textColor=colors.HexColor("#FFFFFF"), fontSize=7, alignment=2)),
        Paragraph("<b>MARGIN %</b>", ParagraphStyle('FWH10', parent=body_bold, textColor=colors.HexColor("#FFFFFF"), fontSize=7, alignment=1)),
    ]

    master_data = [
        fin_header,
        # Bottoms (2 Jeans + 2 Trackpants)
        [Paragraph("01. Origami Skater Denim", body_text), Paragraph("Bottoms/Denim", card_meta), Paragraph("28:3,30:4,32:4,34:2", card_meta), Paragraph("13", body_bold), Paragraph("₹1,350", body_text), Paragraph("₹17,550", body_text), Paragraph("₹4,499", body_bold), Paragraph("₹58,487", body_text), Paragraph("₹40,937", body_text), Paragraph("70.0%", body_bold)],
        [Paragraph("02. Abyss 3D Wave Balloon Denim", body_text), Paragraph("Bottoms/Denim", card_meta), Paragraph("28:3,30:4,32:4,34:2", card_meta), Paragraph("13", body_bold), Paragraph("₹2,592", body_text), Paragraph("₹33,696", body_text), Paragraph("₹6,499", body_bold), Paragraph("₹84,487", body_text), Paragraph("₹50,791", body_text), Paragraph("60.1%", body_bold)],
        [Paragraph("03. Velocity 3-Stripe Trackpant (Black)", body_text), Paragraph("Bottoms/Track", card_meta), Paragraph("S3,M4,L4,XL2", card_meta), Paragraph("13", body_bold), Paragraph("₹890", body_text), Paragraph("₹11,570", body_text), Paragraph("₹3,299", body_bold), Paragraph("₹42,887", body_text), Paragraph("₹31,317", body_text), Paragraph("73.0%", body_bold)],
        [Paragraph("04. Static Balloon Cargo Sweat (Grey)", body_text), Paragraph("Bottoms/Track", card_meta), Paragraph("S3,M4,L4,XL2", card_meta), Paragraph("13", body_bold), Paragraph("₹1,050", body_text), Paragraph("₹13,650", body_text), Paragraph("₹3,299", body_bold), Paragraph("₹42,887", body_text), Paragraph("₹29,237", body_text), Paragraph("68.2%", body_bold)],

        # Overshirts
        [Paragraph("05. Alabaster Vegan Leather Shirt", body_text), Paragraph("Overshirts", card_meta), Paragraph("S3,M4,L4,XL2", card_meta), Paragraph("13", body_bold), Paragraph("₹1,450", body_text), Paragraph("₹18,850", body_text), Paragraph("₹3,999", body_bold), Paragraph("₹51,987", body_text), Paragraph("₹33,137", body_text), Paragraph("63.7%", body_bold)],
        [Paragraph("06. Tactic Multi-Pocket Shirt (Black)", body_text), Paragraph("Overshirts", card_meta), Paragraph("S3,M4,L4,XL2", card_meta), Paragraph("13", body_bold), Paragraph("₹980", body_text), Paragraph("₹12,740", body_text), Paragraph("₹3,299", body_bold), Paragraph("₹42,887", body_text), Paragraph("₹30,147", body_text), Paragraph("70.3%", body_bold)],
        [Paragraph("07. Tactic Multi-Pocket Shirt (White)", body_text), Paragraph("Overshirts", card_meta), Paragraph("S3,M4,L4,XL2", card_meta), Paragraph("13", body_bold), Paragraph("₹980", body_text), Paragraph("₹12,740", body_text), Paragraph("₹3,299", body_bold), Paragraph("₹42,887", body_text), Paragraph("₹30,147", body_text), Paragraph("70.3%", body_bold)],
        [Paragraph("08. Grid Boxy Camp-Collar Shirt", body_text), Paragraph("Overshirts", card_meta), Paragraph("S3,M4,L4,XL2", card_meta), Paragraph("13", body_bold), Paragraph("₹880", body_text), Paragraph("₹11,440", body_text), Paragraph("₹2,999", body_bold), Paragraph("₹38,987", body_text), Paragraph("₹27,547", body_text), Paragraph("70.7%", body_bold)],

        # Statement Tops & Knits
        [Paragraph("09. Aether Asymmetric Tencel™ Knit", body_text), Paragraph("Tops/Knits", card_meta), Paragraph("S4,M5,L4", card_meta), Paragraph("13", body_bold), Paragraph("₹1,550", body_text), Paragraph("₹20,150", body_text), Paragraph("₹3,499", body_bold), Paragraph("₹45,487", body_text), Paragraph("₹25,337", body_text), Paragraph("55.7%", body_bold)],
        [Paragraph("10. Apex Ergonomic Half-Zip (Alabaster)", body_text), Paragraph("Tops/Knits", card_meta), Paragraph("S4,M5,L4", card_meta), Paragraph("13", body_bold), Paragraph("₹1,392", body_text), Paragraph("₹18,096", body_text), Paragraph("₹2,999", body_bold), Paragraph("₹38,987", body_text), Paragraph("₹20,891", body_text), Paragraph("53.6%", body_bold)],
        [Paragraph("11. Aura Double-Strap Tank (Black)", body_text), Paragraph("Tops/Knits", card_meta), Paragraph("S4,M5,L4", card_meta), Paragraph("13", body_bold), Paragraph("₹780", body_text), Paragraph("₹10,140", body_text), Paragraph("₹1,699", body_bold), Paragraph("₹22,087", body_text), Paragraph("₹11,947", body_text), Paragraph("54.1%", body_bold)],
        [Paragraph("12. Aura Double-Strap Tank (Grey)", body_text), Paragraph("Tops/Knits", card_meta), Paragraph("S4,M5,L4", card_meta), Paragraph("13", body_bold), Paragraph("₹780", body_text), Paragraph("₹10,140", body_text), Paragraph("₹1,699", body_bold), Paragraph("₹22,087", body_text), Paragraph("₹11,947", body_text), Paragraph("54.1%", body_bold)],

        # Base Layers
        [Paragraph("13. Second-Skin Mock-Neck (Black)", body_text), Paragraph("Base Layer", card_meta), Paragraph("S4,M5,L4", card_meta), Paragraph("13", body_bold), Paragraph("₹840", body_text), Paragraph("₹10,920", body_text), Paragraph("₹1,999", body_bold), Paragraph("₹25,987", body_text), Paragraph("₹15,067", body_text), Paragraph("58.0%", body_bold)],
        [Paragraph("14. Second-Skin Mock-Neck (Slate)", body_text), Paragraph("Base Layer", card_meta), Paragraph("S4,M5,L4", card_meta), Paragraph("13", body_bold), Paragraph("₹840", body_text), Paragraph("₹10,920", body_text), Paragraph("₹1,999", body_bold), Paragraph("₹25,987", body_text), Paragraph("₹15,067", body_text), Paragraph("58.0%", body_bold)],
        [Paragraph("15. Second-Skin Mock-Neck (White)", body_text), Paragraph("Base Layer", card_meta), Paragraph("S4,M5,L4", card_meta), Paragraph("13", body_bold), Paragraph("₹840", body_text), Paragraph("₹10,920", body_text), Paragraph("₹1,999", body_bold), Paragraph("₹25,987", body_text), Paragraph("₹15,067", body_text), Paragraph("58.0%", body_bold)],

        # Accessories
        [Paragraph("16. Distressed Washed Dad Cap", body_text), Paragraph("Accessory", card_meta), Paragraph("Adjustable", card_meta), Paragraph("20", body_bold), Paragraph("₹310", body_text), Paragraph("₹6,200", body_text), Paragraph("₹1,499", body_bold), Paragraph("₹29,980", body_text), Paragraph("₹23,780", body_text), Paragraph("79.3%", body_bold)],
        [Paragraph("17. Liquid Chrome Razor Ring Set", body_text), Paragraph("Accessory", card_meta), Paragraph("Universal", card_meta), Paragraph("20", body_bold), Paragraph("₹260", body_text), Paragraph("₹5,200", body_text), Paragraph("₹1,299", body_bold), Paragraph("₹25,980", body_text), Paragraph("₹20,780", body_text), Paragraph("80.0%", body_bold)],
        [Paragraph("18. Heatmap Infrared Balaclava", body_text), Paragraph("Accessory", card_meta), Paragraph("Stretch", card_meta), Paragraph("20", body_bold), Paragraph("₹270", body_text), Paragraph("₹5,400", body_text), Paragraph("₹1,299", body_bold), Paragraph("₹25,980", body_text), Paragraph("₹20,580", body_text), Paragraph("79.2%", body_bold)],

        # TOTAL ROW
        [
            Paragraph("<b>TOTAL BUFFER BATCH (DROP 1)</b>", body_bold),
            Paragraph("<b>18 SKUS</b>", body_bold),
            Paragraph("<b>-</b>", body_bold),
            Paragraph("<b>255</b>", body_bold),
            Paragraph("<b>-</b>", body_bold),
            Paragraph("<b>₹2,40,322</b>", body_bold),
            Paragraph("<b>-</b>", body_bold),
            Paragraph("<b>₹6,94,045</b>", body_bold),
            Paragraph("<b>₹4,53,723</b>", body_bold),
            Paragraph("<b>65.4%</b>", body_bold)
        ]
    ]

    col_widths = [140, 55, 60, 32, 52, 64, 62, 68, 68, 48]
    t_fin = Table(master_data, colWidths=col_widths, repeatRows=1)

    table_style = [
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0A0A0A")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 4),
        ('RIGHTPADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 2.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
        ('GRID', (0,0), (-1,-2), 0.5, colors.HexColor("#E5E7EB")),
        ('BACKGROUND', (0,-1), (-1,-1), colors.HexColor("#E5E7EB")),
        ('LINEABOVE', (0,-1), (-1,-1), 1.5, colors.HexColor("#111827")),
    ]

    for row_idx in range(1, len(master_data) - 1):
        if row_idx % 2 == 0:
            table_style.append(('BACKGROUND', (0, row_idx), (-1, row_idx), colors.HexColor("#F9FAFB")))

    t_fin.setStyle(TableStyle(table_style))
    story.append(t_fin)
    story.append(Spacer(1, 8))

    closing_card = [
        Paragraph("<b>EXECUTIVE INVESTMENT SUMMARY:</b> Deploying <b>₹2,40,322</b> generates <b>₹6,94,045</b> in gross sales and <b>₹4,53,723</b> in gross profit (65.4% margin). "
                  "Balancing 2 sculptural jeans with 2 balloon trackpants anchors the streetwear silhouette while keeping capital turnover rapid and margins high.", body_text)
    ]
    t_cc = Table([[closing_card]], colWidths=[712])
    t_cc.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#ECFDF5")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#A7F3D0")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t_cc)

    # =========================================================================
    # SLIDE 11: CONTRIBUTION MARGIN WATERFALL (CM3) & CAC REALITY
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("10 // CONTRIBUTION MARGIN WATERFALL (CM3): CAC & PROFIT REALITY", slide_title))
    story.append(Paragraph("Bridging Gross Margin (65.4%) to Net Operating Cashflow (23.5%) by fully accounting for marketing, packaging, and logistics.", slide_subtitle))
    story.append(Spacer(1, 8))

    # Waterfall table
    wf_header = [
        Paragraph("<b>FINANCIAL WATERFALL COMPONENT</b>", ParagraphStyle('WFH1', parent=body_bold, textColor=colors.HexColor("#FFFFFF"), fontSize=7.5)),
        Paragraph("<b>DROP 1 IMPACT</b>", ParagraphStyle('WFH2', parent=body_bold, textColor=colors.HexColor("#FFFFFF"), fontSize=7.5, alignment=2)),
        Paragraph("<b>% OF SALES</b>", ParagraphStyle('WFH3', parent=body_bold, textColor=colors.HexColor("#FFFFFF"), fontSize=7.5, alignment=2)),
    ]

    wf_data = [
        wf_header,
        [Paragraph("<b>01. Gross Projected Revenue (255 Units @ ₹2,722 ASP)</b>", body_text), Paragraph("<b>₹6,94,045</b>", body_bold), Paragraph("<b>100.0%</b>", body_bold)],
        [Paragraph("Less: Production COGS (Landed Garments & Hardware)", body_text), Paragraph("-₹2,40,322", body_text), Paragraph("34.6%", body_text)],
        [Paragraph("<b>= GROSS CONTRIBUTION PROFIT (Drop 1 Margin)</b>", body_bold), Paragraph("<b>₹4,53,723</b>", body_bold), Paragraph("<b>65.4%</b>", body_bold)],
        [Paragraph("Less: Performance Marketing & Creator Seeding (Target ROAS 3.2x)", body_text), Paragraph("-₹1,75,000", body_text), Paragraph("25.2%", body_text)],
        [Paragraph("Less: Premium Packaging, Tags & Unboxing (Numbered Cards)", body_text), Paragraph("-₹45,000", body_text), Paragraph("6.5%", body_text)],
        [Paragraph("Less: Forward Logistics & Courier RTO Reserve (~12% buffer)", body_text), Paragraph("-₹50,000", body_text), Paragraph("7.2%", body_text)],
        [Paragraph("Less: Shopify Stack, App Subscriptions & Gateway (2%)", body_text), Paragraph("-₹20,820", body_text), Paragraph("3.0%", body_text)],
        [Paragraph("<b>= NET OPERATING CONTRIBUTION (CM3 CASHFLOW)</b>", ParagraphStyle('CM3T', parent=body_bold, textColor=colors.HexColor("#065F46"))), 
         Paragraph("<b>₹1,62,903</b>", ParagraphStyle('CM3A', parent=body_bold, textColor=colors.HexColor("#065F46"), alignment=2)), 
         Paragraph("<b>23.5%</b>", ParagraphStyle('CM3P', parent=body_bold, textColor=colors.HexColor("#065F46"), alignment=2))],
    ]

    t_wf = Table(wf_data, colWidths=[240, 75, 55])
    t_wf_style = [
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0A0A0A")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('GRID', (0,0), (-1,-2), 0.5, colors.HexColor("#E5E7EB")),
        ('BACKGROUND', (0,3), (-1,3), colors.HexColor("#F3F4F6")),
        ('BACKGROUND', (0,-1), (-1,-1), colors.HexColor("#D1FAE5")),
        ('LINEABOVE', (0,-1), (-1,-1), 1.2, colors.HexColor("#059669")),
    ]
    t_wf.setStyle(TableStyle(t_wf_style))

    wf_card_content = [
        Paragraph("<b>THE UNIT ECONOMICS ADVANTAGE: POSITIVE ON ORDER 1</b>", h2_dark),
        Spacer(1, 3),
        Paragraph("• <b>High ASP Protects Margins:</b> With an Average Selling Price (ASP) of ~₹2,720, GRPHX comfortably absorbs a ₹700–₹800 blended CAC while remaining cashflow positive on first purchase.<br/>"
                  "• <b>Zero Markdown Bleed:</b> Strictly 13 units/SKU eliminates seasonal clearance sales. 100% full-price sell-through maintains gross margin integrity.", body_text)
    ]
    t_wf_subcard = make_card(wf_card_content, width=370, bg="#F9FAFB", border="#E5E7EB", padding=6)

    left_wf_cell = [
        t_wf,
        Spacer(1, 6),
        t_wf_subcard
    ]

    r_card1 = [
        Paragraph("1. THE REALITY OF D2C CUSTOMER ACQUISITION (CAC)", h2_dark),
        Spacer(1, 3),
        Paragraph("• <b>Organic Seeding Leverage:</b> Gifting 40 curated street-culture creators produces authentic UGC that lowers blended ad costs by 30–40%.<br/>"
                  "• <b>Drop-Cadence Urgency:</b> Scarcity converts ad clicks into impulse checkouts in <48 hours, maximizing ad ROAS.<br/>"
                  "• <b>LTV Expansion:</b> 15-day drop cadence drives 28%+ 90-day repeat purchase rate without re-paying Meta CAC.", body_text)
    ]

    r_card2 = [
        Paragraph("2. LOGISTICS & RTO SHIELD ARCHITECTURE", h2_dark),
        Spacer(1, 3),
        Paragraph("• <b>Automated WhatsApp Verification:</b> Every COD order is verified via OTP prior to dispatch, capping RTO return rates at <12% (vs 28% industry norm).<br/>"
                  "• <b>Prepaid Incentivization:</b> Exclusive early-access drop links and numbered collectible cards incentivize prepaid UPI checkouts.<br/>"
                  "• <b>48-Hour Dispatch:</b> Holding a 13-unit ready-stock buffer ensures immediate dispatch, eliminating the cancellation spikes of made-to-order models.", body_text)
    ]

    right_wf_cell = [
        make_card(r_card1, width=328, bg="#FFFFFF", border="#E5E7EB", padding=6),
        Spacer(1, 6),
        make_card(r_card2, width=328, bg="#EFF6FF", border="#BFDBFE", padding=6)
    ]

    t_s11_grid = Table([[left_wf_cell, right_wf_cell]], colWidths=[376, 336])
    t_s11_grid.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(t_s11_grid)
    story.append(Spacer(1, 7))

    s11_footer = [
        Paragraph("<b>EXECUTIVE UNIT ECONOMICS VERDICT:</b> Even after accounting for aggressive creator seeding, paid Meta conversion ads, high-end packaging, and logistics friction, Drop 1 leaves <b>₹1.63 Lakhs in pure net operating cash (23.5% CM3)</b>. Investor capital is deployed to amplify a proven profitable unit model, not to subsidize unprofitable customer acquisition.", body_text)
    ]
    t_s11_f = Table([[s11_footer]], colWidths=[712])
    t_s11_f.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#ECFDF5")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#A7F3D0")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(t_s11_f)

    # =========================================================================
    # SLIDE 12: THE ₹25 LAKH ANGEL ROUND: 10-10-5 TRANCHE PLAN & RUNWAY
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("11 // THE ₹25 LAKH SEED ROUND: MILESTONE TRANCHE PLAN (10L - 10L - 5L)", slide_title))
    story.append(Paragraph("De-risking investor capital through milestone-based drawdowns tied to verified sales and Meta algorithm optimization.", slide_subtitle))
    story.append(Spacer(1, 8))

    p1 = [
        Paragraph("TRANCHE 1: ₹10 LAKHS (DEC LAUNCH)", h2_dark),
        Spacer(1, 3),
        Paragraph("• <b>Drop 1 Production (255 units):</b> ₹2.40L (18 SKUs live in December).<br/>"
                  "• <b>Packaging & Tags:</b> ₹45k (Luxury mailers & numbered cards).<br/>"
                  "• <b>Creator Seeding & Meta Warm-up:</b> ₹4.50L (40 creators + 15–20 day pixel learning phase in Dec).<br/>"
                  "• <b>Logistics & COD Buffer:</b> ₹2.65L cash cushion.<br/>"
                  "• <b>Unlock Trigger for Tranche 2:</b> 140 units sold (55% sell-through) & ROAS > 2.8x.", body_text)
    ]

    p2 = [
        Paragraph("TRANCHE 2: ₹10 LAKHS (SCALE & RETAIL)", h2_dark),
        Spacer(1, 3),
        Paragraph("• <b>Offline Boutique Rack Rentals:</b> ₹2.00L renting dedicated visual racks in curated streetwear stores across Mumbai, Delhi, Bengaluru & Goa.<br/>"
                  "• <b>Domestic Bulk Reorders:</b> ₹4.50L scaling top 3 breakout hero products in Tirupur/Surat (COGS down 25–35%).<br/>"
                  "• <b>15-Day Cadence Engine:</b> ₹2.50L funding 1 new product release every 15 days starting Jan/Feb.<br/>"
                  "• <b>Paid Ad Scaling:</b> ₹1.00L retargeting warmed pixel audiences at optimized CAC.<br/>"
                  "• <b>Unlock Trigger for Tranche 3:</b> Crossing ₹20 Lakhs in cumulative revenue.", body_text)
    ]

    p3 = [
        Paragraph("TRANCHE 3: ₹5 LAKHS (BUFFER)", h2_dark),
        Spacer(1, 3),
        Paragraph("• <b>Brand IP & Trademark:</b> ₹1.00L full legal defensibility across garment classes.<br/>"
                  "• <b>Shopify Plus & VIP CRM:</b> ₹1.50L speed optimization and loyalty tier rewards.<br/>"
                  "• <b>Working Capital Reserve:</b> ₹2.50L untouched emergency cushion.<br/>"
                  "• <b>Target Outcome:</b> Reach ₹75L Annualized Run-Rate (ARR) at positive unit economics.", body_text)
    ]

    t_tranches = Table([[make_card(p1, width=225, bg="#FFFFFF", border="#E5E7EB", padding=6), 
                         make_card(p2, width=225, bg="#F9FAFB", border="#E5E7EB", padding=6), 
                         make_card(p3, width=225, bg="#EFF6FF", border="#BFDBFE", padding=6)]], 
                       colWidths=[237, 237, 238])
    t_tranches.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(t_tranches)
    story.append(Spacer(1, 7))

    deal_terms = [
        Paragraph("INVESTOR DEAL PROPOSITION", h2_dark),
        Spacer(1, 4),
        Paragraph("• <b>Target Investment Round:</b> <b>₹25,00,000 (INR 25 Lakhs)</b><br/>"
                  "• <b>Drawdown Structure:</b> <b>₹10L (Upfront) + ₹10L (Milestone 1) + ₹5L (Milestone 2)</b><br/>"
                  "• <b>Instrument:</b> Equity Shares or Compulsorily Convertible Preference Shares (CCPS) / SAFE<br/>"
                  "• <b>Equity Allocation Offered:</b> <b>10.0% to 12.5%</b> (Post-Money Valuation: ₹2.00 – ₹2.50 Cr)<br/>"
                  "• <b>Downside Protection:</b> Tranches 2 & 3 disbursed only upon verified market traction.<br/>"
                  "• <b>Governance:</b> Monthly Performance Dashboards, Pro-Rata Rights in Future Rounds", body_text)
    ]

    milestones = [
        Paragraph("EXECUTION TIMELINE & CADENCE ARCHITECTURE", h2_dark),
        Spacer(1, 4),
        Paragraph("• <b>December 2026 (Drop 1 Launch):</b> Deploy 18-SKU collection (255 units). Seed 40 creators and execute 15–20 day Meta learning phase to train the pixel and capture peak holiday interest.<br/>"
                  "• <b>January / February (15-Day Cadence & Offline Racks):</b> Release 1 new product every 15 days on warmed pixel data and deploy visual rack rentals in premium streetwear boutiques across Mumbai, Delhi & Bangalore.<br/>"
                  "• <b>Month 4–6 (Domestic Bulk Scale):</b> Scale validated winners in Tirupur/Surat at 25–35% lower COGS. Cumulative sales cross ₹25 Lakhs.<br/>"
                  "• <b>Month 7–9 (Pre-Series A Readiness):</b> Reach ₹75L ARR with 72%+ gross margins, opening institutional round at 3x–4x valuation step-up.", body_text)
    ]

    t_deal_grid = Table([[make_card(deal_terms, width=344, bg="#F9FAFB", border="#E5E7EB", padding=6), 
                          make_card(milestones, width=352, bg="#FFFFFF", border="#E5E7EB", padding=6)]], 
                        colWidths=[356, 356])
    t_deal_grid.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(t_deal_grid)
    story.append(Spacer(1, 7))

    s12_footer = [
        Paragraph("<b>WHY THE 10-10-5 TRANCHE STRUCTURE WINS:</b> Investors never write a blind check. By anchoring Tranche 1 (₹10L) to the December Drop 1 launch, and deploying Tranche 2 (₹10L) into high-margin bulk reorders, offline boutique rack rentals, and 15-day drops upon hitting 140+ units sold, capital is strictly de-risked while giving GRPHX rapid omnichannel scale.", body_text)
    ]
    t_s12_f = Table([[s12_footer]], colWidths=[712])
    t_s12_f.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#EFF6FF")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#BFDBFE")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(t_s12_f)

    # Build the document
    doc.build(story, canvasmaker=EditorialCanvas)
    print("PDF build successful:", OUTPUT_PDF)

if __name__ == "__main__":
    build_pdf()
