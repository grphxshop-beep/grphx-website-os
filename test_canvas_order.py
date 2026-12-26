from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfgen import canvas
import pypdf

pdf_path = "/Users/abhiknandy/Documents/GRPHX-Website/scratch/test_order.pdf"

def draw_bg(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(colors.HexColor("#FFFFFF"))
    canvas.rect(0, 0, 792, 612, fill=1, stroke=0)
    canvas.restoreState()

styles = getSampleStyleSheet()
doc = SimpleDocTemplate(pdf_path, pagesize=landscape(letter))
story = [Paragraph("HELLO WORLD TEST", styles['Normal']), PageBreak(), Paragraph("PAGE 2", styles['Normal'])]
doc.build(story, onFirstPage=draw_bg, onLaterPages=draw_bg)

reader = pypdf.PdfReader(pdf_path)
print("Page count:", len(reader.pages))
print("Extracted text:", reader.pages[0].extract_text())
