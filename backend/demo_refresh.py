"""Organizzazione Demo ufficiale: eventi dimostrativi, loghi e riallineamento delle date rispetto a oggi. Solo org con «Demo ufficiale» + tipo Test. Idempotente."""
import io
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException
from PIL import Image, ImageDraw

import storage_utils

# evento -> (nome, edizione dall'anno, giorni da oggi, stato, tipologia, città, prov, colore, descrizione)
EVENTS = {
    "demo_evt_bcr": ("Bologna City Run", "2027-04-18", "attivo", "Running", "Bologna", "BO", "#0f766e", "Corsa cittadina dimostrativa nel centro di Bologna: maratona, mezza maratona, 10 km e camminata. Evento principale della Demo, in fase di preparazione avanzata."),
    "demo_evt_maratona": ("Riviera Half Marathon", 180, "pianificato", "Running", "Rimini", "RN", "#1d4ed8", "Mezza maratona dimostrativa sul lungomare della Riviera, in fase di organizzazione."),
    "demo_evt_tri": ("Lago Triathlon Challenge", 240, "pianificato", "Triathlon", "Bardolino", "VR", "#7c3aed", "Triathlon dimostrativo su distanza olimpica in riva al lago: preparazione iniziale."),
    "demo_evt_trail": ("Appennino Trail Experience", -60, "concluso", "Trail", "Lizzano in Belvedere", "BO", "#15803d", "Trail running dimostrativo tra i sentieri dell'Appennino. Evento concluso, con storico completo."),
    "demo_evt_xmas": ("Christmas Run", "2026-12-20", "pianificato", "Running", "Bologna", "BO", "#b91c1c", "Corsa natalizia non competitiva dimostrativa, con iscrizioni online tramite Event Race."),
}
# Collezioni con date legate all'evento (campo evento, campi data): le date si spostano insieme all'evento.
LINKED = {"pipeline_tasks": ("event_id", ("data_inizio", "scadenza")), "staff": ("evento_id", ("data_arrivo", "data_partenza")), "shifts": ("evento_id", ("data",)),
          "lodgings": ("evento_id", ("check_in", "check_out")), "meals": ("evento_id", ("data",)), "activities": ("evento_id", ("data", "scadenza")),
          "followups": ("evento_id", ("scadenza", "data")), "coverage_team_needs": ("evento_id", ("date",)), "deals": ("evento_id", ("scadenza", "data_chiusura"))}
EVENT_DATES = ("data_inizio", "data_fine", "data_inizio_allestimento", "data_fine_disallestimento")
EXTRA_AREAS = {"Direzione evento": ["Piano generale e budget dell'evento", "Autorizzazioni e permessi comunali", "Riunione di coordinamento finale"],
               "Ristori": ["Definizione dei punti ristoro", "Ordine di acqua e prodotti", "Consegna materiali ai ristori"],
               "Ospitalità": ["Convenzioni con le strutture ricettive", "Rooming list di staff e ospiti", "Conferma pasti e orari"],
               "Sicurezza": ["Piano sanitario e di sicurezza", "Accordi con assistenza medica", "Briefing con forze dell'ordine e volontari"]}


def _shift(v, days: int):
    if not isinstance(v, str) or len(v) < 10:
        return v
    try:
        return (date.fromisoformat(v[:10]) + timedelta(days=days)).isoformat() + v[10:]
    except ValueError:
        return v


def _sunday(d: date) -> date:
    return d + timedelta(days=(6 - d.weekday()) % 7)


def _logo(nome: str, colore: str, cover: bool = False) -> bytes:
    """Logo/copertina dimostrativi originali (forme geometriche e iniziali)."""
    w, h = (1600, 900) if cover else (512, 512)
    im = Image.new("RGB", (w, h), colore); d = ImageDraw.Draw(im)
    if cover:
        for i in range(8):
            d.polygon([(i * 260 - 200, h), (i * 260 + 60, h - 260 - (i % 3) * 90), (i * 260 + 320, h)], fill=tuple(max(0, c - 30 - i * 4) for c in im.getpixel((0, 0))))
        d.rectangle((0, h - 70, w, h), fill="#0b1220")
    else:
        d.ellipse((36, 36, w - 36, h - 36), outline="#ffffff", width=18)
        d.polygon([(150, 360), (256, 130), (362, 360)], fill="#ffffff")
        d.rectangle((150, 380, 362, 404), fill="#ffffff")
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


