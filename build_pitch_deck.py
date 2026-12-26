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

# Helper to process and cache image fitting target bounding box
def fit_image(filename, target_w, target_h, crop_square=False):
    src = os.path.join(MEDIA_DIR, filename)
    if not os.path.exists(src):
        print(f"Warning: {filename} does not exist")
        return None
    cache_path = os.path.join(CACHE_DIR, f"cached_{target_w}_{target_h}_{crop_square}_{filename}")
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
            img.save(cache_path, "JPEG", quality=90)
        return cache_path
    except Exception as e:
        print(f"Error processing image {filename}: {e}")
        return src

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
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        # We are on 792 x 612 (landscape letter)
        w, h = 792, 612
        if self._pageNumber == 1:
            # Minimalist clean branding on cover
            return

        # Top subtle bar
        self.saveState()
        self.setStrokeColor(colors.HexColor("#262626"))
        self.setLineWidth(0.75)
        self.line(40, h - 35, w - 40, h - 35)

        # Header branding
        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(colors.HexColor("#737373"))
        self.drawString(40, h - 28, "GRPHX // INVESTOR STRATEGY DECK")
        self.drawRightString(w - 40, h - 28, "WINTER / TRANSITIONAL '27 // PAN-INDIA")

        # Bottom subtle bar
        self.setStrokeColor(colors.HexColor("#262626"))
        self.setLineWidth(0.75)
        self.line(40, 32, w - 40, 32)

        # Footer
        self.setFont("Helvetica", 8)
        self.drawString(40, 20, "CONFIDENTIAL // FOR INTERNAL & INVESTOR USE ONLY")
        self.drawRightString(w - 40, 20, f"PAGE {self._pageNumber} OF {page_count}")
        self.restoreState()

print("NumberedCanvas ready.")
