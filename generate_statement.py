import os
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)
from reportlab.pdfgen import canvas

OUTPUT_PDF = "/Users/abhiknandy/Documents/GRPHX-Website/GRPHX_Consolidated_Account_Statement.pdf"

class NumberedCanvas(canvas.Canvas):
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
            self.draw_footer(num_pages)
            super().showPage()
        super().save()

    def draw_footer(self, total_pages):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#6B7280"))
        self.drawString(40, 25, "GRPHX // Consolidated Financial & Expenditure Statement")
        self.drawRightString(A4[0] - 40, 25, f"Page {self._pageNumber} of {total_pages}")
        self.setStrokeColor(colors.HexColor("#E5E7EB"))
        self.setLineWidth(0.5)
        self.line(40, 35, A4[0] - 40, 35)
        self.restoreState()

def build_statement():
    doc = SimpleDocTemplate(
        OUTPUT_PDF,
        pagesize=A4,
        leftMargin=40,
        rightMargin=40,
        topMargin=28,
        bottomMargin=28
    )

    styles = getSampleStyleSheet()

    brand_style = ParagraphStyle(
        'Brand',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=24,
        leading=28,
        textColor=colors.HexColor("#0A0A0A")
    )

    sub_style = ParagraphStyle(
        'Sub',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=15,
        textColor=colors.HexColor("#1F2937")
    )

    meta_style = ParagraphStyle(
        'Meta',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#4B5563")
    )

    section_heading = ParagraphStyle(
        'SectionH',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#0A0A0A")
    )

    th_style = ParagraphStyle(
        'TH',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#FFFFFF")
    )

    th_r_style = ParagraphStyle(
        'THR',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        alignment=2,
        textColor=colors.HexColor("#FFFFFF")
    )

    td_style = ParagraphStyle(
        'TD',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#1F2937")
    )

    td_bold = ParagraphStyle(
        'TDBold',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#0A0A0A")
    )

    td_r = ParagraphStyle(
        'TDR',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=11.5,
        alignment=2,
        textColor=colors.HexColor("#1F2937")
    )

    td_r_bold = ParagraphStyle(
        'TDRBold',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11.5,
        alignment=2,
        textColor=colors.HexColor("#0A0A0A")
    )

    story = []

    story.append(Paragraph("GRPHX", brand_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph("Consolidated Account Statement — Business Expenditure & Capital Allocation", sub_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph("Reporting Period: Consolidated Multi-Month & Launch Deployment | Currency: INR (₹) | Prepared from user-reported accounts", meta_style))
    story.append(Spacer(1, 8))

    # SECTION 1: BUSINESS EXPENDITURE
    story.append(Paragraph("Business Expenditure & Capital Deployment", section_heading))
    story.append(Spacer(1, 6))

    exp_data = [
        [Paragraph("<b>Expense Category</b>", th_style), Paragraph("<b>Status / Category</b>", th_style), Paragraph("<b>Amount</b>", th_r_style)],
        # Previously Recorded (Hoodie sample removed)
        [Paragraph("China garment samples", td_style), Paragraph("R&D / Sourcing", td_style), Paragraph("INR 56,475", td_r)],
        [Paragraph("Myntra production", td_style), Paragraph("Inventory / Marketplace", td_style), Paragraph("INR 35,000", td_r)],
        [Paragraph("Trackpant & women’s T-shirt fabric and production", td_style), Paragraph("Manufacturing", td_style), Paragraph("INR 115,000", td_r)],
        [Paragraph("Office rent", td_style), Paragraph("Overheads", td_style), Paragraph("INR 21,000", td_r)],
        [Paragraph("Stickers & miscellaneous (earlier)", td_style), Paragraph("Packaging / Ops", td_style), Paragraph("INR 10,500", td_r)],
        [Paragraph("AI software & subscriptions", td_style), Paragraph("Tech / Software", td_style), Paragraph("INR 25,000", td_r)],
        [Paragraph("Delivery, Porter & logistics", td_style), Paragraph("Logistics", td_style), Paragraph("INR 4,000", td_r)],
        [Paragraph("Shopify & other subscriptions", td_style), Paragraph("E-commerce Stack", td_style), Paragraph("INR 9,000", td_r)],
        [Paragraph("CA professional fees", td_style), Paragraph("Professional Fees", td_style), Paragraph("INR 4,500", td_r)],
        [Paragraph("Laptop & hard drive", td_style), Paragraph("Hardware / Assets", td_style), Paragraph("INR 8,000", td_r)],
        [Paragraph("Myntra account management", td_style), Paragraph("Agency / Marketing", td_style), Paragraph("INR 24,000", td_r)],
        [Paragraph("Myntra ads & performance marketing", td_style), Paragraph("Marketplace Ads", td_style), Paragraph("INR 30,000", td_r)],
        [Paragraph("Brand photoshoot & campaign production", td_style), Paragraph("Creative / Media", td_style), Paragraph("INR 55,000", td_r)],
        # Newly Added Launch Allocations
        [Paragraph("Branding packages (inner & outer packing, thank-you cards, tags)", td_bold), Paragraph("Branding & Packaging (New)", td_bold), Paragraph("INR 46,575", td_r_bold)],
        [Paragraph("Collection production deployment", td_bold), Paragraph("Manufacturing (New)", td_bold), Paragraph("INR 240,322", td_r_bold)],
        [Paragraph("Marketing & advertising budget", td_bold), Paragraph("Paid Ads / Growth (New)", td_bold), Paragraph("INR 100,000", td_r_bold)],
        [Paragraph("Contingency & working capital backup reserve", td_bold), Paragraph("Capital Reserve (New)", td_bold), Paragraph("INR 200,000", td_r_bold)],
        # Total Row
        [Paragraph("<b>TOTAL BUSINESS EXPENDITURE & COMMITTED CAPITAL</b>", td_bold), Paragraph("<b>17 Categories</b>", td_bold), Paragraph("<b>INR 984,372</b>", td_r_bold)]
    ]

    t_exp = Table(exp_data, colWidths=[275, 130, 110])
    t_style = [
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#111827")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
        ('TOPPADDING', (0,0), (-1,-1), 2.2),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.2),
        ('GRID', (0,0), (-1,-2), 0.5, colors.HexColor("#E5E7EB")),
        ('BACKGROUND', (0,-1), (-1,-1), colors.HexColor("#F3F4F6")),
        ('LINEABOVE', (0,-1), (-1,-1), 1.2, colors.HexColor("#111827")),
    ]
    for r in range(1, len(exp_data) - 1):
        if r % 2 == 0:
            t_style.append(('BACKGROUND', (0, r), (-1, r), colors.HexColor("#F9FAFB")))
    # Highlight new rows lightly (rows 14 to 17)
    for r in range(14, 18):
        t_style.append(('BACKGROUND', (0, r), (-1, r), colors.HexColor("#EFF6FF")))

    t_exp.setStyle(TableStyle(t_style))
    story.append(t_exp)
    story.append(Spacer(1, 6))

    # SECTION 2: SUMMARY TABLE (Pure Business, No Personal Expenses)
    story.append(Paragraph("Income and Capital Deployment Summary", section_heading))
    story.append(Spacer(1, 5))

    sum_data = [
        [Paragraph("<b>Account Item</b>", th_style), Paragraph("<b>Amount</b>", th_r_style)],
        [Paragraph("<b>Total Business Expenditure & Committed Capital</b>", td_bold), Paragraph("<b>INR 984,372</b>", td_r_bold)],
        [Paragraph("Less: Marketplace Revenue (Myntra Sales)", td_style), Paragraph("INR 7,285", td_r)],
        [Paragraph("<b>NET CAPITAL OUTFLOW (EXPENDITURE LESS SALES)</b>", td_bold), Paragraph("<b>INR 977,087</b>", td_r_bold)]
    ]

    t_sum = Table(sum_data, colWidths=[385, 130])
    s_style = [
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#111827")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E5E7EB")),
        ('BACKGROUND', (0, 1), (-1, 1), colors.HexColor("#F3F4F6")),
        ('BACKGROUND', (0, 3), (-1, 3), colors.HexColor("#FEE2E2")),
        ('LINEABOVE', (0, 1), (-1, 1), 1, colors.HexColor("#111827")),
        ('LINEABOVE', (0, 3), (-1, 3), 1.2, colors.HexColor("#DC2626")),
    ]
    t_sum.setStyle(TableStyle(s_style))
    story.append(t_sum)
    story.append(Spacer(1, 8))

    # SECTION 3: NOTES & CLARIFICATIONS
    story.append(Paragraph("Notes & Clarifications", section_heading))
    story.append(Spacer(1, 4))
    notes_body = [
        Paragraph("• <b>Scope of Statement:</b> This statement strictly reflects past operational outlays combined with newly committed launch allocations (Branding ₹46.5k, Production ₹2.40L, Ads ₹1.00L, and Backup ₹2.00L). All non-business personal expenses are fully excluded.<br/>"
                  "• <b>Backup Reserve:</b> The INR 200,000 backup allocation functions as an unallocated liquid contingency reserve for reorders and working capital runway.<br/>"
                  "• <b>Revenue Reconciliation:</b> Sales represent reported marketplace revenue (INR 7,285); upcoming D2C launch revenues will offset net outflow upon deployment.", meta_style)
    ]
    t_note = Table([[notes_body]], colWidths=[515])
    t_note.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F9FAFB")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E5E7EB")),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_note)

    doc.build(story, canvasmaker=NumberedCanvas)
    print("Statement build successful:", OUTPUT_PDF)

if __name__ == "__main__":
    build_statement()
