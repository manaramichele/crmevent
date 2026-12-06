"""Briefing generale dell'evento: un solo documento per evento, uguale per tutti, senza dati individuali.
I contenuti sono letti dalle sezioni di CRMEvent (evento, team, percorsi, ospitalità, pasti); in `briefing_settings`
ci sono solo le scelte e i testi propri del Briefing."""
import io
import re
import math
import asyncio
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional
from urllib.parse import quote_plus
from xml.etree import ElementTree
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

SECTIONS = ["info", "programma", "organigramma", "percorsi", "ospitalita", "pranzo", "cena", "operative", "contatti", "area_personale"]
ACCESS_TEXT = ("Per consultare le informazioni relative al tuo incarico, ai turni, al Team di appartenenza, all'ospitalità e ai pasti assegnati, "
               "accedi alla tua area personale CRMEvent.")
HOME_TEXT = ("Aggiungi CRMEvent alla schermata Home: su iPhone apri il link con Safari, premi Condividi e scegli «Aggiungi alla schermata Home»; "
             "su Android apri il menu di Chrome e scegli «Installa app».")
MEAL_DISCLAIMER = "La presenza di un luogo nel Briefing non indica che tutti i destinatari abbiano diritto al relativo servizio: le assegnazioni personali sono nell'area personale."


class Item(BaseModel):
    titolo: Optional[str] = None
    testo: Optional[str] = None
    telefono: Optional[str] = None
    on: bool = True


class SettingsIn(BaseModel):
    sections: Optional[dict] = None
    info_extra: Optional[str] = None
    programma_extra: Optional[str] = None
    ospitalita_note: Optional[str] = None
    pranzo_note: Optional[str] = None
    cena_note: Optional[str] = None
    operative: Optional[List[Item]] = None
    contatti: Optional[List[Item]] = None


def it_date(s) -> str:
    try:
        return date.fromisoformat((s or "")[:10]).strftime("%d/%m/%Y")
    except ValueError:
        return ""


def _days(a, b) -> list:
    try:
        d0, d1 = date.fromisoformat((a or "")[:10]), date.fromisoformat((b or a or "")[:10])
    except ValueError:
        return []
    return [(d0 + timedelta(days=i)).isoformat() for i in range(min(max((d1 - d0).days, 0), 60) + 1)]


def _day_ranges(days: list) -> str:
    """['2026-12-18','2026-12-19','2026-12-21'] -> '18/12 – 19/12, 21/12'"""
    out, ds = [], sorted({date.fromisoformat(d) for d in days})
    i = 0
    while i < len(ds):
        j = i
        while j + 1 < len(ds) and (ds[j + 1] - ds[j]).days == 1:
            j += 1
        out.append(ds[i].strftime("%d/%m") if i == j else f"{ds[i].strftime('%d/%m')} – {ds[j].strftime('%d/%m')}")
        i = j + 1
    return ", ".join(out)


def _addr(*parts) -> str:
    return ", ".join(dict.fromkeys(p.strip() for p in parts if p and p.strip()))


def _gmaps(url, name, addr) -> Optional[str]:
    if url:
        return url
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(_addr(name, addr)) if addr else None


def filename(ev: dict) -> str:
    base = re.sub(r"[^A-Za-z0-9]+", "_", f"{ev.get('nome') or 'Evento'} {ev.get('edizione') or ''}".encode("ascii", "ignore").decode()).strip("_")
    return f"Briefing_{base}.pdf"


def parse_gpx(text: str) -> tuple:
    try:
        root = ElementTree.fromstring(text.encode() if isinstance(text, str) else text)
    except ElementTree.ParseError:
        return [], []
    pts = lambda tag: [(float(e.get("lat")), float(e.get("lon"))) for e in root.iter() if e.tag.rsplit("}", 1)[-1] == tag and e.get("lat") and e.get("lon")]  # noqa: E731
    return pts("trkpt") or pts("rtept"), pts("wpt")


_TILES: dict = {}


