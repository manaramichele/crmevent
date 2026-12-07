"""Ospitalità: stampa PDF ed esportazione Excel, generate dalla stessa fonte delle camere (collezione `lodgings`)."""
import io
from datetime import timedelta
from xml.sax.saxutils import escape

from hospitality_rooms import decorate, room_key, nights, room_stats, _d

TIPO = {"singola": "Singola", "doppia": "Doppia", "tripla": "Tripla", "multipla": "Multipla"}


def it_date(s) -> str:
    d = _d(s)
    return d.strftime("%d/%m/%Y") if d else ""


def notti_label(n) -> str:
    return "" if n is None else ("1 notte" if n == 1 else f"{n} notti")


def _addr(l: dict) -> str:
    s = l.get("struttura") or {}
    return ", ".join(x for x in [s.get("indirizzo") or l.get("indirizzo"), s.get("citta")] if x)


def build_report(lodgings: list, persons: dict) -> dict:
    """Quattro riepiloghi: per occupante, per camera, per struttura, per singola notte."""
    rooms = decorate(lodgings, persons)
    addr = {}
    for l in lodgings:
        k = room_key(l)
        if k and _addr(l):
            addr.setdefault(k, _addr(l))
    full = lambda o: f"{o['cognome']} {o['nome']}".strip()  # noqa: E731
    occ, cam, per_notte, strutt = [], [], [], {}
    for r in rooms:
        tipo = TIPO.get(r["tipo_camera"], r["tipo_camera"] or "")
        camera = r["etichetta"]
        st = strutt.setdefault(r["struttura_nome"], {"indirizzo": addr.get(r["key"], ""), "notti": 0})
        st["indirizzo"] = st["indirizzo"] or addr.get(r["key"], "")
        note = []
        if r["notti_oltre_capienza"]:
            note.append("Capienza superata: " + ", ".join(it_date(d) for d in r["notti_oltre_capienza"]))
        if r["date_mancanti"]:
            note.append("Date da completare")
        if r["tipo_camera"] == "multipla" and not r["capienza"]:
            note.append("Posti letto da indicare")
        by_night = {}
        for o in r["occupanti"]:
            name = full(o) + (" (esterno)" if o.get("esterno") else "")
            altri = ", ".join(full(x) for x in r["occupanti"] if x is not o)
            row = [name, r["struttura_nome"], addr.get(r["key"], ""), camera, tipo, it_date(o["check_in"]), it_date(o["check_out"]),
                   notti_label(o["notti"]) or "Date da completare", altri]
            occ.append(row)
            cam.append([r["struttura_nome"], camera, tipo, r["capienza"] or "", name, row[5], row[6], row[7], " · ".join(note)])
            st["notti"] += o["notti"] or 0
            a = _d(o["check_in"])
            for i in range(o["notti"] or 0):
                by_night.setdefault((a + timedelta(days=i)).isoformat(), []).append(name)
        for d, names in by_night.items():
            over = bool(r["capienza"]) and len(names) > r["capienza"]
            per_notte.append([d, r["struttura_nome"], camera, tipo, len(names), r["capienza"] or "", ", ".join(names), "Capienza superata" if over else ""])
    for l in lodgings:
        if room_key(l):
            continue
        p = persons.get(l.get("persona_id")) or {}
        n = nights(l.get("check_in"), l.get("check_out"))
        nome = l.get("struttura_nome") or "Struttura da definire"
        occ.append([f"{p.get('cognome') or ''} {p.get('nome') or ''}".strip(), nome, _addr(l), "Da assegnare", TIPO.get(l.get("tipo_camera"), l.get("tipo_camera") or ""),
                    it_date(l.get("check_in")), it_date(l.get("check_out")), notti_label(n) or "Date da completare", ""])
        st = strutt.setdefault(nome, {"indirizzo": _addr(l), "notti": 0})
        st["notti"] += n or 0
    occ.sort(key=lambda x: x[0].lower())
    per_notte.sort(key=lambda x: (x[0], x[1].lower(), str(x[2]).zfill(8)))
    for x in per_notte:
        x[0] = it_date(x[0])
    stats = room_stats(rooms, lodgings, persons)
    S = {x["struttura"]: x for x in stats["per_struttura"]}
    cols = ("totali", "singole", "doppie", "triple", "altre")
    return {
        "Riepilogo": (["Camere totali", "Singole", "Doppie", "Triple", "Altre", "Totale occupanti", "Posti letto", "Pernottamenti senza camera"],
                      [[*(stats[c] for c in cols), stats["occupanti"], stats["posti_letto"], len(stats["senza_camera"])]]),
        "Occupanti": (["Occupante", "Struttura", "Indirizzo", "Camera", "Tipologia", "Arrivo", "Partenza", "Notti", "Altri occupanti"], occ),
        "Camere": (["Struttura", "Camera", "Tipologia", "Posti letto", "Occupante", "Arrivo", "Partenza", "Notti", "Segnalazioni"], cam),
        "Strutture": (["Struttura", "Indirizzo", "Camere", "Singole", "Doppie", "Triple", "Altre", "Occupanti", "Posti letto", "Senza camera", "Notti totali"],
                      [[k, v["indirizzo"], *(S[k][c] for c in cols), S[k]["occupanti"], S[k]["posti_letto"], S[k]["senza_camera"], v["notti"]] for k, v in sorted(strutt.items(), key=lambda x: x[0].lower())]),
        "Per giorno": (["Notte", "Camere occupate", "Singole", "Doppie", "Triple", "Altre", "Persone presenti", "Posti letto occupati", "Posti letto disponibili"],
                       [[it_date(d), g["camere"], g["singole"], g["doppie"], g["triple"], g["altre"], g["persone"], g["posti_occupati"], g["posti_disponibili"]] for d, g in stats["per_giorno"].items()]),
        "Per notte": (["Notte", "Struttura", "Camera", "Tipologia", "Presenti", "Posti letto", "Occupanti", "Segnalazioni"], per_notte),
    }


