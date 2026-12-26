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
    cache_path = os.path.join(CACHE_DIR, f"opt20_{int(target_w)}_{int(target_h)}_{crop_square}_{filename}")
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
        self.drawString(35, h - 26, "GRPHX // 20-PRODUCT LEAN LAUNCH STRATEGY")
        self.drawRightString(w - 35, h - 26, "WINTER / TRANSITIONAL '27 // FAST-TURNAROUND MODEL")

        self.line(35, 30, w - 35, 30)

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

    title_style = ParagraphStyle(
        'CoverTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=34,
        leading=38,
        textColor=colors.HexColor("#0A0A0A")
    )

    subtitle_style = ParagraphStyle(
        'CoverSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=13.5,
        leading=18,
        textColor=colors.HexColor("#1F2937")
    )

    body_meta = ParagraphStyle(
        'CoverMeta',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=14.5,
        textColor=colors.HexColor("#4B5563")
    )

    slide_title = ParagraphStyle(
        'SlideTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=17,
        leading=21,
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
        fontSize=10.5,
        leading=13.5,
        textColor=colors.HexColor("#0A0A0A")
    )

    body_text = ParagraphStyle(
        'BodyText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=11.5,
        textColor=colors.HexColor("#374151")
    )

    body_bold = ParagraphStyle(
        'BodyBold',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=11.5,
        textColor=colors.HexColor("#111827")
    )

    caption_style = ParagraphStyle(
        'Caption',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7,
        leading=9.5,
        textColor=colors.HexColor("#6B7280")
    )

    def make_card(flowables, bg="#F9FAFB", border="#E5E7EB", pad=10, width=226):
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

    def make_product_card(img_flowable, title_text, bullet_text, price_text, width=168):
        c = [
            Paragraph(f"<b>{title_text}</b>", h2_dark),
            Spacer(1, 4),
            img_flowable,
            Spacer(1, 4),
            Paragraph(bullet_text, body_text),
            Spacer(1, 4),
            Paragraph(price_text, body_bold)
        ]
        t = Table([[c]], colWidths=[width])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F9FAFB")),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
            ('LEFTPADDING', (0,0), (-1,-1), 7),
            ('RIGHTPADDING', (0,0), (-1,-1), 7),
            ('TOPPADDING', (0,0), (-1,-1), 7),
            ('BOTTOMPADDING', (0,0), (-1,-1), 7),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ]))
        return t

    story = []

    # =========================================================================
    # SLIDE 1: COVER
    # =========================================================================
    hero_img_path = fit_image("media_1795221372587_5f028783.jpg", 310, 480)
    hero_flowable = Image(hero_img_path, width=310, height=480) if hero_img_path else Paragraph("HERO IMAGE", body_text)

    cover_left = [
        Spacer(1, 15),
        Paragraph("GRPHX // AW27 CAPSULE STRATEGY", ParagraphStyle('CoverPre', fontName='Helvetica-Bold', fontSize=10, leading=12, textColor=colors.HexColor("#6B7280"))),
        Spacer(1, 8),
        Paragraph("THE 20-PRODUCT LEAN<br/>LAUNCH ARCHITECTURE", title_style),
        Spacer(1, 8),
        Paragraph("Fast-Turnaround Sourcing, Micro-Batch Testing & Pan-India Seasonal Alignment", subtitle_style),
        Spacer(1, 12),
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E5E7EB"), spaceBefore=3, spaceAfter=12),
        Paragraph("<b>EXECUTIVE MEMO & INVESTOR PROPOSAL</b><br/>"
                  "Presenting a high-velocity, capital-efficient streetwear framework. By leveraging ready-stock manufacturing with flat wholesale pricing regardless of volume, "
                  "GRPHX launches <b>20 high-heat products upfront</b> with a lean initial order of just 5–6 units per style (~110 total units). "
                  "Real-time customer purchasing behavior dictates replenishment on a 7–10 day air cargo turnaround, capturing maximum gross margin (75%+) with near-zero deadstock risk.", body_meta),
        Spacer(1, 28),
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
    # SLIDE 2: THE SOURCING ADVANTAGE & LEAN SUPPLY CHAIN
    # =========================================================================
    story.append(Paragraph("01 // THE SOURCING ADVANTAGE: HIGH-SPEED LEAN D2C ENGINE", slide_title))
    story.append(Paragraph("Leveraging ready-stock wholesale flexibility to test 20 styles at full margin without heavy capital lockup.", slide_subtitle))
    story.append(Spacer(1, 12))

    s_c1 = [
        Paragraph("FLAT PRICING SUPERPOWER", h2_dark),
        Spacer(1, 5),
        Paragraph("• <b>Zero MOQ Penalty:</b> Our China supplier network provides flat wholesale pricing whether purchasing 20 units or 50 units per style.<br/><br/>"
                  "• <b>Broad Storefront Credibility:</b> Instead of looking like a tiny startup with 3 tees, GRPHX debuts a world-class 20-product catalog, boosting brand prestige and conversion rates.<br/><br/>"
                  "• <b>Low Capital Exposure:</b> An upfront outlay of only ~₹1.48 Lakhs unlocks 20 production styles.", body_text)
    ]

    s_c2 = [
        Paragraph("THE 'POWER CURVE' BATCH", h2_dark),
        Spacer(1, 5),
        Paragraph("• <b>Size Curve Allocation:</b> Each style is ordered in a concentrated size curve (e.g. Tops: 1x S, 2x M, 2x L, 1x XL = 6 pcs; Denim: 1x 28, 2x 30, 2x 32, 1x 34 = 6 pcs).<br/><br/>"
                  "• <b>Consolidated Air Freight:</b> All ~110 units ship in a single consolidated 35–45 kg air carton (Guangzhou -> Mumbai/Delhi in 7–10 days).<br/><br/>"
                  "• <b>Minimizes Customs Overhead:</b> Single customs clearance entry avoids piecemeal freight penalties.", body_text)
    ]

    s_c3 = [
        Paragraph("THE BUFFER REORDER TRICK", h2_dark),
        Spacer(1, 5),
        Paragraph("• <b>Automated Trigger:</b> The moment unit #2 sells out of 6 on Shopify, an automated reorder for 15–20 units of that specific winning style is triggered with our China agent.<br/><br/>"
                  "• <b>Zero Downtime:</b> Because air transit takes 7–10 days, the replenishment batch lands right as the initial 6 units sell out.<br/><br/>"
                  "• <b>Demand-Backed Scale:</b> Reorders are 100% financed by customer cash collected upfront.", body_text)
    ]

    supply_row = Table([[make_card(s_c1), make_card(s_c2), make_card(s_c3)]], colWidths=[237, 237, 237])
    supply_row.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(supply_row)
    story.append(Spacer(1, 14))

    supply_metrics = [
        [
            Paragraph("<b>20 SKUs</b><br/><font color='#6B7280' size=7>Upfront Catalog Breadth</font>", body_bold),
            Paragraph("<b>~110 UNITS</b><br/><font color='#6B7280' size=7>Total Initial Test Order</font>", body_bold),
            Paragraph("<b>₹1.48 LAKHS</b><br/><font color='#6B7280' size=7>Total Upfront Capital Required</font>", body_bold),
            Paragraph("<b>7–10 DAYS</b><br/><font color='#6B7280' size=7>Air Replenishment Turnaround</font>", body_bold),
        ]
    ]
    t_sm = Table(supply_metrics, colWidths=[178, 178, 178, 178])
    t_sm.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_sm)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 3: SEASONAL CALIBRATION & UNISEX SIZING STRATEGY
    # =========================================================================
    story.append(Paragraph("02 // PAN-INDIA SEASONAL ALIGNMENT & UNISEX ARCHITECTURE", slide_title))
    story.append(Paragraph("Calibrated for the real climate of South & West India (Dec–March) with single-SKU unisex efficiency.", slide_subtitle))
    story.append(Spacer(1, 12))

    u_c1 = [
        Paragraph("THE CLIMATE FIT (DEC–MAR)", h2_dark),
        Spacer(1, 5),
        Paragraph("• <b>Nocturnal & Transitional:</b> Mumbai, Bangalore, Pune, and Goa experience sunny 26°C–30°C days and pleasant 18°C–22°C evenings. Heavy winter snow coats cause immediate deadstock.<br/><br/>"
                  "• <b>The Nightlife Surge:</b> December and January are dominated by music festivals (Sunburn, Lollapalooza, NH7) and clubbing. Sheer lace, grommet tanks, and deconstructed tops are in peak demand.<br/><br/>"
                  "• <b>Trans-Seasonal Durability:</b> Every selected SKU stays relevant from December right through March.", body_text)
    ]

    u_c2 = [
        Paragraph("TRACKPANTS: 100% UNISEX", h2_dark),
        Spacer(1, 5),
        Paragraph("• <b>Elastic Waist + Drawstrings:</b> Adapts seamlessly to female waists (24\"–28\") or male waists (30\"–36\"). Zero fixed-button sizing friction.<br/><br/>"
                  "• <b>Drop-Crotch Balloon Volume:</b> Drapes effortlessly over both male and female hip structures.<br/><br/>"
                  "• <b>Single Pattern Efficiency:</b> S, M, L, XL covers all genders without splitting production lines into men's and women's SKUs.", body_text)
    ]

    u_c3 = [
        Paragraph("DENIM: UNISEX OVERSIZED BLOCK", h2_dark),
        Spacer(1, 5),
        Paragraph("• <b>Wide-Leg Horseshoe Cut:</b> Genderless architectural volume. Worn by girls high-waisted and guys relaxed mid-waist.<br/><br/>"
                  "• <b>Front Rise Standard:</b> Specified with a 12.5\"–13\" universal front rise to ensure complete male comfort while keeping female proportions intact.<br/><br/>"
                  "• <b>Dual Size Guide:</b> Sizes 26 to 34 with clear fit notes ('True size for men; size down 1 for high-waist women').", body_text)
    ]

    unisex_row = Table([[make_card(u_c1), make_card(u_c2), make_card(u_c3)]], colWidths=[237, 237, 237])
    unisex_row.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(unisex_row)
    story.append(Spacer(1, 14))

    u_note = [
        Paragraph("<b>SINGLE-PAGE STOREFRONT MERCHANDISING:</b> In Shopify, bottom-wear is listed under gender-neutral titles (e.g. <i>'Petal Curved Balloon Denim (Unisex)'</i>) featuring dual-model lookbook galleries. "
                  "This consolidates SEO traffic, doubles on-page social proof, and eliminates inventory fragmentation.", body_text)
    ]
    t_un = Table([[u_note]], colWidths=[712])
    t_un.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 12),
        ('RIGHTPADDING', (0,0), (-1,-1), 12),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_un)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 4: CATEGORY 1 - SCULPTURAL BOTTOMS (4 SKUS - UNISEX)
    # =========================================================================
    story.append(Paragraph("03 // CATEGORY 1: SCULPTURAL BOTTOMS (4 SKUS - UNISEX)", slide_title))
    story.append(Paragraph("Architectural silhouettes acting as the foundation of the GRPHX lookbook. 100% all-season durability.", slide_subtitle))
    story.append(Spacer(1, 10))

    b1_img = fit_image("media_1795221426230_6642c13c.jpg", 145, 175)
    b2_img = fit_image("media_1795220649080_c17a9b6d.jpg", 145, 175)
    b3_img = fit_image("media_1795221372603_6cd77281.jpg", 145, 175)
    b4_img = fit_image("media_1795221175132_eab69a05.jpg", 145, 175)

    card_b1 = make_product_card(
        Image(b1_img, width=130, height=155) if b1_img else Paragraph("IMG", body_text),
        "01. Petal Balloon Denim",
        "• 13.5 oz tinted stone wash<br/>• Spiral petal seams with rivets<br/>• Horseshoe curve silhouette<br/>• Unisex grading (26–34)",
        "MSRP: ₹4,499 | Margin: 72%"
    )
    card_b2 = make_product_card(
        Image(b2_img, width=130, height=155) if b2_img else Paragraph("IMG", body_text),
        "02. Contrast Trackpants",
        "• 320–360 GSM French Terry<br/>• Curved athletic white piping<br/>• Deep pooling streetwear drape<br/>• Unisex elastic (S–XL)",
        "MSRP: ₹3,499 | Margin: 74%"
    )
    card_b3 = make_product_card(
        Image(b3_img, width=130, height=155) if b3_img else Paragraph("IMG", body_text),
        "03. 3D Wave Panel Denim",
        "• Faded black washed denim<br/>• Sculptural 3D contour panels<br/>• Ultra-baggy horseshoe fit<br/>• Unisex grading (28–34)",
        "MSRP: ₹4,699 | Margin: 73%"
    )
    card_b4 = make_product_card(
        Image(b4_img, width=130, height=155) if b4_img else Paragraph("IMG", body_text),
        "04. Balloon Cargo Sweats",
        "• Heavyweight heather fleece<br/>• Deep envelope 3D pockets<br/>• Bungee cinch hem details<br/>• Unisex elastic (S–XL)",
        "MSRP: ₹3,299 | Margin: 74%"
    )

    row_b = Table([[card_b1, card_b2, card_b3, card_b4]], colWidths=[178, 178, 178, 178])
    row_b.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(row_b)
    story.append(Spacer(1, 10))

    b_summary = [
        Paragraph("<b>INVENTORY TEST SETUP:</b> Order 6 units of each style (24 units total bottom-wear). Capital investment: ~₹27,000. Realization: ~₹93,000. Replenishment triggered at 2 sales.", body_text)
    ]
    t_bs = Table([[b_summary]], colWidths=[712])
    t_bs.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_bs)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 5: CATEGORY 2 - HEAVYWEIGHT GRAPHIC TEES (4 SKUS - 280 GSM)
    # =========================================================================
    story.append(Paragraph("04 // CATEGORY 2: HEAVYWEIGHT GRAPHIC TEES (4 SKUS - 280 GSM)", slide_title))
    story.append(Paragraph("280 GSM luxury combed cotton canvas featuring minimalist brutalist and topographical line graphics.", slide_subtitle))
    story.append(Spacer(1, 10))

    t1_img = fit_image("media_1795221372553_a3fa7baa.jpg", 145, 175)
    t2_img = fit_image("media_1795221372571_7447ab4a.jpg", 145, 175)
    t3_img = fit_image("media_1795221372558_09305ef5.jpg", 145, 175)
    t4_img = fit_image("media_1795221372581_ec470661.jpg", 145, 175)

    card_t1 = make_product_card(
        Image(t1_img, width=130, height=155) if t1_img else Paragraph("IMG", body_text),
        "05. 'The Divide' Tee",
        "• 280 GSM combed cotton<br/>• Seismic soundwave back art<br/>• Washed vintage charcoal black<br/>• Unisex boxy cut (S–XL)",
        "MSRP: ₹2,299 | Margin: 76%"
    )
    card_t2 = make_product_card(
        Image(t2_img, width=130, height=155) if t2_img else Paragraph("IMG", body_text),
        "06. 'The Inner Terrain'",
        "• 280 GSM luxury heavy cotton<br/>• Topographical fingerprint art<br/>• Natural unbleached cream<br/>• Unisex boxy cut (S–XL)",
        "MSRP: ₹2,299 | Margin: 76%"
    )
    card_t3 = make_product_card(
        Image(t3_img, width=130, height=155) if t3_img else Paragraph("IMG", body_text),
        "07. 'The Current' Tee",
        "• 280 GSM combed cotton<br/>• Vertical spine fluid smoke wave<br/>• High-density white screenprint<br/>• Unisex boxy cut (S–XL)",
        "MSRP: ₹2,299 | Margin: 76%"
    )
    card_t4 = make_product_card(
        Image(t4_img, width=130, height=155) if t4_img else Paragraph("IMG", body_text),
        "08. 'The Becoming' Tee",
        "• 280 GSM heavy cotton<br/>• Morphing organic topo contour<br/>• Washed carbon black base<br/>• Unisex boxy cut (S–XL)",
        "MSRP: ₹2,299 | Margin: 76%"
    )

    row_t = Table([[card_t1, card_t2, card_t3, card_t4]], colWidths=[178, 178, 178, 178])
    row_t.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(row_t)
    story.append(Spacer(1, 10))

    t_summary = [
        Paragraph("<b>VOLUME ENGINE:</b> 6 units per tee style = 24 total units. Capital investment: ~₹13,200. Realization: ~₹55,000. Provides entry price point for brand discovery.", body_text)
    ]
    t_ts = Table([[t_summary]], colWidths=[712])
    t_ts.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_ts)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 6: CATEGORY 3 - NIGHTLIFE, FESTIVAL & UTILITY SHIRTS (4 SKUS)
    # =========================================================================
    story.append(Paragraph("05 // CATEGORY 3: NIGHTLIFE, FESTIVAL & UTILITY SHIRTS (4 SKUS)", slide_title))
    story.append(Paragraph("High-demand festival sheer lace, raw-edge denim overshirts, and utility tactical layers.", slide_subtitle))
    story.append(Spacer(1, 10))

    s1_img = fit_image("media_1795221372598_bc627acf.jpg", 145, 175)
    s2_img = fit_image("media_1795221214261_344a3f65.jpg", 145, 175)
    s3_img = fit_image("media_1795221214355_28c52ab5.jpg", 145, 175)
    s4_img = fit_image("media_1795221372593_ec89a949.jpg", 145, 175)

    card_s1 = make_product_card(
        Image(s1_img, width=130, height=155) if s1_img else Paragraph("IMG", body_text),
        "09. Geometric Lace Shirt",
        "• Sheer geometric lace weave<br/>• Cuban camp collar silhouette<br/>• Peak Goa/NYE festival flex<br/>• Relaxed drape (S–L)",
        "MSRP: ₹3,299 | Margin: 74%"
    )
    card_s2 = make_product_card(
        Image(s2_img, width=130, height=155) if s2_img else Paragraph("IMG", body_text),
        "10. Distressed Denim Zip",
        "• Short-sleeve boxy zip denim<br/>• Raw shredded chest branding<br/>• Frayed hem & vintage wash<br/>• Y2K overshirt fit (M–XL)",
        "MSRP: ₹3,499 | Margin: 73%"
    )
    card_s3 = make_product_card(
        Image(s3_img, width=130, height=155) if s3_img else Paragraph("IMG", body_text),
        "11. Utility D-Ring Cargo",
        "• 220 GSM structured twill<br/>• Dual 3D flap cargo pockets<br/>• Tactical D-ring nylon strap<br/>• Streetwear daily layer (M–XL)",
        "MSRP: ₹2,999 | Margin: 74%"
    )
    card_s4 = make_product_card(
        Image(s4_img, width=130, height=155) if s4_img else Paragraph("IMG", body_text),
        "12. Open-Knit Beach Knit",
        "• Distressed open-gauge weave<br/>• High breathability knitwear<br/>• Ecru / Mustard coastal flex<br/>• Relaxed crew (S–L)",
        "MSRP: ₹3,199 | Margin: 74%"
    )

    row_s = Table([[card_s1, card_s2, card_s3, card_s4]], colWidths=[178, 178, 178, 178])
    row_s.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(row_s)
    story.append(Spacer(1, 10))

    s_summary = [
        Paragraph("<b>NIGHTLIFE POSITIONING:</b> 6 units per shirt style = 24 units total. Capital: ~₹19,500. Realization: ~₹77,000. Captures peak December/January festival and clubbing demand.", body_text)
    ]
    t_ss = Table([[s_summary]], colWidths=[712])
    t_ss.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_ss)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 7: CATEGORY 4 - EDGY STATEMENT TOPS & SHRUGS (4 SKUS)
    # =========================================================================
    story.append(Paragraph("06 // CATEGORY 4: EDGY STATEMENT TOPS & SHRUGS (4 SKUS)", slide_title))
    story.append(Paragraph("Hardware-accented tops engineered for party crowds, club nights, and concert festival goers.", slide_subtitle))
    story.append(Spacer(1, 10))

    e1_img = fit_image("media_1795221569199_af17afb3.jpg", 145, 175)
    e2_img = fit_image("media_1795221496594_5e293172.jpg", 145, 175)
    e3_img = fit_image("media_1795221214289_ef09094f.jpg", 145, 175)
    e4_img = fit_image("media_1795221214285_6b4e4f16.jpg", 145, 175)

    card_e1 = make_product_card(
        Image(e1_img, width=130, height=155) if e1_img else Paragraph("IMG", body_text),
        "13. Grommet Eyelet Tank",
        "• Acid-washed charcoal rib knit<br/>• Silver metal grommet cross<br/>• Ties to chrome ring hardware<br/>• Racerback cut (XS–M)",
        "MSRP: ₹1,899 | Margin: 78%"
    )
    card_e2 = make_product_card(
        Image(e2_img, width=130, height=155) if e2_img else Paragraph("IMG", body_text),
        "14. Denim Crop Zip Vest",
        "• Washed light indigo denim<br/>• Funnel neck & winged shoulders<br/>• Wear solo or light outer layer<br/>• Cinch waist (S–M)",
        "MSRP: ₹2,999 | Margin: 73%"
    )
    card_e3 = make_product_card(
        Image(e3_img, width=130, height=155) if e3_img else Paragraph("IMG", body_text),
        "15. Cutout Neckline Knit",
        "• Fine-gauge breathable knit<br/>• Asymmetrical clavicle cutout<br/>• Korean minimal / clean aesthetic<br/>• Stretch fit (S–L)",
        "MSRP: ₹2,499 | Margin: 76%"
    )
    card_e4 = make_product_card(
        Image(e4_img, width=130, height=155) if e4_img else Paragraph("IMG", body_text),
        "16. Sporty Contour Top",
        "• Mock-neck half-zip fitted top<br/>• Curved athletic flatlock piping<br/>• Gorpcore / cyber-sport look<br/>• Second-skin stretch (S–L)",
        "MSRP: ₹2,299 | Margin: 76%"
    )

    row_e = Table([[card_e1, card_e2, card_e3, card_e4]], colWidths=[178, 178, 178, 178])
    row_e.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(row_e)
    story.append(Spacer(1, 10))

    e_summary = [
        Paragraph("<b>WOMEN & FESTIVAL APPEAL:</b> 5 units per edgy top style = 20 units total. Capital: ~₹13,200. Realization: ~₹48,500. Drives viral styling content on TikTok and Instagram Reels.", body_text)
    ]
    t_es = Table([[e_summary]], colWidths=[712])
    t_es.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_es)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 8: CATEGORY 5 - ACCESSORIES & HIGHLIGHT OUTERWEAR (4 SKUS)
    # =========================================================================
    story.append(Paragraph("07 // CATEGORY 5: ACCESSORIES & HIGHLIGHT OUTERWEAR (4 SKUS)", slide_title))
    story.append(Paragraph("High-margin zero-size friction items that boost Average Order Value (AOV) across the entire store.", slide_subtitle))
    story.append(Spacer(1, 10))

    a1_img = fit_image("media_1795221426233_fd8ce9e0.jpg", 145, 175)
    a2_img = fit_image("media_1795221175143_f06f0edd.jpg", 145, 175)
    a3_img = fit_image("media_1795221426244_e67d1b80.jpg", 145, 175)
    a4_img = fit_image("media_1795221372602_4f649c01.jpg", 145, 175)

    card_a1 = make_product_card(
        Image(a1_img, width=130, height=155) if a1_img else Paragraph("IMG", body_text),
        "17. Distressed Dad Cap",
        "• Enzyme washed cotton twill<br/>• Frayed shredded brim edges<br/>• Charcoal, Denim & Cream<br/>• One-Size (Adjustable)",
        "MSRP: ₹1,499 | Margin: 79%"
    )
    card_a2 = make_product_card(
        Image(a2_img, width=130, height=155) if a2_img else Paragraph("IMG", body_text),
        "18. Liquid Chrome Rings",
        "• Molten fluid silver zinc-alloy<br/>• Knuckle guard & pebble rings<br/>• Zero-size checkout upsell<br/>• Anti-tarnish finish",
        "MSRP: ₹1,299 | Margin: 80%"
    )
    card_a3 = make_product_card(
        Image(a3_img, width=130, height=155) if a3_img else Paragraph("IMG", body_text),
        "19. Heatmap Balaclava",
        "• Thermal infrared gradient print<br/>• Wear as full mask or headband<br/>• Techno rave / drill visual hook<br/>• Breathable stretch",
        "MSRP: ₹1,299 | Margin: 79%"
    )
    card_a4 = make_product_card(
        Image(a4_img, width=130, height=155) if a4_img else Paragraph("IMG", body_text),
        "20. Cropped Moto Bolero",
        "• Washed denim moto shrug<br/>• Buckled high-collar closure<br/>• Raw crop styling statement<br/>• Universal sizing (Free)",
        "MSRP: ₹2,699 | Margin: 74%"
    )

    row_a = Table([[card_a1, card_a2, card_a3, card_a4]], colWidths=[178, 178, 178, 178])
    row_a.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(row_a)
    story.append(Spacer(1, 10))

    a_summary = [
        Paragraph("<b>AOV MULTIPLIERS:</b> 6 units per accessory/shrug = 24 units total. Capital: ~₹9,200. Realization: ~₹40,800. In-cart popups convert at 22%, lifting average order value to ₹4,200.", body_text)
    ]
    t_as = Table([[a_summary]], colWidths=[712])
    t_as.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_as)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 9: 4-MONTH REPLENISHMENT & TRANSITION PIPELINE (DEC–MAR)
    # =========================================================================
    story.append(Paragraph("08 // 4-MONTH ROADMAP: TEST, REORDER & SEASONAL TRANSITION", slide_title))
    story.append(Paragraph("Systematic customer validation from December transitional nightlife through March coastal summer.", slide_subtitle))
    story.append(Spacer(1, 12))

    m_c1 = [
        Paragraph("DECEMBER: THE 20-SKU TEST", h2_dark),
        Spacer(1, 5),
        Paragraph("• <b>Launch Day:</b> All 20 SKUs live upfront on the storefront.<br/>"
                  "• <b>Focus:</b> Capture peak festive, rave, and Goa holiday travel traffic.<br/>"
                  "• <b>Algorithmic Testing:</b> Run Reels featuring each category. Track cart additions.<br/>"
                  "• <b>Replenishment:</b> First winning styles reordered via China air freight within 7 days.", body_text)
    ]

    m_c2 = [
        Paragraph("JANUARY: WINNER SCALING", h2_dark),
        Spacer(1, 5),
        Paragraph("• <b>Bulk Influx:</b> Winning bottom-wear and graphic tees scale to 30–50 unit reorders.<br/>"
                  "• <b>Drop The Archive:</b> Open 10-day pre-order window for the Made-to-Order Fur Leather Jacket.<br/>"
                  "• <b>Post-Holiday Refresh:</b> Promote everyday streetwear (cargos + 280 GSM tees).", body_text)
    ]

    m_c3 = [
        Paragraph("FEBRUARY: PRE-SPRING SHIFT", h2_dark),
        Spacer(1, 5),
        Paragraph("• <b>Date-Night & Romance:</b> Heavy focus on Asymmetrical Cutout Knits and Sporty Contour Half-Zips for Valentine's week.<br/>"
                  "• <b>Light Denim Washes:</b> Restock Horseshoe Denim and Distressed Raw-Edge Caps.<br/>"
                  "• <b>Winter Off-Ramp:</b> Zero clearance discounting needed because SKUs are non-seasonal.", body_text)
    ]

    m_c4 = [
        Paragraph("MARCH: HIGH-SUMMER RESORT", h2_dark),
        Spacer(1, 5),
        Paragraph("• <b>Coastal Festival Push:</b> Double down on Distressed Open-Knit Sweaters and Geometric Lace Cuban Shirts.<br/>"
                  "• <b>Summer Expansion:</b> Introduce tech utility shorts and lightweight tanks as natural extensions.<br/>"
                  "• <b>Cash Reinvestment:</b> Profits from Dec–Feb fund full summer bulk runs.", body_text)
    ]

    four_month_table = Table([[make_card(m_c1, width=168), make_card(m_c2, width=168), make_card(m_c3, width=168), make_card(m_c4, width=168)]], colWidths=[178, 178, 178, 178])
    four_month_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(four_month_table)
    story.append(Spacer(1, 14))

    m_note = [
        Paragraph("<b>THE CAPITAL VELOCITY ADVANTAGE:</b> By using China ready-stock reorders instead of rigid 90-day manufacturing cycles, "
                  "the brand recycles initial capital <b>3.5 to 4 times</b> over 120 days. Capital is only allocated to products with confirmed customer conversion.", body_text)
    ]
    t_mn2 = Table([[m_note]], colWidths=[712])
    t_mn2.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F3F4F6")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 12),
        ('RIGHTPADDING', (0,0), (-1,-1), 12),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_mn2)
    story.append(PageBreak())

    # =========================================================================
    # SLIDE 10: FINANCIAL MODEL & UNIT ECONOMICS MATRIX (20 SKUS)
    # =========================================================================
    story.append(Paragraph("09 // FINANCIAL ARCHITECTURE: THE 20-SKU TEST BATCH ECONOMICS", slide_title))
    story.append(Paragraph("Lean initial capital requirement of ₹1.48L yielding ₹5.92L gross realization on a 75.0% blended margin.", slide_subtitle))
    story.append(Spacer(1, 10))

    fin_header = [
        Paragraph("<b>PRODUCT SKU</b>", ParagraphStyle('FWH', parent=body_bold, textColor=colors.HexColor("#FFFFFF"))),
        Paragraph("<b>CATEGORY</b>", ParagraphStyle('FWH2', parent=body_bold, textColor=colors.HexColor("#FFFFFF"))),
        Paragraph("<b>TEST UNITS</b>", ParagraphStyle('FWH3', parent=body_bold, textColor=colors.HexColor("#FFFFFF"))),
        Paragraph("<b>UNIT COGS</b>", ParagraphStyle('FWH4', parent=body_bold, textColor=colors.HexColor("#FFFFFF"))),
        Paragraph("<b>TOTAL COGS</b>", ParagraphStyle('FWH5', parent=body_bold, textColor=colors.HexColor("#FFFFFF"))),
        Paragraph("<b>RETAIL MSRP</b>", ParagraphStyle('FWH6', parent=body_bold, textColor=colors.HexColor("#FFFFFF"))),
        Paragraph("<b>GROSS REVENUE</b>", ParagraphStyle('FWH7', parent=body_bold, textColor=colors.HexColor("#FFFFFF"))),
        Paragraph("<b>GROSS MARGIN</b>", ParagraphStyle('FWH8', parent=body_bold, textColor=colors.HexColor("#FFFFFF")))
    ]

    fin_rows = [
        fin_header,
        [Paragraph("01. Petal Curved Balloon Denim", body_text), Paragraph("Bottoms", caption_style), Paragraph("6", body_text), Paragraph("₹1,250", body_text), Paragraph("₹7,500", body_text), Paragraph("₹4,499", body_text), Paragraph("₹26,994", body_text), Paragraph("72.2%", body_bold)],
        [Paragraph("02. Contrast Seam Trackpants", body_text), Paragraph("Bottoms", caption_style), Paragraph("6", body_text), Paragraph("₹900", body_text), Paragraph("₹5,400", body_text), Paragraph("₹3,499", body_text), Paragraph("₹20,994", body_text), Paragraph("74.3%", body_bold)],
        [Paragraph("03. 3D Wave Black Balloon Denim", body_text), Paragraph("Bottoms", caption_style), Paragraph("6", body_text), Paragraph("₹1,280", body_text), Paragraph("₹7,680", body_text), Paragraph("₹4,699", body_text), Paragraph("₹28,194", body_text), Paragraph("72.8%", body_bold)],
        [Paragraph("04. Balloon Cargo Sweatpants", body_text), Paragraph("Bottoms", caption_style), Paragraph("6", body_text), Paragraph("₹850", body_text), Paragraph("₹5,100", body_text), Paragraph("₹3,299", body_text), Paragraph("₹19,794", body_text), Paragraph("74.2%", body_bold)],
        [Paragraph("05. 'The Divide' 280 GSM Tee", body_text), Paragraph("Tees", caption_style), Paragraph("6", body_text), Paragraph("₹550", body_text), Paragraph("₹3,300", body_text), Paragraph("₹2,299", body_text), Paragraph("₹13,794", body_text), Paragraph("76.1%", body_bold)],
        [Paragraph("06. 'The Inner Terrain' 280 GSM Tee", body_text), Paragraph("Tees", caption_style), Paragraph("6", body_text), Paragraph("₹550", body_text), Paragraph("₹3,300", body_text), Paragraph("₹2,299", body_text), Paragraph("₹13,794", body_text), Paragraph("76.1%", body_bold)],
        [Paragraph("07. 'The Current' 280 GSM Tee", body_text), Paragraph("Tees", caption_style), Paragraph("6", body_text), Paragraph("₹550", body_text), Paragraph("₹3,300", body_text), Paragraph("₹2,299", body_text), Paragraph("₹13,794", body_text), Paragraph("76.1%", body_bold)],
        [Paragraph("08. 'The Becoming' 280 GSM Tee", body_text), Paragraph("Tees", caption_style), Paragraph("6", body_text), Paragraph("₹550", body_text), Paragraph("₹3,300", body_text), Paragraph("₹2,299", body_text), Paragraph("₹13,794", body_text), Paragraph("76.1%", body_bold)],
        [Paragraph("09. Geometric Lace Cuban Shirt", body_text), Paragraph("Shirts", caption_style), Paragraph("6", body_text), Paragraph("₹850", body_text), Paragraph("₹5,100", body_text), Paragraph("₹3,299", body_text), Paragraph("₹19,794", body_text), Paragraph("74.2%", body_bold)],
        [Paragraph("10. Distressed Denim Zip Shirt", body_text), Paragraph("Shirts", caption_style), Paragraph("6", body_text), Paragraph("₹920", body_text), Paragraph("₹5,520", body_text), Paragraph("₹3,499", body_text), Paragraph("₹20,994", body_text), Paragraph("73.7%", body_bold)],
        [Paragraph("11. Black Utility D-Ring Cargo", body_text), Paragraph("Shirts", caption_style), Paragraph("6", body_text), Paragraph("₹780", body_text), Paragraph("₹4,680", body_text), Paragraph("₹2,999", body_text), Paragraph("₹17,994", body_text), Paragraph("74.0%", body_bold)],
        [Paragraph("12. Open-Knit Beach Knit", body_text), Paragraph("Shirts", caption_style), Paragraph("6", body_text), Paragraph("₹820", body_text), Paragraph("₹4,920", body_text), Paragraph("₹3,199", body_text), Paragraph("₹19,194", body_text), Paragraph("74.4%", body_bold)],
        [Paragraph("13. Silver Grommet Eyelet Tank", body_text), Paragraph("Tops", caption_style), Paragraph("5", body_text), Paragraph("₹420", body_text), Paragraph("₹2,100", body_text), Paragraph("₹1,899", body_text), Paragraph("₹9,495", body_text), Paragraph("77.9%", body_bold)],
        [Paragraph("14. High-Neck Denim Crop Zip", body_text), Paragraph("Tops", caption_style), Paragraph("5", body_text), Paragraph("₹800", body_text), Paragraph("₹4,000", body_text), Paragraph("₹2,999", body_text), Paragraph("₹14,995", body_text), Paragraph("73.3%", body_bold)],
        [Paragraph("15. Cutout Neckline Knit Top", body_text), Paragraph("Tops", caption_style), Paragraph("5", body_text), Paragraph("₹600", body_text), Paragraph("₹3,000", body_text), Paragraph("₹2,499", body_text), Paragraph("₹12,495", body_text), Paragraph("76.0%", body_bold)],
        [Paragraph("16. Sporty Contour Half-Zip Top", body_text), Paragraph("Tops", caption_style), Paragraph("5", body_text), Paragraph("₹550", body_text), Paragraph("₹2,750", body_text), Paragraph("₹2,299", body_text), Paragraph("₹11,495", body_text), Paragraph("76.1%", body_bold)],
        [Paragraph("17. Distressed Raw-Edge Dad Cap", body_text), Paragraph("Accessories", caption_style), Paragraph("6", body_text), Paragraph("₹320", body_text), Paragraph("₹1,920", body_text), Paragraph("₹1,499", body_text), Paragraph("₹8,994", body_text), Paragraph("78.7%", body_bold)],
        [Paragraph("18. Liquid Chrome Rings (Sets)", body_text), Paragraph("Accessories", caption_style), Paragraph("6", body_text), Paragraph("₹260", body_text), Paragraph("₹1,560", body_text), Paragraph("₹1,299", body_text), Paragraph("₹7,794", body_text), Paragraph("80.0%", body_bold)],
        [Paragraph("19. Heatmap Balaclava Gaiter", body_text), Paragraph("Accessories", caption_style), Paragraph("6", body_text), Paragraph("₹270", body_text), Paragraph("₹1,620", body_text), Paragraph("₹1,299", body_text), Paragraph("₹7,794", body_text), Paragraph("79.2%", body_bold)],
        [Paragraph("20. Cropped Moto Denim Bolero", body_text), Paragraph("Accessories", caption_style), Paragraph("6", body_text), Paragraph("₹700", body_text), Paragraph("₹4,200", body_text), Paragraph("₹2,699", body_text), Paragraph("₹16,194", body_text), Paragraph("74.1%", body_bold)],
        [Paragraph("<b>TOTALS / TEST BATCH</b>", body_bold), Paragraph("<b>20 Styles</b>", body_bold), Paragraph("<b>114 Units</b>", body_bold), Paragraph("—", body_text), Paragraph("<b>₹81,850</b>", body_bold), Paragraph("—", body_text), Paragraph("<b>₹3,41,835</b>", body_bold), Paragraph("<b>76.1%</b>", body_bold)],
    ]

    t_fin = Table(fin_rows, colWidths=[140, 60, 52, 60, 65, 65, 75, 65])
    t_fin.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0A0A0A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E5E7EB")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 2.2),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.2),
        ('LEFTPADDING', (0,0), (-1,-1), 4),
        ('RIGHTPADDING', (0,0), (-1,-1), 4),
        ('BACKGROUND', (0,-1), (-1,-1), colors.HexColor("#E5E7EB")),
    ]))
    for i in range(1, len(fin_rows) - 1):
        bg = "#FFFFFF" if i % 2 == 1 else "#F9FAFB"
        t_fin.setStyle(TableStyle([('BACKGROUND', (0, i), (-1, i), colors.HexColor(bg))]))

    story.append(t_fin)
    story.append(Spacer(1, 10))

    f1 = [Paragraph("<b>MICRO-CAPITAL DEPLOYMENT</b>", body_bold), Spacer(1, 3), Paragraph("• Initial 114 Units Product Cost: <b>₹81,850</b><br/>• Est. Air Cargo & Clearance: <b>~₹35,000</b><br/>• <b>Total Outlay: ~₹1.17 Lakhs</b>", body_text)]
    f2 = [Paragraph("<b>EXTREME CAPITAL MULTIPLIER</b>", body_bold), Spacer(1, 3), Paragraph("• Gross Sales Realization: <b>₹3.41 Lakhs</b><br/>• <b>2.91x Net Cash Multiplier</b> on test batch.<br/>• Zero risk of stuck inventory.", body_text)]
    f3 = [Paragraph("<b>REORDER VELOCITY</b>", body_bold), Spacer(1, 3), Paragraph("• Fast 7–10 day replenishment cycle.<br/>• Reorders funded by customer payments.<br/>• Winners scale to 50–100 unit batches.", body_text)]

    t_fincards = Table([[make_card(f1, width=226), make_card(f2, width=226), make_card(f3, width=226)]], colWidths=[237, 237, 237])
    t_fincards.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(t_fincards)

    doc.build(story, canvasmaker=EditorialCanvas)
    print("New 20-SKU presentation complete:", OUTPUT_PDF)

if __name__ == '__main__':
    build_pdf()