async def map_png(track: list, wpts: list, W: int = 900, H: int = 520) -> Optional[bytes]:
    """Anteprima statica: tile OpenStreetMap + tracciato. Senza tile (rete assente) resta il tracciato su fondo chiaro."""
    from PIL import Image, ImageDraw
    if not track and not wpts:
        return None

    def unit(p):
        lat = max(-85.0, min(85.0, p[0])) * math.pi / 180
        return ((p[1] + 180) / 360 * 256, (1 - math.log(math.tan(lat) + 1 / math.cos(lat)) / math.pi) / 2 * 256)
    al = [unit(p) for p in track + wpts]
    xs, ys = [p[0] for p in al], [p[1] for p in al]
    z, pad = 17, 60
    while z > 1 and ((max(xs) - min(xs)) * 2 ** z > W - 2 * pad or (max(ys) - min(ys)) * 2 ** z > H - 2 * pad):
        z -= 1
    k = 2 ** z
    ox, oy = (min(xs) + max(xs)) / 2 * k - W / 2, (min(ys) + max(ys)) / 2 * k - H / 2
    px = lambda p: (unit(p)[0] * k - ox, unit(p)[1] * k - oy)  # noqa: E731
    img = Image.new("RGB", (W, H), (236, 240, 243))
    need = [(tx, ty) for tx in range(int(ox // 256), int((ox + W) // 256) + 1) for ty in range(int(oy // 256), int((oy + H) // 256) + 1) if 0 <= ty < k]

    async def tile(c, tx, ty):
        key = (z, tx % k, ty)
        if key not in _TILES:
            try:
                r = await c.get(f"https://tile.openstreetmap.org/{z}/{tx % k}/{ty}.png")
                r.raise_for_status()
                if len(_TILES) > 400:
                    _TILES.clear()
                _TILES[key] = r.content
            except Exception:
                return
        img.paste(Image.open(io.BytesIO(_TILES[key])).convert("RGB"), (int(tx * 256 - ox), int(ty * 256 - oy)))
    async with httpx.AsyncClient(timeout=8, headers={"User-Agent": "CRMEvent-Briefing/1.0 (+https://crmevent.it)"}) as c:
        await asyncio.gather(*[tile(c, tx, ty) for tx, ty in need])
    d = ImageDraw.Draw(img)
    line = [px(p) for p in track]
    if len(line) > 1:
        d.line(line, fill=(255, 255, 255), width=11, joint="curve")
        d.line(line, fill=(13, 148, 136), width=6, joint="curve")
    for w in wpts:
        x, y = px(w)
        d.ellipse((x - 8, y - 8, x + 8, y + 8), fill=(245, 158, 11), outline=(255, 255, 255), width=3)
    for p, col in ((line[-1:] if len(line) > 1 else []), (220, 38, 38)), (line[:1], (22, 163, 74)):
        for x, y in p:
            d.ellipse((x - 13, y - 13, x + 13, y + 13), fill=col, outline=(255, 255, 255), width=4)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=82, optimize=True)
    return buf.getvalue()


def build(db, deps: dict):
    r = APIRouter(prefix="/api")
    adm, cur, oq = deps["require_admin"], deps["get_current_user"], deps["oq"]

    async def _settings(org_id: str, eid: str) -> dict:
        s = await db.briefing_settings.find_one({"org_id": org_id, "event_id": eid}, {"_id": 0}) or {}
        s["sections"] = {k: (s.get("sections") or {}).get(k, True) for k in SECTIONS}
        for k in ("operative", "contatti"):
            s[k] = s.get(k) or []
        return s

    async def general(org_id: str, eid: str) -> dict:
        ev = await db.events.find_one({"org_id": org_id, "id": eid}, {"_id": 0})
        if not ev:
            raise HTTPException(status_code=404, detail="Evento non trovato")
        st = await _settings(org_id, eid)
        on = st["sections"]
        org = await db.organizations.find_one({"id": org_id}, {"_id": 0, "nome": 1}) or {}
        f = {"org_id": org_id, "evento_id": eid}
        out = {"event": {"id": eid, "nome": ev.get("nome"), "edizione": ev.get("edizione"), "has_logo": bool(ev.get("logo_url")), "logo_url": ev.get("logo_url"),
                         "date": " – ".join(dict.fromkeys(x for x in (it_date(ev.get("data_inizio")), it_date(ev.get("data_fine"))) if x)),
                         "luogo": _addr(ev.get("localita"), ev.get("indirizzo"), ev.get("citta"), ev.get("provincia")),
                         "organizzazione": ev.get("organizzatore") or org.get("nome")},
               "updated_at": datetime.now(ZoneInfo("Europe/Rome")).strftime("%d/%m/%Y %H:%M"), "access_url": deps["access_url"],
               "access_text": ACCESS_TEXT, "home_text": HOME_TEXT, "filename": filename(ev)}
        if on["info"]:
            orari = " – ".join(x for x in (ev.get("ora_inizio"), ev.get("ora_fine")) if x)
            out["info"] = {k: v for k, v in {"descrizione": ev.get("descrizione"), "orari": orari, "note": ev.get("note"), "extra": st.get("info_extra")}.items() if v}
        if on["programma"]:
            gg = sorted((ev.get("giorni_descrizioni") or {}).items())
            out["programma"] = {"giorni": [{"data": it_date(d), "testo": t} for d, t in gg if t], "extra": st.get("programma_extra")}
        if on["organigramma"]:
            teams = await db.teams.find(f, {"_id": 0}).to_list(1000)
            ids = {x for t in teams for x in [t.get("responsabile_id"), *(t.get("vice_ids") or [])] if x}
            pm = {p["id"]: p for p in await db.persons.find({"org_id": org_id, "id": {"$in": list(ids)}}, {"_id": 0, "id": 1, "nome": 1, "cognome": 1, "cellulare": 1, "telefono": 1}).to_list(2000)}
            nm = lambda i: f"{pm[i].get('nome') or ''} {pm[i].get('cognome') or ''}".strip() if i in pm else None  # noqa: E731
            out["organigramma"] = sorted([{
                "id": t["id"], "team": t.get("nome"), "leader": nm(t.get("responsabile_id")), "vice": [n for n in map(nm, t.get("vice_ids") or []) if n],
                "telefono": ((pm.get(t.get("responsabile_id")) or {}).get("cellulare") or (pm.get(t.get("responsabile_id")) or {}).get("telefono")) if t.get("mostra_telefono") else None,
            } for t in teams], key=lambda x: (x["team"] or "").lower())
        if on["percorsi"]:
            maps = await db.event_maps.find({**f, "nel_briefing": {"$ne": False}, "visibilita": {"$ne": "team"}}, {"_id": 0}).to_list(200)
            out["percorsi"] = [{k: m.get(k) for k in ("id", "nome", "descrizione", "distanza", "note", "gpx_url", "google_maps_url", "url_esterno", "tipologia")} for m in maps]
        smap = {s["id"]: s for s in await db.structures.find({"org_id": org_id}, {"_id": 0}).to_list(2000)}

        def place(rec):
            s = smap.get(rec.get("struttura_id")) or {}
            nome = s.get("nome") or rec.get("struttura_nome") or rec.get("luogo")
            ind = _addr(s.get("indirizzo") or rec.get("indirizzo"), " ".join(x for x in (s.get("cap"), s.get("citta")) if x), s.get("provincia"))
            return {"nome": nome, "indirizzo": ind, "telefono": s.get("telefono"), "maps_url": _gmaps(s.get("google_maps_url"), nome, ind), "note": s.get("note")} if nome else None
        if on["ospitalita"]:
            seen = {}
            for l in await db.lodgings.find(f, {"_id": 0, "struttura_id": 1, "struttura_nome": 1, "indirizzo": 1}).to_list(5000):
                p = place(l)
                if p:
                    seen.setdefault((p["nome"].lower(), p["indirizzo"].lower()), p)
            out["ospitalita"] = {"strutture": sorted(seen.values(), key=lambda x: x["nome"].lower()), "note": st.get("ospitalita_note")}
        meals = await db.meals.find({**f, "tipo_pasto": {"$in": ["pranzo", "cena"]}}, {"_id": 0}).to_list(20000) if on["pranzo"] or on["cena"] else []
        for tipo in ("pranzo", "cena"):
            if not on[tipo]:
                continue
            places = {}
            for m in (x for x in meals if x.get("tipo_pasto") == tipo):
                p = place(m)
                if not p:
                    continue
                p.pop("note", None)  # le note dei pasti/strutture possono essere personali
                e = places.setdefault((p["nome"].lower(), p["indirizzo"].lower()), {**p, "_d": set(), "_o": set()})
                e["_d"].update(_days(m.get("data_inizio") or m.get("data"), m.get("data_fine")))
                if m.get("orario"):
                    e["_o"].add(m["orario"])
            lst = sorted(places.values(), key=lambda x: (min(x["_d"]) if x["_d"] else "9", x["nome"].lower()))
            out[tipo] = {"luoghi": [{**{k: v for k, v in x.items() if not k.startswith("_")}, "giorni": _day_ranges(list(x["_d"])), "orari": ", ".join(sorted(x["_o"]))} for x in lst],
                         "note": st.get(f"{tipo}_note")}
        if on["operative"]:
            out["operative"] = [{"titolo": x.get("titolo"), "testo": x.get("testo")} for x in st["operative"] if x.get("on", True) and (x.get("titolo") or x.get("testo"))]
        if on["contatti"]:
            base = [{"titolo": "Segreteria organizzativa" if not ev.get("responsabile") else ev["responsabile"], "testo": _addr(ev.get("email"), ev.get("sito_web")), "telefono": ev.get("telefono")}] \
                if ev.get("telefono") or ev.get("email") else []
            out["contatti"] = base + [{k: x.get(k) for k in ("titolo", "testo", "telefono")} for x in st["contatti"] if x.get("on", True) and (x.get("titolo") or x.get("telefono"))]
        out["area_personale"] = on["area_personale"]
        return out

    async def _gpx(url: str, org_id: str):
        fid = (url or "").split("?", 1)[0].rstrip("/").split("/")[-1]
        rec = await db.files.find_one({"$or": [{"id": fid}, {"public_token": fid}], "is_deleted": {"$ne": True}}, {"_id": 0})
        if not rec or rec.get("org_id") not in (None, org_id):
            return [], []
        try:
            data, _ = await deps["read_file"](rec)
            return parse_gpx(data)
        except Exception:
            return [], []

    async def pdf(org_id: str, eid: str) -> tuple:
        import briefing_pdf
        d = await general(org_id, eid)
        ev = await db.events.find_one({"org_id": org_id, "id": eid}, {"_id": 0})
        imgs = {}
        for m in d.get("percorsi") or []:
            if m.get("gpx_url"):
                imgs[m["id"]] = await map_png(*await _gpx(m["gpx_url"], org_id))
        return await asyncio.to_thread(briefing_pdf.render, d, await deps["logo_png"](ev), imgs, deps["app_url"]), d["filename"]

    def _pdf_resp(data: bytes, name: str) -> Response:
        return Response(data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})

    # ---------------- Gestione (back-end) ----------------
    @r.get("/events/{event_id}/general-briefing")
    async def get_general(event_id: str, user: dict = Depends(adm)):
        deps["assert_ev"](user, event_id)
        data = await general(user["org_id"], event_id)
        maps = await db.event_maps.find(oq(user, evento_id=event_id), {"_id": 0, "id": 1, "nome": 1, "nel_briefing": 1, "visibilita": 1}).to_list(200)
        teams = await db.teams.find(oq(user, evento_id=event_id), {"_id": 0, "id": 1, "nome": 1, "vice_ids": 1, "mostra_telefono": 1, "responsabile_id": 1}).to_list(1000)
        pids = await db.staff.distinct("persona_id", oq(user, evento_id=event_id))
        people = await db.persons.find(oq(user, id={"$in": pids}), {"_id": 0, "id": 1, "nome": 1, "cognome": 1}).to_list(5000)
        return {"data": data, "settings": await _settings(user["org_id"], event_id), "maps": maps, "teams": sorted(teams, key=lambda t: (t.get("nome") or "").lower()),
                "people": sorted(people, key=lambda p: ((p.get("cognome") or "").lower(), (p.get("nome") or "").lower()))}

    @r.put("/events/{event_id}/general-briefing/settings")
    async def put_settings(event_id: str, body: SettingsIn, user: dict = Depends(adm)):
        deps["assert_ev"](user, event_id)
        if not await db.events.find_one(oq(user, id=event_id), {"_id": 1}):
            raise HTTPException(status_code=404, detail="Evento non trovato")
        upd = body.model_dump(exclude_unset=True)
        if "sections" in upd:
            upd["sections"] = {k: bool(v) for k, v in (upd["sections"] or {}).items() if k in SECTIONS}
        await db.briefing_settings.update_one({"org_id": user["org_id"], "event_id": event_id},
                                              {"$set": {**upd, "updated_at": datetime.now(timezone.utc).isoformat(), "updated_by": user.get("email")}}, upsert=True)
        return {"ok": True}

    @r.get("/events/{event_id}/general-briefing/pdf")
    async def get_pdf(event_id: str, user: dict = Depends(adm)):
        deps["assert_ev"](user, event_id)
        return _pdf_resp(*await pdf(user["org_id"], event_id))

    # ---------------- Area personale: solo chi è assegnato all'evento ----------------
    @r.get("/me/events/{event_id}/general-briefing")
    async def my_general(event_id: str, user: dict = Depends(cur)):
        _, oid, _ = await deps["presence"](user, event_id)
        return await general(oid, event_id)

    @r.get("/me/events/{event_id}/general-briefing/pdf")
    async def my_pdf(event_id: str, user: dict = Depends(cur)):
        _, oid, _ = await deps["presence"](user, event_id)
        return _pdf_resp(*await pdf(oid, event_id))

    return {"router": r, "general": general}
