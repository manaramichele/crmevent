"""PDF del Briefing generale (A4 verticale, reportlab). Impaginazione a flusso: nessuna interruzione di pagina forzata."""
import io
from xml.sax.saxutils import escape

from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import CondPageBreak, Flowable, Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

INK, MUTED, LINE, SOFT = colors.HexColor("#111827"), colors.HexColor("#6b7280"), colors.HexColor("#d9dee5"), colors.HexColor("#f5f7f9")
DEFAULT_ACCENT = "#0d9488"
W, H = A4
MX, MT, MB = 16 * mm, 19 * mm, 17 * mm
CW = W - 2 * MX


def accent_from_logo(png: bytes) -> str:
    """Colore dominante (saturo e abbastanza scuro da restare leggibile) del logo; altrimenti verde acqua CRMEvent."""
    try:
        import colorsys
        from PIL import Image as PI
        im = PI.open(io.BytesIO(png)).convert("RGBA").resize((64, 64))
        score = {}
        for r, g, b, a in im.getdata():
            if a < 128:
                continue
            h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
            if s < 0.35 or l < 0.12 or l > 0.8:
                continue
            k = (r // 24, g // 24, b // 24)
            score[k] = score.get(k, 0) + s
        if not score:
            return DEFAULT_ACCENT
        r, g, b = [min(255, c * 24 + 12) for c in max(score, key=score.get)]
        h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        r, g, b = colorsys.hls_to_rgb(h, min(l, 0.38), s)
        return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))
    except Exception:
        return DEFAULT_ACCENT


def qr(url: str, size: float) -> Drawing:
    w = QrCodeWidget(url, barLevel="M", barBorder=2)
    b = w.getBounds()
    d = Drawing(size, size, transform=[size / (b[2] - b[0]), 0, 0, size / (b[3] - b[1]), 0, 0])
    d.add(w)
    return d


class Title(Flowable):
    def __init__(self, n: int, text: str, accent, width: float = CW):
        super().__init__()
        self.n, self.text, self.accent, self.width, self.height = n, text, accent, width, 11 * mm

    def wrap(self, aw, ah):
        return self.width, self.height

    def draw(self):
        c = self.canv
        c.setFillColor(self.accent)
        c.circle(3.2 * mm, 5.6 * mm, 3.2 * mm, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 9)
        c.drawCentredString(3.2 * mm, 4.5 * mm, str(self.n))
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 13)
        c.drawString(9 * mm, 4.1 * mm, self.text)
        c.setStrokeColor(LINE)
        c.setLineWidth(0.6)
        c.line(0, 0.8 * mm, self.width, 0.8 * mm)


class FitOr(Flowable):
    """Blocco compatto se entra nello spazio rimasto; altrimenti la versione a flusso (divisibile), per non lasciare vuota la fine pagina."""
    def __init__(self, main, alt, min_space=40 * mm):
        super().__init__()
        self.main, self.alt, self.min_space = main, alt, min_space

    def wrap(self, aw, ah):
        self.width, self.height = self.main.wrap(aw, ah)
        return self.width, self.height

    def draw(self):
        self.main.drawOn(self.canv, 0, 0)

    def split(self, aw, ah):
        return self.alt if ah >= self.min_space else []


