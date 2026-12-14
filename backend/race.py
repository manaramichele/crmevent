"""CRMEvent Race — iscrizioni online agli eventi (Blocco 1: senza Stripe Connect).
Stessa anagrafica organizzazioni/eventi di CRMEvent; abilitazione indipendente (org_services service="race")."""
import time
import asyncio
import os
import csv
import io
import random
import re
import secrets
import unicodedata
import uuid
from datetime import date, datetime, timedelta, timezone
from html import escape
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from pymongo import ReturnDocument, UpdateOne
from pymongo.errors import DuplicateKeyError

import race_shop
import race_site
import sponsor_hub
import race_comms
import race_routes

BIB_MAX = 9999999
RESERVED_SUBDOMAINS = set("www app api admin mail smtp imap pop pop3 ftp webmail staging stage dev test demo beta race crm crmevent support help blog status cdn static assets ns1 ns2 mx autodiscover autoconfig cpanel login secure pay payments billing shop docs news press partner partners iscrizioni piattaforma preview".split())
SERVICE = "race"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
# Percorsi API utilizzabili da un'organizzazione «solo Race» (tutto il resto di CRMEvent resta chiuso lato server)
RACE_ONLY_ALLOWED = ("/race", "/events", "/saas", "/account", "/auth", "/notifications", "/news", "/support", "/upload", "/files",
                     "/settings", "/tickets", "/my/", "/org", "/users", "/members", "/privacy", "/contracts", "/profile", "/site-news", "/web/cms/media")
EVENT_FIELDS = ("nome", "data_inizio", "ora_inizio", "localita", "citta", "provincia", "tipologia", "logo_url")
COLORS = ("colore", "colore2", "colore_sfondo", "colore_testo")
LINK_TYPES = ("google_maps", "my_maps", "openrunner", "komoot", "strava", "altro")
STD_FIELDS = [
    ("nome", "Nome", True, True), ("cognome", "Cognome", True, True), ("data_nascita", "Data di nascita", True, True),
    ("genere", "Genere", False, False), ("email", "Email", True, False), ("cellulare", "Cellulare", True, False),
    ("nazionalita", "Nazionalità", False, False), ("comune", "Comune", False, False), ("provincia", "Provincia", False, False),
    ("societa", "Società sportiva", False, False), ("taglia", "Taglia maglietta", False, False), ("emergenza", "Contatto di emergenza", False, False),
]
STD_TYPES = {"data_nascita": "data", "genere": "tendina", "taglia": "tendina"}
STD_OPTIONS = {"genere": ["Donna", "Uomo", "Preferisco non indicarlo"], "taglia": ["XS", "S", "M", "L", "XL", "XXL"]}
FIELD_TYPES = ("testo", "numero", "data", "tendina", "scelta_singola", "scelta_multipla", "checkbox")
LOCKED = ("nome", "cognome")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(d: Optional[datetime] = None) -> str:
    return (d or _now()).isoformat()


def _id() -> str:
    return uuid.uuid4().hex[:12]


def _slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60] or "evento"


def default_form() -> list:
    return [{"key": k, "label": lab, "type": STD_TYPES.get(k, "testo"), "std": True, "enabled": on, "required": req,
             **({"options": STD_OPTIONS[k]} if k in STD_OPTIONS else {})} for k, lab, on, req in STD_FIELDS]


def _today() -> str:
    return (_now() + timedelta(hours=1)).date().isoformat()


def _age(dn: str, ref: str) -> Optional[int]:
    try:
        b, r = date.fromisoformat(dn[:10]), date.fromisoformat((ref or _today())[:10])
    except (ValueError, TypeError):
        return None
    return r.year - b.year - ((r.month, r.day) < (b.month, b.day))


def tier_state(q: dict, sold: int, today: Optional[str] = None) -> dict:
    """Fascia attiva di una quota: la prima non scaduta per data né esaurita per quantità (soglie cumulative)."""
    today = today or _today()
    fasce = q.get("fasce") or [{"prezzo": 0}]
    cum, idx, left = 0, len(fasce) - 1, None
    for i, f in enumerate(fasce):
        cap = None
        if f.get("posti"):
            cum += int(f["posti"])
            cap = cum
        last = i == len(fasce) - 1
        if last or ((not f.get("fino_al") or today <= f["fino_al"]) and (cap is None or sold < cap)):
            idx, left = i, (max(0, cap - sold) if cap is not None and not last else None)
            break
    cur = fasce[idx]
    nxt = fasce[idx + 1] if idx + 1 < len(fasce) else None
    return {"index": idx, "prezzo": float(cur.get("prezzo") or 0), "fino_al": cur.get("fino_al") if nxt else None, "posti_rimasti": left if nxt else None,
            "prossima": {"prezzo": float(nxt.get("prezzo") or 0)} if nxt else None}


class CategoriaIn(BaseModel):
    id: Optional[str] = None
    nome: str = Field(min_length=1, max_length=80)


class PercorsoIn(BaseModel):
    id: Optional[str] = None
    nome: str = Field(min_length=1, max_length=120)
    distanza_km: Optional[float] = Field(default=None, ge=0, le=2000)
    dislivello_m: Optional[int] = Field(default=None, ge=0)
    partenza: Optional[str] = None
    competitivo: bool = False
    max: Optional[int] = Field(default=None, ge=1)
    eta_min: Optional[int] = Field(default=None, ge=0, le=120)
    eta_max: Optional[int] = Field(default=None, ge=0, le=120)
    aperto: bool = True
    categorie: List[CategoriaIn] = []
    tipologia: Optional[str] = Field(default=None, max_length=60)
    descrizione: Optional[str] = Field(default=None, max_length=3000)
    luogo_partenza: Optional[str] = Field(default=None, max_length=160)
    luogo_arrivo: Optional[str] = Field(default=None, max_length=160)
    tempo_max: Optional[str] = Field(default=None, max_length=40)
    dislivello_neg_m: Optional[int] = Field(default=None, ge=0)
    alt_min_m: Optional[int] = Field(default=None, ge=-500, le=9000)
    alt_max_m: Optional[int] = Field(default=None, ge=-500, le=9000)
    terreno: Optional[str] = Field(default=None, max_length=120)
    immagine_url: Optional[str] = Field(default=None, max_length=500)
    profilo_url: Optional[str] = Field(default=None, max_length=500)
    link: List[dict] = Field(default=[], max_length=10)


class FasciaIn(BaseModel):
    prezzo: float = Field(ge=0, le=100000)
    fino_al: Optional[str] = None
    posti: Optional[int] = Field(default=None, ge=1)


class QuotaIn(BaseModel):
    id: Optional[str] = None
    nome: str = Field(min_length=1, max_length=120)
    descrizione: Optional[str] = Field(default=None, max_length=300)
    percorso_id: Optional[str] = None
    categoria_id: Optional[str] = None
    tipo: str = "singola"  # singola | pacchetto
    persone: int = Field(default=1, ge=1, le=100)
    eta_min: Optional[int] = Field(default=None, ge=0, le=120)
    eta_max: Optional[int] = Field(default=None, ge=0, le=120)
    attiva: bool = True
    inclusi: List[str] = Field(default=[], max_length=20)
    fasce: List[FasciaIn] = Field(min_length=1, max_length=12)


class CampoIn(BaseModel):
    key: Optional[str] = None
    label: str = Field(min_length=1, max_length=120)
    type: str = "testo"
    std: bool = False
    enabled: bool = True
    required: bool = False
    options: List[str] = []
    cond: Optional[dict] = None


class IscrizioniIn(BaseModel):
    apertura: Optional[str] = None
    chiusura: Optional[str] = None
    max_totale: Optional[int] = Field(default=None, ge=1)
    multipla: bool = True
    max_per_ordine: int = Field(default=10, ge=1, le=100)
    gruppi: bool = False
    hold_minuti: int = Field(default=15, ge=5, le=120)


class RaceCreate(BaseModel):
    event_id: Optional[str] = None
    nome: Optional[str] = None


class RaceUpdate(BaseModel):
    evento: Optional[dict] = None
    mode: Optional[str] = None
    cover_url: Optional[str] = None
    colore: Optional[str] = None
    colore2: Optional[str] = None
    colore_sfondo: Optional[str] = None
    colore_testo: Optional[str] = None
    sottotitolo: Optional[str] = Field(default=None, max_length=300)
    descrizione: Optional[str] = Field(default=None, max_length=6000)
    contatti: Optional[dict] = None
    regolamento_url: Optional[str] = None
    iscrizioni: Optional[IscrizioniIn] = None
    percorsi: Optional[List[PercorsoIn]] = None
    quote: Optional[List[QuotaIn]] = None
    modulo: Optional[List[CampoIn]] = None
    commissioni_a_carico: Optional[str] = None
    sottodominio: Optional[str] = Field(default=None, max_length=60)


class StatoIn(BaseModel):
    stato: str


class ArchiveIn(BaseModel):
    archiviato: bool


class ResetIn(BaseModel):
    nome: str = Field(max_length=200)
    confermo: bool = False


class ServiceIn(BaseModel):
    active: bool
    race_only: bool = False


class ServiceStateIn(BaseModel):
    stato: str = Field(pattern="^(nascosto|visibile|attivo)$")
    race_only: bool = False


class ItemIn(BaseModel):
    quota_id: str
    categoria_id: Optional[str] = None
    partecipanti: List[dict] = Field(min_length=1, max_length=100)
    inclusi: List[dict] = Field(default=[], max_length=100)


class OrderIn(BaseModel):
    buyer: dict
    items: List[ItemIn] = Field(min_length=1, max_length=50)
    gruppo: Optional[str] = Field(default=None, max_length=120)
    consents: dict = {}
    prodotti: List[dict] = Field(default=[], max_length=100)


class BibSerieIn(BaseModel):
    da: int = Field(default=1, ge=1, le=BIB_MAX)
    a: Optional[int] = Field(default=None, ge=1, le=BIB_MAX)
    riservati: str = Field(default="", max_length=4000)
    esclusi: str = Field(default="", max_length=4000)


class BibConfigIn(BaseModel):
    modo: str = Field(default="unica", pattern="^(unica|percorso)$")
    serie: dict[str, BibSerieIn] = {}
    ritiro: str = Field(default="", max_length=2000)


class BibGenIn(BaseModel):
    modo: str = Field(pattern="^(genera|mancanti|rigenera)$")
    mantieni_manuali: bool = True
    conferma: bool = False


class BibSetIn(BaseModel):
    pettorale: Optional[int] = Field(default=None, ge=1, le=BIB_MAX)
    scambia: bool = False


class BibPublishIn(BaseModel):
    pubblica: bool = True


def parse_nums(s: str, label: str) -> set:
    """«1-10, 15, 20-25» → insieme di numeri."""
    out = set()
    for tok in re.split(r"[,;\s]+", (s or "").strip()):
        if not tok:
            continue
        m = re.fullmatch(r"(\d{1,7})(?:-(\d{1,7}))?", tok)
        if not m or int(m.group(1)) < 1 or (m.group(2) and int(m.group(2)) < int(m.group(1))):
            raise HTTPException(status_code=422, detail=f"{label}: «{tok}» non è valido. Scrivi numeri separati da virgola o intervalli, ad esempio 1-10, 15, 20")
        out.update(range(int(m.group(1)), int(m.group(2) or m.group(1)) + 1))
        if len(out) > 100000:
            raise HTTPException(status_code=422, detail=f"{label}: troppi numeri")
    return out


class SimIn(BaseModel):
    esito: str  # riuscito | fallito


