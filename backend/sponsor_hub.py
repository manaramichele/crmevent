"""Sponsor & Partner condivisi tra Event Web, Event Race e CRMEvent.
Anagrafica unica = collezione `companies`. Le associazioni (azienda ↔ organizzazione oppure azienda ↔ evento) stanno in `sponsor_links`
con categoria, ordine, periodo e visibilità per canale: niente viene pubblicato se non è autorizzato qui."""
import re
import uuid
from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

CATS = ["Title Sponsor", "Main Sponsor", "Top Sponsor", "Gold Sponsor", "Silver Sponsor", "Bronze Sponsor", "Official Sponsor", "Official Partner", "Technical Partner", "Official Supplier",
        "Media Partner", "Charity Partner", "Local Partner", "Partner istituzionale", "Coorganizzatore"]
WEB = [("home_org", "Homepage dell'organizzatore"), ("home_evento", "Homepage dell'evento"), ("hero", "Apertura del sito (posizione privilegiata)"), ("sezione", "Sezione Sponsor & Partner"),
       ("pagine", "Pagine interne"), ("footer", "Piè di pagina"), ("banner", "Banner promozionali"), ("locandine", "Locandine"), ("social", "Materiale per i social")]
RACE = [("iscrizioni", "Pagina delle iscrizioni"), ("carrello", "Carrello"), ("conferma", "Pagina di conferma"), ("email_conferma", "Email di conferma"), ("email_pettorale", "Email del pettorale"),
        ("email_comunicazioni", "Comunicazioni organizzative"), ("documenti", "Documenti dell'iscrizione"), ("area_partecipante", "Area partecipante")]
CHANNELS = {k for k, _ in WEB + RACE}
URL_RX = re.compile(r"^(https?://[^\s<>\"']+|/api/[^\s<>\"']+)$")
PUBLIC = ("nome", "nome_commerciale", "logo_url", "sito_web", "descrizione")
LEGACY_POS = {"home": ["home_evento", "sezione"], "iscrizioni": ["iscrizioni"], "footer": ["footer"], "conferma": ["conferma"], "email": ["email_conferma", "email_comunicazioni"]}


