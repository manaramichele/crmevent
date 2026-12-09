"""Briefing generale dell'evento: un solo documento per evento, uguale per tutti, senza dati individuali.
I contenuti sono letti dalle sezioni di CRMEvent (evento, team, percorsi, ospitalità, pasti); in `briefing_settings`
ci sono solo le scelte e i testi propri del Briefing."""
import io
import re
import unicodedata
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

SECTIONS = ["info", "programma", "organigramma", "percorsi", "ospitalita", "colazione", "pranzo", "cena", "operative", "contatti", "area_personale"]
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


class VisibilityIn(BaseModel):
    published: Optional[bool] = None
    audience: Optional[dict] = None  # {staff, volontari, team_ids, person_ids}


def _norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in s if not unicodedata.combining(c))).strip()


def _addr_key(a) -> tuple:
    n = re.sub(r"\b\d{5}\b", " ", _norm(a))
    m = re.search(r"\d+", n)
    return (n[:m.start()].strip(), m.group()) if m else (n.strip(), "")


def _same_place(a: dict, b: dict) -> bool:
    """Stessa struttura: stesso identificativo, oppure stesso nome e indirizzo compatibile (via e primo civico; CAP e formato ignorati)."""
    if a.get("sid") and a.get("sid") == b.get("sid"):
        return True
    if _norm(a["nome"]) != _norm(b["nome"]):
        return False
    if not a.get("indirizzo") or not b.get("indirizzo"):
        return True
    (sa, na), (sb, nb) = _addr_key(a["indirizzo"]), _addr_key(b["indirizzo"])
    return sa == sb and (na == nb or not na or not nb)


def _merge_place(lst: list, p: dict) -> dict:
    for e in lst:
        if _same_place(e, p):
            for k in ("indirizzo", "telefono", "gmaps", "note", "sid"):
                if len(str(p.get(k) or "")) > len(str(e.get(k) or "")) and (k == "indirizzo" or not e.get(k)):
                    e[k] = p[k]
            return e
    lst.append(p)
    return p