def build(db, deps: dict):
    r = APIRouter(prefix="/api")
    require_member, sa, audit = deps["require_member"], deps["require_superadmin"], deps["record_audit"]
    send_email, app_url, log = deps["send_email"], deps["app_url"].rstrip("/"), deps["logger"]

    PAY = deps.get("payments_mode") if deps.get("payments_mode") in ("simulazione",) else "off"  # pagamenti online: simulazione (solo sviluppo) | off
    _demo_cache = {"at": 0.0, "ids": set()}

    async def _demo_org(org_id: str) -> bool:
        """Organizzazione Demo ufficiale: dati dimostrativi, mai email o pagamenti reali."""
        if time.time() - _demo_cache["at"] > 60:
            _demo_cache.update(at=time.time(), ids={o["id"] async for o in db.organizations.find({"$or": [{"is_demo_official": True, "type": "test"}, {"demo_protetta": True}]}, {"_id": 0, "id": 1})})
        return org_id in _demo_cache["ids"]

    async def _pay(org_id: str) -> str:
        return "simulazione" if await _demo_org(org_id) else PAY
    SUBDOM, SUB_ON = deps.get("subdomain_domain") or None, bool(deps.get("subdomains_active"))

    BASE = (os.environ.get("FRONTEND_URL") or app_url).rstrip("/")

    async def _links(x: dict) -> dict:
        """Indirizzi pubblici dell'evento: sempre /{organizzazione}/{evento}[/iscrizioni]."""
        return race_routes.links(BASE, await site["ensure_org_slug"](x["org_id"]), x)

    async def _pub_url(x: dict) -> str:
        return f"https://{x['sottodominio']}.{SUBDOM}" if SUB_ON and SUBDOM and x.get("sottodominio") else (await _links(x))["iscrizioni"]

    async def _order_url(x: dict, token: str) -> str:
        return race_routes.order_link(await _links(x), token)

    async def _new_slug(org: str, nome: str) -> str:
        """Indirizzo dell'evento: unico dentro l'organizzazione (organizzazioni diverse possono usare lo stesso)."""
        base = _slug(nome)
        base = base if base not in race_site.RESERVED_EVENT and len(base) >= 3 else f"evento-{base}"
        slug = base
        while await db.race_events.find_one({"org_id": org, "$or": [{"slug": slug}, {"site_slug": slug}]}, {"_id": 1}):
            slug = f"{base}-{secrets.token_hex(2)}"
        return slug

    def _q_paid(q: dict) -> bool:
        return any(float(f.get("prezzo") or 0) > 0 for f in q.get("fasce") or [])

    async def _sub_problem(name: str, rid: Optional[str]) -> Optional[str]:
        if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{1,38})[a-z0-9]", name) or "--" in name:
            return "Usa da 3 a 40 caratteri: lettere minuscole, numeri e trattini (non all'inizio o alla fine)"
        if name in RESERVED_SUBDOMAINS:
            return "Questo indirizzo è riservato: scegline un altro"
        if await db.race_events.find_one({"sottodominio": name, "id": {"$ne": rid}}, {"_id": 1}):
            return "Questo indirizzo è già utilizzato da un altro evento"
        return None

    async def _err(kind: str, e: Exception, x: Optional[dict] = None):
        """Registro errori per il monitoraggio: nessun dato personale."""
        try:
            d = str(e.detail) if isinstance(e, HTTPException) else type(e).__name__
            for mark, lab in ((" risulta già iscritto", "Partecipante già iscritto"), (" compare due volte", "Partecipante ripetuto nello stesso ordine"),
                              ("è riservata a partecipanti", "Età non ammessa per la quota")):
                if mark in d:
                    d = lab
            await db.race_errors.insert_one({"at": _iso(), "kind": kind, "status": getattr(e, "status_code", 500), "motivo": d[:160],
                                             "race_id": (x or {}).get("id"), "org_id": (x or {}).get("org_id")})
        except Exception:
            pass

    async def svc(org_id: str) -> dict:
        s = await db.org_services.find_one({"org_id": org_id, "service": SERVICE}, {"_id": 0}) or {}
        return {"active": bool(s.get("active")), "visible": bool(s.get("visible", s.get("active"))), "race_only": bool(s.get("active") and s.get("race_only"))}

    async def web_svc(org_id: str) -> dict:
        """Event Web per l'organizzazione. Senza una scelta esplicita del Super Admin resta attivo solo per chi aveva già un sito pubblicato con Event Race (continuità del servizio)."""
        s = await db.org_services.find_one({"org_id": org_id, "service": "web"}, {"_id": 0})
        if s is not None:
            return {"active": bool(s.get("active")), "visible": bool(s.get("visible", s.get("active"))), "legacy": False}
        if not (await svc(org_id))["active"]:
            return {"active": False, "visible": False, "legacy": False}
        o = await db.organizations.find_one({"id": org_id}, {"_id": 0, "sito.home_attiva": 1}) or {}
        on = bool((o.get("sito") or {}).get("home_attiva")) or bool(await db.race_events.find_one({"org_id": org_id, "sito.stato": "pubblicato"}, {"_id": 1}))
        return {"active": on, "visible": on, "legacy": on}

    def _admin(user: dict) -> dict:
        if user.get("org_role") not in ("admin_org", "superadmin"):
            raise HTTPException(status_code=403, detail="Area riservata agli amministratori dell'organizzazione")
        return user

    async def web_editor(user: dict = Depends(require_member)) -> dict:
        if not (await web_svc(user["org_id"]))["active"]:
            raise HTTPException(status_code=403, detail="Event Web non è attivo per questa organizzazione")
        return _admin(user)

    async def any_editor(user: dict = Depends(require_member)) -> dict:
        if not ((await svc(user["org_id"]))["active"] or (await web_svc(user["org_id"]))["active"]):
            raise HTTPException(status_code=403, detail="Event Web ed Event Race non sono attivi per questa organizzazione")
        return _admin(user)

    async def is_race_only(org_id: str) -> bool:
        return (await svc(org_id))["race_only"]

    async def editor(user: dict = Depends(require_member)) -> dict:
        if not (await svc(user["org_id"]))["active"]:
            raise HTTPException(status_code=403, detail="CRMEvent Race non è attivo per questa organizzazione")
        if user.get("org_role") not in ("admin_org", "superadmin"):
            raise HTTPException(status_code=403, detail="Area riservata agli amministratori dell'organizzazione")
        return user

    async def ensure_indexes():
        try:  # lo slug evento è unico per organizzazione, non più in tutta la piattaforma
            if "slug_1" in await db.race_events.index_information():
                await db.race_events.drop_index("slug_1")
        except Exception as e:
            log.warning("race slug index: %s", e)
        await db.race_events.create_index([("org_id", 1), ("slug", 1)], unique=True)
        await db.race_events.create_index([("slug", 1), ("created_at", 1)])
        await db.race_events.create_index("sottodominio", unique=True, partialFilterExpression={"sottodominio": {"$type": "string"}})
        await db.race_errors.create_index([("at", -1)])
        await db.race_events.create_index([("org_id", 1), ("event_id", 1)], unique=True)
        await db.race_orders.create_index("token", unique=True)
        await db.race_orders.create_index([("race_id", 1), ("stato", 1), ("hold_expires_at", 1)])
        await db.race_registrations.create_index([("org_id", 1), ("race_id", 1), ("created_at", -1)])
        await db.race_registrations.create_index([("race_id", 1), ("pettorale", 1)], unique=True, partialFilterExpression={"pettorale": {"$type": "number"}})
        await db.race_bib_log.create_index([("race_id", 1), ("at", -1)])
        await shop["ensure_indexes"]()
        await site["ensure_indexes"]()
        await hub["ensure_indexes"]()

    def _pkey(d: dict, fallback: str) -> str:
        n = lambda v: re.sub(r"\s+", " ", unicodedata.normalize("NFKD", str(v or "")).encode("ascii", "ignore").decode().lower().strip())
        return f"{n(d.get('nome'))}|{n(d.get('cognome'))}|{d.get('data_nascita') or n(d.get('email')) or n(fallback)}"

    # ---------------- contatori atomici ----------------
    async def _reserve(key: str, n: int, cap: Optional[int]) -> Optional[int]:
        """Prenota n posti in modo atomico: restituisce il totale occupato dopo la prenotazione, None se non c'è posto."""
        await db.race_counters.update_one({"_id": key}, {"$setOnInsert": {"used": 0}}, upsert=True)
        q = {"_id": key} if cap is None else {"_id": key, "used": {"$lte": cap - n}}
        doc = await db.race_counters.find_one_and_update(q, {"$inc": {"used": n}}, return_document=ReturnDocument.AFTER)
        return doc["used"] if doc else None

    async def _release(key: str, n: int):
        await db.race_counters.update_one({"_id": key}, {"$inc": {"used": -n}})

    async def _used(race_id: str) -> dict:
        pre = f"{race_id}|"
        return {c["_id"][len(pre):]: max(0, c.get("used", 0)) async for c in db.race_counters.find({"_id": {"$regex": "^" + re.escape(pre)}})}

    async def _free_order(o: dict):
        await db.race_locks.delete_many({"order_id": o["id"]})
        for key, n in (o.get("riserve") or {}).items():
            await _release(f"{o['race_id']}|{key}", n)

    async def sweep(race_id: str):
        """Libera i posti degli ordini non pagati entro il termine."""
        while True:
            o = await db.race_orders.find_one_and_update({"race_id": race_id, "stato": "in_attesa", "hold_expires_at": {"$lt": _iso()}},
                                                         {"$set": {"stato": "scaduto", "pagamento.stato": "non_completato", "updated_at": _iso()}})
            if not o:
                return
            await _free_order(o)
            await db.race_registrations.update_many({"order_id": o["id"]}, {"$set": {"stato": "annullata", "motivo": "pagamento non completato"}})

    # ---------------- lettura ----------------
    async def _event(org_id: str, event_id: str) -> dict:
        return await db.events.find_one({"org_id": org_id, "id": event_id}, {"_id": 0}) or {}

    async def _race(user: dict, rid: str) -> dict:
        x = await db.race_events.find_one({"org_id": user["org_id"], "id": rid}, {"_id": 0})
        if not x:
            raise HTTPException(status_code=404, detail="Evento non trovato")
        return x

    shop = race_shop.build(db, {"editor": editor, "sa": sa, "race": _race, "reserve": _reserve, "release": _release, "audit": audit, "pay": PAY, "pay_of": _pay})
    r.include_router(shop["router"])
    hub = sponsor_hub.build(db, {"any_editor": any_editor, "audit": audit})
    r.include_router(hub["router"])
    site = race_site.build(db, {"web_editor": web_editor, "any_editor": any_editor, "web_svc": web_svc, "hub": hub, "editor": editor, "sa": sa, "race": _race, "event": _event, "audit": audit, "svc": svc, "app_url": (os.environ.get("FRONTEND_URL") or app_url).rstrip("/"), "public": lambda x: _public(x, False), "links": _links, "logo_url": deps["logo_url"], "send_email": send_email})
    r.include_router(site["router"])
    routes = race_routes.build(db, {"editor": editor, "race": _race, "audit": audit, "full": lambda x: _full(x)})
    r.include_router(routes["router"])
    comms = race_comms.build(db, {"editor": editor, "sa": sa, "race": _race, "event": _event, "audit": audit, "svc": svc, "hub": hub, "logger": log, "app_url": BASE, "order_url": _order_url, "links": _links})
    r.include_router(comms["router"])
    _bg = set()

    def _after(coro):
        t = asyncio.create_task(coro)
        _bg.add(t)
        t.add_done_callback(_bg.discard)

    def _paid(x: dict) -> bool:
        return any(float(f.get("prezzo") or 0) > 0 for q in x.get("quote") or [] if q.get("attiva", True) for f in q.get("fasce") or [])

    def _advanced_active(x: dict) -> list:
        out = []
        ps = x.get("percorsi") or []
        if any(p.get("categorie") for p in ps):
            out.append("Categorie nei percorsi")
        if any(p.get("eta_min") is not None or p.get("eta_max") is not None for p in ps):
            out.append("Limiti di età nei percorsi")
        if any(p.get("competitivo") for p in ps):
            out.append("Percorsi competitivi")
        if any(q.get("categoria_id") for q in x.get("quote") or []):
            out.append("Quote riservate a una categoria")
        if any(c.get("cond") for c in x.get("modulo") or []):
            out.append("Campi condizionali nel modulo")
        return out

    def _open_state(x: dict, used: dict) -> tuple:
        isc, t = x.get("iscrizioni") or {}, _today()
        if x.get("stato") != "pubblicato":
            return False, "Le iscrizioni non sono aperte"
        if isc.get("apertura") and t < isc["apertura"]:
            return False, f"Le iscrizioni aprono il {isc['apertura'][8:10]}/{isc['apertura'][5:7]}/{isc['apertura'][:4]}"
        if isc.get("chiusura") and t > isc["chiusura"]:
            return False, "Le iscrizioni sono chiuse"
        if isc.get("max_totale") and used.get("event", 0) >= isc["max_totale"]:
            return False, "Posti esauriti"
        return True, None

    def _avail(x: dict, used: dict) -> dict:
        tot = (x.get("iscrizioni") or {}).get("max_totale")
        u = used.get("event", 0)
        return {"max": tot, "occupati": u, "disponibili": max(0, tot - u) if tot else None, "percento": round(u * 100 / tot) if tot else None,
                "percorsi": {p["id"]: {"max": p.get("max"), "occupati": used.get(f"course|{p['id']}", 0),
                                       "disponibili": max(0, p["max"] - used.get(f"course|{p['id']}", 0)) if p.get("max") else None} for p in x.get("percorsi") or []}}

    async def _full(x: dict) -> dict:
        await sweep(x["id"])
        ev, used = await _event(x["org_id"], x["event_id"]), await _used(x["id"])
        conf = await db.race_registrations.count_documents({"race_id": x["id"], "stato": "confermata"})
        hold = await db.race_registrations.count_documents({"race_id": x["id"], "stato": "in_attesa"})
        if not (x.get("sito") or {}).get("preview_token"):  # serve all'anteprima protetta degli eventi in bozza
            tok = secrets.token_urlsafe(18)
            await db.race_events.update_one({"id": x["id"]}, {"$set": {"sito.preview_token": tok}})
            x = {**x, "sito": {**(x.get("sito") or {}), "preview_token": tok}}
        lk, tr = await _links(x), await routes["infos"]([p.get("track_id") for p in x.get("percorsi") or []])
        todo = [lab for lab, ok in (("Data dell'evento", ev.get("data_inizio")), ("Luogo", ev.get("citta") or ev.get("localita")), ("Logo", ev.get("logo_url")), ("Immagine di copertina", x.get("cover_url")),
                                     ("Descrizione", x.get("descrizione")), ("Distanza dei percorsi", all(p.get("distanza_km") for p in x.get("percorsi") or [])),
                                     ("Almeno una quota attiva", [q for q in x.get("quote") or [] if q.get("attiva", True)]), ("Apertura o chiusura delle iscrizioni", (x.get("iscrizioni") or {}).get("apertura") or (x.get("iscrizioni") or {}).get("chiusura")),
                                     ("Contatto dell'organizzatore", (x.get("contatti") or {}).get("email") or (x.get("contatti") or {}).get("telefono"))) if not ok]
        return {**x, "percorsi": [{**p, "gpx": tr.get(p.get("track_id"))} for p in x.get("percorsi") or []], "evento": {k: ev.get(k) for k in EVENT_FIELDS}, "paid": _paid(x), "advanced_active": _advanced_active(x),
                "public_url": await _pub_url(x), "links": lk, "preview_token": x["sito"]["preview_token"], "completamento": {"percento": round(100 * (9 - len(todo)) / 9), "mancanti": todo},
                "pagamenti_online": PAY,
                "prodotti_catalogo": [{"id": p["id"], "nome": p["nome"], "attivo": p["attivo"]} for p in await shop["catalog"](x["id"])],
                "sottodominio_info": {"dominio": SUBDOM, "attivo": SUB_ON}, "disponibilita": _avail(x, used),
                "conteggi": {"confermate": conf, "in_attesa": hold},
                "quote_stato": {q["id"]: {**tier_state(q, used.get(f"price|{q['id']}", 0)), "vendute": used.get(f"price|{q['id']}", 0)} for q in x.get("quote") or []}}

    # ---------------- stato servizio ----------------
    @r.get("/race/status")
    async def status(user: dict = Depends(require_member)):
        s = await svc(user["org_id"])
        sito = (await db.organizations.find_one({"id": user["org_id"]}, {"_id": 0, "sito.slug": 1, "sito.home_attiva": 1}) or {}).get("sito") or {}
        adm = user.get("org_role") in ("admin_org", "superadmin")
        w = await web_svc(user["org_id"])
        return {**s, "can_manage": s["active"] and adm, "slug": sito.get("slug") or None, "home_attiva": bool(sito.get("home_attiva")), "is_admin": adm,
                "web": {"active": w["active"], "visible": w["visible"], "can_manage": w["active"] and adm}}

    @r.get("/race/subdomain/check")
    async def sub_check(name: str, rid: Optional[str] = None, user: dict = Depends(editor)):
        name = name.strip().lower()
        why = await _sub_problem(name, rid)
        return {"name": name, "available": why is None, "reason": why, "dominio": SUBDOM, "attivo": SUB_ON}

    @r.post("/race/discover/trial")
    async def discover_trial(user: dict = Depends(editor)):
        """Organizzazione «solo Race»: apre l'area CRMEvent con la prova gratuita (dati Race invariati)."""
        if not await is_race_only(user["org_id"]):
            raise HTTPException(status_code=400, detail="CRMEvent è già disponibile per questa organizzazione")
        await db.org_services.update_one({"org_id": user["org_id"], "service": SERVICE}, {"$set": {"race_only": False, "updated_at": _iso()}})
        cfg = await deps["saas_config"]()
        await db.organizations.update_one({"id": user["org_id"], "saas": {"$exists": False}}, {"$set": {"saas": deps["trial_doc"](cfg)}})
        await audit(user, "race_discover_trial", org_id=user["org_id"])
        return {"ok": True}

    @r.get("/race/payments/account")
    async def pay_account(user: dict = Depends(editor)):
        a = await db.race_payment_accounts.find_one({"org_id": user["org_id"]}, {"_id": 0}) or {}
        return {"provider": "stripe_connect", "available": False, "mode": PAY, "status": a.get("status") or "non_collegato", "iban_last4": a.get("iban_last4"),
                "message": "Il collegamento del conto corrente sarà disponibile a breve. Nel frattempo puoi pubblicare iscrizioni gratuite e provare quelle a pagamento in modalità prova."}

    # ---------------- eventi Race ----------------
    @r.get("/race/events")
    async def list_events(user: dict = Depends(editor)):
        out = []
        for x in await db.race_events.find({"org_id": user["org_id"]}, {"_id": 0}).sort("created_at", -1).to_list(500):
            f = await _full(x)
            out.append({**{k: f[k] for k in ("id", "event_id", "slug", "stato", "mode", "evento", "paid", "public_url", "links", "disponibilita", "conteggi", "demo", "site_slug", "iscrizioni") if k in f},
                        "archiviato": bool(x.get("archiviato")), "sito_stato": None if (x.get("sito") or {}).get("sospeso_admin") else (x.get("sito") or {}).get("stato")})
        return out

    # ---------------- archivio ed eliminazione ----------------
    @r.post("/race/events/{rid}/archive")
    async def archive_event(rid: str, body: ArchiveIn, user: dict = Depends(editor)):
        """Archiviare chiude le iscrizioni e toglie il sito dal pubblico; iscritti, ordini e comunicazioni restano. Il ripristino riporta l'evento nell'elenco operativo."""
        x = await _race(user, rid)
        upd = {"archiviato": body.archiviato, "updated_at": _iso(), **({"archiviato_at": _iso(), "archiviato_da": user.get("email")} if body.archiviato else {})}
        if body.archiviato and x.get("stato") == "pubblicato":
            upd["stato"] = "chiuso"
        if body.archiviato and (x.get("sito") or {}).get("stato") == "pubblicato":
            upd["sito.stato"] = "archiviato"
        await db.race_events.update_one({"id": rid}, {"$set": upd})
        await audit(user, "race_event_archived" if body.archiviato else "race_event_restored", org_id=user["org_id"], detail=f"{(await _event(user['org_id'], x['event_id'])).get('nome')} · {x['slug']}")
        return {"ok": True, "archiviato": body.archiviato}

    async def _delete_info(x: dict, is_sa: bool = False) -> dict:
        regs, orders = await db.race_registrations.count_documents({"race_id": x["id"]}), await db.race_orders.count_documents({"race_id": x["id"]})
        ev = await _event(x["org_id"], x["event_id"]) or {}
        crm = []
        if ev:
            for c in sorted(await db.list_collection_names()):
                if not (c.startswith("race_") or c.startswith("system.") or c in ("events", "audit_logs")) and await db[c].find_one({"event_id": ev["id"]}, {"_id": 1}):
                    crm.append(c)
        shared = bool(ev) and (ev.get("origine") != "race" or bool(crm))
        demo = bool(x.get("demo"))
        why = "L'evento dimostrativo può essere eliminato solo dall'assistenza CRMEvent" if demo and not is_sa else None
        if not why and not demo and (regs or orders):
            why = f"Questo evento ha {regs} iscrizioni e {orders} ordini: per conservare lo storico di partecipanti, pagamenti e comunicazioni non può essere eliminato. Puoi chiudere le iscrizioni, annullarlo, sospendere il sito o archiviarlo."
        return {"nome": ev.get("nome") or x["slug"], "eliminabile": why is None, "motivo": why, "iscrizioni": regs, "ordini": orders, "condiviso": shared, "creato_in_race": ev.get("origine") == "race", "dati_crmevent": len(crm), "demo": demo,
                "rimossi": ["Configurazione Event Race, percorsi e quote", "Modulo di iscrizione", "Sito web dell'evento, sponsor del sito e indirizzo (con i reindirizzamenti)", "Prodotti e servizi dell'evento", "Comunicazioni in bozza o programmate", "Immagini e documenti usati solo da questo evento"] + ([f"Iscrizioni e ordini dimostrativi ({regs} e {orders})"] if demo else []),
                "conservati": ["Archivio partecipanti dell'organizzazione", "Immagini, documenti e sponsor usati anche altrove"] + (["L'evento in CRMEvent con staff e volontari, sponsor e partner, attività, ospitalità, percorsi, documenti e informazioni operative"] if shared else [])}

    async def _drop_files(org: str, mine: list, keep: list) -> int:
        """Rende irraggiungibili i file usati solo dai dati eliminati (restano nello spazio di archiviazione)."""
        rx, others = re.compile(r"/api/files/(?:public/)?([A-Za-z0-9_\-]{8,})"), str(keep)
        files = sorted({t for t in rx.findall(str(mine)) if t not in others})
        if files:
            await db.files.update_many({"org_id": org, "$or": [{"id": {"$in": files}}, {"public_token": {"$in": files}}]}, {"$set": {"is_deleted": True, "deleted_at": _iso()}})
        return len(files)

    async def _purge(x: dict, modo: str, data: bool = False) -> int:
        """Elimina la parte Event Race di un evento (modo=tutto: anche l'evento). data=True solo per dati dimostrativi: toglie anche iscrizioni e ordini."""
        org, rid = x["org_id"], x["id"]
        keep = [d async for d in db.race_events.find({"org_id": org, "id": {"$ne": rid}}, {"_id": 0})] + [await db.organizations.find_one({"id": org}, {"_id": 0})]
        keep += [d async for d in db.events.find({"org_id": org, **({"id": {"$ne": x["event_id"]}} if modo == "tutto" else {})}, {"_id": 0})]
        keep += [d async for d in db.race_products.find({"org_id": org, "race_id": {"$ne": rid}}, {"_id": 0})] + [d async for d in db.sponsors.find({"org_id": org}, {"_id": 0})]
        mine = [x] + [d async for d in db.race_products.find({"race_id": rid}, {"_id": 0})] + ([await _event(org, x["event_id"])] if modo == "tutto" else [])
        files = await _drop_files(org, mine, keep)
        if data:
            await db.race_locks.delete_many({"order_id": {"$in": await db.race_orders.distinct("id", {"race_id": rid})}})
            await db.race_registrations.delete_many({"race_id": rid})
            await db.race_orders.delete_many({"race_id": rid})
        for c in ("race_products", "race_messages", "race_message_log", "race_bib_log"):
            await db[c].delete_many({"race_id": rid})
        await db.race_locks.delete_many({"_id": {"$regex": f"^{re.escape(rid)}\\|"}})
        await db.race_counters.delete_many({"_id": {"$regex": f"^{re.escape(rid)}"}})
        await db.race_slug_history.delete_many({"kind": "evento", "org_id": org, "race_id": rid})
        await db.race_brevo_map.update_many({"org_id": org, "kind": "evento", "ref": rid}, {"$set": {"evento_eliminato_at": _iso()}})
        await db.race_events.delete_one({"org_id": org, "id": rid})
        if modo == "tutto":
            await db.sponsor_links.delete_many({"org_id": org, "scope": "evento", "event_id": x["event_id"]})
            await db.events.delete_one({"org_id": org, "id": x["event_id"], "origine": "race"})
        return files

    @r.get("/race/events/{rid}/delete-info")
    async def delete_info(rid: str, user: dict = Depends(editor)):
        return await _delete_info(await _race(user, rid), user.get("role") == "superadmin")

    @r.delete("/race/events/{rid}")
    async def delete_event(rid: str, modo: str = "race", user: dict = Depends(editor)):
        """modo=race: rimuove solo la parte Event Race (l'evento resta in CRMEvent). modo=tutto: elimina anche l'evento, solo se creato da Event Race e senza dati CRMEvent."""
        x = await _race(user, rid)
        info = await _delete_info(x, user.get("role") == "superadmin")
        if not info["eliminabile"]:
            raise HTTPException(status_code=403 if info["demo"] else 409, detail=info["motivo"])
        if modo not in ("race", "tutto") or (modo == "tutto" and info["condiviso"]):
            raise HTTPException(status_code=409, detail="Questo evento è usato anche in CRMEvent: puoi solo rimuoverlo da Event Race")
        files = await _purge(x, modo, data=info["demo"])
        await audit(user, "race_event_deleted" if modo == "tutto" else "race_event_removed", org_id=x["org_id"], detail=f"{info['nome']} · {x['slug']} · {files} file rimossi" + (" · dati dimostrativi" if info["demo"] else ""))
        return {"ok": True, "modo": modo, "file_rimossi": files}

    # ---------------- Super Admin: reset completo di Event Race per un'organizzazione ----------------
    async def _reset_info(org: dict) -> dict:
        oid = org["id"]
        evs = [x async for x in db.race_events.find({"org_id": oid}, {"_id": 0})]
        real = [x["id"] for x in evs if not x.get("demo")]
        regs, orders = await db.race_registrations.count_documents({"race_id": {"$in": real}}), await db.race_orders.count_documents({"race_id": {"$in": real}})
        rows = []
        for x in evs:
            i = await _delete_info(x, True)
            rows.append({"id": x["id"], "nome": i["nome"], "demo": i["demo"], "iscrizioni": i["iscrizioni"], "ordini": i["ordini"], "esito": "rimosso da Event Race, resta in CRMEvent" if i["condiviso"] else "eliminato definitivamente"})
        s = org.get("sito") or {}
        why = None
        if regs or orders:
            why = f"Questa organizzazione ha {regs} iscrizioni e {orders} ordini su eventi reali: per gli obblighi di conservazione il reset non è possibile. Archivia gli eventi interessati oppure elimina singolarmente quelli vuoti."
        web = (await web_svc(oid))["active"]
        siti = sum(1 for x in evs if (x.get("sito") or {}).get("stato"))
        return {"org_id": oid, "org": org.get("nome"), "possibile": why is None, "motivo": why, "eventi": rows, "indirizzo": None if web else s.get("slug") or None, "identita": bool(s) and not web, "web_attivo": web,
                "dipendenze": ([f"Event Web è attivo: indirizzo «/{s.get('slug')}», identità digitale e sponsor istituzionali restano a Event Web" if s.get("slug") else "Event Web è attivo: identità digitale e sponsor istituzionali restano a Event Web"] if web else [])
                + ([f"{siti} siti evento gestiti in Event Web verranno eliminati insieme ai rispettivi eventi"] if siti else []),
                "reindirizzamenti": await db.race_slug_history.count_documents({"org_id": oid, "annullato": {"$ne": True}}),
                "prodotti": await db.race_products.count_documents({"org_id": oid}), "comunicazioni": await db.race_messages.count_documents({"org_id": oid}),
                "contatti": await db.race_contacts.count_documents({"org_id": oid}), "iscrizioni_reali": regs, "ordini_reali": orders,
                "conservati": ["Organizzazione, utenti e credenziali", "Abbonamenti e pagamenti CRMEvent", "Anagrafiche, eventi e dati operativi del gestionale", "Attivazione del modulo Event Race", "Configurazioni degli altri moduli", "Immagini e documenti usati anche altrove"]}

    @r.get("/platform/race/orgs/{org_id}/reset-info")
    async def sa_reset_info(org_id: str, admin: dict = Depends(sa)):
        org = await db.organizations.find_one({"id": org_id}, {"_id": 0})
        if not org:
            raise HTTPException(status_code=404, detail="Organizzazione non trovata")
        return await _reset_info(org)

    @r.post("/platform/race/orgs/{org_id}/reset")
    async def sa_reset(org_id: str, body: ResetIn, admin: dict = Depends(sa)):
        org = await db.organizations.find_one({"id": org_id}, {"_id": 0})
        if not org:
            raise HTTPException(status_code=404, detail="Organizzazione non trovata")
        info = await _reset_info(org)
        if not info["possibile"]:
            raise HTTPException(status_code=409, detail=info["motivo"])
        if not body.confermo or body.nome.strip().casefold() != (org.get("nome") or "").strip().casefold():
            raise HTTPException(status_code=422, detail="Conferma non valida: spunta la casella e scrivi il nome esatto dell'organizzazione")
        files = 0
        for x in [x async for x in db.race_events.find({"org_id": org_id}, {"_id": 0})]:
            i = await _delete_info(x, True)
            files += await _purge(x, "race" if i["condiviso"] or not i["creato_in_race"] else "tutto", data=bool(x.get("demo")))
        keep = [d async for d in db.events.find({"org_id": org_id}, {"_id": 0})] + [d async for d in db.sponsors.find({"org_id": org_id}, {"_id": 0})] + [{k: v for k, v in org.items() if k != "sito"}]
        if not info["web_attivo"]:
            files += await _drop_files(org_id, [org.get("sito") or {}], keep)
            await db.organizations.update_one({"id": org_id}, {"$unset": {"sito": ""}})
            await db.race_slug_history.delete_many({"org_id": org_id})
        await db.race_slug_history.delete_many({"org_id": org_id, "kind": "evento"})
        for c in ("race_products", "race_messages", "race_message_log", "race_contacts", "race_bib_log"):
            await db[c].delete_many({"org_id": org_id})
        await db.race_brevo_map.update_many({"org_id": org_id, "kind": "evento"}, {"$set": {"evento_eliminato_at": _iso()}})
        await audit(admin, "race_reset", org_id=org_id, org_name=org.get("nome"), detail=f"{len(info['eventi'])} eventi · indirizzo {info['indirizzo'] or '—'} · {info['reindirizzamenti']} reindirizzamenti · {info['contatti']} contatti · {files} file")
        return {"ok": True, "eventi": len(info["eventi"]), "indirizzo_liberato": info["indirizzo"], "file_rimossi": files}

    @r.get("/race/linkable-events")
    async def linkable(user: dict = Depends(editor)):
        taken = await db.race_events.distinct("event_id", {"org_id": user["org_id"]})
        return await db.events.find({"org_id": user["org_id"], "id": {"$nin": taken}}, {"_id": 0, "id": 1, "nome": 1, "data_inizio": 1}).sort("data_inizio", -1).to_list(500)

    @r.post("/race/events")
    async def create_event(body: RaceCreate, user: dict = Depends(editor)):
        org = user["org_id"]
        if body.event_id:
            ev = await _event(org, body.event_id)
            if not ev:
                raise HTTPException(status_code=404, detail="Evento non trovato")
            if await db.race_events.find_one({"org_id": org, "event_id": ev["id"]}, {"_id": 1}):
                raise HTTPException(status_code=409, detail="Le iscrizioni online sono già attive per questo evento")
        else:
            nome = (body.nome or "").strip()
            if len(nome) < 2:
                raise HTTPException(status_code=422, detail="Scrivi il nome dell'evento")
            ev = {"id": uuid.uuid4().hex, "org_id": org, "nome": nome, "stato": "pianificato", "nazione": "Italia", "origine": "race",
                  "created_at": _iso(), "updated_at": _iso()}
            await db.events.insert_one({**ev})
        slug = await _new_slug(org, ev["nome"])
        pid = _id()
        x = {"id": _id(), "org_id": org, "event_id": ev["id"], "slug": slug, "mode": "semplice", "stato": "bozza", "cover_url": None, "colore": "#0ea5a4",
             "descrizione": ev.get("descrizione") or "", "contatti": {"nome": ev.get("organizzatore") or "", "email": ev.get("email") or "", "telefono": ev.get("telefono") or ""},
             "regolamento_url": None, "iscrizioni": IscrizioniIn().model_dump(),
             "percorsi": [{**PercorsoIn(nome="Percorso unico").model_dump(), "id": pid}],
             "quote": [{**QuotaIn(nome="Iscrizione", percorso_id=pid, fasce=[FasciaIn(prezzo=0)]).model_dump(), "id": _id()}],
             "modulo": default_form(), "pagamenti": {"modalita": "simulazione", "commissioni_a_carico": "partecipante", "provider": None},
             "created_at": _iso(), "updated_at": _iso(), "created_by": user.get("email")}
        await db.race_events.insert_one({**x})
        await audit(user, "race_event_created", org_id=org, detail=ev["nome"])
        return await _full(x)

    @r.post("/race/events/{rid}/duplicate")
    async def duplicate_event(rid: str, prodotti: bool = False, sponsor: bool = False, user: dict = Depends(editor)):
        src = await _race(user, rid)
        old = await _event(user["org_id"], src["event_id"])
        ev = {**{k: old.get(k) for k in EVENT_FIELDS if old.get(k) is not None}, "id": uuid.uuid4().hex, "org_id": user["org_id"],
              "nome": f"{old.get('nome') or 'Evento'} (copia)", "stato": "pianificato", "nazione": old.get("nazione") or "Italia", "origine": "race",
              "created_at": _iso(), "updated_at": _iso()}
        await db.events.insert_one({**ev})
        slug = await _new_slug(user["org_id"], ev["nome"])
        x = {**{k: v for k, v in src.items() if k not in ("demo", "pubblicato_at")}, "id": _id(), "event_id": ev["id"], "slug": slug, "stato": "bozza",
             "created_at": _iso(), "updated_at": _iso(), "created_by": user.get("email")}
        x.pop("pettorali", None)
        x.pop("site_slug", None)
        if (x.get("sito") or {}).get("bozza"):  # nuova edizione: stessi contenuti e grafica, sito in bozza; sponsor copiati solo su richiesta e da verificare
            c = {**x["sito"]["bozza"]}
            c["sponsor"] = []
            x["sito"] = {"stato": "bozza", "bozza": c, "updated_at": _iso()}
        else:
            x.pop("sito", None)
        x["sponsor_migrati"] = _iso()
        if sponsor:
            await hub["copy_event"](user["org_id"], src["event_id"], ev["id"])
        ids = await shop["copy_catalog"](rid, x) if prodotti else {}
        x["quote"] = [{**q, "inclusi": [ids[i] for i in q.get("inclusi") or [] if i in ids]} for q in x.get("quote") or []]
        await db.race_events.insert_one({**x})
        await audit(user, "race_event_duplicated", org_id=user["org_id"], detail=ev["nome"])
        return await _full(x)

    @r.get("/race/events/{rid}")
    async def get_event(rid: str, user: dict = Depends(editor)):
        return await _full(await _race(user, rid))

    @r.put("/race/events/{rid}")
    async def update_event(rid: str, body: RaceUpdate, user: dict = Depends(editor)):
        x = await _race(user, rid)
        upd, d = {}, body.model_dump(exclude_unset=True)
        if body.evento:
            ev = {k: (v.strip() if isinstance(v, str) else v) or None for k, v in body.evento.items() if k in EVENT_FIELDS}
            if "nome" in ev and len(ev["nome"] or "") < 2:
                raise HTTPException(status_code=422, detail="Il nome dell'evento è obbligatorio")
            if ev:
                await db.events.update_one({"org_id": user["org_id"], "id": x["event_id"]}, {"$set": {**ev, "updated_at": _iso()}})
        if body.mode is not None:
            if body.mode not in ("semplice", "avanzata"):
                raise HTTPException(status_code=422, detail="Modalità non valida")
            upd["mode"] = body.mode
        if "sottodominio" in d:
            sub = (d["sottodominio"] or "").strip().lower()
            if sub:
                why = await _sub_problem(sub, rid)
                if why:
                    raise HTTPException(status_code=409 if "già" in why else 422, detail=why)
            upd["sottodominio"] = sub or None
        for k in ("cover_url", "descrizione", "regolamento_url", "sottotitolo"):
            if k in d:
                upd[k] = d[k]
        for k in COLORS:
            if d.get(k) is not None:
                if not re.fullmatch(r"#[0-9a-fA-F]{6}", d[k]) and not (d[k] == "" and k != "colore"):
                    raise HTTPException(status_code=422, detail="Colore non valido")
                upd[k] = d[k] or None
        if body.contatti is not None:
            upd["contatti"] = {k: str(body.contatti.get(k) or "")[:160] for k in ("nome", "email", "telefono")}
        if body.commissioni_a_carico is not None:
            if body.commissioni_a_carico not in ("partecipante", "organizzatore"):
                raise HTTPException(status_code=422, detail="Scelta non valida")
            upd["pagamenti.commissioni_a_carico"] = body.commissioni_a_carico
        if body.iscrizioni is not None:
            i = body.iscrizioni.model_dump()
            if i["apertura"] and i["chiusura"] and i["chiusura"] < i["apertura"]:
                raise HTTPException(status_code=422, detail="La chiusura delle iscrizioni non può precedere l'apertura")
            upd["iscrizioni"] = i
        percorsi = x.get("percorsi") or []
        if body.percorsi is not None:
            if not body.percorsi:
                raise HTTPException(status_code=422, detail="Serve almeno un percorso")
            percorsi, had = [], {p["id"]: p for p in x.get("percorsi") or []}
            for p in body.percorsi:
                pd = p.model_dump()
                pd["id"] = p.id or _id()
                pd["track_id"] = (had.get(pd["id"]) or {}).get("track_id")  # il tracciato GPX si gestisce con le sue azioni dedicate
                for k in ("immagine_url", "profilo_url"):
                    pd[k] = pd[k] if pd.get(k) and race_site.URL_RX.match(pd[k]) else None
                pd["link"] = [{"tipo": str(lk_.get("tipo")) if lk_.get("tipo") in LINK_TYPES else "altro", "titolo": str(lk_.get("titolo") or "")[:60], "url": str(lk_["url"]).strip()[:500]}
                              for lk_ in p.link if isinstance(lk_, dict) and re.match(r"^https://[^\s<>\"']+$", str(lk_.get("url") or "").strip())]
                if pd["alt_min_m"] is not None and pd["alt_max_m"] is not None and pd["alt_max_m"] < pd["alt_min_m"]:
                    raise HTTPException(status_code=422, detail=f"«{p.nome}»: l'altitudine massima è inferiore alla minima")
                pd["categorie"] = [{"id": c.id or _id(), "nome": c.nome.strip()} for c in p.categorie]
                if pd["eta_min"] is not None and pd["eta_max"] is not None and pd["eta_max"] < pd["eta_min"]:
                    raise HTTPException(status_code=422, detail=f"«{p.nome}»: l'età massima è inferiore alla minima")
                percorsi.append(pd)
            gone = {p["id"] for p in x.get("percorsi") or []} - {p["id"] for p in percorsi}
            if gone and await db.race_registrations.find_one({"race_id": rid, "percorso_id": {"$in": list(gone)}}, {"_id": 1}):
                raise HTTPException(status_code=409, detail="Non puoi eliminare un percorso che ha già iscritti: chiudilo alle iscrizioni")
            upd["percorsi"] = percorsi
        if body.quote is not None or body.percorsi is not None:
            src = [q.model_dump() for q in body.quote] if body.quote is not None else (x.get("quote") or [])
            pids, quote = {p["id"] for p in percorsi}, []
            valid_prod = {p["id"] for p in await shop["catalog"](rid)}
            for q in src:
                q = {**q, "id": q.get("id") or _id()}
                if q["tipo"] not in ("singola", "pacchetto"):
                    raise HTTPException(status_code=422, detail="Tipo di quota non valido")
                if q["tipo"] == "singola":
                    q["persone"] = 1
                elif q["persone"] < 2:
                    raise HTTPException(status_code=422, detail=f"«{q['nome']}»: un pacchetto comprende almeno 2 persone")
                if q.get("percorso_id") not in pids:
                    if body.quote is None:
                        continue
                    q["percorso_id"] = percorsi[0]["id"]
                if q["eta_min"] is not None and q["eta_max"] is not None and q["eta_max"] < q["eta_min"]:
                    raise HTTPException(status_code=422, detail=f"«{q['nome']}»: l'età massima è inferiore alla minima")
                dates = [f["fino_al"] for f in q["fasce"][:-1] if f.get("fino_al")]
                if dates != sorted(dates):
                    raise HTTPException(status_code=422, detail=f"«{q['nome']}»: le date delle fasce di prezzo devono essere in ordine")
                q["inclusi"] = [i for i in q.get("inclusi") or [] if i in valid_prod]
                quote.append(q)
            gone = {q["id"] for q in x.get("quote") or []} - {q["id"] for q in quote}
            if gone and await db.race_registrations.find_one({"race_id": rid, "quota_id": {"$in": list(gone)}}, {"_id": 1}):
                raise HTTPException(status_code=409, detail="Non puoi eliminare una quota già utilizzata: disattivala")
            upd["quote"] = quote
        if body.modulo is not None:
            campi, seen = [], set()
            for c in body.modulo:
                cd = c.model_dump()
                if cd["std"]:
                    if cd["key"] not in STD_TYPES and cd["key"] not in {k for k, *_ in STD_FIELDS}:
                        continue
                    cd["type"] = STD_TYPES.get(cd["key"], "testo")
                    if cd["key"] in LOCKED:
                        cd["enabled"], cd["required"] = True, True
                else:
                    if cd["type"] not in FIELD_TYPES:
                        raise HTTPException(status_code=422, detail="Tipo di campo non valido")
                    cd["key"] = cd["key"] if (cd["key"] or "").startswith("c_") else "c_" + _id()
                    cd["options"] = [o.strip()[:120] for o in cd["options"] if o.strip()][:40]
                    if cd["type"] in ("tendina", "scelta_singola", "scelta_multipla") and len(cd["options"]) < 2:
                        raise HTTPException(status_code=422, detail=f"«{cd['label']}»: inserisci almeno due opzioni")
                if cd["key"] in seen:
                    continue
                seen.add(cd["key"])
                cd["cond"] = {"key": str(cd["cond"].get("key")), "value": str(cd["cond"].get("value"))} if cd.get("cond") and cd["cond"].get("key") in seen else None
                campi.append(cd)
            for k in LOCKED:
                if k not in seen:
                    raise HTTPException(status_code=422, detail="Nome e cognome non possono essere rimossi")
            upd["modulo"] = campi
        if upd:
            upd["updated_at"] = _iso()
            await db.race_events.update_one({"id": rid}, {"$set": upd})
        return await _full(await _race(user, rid))

    def _publish_errors(x: dict, ev: dict) -> list:
        e = []
        if not ev.get("nome"):
            e.append("Manca il nome dell'evento")
        if not ev.get("data_inizio"):
            e.append("Manca la data dell'evento")
        if not [q for q in x.get("quote") or [] if q.get("attiva", True)]:
            e.append("Serve almeno una quota di iscrizione attiva")
        if not [p for p in x.get("percorsi") or [] if p.get("aperto", True)]:
            e.append("Serve almeno un percorso aperto alle iscrizioni")
        return e

    @r.post("/race/events/{rid}/stato")
    async def set_stato(rid: str, body: StatoIn, user: dict = Depends(editor)):
        x = await _race(user, rid)
        if body.stato not in ("bozza", "pubblicato", "chiuso", "annullato"):
            raise HTTPException(status_code=422, detail="Stato non valido")
        if x.get("archiviato") and body.stato == "pubblicato":
            raise HTTPException(status_code=409, detail="L'evento è archiviato: ripristinalo prima di riaprire le iscrizioni")
        if body.stato == "pubblicato":
            errs = _publish_errors(x, await _event(user["org_id"], x["event_id"]))
            if await _pay(x["org_id"]) == "off" and _paid(x):
                errs.append("i pagamenti online non sono ancora disponibili, imposta solo quote gratuite (prezzo 0)")
            if errs:
                e = HTTPException(status_code=422, detail="Per pubblicare: " + "; ".join(errs))
                await _err("pubblicazione", e, x)
                raise e
        if body.stato == "bozza" and await db.race_registrations.find_one({"race_id": rid}, {"_id": 1}):
            raise HTTPException(status_code=409, detail="Ci sono già iscritti: puoi chiudere le iscrizioni, non tornare in bozza")
        await db.race_events.update_one({"id": rid}, {"$set": {"stato": body.stato, "updated_at": _iso(), **({"published_at": _iso()} if body.stato == "pubblicato" else {})}})
        await audit(user, f"race_event_{body.stato}", org_id=user["org_id"], detail=x["slug"])
        return await _full(await _race(user, rid))

    @r.get("/race/events/{rid}/qr.png")
    async def qr(rid: str, origin: Optional[str] = None, user: dict = Depends(editor)):
        import qrcode
        x = await _race(user, rid)
        url = await _pub_url(x)
        if origin and re.fullmatch(r"https://[A-Za-z0-9.-]+", origin) and url.startswith(BASE + "/"):
            url = origin + url[len(BASE):]
        buf = io.BytesIO()
        qrcode.make(url, box_size=10, border=2).save(buf, format="PNG")
        return Response(buf.getvalue(), media_type="image/png")

    # ---------------- iscritti ----------------
    @r.get("/race/registrations")
    async def registrations(race_id: Optional[str] = None, q: Optional[str] = None, stato: Optional[str] = None, percorso_id: Optional[str] = None,
                            pettorale: Optional[str] = None, bib_da: Optional[int] = None, bib_a: Optional[int] = None, sort: Optional[str] = None,
                            limit: int = 500, user: dict = Depends(editor)):
        f = {"org_id": user["org_id"]}
        pub_ids = await db.race_events.distinct("id", {"org_id": user["org_id"], "pettorali.pubblicati": True})
        num = {"$type": "number"}
        if bib_da is not None or bib_a is not None:
            num = {**({"$gte": bib_da} if bib_da is not None else {}), **({"$lte": bib_a} if bib_a is not None else {})}
        if pettorale == "mancante":
            f["pettorale"] = None
        elif pettorale in ("assegnato", "pubblicato") or bib_da is not None or bib_a is not None:
            f["pettorale"] = num
        if pettorale == "pubblicato":
            f["race_id"] = {"$in": pub_ids}
        if race_id:
            await sweep(race_id)
            f["race_id"] = race_id if pettorale != "pubblicato" or race_id in pub_ids else "-"
        if stato:
            f["stato"] = stato
        if percorso_id:
            f["percorso_id"] = percorso_id
        if q and q.strip():
            rx = {"$regex": re.escape(q.strip()[:80]), "$options": "i"}
            f["$or"] = [{"nome": rx}, {"cognome": rx}, {"email": rx}, {"numero": rx}, {"gruppo": rx}, {"ordine": rx}, {"acquirente": rx}]
            if q.strip().isdigit() and "pettorale" not in f:
                f["$or"].append({"pettorale": int(q.strip())})
        order = [("pettorale", 1 if sort == "pettorale_asc" else -1), ("cognome", 1)] if sort in ("pettorale_asc", "pettorale_desc") else [("created_at", -1)]
        if sort == "pettorale_asc" and "pettorale" not in f:
            f["pettorale"] = {"$type": "number"}  # in ordine crescente i partecipanti senza numero non vengono elencati
        rows = await db.race_registrations.find(f, {"_id": 0, "token": 0}).sort(order).to_list(min(max(limit, 1), 5000))
        for g in rows:
            g["pettorale_pubblicato"] = g.get("pettorale") is not None and g["race_id"] in pub_ids
        return {"total": await db.race_registrations.count_documents(f), "items": rows}

    @r.post("/race/registrations/{reg_id}/cancel")
    async def cancel_reg(reg_id: str, user: dict = Depends(editor)):
        reg = await db.race_registrations.find_one_and_update({"org_id": user["org_id"], "id": reg_id, "stato": {"$in": ["confermata", "in_attesa"]}},
                                                              {"$set": {"stato": "annullata", "motivo": "annullata dall'organizzatore", "annullata_at": _iso(), "annullata_da": user.get("email")},
                                                               "$unset": {"pettorale": "", "pettorale_manuale": ""}})
        if not reg:
            raise HTTPException(status_code=404, detail="Iscrizione non trovata o già annullata")
        await db.race_locks.delete_one({"_id": f"{reg['race_id']}|{_pkey(reg.get('dati') or reg, reg.get('email') or '')}"})
        await _release(f"{reg['race_id']}|event", 1)
        await _release(f"{reg['race_id']}|course|{reg['percorso_id']}", 1)
        await db.race_orders.update_one({"id": reg["order_id"]}, {"$inc": {"riserve.event": -1, f"riserve.course|{reg['percorso_id']}": -1},
                                                                  "$push": {"storico": {"at": _iso(), "da": user.get("email"), "azione": f"Annullata iscrizione {reg['numero']}"}}})
        if reg.get("pettorale") is not None:
            await _bib_log(reg["org_id"], reg["race_id"], user, "Pettorale liberato", f"Iscrizione {reg['numero']} annullata: il pettorale {reg['pettorale']} torna disponibile")
        await audit(user, "race_registration_cancelled", org_id=user["org_id"], detail=reg["numero"])
        _after(comms["touch_order"](reg["order_id"]))
        return {"ok": True}


    # ---------------- pettorali ----------------
    async def _bib_log(org_id: str, race_id: str, user: dict, azione: str, dettaglio: str = ""):
        await db.race_bib_log.insert_one({"org_id": org_id, "race_id": race_id, "at": _iso(), "da": user.get("email"), "azione": azione, "dettaglio": dettaglio})

    def _bib_cfg(x: dict) -> dict:
        c = x.get("pettorali") or {}
        modo = c.get("modo") if c.get("modo") in ("unica", "percorso") else "unica"
        keys = [(p["id"], p["nome"]) for p in x.get("percorsi") or []] if modo == "percorso" else [("evento", "Tutto l'evento")]
        serie = {k: {"nome": nome, "da": 1, "a": None, "riservati": "", "esclusi": "", **((c.get("serie") or {}).get(k) or {})} for k, nome in keys}
        return {"modo": modo, "serie": serie, "ritiro": c.get("ritiro") or "", "pubblicati": bool(c.get("pubblicati")), "pubblicati_at": c.get("pubblicati_at"),
                "generati_at": c.get("generati_at"), "invio": c.get("invio")}

    def _bib_sets(sr: dict) -> tuple:
        return parse_nums(sr.get("riservati"), "Numeri riservati"), parse_nums(sr.get("esclusi"), "Numeri esclusi")

    def _bib_key(cfg: dict, g: dict) -> str:
        return g["percorso_id"] if cfg["modo"] == "percorso" else "evento"

    def _bib_check(sr: dict, n: int) -> Optional[str]:
        ris, esc = _bib_sets(sr)
        if n in esc:
            return f"Il numero {n} è tra quelli esclusi dalla numerazione"
        if n in ris or (n >= sr["da"] and (sr["a"] is None or n <= sr["a"])):
            return None
        rng = f"da {sr['da']}" + (f" a {sr['a']}" if sr["a"] is not None else " in poi")
        return f"Il numero {n} è fuori dalla numerazione di «{sr['nome']}» ({rng}). Amplia l'intervallo oppure aggiungilo ai numeri riservati"

    async def _bib_summary(x: dict) -> dict:
        cfg = _bib_cfg(x)
        regs = await db.race_registrations.find({"race_id": x["id"], "stato": "confermata"}, {"_id": 0, "percorso_id": 1, "pettorale": 1}).to_list(200000)
        taken = {g["pettorale"] for g in regs if g.get("pettorale") is not None}
        out = []
        for k, sr in cfg["serie"].items():
            mine = [g for g in regs if _bib_key(cfg, g) == k]
            nums = sorted(g["pettorale"] for g in mine if g.get("pettorale") is not None)
            ris, esc = _bib_sets(sr)
            libera = None if sr["a"] is None else max(0, sr["a"] - sr["da"] + 1 - sum(1 for n in (ris | esc | taken) if sr["da"] <= n <= sr["a"]))
            out.append({"key": k, **sr, "iscritti": len(mine), "assegnati": len(nums), "mancanti": len(mine) - len(nums), "disponibili": libera,
                        "primo": nums[0] if nums else None, "ultimo": nums[-1] if nums else None,
                        "insufficienti": libera is not None and libera < len(mine) - len(nums)})
        allnums = sorted(taken)
        ass = len(allnums)
        return {"config": cfg, "serie": out, "stato": "pubblicati" if cfg["pubblicati"] and ass else "assegnati" if ass else "da_assegnare",
                "confermati": len(regs), "assegnati": ass, "da_assegnare": len(regs) - ass,
                "disponibili": None if any(s_["disponibili"] is None for s_ in out) else sum(s_["disponibili"] for s_ in out),
                "primo": allnums[0] if allnums else None, "ultimo": allnums[-1] if allnums else None,
                "manuali": await db.race_registrations.count_documents({"race_id": x["id"], "stato": "confermata", "pettorale_manuale": True, "pettorale": {"$type": "number"}}),
                "da_comunicare": await db.race_registrations.count_documents({"race_id": x["id"], "stato": "confermata", "pettorale": {"$type": "number"}, "$expr": {"$ne": ["$pettorale", "$pettorale_comunicato"]}}),
                "storico": await db.race_bib_log.find({"race_id": x["id"]}, {"_id": 0, "org_id": 0, "race_id": 0}).sort("at", -1).to_list(40)}

    @r.get("/race/events/{rid}/bibs")
    async def bibs(rid: str, user: dict = Depends(editor)):
        return await _bib_summary(await _race(user, rid))

    @r.put("/race/events/{rid}/bibs/config")
    async def bibs_config(rid: str, body: BibConfigIn, user: dict = Depends(editor)):
        x = await _race(user, rid)
        names = {p["id"]: p["nome"] for p in x.get("percorsi") or []} if body.modo == "percorso" else {"evento": "Tutto l'evento"}
        serie = {}
        for k, nome in names.items():
            sr = (body.serie.get(k) or BibSerieIn()).model_dump()
            if sr["a"] is not None and sr["a"] < sr["da"]:
                raise HTTPException(status_code=422, detail=f"«{nome}»: il numero finale deve essere uguale o superiore al numero iniziale")
            parse_nums(sr["riservati"], f"«{nome}» · numeri riservati")
            parse_nums(sr["esclusi"], f"«{nome}» · numeri esclusi")
            serie[k] = sr
        ks = list(serie)
        for i, a in enumerate(ks):
            for b in ks[i + 1:]:
                if serie[a]["da"] <= (serie[b]["a"] or BIB_MAX) and serie[b]["da"] <= (serie[a]["a"] or BIB_MAX):
                    raise HTTPException(status_code=422, detail=f"Le numerazioni di «{names[a]}» e «{names[b]}» si sovrappongono: indica un numero finale oppure sposta il numero iniziale")
        await db.race_events.update_one({"id": rid}, {"$set": {"pettorali.modo": body.modo, "pettorali.serie": serie, "pettorali.ritiro": body.ritiro.strip(), "updated_at": _iso()}})
        desc = "; ".join(f"{names[k]}: da {v['da']}" + (f" a {v['a']}" if v["a"] else "") for k, v in serie.items())
        await _bib_log(x["org_id"], rid, user, "Numerazione configurata", ("Numerazione unica" if body.modo == "unica" else "Numerazione per percorso") + f" · {desc}")
        return await _bib_summary(await _race(user, rid))

    @r.post("/race/events/{rid}/bibs/generate")
    async def bibs_generate(rid: str, body: BibGenIn, user: dict = Depends(editor)):
        x = await _race(user, rid)
        if body.modo == "rigenera" and not body.conferma:
            raise HTTPException(status_code=422, detail="La rigenerazione richiede una conferma esplicita")
        limit = _iso(_now() - timedelta(minutes=5))
        got = await db.race_events.update_one({"id": rid, "$or": [{"pettorali.lock": None}, {"pettorali.lock": {"$lt": limit}}]}, {"$set": {"pettorali.lock": _iso()}})
        if not got.modified_count:
            raise HTTPException(status_code=409, detail="È già in corso un'assegnazione dei pettorali per questo evento: attendi qualche secondo e riprova")
        try:
            cfg = _bib_cfg(x)
            regs = await db.race_registrations.find({"race_id": rid, "stato": "confermata"}, {"_id": 0, "id": 1, "percorso_id": 1, "pettorale": 1, "pettorale_manuale": 1}).to_list(200000)
            has = [g for g in regs if g.get("pettorale") is not None]
            if body.modo == "genera" and has:
                raise HTTPException(status_code=409, detail="I pettorali sono già stati generati: usa «Assegna pettorali mancanti» per i nuovi iscritti oppure rigenera tutto dalle impostazioni avanzate")
            if body.modo == "rigenera":
                keep = [g for g in has if body.mantieni_manuali and g.get("pettorale_manuale")]
                kept = {g["id"] for g in keep}
                targets = [g for g in regs if g["id"] not in kept]
            else:
                keep, targets = has, [g for g in regs if g.get("pettorale") is None]
            if not targets:
                raise HTTPException(status_code=409, detail="Non ci sono iscritti confermati senza pettorale" if regs else "Non ci sono ancora iscritti confermati")
            taken = {g["pettorale"] for g in keep}
            rnd, ops, now = random.SystemRandom(), [], _iso()
            for k, sr in cfg["serie"].items():
                mine = [g for g in targets if _bib_key(cfg, g) == k]
                if not mine:
                    continue
                skip = set().union(*_bib_sets(sr)) | taken
                nums, n = [], sr["da"]
                while len(nums) < len(mine) and (sr["a"] is None or n <= sr["a"]) and n <= BIB_MAX:
                    if n not in skip:
                        nums.append(n)
                    n += 1
                if len(nums) < len(mine):
                    raise HTTPException(status_code=409, detail=f"Numeri insufficienti per «{sr['nome']}»: servono {len(mine)} pettorali ma ne restano {len(nums)}. Amplia l'intervallo in «Configura numerazione»")
                rnd.shuffle(nums)  # distribuzione casuale: nessun legame con ordine di iscrizione, alfabetico o tempo dichiarato
                taken.update(nums)
                ops += [UpdateOne({"id": g["id"], "race_id": rid}, {"$set": {"pettorale": num, "pettorale_manuale": False, "pettorale_at": now}}) for g, num in zip(mine, nums)]
            orphan = [g for g in targets if _bib_key(cfg, g) not in cfg["serie"]]
            if orphan:
                raise HTTPException(status_code=409, detail="Alcuni iscritti appartengono a un percorso non più presente: controlla i percorsi dell'evento")
            if body.modo == "rigenera":
                await db.race_registrations.update_many({"race_id": rid, "id": {"$in": [g["id"] for g in targets]}}, {"$unset": {"pettorale": ""}})
            await db.race_registrations.bulk_write(ops, ordered=False)
            await db.race_events.update_one({"id": rid}, {"$set": {"pettorali.generati_at": now}})
            lab = {"genera": "Pettorali generati", "mancanti": "Pettorali mancanti assegnati", "rigenera": "Pettorali rigenerati"}[body.modo]
            await _bib_log(x["org_id"], rid, user, lab, f"{len(ops)} partecipanti, assegnazione casuale" + (f" · {len(keep)} pettorali manuali mantenuti" if body.modo == "rigenera" and keep else ""))
            await audit(user, "race_bibs_" + body.modo, org_id=x["org_id"], detail=f"{len(ops)} pettorali")
        finally:
            await db.race_events.update_one({"id": rid}, {"$set": {"pettorali.lock": None}})
        return {"assegnati_ora": len(ops), **(await _bib_summary(await _race(user, rid)))}

    @r.put("/race/registrations/{reg_id}/bib")
    async def bib_set(reg_id: str, body: BibSetIn, user: dict = Depends(editor)):
        g = await db.race_registrations.find_one({"org_id": user["org_id"], "id": reg_id}, {"_id": 0})
        if not g:
            raise HTTPException(status_code=404, detail="Iscrizione non trovata")
        x = await _race(user, g["race_id"])
        who, old, n = f"{g['nome']} {g['cognome']}", g.get("pettorale"), body.pettorale
        warn = "I pettorali sono già pubblicati: se hai inviato la comunicazione, avvisa il partecipante del nuovo numero." if (x.get("pettorali") or {}).get("pubblicati") else None
        if n is None:
            await db.race_registrations.update_one({"id": reg_id}, {"$unset": {"pettorale": "", "pettorale_manuale": ""}})
            if old is not None:
                await _bib_log(x["org_id"], x["id"], user, "Pettorale rimosso", f"{who}: rimosso il {old}")
            return {"ok": True, "pettorale": None, "avviso": warn}
        if g["stato"] != "confermata":
            raise HTTPException(status_code=409, detail="Il pettorale si può assegnare solo a un'iscrizione confermata")
        if n == old:
            return {"ok": True, "pettorale": n, "avviso": None}
        cfg = _bib_cfg(x)
        sr = cfg["serie"].get(_bib_key(cfg, g))
        why = _bib_check(sr, n) if sr else "Il percorso di questo iscritto non è più presente nell'evento"
        h = await db.race_registrations.find_one({"race_id": x["id"], "pettorale": n, "id": {"$ne": reg_id}}, {"_id": 0})
        if why and not h:
            raise HTTPException(status_code=422, detail=why)
        st = {"pettorale_manuale": True, "pettorale_at": _iso()}
        if h:
            hwho = f"{h['nome']} {h['cognome']}"
            hsr = cfg["serie"].get(_bib_key(cfg, h))
            can = old is not None and not why and h["stato"] == "confermata" and bool(hsr) and _bib_check(hsr, old) is None
            if not body.scambia or not can:
                msg = f"Il pettorale {n} è già assegnato a {hwho}." + ("" if can else " Lo scambio non è possibile: " + ("questo partecipante non ha ancora un numero da cedere." if old is None else "i due partecipanti hanno numerazioni diverse."))
                raise HTTPException(status_code=409, detail={"message": msg, "holder": {"id": h["id"], "nome": h["nome"], "cognome": h["cognome"], "pettorale": n, "percorso": h.get("percorso")}, "can_swap": can})
            await db.race_registrations.update_one({"id": h["id"]}, {"$unset": {"pettorale": ""}})
            await db.race_registrations.update_one({"id": reg_id}, {"$set": {"pettorale": n, **st}})
            await db.race_registrations.update_one({"id": h["id"]}, {"$set": {"pettorale": old, **st}})
            await _bib_log(x["org_id"], x["id"], user, "Pettorali scambiati", f"{who}: {old} → {n} · {hwho}: {n} → {old}")
            return {"ok": True, "pettorale": n, "scambiato_con": hwho, "avviso": warn}
        try:
            await db.race_registrations.update_one({"id": reg_id}, {"$set": {"pettorale": n, **st}})
        except DuplicateKeyError:
            raise HTTPException(status_code=409, detail=f"Il pettorale {n} è appena stato assegnato a un altro partecipante")
        ris = n in _bib_sets(sr)[0]
        await _bib_log(x["org_id"], x["id"], user, "Pettorale modificato" if old is not None else "Pettorale assegnato a mano",
                       f"{who}: {old if old is not None else 'nessuno'} → {n}" + (" (numero riservato)" if ris else ""))
        return {"ok": True, "pettorale": n, "avviso": warn}

    @r.post("/race/events/{rid}/bibs/publish")
    async def bibs_publish(rid: str, body: BibPublishIn, user: dict = Depends(editor)):
        x = await _race(user, rid)
        if body.pubblica and not await db.race_registrations.count_documents({"race_id": rid, "stato": "confermata", "pettorale": {"$type": "number"}}):
            raise HTTPException(status_code=409, detail="Non ci sono pettorali da pubblicare: genera prima i pettorali")
        await db.race_events.update_one({"id": rid}, {"$set": {"pettorali.pubblicati": body.pubblica, "pettorali.pubblicati_at": _iso() if body.pubblica else None}})
        await _bib_log(x["org_id"], rid, user, "Pettorali pubblicati" if body.pubblica else "Pubblicazione ritirata", "I partecipanti vedono il proprio numero nella pagina dell'iscrizione" if body.pubblica else "I numeri non sono più visibili ai partecipanti")
        await audit(user, "race_bibs_pubblicati" if body.pubblica else "race_bibs_nascosti", org_id=x["org_id"])
        return await _bib_summary(await _race(user, rid))

    async def _bib_send(x: dict, ev: dict, orders: dict, user: dict):
        sent = skipped = 0
        ritiro = (x.get("pettorali") or {}).get("ritiro") or ""
        for oid, regs in orders.items():
            try:
                o = await db.race_orders.find_one({"id": oid}, {"_id": 0, "buyer": 1, "token": 1, "numero": 1})
                to = ((o or {}).get("buyer") or {}).get("email") or ""
                rows = "".join(f"<tr><td style='padding:8px 0;border-bottom:1px solid #eee'><b>{escape(g['nome'])} {escape(g['cognome'])}</b><br><span style='color:#64748b;font-size:13px'>{escape(g['percorso'])} · codice {escape(g['numero'])}</span></td>"
                               f"<td style='padding:8px 0;border-bottom:1px solid #eee;text-align:right;font-size:22px;font-weight:bold'>{g['pettorale']}</td></tr>" for g in regs)
                ourl = await _order_url(x, o["token"])
                html = ("<div style='font-family:Arial,sans-serif;max-width:560px;margin:auto;background:#fff;color:#0f172a'>"
                        f"<h2 style='margin:8px 0'>Il tuo pettorale per {escape(ev.get('nome') or '')}</h2><p>Ciao {escape(o['buyer'].get('nome') or '')}, ecco i numeri di pettorale assegnati.</p>"
                        f"<table style='width:100%;border-collapse:collapse;font-size:14px'>{rows}</table>"
                        + (f"<h3 style='margin:20px 0 6px'>Ritiro del pettorale</h3><p style='white-space:pre-line'>{escape(ritiro)}</p>" if ritiro else "")
                        + f"<p style='margin:20px 0'><a href='{ourl}' style='background:{escape(x.get('colore') or '#0ea5a4')};color:#fff;padding:10px 18px;border-radius:8px;text-decoration:none'>Vedi la tua iscrizione</a></p>"
                        f"<p style='font-size:12px;color:#94a3b8'>Ordine {escape(o['numero'])} · Iscrizioni gestite con CRMEvent Race</p></div>")
                mid = None if x.get("demo") or not to or await _demo_org(x["org_id"]) else await send_email(to=to, subject=f"Il tuo pettorale – {ev.get('nome')}", html=html + await _sp_html(x, "email_pettorale"))
                sent, skipped = sent + (1 if mid else 0), skipped + (0 if mid else 1)
                for g in regs:
                    await db.race_registrations.update_one({"id": g["id"]}, {"$set": {"pettorale_comunicato": g["pettorale"], "pettorale_comunicato_at": _iso()}})
            except Exception as e:
                skipped += 1
                log.warning("race bib mail failed: %s", type(e).__name__)
            await db.race_events.update_one({"id": x["id"]}, {"$set": {"pettorali.invio.inviate": sent, "pettorali.invio.non_spedite": skipped}})
        await db.race_events.update_one({"id": x["id"]}, {"$set": {"pettorali.invio.stato": "completato", "pettorali.invio.fine": _iso()}})
        await _bib_log(x["org_id"], x["id"], user, "Comunicazione pettorali inviata", f"{sent} email inviate" + (f", {skipped} non spedite (indirizzi di prova o mancanti)" if skipped else ""))

    @r.post("/race/events/{rid}/bibs/notify")
    async def bibs_notify(rid: str, user: dict = Depends(editor)):
        x = await _race(user, rid)
        c = x.get("pettorali") or {}
        if not c.get("pubblicati"):
            raise HTTPException(status_code=409, detail="Pubblica i pettorali prima di inviare la comunicazione")
        if (c.get("invio") or {}).get("stato") == "in_corso" and (c["invio"].get("inizio") or "") > _iso(_now() - timedelta(minutes=30)):
            raise HTTPException(status_code=409, detail="Un invio è già in corso")
        orders = {}
        async for g in db.race_registrations.find({"race_id": rid, "stato": "confermata", "pettorale": {"$type": "number"}, "$expr": {"$ne": ["$pettorale", "$pettorale_comunicato"]}}, {"_id": 0}).sort("pettorale", 1):
            orders.setdefault(g["order_id"], []).append(g)
        if not orders:
            raise HTTPException(status_code=409, detail="Tutti i partecipanti hanno già ricevuto il proprio numero di pettorale")
        await db.race_events.update_one({"id": rid}, {"$set": {"pettorali.invio": {"stato": "in_corso", "inizio": _iso(), "totale": len(orders), "inviate": 0, "non_spedite": 0}}})
        asyncio.create_task(_bib_send(x, await _event(x["org_id"], x["event_id"]), orders, user))
        return {"ok": True, "ordini": len(orders)}

    @r.get("/race/events/{rid}/bibs/export")
    async def bibs_export(rid: str, formato: str = "xlsx", stato: str = "confermata", user: dict = Depends(editor)):
        x = await _race(user, rid)
        f = {"race_id": rid, **({"stato": stato} if stato in ("confermata", "in_attesa", "annullata") else {})}
        regs = await db.race_registrations.find(f, {"_id": 0}).to_list(200000)
        regs.sort(key=lambda g: (g.get("pettorale") is None, g.get("pettorale") or 0, g["cognome"].lower(), g["nome"].lower()))
        tempo = next((c["key"] for c in x.get("modulo") or [] if "tempo" in (c.get("label") or "").lower()), None)
        st = {"confermata": "Confermata", "in_attesa": "In attesa di pagamento", "annullata": "Annullata"}
        head = ["Pettorale", "Nome", "Cognome", "Data di nascita", "Sesso", "Percorso", "Categoria", "Società sportiva", "Gruppo", "Tempo dichiarato", "Codice iscrizione", "Numero ordine", "Stato iscrizione"]
        def row(g):
            d = g.get("dati") or {}
            dn = d.get("data_nascita") or ""
            return [g.get("pettorale") if g.get("pettorale") is not None else "", g["nome"], g["cognome"], f"{dn[8:10]}/{dn[5:7]}/{dn[:4]}" if len(dn) == 10 else dn,
                    d.get("genere") or "", g.get("percorso") or "", g.get("categoria") or "", d.get("societa") or "", g.get("gruppo") or "", (d.get(tempo) if tempo else "") or "",
                    g["numero"], g.get("ordine") or "", st.get(g["stato"], g["stato"])]
        name = f"pettorali-{x['slug']}"
        if formato == "csv":
            buf = io.StringIO()
            w = csv.writer(buf, delimiter=";")
            w.writerow(head)
            w.writerows(row(g) for g in regs)
            return Response(content=("\ufeff" + buf.getvalue()).encode("utf-8"), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}.csv"'})
        from openpyxl import Workbook
        wb = Workbook(write_only=True)
        ws = wb.create_sheet("Pettorali")
        ws.append(head)
        for g in regs:
            ws.append(row(g))
        out = io.BytesIO()
        wb.save(out)
        return Response(content=out.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="{name}.xlsx"'})

    # ---------------- pagina pubblica ----------------
    async def _pub_race(slug: str, by_id: bool = False) -> dict:
        # vecchi indirizzi /iscrizioni/{slug}: univoci perché vince l'evento che aveva quello slug per primo
        if by_id:
            x = await db.race_events.find_one({"id": slug}, {"_id": 0})
        else:  # vecchi indirizzi /iscrizioni/{slug}: validi solo se lo slug identifica un'unica organizzazione
            xs = [e for e in await db.race_events.find({"slug": slug}, {"_id": 0}).sort("created_at", 1).to_list(50) if e.get("stato") != "bozza" and (await svc(e["org_id"]))["active"]]
            if len({e["org_id"] for e in xs}) > 1:
                raise HTTPException(status_code=404, detail="Questo indirizzo non è più univoco: usa il collegamento completo fornito dall'organizzatore")
            x = xs[0] if xs else None
        if not x or x.get("stato") == "bozza" or not (await svc(x["org_id"]))["active"]:
            raise HTTPException(status_code=404, detail="Pagina di iscrizione non trovata")
        return x

    async def _public(x: dict, brand: bool = True) -> dict:
        await sweep(x["id"])
        pay = await _pay(x["org_id"])
        ev, used = await _event(x["org_id"], x["event_id"]), await _used(x["id"])
        org = await db.organizations.find_one({"id": x["org_id"]}, {"_id": 0, "nome": 1}) or {}
        ok, why = _open_state(x, used)
        av = _avail(x, used)
        sh, tr = await shop["public"](x), await routes["infos"]([p.get("track_id") for p in x.get("percorsi") or []])
        return {**(await site["branding"](x) if brand else {}), "race_id": x["id"], "links": {k: v for k, v in (await _links(x)).items() if k.startswith("path")}, **{k: x.get(k) for k in COLORS[1:]}, "sottotitolo": x.get("sottotitolo"),
                "apertura": (x.get("iscrizioni") or {}).get("apertura"), "prodotti": sh["prodotti"], "slug": x["slug"], "race_id": x["id"], "aperte": ok, "motivo": why, "prova": pay == "simulazione" and _paid(x), "pagamenti_online": pay != "off", "demo": bool(x.get("demo")),
                "evento": {**{k: ev.get(k) for k in EVENT_FIELDS if k != "logo_url"}, "logo_url": await deps["logo_url"](x["org_id"], ev) if ev.get("logo_url") else None},
                "cover_url": x.get("cover_url"), "colore": x.get("colore"), "descrizione": x.get("descrizione"), "regolamento_url": x.get("regolamento_url"),
                "organizzatore": {"nome": (x.get("contatti") or {}).get("nome") or org.get("nome"), "email": (x.get("contatti") or {}).get("email"), "telefono": (x.get("contatti") or {}).get("telefono")},
                "iscrizioni": {k: (x.get("iscrizioni") or {}).get(k) for k in ("multipla", "max_per_ordine", "gruppi", "chiusura", "hold_minuti")},
                "disponibilita": {"disponibili": av["disponibili"], "percento": av["percento"]},
                "percorsi": [{**{k: p.get(k) for k in ("id", "nome", "distanza_km", "dislivello_m", "partenza", "competitivo", "eta_min", "eta_max", "categorie", "tipologia", "descrizione", "luogo_partenza", "luogo_arrivo", "tempo_max",
                                               "dislivello_neg_m", "alt_min_m", "alt_max_m", "terreno", "immagine_url", "profilo_url", "link")}, "gpx": tr.get(p.get("track_id")),
                              "disponibili": av["percorsi"][p["id"]]["disponibili"]} for p in x.get("percorsi") or [] if p.get("aperto", True)],
                "quote": [{**{k: q.get(k) for k in ("id", "nome", "descrizione", "percorso_id", "categoria_id", "tipo", "persone", "eta_min", "eta_max")},
                           **tier_state(q, used.get(f"price|{q['id']}", 0)), "inclusi": sh["inclusi"].get(q["id"]) or []} for q in x.get("quote") or [] if q.get("attiva", True) and (pay != "off" or not _q_paid(q))],
                "modulo": [c for c in x.get("modulo") or [] if c.get("enabled")]}

    @r.get("/public/race/host/{sub}")
    async def public_by_host(sub: str):
        x = await db.race_events.find_one({"sottodominio": sub.strip().lower()}, {"_id": 0})
        if not x or x.get("stato") == "bozza" or not (await svc(x["org_id"]))["active"]:
            raise HTTPException(status_code=404, detail="Pagina di iscrizione non trovata")
        return await _public(x)

    @r.get("/public/race/{slug}")
    async def public_page(slug: str):
        return await _public(await _pub_race(slug))

    @r.get("/public/race/id/{rid}")
    async def public_by_id(rid: str, anteprima: Optional[str] = None):
        """Pagina iscrizioni per identificativo dell'evento. Con il codice di anteprima mostra anche le bozze, senza poter iscrivere nessuno."""
        x = await db.race_events.find_one({"id": rid}, {"_id": 0})
        if x and anteprima and secrets.compare_digest(anteprima, (x.get("sito") or {}).get("preview_token") or "-") and ((await svc(x["org_id"]))["active"] or (await web_svc(x["org_id"]))["active"]):
            pub = await _public(x)  # in anteprima il modulo si vede per intero; l'invio è disattivato nella pagina e le bozze non accettano ordini
            return {**pub, "anteprima": True, "aperte": bool(pub["quote"] and pub["percorsi"]), "motivo": "Anteprima: aggiungi almeno un percorso aperto e una quota attiva per vedere il modulo"}
        return await _public(await _pub_race(rid, True))

    @r.post("/public/race/id/{rid}/orders")
    async def create_order_by_id(rid: str, body: OrderIn):
        return await create_order(rid, body, True)

    def _clean_person(x: dict, raw: dict, first: bool, need_dob: bool) -> dict:
        out = {}
        vals = {k: (v.strip() if isinstance(v, str) else v) for k, v in (raw or {}).items()}
        for c in x.get("modulo") or []:
            if not c.get("enabled"):
                continue
            k, v = c["key"], vals.get(c["key"])
            if c.get("cond") and str(vals.get(c["cond"]["key"]) or "") != c["cond"]["value"]:
                continue
            req = c.get("required") or (k == "data_nascita" and need_dob)
            if k in ("email", "cellulare") and not first:
                req = False
            if c["type"] == "checkbox":
                v = bool(v)
                if req and not v:
                    raise HTTPException(status_code=422, detail=f"«{c['label']}» è obbligatorio")
            elif c["type"] == "scelta_multipla":
                v = [o for o in (v or []) if o in c.get("options", [])] if isinstance(v, list) else []
                if req and not v:
                    raise HTTPException(status_code=422, detail=f"«{c['label']}» è obbligatorio")
            else:
                v = "" if v is None else str(v)[:300]
                if req and not v:
                    raise HTTPException(status_code=422, detail=f"«{c['label']}» è obbligatorio")
                if v and c["type"] in ("tendina", "scelta_singola") and v not in c.get("options", []):
                    raise HTTPException(status_code=422, detail=f"«{c['label']}»: scelta non valida")
                if v and c["type"] == "data" and _age(v, _today()) is None:
                    raise HTTPException(status_code=422, detail=f"«{c['label']}»: data non valida")
                if v and c["type"] == "numero" and not re.fullmatch(r"-?\d+([.,]\d+)?", v):
                    raise HTTPException(status_code=422, detail=f"«{c['label']}»: inserisci un numero")
                if v and k == "email" and not EMAIL_RE.match(v):
                    raise HTTPException(status_code=422, detail="Indirizzo email non valido")
            out[k] = v
        if need_dob and not out.get("data_nascita"):
            raise HTTPException(status_code=422, detail="Per questa quota serve la data di nascita di ogni partecipante")
        return out

    async def _sp_html(x: dict, canale: str) -> str:
        """Loghi degli sponsor di questo evento autorizzati per il canale email indicato."""
        base = (os.environ.get("FRONTEND_URL") or app_url).rstrip("/")
        sp = await hub["live"](x["org_id"], x["event_id"], x, {canale})
        cells = "".join(f"<img src='{escape(base + p['logo_url'] if p['logo_url'].startswith('/') else p['logo_url'])}' alt='{escape(p['nome'])}' style='max-height:36px;margin:0 8px'>" if p.get("logo_url")
                        else f"<span style='margin:0 8px;font-weight:bold'>{escape(p['nome'])}</span>" for p in sp[:8])
        return f"<div style='font-family:Arial,sans-serif;max-width:560px;margin:auto;text-align:center;padding:14px 0;border-top:1px solid #eee;font-size:12px;color:#64748b'>Con il sostegno di<br><br>{cells}</div>" if cells else ""

    async def _mail(x: dict, ev: dict, o: dict, regs: list):
        to = (o["buyer"].get("email") or "").strip()
        if not to or x.get("demo") or await _demo_org(x["org_id"]):
            return
        ourl = await _order_url(x, o["token"])
        logo = await deps["logo_url"](x["org_id"], ev) if ev.get("logo_url") else None
        rows = "".join(f"<tr><td style='padding:6px 0;border-bottom:1px solid #eee'>{escape(g['nome'])} {escape(g['cognome'])}</td>"
                       f"<td style='padding:6px 0;border-bottom:1px solid #eee'>{escape(g['percorso'])}</td>"
                       f"<td style='padding:6px 0;border-bottom:1px solid #eee;text-align:right'>Codice {escape(g['numero'])}</td></tr>" for g in regs)
        prova = "<p style='background:#fef3c7;padding:10px;border-radius:8px;font-size:13px'><b>Iscrizione di prova:</b> nessun pagamento reale è stato effettuato.</p>" if o.get("simulato") else ""
        html = ("<div style='font-family:Arial,sans-serif;max-width:560px;margin:auto;background:#fff;color:#0f172a'>"
                + (f"<div style='text-align:center;padding:16px;background:#fff'><img src='{escape(logo)}' alt='' style='max-height:80px'></div>" if logo else "")
                + f"<h2 style='margin:8px 0'>Iscrizione confermata</h2><p>Ciao {escape(o['buyer'].get('nome') or '')}, la tua iscrizione a <b>{escape(ev.get('nome') or '')}</b> è confermata.</p>{prova}"
                f"<p style='font-size:13px;color:#475569'>Ordine {escape(o['numero'])} · Totale {o['totale']:.2f} €</p>"
                f"<table style='width:100%;border-collapse:collapse;font-size:14px'>{rows}</table>"
                + ("<h3 style='margin:18px 0 4px;font-size:15px'>Prodotti e servizi</h3><table style='width:100%;border-collapse:collapse;font-size:14px'>" + "".join(
                    f"<tr><td style='padding:6px 0;border-bottom:1px solid #eee'>{ln['quantita']} × {escape(ln['nome'])}{' · ' + escape(ln['variante']) if ln.get('variante') else ''}"
                    f"{' (' + escape(ln['partecipante']) + ')' if ln.get('partecipante') else ''}</td><td style='padding:6px 0;border-bottom:1px solid #eee;text-align:right'>"
                    + ("incluso" if ln.get("incluso") else f"{ln['totale']:.2f} €") + "</td></tr>" for ln in o["prodotti"]) + "</table>" if o.get("prodotti") else "")
                + f"<p style='margin:20px 0'><a href='{ourl}' style='background:{escape(x.get('colore') or '#0ea5a4')};color:#fff;padding:10px 18px;border-radius:8px;text-decoration:none'>Vedi la tua iscrizione</a></p>"
                f"<p style='font-size:12px;color:#94a3b8'>Iscrizioni gestite con CRMEvent Race</p></div>")
        try:
            mid = await send_email(to=to, subject=f"Iscrizione confermata – {ev.get('nome')}", html=html + await _sp_html(x, "email_conferma"))
            await db.race_orders.update_one({"id": o["id"]}, {"$push": {"storico": {"at": _iso(), "azione": "Email di conferma inviata" if mid else "Email di conferma non spedita (indirizzo di prova)"}}})
        except Exception as e:  # la conferma resta valida anche se l'email non parte
            log.warning("race confirm mail failed: %s", e)

    async def _confirm(x: dict, o: dict, metodo: str):
        res = await db.race_orders.find_one_and_update({"id": o["id"], "stato": "in_attesa"},
                                                       {"$set": {"stato": "confermato", "pagamento.stato": "pagato" if o["totale"] > 0 else "non_dovuto", "pagamento.metodo": metodo,
                                                                 "confermato_at": _iso(), "hold_expires_at": None, "updated_at": _iso()},
                                                        "$push": {"storico": {"at": _iso(), "azione": f"Ordine confermato ({metodo})"}}}, return_document=ReturnDocument.AFTER)
        if not res:
            return None
        await db.race_registrations.update_many({"order_id": o["id"], "stato": "in_attesa"},
                                                {"$set": {"stato": "confermata", "pagamento": "pagato" if o["totale"] > 0 else "non_dovuto", "confermata_at": _iso()}})
        regs = await db.race_registrations.find({"order_id": o["id"]}, {"_id": 0}).to_list(500)
        await _mail(x, await _event(x["org_id"], x["event_id"]), res, regs)
        _after(comms["touch_order"](o["id"]))
        return res

    @r.post("/public/race/{slug}/orders")
    async def create_order(slug: str, body: OrderIn, by_id: bool = False):
        x = await _pub_race(slug, by_id)
        try:
            return await _create_order(x, body)
        except HTTPException as e:
            await _err("iscrizione", e, x)
            raise
        except Exception as e:
            await _err("api", e, x)
            raise

    async def _create_order(x: dict, body: OrderIn):
        await sweep(x["id"])
        used = await _used(x["id"])
        ok, why = _open_state(x, used)
        if not ok:
            raise HTTPException(status_code=409, detail=why)
        ev, isc = await _event(x["org_id"], x["event_id"]), x.get("iscrizioni") or {}
        buyer = {k: str(body.buyer.get(k) or "").strip()[:160] for k in ("nome", "cognome", "email", "cellulare")}
        if not buyer["nome"] or not buyer["cognome"] or not EMAIL_RE.match(buyer["email"]):
            raise HTTPException(status_code=422, detail="Inserisci nome, cognome e un'email valida di chi effettua l'iscrizione")
        if not body.consents.get("privacy") or not body.consents.get("regolamento"):
            raise HTTPException(status_code=422, detail="Per iscriverti devi accettare l'informativa privacy e il regolamento")
        quote, percorsi = {q["id"]: q for q in x.get("quote") or [] if q.get("attiva", True)}, {p["id"]: p for p in x.get("percorsi") or [] if p.get("aperto", True)}
        people, lines, totale, need, minors, first = [], [], 0.0, {}, 0, True
        for it in body.items:
            q = quote.get(it.quota_id)
            p = percorsi.get((q or {}).get("percorso_id"))
            if not q or not p:
                raise HTTPException(status_code=409, detail="Una delle quote scelte non è più disponibile: aggiorna la pagina")
            units, rest = divmod(len(it.partecipanti), q["persone"])
            if rest or not units:
                raise HTTPException(status_code=422, detail=f"«{q['nome']}» richiede i dati di {q['persone']} partecipanti")
            cats = {c["id"] for c in p.get("categorie") or []}
            cat = it.categoria_id or q.get("categoria_id")
            if cats and cat not in cats:
                raise HTTPException(status_code=422, detail=f"Scegli la categoria per «{p['nome']}»")
            if q.get("categoria_id") and cat != q["categoria_id"]:
                raise HTTPException(status_code=422, detail=f"«{q['nome']}» è riservata a un'altra categoria")
            ts = tier_state(q, used.get(f"price|{q['id']}", 0))
            lo = max([v for v in (q.get("eta_min"), p.get("eta_min")) if v is not None], default=None)
            hi = min([v for v in (q.get("eta_max"), p.get("eta_max")) if v is not None], default=None)
            limited = q["tipo"] == "singola" and (lo is not None or hi is not None)
            for raw in it.partecipanti:
                dati = _clean_person(x, raw, first, limited)
                first = False
                age = _age(dati.get("data_nascita") or "", ev.get("data_inizio"))
                if limited and age is not None and ((lo is not None and age < lo) or (hi is not None and age > hi)):
                    raise HTTPException(status_code=422, detail=f"{dati['nome']} {dati['cognome']}: «{q['nome']}» è riservata a partecipanti "
                                        + (f"da {lo} a {hi} anni" if lo is not None and hi is not None else f"da {lo} anni in su" if lo is not None else f"fino a {hi} anni"))
                minors += 1 if age is not None and age < 18 else 0
                people.append({"dati": dati, "quota": q, "percorso": p, "categoria_id": cat if cats else None, "importo": round(ts["prezzo"] / q["persone"], 2), "minore": age is not None and age < 18})
            lines.append({"quota_id": q["id"], "nome": q["nome"], "percorso": p["nome"], "quantita": units, "persone": q["persone"], "prezzo": ts["prezzo"], "fascia": ts["index"], "totale": round(ts["prezzo"] * units, 2)})
            totale += ts["prezzo"] * units
            need[f"price|{q['id']}"] = need.get(f"price|{q['id']}", 0) + units
            need[f"course|{p['id']}"] = need.get(f"course|{p['id']}", 0) + len(it.partecipanti)
        n = len(people)
        if not isc.get("multipla", True) and n > 1 and not (len(body.items) == 1 and quote[body.items[0].quota_id]["tipo"] == "pacchetto" and n == quote[body.items[0].quota_id]["persone"]):
            raise HTTPException(status_code=422, detail="Per questo evento è possibile iscrivere una persona alla volta")
        if n > max(isc.get("max_per_ordine") or 10, max(q["persone"] for q in quote.values())):
            raise HTTPException(status_code=422, detail=f"Puoi iscrivere al massimo {isc.get('max_per_ordine') or 10} persone per volta")
        if minors and not body.consents.get("minori"):
            raise HTTPException(status_code=422, detail="Per i partecipanti minorenni serve la dichiarazione del genitore o tutore")
        plines, pneed, pcaps, plabels = await shop["cart"](x, body, people)
        need.update(pneed)
        if await _pay(x["org_id"]) != "simulazione" and any(_q_paid(quote[it.quota_id]) for it in body.items):
            raise HTTPException(status_code=409, detail="Le iscrizioni a pagamento non sono ancora disponibili per questo evento")
        keys = [_pkey(pp["dati"], buyer["email"]) for pp in people]
        twice = next((pp for pp, k in zip(people, keys) if keys.count(k) > 1), None)
        if twice:
            raise HTTPException(status_code=422, detail=f"{twice['dati']['nome']} {twice['dati']['cognome']} compare due volte in questa iscrizione")
        oid, locked = uuid.uuid4().hex, []
        for pp, k in zip(people, keys):
            try:
                await db.race_locks.insert_one({"_id": f"{x['id']}|{k}", "race_id": x["id"], "order_id": oid, "at": _iso()})
                locked.append(k)
            except DuplicateKeyError:
                await db.race_locks.delete_many({"order_id": oid})
                other = await db.race_orders.find_one({"id": (await db.race_locks.find_one({"_id": f"{x['id']}|{k}"}) or {}).get("order_id")}, {"_id": 0})
                if other and other["stato"] == "in_attesa" and other["buyer"]["email"].lower() == buyer["email"].lower() and sorted(other.get("chiavi") or []) == sorted(keys):
                    return {"token": other["token"], "stato": other["stato"], "totale": other["totale"], "da_pagare": other["totale"] > 0, "ripreso": True}
                raise HTTPException(status_code=409, detail=f"{pp['dati']['nome']} {pp['dati']['cognome']} risulta già iscritto a questo evento"
                                    + (" con un pagamento ancora in corso" if other and other["stato"] == "in_attesa" else ""))
        need["event"] = n
        caps = {"event": isc.get("max_totale"), **{f"course|{pid}": pp.get("max") for pid, pp in percorsi.items()}, **pcaps}
        done, got = [], {}
        for key, qty in need.items():
            got[key] = await _reserve(f"{x['id']}|{key}", qty, caps.get(key))
            if got[key] is None:
                for k2, q2 in done:
                    await _release(f"{x['id']}|{k2}", q2)
                await db.race_locks.delete_many({"order_id": oid})
                raise HTTPException(status_code=409, detail=f"«{plabels[key]}» non è più disponibile nella quantità richiesta: riduci la quantità o scegli un'altra variante" if key in plabels
                                    else "Posti esauriti: non ci sono abbastanza posti disponibili per questa iscrizione")
            done.append((key, qty))
        # prezzo definitivo: fascia calcolata sul numero progressivo assegnato dalla prenotazione atomica (corretto anche con iscrizioni contemporanee)
        totale = 0.0
        for ln in lines:
            q = quote[ln["quota_id"]]
            ts = tier_state(q, got[f"price|{q['id']}"] - need[f"price|{q['id']}"])
            ln.update(prezzo=ts["prezzo"], fascia=ts["index"], totale=round(ts["prezzo"] * ln["quantita"], 2))
            totale += ln["totale"]
        for pp in people:
            pp["importo"] = round(next(ln["prezzo"] for ln in lines if ln["quota_id"] == pp["quota"]["id"]) / pp["quota"]["persone"], 2)
        quote_tot = round(totale, 2)
        rids = [uuid.uuid4().hex for _ in people]
        for ln in plines:
            i = ln.pop("reg_index")
            ln["reg_id"] = rids[i] if i is not None else None
            ln["partecipante"] = f"{people[i]['dati']['nome']} {people[i]['dati']['cognome']}" if i is not None else None
        prod_tot = round(sum(ln["totale"] for ln in plines if ln["tipo"] != "servizio"), 2)
        serv_tot = round(sum(ln["totale"] for ln in plines if ln["tipo"] == "servizio"), 2)
        totale = round(quote_tot + prod_tot + serv_tot, 2)
        seq = (await db.race_counters.find_one_and_update({"_id": f"{x['id']}|seq"}, {"$inc": {"used": n}}, upsert=True, return_document=ReturnDocument.AFTER))["used"] - n
        o = {"id": oid, "chiavi": keys, "org_id": x["org_id"], "race_id": x["id"], "numero": f"{x['slug'][:3].upper()}-{secrets.token_hex(3).upper()}", "token": secrets.token_urlsafe(24),
             "buyer": buyer, "gruppo": (body.gruppo or "").strip() or None if isc.get("gruppi") else None, "righe": lines, "prodotti": plines, "partecipanti": n, "totale": totale, "valuta": "EUR",
             "totali": {"iscrizioni": quote_tot, "prodotti": prod_tot, "servizi": serv_tot, "sconti": 0.0, "commissioni": 0.0, "totale": totale},
             "stato": "in_attesa", "simulato": totale > 0, "riserve": need,
             "pagamento": {"stato": "in_attesa" if totale > 0 else "non_dovuto", "metodo": None, "provider": None, "provider_ref": None, "commissione": None, "rimborsato": 0.0, "commissioni_previste": await shop["expected_fees"](quote_tot, round(prod_tot + serv_tot, 2)),
                           "commissioni_a_carico": (x.get("pagamenti") or {}).get("commissioni_a_carico")},
             "consensi": {"privacy": True, "regolamento": True, "marketing": bool(body.consents.get("marketing")), "minori": bool(body.consents.get("minori")), "at": _iso()},
             "hold_expires_at": _iso(_now() + timedelta(minutes=isc.get("hold_minuti") or 15)), "storico": [{"at": _iso(), "azione": "Ordine creato"}], "created_at": _iso(), "updated_at": _iso()}
        await db.race_orders.insert_one({**o})
        await db.race_registrations.insert_many([{
            "id": rids[i], "org_id": x["org_id"], "race_id": x["id"], "event_id": x["event_id"], "order_id": oid, "ordine": o["numero"], "numero": f"{seq + i + 1:05d}",
            "nome": pp["dati"]["nome"], "cognome": pp["dati"]["cognome"], "email": pp["dati"].get("email") or (buyer["email"] if i == 0 else ""), "cellulare": pp["dati"].get("cellulare") or "",
            "dati": pp["dati"], "percorso_id": pp["percorso"]["id"], "percorso": pp["percorso"]["nome"], "categoria_id": pp["categoria_id"],
            "categoria": next((c["nome"] for c in pp["percorso"].get("categorie") or [] if c["id"] == pp["categoria_id"]), None),
            "quota_id": pp["quota"]["id"], "quota": pp["quota"]["nome"], "importo": pp["importo"], "minore": pp["minore"], "gruppo": o["gruppo"], "acquirente": f"{buyer['nome']} {buyer['cognome']}",
            "stato": "in_attesa", "pagamento": "in_attesa" if totale > 0 else "non_dovuto", "simulato": totale > 0, "created_at": _iso()} for i, pp in enumerate(people)])
        if totale == 0:
            o = await _confirm(x, o, "gratuita") or o
        return {"token": o["token"], "stato": o["stato"], "totale": totale, "da_pagare": totale > 0}

    def _order_pub(o: dict, regs: list, ev: dict, x: dict) -> dict:
        return {"numero": o["numero"], "stato": o["stato"], "totale": o["totale"], "simulato": o.get("simulato"), "pagamento": o["pagamento"]["stato"], "righe": o["righe"],
                "buyer": {"nome": o["buyer"]["nome"], "email": o["buyer"]["email"]}, "gruppo": o.get("gruppo"), "hold_expires_at": o.get("hold_expires_at"),
                "evento": {k: ev.get(k) for k in ("nome", "data_inizio", "ora_inizio", "localita", "citta")}, "slug": x["slug"], "race_id": x["id"], **{k: x.get(k) for k in COLORS}, "demo": bool(x.get("demo")),
                "prodotti": [{k: ln.get(k) for k in ("nome", "variante", "tipo", "prezzo", "quantita", "totale", "incluso", "partecipante", "consegnati", "annullati", "ritiro")} for ln in o.get("prodotti") or []],
                "totali": o.get("totali") or {"iscrizioni": o["totale"], "prodotti": 0, "servizi": 0, "sconti": 0, "commissioni": 0, "totale": o["totale"]},
                "pettorali": {"pubblicati": bool((x.get("pettorali") or {}).get("pubblicati")), "ritiro": (x.get("pettorali") or {}).get("ritiro") or ""},
                "partecipanti": [{**{k: g.get(k) for k in ("numero", "nome", "cognome", "percorso", "categoria", "quota", "stato")},
                                  "pettorale": g.get("pettorale") if (x.get("pettorali") or {}).get("pubblicati") and g.get("stato") == "confermata" else None} for g in regs]}

    async def _order(token: str) -> tuple:
        o = await db.race_orders.find_one({"token": token}, {"_id": 0})
        if not o:
            raise HTTPException(status_code=404, detail="Iscrizione non trovata")
        await sweep(o["race_id"])
        o = await db.race_orders.find_one({"token": token}, {"_id": 0})
        return o, await db.race_events.find_one({"id": o["race_id"]}, {"_id": 0})

    @r.get("/public/race/orders/{token}")
    async def get_order(token: str):
        o, x = await _order(token)
        regs = await db.race_registrations.find({"order_id": o["id"]}, {"_id": 0}).sort("numero", 1).to_list(500)
        lk = await _links(x)
        return {**_order_pub(o, regs, await _event(o["org_id"], x["event_id"]), x), "links": {k: v for k, v in lk.items() if k.startswith("path")}, "sito": (await site["branding"](x))["sito"]}

    @r.post("/public/race/orders/{token}/simulate")
    async def simulate(token: str, body: SimIn):
        """Pagamento di prova (nessun addebito): disponibile finché i pagamenti reali non sono collegati."""
        o, x = await _order(token)
        if await _pay(x["org_id"]) != "simulazione":
            raise HTTPException(status_code=403, detail="I pagamenti di prova non sono disponibili")
        if not o.get("simulato") or (x.get("pagamenti") or {}).get("modalita") != "simulazione":
            raise HTTPException(status_code=400, detail="Pagamento di prova non disponibile per questo ordine")
        if o["stato"] != "in_attesa":
            raise HTTPException(status_code=409, detail="Ordine scaduto o già concluso" if o["stato"] != "confermato" else "Ordine già confermato")
        if body.esito == "riuscito":
            await _confirm(x, o, "prova")
        elif body.esito == "fallito":
            await db.race_orders.update_one({"id": o["id"]}, {"$set": {"pagamento.stato": "fallito"}, "$push": {"storico": {"at": _iso(), "azione": "Pagamento di prova non riuscito"}}})
        else:
            raise HTTPException(status_code=422, detail="Esito non valido")
        return await get_order(token)

    # ---------------- Super Admin ----------------
    @r.get("/platform/race/orgs")
    async def sa_orgs(admin: dict = Depends(sa)):
        act = {s["org_id"]: s for s in await db.org_services.find({"service": SERVICE}, {"_id": 0}).to_list(5000)}
        out = []
        for o in await db.organizations.find({}, {"_id": 0, "id": 1, "nome": 1, "type": 1}).sort("nome", 1).to_list(5000):
            a = act.get(o["id"]) or {}
            w = await web_svc(o["id"])
            out.append({"org_id": o["id"], "nome": o["nome"], "tipo": o.get("type"), "active": bool(a.get("active")), "race_only": bool(a.get("active") and a.get("race_only")),
                        "stato": "attivo" if a.get("active") else "visibile" if a.get("visible") else "nascosto", "updated_at": a.get("updated_at"), "updated_by": a.get("updated_by"),
                        "web": "attivo" if w["active"] else "visibile" if w["visible"] else "nascosto",
                        "eventi": await db.race_events.count_documents({"org_id": o["id"]}) if a else 0,
                        "iscritti": await db.race_registrations.count_documents({"org_id": o["id"], "stato": "confermata"}) if a else 0})
        return out

    @r.put("/platform/race/orgs/{org_id}")
    async def sa_set(org_id: str, body: ServiceIn, admin: dict = Depends(sa)):
        org = await db.organizations.find_one({"id": org_id}, {"_id": 0, "nome": 1})
        if not org:
            raise HTTPException(status_code=404, detail="Organizzazione non trovata")
        await db.org_services.update_one({"org_id": org_id, "service": SERVICE}, {"$set": {
            "active": body.active, "visible": body.active, "race_only": bool(body.active and body.race_only), "updated_at": _iso(), "updated_by": admin.get("email"), "billing": "attivazione_super_admin",
            **({"activated_at": _iso(), "activated_by": admin.get("email")} if body.active else {"deactivated_at": _iso()})}}, upsert=True)
        await audit(admin, "race_service_" + ("activated" if body.active else "deactivated"), org_id=org_id, org_name=org.get("nome"),
                    detail="solo Race" if body.active and body.race_only else None)
        return {"ok": True}

    @r.put("/platform/services/{org_id}/{service}")
    async def sa_service_state(org_id: str, service: str, body: ServiceStateIn, admin: dict = Depends(sa)):
        """Event Web ed Event Race: Nascosto / Visibile ma non attivo / Visibile e attivo, indipendenti tra loro. Nessun dato viene cancellato."""
        org = await db.organizations.find_one({"id": org_id}, {"_id": 0, "nome": 1})
        if not org or service not in ("web", "race"):
            raise HTTPException(status_code=404, detail="Organizzazione o modulo non trovato")
        on = body.stato == "attivo"
        await db.org_services.update_one({"org_id": org_id, "service": service}, {"$set": {
            "active": on, "visible": body.stato != "nascosto", "updated_at": _iso(), "updated_by": admin.get("email"), "billing": "attivazione_super_admin",
            **({"race_only": bool(on and body.race_only)} if service == "race" else {}), **({"activated_at": _iso(), "activated_by": admin.get("email")} if on else {"deactivated_at": _iso()})}}, upsert=True)
        await audit(admin, f"{service}_service_state", org_id=org_id, org_name=org.get("nome"), detail={"nascosto": "nascosto", "visibile": "visibile ma non attivo", "attivo": "visibile e attivo"}[body.stato] + (" · solo Race" if service == "race" and on and body.race_only else ""))
        return {"ok": True, "stato": body.stato}

    @r.get("/platform/race/monitor")
    async def sa_monitor(admin: dict = Depends(sa)):
        names = {o["id"]: o["nome"] async for o in db.organizations.find({}, {"_id": 0, "id": 1, "nome": 1})}
        act = await db.org_services.find({"service": SERVICE, "active": True}, {"_id": 0}).to_list(5000)
        real = {"demo": {"$ne": True}}
        demo_ids = await db.race_events.distinct("id", {"demo": True})
        regs = {"race_id": {"$nin": demo_ids}}
        week = _iso(_now() - timedelta(days=7))
        errs = await db.race_errors.find({}, {"_id": 0}).sort("at", -1).to_list(40)
        slugs = {x["id"]: x["slug"] async for x in db.race_events.find({}, {"_id": 0, "id": 1, "slug": 1})}
        ops = await db.audit_logs.find({"action": {"$regex": "^race_"}}, {"_id": 0, "created_at": 1, "action": 1, "org_name": 1, "actor_role": 1, "detail": 1}).sort("created_at", -1).to_list(25)
        pages = []
        async for x in db.race_events.find({"stato": "pubblicato", **real}, {"_id": 0}).sort("published_at", -1).limit(50):
            ev = await _event(x["org_id"], x["event_id"])
            pages.append({"org": names.get(x["org_id"]), "evento": ev.get("nome"), "url": await _pub_url(x), "paid": _paid(x),
                          "confermate": await db.race_registrations.count_documents({"race_id": x["id"], "stato": "confermata"})})
        return {
            "organizzazioni": {"abilitate": len(act), "solo_race": sum(1 for a in act if a.get("race_only")),
                               "elenco": [{"org_id": a["org_id"], "nome": names.get(a["org_id"]), "race_only": bool(a.get("race_only")), "activated_at": a.get("activated_at")} for a in act]},
            "eventi": {"creati": await db.race_events.count_documents(real), "pubblicati": await db.race_events.count_documents({"stato": "pubblicato", **real}),
                       "dimostrativi": len(demo_ids)},
            "iscrizioni": {"ricevute": await db.race_registrations.count_documents(regs), "confermate": await db.race_registrations.count_documents({**regs, "stato": "confermata"}),
                           "in_attesa": await db.race_registrations.count_documents({**regs, "stato": "in_attesa"}),
                           "ultimi_7_giorni": await db.race_registrations.count_documents({**regs, "created_at": {"$gte": week}})},
            "errori": {"ultimi_7_giorni": {k: await db.race_errors.count_documents({"kind": k, "at": {"$gte": week}}) for k in ("iscrizione", "api", "pubblicazione")},
                       "recenti": [{"at": e["at"], "kind": e["kind"], "status": e.get("status"), "motivo": e.get("motivo"), "org": names.get(e.get("org_id")), "evento": slugs.get(e.get("race_id"))} for e in errs]},
            "partecipanti": await db.race_contacts.count_documents({}),
            "ordini": {"totale": await db.race_orders.count_documents(regs), "confermati": await db.race_orders.count_documents({**regs, "stato": "confermato"}),
                       "incassi": round(sum([o.get("totale") or 0 async for o in db.race_orders.find({**regs, "stato": "confermato"}, {"_id": 0, "totale": 1})]), 2), "simulati": PAY == "simulazione"},
            "integrazioni": {"brevo": "simulazione" if not os.environ.get("BREVO_API_KEY") else "configurato", "pagamenti_online": PAY, "stripe_connect": "non_attivo", "sottodomini": {"dominio": SUBDOM, "attivi": SUB_ON},
                             "email": "servizio email di CRMEvent"},
            "pagine": pages, "operazioni": ops}

    return {"router": r, "ensure_indexes": ensure_indexes, "is_race_only": is_race_only, "svc": svc, "comms_on_event": comms["on_event"], "comms_indexes": comms["ensure_indexes"]}