def to_xlsx(report: dict) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook()
    wb.remove(wb.active)
    for title, (head, rows) in report.items():
        ws = wb.create_sheet(title)
        ws.append(head)
        for c in ws[1]:
            c.font = Font(bold=True)
        for row in rows:
            ws.append(row)
        for i, h in enumerate(head):
            width = max([len(str(h))] + [len(str(r[i])) for r in rows]) + 2
            ws.column_dimensions[ws.cell(row=1, column=i + 1).column_letter].width = min(width, 50)
        ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def to_pdf(report: dict, event_name: str) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    cell = ParagraphStyle("c", fontName="Helvetica", fontSize=8, leading=10)
    headst = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=8, leading=10, textColor=colors.white)
    h1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=14, leading=18)
    h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=11, leading=14, spaceBefore=10, spaceAfter=4)
    titles = {"Riepilogo": "Riepilogo camere", "Per giorno": "Riepilogo per giorno", "Occupanti": "Riepilogo per occupante", "Camere": "Riepilogo per camera", "Strutture": "Riepilogo per struttura ricettiva", "Per notte": "Riepilogo per singola notte"}
    weights = {"Occupanti": [16, 13, 16, 7, 8, 8, 8, 9, 15], "Camere": [15, 7, 8, 7, 18, 9, 9, 10, 17], "Strutture": [20, 26, 6, 6, 6, 6, 6, 7, 6, 6, 6], "Riepilogo": [1] * 8, "Per giorno": [1] * 9, "Per notte": [9, 15, 7, 8, 7, 7, 32, 15]}
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm, title=f"Ospitalità - {event_name}")
    story = [Paragraph(escape(f"Ospitalità – {event_name}"), h1)]
    for key in ("Riepilogo", "Camere", "Occupanti", "Strutture", "Per giorno", "Per notte"):
        head, rows = report[key]
        story.append(Paragraph(titles[key], h2))
        if not rows:
            story.append(Paragraph("Nessun dato.", cell))
            continue
        data = [[Paragraph(escape(str(h)), headst) for h in head]] + [[Paragraph(escape(str(v)), cell) for v in r] for r in rows]
        w = weights[key]
        t = Table(data, colWidths=[doc.width * x / sum(w) for x in w], repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")), ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
                               ("VALIGN", (0, 0), (-1, -1), "TOP"), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")])]))
        story += [t, Spacer(1, 4 * mm)]
    doc.build(story)
    return buf.getvalue()