def render(d: dict, logo_png, map_imgs: dict, app_url: str) -> bytes:
    ev = d["event"]
    accent_hex = accent_from_logo(logo_png) if logo_png else DEFAULT_ACCENT
    accent = colors.HexColor(accent_hex)
    P = lambda name, **kw: ParagraphStyle(name, fontName="Helvetica", fontSize=9.5, leading=13.5, textColor=INK, **kw)  # noqa: E731
    body, small = P("b", spaceAfter=3), ParagraphStyle("s", fontName="Helvetica", fontSize=8, leading=11, textColor=MUTED)
    bold = ParagraphStyle("bd", parent=body, fontName="Helvetica-Bold", fontSize=10, spaceAfter=1)
    cell = ParagraphStyle("c", parent=body, spaceAfter=0)
    head = ParagraphStyle("h", parent=cell, fontName="Helvetica-Bold", fontSize=8.5, textColor=accent)
    tx = lambda s: escape(str(s or "")).replace("\n", "<br/>")  # noqa: E731
    link = lambda url, label: f'<a href="{escape(url)}" color="{accent_hex}"><u>{escape(label)}</u></a>'  # noqa: E731
    tel = lambda t: f'<a href="tel:{escape(str(t).replace(" ", ""))}" color="#111827">{escape(str(t))}</a>'  # noqa: E731
    story, n = [], [0]

    def title(text, need=32 * mm, width=CW):
        n[0] += 1
        return [CondPageBreak(need), Spacer(1, 3 * mm), Title(n[0], text, accent, width), Spacer(1, 2.5 * mm)]

    # ---- Intestazione (prima pagina)
    lines = [Paragraph("BRIEFING GENERALE", ParagraphStyle("k", fontName="Helvetica-Bold", fontSize=8.5, leading=11, textColor=accent, spaceAfter=3)),
             Paragraph(tx(ev["nome"]), ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=INK, spaceAfter=2 if ev.get("edizione") else 4))]
    if ev.get("edizione"):
        lines.append(Paragraph(tx(ev["edizione"]), ParagraphStyle("ed", fontName="Helvetica-Bold", fontSize=11, leading=14, textColor=MUTED, spaceAfter=4)))
    meta = " &nbsp;·&nbsp; ".join(tx(x) for x in (ev.get("date"), ev.get("luogo")) if x)
    if meta:
        lines.append(Paragraph(meta, ParagraphStyle("m", parent=body, fontSize=10.5, leading=14)))
    lines.append(Paragraph(" &nbsp;·&nbsp; ".join(x for x in (f'Organizzazione: {tx(ev["organizzazione"])}' if ev.get("organizzazione") else "", f'Aggiornato il {d["updated_at"]}') if x), small))
    if logo_png:
        iw, ih = ImageReader(io.BytesIO(logo_png)).getSize()
        k = min(40 * mm / iw, 26 * mm / ih)
        hdr = Table([[Image(io.BytesIO(logo_png), iw * k, ih * k), lines]], colWidths=[iw * k + 6 * mm, CW - iw * k - 6 * mm])
    else:
        hdr = Table([[lines]], colWidths=[CW])
    hdr.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                             ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 4 * mm), ("LINEBELOW", (0, 0), (-1, -1), 1.6, accent)]))
    story += [hdr, Spacer(1, 1 * mm)]

    def grid(rows, widths, header=True):
        t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                               ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5)] + ([("BACKGROUND", (0, 0), (-1, 0), SOFT), ("LINEBELOW", (0, 0), (-1, 0), 0.8, accent)] if header else [])))
        return t

    def card(p):
        out = [Paragraph(tx(p["nome"]), bold)]
        if p.get("giorni") or p.get("orari"):
            out.append(Paragraph(" &nbsp;·&nbsp; ".join(x for x in (tx(p.get("giorni")), f'ore {tx(p["orari"])}' if p.get("orari") else "") if x), ParagraphStyle("g", parent=cell, fontName="Helvetica-Bold", textColor=accent)))
        if p.get("indirizzo"):
            out.append(Paragraph(tx(p["indirizzo"]), cell))
        bits = ([f"Tel. {tel(p['telefono'])}"] if p.get("telefono") else []) + ([link(p["maps_url"], "Apri in Google Maps")] if p.get("maps_url") else [])
        if bits:
            out.append(Paragraph(" &nbsp;·&nbsp; ".join(bits), cell))
        if p.get("note"):
            out.append(Paragraph(tx(p["note"]), small))
        return out

    def cards(places, width, cols):
        cw = width / cols
        rows = [[card(p) for p in places[i:i + cols]] + [""] * (cols - len(places[i:i + cols])) for i in range(0, len(places), cols)]
        t = Table(rows, colWidths=[cw] * cols)
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                               ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 6), ("LINEBELOW", (0, 0), (-1, -2), 0.4, LINE)]))
        return t

    # ---- 2. Informazioni generali
    info = d.get("info") or {}
    if info:
        story += title("Informazioni generali")
        if info.get("orari"):
            story.append(Paragraph(f'<b>Orari principali:</b> {tx(info["orari"])}', body))
        story += [Paragraph(tx(info[k]), body) for k in ("descrizione", "note", "extra") if info.get(k)]
    # ---- 3. Programma
    pr = d.get("programma") or {}
    if pr.get("giorni") or pr.get("extra"):
        story += title("Programma dell'evento")
        if pr.get("giorni"):
            story.append(grid([[Paragraph(f'<b>{g["data"]}</b>', cell), Paragraph(tx(g["testo"]), cell)] for g in pr["giorni"]], [26 * mm, CW - 26 * mm], header=False))
        if pr.get("extra"):
            story += [Spacer(1, 2 * mm), Paragraph(tx(pr["extra"]), body)]
    # ---- 4. Organigramma
    org = d.get("organigramma") or []
    if org:
        story += title("Organigramma")
        has_v, has_t = any(t["vice"] for t in org), any(t["telefono"] for t in org)
        cols = [("Team", lambda t: f'<b>{tx(t["team"])}</b>'), ("Team Leader", lambda t: tx(t["leader"]) or '<font color="#6b7280">da definire</font>')] \
            + ([("Vice responsabili", lambda t: tx(", ".join(t["vice"])))] if has_v else []) + ([("Tel. referente", lambda t: tel(t["telefono"]) if t["telefono"] else "")] if has_t else [])
        widths = {2: [0.5, 0.5], 3: [0.36, 0.32, 0.32], 4: [0.27, 0.24, 0.25, 0.24]}[len(cols)]
        story.append(grid([[Paragraph(c[0].upper(), head) for c in cols]] + [[Paragraph(c[1](t), cell) for c in cols] for t in org], [CW * x for x in widths]))
    # ---- 5. Percorsi e mappe
    maps = d.get("percorsi") or []
    if maps:
        story += title("Percorsi e mappe", need=62 * mm)
        for i, m in enumerate(maps):
            gm = m.get("google_maps_url") or (m.get("url_esterno") if "google." in (m.get("url_esterno") or "") else None)
            full = f"{app_url}/evento/{ev['id']}?percorso={m['id']}" if m.get("gpx_url") else None
            target = gm or full
            txt = [Paragraph(tx(m["nome"]) + (f' <font size="9" color="{accent_hex}">· {tx(m["distanza"])} km</font>' if m.get("distanza") not in (None, "") else ""), bold)]
            if m.get("descrizione"):
                txt.append(Paragraph(tx(m["descrizione"]), cell))
            if m.get("note"):
                txt.append(Paragraph(f'<b>Indicazioni operative:</b> {tx(m["note"])}', cell))
            ln = ([link(full, "Mappa completa")] if full else []) + ([link(gm, "Apri in Google Maps")] if gm else [])
            if ln:
                txt += [Spacer(1, 1.5 * mm), Paragraph(" &nbsp;·&nbsp; ".join(ln), cell)]
            img = map_imgs.get(m["id"])
            qcell = [qr(target, 24 * mm if img else 19 * mm), Paragraph("Inquadra per aprire<br/>la mappa", ParagraphStyle("q", parent=small, alignment=1, fontSize=7, leading=9))] if target else ""
            if img:
                iw = 74 * mm
                row, widths = [[Image(io.BytesIO(img), iw, iw * 520 / 900), txt, qcell]], [iw + 5 * mm, CW - iw - 5 * mm - 28 * mm, 28 * mm]
            else:
                row, widths = [[txt, qcell]], [CW - 28 * mm, 28 * mm]
            t = Table(row, colWidths=widths)
            t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 3),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("ALIGN", (-1, 0), (-1, 0), "CENTER")] + ([("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE)] if i < len(maps) - 1 else [])))
            story += [KeepTogether(t), Spacer(1, 1.5 * mm)]
    # ---- 6. Ospitalità
    osp = d.get("ospitalita") or {}
    if osp.get("strutture") or osp.get("note"):
        story += title("Ospitalità")
        if osp.get("strutture"):
            story.append(cards(osp["strutture"], CW, 2 if len(osp["strutture"]) > 1 else 1))
        if osp.get("note"):
            story.append(Paragraph(tx(osp["note"]), body))
    # ---- 7-8. Pranzo e Cena (affiancati quando brevi)
    meals = [(lbl, d.get(k) or {}) for k, lbl in (("colazione", "Colazione"), ("pranzo", "Pranzo"), ("cena", "Cena"))]
    meals = [(lbl, m) for lbl, m in meals if m.get("luoghi") or m.get("note")]

    def meal_block(lbl, m, width, cols):
        out = title(lbl, width=width)[1:]
        if m.get("luoghi"):
            out.append(cards(m["luoghi"], width, cols))
        if m.get("note"):
            out.append(Paragraph(tx(m["note"]), body))
        return out

    def stacked():
        out = []
        for lbl, m in meals:
            out += [CondPageBreak(36 * mm)] + meal_block(lbl, m, CW, 2 if len(m.get("luoghi") or []) > 1 else 1)
        return out
    if len(meals) in (2, 3) and all(len(m.get("luoghi") or []) <= 3 for _, m in meals):
        gap = 6 * mm
        cw_ = (CW - gap * (len(meals) - 1)) / len(meals)
        row, widths = [], []
        for i, (lbl, m) in enumerate(meals):
            row += ([""] if i else []) + [meal_block(lbl, m, cw_, 1)]
            widths += ([gap] if i else []) + [cw_]
        t = Table([row], colWidths=widths)
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
        n[0] -= len(meals)
        story.append(FitOr(t, stacked()))
    else:
        story += stacked()
    if meals or osp.get("strutture"):
        from briefing_general import MEAL_DISCLAIMER
        story.append(Paragraph(MEAL_DISCLAIMER, ParagraphStyle("dis", parent=small, fontName="Helvetica-Oblique", spaceBefore=3)))
    # ---- 9. Informazioni operative
    ops = d.get("operative") or []
    if ops:
        story += title("Informazioni operative")
        for o in ops:
            story.append(KeepTogether([Paragraph(tx(o.get("titolo")), bold)] if o.get("titolo") else []) if not o.get("testo") else
                         KeepTogether(([Paragraph(tx(o["titolo"]), bold)] if o.get("titolo") else []) + [Paragraph(tx(o["testo"]), body)]) if len(o["testo"]) < 900 else
                         Paragraph((f'<b>{tx(o["titolo"])}</b><br/>' if o.get("titolo") else "") + tx(o["testo"]), body))
            story.append(Spacer(1, 1.2 * mm))
    # ---- 10. Contatti utili
    cts = d.get("contatti") or []
    if cts:
        story += title("Contatti utili")
        story.append(grid([[Paragraph(f'<b>{tx(c.get("titolo"))}</b>', cell), Paragraph(tx(c.get("testo")), cell), Paragraph(tel(c["telefono"]) if c.get("telefono") else "", cell)] for c in cts],
                          [CW * 0.36, CW * 0.39, CW * 0.25], header=False))
    # ---- 11. Area personale
    if d.get("area_personale") and d.get("access_url"):
        n[0] += 1
        u = d["access_url"]
        box = Table([[[Paragraph("Area personale CRMEvent", ParagraphStyle("ap", parent=bold, fontSize=11.5, spaceAfter=3)), Paragraph(tx(d["access_text"]), body),
                       Paragraph(link(u, u.split("://", 1)[-1]), ParagraphStyle("al", parent=body, fontName="Helvetica-Bold", fontSize=10.5)), Paragraph(tx(d["home_text"]), small)], qr(u, 26 * mm)]],
                    colWidths=[CW - 34 * mm, 34 * mm])
        box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SOFT), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (1, 0), (1, 0), "CENTER"), ("LINEBEFORE", (0, 0), (0, 0), 2.5, accent),
                                 ("LEFTPADDING", (0, 0), (0, 0), 10), ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
        story += [Spacer(1, 5 * mm), KeepTogether(box)]

    name = ev["nome"] + (f" · {ev['edizione']}" if ev.get("edizione") else "")

    class Canvas(rl_canvas.Canvas):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._pages = []

        def showPage(self):
            self._pages.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._pages)
            for i, st in enumerate(self._pages, 1):
                self.__dict__.update(st)
                self.setStrokeColor(LINE)
                self.setLineWidth(0.5)
                self.setFillColor(MUTED)
                if i > 1:
                    self.setFont("Helvetica-Bold", 8)
                    self.drawString(MX, H - 11 * mm, name[:80])
                    self.setFont("Helvetica", 8)
                    self.drawRightString(W - MX, H - 11 * mm, "Briefing generale")
                    self.line(MX, H - 13 * mm, W - MX, H - 13 * mm)
                self.line(MX, 11.5 * mm, W - MX, 11.5 * mm)
                self.setFont("Helvetica", 8)
                self.drawString(MX, 7.5 * mm, name[:70])
                self.drawCentredString(W / 2, 7.5 * mm, f"Pagina {i} di {total}")
                self.setFont("Helvetica", 6.5)
                self.drawRightString(W - MX, 7.5 * mm, "Powered by CRMEvent")
                super().showPage()
            super().save()

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=MX - 6, rightMargin=MX - 6, topMargin=MT, bottomMargin=MB, title=f"Briefing generale – {name}", author=ev.get("organizzazione") or "CRMEvent").build(story, canvasmaker=Canvas)
    return buf.getvalue()
