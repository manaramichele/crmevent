"""Marketplace CRMEvent: catalogo servizi extra (fuori dagli abbonamenti), acquisti per organizzazione, Stripe e fatture."""
import asyncio
import logging
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Optional

import stripe as stripe_sdk
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from pymongo.errors import DuplicateKeyError

import email_utils
import brevo_funnel

logger = logging.getLogger("marketplace")
CATEGORIES = ["Siti web", "Comunicazione", "Documenti", "Logistica", "Gestione", "Gestione staff e volontari", "Feedback", "Altro"]
PRICE_TYPES = ("one_time", "monthly", "yearly", "usage")
STATUSES = ("coming_soon", "available", "suspended")
ACTIVE = ("active", "past_due")
SEED = [
    ("sito-organizzazione", "Sito web organizzazione", "Siti web", "Globe", "org",
     "Un sito dedicato alla tua organizzazione: template preconfigurati, logo e colori personalizzati, informazioni, elenco eventi, contatti, dominio o sottodominio e contenuti gestiti da CRMEvent."),
    ("sito-evento", "Sito web evento", "Siti web", "MonitorSmartphone", "event",
     "Un sito per il singolo evento: nome e logo, data e luogo, descrizione, programma, percorsi e mappe, sponsor, informazioni operative e collegamenti alle iscrizioni. Acquistabile anche senza il sito dell'organizzazione."),
    ("newsletter", "Newsletter", "Comunicazione", "Mail", "org",
     "Crea e invia newsletter alle liste della tua organizzazione, con gestione dei consensi e completo isolamento dei dati tra organizzazioni."),
    ("whatsapp", "WhatsApp", "Comunicazione", "MessageCircle", "org",
     "Invia comunicazioni via WhatsApp tramite l'infrastruttura ufficiale CRMEvent, senza dover acquistare una SIM dedicata. Condizioni e costi dipendono dal provider WhatsApp Business."),
    ("contratti", "Generazione contratti", "Documenti", "FileSignature", "org",
     "Genera accordi sponsor, contratti fornitori, collaborazioni e incarichi da modelli personalizzabili, con compilazione automatica dei dati ed esportazione PDF. I documenti vanno sempre verificati da un professionista."),
    ("magazzino", "Magazzino", "Logistica", "Warehouse", "org",
     "Gestisci i materiali dell'organizzazione: anagrafica e categorie, quantità, carico e scarico, assegnazione agli eventi, prestiti e restituzioni, inventario, storico movimenti e materiali mancanti."),
]
# Servizi roadmap (solo vetrina, "Prossimamente"): aggiunti una sola volta anche ai cataloghi già esistenti.
ROADMAP_SEED = [
    ("gestione-societa", "Gestione Società", "Gestione", "Building2", "org",
     "Gestisci la tua società sportiva in un unico ambiente: anagrafiche, tesseramenti, certificati medici, quote associative, documenti e scadenze."),
    ("archivio-iscritti", "Archivio Iscritti & Comunicazioni", "Comunicazione", "Contact", "org",
     "Importa gli iscritti delle precedenti edizioni dei tuoi eventi, crea uno storico dei partecipanti e prepara comunicazioni email mirate per promuovere le prossime manifestazioni."),
    ("survey", "Survey & Questionari", "Feedback", "ClipboardList", "org",
     "Raccogli opinioni e valutazioni dei partecipanti attraverso questionari personalizzati. Invia survey via email, gestisci domande e votazioni e analizza i risultati attraverso statistiche e grafici."),
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


BREVO_ATTR_FIXED = {"gestione-societa": "MKT_GESTIONE_SOCIETA", "archivio-iscritti": "MKT_ARCHIVIO_ISCRITTI", "survey": "MKT_SURVEY"}
BREVO_LAST_REQ = "MKT_ULTIMA_RICHIESTA"
CONTRACTS_FEATURES = [
    {"title": "Modelli standard CRMEvent", "items": ["Libreria di accordi per volontari sportivi", "Modelli per volontari di eventi non sportivi",
                                                  "Modelli di incarico per staff e collaboratori", "Documenti standard predisposti dal Super Admin e sottoposti a verifica legale prima della pubblicazione"]},
    {"title": "Modelli personalizzati", "items": ["Caricamento dei propri contratti in formato Word (.docx)", "Riconoscimento automatico dei segnaposto",
                                               "Associazione dei campi ai dati già presenti in CRMEvent", "Anteprima e generazione del documento PDF",
                                               "Possibilità futura di caricare PDF e posizionare graficamente i campi"]},
    {"title": "Compilazione automatica", "items": ["Nome, cognome e dati della persona", "Nome, luogo e date dell'evento", "Ruolo e team assegnato",
                                                "Dati dell'organizzazione", "Campi personalizzati", "Richiesta dei dati mancanti prima della generazione"]},
    {"title": "Invio e firma", "items": ["Invio individuale o multiplo via email", "Link personale per visualizzare e firmare il documento",
                                     "Integrazione futura con un provider di firma elettronica", "Archiviazione del documento firmato", "Storico delle operazioni e delle versioni"]},
    {"title": "Monitoraggio", "items": ["Stato dei documenti: da preparare, inviato, da firmare, firmato, scaduto", "Elenco delle persone che devono ancora firmare",
                                     "Solleciti automatici", "Collegamento futuro con Persone, Eventi, Team e Dashboard"]},
]


YT_RE = re.compile(r"(?:youtube(?:-nocookie)?\.com/(?:watch\?(?:[^#]*&)?v=|embed/|shorts/|live/|v/)|youtu\.be/)([A-Za-z0-9_-]{11})")


def youtube_id(url: str) -> Optional[str]:
    m = YT_RE.search((url or "").strip())
    return m.group(1) if m else None


def _interval(price_type: str) -> Optional[str]:
    return {"monthly": "month", "yearly": "year"}.get(price_type)


def _attr_slug(name: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().upper()
    s = "_".join(w for w in "".join(c if c.isalnum() else " " for c in s).split() if w)
    return ("MKT_" + (s or "SERVIZIO"))[:40].rstrip("_")


class ServiceIn(BaseModel):
    name: str
    description: str = ""
    icon: str = "Package"
    image: Optional[str] = None
    category: str = "Altro"
    price: Optional[float] = None
    price_type: str = "one_time"
    usage_unit: Optional[str] = None
    usage_limits: Optional[str] = None
    terms: Optional[str] = None
    status: str = "coming_soon"
    visible: bool = True
    purchasable: bool = False
    tech_ready: bool = False
    billing_method: str = "stripe"
    scope: str = "org"
    sort: int = 100
    video_url: Optional[str] = None
    video_title: Optional[str] = None
    stripe_price_id: Optional[str] = None
    billing_cycles: list[str] = []


class GrantIn(BaseModel):
    org_id: str
    event_id: Optional[str] = None
    note: Optional[str] = None


class PortalIn(BaseModel):
    origin_url: str


class CheckoutIn(BaseModel):
    origin_url: str
    event_id: Optional[str] = None


class PurchaseStatusIn(BaseModel):
    status: str


def can_buy(svc: dict, demo: bool = False) -> Optional[str]:
    """Motivo per cui il servizio NON è acquistabile (None = acquistabile). demo = organizzazione Demo ufficiale (gratis a prescindere dal prezzo)."""
    if not svc.get("visible") or svc.get("status") != "available":
        return "Servizio non disponibile"
    if not svc.get("tech_ready"):
        return "Servizio non ancora pronto"
    if not svc.get("purchasable"):
        return "Acquisto non abilitato"
    if demo:
        return None
    if svc.get("price_type") == "usage":
        return "Servizio a consumo: attivazione commerciale da approvare"
    if svc.get("price") is None or float(svc["price"]) < 0:
        return "Prezzo non configurato"
    return None


def build(db, deps: dict):
    r = APIRouter(prefix="/api")

    async def _bootstrap_demo_flag():
        """Una tantum: contrassegna come 'Demo ufficiale' l'org Demo di tipo Test creata da seed_demo (poi gestito solo dal Super Admin)."""
        if await db.schema_meta.find_one({"id": "demo_official_v1"}):
            return
        if not await db.organizations.find_one({"is_demo_official": {"$exists": True}}, {"_id": 1}):
            cands = await db.organizations.find({"nome": "Demo", "type": "test"}, {"_id": 0, "id": 1}).to_list(2)
            if len(cands) == 1:
                await db.organizations.update_one({"id": cands[0]["id"]}, {"$set": {"is_demo_official": True}})
        await db.schema_meta.insert_one({"id": "demo_official_v1", "applied_at": _now()})

    async def _seed():
        await _bootstrap_demo_flag()
        if await db.marketplace_services.count_documents({}) == 0:
            for i, (key, name, cat, icon, scope, desc) in enumerate(SEED):
                await db.marketplace_services.update_one({"key": key}, {"$setOnInsert": {
                    "id": uuid.uuid4().hex, "key": key, "name": name, "description": desc, "icon": icon, "image": None,
                    "category": cat, "price": None, "price_type": "monthly" if key not in ("contratti",) else "usage",
                    "usage_unit": None, "usage_limits": None, "terms": None, "status": "coming_soon", "visible": True,
                    "purchasable": False, "tech_ready": False, "billing_method": "stripe", "scope": scope, "sort": (i + 1) * 10,
                    "created_at": _now()}}, upsert=True)
        if not await db.marketplace_meta.find_one({"id": "roadmap_v1"}):
            for i, (key, name, cat, icon, scope, desc) in enumerate(ROADMAP_SEED):
                await db.marketplace_services.update_one({"key": key}, {"$setOnInsert": {
                    "id": uuid.uuid4().hex, "key": key, "name": name, "description": desc, "icon": icon, "image": None,
                    "category": cat, "price": None, "price_type": "monthly", "usage_unit": None, "usage_limits": None,
                    "terms": None, "status": "coming_soon", "visible": True, "purchasable": False, "tech_ready": False,
                    "billing_method": "stripe", "credit_service_key": None, "scope": scope, "sort": 70 + i * 10,
                    "created_at": _now()}}, upsert=True)
            await db.marketplace_services.update_many({"name": {"$regex": r"^\s*social\s*$", "$options": "i"}},
                                                      {"$set": {"icon": "Megaphone", "updated_at": _now()}})
            await db.marketplace_meta.insert_one({"id": "roadmap_v1", "applied_at": _now()})
        if not await db.marketplace_meta.find_one({"id": "press_v1"}):
            await db.marketplace_services.update_one({"key": "comunicati-stampa"}, {"$setOnInsert": {
                "id": uuid.uuid4().hex, "key": "comunicati-stampa", "name": "Comunicati stampa", "icon": "Newspaper", "image": None,
                "description": "Crea comunicati stampa professionali con l'intelligenza artificiale, gestisci i contatti dei media e programma gli invii direttamente da CRMEvent.",
                "category": "Comunicazione", "price": None, "price_type": "monthly", "usage_unit": None, "usage_limits": None,
                "terms": "Funzionalità: Generazione AI · Rubrica stampa · Integrazione Brevo · Invio programmato · Automazione post-evento · Statistiche e storico. Attivazione a cura del team CRMEvent.",
                "status": "available", "visible": True, "purchasable": False, "tech_ready": True, "activation": "superadmin",
                "billing_method": "stripe", "credit_service_key": None, "scope": "org", "sort": 65, "created_at": _now()}}, upsert=True)
            await db.marketplace_meta.insert_one({"id": "press_v1", "applied_at": _now()})
        if not await db.marketplace_meta.find_one({"id": "retire_maps_v1"}):
            # Planimetrie & Mappe sostituito da Event Planner: nascosto dal catalogo, dati storici conservati
            await db.marketplace_services.update_one({"key": "planimetrie-mappe"}, {"$set": {"retired": True, "visible": False, "retired_at": _now()}})
            await db.marketplace_meta.insert_one({"id": "retire_maps_v1", "applied_at": _now()})
        if not await db.marketplace_meta.find_one({"id": "contracts_staff_v1"}):
            await db.marketplace_services.update_one({"key": "contratti-firme-digitali"}, {"$setOnInsert": {
                "id": uuid.uuid4().hex, "key": "contratti-firme-digitali", "service_code": "contratti_firme_digitali",
                "name": "Contratti e firme digitali", "icon": "FileSignature", "image": None, "category": "Gestione staff e volontari",
                "description": "Crea, personalizza e gestisci contratti e accordi per staff e volontari. Compila automaticamente i documenti con i dati dell'evento e raccogli le firme online.",
                "features": CONTRACTS_FEATURES, "notify_label": "Voglio essere avvisato", "notified_label": "Richiesta registrata",
                "price": None, "price_type": "monthly", "usage_unit": None, "usage_limits": None, "terms": None,
                "status": "coming_soon", "visible": True, "purchasable": False, "tech_ready": False, "brevo_attribute": "INTERESSE_CONTRATTI_FIRME_DIGITALI",
                "billing_method": "stripe", "credit_service_key": None, "scope": "org", "sort": 110, "created_at": _now()}}, upsert=True)
            await db.marketplace_meta.insert_one({"id": "contracts_staff_v1", "applied_at": _now()})

        if not await db.marketplace_meta.find_one({"id": "addons_v1"}):
            for key, name, icon, sort, desc in (
                ("event-planner", "Event Planner", "Map", 5, "Progetta percorsi, strutture e spazi del tuo evento direttamente sulla mappa: gazebo, transenne, arco di arrivo, palco, ristori, aree sponsor e postazioni volontari. Attivazione per singolo evento."),
                ("event-map", "Event Map", "Film", 6, "Trasforma la traccia GPX del tuo evento in un video animato con il logo della manifestazione, pronto da condividere sui social. Pacchetti con numero di eventi e di video.")):
                await db.marketplace_services.update_one({"key": key}, {"$setOnInsert": {
                    "id": uuid.uuid4().hex, "key": key, "name": name, "description": desc, "icon": icon, "image": None, "category": "Logistica",
                    "price": None, "price_type": "one_time", "usage_unit": None, "usage_limits": None, "terms": None, "status": "available",
                    "visible": True, "purchasable": False, "tech_ready": True, "activation": "addon", "billing_method": "stripe",
                    "credit_service_key": None, "scope": "event", "sort": sort, "created_at": _now()}}, upsert=True)
            await db.marketplace_meta.insert_one({"id": "addons_v1", "applied_at": _now()})

    def _can_purchase(user: dict) -> bool:
        p = user.get("perm") or {}
        return user.get("org_role") in ("admin_org", "superadmin") or bool(p.get("admin")) or bool(p.get("marketplace_purchase"))

    async def _is_demo_org(org_id: str) -> bool:
        """Gratuità legata al tipo di organizzazione (contrassegno 'Demo ufficiale' su org di tipo Test), mai al ruolo dell'utente."""
        o = await db.organizations.find_one({"id": org_id}, {"_id": 0, "type": 1, "is_demo_official": 1}) or {}
        return bool(o.get("is_demo_official")) and o.get("type") == "test"

    def _public(s: dict, purchases: list, notify_ids: set = frozenset(), org_active: set = frozenset(), demo: bool = False) -> dict:
        mine = [p for p in purchases if p["service_id"] == s["id"]]
        why = can_buy(s, demo)
        return {**{k: s.get(k) for k in ("id", "key", "name", "description", "icon", "image", "category", "price", "price_type",
                                          "usage_unit", "usage_limits", "terms", "status", "scope", "activation", "features", "notify_label", "notified_label", "service_code",
                                          "video_url", "video_id", "video_title", "billing_cycles", "billing_method", "sort")},
                "free": s.get("price") is not None and float(s["price"]) == 0,
                "demo_free": demo, "purchasable_now": why is None, "reason": "Attivazione a cura del team CRMEvent" if s.get("activation") == "superadmin" else why,
                "active": any(p["status"] in ACTIVE for p in mine) or s.get("key") in org_active, "purchases": mine, "notify_me": s["id"] in notify_ids}

    async def _org_purchases(org_id: str) -> list:
        return await db.marketplace_purchases.find({"org_id": org_id}, {"_id": 0}).sort("created_at", -1).to_list(500)

    @r.get("/marketplace/services")
    async def services(user: dict = Depends(deps["require_admin"])):
        await _seed()
        rows = await db.marketplace_services.find({"visible": True, "retired": {"$ne": True}}, {"_id": 0}).sort("sort", 1).to_list(200)
        if not await db.organizations.find_one({"id": user["org_id"], "controlroom_menu.visible": True}, {"_id": 1}):
            rows = [s for s in rows if s.get("key") != "control-room"]
        pur = await _org_purchases(user["org_id"])
        ids = {i["service_id"] for i in await db.marketplace_interests.find(
            {"org_id": user["org_id"], "notified_at": None}, {"_id": 0, "service_id": 1}).to_list(500)}
        act = {x["service"] for x in await db.org_services.find({"org_id": user["org_id"], "active": True}, {"_id": 0, "service": 1}).to_list(100)}
        demo = await _is_demo_org(user["org_id"])
        return {"services": [_public(s, pur, ids, act, demo) for s in rows], "categories": CATEGORIES, "can_purchase": _can_purchase(user), "demo_org": demo}

    @r.post("/marketplace/services/{sid}/notify")
    async def toggle_notify(sid: str, user: dict = Depends(deps["require_admin"])):
        svc = await db.marketplace_services.find_one({"id": sid, "visible": True}, {"_id": 0, "status": 1})
        if not svc or svc["status"] != "coming_soon":
            raise HTTPException(status_code=400, detail="Avviso disponibile solo per i servizi in arrivo")
        org = await db.organizations.find_one({"id": user["org_id"]}, {"_id": 0, "nome": 1}) or {}
        svc_full = await db.marketplace_services.find_one({"id": sid}, {"_id": 0, "name": 1, "key": 1, "service_code": 1}) or {}
        urow = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "nome": 1, "cognome": 1}) or {}
        parts = (user.get("name") or "").split()
        try:
            await db.marketplace_interests.create_index([("service_id", 1), ("org_id", 1)], unique=True, name="uniq_pending_interest",
                                                        partialFilterExpression={"notified_at": None})
        except Exception:  # noqa: BLE001
            pass
        try:
            res = await db.marketplace_interests.update_one({"service_id": sid, "org_id": user["org_id"], "notified_at": None}, {"$setOnInsert": {
            "id": uuid.uuid4().hex, "org_name": org.get("nome"), "user_id": user["user_id"], "name": user.get("name"),
            "nome": urow.get("nome") or (parts[0] if parts else None), "cognome": urow.get("cognome") or (" ".join(parts[1:]) or None),
            "service_name": svc_full.get("name"), "service_code": svc_full.get("service_code") or svc_full.get("key"),
            "email": user.get("email"), "created_at": _now(), "notify_status": None, "brevo_status": None}}, upsert=True)
            if res.upserted_id:
                asyncio.create_task(_sync_interest_safe(sid, user["org_id"]))
        except DuplicateKeyError:
            pass
        return {"notify_me": True}

    # ---------------- Brevo: attributi per servizio (booleani), nessuna lista ----------------
    brevo_attrs_seen: set = set()

    async def _service_attr(svc: dict) -> str:
        if svc.get("brevo_attribute"):
            return svc["brevo_attribute"]
        base = BREVO_ATTR_FIXED.get(svc.get("key")) or _attr_slug(svc.get("name"))
        name, n = base, 2
        while await db.marketplace_services.find_one({"brevo_attribute": name, "id": {"$ne": svc["id"]}}, {"_id": 1}):
            name, n = f"{base[:37]}_{n}", n + 1
        await db.marketplace_services.update_one({"id": svc["id"], "brevo_attribute": {"$in": [None, ""]}}, {"$set": {"brevo_attribute": name}})
        return (await db.marketplace_services.find_one({"id": svc["id"]}, {"_id": 0, "brevo_attribute": 1}))["brevo_attribute"]

    async def _brevo_attributes() -> dict:
        sc, data, err = await brevo_funnel._request("GET", "/v3/contacts/attributes")
        if sc != 200:
            raise RuntimeError(err or f"Attributi Brevo non leggibili (HTTP {sc})")
        return {a.get("name"): a for a in (data or {}).get("attributes", []) if a.get("category") in (None, "normal")}

    async def _ensure_attrs(names: dict) -> None:
        """names: {ATTR: tipo}. Crea solo gli attributi mancanti (categoria normal)."""
        todo = {k: v for k, v in names.items() if k not in brevo_attrs_seen}
        if not todo:
            return
        have = await _brevo_attributes()
        for name, typ in todo.items():
            if name not in have:
                sc, _, err = await brevo_funnel._request("POST", f"/v3/contacts/attributes/normal/{name}", json={"type": typ})
                if sc not in (200, 201, 204):
                    raise RuntimeError(f"Creazione attributo {name}: {err}")
                logger.info("brevo attribute created: %s (%s)", name, typ)
            brevo_attrs_seen.add(name)

    async def _sync_interest(it: dict) -> None:
        svc = await db.marketplace_services.find_one({"id": it["service_id"]}, {"_id": 0})
        if not svc:
            return
        attr = await _service_attr(svc)
        await _ensure_attrs({attr: "boolean", BREVO_LAST_REQ: "date", "NOME": "text", "COGNOME": "text", "ORGANIZZAZIONE": "text", "MKT_ORG_ID": "text"})
        u = await db.users.find_one({"user_id": it.get("user_id")}, {"_id": 0, "nome": 1, "cognome": 1, "name": 1}) or {}
        parts = (u.get("name") or it.get("name") or "").split()
        nome = u.get("nome") or (parts[0] if parts else None)
        cognome = u.get("cognome") or (" ".join(parts[1:]) or None)
        attrs = {k: v for k, v in {"NOME": nome, "COGNOME": cognome, "ORGANIZZAZIONE": it.get("org_name"), "MKT_ORG_ID": it.get("org_id"),
                                     attr: True, BREVO_LAST_REQ: (it.get("created_at") or _now())[:10]}.items() if v not in (None, "")}
        sc, _, err = await brevo_funnel._request("POST", "/v3/contacts", json={"email": it["email"], "updateEnabled": True, "attributes": attrs})
        if sc not in (200, 201, 204):
            raise RuntimeError(err or f"HTTP {sc}")
        await db.marketplace_interests.update_one({"id": it["id"]}, {"$set": {"brevo_status": "sincronizzato", "brevo_attribute": attr,
                                                                          "brevo_synced_at": _now(), "brevo_error": None}})

    async def _sync_one(it: dict) -> bool:
        try:
            if not it.get("email"):
                raise RuntimeError("Email mancante")
            await _sync_interest(it)
            return True
        except Exception as e:  # noqa: BLE001
            logger.warning("marketplace brevo sync failed: %s", e)
            await db.marketplace_interests.update_one({"id": it["id"]}, {"$set": {"brevo_status": "errore", "brevo_error": str(e)[:200]}})
            return False

    async def _sync_interest_safe(sid: str, org_id: str) -> None:
        it = await db.marketplace_interests.find_one({"service_id": sid, "org_id": org_id, "notified_at": None}, {"_id": 0})
        if it:
            await _sync_one(it)

    async def _notify_available(svc: dict) -> dict:
        """Email Brevo agli interessati non ancora avvisati. Idempotente (notified_at)."""
        rows = await db.marketplace_interests.find({"service_id": svc["id"], "notified_at": None}, {"_id": 0}).to_list(5000)
        if not email_utils._provider_configured("brevo"):
            logger.warning("marketplace notify: Brevo non configurato, %d avvisi in attesa", len(rows))
            await db.marketplace_interests.update_many({"service_id": svc["id"], "notified_at": None}, {"$set": {"notify_status": "brevo_non_configurato"}})
            return {"sent": 0, "failed": len(rows)}
        url = f"{(os.environ.get('APP_URL') or '').rstrip('/')}/marketplace"
        subject = f"{svc['name']} è ora disponibile su CRMEvent"
        sent = failed = 0
        for it in rows:
            html = email_utils.link_email(
                name=it.get("name") or "", cta_label="Vai al Marketplace", url=url,
                intro=f"Il servizio «{svc['name']}» che stavi aspettando è ora disponibile nel Marketplace di CRMEvent. Accedi per scoprire dettagli e condizioni.",
                footer_note="Ricevi questa email perché hai chiesto di essere avvisato della disponibilità di questo servizio.")
            try:
                email_utils._assert_safe_email(subject, html)
                await email_utils._send_via_brevo(it["email"], subject, html)
                await db.marketplace_interests.update_one({"id": it["id"]}, {"$set": {"notified_at": _now(), "notify_status": "inviato"}})
                sent += 1
            except Exception as e:  # noqa: BLE001
                logger.warning("marketplace notify failed: %s", getattr(getattr(e, "response", None), "status_code", type(e).__name__))
                await db.marketplace_interests.update_one({"id": it["id"]}, {"$set": {"notify_status": "errore"}})
                failed += 1
        return {"sent": sent, "failed": failed}

    @r.get("/marketplace/my")
    async def my(user: dict = Depends(deps["require_admin"])):
        pur = await _org_purchases(user["org_id"])
        names = {s["id"]: s for s in await db.marketplace_services.find({}, {"_id": 0, "id": 1, "name": 1, "icon": 1}).to_list(200)}
        evs = {e["id"]: e.get("nome") for e in await db.events.find({"org_id": user["org_id"]}, {"_id": 0, "id": 1, "nome": 1}).to_list(2000)}
        return [{**p, "service_name": (names.get(p["service_id"]) or {}).get("name"), "event_name": evs.get(p.get("event_id"))}
                for p in pur if p["status"] != "pending"]

    @r.post("/marketplace/services/{sid}/checkout")
    async def checkout(sid: str, body: CheckoutIn, user: dict = Depends(deps["require_admin"])):
        if not _can_purchase(user):
            raise HTTPException(status_code=403, detail="Non hai il permesso di acquistare servizi Marketplace")
        svc = await db.marketplace_services.find_one({"id": sid}, {"_id": 0})
        if not svc:
            raise HTTPException(status_code=404, detail="Servizio non trovato")
        demo = await _is_demo_org(user["org_id"])
        why = can_buy(svc, demo)
        if why:
            raise HTTPException(status_code=400, detail=why)
        ev = None
        if svc.get("scope") == "event":
            ev = await db.events.find_one({"id": body.event_id or "", "org_id": user["org_id"]}, {"_id": 0, "id": 1, "nome": 1})
            if not ev:
                raise HTTPException(status_code=400, detail="Seleziona l'evento a cui associare il servizio")
        dup = {"org_id": user["org_id"], "service_id": sid, "status": {"$in": list(ACTIVE)}}
        if ev:
            dup["event_id"] = ev["id"]
        free = demo or float(svc["price"]) == 0
        if (svc["price_type"] != "one_time" or free) and await db.marketplace_purchases.find_one(dup):
            raise HTTPException(status_code=400, detail="Servizio già attivo")
        org = await db.organizations.find_one({"id": user["org_id"]}, {"_id": 0})
        if demo:
            await db.marketplace_purchases.insert_one({
                "id": uuid.uuid4().hex, "org_id": org["id"], "service_id": sid, "service_name": svc["name"], "event_id": (ev or {}).get("id"),
                "status": "active", "source": "demo", "causale": "DEMO", "note": "DEMO", "price": 0.0, "list_price": svc.get("price"),
                "price_type": svc.get("price_type") or "one_time", "stripe_session_id": None, "stripe_subscription_id": None,
                "activated_at": _now(), "current_period_end": None, "created_by": user["user_id"], "created_at": _now(),
                "history": [{"at": _now(), "status": "active", "by": user.get("email"), "note": "Attivazione gratuita organizzazione Demo"}]})
            await deps["record_audit"](user, "marketplace_demo_activation", org_id=org["id"], detail=f"{svc['name']} · DEMO · 0 €")
            return {"activated": True, "demo": True}
        if free:
            await db.marketplace_purchases.insert_one({
                "id": uuid.uuid4().hex, "org_id": org["id"], "service_id": sid, "service_name": svc["name"], "event_id": (ev or {}).get("id"),
                "status": "active", "source": "free", "price": 0.0, "price_type": svc["price_type"], "stripe_session_id": None,
                "stripe_subscription_id": None, "activated_at": _now(), "current_period_end": None, "created_by": user["user_id"],
                "created_at": _now(), "history": [{"at": _now(), "status": "active", "by": user.get("email"), "note": "Attivazione gratuita"}]})
            await deps["record_audit"](user, "marketplace_free_activation", org_id=org["id"], detail=svc["name"])
            return {"activated": True}
        await _expire_pending(dup)
        missing = deps["billing_missing"](org.get("billing") or {})
        if missing:
            raise HTTPException(status_code=400, detail="Completa i dati di fatturazione: " + ", ".join(missing))
        pid = uuid.uuid4().hex
        md = {"kind": "marketplace", "purchase_id": pid, "org_id": org["id"], "service_id": sid}
        origin = body.origin_url.rstrip("/")
        try:
            price_id = await _stripe_price(svc)
            kw = dict(customer=await deps["ensure_customer"](org, user), line_items=[{"price": price_id, "quantity": 1}], metadata=md,
                      client_reference_id=org["id"], locale="it",
                      success_url=f"{origin}/marketplace?purchase={pid}&session_id={{CHECKOUT_SESSION_ID}}", cancel_url=f"{origin}/marketplace?canceled={pid}")
            if svc["price_type"] == "one_time":
                kw.update(mode="payment", invoice_creation={"enabled": True, "invoice_data": {"metadata": md}}, payment_intent_data={"metadata": md})
            else:
                kw.update(mode="subscription", subscription_data={"metadata": md})
            sess = stripe_sdk.checkout.Session.create(**kw)
        except stripe_sdk.error.StripeError as e:
            logger.error(f"marketplace checkout: {e}")
            raise HTTPException(status_code=502, detail="Non è stato possibile avviare il pagamento. Riprova più tardi.")
        await db.marketplace_purchases.insert_one({
            "id": pid, "org_id": org["id"], "service_id": sid, "service_name": svc["name"], "event_id": (ev or {}).get("id"),
            "status": "pending", "source": "stripe", "stripe_mode": deps["stripe_mode"], "stripe_price_id": price_id,
            "price": float(svc["price"]), "price_type": svc["price_type"], "stripe_session_id": sess.id,
            "stripe_subscription_id": None, "activated_at": None, "current_period_end": None, "created_by": user["user_id"],
            "created_at": _now(), "history": [{"at": _now(), "status": "pending", "by": user.get("email")}]})
        return {"checkout_url": sess.url}

    async def _expire_pending(dup: dict) -> None:
        """Una sola sessione di pagamento aperta per org+servizio(+evento): chiude su Stripe quelle precedenti."""
        q = {**dup, "status": "pending"}
        for old in await db.marketplace_purchases.find(q, {"_id": 0, "id": 1, "stripe_session_id": 1}).to_list(50):
            try:
                if old.get("stripe_session_id"):
                    stripe_sdk.checkout.Session.expire(old["stripe_session_id"])
            except stripe_sdk.error.StripeError:
                pass
            await db.marketplace_purchases.update_one({"id": old["id"], "status": "pending"}, {"$set": {"status": "expired", "updated_at": _now()},
                                                      "$push": {"history": {"at": _now(), "status": "expired", "by": "system", "note": "Sostituita da una nuova richiesta"}}})

    async def _stripe_price(svc: dict) -> str:
        """Price Stripe del servizio per la modalità corrente: riusa quello salvato se coerente col prezzo, altrimenti lo crea."""
        mode, cents, itv = deps["stripe_mode"], int(round(float(svc["price"]) * 100)), _interval(svc["price_type"])
        cur = (svc.get("stripe_prices") or {}).get(mode) or {}
        if cur.get("price_id") and cur.get("amount_cents") == cents and cur.get("interval") == itv:
            return cur["price_id"]
        prod = cur.get("product_id")
        meta = {"kind": "marketplace", "service_id": svc["id"], "service_key": svc.get("key") or ""}
        if not prod:
            prod = stripe_sdk.Product.create(name=f"CRMEvent · {svc['name']}", tax_code="txcd_10103001", metadata=meta).id
        kw = dict(product=prod, currency="eur", unit_amount=cents, metadata=meta)
        if itv:
            kw["recurring"] = {"interval": itv}
        price = stripe_sdk.Price.create(**kw)
        if cur.get("price_id") and cur.get("source") == "auto":
            try:
                stripe_sdk.Price.modify(cur["price_id"], active=False)
            except stripe_sdk.error.StripeError:
                pass
        await db.marketplace_services.update_one({"id": svc["id"]}, {"$set": {f"stripe_prices.{mode}": {
            "product_id": prod, "price_id": price.id, "amount_cents": cents, "interval": itv, "source": "auto", "updated_at": _now()}}})
        return price.id

    async def _set_manual_price(svc: dict, price_id: str) -> None:
        mode, cents, itv = deps["stripe_mode"], int(round(float(svc.get("price") or 0) * 100)), _interval(svc["price_type"])
        try:
            p = stripe_sdk.Price.retrieve(price_id)
        except stripe_sdk.error.StripeError:
            raise HTTPException(status_code=400, detail={"field": "stripe_price_id", "message": f"Price ID non trovato su Stripe ({mode})"})
        if not p.get("active") or p.get("currency") != "eur" or p.get("unit_amount") != cents or ((p.get("recurring") or {}).get("interval")) != itv:
            raise HTTPException(status_code=400, detail={"field": "stripe_price_id", "message": f"Il Price ID Stripe non corrisponde al servizio: su Stripe {(p.get('unit_amount') or 0) / 100:.2f} {str(p.get('currency') or '').upper()} {(p.get('recurring') or {}).get('interval') or 'una tantum'}{'' if p.get('active') else ' (disattivato)'}, nel servizio {cents / 100:.2f} EUR {itv or 'una tantum'}"})
        await db.marketplace_services.update_one({"id": svc["id"]}, {"$set": {f"stripe_prices.{mode}": {
            "product_id": p.get("product"), "price_id": p["id"], "amount_cents": cents, "interval": itv, "source": "manual", "updated_at": _now()}}})

    async def _activate_from_session(sess) -> Optional[dict]:
        """Attivazione solo dopo verifica server-side su Stripe (pagamento riuscito). Idempotente."""
        pid = (sess.get("metadata") or {}).get("purchase_id")
        p = await db.marketplace_purchases.find_one({"id": pid}, {"_id": 0}) if pid else None
        if p and (sess.get("metadata") or {}).get("org_id") != p["org_id"]:
            logger.error("marketplace: org mismatch su sessione %s", sess.get("id"))
            return None
        if not p or sess.get("status") != "complete" or sess.get("payment_status") not in ("paid", "no_payment_required"):
            return p
        upd = {"status": "active", "activated_at": p.get("activated_at") or _now(), "updated_at": _now()}
        other = await db.marketplace_purchases.find_one({"org_id": p["org_id"], "service_id": p["service_id"], "event_id": p.get("event_id"),
                                                         "status": {"$in": list(ACTIVE)}, "id": {"$ne": pid}}, {"_id": 1})
        if other and p.get("price_type") != "one_time":
            upd["duplicate_of_active"] = True
            logger.warning("marketplace: acquisto %s pagato con servizio già attivo (da verificare/rimborsare)", pid)
        if sess.get("subscription"):
            sub = stripe_sdk.Subscription.retrieve(sess["subscription"])
            it = sub["items"]["data"][0]
            cpe = sub.get("current_period_end") or it.get("current_period_end")
            upd.update(stripe_subscription_id=sub["id"], current_period_end=datetime.fromtimestamp(cpe, timezone.utc).isoformat() if cpe else None)
        res = await db.marketplace_purchases.update_one({"id": pid, "status": {"$in": ["pending", "expired", "failed"]}}, {"$set": upd, "$push": {"history": {"at": _now(), "status": "active", "by": "stripe"}}})
        if res.modified_count:
            await deps["record_audit"]({"user_id": "stripe", "email": "stripe", "role": "system"}, "marketplace_activated",
                                       org_id=p["org_id"], detail=p.get("service_name"))
        return await db.marketplace_purchases.find_one({"id": pid}, {"_id": 0})

    @r.get("/marketplace/checkout-confirmation")
    async def confirmation(session_id: str, user: dict = Depends(deps["require_admin"])):
        sess = stripe_sdk.checkout.Session.retrieve(session_id)
        if (sess.get("metadata") or {}).get("org_id") != user["org_id"]:
            raise HTTPException(status_code=403, detail="Sessione non associata all'organizzazione")
        p = await _activate_from_session(sess)
        return {"status": (p or {}).get("status")}

    async def _invoice(inv, status: str):
        sd = (inv.get("parent") or {}).get("subscription_details") or inv.get("subscription_details") or {}
        line = (((inv.get("lines") or {}).get("data") or [{}])[0]) or {}
        md = next((m for m in (inv.get("metadata"), sd.get("metadata"), line.get("metadata")) if (m or {}).get("kind") == "marketplace"), {})
        sid = inv.get("subscription") or sd.get("subscription")
        p = await db.marketplace_purchases.find_one({"id": md.get("purchase_id")} if md.get("purchase_id") else {"stripe_subscription_id": sid or "-"}, {"_id": 0})
        if not p:
            return False
        org = await db.organizations.find_one({"id": p["org_id"]}, {"_id": 0, "subscription": 1}) or {}
        if inv.get("customer") and inv.get("customer") != (org.get("subscription") or {}).get("stripe_customer_id"):
            logger.error("marketplace invoice %s: cliente non corrispondente all'organizzazione", inv.get("id"))
            return True
        per = line.get("period") or {}
        if status == "paid":
            pu = {"last_payment_at": _now(), "last_payment_error": None}
            if p["price_type"] in ("monthly", "yearly") and per.get("end"):
                pu["current_period_end"] = datetime.fromtimestamp(per["end"], timezone.utc).isoformat()
            await db.marketplace_purchases.update_one({"id": p["id"]}, {"$set": pu})
            res = await db.marketplace_purchases.update_one({"id": p["id"], "status": "past_due"}, {"$set": {"status": "active"}, "$push": {"history": {"at": _now(), "status": "active", "by": "stripe", "note": "Pagamento riuscito"}}})
            if res.modified_count:
                logger.info("marketplace purchase %s back to active", p["id"])
        if status == "paid" and (inv.get("total") or 0) > 0:
            await deps["record_invoice"](inv, status)
            test = deps["stripe_mode"] != "live"
            upd = {"kind": "marketplace", "marketplace_purchase_id": p["id"], "marketplace_service_id": p["service_id"], "descrizione": f"CRMEvent · {p.get('service_name')}",
                   "regime_fiscale": "forfettario", "aliquota_iva": 0.0, "importo_iva": 0.0, "iva": 0.0, "is_test": test}
            if per.get("start") and per.get("end") and p["price_type"] in ("monthly", "yearly"):
                upd.update({"periodo_inizio": datetime.fromtimestamp(per["start"], timezone.utc).isoformat(),
                            "periodo_fine": datetime.fromtimestamp(per["end"], timezone.utc).isoformat()})
            if test:
                upd.update({"fic_stato_documento": "test_non_inviata", "fic_stato_sdi": "non_inviato"})
            await db.invoices.update_one({"stripe_invoice_id": inv.get("id"), "fic_document_id": None}, {"$set": upd})
            row = await db.invoices.find_one({"stripe_invoice_id": inv.get("id")}, {"_id": 0, "id": 1})
            if row and not test:
                await deps["emit_invoice"](row["id"])
        elif status == "payment_failed":
            err = ((inv.get("last_finalization_error") or {}).get("message")) or "Pagamento non riuscito"
            await db.marketplace_purchases.update_one({"id": p["id"]}, {"$set": {"last_payment_error": err[:200], "last_payment_failed_at": _now()}})
            await db.marketplace_purchases.update_one({"id": p["id"], "status": "active"}, {"$set": {"status": "past_due"}, "$push": {"history": {"at": _now(), "status": "past_due", "by": "stripe"}}})
        return True

    async def handle_webhook(t: str, obj) -> bool:
        md = obj.get("metadata") or {}
        if t in ("checkout.session.completed", "checkout.session.async_payment_succeeded") and md.get("kind") == "marketplace":
            await _activate_from_session(obj)
            return True
        if t in ("checkout.session.expired", "checkout.session.async_payment_failed") and md.get("kind") == "marketplace":
            st = "expired" if t.endswith("expired") else "failed"
            await db.marketplace_purchases.update_one({"id": md.get("purchase_id"), "status": "pending"}, {"$set": {"status": st, "updated_at": _now()},
                                                                                                     "$push": {"history": {"at": _now(), "status": st, "by": "stripe"}}})
            return True
        if t.startswith("customer.subscription.") and md.get("kind") == "marketplace":
            sub = stripe_sdk.Subscription.retrieve(obj["id"])
            it = sub["items"]["data"][0]
            cpe = sub.get("current_period_end") or it.get("current_period_end")
            st = {"active": "active", "trialing": "active", "past_due": "past_due", "unpaid": "past_due", "canceled": "canceled"}.get(sub["status"])
            upd = {"current_period_end": datetime.fromtimestamp(cpe, timezone.utc).isoformat() if cpe else None,
                   "cancel_at_period_end": bool(sub.get("cancel_at_period_end")), "stripe_subscription_id": sub["id"]}
            q = {"id": md.get("purchase_id"), "status": {"$nin": ["pending", "suspended", "expired", "failed"]}}
            if st:
                upd["status"] = st
            if st == "canceled":
                upd["canceled_at"] = _now()
            await db.marketplace_purchases.update_one(q, {"$set": upd})
            return True
        if t in ("invoice.paid", "invoice.payment_failed"):
            return await _invoice(obj, "paid" if t == "invoice.paid" else "payment_failed")
        return False

    async def _own_purchase(pid: str, user: dict) -> dict:
        if not _can_purchase(user):
            raise HTTPException(status_code=403, detail="Non hai il permesso di gestire i servizi Marketplace")
        p = await db.marketplace_purchases.find_one({"id": pid, "org_id": user["org_id"]}, {"_id": 0})
        if not p:
            raise HTTPException(status_code=404, detail="Acquisto non trovato")
        return p

    @r.post("/marketplace/purchases/{pid}/cancel")
    async def cancel_purchase(pid: str, user: dict = Depends(deps["require_admin"])):
        """Disdetta del singolo servizio: gli abbonamenti Stripe restano attivi fino a fine periodo; gli altri servizi non cambiano."""
        p = await _own_purchase(pid, user)
        if p["status"] not in ACTIVE:
            raise HTTPException(status_code=400, detail="Servizio non attivo")
        if p.get("stripe_subscription_id"):
            try:
                stripe_sdk.Subscription.modify(p["stripe_subscription_id"], cancel_at_period_end=True)
            except stripe_sdk.error.StripeError as e:
                logger.error(f"marketplace cancel: {e}")
                raise HTTPException(status_code=502, detail="Disdetta non riuscita su Stripe. Riprova più tardi.")
            await db.marketplace_purchases.update_one({"id": pid}, {"$set": {"cancel_at_period_end": True}, "$push": {"history": {"at": _now(), "status": "cancel_requested", "by": user.get("email")}}})
        elif p.get("source") == "free":
            await db.marketplace_purchases.update_one({"id": pid}, {"$set": {"status": "canceled", "canceled_at": _now()}, "$push": {"history": {"at": _now(), "status": "canceled", "by": user.get("email")}}})
        else:
            raise HTTPException(status_code=400, detail="Questo servizio non prevede disdetta: contatta il supporto CRMEvent")
        await deps["record_audit"](user, "marketplace_cancel", org_id=user["org_id"], detail=p.get("service_name"))
        return await db.marketplace_purchases.find_one({"id": pid}, {"_id": 0})

    @r.post("/marketplace/purchases/{pid}/resume")
    async def resume_purchase(pid: str, user: dict = Depends(deps["require_admin"])):
        p = await _own_purchase(pid, user)
        if p["status"] not in ACTIVE or not p.get("stripe_subscription_id") or not p.get("cancel_at_period_end"):
            raise HTTPException(status_code=400, detail="Nessuna disdetta da annullare")
        try:
            stripe_sdk.Subscription.modify(p["stripe_subscription_id"], cancel_at_period_end=False)
        except stripe_sdk.error.StripeError as e:
            logger.error(f"marketplace resume: {e}")
            raise HTTPException(status_code=502, detail="Operazione non riuscita su Stripe. Riprova più tardi.")
        await db.marketplace_purchases.update_one({"id": pid}, {"$set": {"cancel_at_period_end": False}, "$push": {"history": {"at": _now(), "status": "cancel_revoked", "by": user.get("email")}}})
        return await db.marketplace_purchases.find_one({"id": pid}, {"_id": 0})

    @r.post("/marketplace/portal")
    async def portal(body: PortalIn, user: dict = Depends(deps["require_admin"])):
        if not _can_purchase(user):
            raise HTTPException(status_code=403, detail="Non hai il permesso di gestire i servizi Marketplace")
        org = await db.organizations.find_one({"id": user["org_id"]}, {"_id": 0, "subscription": 1}) or {}
        cust = (org.get("subscription") or {}).get("stripe_customer_id")
        if not cust:
            raise HTTPException(status_code=400, detail="Nessun pagamento Stripe associato all'organizzazione")
        try:
            ps = stripe_sdk.billing_portal.Session.create(customer=cust, return_url=f"{body.origin_url.rstrip('/')}/marketplace")
        except stripe_sdk.error.StripeError as e:
            logger.error(f"marketplace portal: {e}")
            raise HTTPException(status_code=502, detail="Portale Stripe non disponibile. Riprova più tardi.")
        return {"url": ps.url}

    # ---------------- Super Admin ----------------
    def _bad(field: str, message: str):
        raise HTTPException(status_code=400, detail={"field": field, "message": message})

    def _clean(body: ServiceIn, prev: Optional[dict] = None) -> dict:
        prev = prev or {}
        d = body.model_dump()
        d.pop("stripe_price_id", None)
        # Tipi fissati da moduli dedicati (Control Room per evento, add-on legato al piano annuale): non modificabili dal Catalogo.
        if prev.get("price_type") == "per_event":
            d.update(price_type="per_event", price=prev.get("price"))
        if prev.get("billing_method") == "plan_addon":
            d.update(billing_method="plan_addon", price_type="yearly")
        d["name"] = (d["name"] or "").strip()
        if not d["name"]:
            _bad("name", "Il nome del servizio è obbligatorio")
        if d["price"] is not None and d["price"] < 0:
            _bad("price", "Il prezzo non può essere negativo")
        if d["price_type"] not in PRICE_TYPES + (("per_event",) if prev.get("price_type") == "per_event" else ()):
            _bad("price_type", f"Tipo di prezzo «{d['price_type']}» non previsto: scegli Una tantum, Mensile, Annuale o A consumo")
        if d["status"] not in STATUSES:
            _bad("status", f"Stato commerciale «{d['status']}» non previsto: scegli Prossimamente, Disponibile o Sospeso")
        if d["scope"] not in ("org", "event"):
            _bad("scope", f"Ambito «{d['scope']}» non previsto: scegli Organizzazione o Singolo evento")
        if d["billing_method"] not in ("stripe", "plan_addon") or (d["billing_method"] == "plan_addon" and prev.get("billing_method") != "plan_addon"):
            _bad("billing_method", "Modalità di addebito non prevista: per i nuovi servizi è disponibile solo Stripe")
        if d["sort"] < 0:
            _bad("sort", "L'ordine deve essere un numero intero positivo")
        if d["price_type"] == "usage" and not (d.get("usage_unit") or "").strip() and d["price"]:
            _bad("usage_unit", "Per un prezzo a consumo indica l'unità di consumo (es. messaggio)")
        d["video_url"] = (d.get("video_url") or "").strip() or None
        d["video_title"] = (d.get("video_title") or "").strip()[:150] or None
        d["video_id"] = youtube_id(d["video_url"]) if d["video_url"] else None
        if d["video_url"] and not d["video_id"]:
            _bad("video_url", "Link YouTube non valido (usa un link youtube.com, youtu.be o Shorts)")
        if d["image"] and len(d["image"]) > 400_000:
            _bad("image", "Immagine troppo grande (max 300 KB)")
        if d["purchasable"] and not d["tech_ready"]:
            _bad("purchasable", "Un servizio non può essere acquistabile se il modulo non è tecnicamente pronto")
        if d["status"] == "coming_soon":
            d["purchasable"] = False
        return d

    @r.get("/platform/marketplace/services")
    async def admin_list(admin: dict = Depends(deps["require_superadmin"])):
        await _seed()
        rows = await db.marketplace_services.find({"retired": {"$ne": True}}, {"_id": 0}).sort("sort", 1).to_list(500)
        counts = {c["_id"]: c["n"] for c in await db.marketplace_purchases.aggregate([{"$match": {"status": {"$in": list(ACTIVE)}}}, {"$group": {"_id": "$service_id", "n": {"$sum": 1}}}]).to_list(500)}
        intr = {c["_id"]: len(c["orgs"]) for c in await db.marketplace_interests.aggregate([{"$group": {"_id": "$service_id", "orgs": {"$addToSet": "$org_id"}}}]).to_list(500)}
        mode = deps["stripe_mode"]
        return {"services": [{**s, "active_count": counts.get(s["id"], 0), "interest_count": intr.get(s["id"], 0), "purchasable_now": can_buy(s) is None,
                              "stripe": (s.get("stripe_prices") or {}).get(mode)} for s in rows], "categories": CATEGORIES, "stripe_mode": mode}

    @r.get("/platform/marketplace/interests")
    async def admin_all_interests(service_id: Optional[str] = None, admin: dict = Depends(deps["require_superadmin"])):
        names = {s["id"]: s["name"] for s in await db.marketplace_services.find({}, {"_id": 0, "id": 1, "name": 1}).to_list(500)}
        rows = await db.marketplace_interests.find({"service_id": service_id} if service_id else {}, {"_id": 0}).sort("created_at", -1).to_list(10000)
        for x in rows:
            x["service_name"] = names.get(x["service_id"]) or x.get("service_name")
        return rows

    @r.get("/platform/marketplace/services/{sid}/interests")
    async def admin_interests(sid: str, admin: dict = Depends(deps["require_superadmin"])):
        return await db.marketplace_interests.find({"service_id": sid}, {"_id": 0}).sort("created_at", -1).to_list(5000)

    @r.post("/platform/marketplace/services/{sid}/interests/notify")
    async def admin_notify(sid: str, admin: dict = Depends(deps["require_superadmin"])):
        svc = await db.marketplace_services.find_one({"id": sid}, {"_id": 0})
        if not svc or svc.get("status") != "available" or not svc.get("visible"):
            raise HTTPException(status_code=400, detail="Gli avvisi si inviano solo per servizi pubblicati e Disponibili")
        res = await _notify_available(svc)
        await deps["record_audit"](admin, "marketplace_interest_notify", detail=f"{svc['name']} · inviati {res['sent']} · errori {res['failed']}")
        return res

    @r.post("/platform/marketplace/services")
    async def admin_create(body: ServiceIn, admin: dict = Depends(deps["require_superadmin"])):
        d = {**_clean(body), "id": uuid.uuid4().hex, "key": uuid.uuid4().hex[:10], "created_at": _now()}
        await db.marketplace_services.insert_one({**d})
        if (body.stripe_price_id or "").strip():
            await _set_manual_price(d, body.stripe_price_id.strip())
        await deps["record_audit"](admin, "marketplace_service_create", detail=d["name"])
        return await db.marketplace_services.find_one({"id": d["id"]}, {"_id": 0})

    @r.put("/platform/marketplace/services/{sid}")
    async def admin_update(sid: str, body: ServiceIn, admin: dict = Depends(deps["require_superadmin"])):
        prev = await db.marketplace_services.find_one({"id": sid}, {"_id": 0, "status": 1, "billing_method": 1, "price_type": 1, "price": 1, "stripe_prices": 1})
        if not prev:
            raise HTTPException(status_code=404, detail="Servizio non trovato")
        d = _clean(body, prev)
        pid_in = (body.stripe_price_id or "").strip()
        if pid_in and pid_in != ((prev.get("stripe_prices") or {}).get(deps["stripe_mode"]) or {}).get("price_id") \
                and (prev.get("billing_method") == "plan_addon" or prev.get("price_type") == "per_event"):
            _bad("stripe_price_id", "Il Price ID di questo servizio è gestito automaticamente da CRMEvent e non può essere sostituito a mano")
        res = await db.marketplace_services.update_one({"id": sid}, {"$set": {**d, "updated_at": _now()}})
        if not res.matched_count:
            raise HTTPException(status_code=404, detail="Servizio non trovato")
        cur = await db.marketplace_services.find_one({"id": sid}, {"_id": 0})
        cur_pid = ((cur.get("stripe_prices") or {}).get(deps["stripe_mode"]) or {}).get("price_id")
        if pid_in and pid_in != cur_pid:
            await _set_manual_price(cur, pid_in)
        if prev.get("status") != "available" and d["status"] == "available" and d["visible"]:
            asyncio.create_task(_notify_available({**d, "id": sid}))
        await deps["record_audit"](admin, "marketplace_service_update", detail=f"{d['name']} · {d['status']} · acquistabile {d['purchasable']}")
        return await db.marketplace_services.find_one({"id": sid}, {"_id": 0})

    @r.post("/platform/marketplace/brevo/verify")
    async def admin_brevo_verify(admin: dict = Depends(deps["require_superadmin"])):
        """Crea gli attributi mancanti e verifica su Brevo che esistano con il tipo corretto (filtrabili)."""
        rows = await db.marketplace_services.find({}, {"_id": 0}).sort("sort", 1).to_list(500)
        names = {s["id"]: await _service_attr(s) for s in rows}
        try:
            brevo_attrs_seen.clear()
            await _ensure_attrs({**{n: "boolean" for n in names.values()}, BREVO_LAST_REQ: "date"})
            have = await _brevo_attributes()
        except RuntimeError as e:
            raise HTTPException(status_code=400, detail=f"Brevo: {e}")

        def row(label, attr, typ):
            a = have.get(attr) or {}
            return {"service": label, "attribute": attr, "exists": bool(a), "type": a.get("type"), "ok": bool(a) and a.get("type") == typ}
        out = [row(s["name"], names[s["id"]], "boolean") for s in rows] + [row("Data ultima richiesta", BREVO_LAST_REQ, "date")]
        await deps["record_audit"](admin, "marketplace_brevo_verify", detail=f"ok {sum(r['ok'] for r in out)}/{len(out)}")
        return {"attributes": out, "all_ok": all(r["ok"] for r in out)}

    @r.post("/platform/marketplace/brevo/resync")
    async def admin_brevo_resync(admin: dict = Depends(deps["require_superadmin"])):
        rows = await db.marketplace_interests.find({"brevo_status": {"$ne": "sincronizzato"}}, {"_id": 0}).to_list(5000)
        ok = 0
        for it in rows:
            ok += await _sync_one(it)
        await deps["record_audit"](admin, "marketplace_brevo_resync", detail=f"sincronizzati {ok}/{len(rows)}")
        return {"synced": ok, "failed": len(rows) - ok}

    @r.post("/platform/marketplace/services/{sid}/stripe-sync")
    async def admin_stripe_sync(sid: str, admin: dict = Depends(deps["require_superadmin"])):
        """Crea/aggiorna su Stripe prodotto e prezzo del servizio (modalità corrente)."""
        svc = await db.marketplace_services.find_one({"id": sid}, {"_id": 0})
        if not svc:
            raise HTTPException(status_code=404, detail="Servizio non trovato")
        if svc.get("price") is None or float(svc["price"]) <= 0 or svc.get("price_type") == "usage":
            raise HTTPException(status_code=400, detail="Configura un prezzo maggiore di 0 € (una tantum, mensile o annuale) prima di collegare Stripe")
        try:
            await _stripe_price(svc)
            cur = ((await db.marketplace_services.find_one({"id": sid}, {"_id": 0, "stripe_prices": 1})).get("stripe_prices") or {})[deps["stripe_mode"]]
            stripe_sdk.Product.modify(cur["product_id"], name=f"CRMEvent · {svc['name']}")
        except stripe_sdk.error.StripeError as e:
            logger.error(f"marketplace stripe sync: {e}")
            raise HTTPException(status_code=502, detail="Stripe non raggiungibile. Riprova più tardi.")
        await deps["record_audit"](admin, "marketplace_stripe_sync", detail=f"{svc['name']} · {cur['price_id']}")
        return {**cur, "stripe_mode": deps["stripe_mode"]}

    @r.get("/platform/marketplace/orgs")
    async def admin_orgs(admin: dict = Depends(deps["require_superadmin"])):
        return await db.organizations.find({"type": {"$ne": "platform"}}, {"_id": 0, "id": 1, "nome": 1}).sort("nome", 1).to_list(5000)

    @r.post("/platform/marketplace/services/{sid}/grant")
    async def admin_grant(sid: str, body: GrantIn, admin: dict = Depends(deps["require_superadmin"])):
        """Attivazione manuale gratuita per una specifica organizzazione (nessun addebito Stripe)."""
        svc = await db.marketplace_services.find_one({"id": sid}, {"_id": 0})
        org = await db.organizations.find_one({"id": body.org_id}, {"_id": 0, "id": 1, "nome": 1})
        if not svc or not org:
            raise HTTPException(status_code=404, detail="Servizio o organizzazione non trovati")
        if svc.get("retired"):
            raise HTTPException(status_code=400, detail="Servizio non più disponibile")
        if svc.get("key") == "control-room":
            if body.event_id == "all":
                ids = [e["id"] for e in await db.events.find({"org_id": org["id"]}, {"_id": 0, "id": 1}).to_list(1000)]
            else:
                ids = [body.event_id] if body.event_id else []
            if not ids:
                raise HTTPException(status_code=400, detail="Seleziona l'evento dell'organizzazione")
            res = await deps["controlroom_grant"](org["id"], ids, (body.note or "").strip()[:300] or None, admin)
            if not res["created"]:
                raise HTTPException(status_code=400, detail="Control Room è già attiva sugli eventi selezionati")
            return {"ok": True, "service": "control-room", **res}
        ev = None
        if svc.get("scope") == "event":
            ev = await db.events.find_one({"id": body.event_id or "", "org_id": org["id"]}, {"_id": 0, "id": 1})
            if not ev:
                raise HTTPException(status_code=400, detail="Seleziona l'evento dell'organizzazione")
        dup = {"org_id": org["id"], "service_id": sid, "status": {"$in": list(ACTIVE)}, **({"event_id": ev["id"]} if ev else {})}
        if await db.marketplace_purchases.find_one(dup):
            raise HTTPException(status_code=400, detail="Servizio già attivo per questa organizzazione")
        await _expire_pending({k: v for k, v in dup.items() if k != "status"})
        note = (body.note or "").strip()[:300] or None
        doc = {"id": uuid.uuid4().hex, "org_id": org["id"], "service_id": sid, "service_name": svc["name"], "event_id": (ev or {}).get("id"),
               "status": "active", "source": "manual", "note": note, "price": 0.0, "price_type": svc.get("price_type") or "one_time",
               "stripe_session_id": None, "stripe_subscription_id": None, "activated_at": _now(), "current_period_end": None,
               "created_by": admin["user_id"], "created_at": _now(), "history": [{"at": _now(), "status": "active", "by": admin.get("email"), "note": "Attivazione manuale gratuita"}]}
        await db.marketplace_purchases.insert_one({**doc})
        await deps["record_audit"](admin, "marketplace_manual_grant", org_id=org["id"], detail=f"{svc['name']}{' · ' + note if note else ''}")
        return doc

    @r.get("/platform/marketplace/purchases")
    async def admin_purchases(admin: dict = Depends(deps["require_superadmin"])):
        rows = await db.marketplace_purchases.find({}, {"_id": 0}).sort("created_at", -1).to_list(1000)
        orgs = {o["id"]: o.get("nome") for o in await db.organizations.find({"id": {"$in": list({r["org_id"] for r in rows})}}, {"_id": 0, "id": 1, "nome": 1}).to_list(1000)}
        return [{**r, "org_name": orgs.get(r["org_id"])} for r in rows]

    @r.put("/platform/marketplace/purchases/{pid}/status")
    async def admin_purchase_status(pid: str, body: PurchaseStatusIn, admin: dict = Depends(deps["require_superadmin"])):
        if body.status not in ("active", "suspended"):
            raise HTTPException(status_code=400, detail="Stato non valido")
        p = await db.marketplace_purchases.find_one({"id": pid}, {"_id": 0})
        if not p or p["status"] == "pending":
            raise HTTPException(status_code=400, detail="Acquisto non modificabile")
        await db.marketplace_purchases.update_one({"id": pid}, {"$set": {"status": body.status}, "$push": {"history": {"at": _now(), "status": body.status, "by": admin.get("email")}}})
        await deps["record_audit"](admin, "marketplace_purchase_status", org_id=p["org_id"], detail=f"{p.get('service_name')} → {body.status}")
        return {"ok": True}

    return {"router": r, "handle_webhook": handle_webhook}
