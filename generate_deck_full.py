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
CACHE_DIR = "/Users/abhiknandy/Documents/GRPHX-Website/scratch/deck_img_cache"
os.makedirs(CACHE_DIR, exist_ok=True)

def fit_image(filename, target_w, target_h, crop_square=False):
    src = os.path.join(MEDIA_DIR, filename)
    if not os.path.exists(src):
        return None
    cache_path = os.path.join(CACHE_DIR, f"opt_{int(target_w)}_{int(target_h)}_{crop_square}_{filename}")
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
        # DO NOT DRAW BACKGROUND RECTANGLE HERE! ONLY DRAW HEADER & FOOTER TEXT.
        if self._pageNumber == 1:
            # Minimal outer boundary line on cover
            self.setStrokeColor(colors.HexColor("#E5E7EB"))
            self.setLineWidth(1)
            self.rect(25, 25, w - 50, h - 50, fill=0, stroke=1)
            self.restoreState()
            return

        # Top hairline rule
        self.setStrokeColor(colors.HexColor("#E5E7EB"))
        self.setLineWidth(0.75)
        self.line(35, h - 35, w - 35, h - 35)

        # Header typography
        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(colors.HexColor("#6B7280"))
        self.drawString(35, h - 26, "GRPHX // INVESTOR STRATEGY DECK")
        self.drawRightString(w - 35, h - 26, "WINTER / TRANSITIONAL '27 // PAN-INDIA STRATEGY")

        # Bottom hairline rule
        self.line(35, 30, w - 35, 30)

        # Footer typography
        self.setFont("Helvetica", 8)
        self.drawString(35, 18, "STRICTLY CONFIDENTIAL // PREPARED FOR INVESTOR PITCH")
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

    # Clean luxury editorial typography
    title_style = ParagraphStyle(
        'CoverTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=36,
        leading=40,
        textColor=colors.HexColor("#0A0A0A")
    )

    subtitle_style = ParagraphStyle(
        'CoverSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#1F2937")
    )

    body_meta = ParagraphStyle(
        'CoverMeta',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=15,
        textColor=colors.HexColor("#4B5563")
    )

    slide_title = ParagraphStyle(
        'SlideTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#0A0A0A")
    )

    slide_subtitle = ParagraphStyle(
        'SlideSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#6B7280")
    )

    h2_dark = ParagraphStyle(
        'H2Dark',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=11.5,
        leading=14.5,
        textColor=colors.HexColor("#0A0A0A")
    )

    body_text = ParagraphStyle(
        'BodyText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=12.5,
        textColor=colors.HexColor("#374151")
    )

    body_bold = ParagraphStyle(
        'BodyBold',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=12.5,
        textColor=colors.HexColor("#111827")
    )

    caption_style = ParagraphStyle(
        'Caption',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7.5,
        leading=10,
        textColor=colors.HexColor("#6B7280")
    )

    def make_card(flowables, bg="#F9FAFB", border="#E5E7EB", pad=12, width=226):
        t = Table([[flowables]], colWidths=[width])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor(bg)),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor(border)),
            ('LEFTPADDING', (0,0), (-1,-1), pad),
            ('RIGHTPADDING', (0,0), (-1,-1), pad),
            ('TOPPADDING', (0,0), (-1,-1), pad),
            ('BOTTOMPADDING', (0,0), (-1,-1), pad),
        ]))
        return t

    story = []

    # =========================================================================
    # SLIDE 1: COVER
    # =========================================================================
    hero_img_path = fit_image("media_1795221372587_5f028783.jpg", 310, 480)
    hero_flowable = Image(hero_img_path, width=310, height=480) if hero_img_path else Paragraph("HERO IMAGE", body_text)

    cover_left = [
        Spacer(1, 20),
        Paragraph("GRPHX // AW27 COLLECTION", ParagraphStyle('CoverPre', fontName='Helvetica-Bold', fontSize=10, leading=12, textColor=colors.HexColor("#6B7280"))),
        Spacer(1, 10),
        Paragraph("WINTER / TRANSITIONAL<br/>CAPSULE STRATEGY", title_style),
        Spacer(1, 8),
        Paragraph("The Pan-India Streetwear Playbook: 10-Piece Core Debut & Bi-Weekly Drop Engine", subtitle_style),
        Spacer(1, 14),
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E5E7EB"), spaceBefore=4, spaceAfter=14),
        Paragraph("<b>EXECUTIVE MEMO & INVESTOR PROPOSAL</b><br/>"
                  "Engineered for the high-spending consumer base in South & West India (Mumbai, Bengaluru, Pune, Hyderabad, Goa). "
                  "Solving the seasonal mismatch of traditional winter collections through high-GSM structured cottons, "
                  "sculptural denim, nightlife festival crochet, and high-margin metallic hardware.", body_meta),
        Spacer(1, 35),
        Paragraph("<b>BRAND:</b> GRPHX APPAREL<br/>"
                  "<b>TARGET LAUNCH:</b> DECEMBER 2026<br/>"
                  "<b>CONFIDENTIALITY:</b> STRICTLY PRIVATE // FOR INVESTOR REVIEW ONLY", body_meta)
    ]

    cover_table = Table([[cover_left, hero_flowable]], colWidths=[385, 327])
    cover_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 0),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(cover_table)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 2: THE MARKET REALITY & STRATEGIC PIVOT
    # =========================================================================
    story.append(Paragraph("01 // THE MARKET REALITY: WHY GENERIC WINTERWEAR FAILS IN INDIA", slide_title))
    story.append(Paragraph("Bridging the gap between fashion calendar dogma and actual consumer climate in India's highest spending hubs.", slide_subtitle))
    story.append(Spacer(1, 14))

    col1_content = [
        Paragraph("THE WINTERWEAR TRAP", h2_dark),
        Spacer(1, 6),
        Paragraph("• <b>Geographic Skew:</b> Over 75% of online D2C premium streetwear revenue in India originates from South and West hubs (Mumbai, Bengaluru, Pune, Hyderabad, Goa, Ahmedabad).<br/><br/>"
                  "• <b>Climate Reality:</b> Mumbai and South India do not experience sub-15°C cold. December and January see sunny afternoons (26°C–30°C) and mild evenings (18°C–22°C).<br/><br/>"
                  "• <b>Deadstock Hazard:</b> Brands producing heavy faux-fur jackets, thick puffers, and heavy fleece face high cart abandonment, 20-day shipping friction, and devastating margin markdowns by mid-January.", body_text)
    ]

    col2_content = [
        Paragraph("THE GRPHX STRATEGY", h2_dark),
        Spacer(1, 6),
        Paragraph("• <b>Transitional Heavyweight Cottons:</b> 280 GSM oversized tees and 320–360 GSM French terry sweatpants provide perceived structural weight and luxury feel without thermal suffocation.<br/><br/>"
                  "• <b>The Nightlife & Festival Wave:</b> December in Mumbai, Bangalore, and Goa is peak party season (Sunburn, Lollapalooza, NYE). Sheer lace shirts, grommet tanks, and deconstructed tops convert at full retail price.<br/><br/>"
                  "• <b>Year-Round Bottoms:</b> Sculptural balloon denim and contrast trackpants have a 365-day lifecycle, entirely insulated against seasonal shifts.", body_text)
    ]

    col3_content = [
        Paragraph("INVESTOR ADVANTAGES", h2_dark),
        Spacer(1, 6),
        Paragraph("• <b>Near-Zero Inventory Risk:</b> Fast-turning cottons and denim replace slow-moving heavy outerwear.<br/><br/>"
                  "• <b>3.5X Capital Velocity:</b> Products sell from launch day through March without liquidation discounting.<br/><br/>"
                  "• <b>High Average Order Value (AOV):</b> Bundling tops with high-margin metal jewelry and caps pushes basket sizes beyond ₹4,200.<br/><br/>"
                  "• <b>MTO Insulation:</b> Heavy jackets remain strictly Made-to-Order, eliminating capital lock-up.", body_text)
    ]

    card_row = Table([[make_card(col1_content), make_card(col2_content), make_card(col3_content)]], colWidths=[237, 237, 237])
    card_row.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(card_row)
    story.append(Spacer(1, 14))

    metric_data = [
        [
            Paragraph("<b>78.4%</b><br/><font color='#6B7280' size=7>South & West India Audience Share</font>", body_bold),
            Paragraph("<b>₹4,200</b><br/><font color='#6B7280' size=7>Target Basket AOV (via Cross-Sell)</font>", body_bold),
            Paragraph("<b>75.1%</b><br/><font color='#6B7280' size=7>Blended Initial Gross Margin</font>", body_bold),
            Paragraph("<b>15 DAYS</b><br/><font color='#6B7280' size=7>Drop Frequency to Drive Retention</font>", body_bold),
        ]
    ]
    metric_table = Table(metric_data, colWidths=[178, 178, 178, 178])
    metric_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(metric_table)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 3: LAUNCH ARCHITECTURE (THE DEBUT 10 + 15-DAY CADENCE)
    # =========================================================================
    story.append(Paragraph("02 // PRODUCT ARCHITECTURE: THE 'DEBUT 10' & 15-DAY DROP ENGINE", slide_title))
    story.append(Paragraph("The Supreme / Represent drop model calibrated for Indian operational efficiency and sustained buzz.", slide_subtitle))
    story.append(Spacer(1, 10))

    summary_box = [
        Paragraph("<b>WHY 10 PRODUCTS FIRST?</b><br/>"
                  "Launching 30+ SKUs simultaneously causes decision paralysis, inflates upfront sampling/manufacturing capital, and exhausts marketing stories in week one. "
                  "By debuting with <b>10 synergistic pieces</b> (2 Bottoms, 2 Graphic Tees, 2 Shirts, 2 Edgy Tops, 2 Margin Drivers), every product coordinates seamlessly, creating complete multi-item carts. "
                  "Subsequent pieces are introduced every 15 days, maintaining continuous social media traction and repeat purchase behavior.", body_text)
    ]
    t_summary = Table([[summary_box]], colWidths=[712])
    t_summary.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F9FAFB")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 12),
        ('RIGHTPADDING', (0,0), (-1,-1), 12),
        ('TOPPADDING', (0,0), (-1,-1), 9),
        ('BOTTOMPADDING', (0,0), (-1,-1), 9),
    ]))
    story.append(t_summary)
    story.append(Spacer(1, 12))

    roster_header = [
        Paragraph("<b>CATEGORY</b>", body_bold),
        Paragraph("<b>PRODUCT NAME</b>", body_bold),
        Paragraph("<b>SPECIFICATION</b>", body_bold),
        Paragraph("<b>STRATEGIC ROLE</b>", body_bold),
        Paragraph("<b>EST. MSRP</b>", body_bold),
        Paragraph("<b>GROSS MARGIN</b>", body_bold)
    ]
    roster_rows = [
        roster_header,
        [Paragraph("Bottoms", body_text), Paragraph("Petal Curved Balloon Denim", body_bold), Paragraph("13.5 oz Tinted Washed Denim", body_text), Paragraph("Hero Runway Piece / Viral Silhouette", body_text), Paragraph("₹4,499", body_text), Paragraph("72.2%", body_bold)],
        [Paragraph("Bottoms", body_text), Paragraph("Contrast Seam Trackpants", body_bold), Paragraph("320-360 GSM French Terry", body_text), Paragraph("Everyday Volume / High Comfort", body_text), Paragraph("₹3,499", body_text), Paragraph("74.3%", body_bold)],
        [Paragraph("Tees", body_text), Paragraph("'The Divide' Oversized Tee", body_bold), Paragraph("280 GSM Heavy Cotton (Black)", body_text), Paragraph("Dark Brutalist Soundwave Art", body_text), Paragraph("₹2,299", body_text), Paragraph("76.1%", body_bold)],
        [Paragraph("Tees", body_text), Paragraph("'The Inner Terrain' Tee", body_bold), Paragraph("280 GSM Heavy Cotton (Cream)", body_text), Paragraph("Minimalist Topographical Art", body_text), Paragraph("₹2,299", body_text), Paragraph("76.1%", body_bold)],
        [Paragraph("Shirts", body_text), Paragraph("Geometric Lace Cuban Shirt", body_bold), Paragraph("Open-Knit Cotton-Poly Lace", body_text), Paragraph("Festival & Nightlife High-Flex", body_text), Paragraph("₹3,299", body_text), Paragraph("74.2%", body_bold)],
        [Paragraph("Shirts", body_text), Paragraph("Black Utility D-Ring Cargo", body_bold), Paragraph("Cotton Twill Boxy Overshirt", body_text), Paragraph("Streetwear Daily Layering", body_text), Paragraph("₹2,999", body_text), Paragraph("74.0%", body_bold)],
        [Paragraph("Edgy Tops", body_text), Paragraph("Silver Grommet Eyelet Tank", body_bold), Paragraph("2x2 Heavy Rib Knit + Metal", body_text), Paragraph("Y2K Club / Rock-Star Essential", body_text), Paragraph("₹1,899", body_text), Paragraph("77.9%", body_bold)],
        [Paragraph("Edgy Tops", body_text), Paragraph("High-Neck Denim Crop Zip", body_bold), Paragraph("Washed Denim + Funnel Neck", body_text), Paragraph("Cyber-Biker Cropped Statement", body_text), Paragraph("₹2,999", body_text), Paragraph("73.3%", body_bold)],
        [Paragraph("Accessories", body_text), Paragraph("Distressed Raw-Edge Dad Cap", body_bold), Paragraph("Enzyme Washed Cotton / Denim", body_text), Paragraph("Zero-Size Friction Cart Booster", body_text), Paragraph("₹1,499", body_text), Paragraph("78.7%", body_bold)],
        [Paragraph("Accessories", body_text), Paragraph("Molten Liquid Metal Rings", body_bold), Paragraph("Silver Zinc-Alloy Casting", body_text), Paragraph("High-Margin Impulse Cross-Sell", body_text), Paragraph("₹1,299", body_text), Paragraph("80.0%", body_bold)],
    ]
    t_roster = Table(roster_rows, colWidths=[75, 160, 135, 160, 85, 97])
    t_roster.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0A0A0A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E5E7EB")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 4.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4.5),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    for i in range(1, len(roster_rows)):
        bg = "#FFFFFF" if i % 2 == 1 else "#F9FAFB"
        t_roster.setStyle(TableStyle([('BACKGROUND', (0, i), (-1, i), colors.HexColor(bg))]))

    story.append(t_roster)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 4: PRODUCT SPOTLIGHT - BOTTOMS (ITEMS 1 & 2)
    # =========================================================================
    story.append(Paragraph("03 // CORE BOTTOMS: THE SILHOUETTE ANCHORS", slide_title))
    story.append(Paragraph("Sculptural wide-leg architecture that forms the visual foundation of the GRPHX identity.", slide_subtitle))
    story.append(Spacer(1, 14))

    img1_path = fit_image("media_1795221426230_6642c13c.jpg", 160, 240)
    img1_on_model = fit_image("media_1795221569199_af17afb3.jpg", 160, 240)
    img2_path = fit_image("media_1795220649080_c17a9b6d.jpg", 160, 240)

    p1_desc = [
        Paragraph("ITEM 01: PETAL CURVED-SEAM BALLOON DENIM", h2_dark),
        Spacer(1, 6),
        Paragraph("<b>Silhouette:</b> Extreme balloon horseshoe contour with spiral petal seams wrapping around the knees. Features custom metallic rivet accents along the structural seam lines.<br/>"
                  "<b>Material:</b> 13.5 oz heavy-duty ring-spun cotton denim with dirty vintage stone wash.<br/>"
                  "<b>Market Fit:</b> High-fashion viral silhouette. Photographed above both flat and styled on-model with the grommet tank.<br/><br/>"
                  "• <b>MSRP:</b> ₹4,499 &nbsp;&nbsp;|&nbsp;&nbsp; <b>COGS:</b> ₹1,250 &nbsp;&nbsp;|&nbsp;&nbsp; <b>Margin:</b> 72.2%<br/>"
                  "• <b>Run Size:</b> 75 units (Sizes: 28, 30, 32, 34)", body_text)
    ]

    p2_desc = [
        Paragraph("ITEM 02: CONTRAST SEAM TRACKPANTS", h2_dark),
        Spacer(1, 6),
        Paragraph("<b>Silhouette:</b> Oversized balloon drape featuring curved athletic piping lines that contour the leg and pool over chunky footwear. As featured in AW27 Look 02.<br/>"
                  "<b>Material:</b> 320–360 GSM heavyweight French Terry cotton. High breathability for mild Indian climates.<br/>"
                  "<b>Market Fit:</b> Daily luxury comfort. Designed for airport fits, daily street styling, and campus flexes.<br/><br/>"
                  "• <b>MSRP:</b> ₹3,499 &nbsp;&nbsp;|&nbsp;&nbsp; <b>COGS:</b> ₹900 &nbsp;&nbsp;|&nbsp;&nbsp; <b>Margin:</b> 74.3%<br/>"
                  "• <b>Run Size:</b> 80 units (Sizes: S, M, L, XL)", body_text)
    ]

    col_left_product = Table([[
        Image(img1_path, width=130, height=195) if img1_path else Paragraph("IMG", body_text),
        Image(img1_on_model, width=130, height=195) if img1_on_model else Paragraph("IMG", body_text)
    ], [Paragraph("Flat Product View", caption_style), Paragraph("Styled On-Model View", caption_style)]], colWidths=[140, 140])

    card_p1 = Table([[col_left_product, p1_desc]], colWidths=[290, 410])
    card_p1.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F9FAFB")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
    ]))

    card_p2 = Table([[
        Image(img2_path, width=140, height=170) if img2_path else Paragraph("IMG", body_text),
        p2_desc
    ]], colWidths=[150, 550])
    card_p2.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F9FAFB")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
    ]))

    story.append(card_p1)
    story.append(Spacer(1, 12))
    story.append(card_p2)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 5: PRODUCT SPOTLIGHT - GRAPHIC TEES (ITEMS 3 & 4)
    # =========================================================================
    story.append(Paragraph("04 // CORE GRAPHIC TEES: HIGH-VOLUME LUXURY CANVAS", slide_title))
    story.append(Paragraph("280 GSM structured combed cotton featuring brutalist soundwave and topographical back art.", slide_subtitle))
    story.append(Spacer(1, 14))

    tee1_img = fit_image("media_1795221372553_a3fa7baa.jpg", 175, 235)
    tee2_img = fit_image("media_1795221372571_7447ab4a.jpg", 175, 235)

    tee1_desc = [
        Paragraph("ITEM 03: 'THE DIVIDE' OVERSIZED TEE", h2_dark),
        Spacer(1, 6),
        Paragraph("<b>Aesthetic:</b> High-contrast soundwave / seismic elevation artwork rendered in crisp monochrome high-density screenprint across the upper spine.<br/>"
                  "<b>Base:</b> 280 GSM 100% luxury combed cotton in washed vintage black. Ribbed 1.2-inch collar with reinforced neck tape.<br/>"
                  "<b>Fit:</b> Boxy, dropped shoulder, relaxed sleeves.<br/><br/>"
                  "• <b>MSRP:</b> ₹2,299 &nbsp;&nbsp;|&nbsp;&nbsp; <b>COGS:</b> ₹550 &nbsp;&nbsp;|&nbsp;&nbsp; <b>Margin:</b> 76.1%<br/>"
                  "• <b>Run Size:</b> 100 units (Sizes: S, M, L, XL)", body_text)
    ]

    tee2_desc = [
        Paragraph("ITEM 04: 'THE INNER TERRAIN' OVERSIZED TEE", h2_dark),
        Spacer(1, 6),
        Paragraph("<b>Aesthetic:</b> Topographical elevation contour / organic fingerprint motif printed in carbon black ink on an ecru/cream background.<br/>"
                  "<b>Base:</b> 280 GSM heavy cotton in unbleached vintage cream. Natural texture with zero synthetic blend.<br/>"
                  "<b>Fit:</b> Tailored oversized boxy silhouette for premium drape.<br/><br/>"
                  "• <b>MSRP:</b> ₹2,299 &nbsp;&nbsp;|&nbsp;&nbsp; <b>COGS:</b> ₹550 &nbsp;&nbsp;|&nbsp;&nbsp; <b>Margin:</b> 76.1%<br/>"
                  "• <b>Run Size:</b> 100 units (Sizes: S, M, L, XL)", body_text)
    ]

    card_t1 = Table([[Image(tee1_img, width=155, height=210) if tee1_img else Paragraph("IMG", body_text), tee1_desc]], colWidths=[170, 175])
    card_t1.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F9FAFB")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
    ]))

    card_t2 = Table([[Image(tee2_img, width=155, height=210) if tee2_img else Paragraph("IMG", body_text), tee2_desc]], colWidths=[170, 175])
    card_t2.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F9FAFB")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
    ]))

    tees_row = Table([[card_t1, card_t2]], colWidths=[351, 351])
    tees_row.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(tees_row)
    story.append(Spacer(1, 16))

    tee_synergy = [
        Paragraph("<b>WHY HEAVYWEIGHT TEES IN WINTER?</b> "
                  "Indian customers do not stay outside in freezing temperatures. They transition between climate-controlled vehicles, cafes, clubs, and parties. "
                  "A 280 GSM t-shirt gives the tactile luxury of winter apparel while remaining completely wearable indoors and year-round.", body_text)
    ]
    t_syn = Table([[tee_synergy]], colWidths=[712])
    t_syn.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 12),
        ('RIGHTPADDING', (0,0), (-1,-1), 12),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_syn)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 6: PRODUCT SPOTLIGHT - SHIRTS (ITEMS 5 & 6)
    # =========================================================================
    story.append(Paragraph("05 // SHIRTS & OVERLAYERS: DAY UTILITY & NIGHTLIFE FLEX", slide_title))
    story.append(Paragraph("High-demand festival lace for party season and tactical D-ring overshirts for daytime streetwear.", slide_subtitle))
    story.append(Spacer(1, 14))

    shirt1_img = fit_image("media_1795221372598_bc627acf.jpg", 175, 235)
    shirt2_img = fit_image("media_1795221214355_28c52ab5.jpg", 175, 235)

    s1_desc = [
        Paragraph("ITEM 05: GEOMETRIC LACE CUBAN SHIRT", h2_dark),
        Spacer(1, 6),
        Paragraph("<b>Aesthetic:</b> Sheer geometric lace/crochet weave with Cuban camp collar and relaxed resort drape. Available in Cream and Noir.<br/>"
                  "<b>The Festival Catalyst:</b> Tailor-made for December nightlife in Goa, Mumbai, and Bangalore (Sunburn, NH7, Lollapalooza, NYE). Styled unbuttoned over a white tank or solo.<br/>"
                  "<b>Material:</b> Custom open-knit cotton-poly lace blend.<br/><br/>"
                  "• <b>MSRP:</b> ₹3,299 &nbsp;&nbsp;|&nbsp;&nbsp; <b>COGS:</b> ₹850 &nbsp;&nbsp;|&nbsp;&nbsp; <b>Margin:</b> 74.2%<br/>"
                  "• <b>Run Size:</b> 65 units (Sizes: S, M, L)", body_text)
    ]

    s2_desc = [
        Paragraph("ITEM 06: BLACK UTILITY D-RING CARGO SHIRT", h2_dark),
        Spacer(1, 6),
        Paragraph("<b>Aesthetic:</b> Boxy short-sleeve overshirt featuring dual 3D cargo pockets, tactical nylon hanging strap, and matte black D-ring hardware.<br/>"
                  "<b>Function:</b> Acts as an effortless everyday overlayer over graphic tees. Bridges techwear and casual street aesthetics.<br/>"
                  "<b>Material:</b> 220 GSM breathable structured cotton twill.<br/><br/>"
                  "• <b>MSRP:</b> ₹2,999 &nbsp;&nbsp;|&nbsp;&nbsp; <b>COGS:</b> ₹780 &nbsp;&nbsp;|&nbsp;&nbsp; <b>Margin:</b> 74.0%<br/>"
                  "• <b>Run Size:</b> 70 units (Sizes: M, L, XL)", body_text)
    ]

    card_s1 = Table([[Image(shirt1_img, width=155, height=210) if shirt1_img else Paragraph("IMG", body_text), s1_desc]], colWidths=[170, 175])
    card_s1.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F9FAFB")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
    ]))

    card_s2 = Table([[Image(shirt2_img, width=155, height=210) if shirt2_img else Paragraph("IMG", body_text), s2_desc]], colWidths=[170, 175])
    card_s2.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F9FAFB")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
    ]))

    shirts_row = Table([[card_s1, card_s2]], colWidths=[351, 351])
    shirts_row.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(shirts_row)
    story.append(Spacer(1, 16))

    shirt_callout = [
        Paragraph("<b>BASKET EXPANSION STRATEGY:</b> Customers purchasing either shirt are shown 1-click bundle recommendations on the product page: "
                  "Lace Shirt + Curved Balloon Denim, or Cargo Shirt + 'The Divide' Graphic Tee, lifting single-item transactions into high-margin multi-piece orders.", body_text)
    ]
    t_sc = Table([[shirt_callout]], colWidths=[712])
    t_sc.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 12),
        ('RIGHTPADDING', (0,0), (-1,-1), 12),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_sc)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 7: PRODUCT SPOTLIGHT - EDGY TOPS (ITEMS 7 & 8)
    # =========================================================================
    story.append(Paragraph("06 // EDGY TOPS: CYBER-ROCK & Y2K CLUB STATEMENT", slide_title))
    story.append(Paragraph("Hardware-accented tops engineered for female and androgynous party and concert crowds.", slide_subtitle))
    story.append(Spacer(1, 14))

    top1_img = fit_image("media_1795221569199_af17afb3.jpg", 175, 235)
    top2_img = fit_image("media_1795221496594_5e293172.jpg", 175, 235)

    top1_desc = [
        Paragraph("ITEM 07: SILVER GROMMET EYELET TANK", h2_dark),
        Spacer(1, 6),
        Paragraph("<b>Aesthetic:</b> Acid-washed charcoal ribbed racerback tank detailed with metallic silver grommet rings arranged in a geometric cross across the chest.<br/>"
                  "<b>Hardware Synergy:</b> Seamlessly connects with GRPHX liquid metal jewelry for a cohesive styled aesthetic.<br/>"
                  "<b>Material:</b> 95% cotton, 5% spandex heavy ribbed knit.<br/><br/>"
                  "• <b>MSRP:</b> ₹1,899 &nbsp;&nbsp;|&nbsp;&nbsp; <b>COGS:</b> ₹420 &nbsp;&nbsp;|&nbsp;&nbsp; <b>Margin:</b> 77.9%<br/>"
                  "• <b>Run Size:</b> 60 units (Sizes: XS, S, M)", body_text)
    ]

    top2_desc = [
        Paragraph("ITEM 08: HIGH-NECK DENIM CROP ZIP", h2_dark),
        Spacer(1, 6),
        Paragraph("<b>Aesthetic:</b> Cyber-biker cropped denim vest top featuring an exaggerated funnel neck collar, winged cap shoulders, full front metal zipper, and cinch hem.<br/>"
                  "<b>Function:</b> Can be styled zipped solo as a top or unzipped as a light cropped layer over fitted baby tees and tanks.<br/>"
                  "<b>Material:</b> 12 oz washed light indigo denim.<br/><br/>"
                  "• <b>MSRP:</b> ₹2,999 &nbsp;&nbsp;|&nbsp;&nbsp; <b>COGS:</b> ₹800 &nbsp;&nbsp;|&nbsp;&nbsp; <b>Margin:</b> 73.3%<br/>"
                  "• <b>Run Size:</b> 50 units (Sizes: S, M)", body_text)
    ]

    card_top1 = Table([[Image(top1_img, width=155, height=210) if top1_img else Paragraph("IMG", body_text), top1_desc]], colWidths=[170, 175])
    card_top1.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F9FAFB")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
    ]))

    card_top2 = Table([[Image(top2_img, width=155, height=210) if top2_img else Paragraph("IMG", body_text), top2_desc]], colWidths=[170, 175])
    card_top2.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F9FAFB")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
    ]))

    tops_row = Table([[card_top1, card_top2]], colWidths=[351, 351])
    tops_row.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(tops_row)
    story.append(Spacer(1, 16))

    top_callout = [
        Paragraph("<b>WOMEN'S STREETWEAR SEGMENT:</b> Women represent over 38% of GRPHX's audience growth. "
                  "These two pieces cater directly to the high-demand 'cyber-grunge / festival' segment with extremely low fabric cost and strong social shareability.", body_text)
    ]
    t_tc = Table([[top_callout]], colWidths=[712])
    t_tc.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 12),
        ('RIGHTPADDING', (0,0), (-1,-1), 12),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_tc)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 8: PRODUCT SPOTLIGHT - ACCESSORIES (ITEMS 9 & 10)
    # =========================================================================
    story.append(Paragraph("07 // ACCESSORIES: HIGH-MARGIN PROFIT ENGINES", slide_title))
    story.append(Paragraph("Zero-sizing-friction products driving in-cart order bumps and maximizing return on ad spend (ROAS).", slide_subtitle))
    story.append(Spacer(1, 14))

    acc1_img = fit_image("media_1795221426233_fd8ce9e0.jpg", 175, 235)
    acc2_img = fit_image("media_1795221175143_f06f0edd.jpg", 175, 235)

    a1_desc = [
        Paragraph("ITEM 09: DISTRESSED RAW-EDGE DAD CAP", h2_dark),
        Spacer(1, 6),
        Paragraph("<b>Aesthetic:</b> Vintage enzyme-washed cotton twill with distressed razor cuts along the brim and crown. Available in Washed Charcoal, Indigo Denim, and Ecru Canvas.<br/>"
                  "<b>The Everyday Necessity:</b> South and West India have strong year-round sun. Headwear is an everyday accessory, not seasonal.<br/>"
                  "<b>Sizing:</b> Adjustable metal buckle back strap (One Size Fits All).<br/><br/>"
                  "• <b>MSRP:</b> ₹1,499 &nbsp;&nbsp;|&nbsp;&nbsp; <b>COGS:</b> ₹320 &nbsp;&nbsp;|&nbsp;&nbsp; <b>Margin:</b> 78.7%<br/>"
                  "• <b>Run Size:</b> 80 units (Assorted Washes)", body_text)
    ]

    a2_desc = [
        Paragraph("ITEM 10: MOLTEN LIQUID METAL CHROME RINGS", h2_dark),
        Spacer(1, 6),
        Paragraph("<b>Aesthetic:</b> Brutalist fluid chrome and molten pebble silver rings, knuckle armor, and articulated skeletal cuffs. Unisex cyber-industrial design.<br/>"
                  "<b>Checkout Upsell Engine:</b> Triggered at checkout via post-purchase upsell popup ('Complete Your GRPHX Look for ₹999'). Zero return rate due to sizing.<br/>"
                  "<b>Material:</b> High-polished zinc-alloy with anti-tarnish protective coating.<br/><br/>"
                  "• <b>MSRP:</b> ₹1,299 &nbsp;&nbsp;|&nbsp;&nbsp; <b>COGS:</b> ₹260 &nbsp;&nbsp;|&nbsp;&nbsp; <b>Margin:</b> 80.0%<br/>"
                  "• <b>Run Size:</b> 100 sets (Assorted Adjustable Designs)", body_text)
    ]

    card_acc1 = Table([[Image(acc1_img, width=155, height=210) if acc1_img else Paragraph("IMG", body_text), a1_desc]], colWidths=[170, 175])
    card_acc1.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F9FAFB")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
    ]))

    card_acc2 = Table([[Image(acc2_img, width=155, height=210) if acc2_img else Paragraph("IMG", body_text), a2_desc]], colWidths=[170, 175])
    card_acc2.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F9FAFB")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
    ]))

    acc_row = Table([[card_acc1, card_acc2]], colWidths=[351, 351])
    acc_row.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(acc_row)
    story.append(Spacer(1, 16))

    acc_callout = [
        Paragraph("<b>UNIT ECONOMICS OF ACCESSORIES:</b> Accessories carry an <b>80% gross margin</b> and zero fit-return risk. "
                  "They transform ₹2,300 single-tee orders into ₹3,800–₹4,500 multi-item transactions with zero incremental customer acquisition cost (CAC).", body_text)
    ]
    t_ac = Table([[acc_callout]], colWidths=[712])
    t_ac.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 12),
        ('RIGHTPADDING', (0,0), (-1,-1), 12),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_ac)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 9: THE 60-DAY BI-WEEKLY PIPELINE
    # =========================================================================
    story.append(Paragraph("08 // 60-DAY ROADMAP: THE 15-DAY DROP PIPELINE", slide_title))
    story.append(Paragraph("How the remaining catalog rolls out systematically to sustain retention and recurring revenue.", slide_subtitle))
    story.append(Spacer(1, 12))

    pipe1_img = fit_image("media_1795221214261_344a3f65.jpg", 130, 160)
    pipe2_img = fit_image("media_1795221175138_ef06ad08.jpg", 130, 160)
    pipe3_img = fit_image("media_1795221372603_6cd77281.jpg", 130, 160)
    pipe4_img = fit_image("media_1795220649080_f2af6035.jpg", 130, 160)

    pipe_card1 = [
        Paragraph("<b>DROP 02: DEC 15</b><br/><font color='#6B7280' size=7>RAVE & FESTIVAL CAPSULE</font>", body_bold),
        Spacer(1, 4),
        Image(pipe1_img, width=150, height=135) if pipe1_img else Paragraph("IMG", body_text),
        Spacer(1, 4),
        Paragraph("• Distressed Denim Zip Shirt<br/>• Jacquard Angel Knit Sweater<br/>• Thermal Heatmap Balaclavas<br/><i>Target: Peak NYE & Goa Travel</i>", body_text)
    ]

    pipe_card2 = [
        Paragraph("<b>DROP 03: JAN 01</b><br/><font color='#6B7280' size=7>TACTICAL VOLUME CAPSULE</font>", body_bold),
        Spacer(1, 4),
        Image(pipe3_img, width=150, height=135) if pipe3_img else Paragraph("IMG", body_text),
        Spacer(1, 4),
        Paragraph("• 3D Wave Black Balloon Denim<br/>• Sporty Contrast Half-Zip Tops<br/>• Balloon Cargo Sweatpants<br/><i>Target: New Year Refresh Wave</i>", body_text)
    ]

    pipe_card3 = [
        Paragraph("<b>DROP 04: JAN 15</b><br/><font color='#6B7280' size=7>THE ARCHIVE & HIGH-TICKET</font>", body_bold),
        Spacer(1, 4),
        Image(pipe4_img, width=150, height=135) if pipe4_img else Paragraph("IMG", body_text),
        Spacer(1, 4),
        Paragraph("• Fur-Trim Leather Jacket (MTO)<br/>• Cropped Denim Moto Bolero<br/>• Asymmetrical Cutout Knits<br/><i>Target: High-Ticket Collectors</i>", body_text)
    ]

    t_pipe = Table([[
        make_card(pipe_card1, bg="#F9FAFB", border="#E5E7EB"),
        make_card(pipe_card2, bg="#F9FAFB", border="#E5E7EB"),
        make_card(pipe_card3, bg="#F9FAFB", border="#E5E7EB"),
    ]], colWidths=[237, 237, 237])
    t_pipe.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(t_pipe)
    story.append(Spacer(1, 14))

    mto_note = [
        Paragraph("<b>ZERO-DEADSTOCK POLICY FOR OUTERWEAR:</b> The Fur-Trim Leather Jacket (Drop 04) is listed strictly under a <b>Made-to-Order (MTO)</b> model with a 15–20 day fulfillment window. "
                  "Customers paying ₹8,000–₹12,000 fund the manufacturing cost upfront, completely eliminating inventory holding cost and seasonal obsolescence.", body_text)
    ]
    t_mn = Table([[mto_note]], colWidths=[712])
    t_mn.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 12),
        ('RIGHTPADDING', (0,0), (-1,-1), 12),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_mn)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 10: FINANCIAL MODEL & UNIT ECONOMICS
    # =========================================================================
    story.append(Paragraph("09 // FINANCIAL ARCHITECTURE: UNIT ECONOMICS & ROI", slide_title))
    story.append(Paragraph("Lean capital allocation, rapid inventory turnover, and high gross margin retention.", slide_subtitle))
    story.append(Spacer(1, 14))

    fin_header = [
        Paragraph("<b>PRODUCT SKU</b>", ParagraphStyle('FWH', parent=body_bold, textColor=colors.HexColor("#FFFFFF"))),
        Paragraph("<b>BATCH UNITS</b>", ParagraphStyle('FWH2', parent=body_bold, textColor=colors.HexColor("#FFFFFF"))),
        Paragraph("<b>UNIT COGS</b>", ParagraphStyle('FWH3', parent=body_bold, textColor=colors.HexColor("#FFFFFF"))),
        Paragraph("<b>TOTAL COGS</b>", ParagraphStyle('FWH4', parent=body_bold, textColor=colors.HexColor("#FFFFFF"))),
        Paragraph("<b>RETAIL MSRP</b>", ParagraphStyle('FWH5', parent=body_bold, textColor=colors.HexColor("#FFFFFF"))),
        Paragraph("<b>GROSS REVENUE</b>", ParagraphStyle('FWH6', parent=body_bold, textColor=colors.HexColor("#FFFFFF"))),
        Paragraph("<b>GROSS MARGIN</b>", ParagraphStyle('FWH7', parent=body_bold, textColor=colors.HexColor("#FFFFFF")))
    ]

    fin_rows = [
        fin_header,
        [Paragraph("Petal Curved Balloon Denim", body_text), Paragraph("75", body_text), Paragraph("₹1,250", body_text), Paragraph("₹93,750", body_text), Paragraph("₹4,499", body_text), Paragraph("₹3,37,425", body_text), Paragraph("72.2%", body_bold)],
        [Paragraph("Contrast Seam Trackpants", body_text), Paragraph("80", body_text), Paragraph("₹900", body_text), Paragraph("₹72,000", body_text), Paragraph("₹3,499", body_text), Paragraph("₹2,79,920", body_text), Paragraph("74.3%", body_bold)],
        [Paragraph("'The Divide' 280 GSM Tee", body_text), Paragraph("100", body_text), Paragraph("₹550", body_text), Paragraph("₹55,000", body_text), Paragraph("₹2,299", body_text), Paragraph("₹2,29,900", body_text), Paragraph("76.1%", body_bold)],
        [Paragraph("'The Inner Terrain' 280 GSM Tee", body_text), Paragraph("100", body_text), Paragraph("₹550", body_text), Paragraph("₹55,000", body_text), Paragraph("₹2,299", body_text), Paragraph("₹2,29,900", body_text), Paragraph("76.1%", body_bold)],
        [Paragraph("Geometric Lace Cuban Shirt", body_text), Paragraph("65", body_text), Paragraph("₹850", body_text), Paragraph("₹55,250", body_text), Paragraph("₹3,299", body_text), Paragraph("₹2,14,435", body_text), Paragraph("74.2%", body_bold)],
        [Paragraph("Black Utility D-Ring Cargo Shirt", body_text), Paragraph("70", body_text), Paragraph("₹780", body_text), Paragraph("₹54,600", body_text), Paragraph("₹2,999", body_text), Paragraph("₹2,09,930", body_text), Paragraph("74.0%", body_bold)],
        [Paragraph("Silver Grommet Eyelet Tank", body_text), Paragraph("60", body_text), Paragraph("₹420", body_text), Paragraph("₹25,200", body_text), Paragraph("₹1,899", body_text), Paragraph("₹1,13,940", body_text), Paragraph("77.9%", body_bold)],
        [Paragraph("High-Neck Denim Crop Zip", body_text), Paragraph("50", body_text), Paragraph("₹800", body_text), Paragraph("₹40,000", body_text), Paragraph("₹2,999", body_text), Paragraph("₹1,49,950", body_text), Paragraph("73.3%", body_bold)],
        [Paragraph("Distressed Raw-Edge Dad Cap", body_text), Paragraph("80", body_text), Paragraph("₹320", body_text), Paragraph("₹25,600", body_text), Paragraph("₹1,499", body_text), Paragraph("₹1,19,920", body_text), Paragraph("78.7%", body_bold)],
        [Paragraph("Molten Liquid Metal Rings (Sets)", body_text), Paragraph("100", body_text), Paragraph("₹260", body_text), Paragraph("₹26,000", body_text), Paragraph("₹1,299", body_text), Paragraph("₹1,29,900", body_text), Paragraph("80.0%", body_bold)],
        [Paragraph("<b>TOTALS / BLENDED METRICS</b>", body_bold), Paragraph("<b>780 Units</b>", body_bold), Paragraph("—", body_text), Paragraph("<b>₹5,02,400</b>", body_bold), Paragraph("—", body_text), Paragraph("<b>₹20,15,220</b>", body_bold), Paragraph("<b>75.1%</b>", body_bold)],
    ]

    t_fin = Table(fin_rows, colWidths=[155, 65, 75, 85, 80, 95, 82])
    t_fin.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0A0A0A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E5E7EB")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 3.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3.5),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
        ('BACKGROUND', (0,-1), (-1,-1), colors.HexColor("#E5E7EB")),
    ]))
    for i in range(1, len(fin_rows) - 1):
        bg = "#FFFFFF" if i % 2 == 1 else "#F9FAFB"
        t_fin.setStyle(TableStyle([('BACKGROUND', (0, i), (-1, i), colors.HexColor(bg))]))

    story.append(t_fin)
    story.append(Spacer(1, 14))

    f1 = [Paragraph("<b>CAPITAL EFFICIENCY</b>", body_bold), Spacer(1, 4), Paragraph("• Initial Manufacturing Outlay: <b>₹5.02 Lakhs</b><br/>• Projected Gross Realization: <b>₹20.15 Lakhs</b><br/>• <b>4.01x Gross Capital Multiplier</b> on inventory.", body_text)]
    f2 = [Paragraph("<b>RISK MINIMIZATION</b>", body_bold), Spacer(1, 4), Paragraph("• Average unit batch: 65–80 units per SKU.<br/>• Eliminates post-season clearance losses.<br/>• Fast replenishment turnaround (10 days).", body_text)]
    f3 = [Paragraph("<b>AOV EXPANSION</b>", body_bold), Spacer(1, 4), Paragraph("• Blended AOV Target: <b>₹4,200</b>.<br/>• Cross-selling Caps & Jewelry lifts cart size by 35% without increasing marketing spend.", body_text)]

    t_fincards = Table([[make_card(f1), make_card(f2), make_card(f3)]], colWidths=[237, 237, 237])
    t_fincards.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(t_fincards)

    doc.build(story, canvasmaker=EditorialCanvas)
    print("PDF build complete:", OUTPUT_PDF)

if __name__ == '__main__':
    build_pdf()
