"""Esportazioni del Gantt: Excel delle attività, PDF del diagramma, riepiloghi PDF per area e per Collaboratore."""
import io
from datetime import date, timedelta
from xml.sax.saxutils import escape

PRIO = {"normale": "Normale", "importante": "Importante", "critica": "Critica"}
it = lambda d: "/".join(reversed(d[:10].split("-"))) if d else ""  # noqa: E731


def _rows(tasks, states):
    lab = {s["key"]: s["label"] for s in states}
    return [[t.get("fase") or "Senza fase", t["titolo"], t.get("assignee") or "", t.get("referente") or "", it(t.get("data_inizio")), it(t.get("scadenza")),
             lab.get(t["stato"], t["stato"]), PRIO.get(t.get("priorita"), ""), "Sì" if t["late"] else ""] for t in tasks]


HEAD = ["Fase", "Attività", "Collaboratore", "Referente", "Inizio", "Scadenza", "Stato", "Priorità", "In ritardo"]


def render(ev, tasks, phases, states, fmt, kind):
    order = {p["id"]: p.get("order", 0) for p in phases}
    tasks = sorted(tasks, key=lambda t: (order.get(t.get("categoria_id"), 999), t.get("data_inizio") or t.get("scadenza") or "9"))
    if fmt == "xlsx":
        from openpyxl import Workbook
        from openpyxl.styles import Font
        wb = Workbook(); ws = wb.active; ws.title = "Attività"
        ws.append(HEAD)
        for c in ws[1]:
            c.font = Font(bold=True)
        for row in _rows(tasks, states):
            ws.append(row)
        for i, w in enumerate((24, 44, 24, 24, 12, 12, 14, 12, 10)):
            ws.column_dimensions[chr(65 + i)].width = w
        buf = io.BytesIO(); wb.save(buf)
        return buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer
    ss = getSampleStyleSheet()
    cell = ParagraphStyle("c", parent=ss["Normal"], fontSize=7.5, leading=9)
    h2 = ParagraphStyle("h2", parent=ss["Heading3"], spaceBefore=8, spaceAfter=3)
    P = lambda x: Paragraph(escape(str(x or "")), cell)  # noqa: E731
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=10 * mm, rightMargin=10 * mm, topMargin=10 * mm, bottomMargin=10 * mm)
    W = landscape(A4)[0] - 20 * mm
    titles = {"gantt": "Cronoprogramma – diagramma Gantt", "aree": "Riepilogo per area organizzativa", "collaboratori": "Riepilogo per Collaboratore"}
    done = sum(1 for t in tasks if t["stato"] == "completata")
    story = [Paragraph(f"{escape(ev.get('nome') or '')} – {titles.get(kind, titles['gantt'])}", ss["Title"]),
             Paragraph(f"{len(tasks)} attività · {done} concluse ({round(done / len(tasks) * 100) if tasks else 0}%) · {sum(1 for t in tasks if t['late'])} in ritardo", ss["Normal"]), Spacer(1, 6)]
    base = [("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTSIZE", (0, 0), (-1, -1), 7.5), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
    if kind in ("aree", "collaboratori"):
        key = (lambda t: t.get("fase") or "Senza fase") if kind == "aree" else (lambda t: t.get("assignee") or "Non assegnate")
        groups = {}
        for t in tasks:
            groups.setdefault(key(t), []).append(t)
        for g, ts in (groups.items() if kind == "aree" else sorted(groups.items())):
            fin = sum(1 for t in ts if t["stato"] == "completata")
            story.append(Paragraph(f"{escape(g)} — {len(ts)} attività, {fin} concluse, {sum(1 for t in ts if t['late'])} in ritardo", h2))
            rows = [[P(c) for c in row[1:]] if kind == "aree" else [P(row[0]), P(row[1]), *[P(c) for c in row[3:]]] for row in _rows(ts, states)]
            head = HEAD[1:] if kind == "aree" else [HEAD[0], HEAD[1], *HEAD[3:]]
            tb = Table([head] + rows, colWidths=[W * x for x in ((.34, .16, .16, .08, .08, .08, .06, .04) if kind == "aree" else (.16, .34, .16, .08, .08, .08, .06, .04))], repeatRows=1)
            tb.setStyle(TableStyle(base))
            story.append(tb)
    else:
        ds = [date.fromisoformat(d[:10]) for t in tasks for d in (t.get("data_inizio"), t.get("scadenza")) if d]
        a, b = (min(ds), max(ds)) if ds else (date.today(), date.today())
        a -= timedelta(days=a.weekday())
        step = 7 if (b - a).days <= 7 * 30 else 30
        n = max(1, min(40, (b - a).days // step + 1))
        col = {s["key"]: colors.HexColor(s["color"]) for s in states}
        head = ["Attività", "Collaboratore", "Scadenza"] + [(a + timedelta(days=i * step)).strftime("%d/%m") for i in range(n)]
        rows, style, cur = [head], list(base) + [("FONTSIZE", (3, 0), (-1, 0), 5.5)], None
        for t in tasks:
            if t.get("fase") != cur:
                cur = t.get("fase")
                rows.append([P(cur or "Senza fase")] + [""] * (n + 2))
                style += [("SPAN", (0, len(rows) - 1), (-1, len(rows) - 1)), ("BACKGROUND", (0, len(rows) - 1), (-1, len(rows) - 1), colors.HexColor("#e2e8f0"))]
            rows.append([P(t["titolo"]), P(t.get("assignee")), it(t.get("scadenza"))] + [""] * n)
            s, e = t.get("data_inizio") or t.get("scadenza"), t.get("scadenza") or t.get("data_inizio")
            if s:
                i0, i1 = max(0, (date.fromisoformat(s[:10]) - a).days // step), min(n - 1, (date.fromisoformat(e[:10]) - a).days // step)
                style.append(("BACKGROUND", (3 + i0, len(rows) - 1), (3 + max(i0, i1), len(rows) - 1), colors.HexColor("#ef4444") if t["late"] else col.get(t["stato"], colors.grey)))
        tw = (W - 105 * mm) / n
        tb = Table(rows, colWidths=[60 * mm, 28 * mm, 17 * mm] + [tw] * n, repeatRows=1)
        tb.setStyle(TableStyle(style))
        story += [tb, Spacer(1, 6), Paragraph(" · ".join(f'<font color="{s["color"]}">■</font> {escape(s["label"])}' for s in states) + ' · <font color="#ef4444">■</font> In ritardo', ss["Normal"])]
    doc.build(story)
    return buf.getvalue(), "application/pdf", "pdf"