def build(db, public_url):
    async def org_or_403(org_id: str) -> dict:
        o = await db.organizations.find_one({"id": org_id}, {"_id": 0, "id": 1, "nome": 1, "type": 1, "is_demo_official": 1})
        if not o or not o.get("is_demo_official") or o.get("type") != "test":
            raise HTTPException(status_code=403, detail="Operazione consentita solo sull'organizzazione Demo ufficiale")
        return o

    async def _image(org_id: str, eid: str, kind: str, nome: str, colore: str) -> str:
        fid = f"demo_{kind}_{eid}"
        f = await db.files.find_one({"id": fid, "org_id": org_id}, {"_id": 0, "public_token": 1})
        if not f:
            res = storage_utils.save(f"uploads/{org_id}/{fid}.png", _logo(nome, colore, kind == "cover"), "image/png")
            f = {"id": fid, "org_id": org_id, "storage_path": res["path"], "storage_backend": res.get("backend"), "original_filename": f"{kind}-{eid}.png", "content_type": "image/png",
                 "size": res.get("size"), "is_deleted": False, "public_token": storage_utils.make_token(), "created_at": datetime.now(timezone.utc).isoformat()}
            await db.files.insert_one(dict(f))
        return public_url(f["public_token"])

    async def plan(org_id: str) -> list:
        """Anteprima: per ogni evento, nuova data e numero di record collegati che si spostano."""
        today, out = date.today(), []
        for eid, (nome, off, stato, *_r) in EVENTS.items():
            ev = await db.events.find_one({"org_id": org_id, "id": eid}, {"_id": 0, "nome": 1, "data_inizio": 1, "stato": 1})
            if not ev or not ev.get("data_inizio"):
                continue
            new = date.fromisoformat(off) if isinstance(off, str) else _sunday(today + timedelta(days=off))  # data fissa oppure relativa a oggi
            delta = (new - date.fromisoformat(ev["data_inizio"][:10])).days
            n = {c: await db[c].count_documents({"org_id": org_id, k: eid}) for c, (k, _f) in LINKED.items()}
            out.append({"event_id": eid, "da": ev["nome"], "a": f"{nome} {new.year}", "data_attuale": ev["data_inizio"], "data_nuova": new.isoformat(), "giorni": delta, "stato": stato, "collegati": {c: v for c, v in n.items() if v}})
        return out

    async def apply(org_id: str) -> dict:
        await org_or_403(org_id)
        now, today, moved = datetime.now(timezone.utc).isoformat(), date.today().isoformat(), 0
        for p in await plan(org_id):
            eid = p["event_id"]; nome, _off, stato, tip, citta, prov, col, descr = EVENTS[eid]; d = p["giorni"]; year = p["data_nuova"][:4]
            ev = await db.events.find_one({"org_id": org_id, "id": eid}, {"_id": 0})
            upd = {k: _shift(ev.get(k), d) for k in EVENT_DATES if ev.get(k)}
            upd.setdefault("data_inizio_allestimento", _shift(p["data_nuova"], -2)); upd.setdefault("data_fine_disallestimento", _shift(p["data_nuova"], 1))
            upd.update({"nome": f"{nome} {year}", "edizione": year, "stato": stato, "tipologia": tip, "citta": citta, "localita": citta, "provincia": prov, "descrizione": descr, "organizzatore": "Demo Sport ASD",
                        "email": "info@demosport.example.com", "telefono": "+39 051 000000", "logo_url": await _image(org_id, eid, "logo", nome, col), "cover_url": await _image(org_id, eid, "cover", nome, col), "updated_at": now})
            await db.events.update_one({"org_id": org_id, "id": eid}, {"$set": upd})
            if d:
                for c, (k, fields) in LINKED.items():
                    async for x in db[c].find({"org_id": org_id, k: eid}, {"_id": 1, **{f: 1 for f in fields}}):
                        s = {f: _shift(x[f], d) for f in fields if x.get(f)}
                        if s:
                            await db[c].update_one({"_id": x["_id"]}, {"$set": s}); moved += 1
            if eid == "demo_evt_bcr":  # evento principale: 12 aree operative
                base = await db.pipeline_categories.count_documents({"org_id": org_id, "event_id": eid, "id": {"$regex": "^demo_gp_"}, "name": {"$nin": list(EXTRA_AREAS)}})
                for i, (area, tasks) in enumerate(EXTRA_AREAS.items()):
                    cid = f"demo_gp_{eid}_x{i}"
                    await db.pipeline_categories.update_one({"org_id": org_id, "id": cid}, {"$set": {"event_id": eid, "name": area, "colore": ["#0ea5e9", "#f59e0b", "#ec4899", "#ef4444"][i], "order": 100 + base + i, "descrizione": "Area dimostrativa", "updated_at": now}, "$setOnInsert": {"created_at": now}}, upsert=True)
                    for j, t in enumerate(tasks):
                        end = _shift(p["data_nuova"], [-75, -30, -4][j])
                        await db.pipeline_tasks.update_one({"org_id": org_id, "id": f"demo_gt_{eid}_x{i}_{j}"}, {"$set": {"event_id": eid, "titolo": t, "descrizione": "Attività dimostrativa", "categoria_id": cid, "priorita": "importante" if j == 1 else "normale",
                            "data_inizio": _shift(end, -14), "scadenza": end, "dipendenze": [f"demo_gt_{eid}_x{i}_{j - 1}"] if j else [], "demo": True, "updated_at": now}, "$setOnInsert": {"created_at": now, "stato": "da_fare"}}, upsert=True)
            # stato delle attività dimostrative derivato dalle date: gli indicatori nascono dai dati, non da numeri inseriti a mano
            i = 0
            async for t in db.pipeline_tasks.find({"org_id": org_id, "event_id": eid, "demo": True}, {"_id": 1, "data_inizio": 1, "scadenza": 1}).sort("scadenza", 1):
                i += 1; a, b = (t.get("data_inizio") or "")[:10], (t.get("scadenza") or "")[:10]
                st = "completata" if stato == "concluso" else ("in_corso" if i % 14 == 0 else "completata") if b and b < today else ("in_corso" if i % 2 else "iniziato") if a and a <= today else "da_fare"
                await db.pipeline_tasks.update_one({"_id": t["_id"]}, {"$set": {"stato": st, "stato_at": now}})
        # evento di prova: non si elimina, esce dagli eventi attivi con un nome presentabile
        await db.events.update_many({"org_id": org_id, "nome": {"$regex": "TEST"}}, {"$set": {"nome": "Pisa Night Run (edizione annullata)", "stato": "annullato", "updated_at": now}})
        await db.race_events.update_many({"org_id": org_id, "event_id": "demo_evt_xmas"}, {"$set": {"updated_at": now}})
        return {"ok": True, "record_spostati": moved}

    return {"org_or_403": org_or_403, "plan": plan, "apply": apply}
