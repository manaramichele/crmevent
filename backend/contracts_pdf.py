"""PDF dei documenti contrattuali (A4 verticale, ReportLab). La filigrana BOZZA è disegnata dal server su ogni pagina."""
import io
import re
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, KeepTogether

TIFFANY, INK, MUTED = "#0ABAB5", "#0F172A", "#64748B"
_ART = re.compile(r"^Articolo \d+")
_KV = re.compile(r"^([A-ZÀ-Ú][^:]{2,45}): (.+)$")
_LET = re.compile(r"^[a-z]\) ")


def parse(text: str) -> list:
    """Testo -> blocchi {t, text}. t: h1 | h2 | art | sec | li | let | kv | p."""
    out = []
    for raw in (text or "").splitlines():
        ln = raw.strip()
        if not ln:
            continue
        if ln.startswith("# "):
            out.append({"t": "h1", "text": ln[2:]})
        elif ln.startswith("## "):
            out.append({"t": "h2", "text": ln[3:]})
        elif _ART.match(ln):
            out.append({"t": "art", "text": ln})
        elif len(ln) > 6 and ln == ln.upper() and any(c.isalpha() for c in ln):
            out.append({"t": "sec", "text": ln})
        elif ln.startswith("- "):
            out.append({"t": "li", "text": ln[2:]})
        elif _LET.match(ln):
            out.append({"t": "let", "text": ln})
        elif _KV.match(ln) and len(ln) < 200:
            m = _KV.match(ln)
            out.append({"t": "kv", "text": ln, "k": m.group(1), "v": m.group(2)})
        else:
            out.append({"t": "p", "text": ln})
    return out


class _Canvas(canvas.Canvas):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._pages = []

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        n = len(self._pages)
        for st in self._pages:
            self.__dict__.update(st)
            self.setFont("Helvetica", 8)
            self.setFillColor(colors.HexColor(MUTED))
            self.drawRightString(A4[0] - 20 * mm, 12 * mm, f"Pagina {self._pageNumber} di {n}")
            super().showPage()
        super().save()


def render(text: str, *, header: str, logo_path: str = None, draft: bool = True) -> bytes:
    base = ParagraphStyle("b", fontName="Helvetica", fontSize=10, leading=14.5, textColor=colors.HexColor(INK), spaceAfter=5, alignment=4)
    st = {
        "p": base,
        "h1": ParagraphStyle("h1", parent=base, fontName="Helvetica-Bold", fontSize=17, leading=22, alignment=1, spaceBefore=4, spaceAfter=4),
        "h2": ParagraphStyle("h2", parent=base, fontSize=10.5, alignment=1, textColor=colors.HexColor(MUTED), spaceAfter=12),
        "art": ParagraphStyle("art", parent=base, fontName="Helvetica-Bold", fontSize=11.5, leading=15, spaceBefore=13, spaceAfter=6, alignment=0,
                              borderPadding=(0, 0, 3, 0), textColor=colors.HexColor(INK)),
        "sec": ParagraphStyle("sec", parent=base, fontName="Helvetica-Bold", fontSize=12, leading=16, alignment=1, spaceBefore=6, spaceAfter=10, textColor=colors.HexColor("#078A86")),
        "li": ParagraphStyle("li", parent=base, leftIndent=14, bulletIndent=3, spaceAfter=3, alignment=0),
        "let": ParagraphStyle("let", parent=base, leftIndent=14, firstLineIndent=-14, spaceAfter=3),
        "kv": ParagraphStyle("kv", parent=base, spaceAfter=2, alignment=0),
    }
    story, blocks = [], parse(text)
    i = 0
    while i < len(blocks):
        b = blocks[i]
        t, tx = b["t"], escape(b["text"])
        if t == "sec":
            story.append(PageBreak())
            story.append(Paragraph(tx, st["sec"]))
        elif t == "art":
            nxt = blocks[i + 1] if i + 1 < len(blocks) else None
            grp = [Paragraph(tx, st["art"])]
            if nxt and nxt["t"] not in ("art", "sec"):
                grp.append(_para(nxt, st))
                i += 1
            story.append(KeepTogether(grp))
        else:
            story.append(_para(b, st))
            if t == "h2":
                story.append(Spacer(1, 2 * mm))
        i += 1

    def on_page(c, d):
        w, h = A4
        if draft:
            c.saveState()
            c.setFillColor(colors.HexColor("#94A3B8"))
            c.setFillAlpha(0.22)
            c.setFont("Helvetica-Bold", 120)
            c.translate(w / 2, h / 2)
            c.rotate(45)
            c.drawCentredString(0, -40, "BOZZA")
            c.restoreState()
        c.saveState()
        if logo_path:
            try:
                c.drawImage(logo_path, 20 * mm, h - 19 * mm, width=34 * mm, height=9 * mm, preserveAspectRatio=True, anchor="w", mask="auto")
            except Exception:
                pass
        c.setFont("Helvetica", 8)
        c.setFillColor(colors.HexColor(MUTED))
        c.drawRightString(w - 20 * mm, h - 14 * mm, header)
        c.setStrokeColor(colors.HexColor(TIFFANY))
        c.setLineWidth(1.2)
        c.line(20 * mm, h - 21 * mm, w - 20 * mm, h - 21 * mm)
        c.setLineWidth(0.4)
        c.setStrokeColor(colors.HexColor("#CBD5E1"))
        c.line(20 * mm, 16 * mm, w - 20 * mm, 16 * mm)
        c.drawString(20 * mm, 12 * mm, "www.crmevent.it")
        c.restoreState()

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=27 * mm, bottomMargin=22 * mm,
                            title=header, author="CRMEvent.it")
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page, canvasmaker=_Canvas)
    return buf.getvalue()


def _para(b, st):
    t = b["t"]
    if t == "kv":
        return Paragraph(f"<b>{escape(b['k'])}:</b> {escape(b['v'])}", st["kv"])
    if t == "li":
        return Paragraph(escape(b["text"]), st["li"], bulletText="•")
    return Paragraph(escape(b["text"]), st.get(t, st["p"]))