class SettingsIn(BaseModel):
    sections: Optional[dict] = None
    info_extra: Optional[str] = None
    programma_extra: Optional[str] = None
    ospitalita_note: Optional[str] = None
    colazione_note: Optional[str] = None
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

        def place(rec, note=True):
            s = smap.get(rec.get("struttura_id")) or {}
            nome = s.get("nome") or rec.get("struttura_nome") or rec.get("luogo")
            ind = _addr(s.get("indirizzo") or rec.get("indirizzo"), " ".join(x for x in (s.get("cap"), s.get("citta")) if x), s.get("provincia"))
            return {"sid": s.get("id"), "nome": nome, "indirizzo": ind, "telefono": s.get("telefono"), "gmaps": s.get("google_maps_url"), "note": s.get("note") if note else None} if nome else None

        def fin(e):
            x = {"nome": e["nome"], "indirizzo": e["indirizzo"], "telefono": e.get("telefono"), "maps_url": _gmaps(e.get("gmaps"), e["nome"], e["indirizzo"]), "note": e.get("note")}
            return {**x, "giorni": _day_ranges(list(e["_d"])), "orari": ", ".join(sorted(e["_o"]))} if "_d" in e else x
        if on["ospitalita"]:
            seen = []
            for l in await db.lodgings.find(f, {"_id": 0, "struttura_id": 1, "struttura_nome": 1, "indirizzo": 1}).to_list(5000):
                p = place(l)
                if p:
                    _merge_place(seen, p)
            out["ospitalita"] = {"strutture": [fin(x) for x in sorted(seen, key=lambda x: x["nome"].lower())], "note": st.get("ospitalita_note")}
        TIPI = ("colazione", "pranzo", "cena")
        meals = await db.meals.find({**f, "tipo_pasto": {"$in": list(TIPI)}}, {"_id": 0}).to_list(20000) if any(on[t] for t in TIPI) else []
        for tipo in TIPI:
            if not on[tipo]:
                continue
            places = []
            for m in (x for x in meals if x.get("tipo_pasto") == tipo):
                p = place(m, note=False)  # le note di pasti/strutture possono essere personali
                if not p:
                    continue
                e = _merge_place(places, {**p, "_d": set(), "_o": set()})
                e["_d"].update(_days(m.get("data_inizio") or m.get("data"), m.get("data_fine")))
                if m.get("orario"):
                    e["_o"].add(m["orario"])
            lst = sorted(places, key=lambda x: (min(x["_d"]) if x["_d"] else "9", x["nome"].lower()))
            out[tipo] = {"luoghi": [fin(x) for x in lst], "note": st.get(f"{tipo}_note")}
        if on["operative"]:
            out["operative"] = [{"titolo": x.get("titolo"), "testo": x.get("testo")} for x in st["operative"] if x.get("on", True) and (x.get("titolo") or x.get("testo"))]
        if on["contatti"]:
            base = [{"titolo": "Segreteria organizzativa" if not ev.get("responsabile") else ev["responsabile"], "testo": _addr(ev.get("email"), ev.get("sito_web")), "telefono": ev.get("telefono")}] \
                if ev.get("telefono") or ev.get("email") else []
            out["contatti"] = base + [{k: x.get(k) for k in ("titolo", "testo", "telefono")} for x in st["contatti"] if x.get("on", True) and (x.get("titolo") or x.get("telefono"))]
        out["area_personale"] = on["area_personale"]
        return out

    async def _people(org_id: str, eid: str) -> list:
        import incarichi as INC
        links = await db.staff.find({"org_id": org_id, "evento_id": eid, "categoria": {"$in": ["staff", "volontario", "collaboratore"]}}, {"_id": 0}).to_list(20000)
        tn = {t["id"]: t.get("nome") for t in await db.teams.find({"org_id": org_id, "evento_id": eid}, {"_id": 0, "id": 1, "nome": 1}).to_list(1000)}
        pm = {p["id"]: p for p in await db.persons.find({"org_id": org_id, "id": {"$in": [l["persona_id"] for l in links]}}, {"_id": 0, "id": 1, "nome": 1, "cognome": 1}).to_list(20000)}
        out = {}
        for l in links:
            p = pm.get(l.get("persona_id"))
            if not p:
                continue
            e = out.setdefault(p["id"], {"id": p["id"], "nome": p.get("nome") or "", "cognome": p.get("cognome") or "", "categorie": [], "team_ids": [], "teams": [], "mansioni": []})
            e["categorie"].append("volontario" if l.get("categoria") == "volontario" else "staff")
            for i in INC.all_of(l):
                if i["team_id"] and i["team_id"] not in e["team_ids"]:
                    e["team_ids"].append(i["team_id"]); e["teams"].append(tn.get(i["team_id"]) or "")
                if i["ruolo"] and i["ruolo"] not in e["mansioni"]:
                    e["mansioni"].append(i["ruolo"])
        capi = [g["capogruppo_id"] for g in await db.volunteer_groups.find({"org_id": org_id, "evento_id": eid, "capogruppo_id": {"$nin": [None, ""]}}, {"_id": 0, "capogruppo_id": 1}).to_list(500) if g["capogruppo_id"] not in out]
        for p in await db.persons.find({"org_id": org_id, "id": {"$in": capi}}, {"_id": 0, "id": 1, "nome": 1, "cognome": 1}).to_list(500):
            out[p["id"]] = {"id": p["id"], "nome": p.get("nome") or "", "cognome": p.get("cognome") or "", "categorie": ["volontario"], "team_ids": [], "teams": [], "mansioni": ["Capogruppo"]}
        return sorted(out.values(), key=lambda p: (p["cognome"].lower(), p["nome"].lower()))

    def _authorized(st: dict, people: list) -> list:
        """Persone che possono consultare il Briefing: nessuna finché non è pubblicato; poi l'unione delle scelte (senza doppioni)."""
        a = st.get("audience") or {}
        if not st.get("published"):
            return []
        return [p for p in people if (a.get("staff") and "staff" in p["categorie"]) or (a.get("volontari") and "volontario" in p["categorie"])
                or set(p["team_ids"]) & set(a.get("team_ids") or []) or p["id"] in (a.get("person_ids") or [])]

    async def can_view(org_id: str, eid: str, pid: str) -> bool:
        st = await _settings(org_id, eid)
        return bool(st.get("published")) and any(p["id"] == pid for p in _authorized(st, await _people(org_id, eid)))

    async def _viewer(user: dict, eid: str) -> tuple:
        """(org_id, persona_id) di chi consulta. Accesso con link personale: stessa persona (email verificata) nell'anagrafica
        dell'organizzazione, assegnata all'evento e con accesso al link ancora attivo."""
        if user.get("role") != "event_user":
            _, oid, pid = await deps["presence"](user, eid)
            return oid, pid
        oid = user.get("org_id")
        if not oid or not user.get("email") or not await db.event_user_assignments.find_one({"user_id": user["user_id"], "org_id": oid, "event_id": eid, "status": "active"}, {"_id": 1}):
            raise HTTPException(status_code=404, detail="Non trovato")
        pids = [p["id"] for p in await db.persons.find({"org_id": oid, "email": {"$regex": f"^{re.escape(user['email'])}$", "$options": "i"}}, {"_id": 0, "id": 1}).to_list(20)]
        for pid in pids:
            if await can_view(oid, eid, pid):
                return oid, pid
        raise HTTPException(status_code=404, detail="Non trovato")

    async def _viewer_ok(user: dict, eid: str) -> tuple:
        oid, pid = await _viewer(user, eid)
        if not await can_view(oid, eid, pid):  # non pubblicato o persona non autorizzata: come se non esistesse
            raise HTTPException(status_code=404, detail="Non trovato")
        return oid, pid

    async def link_ok(user: dict, eid: str) -> bool:
        try:
            await _viewer_ok(user, eid)
            return True
        except HTTPException:
            return False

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
        st, cand = await _settings(user["org_id"], event_id), await _people(user["org_id"], event_id)
        auth = _authorized(st, cand)
        return {"visibility": {"published": bool(st.get("published")), "audience": st.get("audience") or {}, "authorized_ids": [p["id"] for p in auth], "count": len(auth)}, "candidates": cand,
                "data": data, "settings": st, "maps": maps, "teams": sorted(teams, key=lambda t: (t.get("nome") or "").lower()),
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

    @r.put("/events/{event_id}/general-briefing/visibility")
    async def put_visibility(event_id: str, body: VisibilityIn, user: dict = Depends(adm)):
        deps["assert_ev"](user, event_id)
        if user.get("org_role") not in ("superadmin", "admin_org", "user"):  # pubblicazione: solo Super Admin, Organizzatore e Amministratori abilitati
            raise HTTPException(status_code=403, detail="Solo gli amministratori possono pubblicare il Briefing")
        ev = await db.events.find_one(oq(user, id=event_id), {"_id": 0, "nome": 1})
        if not ev:
            raise HTTPException(status_code=404, detail="Evento non trovato")
        old, upd, acts = await _settings(user["org_id"], event_id), {}, []
        if body.audience is not None:
            a = body.audience
            upd["audience"] = {"staff": bool(a.get("staff")), "volontari": bool(a.get("volontari")), "team_ids": sorted({str(x) for x in a.get("team_ids") or []}), "person_ids": sorted({str(x) for x in a.get("person_ids") or []})}
            if upd["audience"] != (old.get("audience") or {}):
                acts.append("briefing_audience_changed")
        if body.published is not None and body.published != bool(old.get("published")):
            upd["published"] = body.published
            acts.append("briefing_published" if body.published else "briefing_suspended")
        if upd:
            await db.briefing_settings.update_one({"org_id": user["org_id"], "event_id": event_id}, {"$set": {**upd, "visibility_updated_at": datetime.now(timezone.utc).isoformat(), "visibility_updated_by": user.get("email")}}, upsert=True)
        st = await _settings(user["org_id"], event_id)
        n = len(_authorized(st, await _people(user["org_id"], event_id)))
        for act in acts:
            await deps["audit"](user, act, org_id=user["org_id"], meta={"event_id": event_id, "audience": st.get("audience"), "autorizzati": n}, detail=f"Briefing generale · {ev.get('nome')}")
        return {"ok": True, "published": bool(st.get("published")), "count": n}

    @r.get("/events/{event_id}/general-briefing/pdf")
    async def get_pdf(event_id: str, user: dict = Depends(adm)):
        deps["assert_ev"](user, event_id)
        return _pdf_resp(*await pdf(user["org_id"], event_id))

    # ---------------- Area personale: solo chi è assegnato all'evento ----------------
    @r.get("/me/events/{event_id}/general-briefing")
    async def my_general(event_id: str, user: dict = Depends(cur)):
        oid, _ = await _viewer_ok(user, event_id)
        return await general(oid, event_id)

    @r.get("/me/events/{event_id}/general-briefing/pdf")
    async def my_pdf(event_id: str, user: dict = Depends(cur)):
        oid, _ = await _viewer_ok(user, event_id)
        return _pdf_resp(*await pdf(oid, event_id))

    return {"router": r, "general": general, "can_view": can_view, "link_ok": link_ok}