def _iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _cid(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or uuid.uuid4().hex[:8]


def default_cats() -> list:
    return [{"id": _cid(n), "nome": n, "ordine": i, "dimensione": 3 if i == 0 else 2 if i < 4 else 1, "attiva": True} for i, n in enumerate(CATS)]


class CompanyIn(BaseModel):
    nome: str = Field(min_length=1, max_length=160)
    nome_commerciale: Optional[str] = Field(None, max_length=160)
    logo_url: Optional[str] = Field(None, max_length=600)
    sito_web: Optional[str] = Field(None, max_length=300)
    descrizione: Optional[str] = Field(None, max_length=600)
    email: Optional[str] = Field(None, max_length=200)
    telefono: Optional[str] = Field(None, max_length=60)
    partita_iva: Optional[str] = Field(None, max_length=40)
    note: Optional[str] = Field(None, max_length=2000)


class LinkIn(BaseModel):
    company_id: Optional[str] = None
    scope: Optional[str] = Field(None, pattern="^(org|evento)$")
    event_id: Optional[str] = None
    categoria: Optional[str] = Field(None, max_length=40)
    ordine: Optional[int] = None
    descrizione: Optional[str] = Field(None, max_length=400)
    url: Optional[str] = Field(None, max_length=300)
    dal: Optional[str] = Field(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    al: Optional[str] = Field(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    pubblicato: Optional[bool] = None
    canali: Optional[list] = None
    verificato: Optional[bool] = None


class CatsIn(BaseModel):
    categorie: list = Field(max_length=40)


def build(db, ctx: dict):
    r = APIRouter()
    editor, audit = ctx["any_editor"], ctx["audit"]

    async def ensure_indexes():
        await db.sponsor_links.create_index([("org_id", 1), ("scope", 1), ("event_id", 1), ("company_id", 1)], unique=True)

    def _url(v) -> str:
        v = (v or "").strip()
        return v if URL_RX.match(v) else ""

    async def cats(org_id: str) -> list:
        o = await db.organizations.find_one({"id": org_id}, {"_id": 0, "sponsor_categorie": 1}) or {}
        return sorted(o.get("sponsor_categorie") or default_cats(), key=lambda c: c.get("ordine", 99))

    async def _event(org_id: str, event_id: str) -> dict:
        ev = await db.events.find_one({"org_id": org_id, "id": event_id}, {"_id": 0, "id": 1, "nome": 1})
        if not ev:
            raise HTTPException(status_code=404, detail="Evento non trovato")
        return ev

    def _company(c: dict, private: bool = False) -> dict:
        keys = PUBLIC + (("email", "telefono", "partita_iva", "note") if private else ())
        return {"id": c["id"], **{k: c.get(k) or "" for k in keys}}

    async def find_or_create_company(org_id: str, nome: str, extra: dict, by: str) -> dict:
        nome = nome.strip()
        c = await db.companies.find_one({"org_id": org_id, "nome": {"$regex": f"^{re.escape(nome)}$", "$options": "i"}}, {"_id": 0})
        if c:
            fill = {k: v for k, v in extra.items() if v and not c.get(k)}
            if fill:
                await db.companies.update_one({"id": c["id"]}, {"$set": {**fill, "updated_at": _iso()}})
            return {**c, **fill}
        c = {"id": uuid.uuid4().hex, "org_id": org_id, "nome": nome, "tipo": "azienda", "tipologie": ["sponsor"], "nazione": "Italia", **{k: v for k, v in extra.items() if v},
             "creato_da": by, "created_at": _iso(), "updated_at": _iso()}
        await db.companies.insert_one({**c})
        return c

    # ---------------- migrazione degli sponsor scritti dentro i siti evento (ripetibile, non distruttiva) ----------------
    async def migrate_event(x: dict) -> int:
        """Converte gli sponsor del vecchio editor del sito in aziende + associazioni. I dati originali restano nel sito come copia."""
        if x.get("sponsor_migrati"):
            return 0
        s = x.get("sito") or {}
        old = (s.get("bozza") or s.get("pubblicato") or {}).get("sponsor") or []
        live_ids = {p.get("id") for p in (s.get("pubblicato") or {}).get("sponsor") or [] if p.get("visibile")}
        known = {c["nome"].lower(): c["id"] for c in await cats(x["org_id"])}
        n = 0
        for i, p in enumerate(old):
            if not (p.get("nome") or "").strip():
                continue
            c = None
            if p.get("company_id"):
                c = await db.companies.find_one({"org_id": x["org_id"], "id": p["company_id"]}, {"_id": 0})
            c = c or await find_or_create_company(x["org_id"], p["nome"], {"logo_url": _url(p.get("logo_url")), "sito_web": _url(p.get("url"))}, "migrazione_sponsor")
            canali = sorted({k for q in p.get("posizioni") or [] for k in LEGACY_POS.get(q, [])} | ({"hero"} if p.get("hero") else set()))
            try:
                await db.sponsor_links.insert_one({"id": uuid.uuid4().hex, "org_id": x["org_id"], "company_id": c["id"], "scope": "evento", "event_id": x["event_id"],
                                                   "categoria": known.get((p.get("categoria") or "").lower()) or known.get((p.get("categoria") or "").lower().rstrip("i") ) or "official-partner", "ordine": i,
                                                   "descrizione": p.get("descrizione") or "", "url": _url(p.get("url")), "dal": p.get("dal") or "", "al": p.get("al") or "",
                                                   "pubblicato": bool(p.get("visibile")) and (not s.get("pubblicato") or p.get("id") in live_ids), "canali": canali, "verificato": True,
                                                   "migrato_da_sito": True, "created_at": _iso(), "updated_at": _iso()})
                n += 1
            except DuplicateKeyError:
                pass
        await db.race_events.update_one({"id": x["id"]}, {"$set": {"sponsor_migrati": _iso()}})
        return n

    async def _ensure(org_id: str, event_id: str) -> None:
        x = await db.race_events.find_one({"org_id": org_id, "event_id": event_id}, {"_id": 0})
        if x:
            await migrate_event(x)

    # ---------------- lettura pubblica: solo dati autorizzati, mai dati commerciali ----------------
    def _legacy(x: dict) -> list:
        s, t = x.get("sito") or {}, date.today().isoformat()
        c = s.get("pubblicato") or {}
        order = {k: i for i, k in enumerate(c.get("sponsor_categorie") or [])}
        out = [{"id": p.get("id"), "nome": p.get("nome"), "logo_url": p.get("logo_url") or "", "url": p.get("url") or "", "descrizione": p.get("descrizione") or "", "categoria": p.get("categoria") or "",
                "dimensione": 3 if order.get(p.get("categoria"), 9) == 0 else 2 if order.get(p.get("categoria"), 9) < 3 else 1,
                "canali": sorted({k for q in p.get("posizioni") or [] for k in LEGACY_POS.get(q, [])} | ({"hero"} if p.get("hero") else set())), "_o": order.get(p.get("categoria"), 99)}
               for p in c.get("sponsor") or [] if p.get("visibile") and (not p.get("dal") or p["dal"] <= t) and (not p.get("al") or t <= p["al"])]
        return [{k: v for k, v in p.items() if k != "_o"} for p in sorted(out, key=lambda p: p["_o"])]

    async def live(org_id: str, event_id: Optional[str] = None, x: Optional[dict] = None, canali: Optional[set] = None) -> list:
        """Sponsor pubblicabili oggi per l'organizzazione (event_id None) o per un evento, in ordine di categoria."""
        if x is not None and not x.get("sponsor_migrati"):
            await migrate_event(x)  # ripetibile e non distruttiva: da qui valgono solo le associazioni condivise
        if True:
            t = date.today().isoformat()
            cs = {c["id"]: c for c in await cats(org_id)}
            q = {"org_id": org_id, "scope": "evento" if event_id else "org", "event_id": event_id, "pubblicato": True}
            links = await db.sponsor_links.find(q, {"_id": 0}).to_list(500)
            comp = {c["id"]: c async for c in db.companies.find({"org_id": org_id, "id": {"$in": [k["company_id"] for k in links]}}, {"_id": 0})}
            out = []
            for k in sorted(links, key=lambda k: ((cs.get(k.get("categoria")) or {}).get("ordine", 99), k.get("ordine") or 0)):
                c, cat = comp.get(k["company_id"]), cs.get(k.get("categoria")) or {}
                if not c or cat.get("attiva") is False or (k.get("dal") and k["dal"] > t) or (k.get("al") and t > k["al"]):
                    continue
                out.append({"id": k["id"], "nome": c.get("nome_commerciale") or c["nome"], "logo_url": c.get("logo_url") or "", "url": k.get("url") or c.get("sito_web") or "",
                            "descrizione": k.get("descrizione") or "", "categoria": cat.get("nome") or "", "dimensione": cat.get("dimensione") or 1, "canali": k.get("canali") or []})
        return [p for p in out if canali is None or canali & set(p["canali"])]

    async def copy_event(org_id: str, src_event: str, dst_event: str) -> int:
        """Nuova edizione: copia solo le associazioni (mai le aziende), non pubblicate e da verificare."""
        await _ensure(org_id, src_event)
        n = 0
        async for k in db.sponsor_links.find({"org_id": org_id, "scope": "evento", "event_id": src_event}, {"_id": 0}):
            await db.sponsor_links.insert_one({**{a: b for a, b in k.items() if a != "migrato_da_sito"}, "id": uuid.uuid4().hex, "event_id": dst_event, "pubblicato": False, "verificato": False,
                                               "copiato_da": src_event, "created_at": _iso(), "updated_at": _iso()})
            n += 1
        return n

    # ---------------- gestione ----------------
    @r.get("/sponsor-hub/meta")
    async def meta(user: dict = Depends(editor)):
        return {"categorie": await cats(user["org_id"]), "canali_web": [{"id": k, "nome": l} for k, l in WEB], "canali_race": [{"id": k, "nome": l} for k, l in RACE]}

    @r.put("/sponsor-hub/categories")
    async def cats_put(body: CatsIn, user: dict = Depends(editor)):
        out, seen = [], set()
        for i, c in enumerate(body.categorie):
            nome = str((c or {}).get("nome") or "").strip()[:40]
            cid = str((c or {}).get("id") or "") or _cid(nome)
            if not nome or cid in seen:
                continue
            seen.add(cid)
            out.append({"id": cid[:40], "nome": nome, "ordine": i, "dimensione": min(3, max(1, int((c or {}).get("dimensione") or 1))), "attiva": (c or {}).get("attiva") is not False})
        used = set(await db.sponsor_links.distinct("categoria", {"org_id": user["org_id"]})) - seen
        if used:
            raise HTTPException(status_code=409, detail="Non puoi eliminare una categoria ancora assegnata a uno sponsor: disattivala oppure cambia prima la categoria degli sponsor")
        await db.organizations.update_one({"id": user["org_id"]}, {"$set": {"sponsor_categorie": out}})
        await audit(user, "sponsor_categories_updated", org_id=user["org_id"], detail=f"{len(out)} categorie")
        return {"categorie": out}

    @r.get("/sponsor-hub/companies")
    async def companies(q: str = "", user: dict = Depends(editor)):
        f = {"org_id": user["org_id"], **({"nome": {"$regex": re.escape(q.strip()), "$options": "i"}} if q.strip() else {})}
        return [_company(c, True) async for c in db.companies.find(f, {"_id": 0}).sort("nome", 1).limit(300)]

    @r.post("/sponsor-hub/companies")
    async def company_create(body: CompanyIn, user: dict = Depends(editor)):
        d = body.model_dump()
        c = await find_or_create_company(user["org_id"], d.pop("nome"), {**d, "logo_url": _url(d.get("logo_url")), "sito_web": _url(d.get("sito_web"))}, user.get("email"))
        return _company(c, True)

    @r.put("/sponsor-hub/companies/{cid}")
    async def company_update(cid: str, body: CompanyIn, user: dict = Depends(editor)):
        d = body.model_dump()
        d["logo_url"], d["sito_web"] = _url(d.get("logo_url")), _url(d.get("sito_web"))
        if await db.companies.find_one({"org_id": user["org_id"], "id": {"$ne": cid}, "nome": {"$regex": f"^{re.escape(d['nome'].strip())}$", "$options": "i"}}, {"_id": 1}):
            raise HTTPException(status_code=409, detail="Esiste già un'azienda con questo nome")
        res = await db.companies.update_one({"org_id": user["org_id"], "id": cid}, {"$set": {**{k: (v or "") for k, v in d.items()}, "nome": d["nome"].strip(), "updated_at": _iso()}})
        if not res.matched_count:
            raise HTTPException(status_code=404, detail="Azienda non trovata")
        return _company(await db.companies.find_one({"id": cid}, {"_id": 0}), True)

    async def _rows(org_id: str, scope: str, event_id: Optional[str]) -> list:
        links = await db.sponsor_links.find({"org_id": org_id, "scope": scope, "event_id": event_id}, {"_id": 0, "org_id": 0}).sort("ordine", 1).to_list(500)
        comp = {c["id"]: c async for c in db.companies.find({"org_id": org_id, "id": {"$in": [k["company_id"] for k in links]}}, {"_id": 0})}
        return [{**k, "azienda": _company(comp[k["company_id"]], True)} for k in links if k["company_id"] in comp]

    @r.get("/sponsor-hub/links")
    async def links_get(event_id: Optional[str] = None, user: dict = Depends(editor)):
        org = user["org_id"]
        if not event_id:
            return {"links": await _rows(org, "org", None), "suggeriti": [], "istituzionali": []}
        await _event(org, event_id)
        await _ensure(org, event_id)
        rows = await _rows(org, "evento", event_id)
        have = {k["company_id"] for k in rows}
        sug = []
        async for d in db.deals.find({"org_id": org, "evento_id": event_id, "tipo": {"$in": ["sponsor", "partner", "fornitore"]}, "stato": "confermato"}, {"_id": 0, "azienda_id": 1, "livello": 1}):
            c = await db.companies.find_one({"org_id": org, "id": d.get("azienda_id")}, {"_id": 0})
            if c and c["id"] not in have and c["id"] not in {s["azienda"]["id"] for s in sug}:
                sug.append({"azienda": _company(c), "livello": d.get("livello") or ""})
        ist = [{"azienda": k["azienda"], "categoria": k.get("categoria")} for k in await _rows(org, "org", None) if k["company_id"] not in have]
        return {"links": rows, "suggeriti": sug, "istituzionali": ist}

    def _clean(d: dict, valid: set) -> dict:
        out = {k: v for k, v in d.items() if v is not None and k in ("categoria", "ordine", "descrizione", "dal", "al", "pubblicato", "verificato")}
        if d.get("url") is not None:
            out["url"] = _url(d["url"])
        if d.get("canali") is not None:
            out["canali"] = sorted({c for c in d["canali"] if c in CHANNELS})
        if "categoria" in out and out["categoria"] not in valid:
            raise HTTPException(status_code=422, detail="Categoria non valida")
        return out

    @r.post("/sponsor-hub/links")
    async def link_create(body: LinkIn, user: dict = Depends(editor)):
        org, scope = user["org_id"], body.scope or ("evento" if body.event_id else "org")
        if not body.company_id or not await db.companies.find_one({"org_id": org, "id": body.company_id}, {"_id": 1}):
            raise HTTPException(status_code=404, detail="Azienda non trovata")
        ev = None
        if scope == "evento":
            ev = await _event(org, body.event_id or "")
            await _ensure(org, body.event_id)
        valid = {c["id"] for c in await cats(org)}
        d = _clean(body.model_dump(), valid)
        n = await db.sponsor_links.count_documents({"org_id": org, "scope": scope, "event_id": body.event_id if scope == "evento" else None})
        k = {"id": uuid.uuid4().hex, "org_id": org, "company_id": body.company_id, "scope": scope, "event_id": body.event_id if scope == "evento" else None, "categoria": "official-partner" if "official-partner" in valid else sorted(valid)[0],
             "ordine": n, "descrizione": "", "url": "", "dal": "", "al": "", "pubblicato": False, "canali": ["home_org"] if scope == "org" else ["home_evento", "sezione"], "verificato": True,
             "created_at": _iso(), "updated_at": _iso(), "created_by": user.get("email"), **d}
        try:
            await db.sponsor_links.insert_one({**k})
        except DuplicateKeyError:
            raise HTTPException(status_code=409, detail="Questa azienda è già associata")
        await audit(user, "sponsor_link_created", org_id=org, detail=(ev or {}).get("nome") or "sponsor istituzionale")
        return (await _rows(org, scope, k["event_id"]))[-1] if True else k

    @r.put("/sponsor-hub/links/{lid}")
    async def link_update(lid: str, body: LinkIn, user: dict = Depends(editor)):
        d = _clean(body.model_dump(), {c["id"] for c in await cats(user["org_id"])})
        if d.get("pubblicato"):
            d["verificato"] = True
        res = await db.sponsor_links.update_one({"org_id": user["org_id"], "id": lid}, {"$set": {**d, "updated_at": _iso()}})
        if not res.matched_count:
            raise HTTPException(status_code=404, detail="Associazione non trovata")
        k = await db.sponsor_links.find_one({"id": lid}, {"_id": 0})
        return next(x for x in await _rows(user["org_id"], k["scope"], k["event_id"]) if x["id"] == lid)

    @r.delete("/sponsor-hub/links/{lid}")
    async def link_delete(lid: str, user: dict = Depends(editor)):
        """Rimuove solo l'associazione: l'azienda resta in anagrafica e negli altri eventi."""
        res = await db.sponsor_links.delete_one({"org_id": user["org_id"], "id": lid})
        if not res.deleted_count:
            raise HTTPException(status_code=404, detail="Associazione non trovata")
        await audit(user, "sponsor_link_removed", org_id=user["org_id"], detail=lid)
        return {"ok": True}

    return {"router": r, "ensure_indexes": ensure_indexes, "live": live, "copy_event": copy_event, "migrate_event": migrate_event, "cats": cats}
