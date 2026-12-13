"""CRMEvent Race — archivio partecipanti, collegamento centralizzato a Brevo e comunicazioni agli iscritti."""
import race_routes
import asyncio
import csv
import hashlib
import io
import json
import os
import re
import secrets
import uuid
from datetime import date, datetime, timedelta, timezone
from html import escape
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

import email_utils
from brevo_funnel import normalize_event

EMAIL_RX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
TEST_DOMAINS = ("example.com", "example.org", "example.net")
VARS = [("{nome}", "Nome del partecipante"), ("{cognome}", "Cognome"), ("{evento}", "Nome dell'evento"), ("{data_evento}", "Data dell'evento"), ("{percorso}", "Percorso scelto"),
        ("{pettorale}", "Numero di pettorale (se pubblicato)"), ("{organizzazione}", "Nome dell'organizzazione")]
AUTOMATIONS = {"promemoria": {"titolo": "Promemoria prima dell'evento", "quando": "prima", "giorni": 3, "oggetto": "Ci siamo quasi: {evento}",
                              "testo": "Ciao {nome},\nmancano pochi giorni a {evento} ({data_evento}).\nPercorso: {percorso}.\nTi aspettiamo!"},
               "ringraziamento": {"titolo": "Ringraziamento dopo l'evento", "quando": "dopo", "giorni": 1, "oggetto": "Grazie per aver partecipato a {evento}",
                                  "testo": "Ciao {nome},\ngrazie per aver partecipato a {evento}.\nA presto!"}}
DEFAULTS = {"enabled": False, "limite_giornaliero": 2000}


def _iso(d: Optional[datetime] = None) -> str:
    return (d or datetime.now(timezone.utc)).isoformat()


def _it(d: Optional[str]) -> str:
    return f"{d[8:10]}/{d[5:7]}/{d[:4]}" if d and len(d) >= 10 else ""


class BrevoError(Exception):
    def __init__(self, status: int, detail: str):
        self.status = status
        super().__init__(f"Brevo {status}: {detail}"[:200])


class Real:
    """Brevo vero. Tocca solo cartelle, liste e contatti creati da CRMEvent Race; non cancella mai nulla e non riattiva mai contatti disiscritti."""

    def __init__(self, key: str, transport=None):
        self.http = httpx.AsyncClient(base_url="https://api.brevo.com/v3", headers={"api-key": key, "accept": "application/json", "content-type": "application/json"},
                                      timeout=httpx.Timeout(20, connect=5), transport=transport)
        self.rate = {}

    async def close(self):
        await self.http.aclose()

    async def _req(self, method: str, path: str, **kw):
        for attempt in range(4):
            res = await self.http.request(method, path, **kw)
            self.rate = {k[len("x-sib-ratelimit-"):]: v for k, v in res.headers.items() if k.lower().startswith("x-sib-ratelimit-")} or self.rate
            if res.status_code == 429 and attempt < 3:
                await asyncio.sleep(min(int(res.headers.get("x-sib-ratelimit-reset") or 1), 8) + 0.2 * attempt)
                continue
            if res.status_code >= 400:
                try:
                    msg = (res.json() or {}).get("message") or ""
                except ValueError:
                    msg = ""
                raise BrevoError(res.status_code, str(msg))
            return res.json() if res.content else None
        raise BrevoError(429, "limite di richieste raggiunto")

    async def _find(self, path: str, key: str, name: str):
        offset = 0
        while True:
            page = (await self._req("GET", path, params={"limit": 50, "offset": offset}) or {}).get(key) or []
            hit = next((i for i in page if i.get("name") == name), None)
            if hit or len(page) < 50:
                return hit
            offset += 50

    async def ensure_folder(self, name: str) -> int:
        hit = await self._find("/contacts/folders", "folders", name)
        return hit["id"] if hit else (await self._req("POST", "/contacts/folders", json={"name": name}))["id"]

    async def ensure_list(self, folder_id: int, name: str) -> int:
        hit = await self._find(f"/contacts/folders/{folder_id}/lists", "lists", name)
        return hit["id"] if hit else (await self._req("POST", "/contacts/lists", json={"name": name, "folderId": folder_id}))["id"]

    async def upsert_contact(self, email: str, attrs: dict, add: list, remove: list):
        body = {"email": email, "updateEnabled": True, "attributes": attrs}
        if add:
            body["listIds"] = add
        if remove:
            body["unlinkListIds"] = remove
        await self._req("POST", "/contacts", json=body)

    async def send(self, to: str, name: str, subject: str, html: str, sender_name: str, reply_to: Optional[str], tags: list) -> Optional[str]:
        body = {"sender": {"email": os.environ.get("EMAIL_FROM_ADDRESS", ""), "name": sender_name[:70]}, "to": [{"email": to, **({"name": name} if name else {})}],
                "subject": subject, "htmlContent": html, "tags": tags}
        if reply_to:
            body["replyTo"] = {"email": reply_to}
        return (await self._req("POST", "/smtp/email", json=body) or {}).get("messageId")

    async def check(self) -> dict:
        acc = await self._req("GET", "/account")
        senders = (await self._req("GET", "/senders") or {}).get("senders") or []
        frm = os.environ.get("EMAIL_FROM_ADDRESS", "").lower()
        return {"piano": [{"tipo": p.get("type"), "crediti": p.get("credits"), "tipo_crediti": p.get("creditsType")} for p in acc.get("plan") or []],
                "mittente_verificato": any(s.get("email", "").lower() == frm and s.get("active") for s in senders), "limiti_richieste": self.rate}


class Sim:
    """Brevo simulato (ambiente di sviluppo o collegamento non attivo): stesso comportamento, nessuna chiamata esterna, nessuna email spedita."""

    def __init__(self, db):
        self.c = db.race_brevo_sim

    async def close(self):
        return None

    async def _next(self) -> int:
        return (await self.c.find_one_and_update({"kind": "counter"}, {"$inc": {"n": 1}}, upsert=True, return_document=ReturnDocument.AFTER))["n"] + 9000

    async def _ensure(self, kind: str, name: str, extra: dict) -> int:
        hit = await self.c.find_one({"kind": kind, "name": name, **extra})
        if hit:
            return hit["id"]
        i = await self._next()
        await self.c.insert_one({"kind": kind, "name": name, "id": i, **extra, "at": _iso()})
        return i

    async def ensure_folder(self, name: str) -> int:
        return await self._ensure("folder", name, {})

    async def ensure_list(self, folder_id: int, name: str) -> int:
        return await self._ensure("list", name, {"folder_id": folder_id})

    async def upsert_contact(self, email: str, attrs: dict, add: list, remove: list):
        await self.c.update_one({"kind": "contact", "email": email}, {"$set": {"attrs": attrs, "at": _iso()}, "$inc": {"calls": 1}, "$setOnInsert": {"lists": []}}, upsert=True)
        if remove:
            await self.c.update_one({"kind": "contact", "email": email}, {"$pull": {"lists": {"$in": remove}}})
        if add:
            await self.c.update_one({"kind": "contact", "email": email}, {"$addToSet": {"lists": {"$each": add}}})

    async def send(self, to: str, name: str, subject: str, html: str, sender_name: str, reply_to: Optional[str], tags: list) -> Optional[str]:
        mid = f"<sim-{uuid.uuid4().hex}@crmevent.test>"
        await self.c.insert_one({"kind": "email", "to": to, "subject": subject, "sender_name": sender_name, "reply_to": reply_to, "tags": tags, "message_id": mid, "html": html[:20000], "at": _iso()})
        return mid

    async def check(self) -> dict:
        return {"piano": [{"tipo": "simulazione", "crediti": None, "tipo_crediti": None}], "mittente_verificato": None, "limiti_richieste": {}}


class SettingsIn(BaseModel):
    enabled: Optional[bool] = None
    limite_giornaliero: Optional[int] = Field(default=None, ge=0, le=200000)


class OrgCommsIn(BaseModel):
    sospeso: Optional[bool] = None
    limite_giornaliero: Optional[int] = Field(default=None, ge=0, le=200000)


class MessageIn(BaseModel):
    tipo: str = Field(pattern="^(servizio|promozionale)$")
    oggetto: str = Field(min_length=3, max_length=150)
    testo: str = Field(min_length=3, max_length=8000)
    pulsante: str = Field(default="nessuno", pattern="^(nessuno|iscrizione|sito)$")
    filtri: dict = {}


class SendIn(BaseModel):
    quando: Optional[str] = None
    dichiarazione_servizio: bool = False


class AutomationsIn(BaseModel):
    automazioni: dict


class ConsentIn(BaseModel):
    consenso: bool


def build(db, ctx: dict):
    r = APIRouter()
    editor, sa, get_race, get_event, audit, svc, app_url, log = ctx["editor"], ctx["sa"], ctx["race"], ctx["event"], ctx["audit"], ctx["svc"], ctx["app_url"], ctx["logger"]
    cron_secret = os.environ.get("WEBHOOK_CRON_SECRET", "")
    tasks = set()

    def bg(coro):
        t = asyncio.create_task(coro)
        tasks.add(t)
        t.add_done_callback(tasks.discard)

    async def ensure_indexes():
        await db.race_contacts.create_index([("org_id", 1), ("email", 1)], unique=True)
        await db.race_contacts.create_index("unsub_token", unique=True)
        await db.race_contacts.create_index([("brevo.stato", 1)])
        await db.race_brevo_map.create_index([("org_id", 1), ("kind", 1), ("ref", 1), ("mode", 1)], unique=True)
        await db.race_message_log.create_index([("msg_id", 1), ("email", 1)], unique=True)
        await db.race_message_log.create_index("brevo_message_id")
        await db.race_message_log.create_index([("org_id", 1), ("at", 1)])
        await db.race_messages.create_index([("org_id", 1), ("race_id", 1), ("created_at", -1)])
        await db.race_messages.create_index([("race_id", 1), ("automazione", 1)], unique=True, partialFilterExpression={"automazione": {"$type": "string"}})

    # ---------------- impostazioni e collegamento ----------------
    async def settings() -> dict:
        return {**DEFAULTS, **((await db.settings.find_one({"key": "race_comms"}, {"_id": 0}) or {}).get("value") or {})}

    async def is_demo(org_id: Optional[str]) -> bool:
        return bool(org_id and await db.organizations.find_one({"id": org_id, **{"$or": [{"is_demo_official": True, "type": "test"}, {"demo_protetta": True}]}}, {"_id": 1}))

    async def transport(org_id: Optional[str] = None) -> tuple:
        """La Demo ufficiale resta sempre in simulazione: nessun invio e nessun contatto verso Brevo."""
        key = (os.environ.get("BREVO_API_KEY") or "").strip()
        make = ctx.get("brevo_factory")
        if key and (await settings())["enabled"] and not await is_demo(org_id):
            return (make(key) if make else Real(key)), "attivo"
        return Sim(db), "simulazione"

    async def org_state(org_id: str) -> dict:
        s, o = await settings(), await db.race_comms_orgs.find_one({"org_id": org_id}, {"_id": 0}) or {}
        return {"sospeso": bool(o.get("sospeso")), "limite_giornaliero": o["limite_giornaliero"] if o.get("limite_giornaliero") is not None else s["limite_giornaliero"]}

    async def sent_today(org_id: str) -> int:
        return await db.race_message_log.count_documents({"org_id": org_id, "at": {"$gte": date.today().isoformat()}, "stato": {"$in": ["inviato", "simulato"]}, "prova": {"$ne": True}})

    async def _org(org_id: str) -> dict:
        return await db.organizations.find_one({"id": org_id}, {"_id": 0}) or {}

    def org_name(o: dict) -> str:
        return (o.get("sito") or {}).get("nome_pubblico") or o.get("nome") or "Organizzazione"

    # ---------------- archivio partecipanti ----------------
    async def refresh_contact(org_id: str, email: str, consent: Optional[dict] = None) -> None:
        email = (email or "").strip().lower()
        if not EMAIL_RX.match(email):
            return
        regs = await db.race_registrations.find({"org_id": org_id, "email": {"$regex": f"^{re.escape(email)}$", "$options": "i"}}, {"_id": 0}).sort("created_at", 1).to_list(2000)
        if not regs and not consent:
            return
        last = regs[-1] if regs else {}
        eventi = [{"race_id": g["race_id"], "event_id": g.get("event_id"), "reg_id": g["id"], "percorso": g.get("percorso"), "stato": g.get("stato"), "at": g.get("created_at")} for g in regs]
        upd = {"eventi": eventi, "updated_at": _iso(), "brevo.stato": "da_sincronizzare", "brevo.attempts": 0}
        if last:
            upd.update(nome=last.get("nome") or "", cognome=last.get("cognome") or "", cellulare=last.get("cellulare") or "")
        if consent:  # consenso espresso dal titolare dell'indirizzo durante l'iscrizione; un consenso nuovo supera una disiscrizione precedente
            cur = await db.race_contacts.find_one({"org_id": org_id, "email": email}, {"_id": 0, "disiscritto_at": 1, "marketing_at": 1})
            if not cur or (consent["at"] > (cur.get("disiscritto_at") or "") and consent["at"] >= (cur.get("marketing_at") or "")):
                upd.update(marketing=True, marketing_at=consent["at"], marketing_fonte=consent["fonte"], disiscritto=False)
        try:
            await db.race_contacts.update_one({"org_id": org_id, "email": email}, {"$set": upd, "$setOnInsert": {"id": uuid.uuid4().hex, "org_id": org_id, "email": email, "created_at": _iso(),
                                                                                                                  "unsub_token": secrets.token_urlsafe(24)}}, upsert=True)
        except DuplicateKeyError:
            await db.race_contacts.update_one({"org_id": org_id, "email": email}, {"$set": upd})

    async def touch_order(order_id: str) -> None:
        """Dopo conferma o annullamento: aggiorna l'archivio e mette in coda l'allineamento con Brevo. Non blocca mai l'iscrizione."""
        try:
            o = await db.race_orders.find_one({"id": order_id}, {"_id": 0})
            if not o:
                return
            emails = {(g.get("email") or "").strip().lower() async for g in db.race_registrations.find({"order_id": order_id}, {"_id": 0, "email": 1})}
            buyer = ((o.get("buyer") or {}).get("email") or "").strip().lower()
            for em in emails | {buyer}:
                ok = (o.get("consensi") or {}).get("marketing") and em == buyer and o.get("stato") == "confermato"
                await refresh_contact(o["org_id"], em, {"at": (o.get("consensi") or {}).get("at") or _iso(), "fonte": f"Iscrizione {o.get('numero')}"} if ok else None)
            await process_pending(o["org_id"], 50)
        except Exception as e:  # noqa: BLE001
            log.warning("race comms touch_order: %s", type(e).__name__)

    async def rebuild(org_id: str) -> int:
        n = 0
        async for o in db.race_orders.find({"org_id": org_id}, {"_id": 0, "id": 1}).sort("created_at", 1):
            oo = await db.race_orders.find_one({"id": o["id"]}, {"_id": 0})
            emails = {(g.get("email") or "").strip().lower() async for g in db.race_registrations.find({"order_id": o["id"]}, {"_id": 0, "email": 1})}
            buyer = ((oo.get("buyer") or {}).get("email") or "").strip().lower()
            for em in emails | {buyer}:
                ok = (oo.get("consensi") or {}).get("marketing") and em == buyer and oo.get("stato") == "confermato"
                await refresh_contact(org_id, em, {"at": (oo.get("consensi") or {}).get("at") or _iso(), "fonte": f"Iscrizione {oo.get('numero')}"} if ok else None)
                n += 1
        return n

    # ---------------- allineamento con Brevo ----------------
    async def target(t, mode: str, org: dict, kind: str, ref: str, name: str, folder_id: Optional[int] = None) -> int:
        q = {"org_id": org["id"], "kind": kind, "ref": ref, "mode": mode}
        m = await db.race_brevo_map.find_one(q, {"_id": 0})
        if m:
            return m["brevo_id"]
        bid = await (t.ensure_folder(name) if kind == "folder" else t.ensure_list(folder_id, name))
        try:
            await db.race_brevo_map.insert_one({**q, "brevo_id": bid, "name": name, "created_at": _iso()})
        except DuplicateKeyError:
            pass
        return (await db.race_brevo_map.find_one(q, {"_id": 0}))["brevo_id"]

    async def lists_for(t, mode: str, org: dict, c: dict) -> tuple:
        folder = await target(t, mode, org, "folder", "", f"CRMEvent Race · {org_name(org)[:60]} · {org['id'][-6:]}")
        add = set()
        for rid in {e["race_id"] for e in c.get("eventi") or [] if e.get("stato") == "confermata"}:
            x = await db.race_events.find_one({"org_id": org["id"], "id": rid}, {"_id": 0, "id": 1, "event_id": 1, "demo": 1})
            if not x or x.get("demo"):
                continue
            ev = await get_event(org["id"], x["event_id"])
            add.add(await target(t, mode, org, "evento", rid, f"{(ev.get('nome') or 'Evento')[:70]} · Iscritti · {rid[-6:]}", folder))
        if c.get("marketing") and not c.get("disiscritto") and not c.get("bounce"):
            add.add(await target(t, mode, org, "marketing", "", f"Consenso comunicazioni · {org['id'][-6:]}", folder))
        mine = {m["brevo_id"] async for m in db.race_brevo_map.find({"org_id": org["id"], "mode": mode, "kind": {"$ne": "folder"}}, {"_id": 0, "brevo_id": 1})}
        return sorted(add), sorted(mine - add)

    async def sync_contact(t, mode: str, org: dict, c: dict) -> str:
        add, remove = await lists_for(t, mode, org, c)
        attrs = {"NOME": c.get("nome") or "", "COGNOME": c.get("cognome") or ""}
        h = hashlib.sha1(json.dumps([mode, attrs, add], sort_keys=True).encode()).hexdigest()
        b = c.get("brevo") or {}
        if b.get("hash") == h or (not add and not b.get("hash")):  # già allineato, oppure mai inviato a Brevo e nulla da inviare
            await db.race_contacts.update_one({"id": c["id"]}, {"$set": {"brevo.stato": "sincronizzato", "brevo.at": b.get("at") or _iso(), "brevo.error": None}})
            return "invariato"
        await t.upsert_contact(c["email"], attrs, add, remove)
        await db.race_contacts.update_one({"id": c["id"]}, {"$set": {"brevo": {"stato": "sincronizzato", "hash": h, "at": _iso(), "mode": mode, "liste": add, "error": None, "attempts": 0}}})
        return "aggiornato"

    async def process_pending(org_id: Optional[str] = None, limit: int = 300) -> dict:
        out = {"aggiornato": 0, "invariato": 0, "errore": 0}
        t, mode = await transport(org_id)
        try:
            q = {"brevo.stato": {"$in": ["da_sincronizzare", "errore"]}, "brevo.attempts": {"$lt": 8}, **({"org_id": org_id} if org_id else {})}
            orgs = {}
            async for c in db.race_contacts.find(q, {"_id": 0}).limit(limit):
                oid = c["org_id"]
                if oid not in orgs:
                    orgs[oid] = (await _org(oid)) if (await svc(oid))["active"] and not (await org_state(oid))["sospeso"] and not await is_demo(oid) else None
                if not orgs[oid]:
                    continue
                try:
                    out[await sync_contact(t, mode, orgs[oid], c)] += 1
                except Exception as e:  # noqa: BLE001
                    out["errore"] += 1
                    await db.race_contacts.update_one({"id": c["id"]}, {"$set": {"brevo.stato": "errore", "brevo.error": str(e)[:160], "brevo.error_at": _iso()}, "$inc": {"brevo.attempts": 1}})
        finally:
            await t.close()
        return {**out, "mode": mode}

    # ---------------- messaggi ----------------
    def abs_url(u: str) -> str:
        return app_url + u if (u or "").startswith("/") else (u or "")

    async def branding(x: dict) -> dict:
        o = await _org(x["org_id"])
        s, site = o.get("sito") or {}, (x.get("sito") or {}).get("pubblicato") or {}
        g = site.get("grafica") or {}
        live = (x.get("sito") or {}).get("stato") == "pubblicato" and not (x.get("sito") or {}).get("sospeso_admin") and s.get("slug") and x.get("site_slug")
        t = date.today().isoformat()
        sponsor = await ctx["hub"]["live"](x["org_id"], x["event_id"], x, {"email_comunicazioni"})
        return {"org": o, "nome": org_name(o), "logo": abs_url(g.get("logo_url") or s.get("logo_url") or o.get("logo_url") or ""), "colore": g.get("colore_btn") or g.get("colore") or s.get("colore") or "#0f766e",
                "sito_url": (await ctx["links"](x))["evento"] if live else None, "links": await ctx["links"](x), "sponsor": sponsor, "reply_to": s.get("email") if EMAIL_RX.match(s.get("email") or "") else None,
                "legali": s.get("dati_legali") or "", "privacy_url": s.get("privacy_url") or ""}

    def render(m: dict, b: dict, ev: dict, v: dict, order_token: Optional[str], unsub_token: Optional[str]) -> tuple:
        def fill(s: str) -> str:
            for k, val in v.items():
                s = s.replace("{" + k + "}", str(val or ""))
            return s
        subject = fill(m["oggetto"]).replace("\n", " ").strip()
        body = escape(fill(m["testo"])).replace("\n", "<br>")
        btn = {"iscrizione": (race_routes.order_link(b["links"], order_token), "Vedi la tua iscrizione") if order_token else None, "sito": (b["sito_url"], "Vai al sito dell'evento") if b["sito_url"] else None}.get(m.get("pulsante"))
        logo = f"<div style='text-align:center;padding:18px 0'><img src='{escape(b['logo'])}' alt='' style='max-height:72px'></div>" if b["logo"].startswith("https://") else ""
        sp = "".join(f"<img src='{escape(abs_url(p['logo_url']))}' alt='{escape(p['nome'])}' style='max-height:36px;margin:0 8px'>" if abs_url(p.get("logo_url") or "").startswith("https://")
                     else f"<span style='margin:0 8px;font-weight:bold'>{escape(p['nome'])}</span>" for p in b["sponsor"][:8])
        foot = f"Ricevi questa email da {escape(b['nome'])}" + (" perché sei iscritto a " + escape(ev.get("nome") or "") if m["tipo"] == "servizio" else " perché hai dato il consenso a ricevere comunicazioni") + "."
        if b["legali"]:
            foot += "<br>" + escape(b["legali"]).replace("\n", "<br>")
        if b["privacy_url"].startswith("https://"):
            foot += f"<br><a href='{escape(b['privacy_url'])}' style='color:#64748b'>Informativa privacy</a>"
        if m["tipo"] == "promozionale" and unsub_token:
            foot += f"<br><a href='{app_url}/api/public/race/disiscrizione/{unsub_token}' style='color:#64748b'>Non voglio più ricevere queste comunicazioni</a>"
        html = ("<div style='font-family:Arial,sans-serif;max-width:560px;margin:auto;background:#fff;color:#0f172a'>" + logo
                + f"<h2 style='margin:8px 0 14px'>{escape(subject)}</h2><p style='font-size:15px;line-height:1.55'>{body}</p>"
                + (f"<p style='margin:22px 0'><a href='{escape(btn[0])}' style='background:{escape(b['colore'])};color:#fff;padding:11px 20px;border-radius:999px;text-decoration:none;font-weight:bold'>{btn[1]}</a></p>" if btn else "")
                + (f"<div style='margin:24px 0;padding:14px 0;border-top:1px solid #e2e8f0;text-align:center'><div style='font-size:11px;color:#94a3b8;margin-bottom:8px'>Con il sostegno di</div>{sp}</div>" if sp else "")
                + f"<p style='font-size:12px;color:#94a3b8;border-top:1px solid #e2e8f0;padding-top:12px'>{foot}<br>Inviato con CRMEvent Race</p></div>")
        return subject, html

    async def recipients(x: dict, m: dict) -> tuple:
        """Destinatari senza doppioni e motivi di esclusione. Servizio: iscritti all'evento. Promozionale: solo chi ha dato il consenso e non lo ha ritirato."""
        f, ev, out, skipped = m.get("filtri") or {}, await get_event(x["org_id"], x["event_id"]), {}, {"senza_email": 0, "email_non_raggiungibile": 0, "senza_consenso": 0}
        bib_ok = bool((x.get("pettorali") or {}).get("pubblicati"))
        base = {"evento": ev.get("nome") or "", "data_evento": _it(ev.get("data_inizio")), "organizzazione": org_name(await _org(x["org_id"]))}
        blocked = {c["email"]: c async for c in db.race_contacts.find({"org_id": x["org_id"], "$or": [{"bounce": True}, {"disiscritto": True}, {"marketing": True}]}, {"_id": 0})}
        if m["tipo"] == "servizio":
            q = {"org_id": x["org_id"], "race_id": x["id"], "stato": f.get("stato") if f.get("stato") in ("confermata", "in_attesa") else "confermata"}
            if f.get("percorso_id"):
                q["percorso_id"] = str(f["percorso_id"])
            orders = {}
            async for g in db.race_registrations.find(q, {"_id": 0}).sort("created_at", 1):
                if g["order_id"] not in orders:
                    orders[g["order_id"]] = await db.race_orders.find_one({"id": g["order_id"]}, {"_id": 0, "token": 1, "buyer.email": 1}) or {}
                od = orders[g["order_id"]]
                em = (g.get("email") or (od.get("buyer") or {}).get("email") or "").strip().lower()  # senza email propria: scrive a chi ha fatto l'iscrizione
                if not EMAIL_RX.match(em):
                    skipped["senza_email"] += 1
                    continue
                if (blocked.get(em) or {}).get("bounce"):
                    skipped["email_non_raggiungibile"] += 1
                    continue
                if em in out:
                    continue
                out[em] = {"email": em, "nome": g.get("nome") or "", "order_token": od.get("token"), "unsub": None,
                           "vars": {**base, "nome": g.get("nome") or "", "cognome": g.get("cognome") or "", "percorso": g.get("percorso") or "", "pettorale": g.get("pettorale") if bib_ok and g.get("pettorale") is not None else ""}}
        else:
            q = {"org_id": x["org_id"], **({"eventi.race_id": x["id"]} if f.get("solo_evento") else {})}
            async for c in db.race_contacts.find(q, {"_id": 0}):
                if not c.get("marketing") or c.get("disiscritto"):
                    skipped["senza_consenso"] += 1
                    continue
                if c.get("bounce"):
                    skipped["email_non_raggiungibile"] += 1
                    continue
                mine = next((e for e in c.get("eventi") or [] if e["race_id"] == x["id"]), {})
                out[c["email"]] = {"email": c["email"], "nome": c.get("nome") or "", "order_token": None, "unsub": c["unsub_token"],
                                   "vars": {**base, "nome": c.get("nome") or "", "cognome": c.get("cognome") or "", "percorso": mine.get("percorso") or "", "pettorale": ""}}
        return list(out.values()), skipped

    def msg_view(m: dict) -> dict:
        return {k: m.get(k) for k in ("id", "race_id", "tipo", "oggetto", "testo", "pulsante", "filtri", "stato", "programmato_per", "inviato_at", "stats", "automazione", "created_at", "created_by", "mode")}

    async def get_msg(user: dict, mid: str) -> dict:
        m = await db.race_messages.find_one({"org_id": user["org_id"], "id": mid}, {"_id": 0})
        if not m:
            raise HTTPException(status_code=404, detail="Comunicazione non trovata")
        return m

    async def send_one(t, mode: str, m: dict, b: dict, ev: dict, rc: dict, prova: bool = False) -> str:
        subject, html = render(m, b, ev, rc["vars"], rc.get("order_token"), rc.get("unsub"))
        email_utils._assert_safe_email(subject, html)
        if mode == "attivo" and rc["email"].rsplit("@", 1)[-1] in TEST_DOMAINS:
            return "non_spedito_test", None
        mid = await t.send(rc["email"], rc["nome"], ("[PROVA] " if prova else "") + subject, html, b["nome"], b["reply_to"], ["race", f"race-org-{m['org_id'][-8:]}", f"race-msg-{m['id'][:12]}"])
        return ("inviato" if mode == "attivo" else "simulato"), mid

    async def deliver(mid: str) -> None:
        m = await db.race_messages.find_one_and_update({"id": mid, "stato": {"$in": ["programmato", "in_invio"]}}, {"$set": {"stato": "in_invio", "in_invio_at": _iso()}}, return_document=ReturnDocument.AFTER)
        if not m:
            return
        x = await db.race_events.find_one({"org_id": m["org_id"], "id": m["race_id"]}, {"_id": 0})
        st = await org_state(m["org_id"])
        if not x or st["sospeso"] or not (await svc(m["org_id"]))["active"]:
            await db.race_messages.update_one({"id": mid}, {"$set": {"stato": "bloccato", "errore": "Comunicazioni sospese per questa organizzazione"}})
            return
        t, mode = await transport(m["org_id"])
        stats = {"inviati": 0, "simulati": 0, "errori": 0, "non_spediti_test": 0}
        try:
            b, ev = await branding(x), await get_event(x["org_id"], x["event_id"])
            rcs, skipped = await recipients(x, m)
            room = max(0, st["limite_giornaliero"] - await sent_today(m["org_id"]))
            for rc in rcs:
                try:
                    await db.race_message_log.insert_one({"id": uuid.uuid4().hex, "msg_id": mid, "org_id": m["org_id"], "race_id": m["race_id"], "email": rc["email"], "stato": "in_corso", "at": _iso()})
                except DuplicateKeyError:  # già gestito in un invio precedente: mai due email allo stesso indirizzo
                    continue
                if room <= 0:
                    await db.race_message_log.update_one({"msg_id": mid, "email": rc["email"]}, {"$set": {"stato": "errore", "motivo": "limite giornaliero raggiunto"}})
                    stats["errori"] += 1
                    continue
                try:
                    esito, bmid = await send_one(t, mode, m, b, ev, rc)
                    room -= 1
                    await db.race_message_log.update_one({"msg_id": mid, "email": rc["email"]}, {"$set": {"stato": esito, "brevo_message_id": bmid, "at": _iso()}})
                    stats[{"inviato": "inviati", "simulato": "simulati", "non_spedito_test": "non_spediti_test"}[esito]] += 1
                except Exception as e:  # noqa: BLE001
                    stats["errori"] += 1
                    await db.race_message_log.update_one({"msg_id": mid, "email": rc["email"]}, {"$set": {"stato": "errore", "motivo": str(e)[:160]}})
                await asyncio.sleep(0.02 if mode == "attivo" else 0)
            await db.race_message_log.update_many({"msg_id": mid, "stato": "in_corso"}, {"$set": {"stato": "errore", "motivo": "invio interrotto"}})
            tot = await db.race_message_log.count_documents({"msg_id": mid})
            await db.race_messages.update_one({"id": mid}, {"$set": {"stato": "inviato", "inviato_at": _iso(), "mode": mode, "stats.destinatari": tot, "stats.esclusi": skipped},
                                                             "$inc": {f"stats.{k}": n for k, n in stats.items()}})
        except Exception as e:  # noqa: BLE001
            log.warning("race comms deliver: %s", type(e).__name__)
            await db.race_messages.update_one({"id": mid}, {"$set": {"errore": str(e)[:160]}})
        finally:
            await t.close()

    async def comms_view(x: dict) -> dict:
        st, (t, mode) = await org_state(x["org_id"]), await transport(x["org_id"])
        await t.close()
        msgs = [msg_view(m) async for m in db.race_messages.find({"org_id": x["org_id"], "race_id": x["id"]}, {"_id": 0}).sort("created_at", -1).limit(100)]
        auto = {k: {**{f: d[f] for f in ("titolo", "quando", "giorni", "oggetto", "testo")}, "attiva": False, **{f: v for f, v in ((x.get("comunicazioni") or {}).get("automazioni") or {}).get(k, {}).items() if f in ("attiva", "giorni", "oggetto", "testo")}}
                for k, d in AUTOMATIONS.items()}
        return {"mode": mode, "sospeso": st["sospeso"], "limite_giornaliero": st["limite_giornaliero"], "inviati_oggi": await sent_today(x["org_id"]), "messaggi": msgs, "automazioni": auto,
                "variabili": [{"chiave": k, "descrizione": d} for k, d in VARS]}

    @r.get("/race/events/{rid}/comms")
    async def comms_get(rid: str, user: dict = Depends(editor)):
        return await comms_view(await get_race(user, rid))

    def clean_msg(body: MessageIn) -> dict:
        f = body.filtri or {}
        return {"tipo": body.tipo, "oggetto": body.oggetto.strip(), "testo": body.testo.strip(), "pulsante": body.pulsante,
                "filtri": {"stato": f.get("stato") if f.get("stato") in ("confermata", "in_attesa") else "confermata", "percorso_id": str(f["percorso_id"]) if f.get("percorso_id") else None, "solo_evento": bool(f.get("solo_evento"))}}

    @r.post("/race/events/{rid}/comms/preview")
    async def comms_preview(rid: str, body: MessageIn, user: dict = Depends(editor)):
        x = await get_race(user, rid)
        m = {"id": "anteprima", "org_id": x["org_id"], **clean_msg(body)}
        rcs, skipped = await recipients(x, m)
        sample = rcs[0] if rcs else {"vars": {"nome": "Mario", "cognome": "Rossi", "percorso": "", "pettorale": "", "evento": (await get_event(x["org_id"], x["event_id"])).get("nome") or "", "data_evento": "", "organizzazione": ""}, "order_token": "anteprima", "unsub": "anteprima"}
        subject, html = render(m, await branding(x), await get_event(x["org_id"], x["event_id"]), sample["vars"], sample.get("order_token"), sample.get("unsub"))
        try:
            email_utils._assert_safe_email(subject, html)
        except ValueError:
            raise HTTPException(status_code=422, detail="Il testo contiene elementi non ammessi nelle email (moduli o richieste di dati riservati)")
        return {"destinatari": len(rcs), "esclusi": skipped, "oggetto": subject, "html": html}

    @r.post("/race/events/{rid}/comms")
    async def comms_create(rid: str, body: MessageIn, user: dict = Depends(editor)):
        x = await get_race(user, rid)
        m = {"id": uuid.uuid4().hex, "org_id": x["org_id"], "race_id": rid, **clean_msg(body), "stato": "bozza", "stats": {}, "created_at": _iso(), "created_by": user.get("email")}
        await db.race_messages.insert_one({**m})
        return msg_view(m)

    @r.put("/race/comms/{mid}")
    async def comms_update(mid: str, body: MessageIn, user: dict = Depends(editor)):
        m = await get_msg(user, mid)
        if m["stato"] != "bozza":
            raise HTTPException(status_code=409, detail="Puoi modificare solo le comunicazioni in bozza")
        await db.race_messages.update_one({"id": mid}, {"$set": {**clean_msg(body), "updated_at": _iso()}})
        return msg_view(await get_msg(user, mid))

    @r.get("/race/comms/{mid}")
    async def comms_detail(mid: str, user: dict = Depends(editor)):
        m = await get_msg(user, mid)
        rows = await db.race_message_log.find({"msg_id": mid}, {"_id": 0, "email": 1, "stato": 1, "motivo": 1, "eventi": 1, "at": 1}).sort("at", 1).to_list(1000)
        return {**msg_view(m), "destinatari": rows}

    @r.post("/race/comms/{mid}/test")
    async def comms_test(mid: str, user: dict = Depends(editor)):
        """Prova: arriva solo all'indirizzo di chi è collegato."""
        m = await get_msg(user, mid)
        x = await get_race(user, m["race_id"])
        ev = await get_event(x["org_id"], x["event_id"])
        t, mode = await transport(x["org_id"])
        try:
            rc = {"email": user["email"].lower(), "nome": user.get("nome") or "", "order_token": None, "unsub": None,
                  "vars": {"nome": user.get("nome") or "Mario", "cognome": user.get("cognome") or "Rossi", "evento": ev.get("nome") or "", "data_evento": _it(ev.get("data_inizio")), "percorso": "Percorso di esempio", "pettorale": "123", "organizzazione": org_name(await _org(x["org_id"]))}}
            esito, bmid = await send_one(t, mode, m, await branding(x), ev, rc, prova=True)
        except (BrevoError, ValueError) as e:
            raise HTTPException(status_code=502, detail=f"Invio di prova non riuscito: {str(e)[:120]}")
        finally:
            await t.close()
        await db.race_message_log.insert_one({"id": uuid.uuid4().hex, "msg_id": f"prova-{mid}-{uuid.uuid4().hex[:6]}", "org_id": m["org_id"], "race_id": m["race_id"], "email": rc["email"], "stato": esito, "prova": True, "brevo_message_id": bmid, "at": _iso()})
        return {"esito": esito, "a": rc["email"], "mode": mode}

    @r.post("/race/comms/{mid}/send")
    async def comms_send(mid: str, body: SendIn, user: dict = Depends(editor)):
        m = await get_msg(user, mid)
        x = await get_race(user, m["race_id"])
        st = await org_state(x["org_id"])
        if st["sospeso"]:
            raise HTTPException(status_code=403, detail="Le comunicazioni sono sospese per la tua organizzazione: contatta l'assistenza")
        if m["tipo"] == "servizio" and not body.dichiarazione_servizio:
            raise HTTPException(status_code=422, detail="Conferma che si tratta di una comunicazione di servizio legata all'evento")
        rcs, _ = await recipients(x, m)
        if not rcs:
            raise HTTPException(status_code=422, detail="Nessun destinatario per questa comunicazione")
        if len(rcs) + await sent_today(x["org_id"]) > st["limite_giornaliero"]:
            raise HTTPException(status_code=429, detail=f"Supereresti il limite di {st['limite_giornaliero']} email al giorno: riduci i destinatari o programma l'invio per domani")
        when = None
        if body.quando:
            try:
                when = datetime.fromisoformat(body.quando.replace("Z", "+00:00"))
                when = when if when.tzinfo else when.replace(tzinfo=timezone.utc)
            except ValueError:
                raise HTTPException(status_code=422, detail="Data di invio non valida")
            if when < datetime.now(timezone.utc) + timedelta(minutes=2):
                when = None
        res = await db.race_messages.update_one({"id": mid, "stato": "bozza"}, {"$set": {"stato": "programmato", "programmato_per": _iso(when) if when else _iso(), "dichiarazione_servizio": body.dichiarazione_servizio,
                                                                                         "inviato_da": user.get("email"), "stats.previsti": len(rcs)}})
        if not res.modified_count:
            raise HTTPException(status_code=409, detail="Questa comunicazione è già stata inviata o programmata")
        await audit(user, "race_comms_sent" if not when else "race_comms_scheduled", org_id=x["org_id"], detail=f"{m['tipo']} · {len(rcs)} destinatari")
        if not when:
            bg(deliver(mid))
        return msg_view(await get_msg(user, mid))

    @r.post("/race/comms/{mid}/cancel")
    async def comms_cancel(mid: str, user: dict = Depends(editor)):
        res = await db.race_messages.update_one({"org_id": user["org_id"], "id": mid, "stato": {"$in": ["bozza", "programmato"]}, "in_invio_at": {"$exists": False}}, {"$set": {"stato": "annullato", "updated_at": _iso()}})
        if not res.modified_count:
            raise HTTPException(status_code=409, detail="Questa comunicazione non può più essere annullata")
        return msg_view(await get_msg(user, mid))

    @r.put("/race/events/{rid}/comms/automations")
    async def comms_automations(rid: str, body: AutomationsIn, user: dict = Depends(editor)):
        x = await get_race(user, rid)
        out = {}
        for k, d in AUTOMATIONS.items():
            a = body.automazioni.get(k) if isinstance(body.automazioni.get(k), dict) else {}
            try:
                g = min(60, max(0, int(a.get("giorni", d["giorni"]))))
            except (TypeError, ValueError):
                g = d["giorni"]
            out[k] = {"attiva": bool(a.get("attiva")), "giorni": g, "oggetto": str(a.get("oggetto") or d["oggetto"])[:150], "testo": str(a.get("testo") or d["testo"])[:8000]}
        await db.race_events.update_one({"id": rid}, {"$set": {"comunicazioni.automazioni": out, "updated_at": _iso()}})
        return await comms_view(await get_race(user, rid))

    # ---------------- archivio: pagine dell'organizzatore ----------------
    def contact_view(c: dict, names: dict) -> dict:
        return {"id": c["id"], "email": c["email"], "nome": c.get("nome") or "", "cognome": c.get("cognome") or "", "cellulare": c.get("cellulare") or "", "marketing": bool(c.get("marketing")) and not c.get("disiscritto"),
                "marketing_at": c.get("marketing_at"), "marketing_fonte": c.get("marketing_fonte"), "disiscritto": bool(c.get("disiscritto")), "bounce": bool(c.get("bounce")),
                "eventi": [{**e, "evento": names.get(e["race_id"], "")} for e in c.get("eventi") or []], "sync": (c.get("brevo") or {}).get("stato") or "da_sincronizzare", "created_at": c.get("created_at")}

    async def race_names(org_id: str) -> dict:
        out = {}
        async for x in db.race_events.find({"org_id": org_id}, {"_id": 0, "id": 1, "event_id": 1}):
            out[x["id"]] = (await get_event(org_id, x["event_id"])).get("nome") or ""
        return out

    def contact_query(org_id: str, q: str, race_id: str, consenso: str) -> dict:
        f = {"org_id": org_id}
        if q.strip():
            rx = {"$regex": re.escape(q.strip()[:60]), "$options": "i"}
            f["$or"] = [{"email": rx}, {"nome": rx}, {"cognome": rx}]
        if race_id:
            f["eventi.race_id"] = race_id
        if consenso == "si":
            f.update(marketing=True, disiscritto={"$ne": True})
        elif consenso == "no":
            f["$and"] = [{"$or": [{"marketing": {"$ne": True}}, {"disiscritto": True}]}]
        return f

    @r.get("/race/contacts")
    async def contacts(q: str = "", race_id: str = "", consenso: str = "", page: int = 1, user: dict = Depends(editor)):
        org_id = user["org_id"]
        if not await db.race_contacts.find_one({"org_id": org_id}, {"_id": 1}) and await db.race_registrations.find_one({"org_id": org_id}, {"_id": 1}):
            await rebuild(org_id)
        f, names = contact_query(org_id, q, race_id, consenso), await race_names(org_id)
        rows = await db.race_contacts.find(f, {"_id": 0}).sort([("cognome", 1), ("nome", 1)]).skip((max(1, page) - 1) * 50).limit(50).to_list(50)
        t, mode = await transport(org_id)
        await t.close()
        return {"totale": await db.race_contacts.count_documents(f), "page": max(1, page), "per_page": 50, "contatti": [contact_view(c, names) for c in rows], "mode": mode,
                "riepilogo": {"tutti": await db.race_contacts.count_documents({"org_id": org_id}), "con_consenso": await db.race_contacts.count_documents({"org_id": org_id, "marketing": True, "disiscritto": {"$ne": True}}),
                              "da_sincronizzare": await db.race_contacts.count_documents({"org_id": org_id, "brevo.stato": {"$in": ["da_sincronizzare", "errore"]}})},
                "eventi": [{"id": k, "nome": v} for k, v in names.items()]}

    @r.get("/race/contacts/export")
    async def contacts_export(q: str = "", race_id: str = "", consenso: str = "", user: dict = Depends(editor)):
        names, buf = await race_names(user["org_id"]), io.StringIO()
        w = csv.writer(buf, delimiter=";")
        w.writerow(["Cognome", "Nome", "Email", "Cellulare", "Eventi", "Consenso comunicazioni", "Data consenso", "Fonte consenso", "Disiscritto"])
        async for c in db.race_contacts.find(contact_query(user["org_id"], q, race_id, consenso), {"_id": 0}).sort([("cognome", 1), ("nome", 1)]):
            v = contact_view(c, names)
            w.writerow([("'" + str(s)) if str(s)[:1] in "=+-@" else s for s in (v["cognome"], v["nome"], v["email"], v["cellulare"], " | ".join(sorted({e["evento"] for e in v["eventi"]})), "sì" if v["marketing"] else "no", (v["marketing_at"] or "")[:10], v["marketing_fonte"] or "", "sì" if v["disiscritto"] else "no")])
        await audit(user, "race_contacts_exported", org_id=user["org_id"])
        return StreamingResponse(iter(["\ufeff" + buf.getvalue()]), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="partecipanti.csv"'})

    @r.post("/race/contacts/rebuild")
    async def contacts_rebuild(user: dict = Depends(editor)):
        n = await rebuild(user["org_id"])
        return {"aggiornati": n, "brevo": await process_pending(user["org_id"], 2000)}

    @r.put("/race/contacts/{cid}/marketing")
    async def contact_marketing(cid: str, body: ConsentIn, user: dict = Depends(editor)):
        """L'organizzatore può solo registrare il ritiro del consenso: il consenso lo può dare soltanto la persona."""
        if body.consenso:
            raise HTTPException(status_code=422, detail="Il consenso può essere dato solo dal partecipante, durante l'iscrizione")
        res = await db.race_contacts.update_one({"org_id": user["org_id"], "id": cid}, {"$set": {"disiscritto": True, "disiscritto_at": _iso(), "disiscritto_da": user.get("email"), "brevo.stato": "da_sincronizzare", "brevo.attempts": 0}})
        if not res.matched_count:
            raise HTTPException(status_code=404, detail="Contatto non trovato")
        await audit(user, "race_contact_consent_revoked", org_id=user["org_id"])
        bg(process_pending(user["org_id"], 50))
        return {"ok": True}

    # ---------------- pubblico: disiscrizione ----------------
    def page(title: str, body: str) -> HTMLResponse:
        return HTMLResponse(f"<!doctype html><html lang='it'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><meta name='robots' content='noindex'><title>{escape(title)}</title></head>"
                            f"<body style='font-family:Arial,sans-serif;background:#f8fafc;margin:0;padding:40px 16px;color:#0f172a'><div style='max-width:460px;margin:auto;background:#fff;border-radius:16px;padding:28px;text-align:center'>"
                            f"<h1 style='font-size:20px'>{escape(title)}</h1>{body}</div></body></html>")

    @r.get("/public/race/disiscrizione/{token}")
    async def unsub_page(token: str):
        c = await db.race_contacts.find_one({"unsub_token": token}, {"_id": 0, "org_id": 1, "disiscritto": 1})
        if not c:
            return page("Collegamento non valido", "<p>Questo collegamento non è più valido.</p>")
        name = escape(org_name(await _org(c["org_id"])))
        if c.get("disiscritto"):
            return page("Disiscrizione confermata", f"<p>Non riceverai più comunicazioni promozionali da {name}.</p>")
        return page("Vuoi disiscriverti?", f"<p>Non riceverai più comunicazioni promozionali da {name}. Continuerai a ricevere le informazioni di servizio sugli eventi a cui sei iscritto.</p>"
                    f"<form method='post'><button style='background:#0f172a;color:#fff;border:0;border-radius:999px;padding:12px 22px;font-size:15px;font-weight:bold;cursor:pointer' data-testid='unsub-confirm'>Conferma disiscrizione</button></form>")

    @r.post("/public/race/disiscrizione/{token}")
    async def unsub_do(token: str):
        c = await db.race_contacts.find_one_and_update({"unsub_token": token}, {"$set": {"disiscritto": True, "disiscritto_at": _iso(), "disiscritto_da": "partecipante", "brevo.stato": "da_sincronizzare", "brevo.attempts": 0}})
        if not c:
            return page("Collegamento non valido", "<p>Questo collegamento non è più valido.</p>")
        bg(process_pending(c["org_id"], 50))
        return page("Disiscrizione confermata", f"<p>Non riceverai più comunicazioni promozionali da {escape(org_name(await _org(c['org_id'])))}.</p>")

    # ---------------- eventi di consegna (webhook Brevo) ----------------
    async def on_event(e: dict) -> None:
        norm, email = normalize_event(e.get("event", "")), (e.get("email") or "").strip().lower()
        mid = e.get("message-id") or e.get("messageId")
        if mid and norm:
            row = await db.race_message_log.find_one_and_update({"brevo_message_id": mid, f"eventi.{norm}": {"$exists": False}}, {"$set": {f"eventi.{norm}": _iso()}})
            if row and not row.get("prova"):
                await db.race_messages.update_one({"id": row["msg_id"]}, {"$inc": {f"stats.{norm}": 1}})
        flag = {"unsubscribed": {"disiscritto": True, "disiscritto_at": _iso(), "disiscritto_da": "brevo"}, "hard_bounce": {"bounce": True}, "invalid_email": {"bounce": True}, "spam": {"disiscritto": True, "disiscritto_at": _iso(), "disiscritto_da": "segnalazione spam"}}.get(norm)
        if flag and email:
            await db.race_contacts.update_many({"email": email}, {"$set": {**flag, "brevo.stato": "da_sincronizzare", "brevo.attempts": 0}})

    # ---------------- attività programmate ----------------
    async def tick() -> dict:
        out = {"programmati": 0, "ripresi": 0, "automazioni": 0}
        now = _iso()
        async for m in db.race_messages.find({"stato": "programmato", "programmato_per": {"$lte": now}}, {"_id": 0, "id": 1}).limit(50):
            await deliver(m["id"])
            out["programmati"] += 1
        async for m in db.race_messages.find({"stato": "in_invio", "in_invio_at": {"$lt": _iso(datetime.now(timezone.utc) - timedelta(minutes=10))}}, {"_id": 0, "id": 1}).limit(20):
            await deliver(m["id"])
            out["ripresi"] += 1
        today = date.today()
        async for x in db.race_events.find({"comunicazioni.automazioni": {"$exists": True}, "demo": {"$ne": True}}, {"_id": 0}):
            ev = await get_event(x["org_id"], x["event_id"])
            try:
                d0 = date.fromisoformat((ev.get("data_inizio") or "")[:10])
            except ValueError:
                continue
            for k, a in (x["comunicazioni"]["automazioni"] or {}).items():
                if k not in AUTOMATIONS or not a.get("attiva"):
                    continue
                due = d0 - timedelta(days=a["giorni"]) if AUTOMATIONS[k]["quando"] == "prima" else d0 + timedelta(days=a["giorni"])
                if not (due <= today <= due + timedelta(days=1)) or (AUTOMATIONS[k]["quando"] == "prima" and today > d0):
                    continue
                m = {"id": uuid.uuid4().hex, "org_id": x["org_id"], "race_id": x["id"], "tipo": "servizio", "oggetto": a["oggetto"], "testo": a["testo"], "pulsante": "iscrizione", "filtri": {"stato": "confermata"},
                     "stato": "programmato", "programmato_per": now, "automazione": k, "dichiarazione_servizio": True, "stats": {}, "created_at": now, "created_by": "automazione"}
                try:
                    await db.race_messages.insert_one({**m})
                except DuplicateKeyError:  # già inviata per questo evento
                    continue
                await deliver(m["id"])
                out["automazioni"] += 1
        out["brevo"] = await process_pending(None, 500)
        return out

    @r.post("/cron/race-comms-tick")
    async def cron_tick(authorization: Optional[str] = Header(default=None)):
        if not cron_secret or not secrets.compare_digest(authorization or "", f"Bearer {cron_secret}"):
            raise HTTPException(status_code=401, detail="unauthorized")
        bg(tick())
        return {"ok": True}

    # ---------------- Super Admin ----------------
    @r.get("/platform/race/comms")
    async def sa_overview(admin: dict = Depends(sa)):
        s, (t, mode) = await settings(), await transport()
        await t.close()
        since = (date.today() - timedelta(days=30)).isoformat()
        sent = {d["_id"]: d async for d in db.race_message_log.aggregate([{"$match": {"at": {"$gte": since}, "prova": {"$ne": True}}}, {"$group": {"_id": "$org_id", "inviati": {"$sum": {"$cond": [{"$in": ["$stato", ["inviato", "simulato"]]}, 1, 0]}},
                                                                                                                                        "errori": {"$sum": {"$cond": [{"$eq": ["$stato", "errore"]}, 1, 0]}}}}])}
        cont = {d["_id"]: d async for d in db.race_contacts.aggregate([{"$group": {"_id": "$org_id", "contatti": {"$sum": 1}, "con_consenso": {"$sum": {"$cond": [{"$and": [{"$eq": ["$marketing", True]}, {"$ne": ["$disiscritto", True]}]}, 1, 0]}},
                                                                                 "errori_sync": {"$sum": {"$cond": [{"$eq": ["$brevo.stato", "errore"]}, 1, 0]}}, "da_sincronizzare": {"$sum": {"$cond": [{"$eq": ["$brevo.stato", "da_sincronizzare"]}, 1, 0]}}}}])}
        rows = []
        for oid in sorted(set(sent) | set(cont)):
            st = await org_state(oid)
            rows.append({"org_id": oid, "org": (await _org(oid)).get("nome"), **{k: (cont.get(oid) or {}).get(k, 0) for k in ("contatti", "con_consenso", "errori_sync", "da_sincronizzare")},
                         "inviati_30g": (sent.get(oid) or {}).get("inviati", 0), "errori_30g": (sent.get(oid) or {}).get("errori", 0), "inviati_oggi": await sent_today(oid), **st})
        return {"mode": mode, "chiave_presente": bool((os.environ.get("BREVO_API_KEY") or "").strip()), "impostazioni": s, "organizzazioni": rows,
                "liste_create": await db.race_brevo_map.count_documents({"mode": mode, "kind": {"$ne": "folder"}}), "cartelle_create": await db.race_brevo_map.count_documents({"mode": mode, "kind": "folder"})}

    @r.put("/platform/race/comms/settings")
    async def sa_settings(body: SettingsIn, admin: dict = Depends(sa)):
        upd = {f"value.{k}": v for k, v in body.model_dump(exclude_none=True).items()}
        if upd:
            await db.settings.update_one({"key": "race_comms"}, {"$set": upd}, upsert=True)
            await audit(admin, "race_comms_settings", detail=", ".join(f"{k.split('.')[1]}={v}" for k, v in upd.items()))
        return await settings()

    @r.put("/platform/race/comms/orgs/{org_id}")
    async def sa_org(org_id: str, body: OrgCommsIn, admin: dict = Depends(sa)):
        if not await db.organizations.find_one({"id": org_id}, {"_id": 1}):
            raise HTTPException(status_code=404, detail="Organizzazione non trovata")
        upd = body.model_dump(exclude_none=True)
        if upd:
            await db.race_comms_orgs.update_one({"org_id": org_id}, {"$set": upd}, upsert=True)
            await audit(admin, "race_comms_org", org_id=org_id, detail=str(upd))
        return await org_state(org_id)

    @r.post("/platform/race/comms/check")
    async def sa_check(admin: dict = Depends(sa)):
        """Verifica di sola lettura: piano, crediti, mittente e limiti. Non crea né modifica nulla su Brevo."""
        key = (os.environ.get("BREVO_API_KEY") or "").strip()
        if not key:
            return {"chiave_presente": False, "esito": "Chiave Brevo non presente in questo ambiente: le comunicazioni restano in simulazione."}
        make = ctx.get("brevo_factory")
        t = make(key) if make else Real(key)
        try:
            return {"chiave_presente": True, "esito": "Collegamento riuscito", **await t.check()}
        except BrevoError as e:
            return {"chiave_presente": True, "esito": f"Brevo ha risposto con un errore ({e.status})"}
        except httpx.HTTPError:
            return {"chiave_presente": True, "esito": "Brevo non raggiungibile"}
        finally:
            await t.close()

    @r.post("/platform/race/comms/retry")
    async def sa_retry(admin: dict = Depends(sa)):
        await db.race_contacts.update_many({"brevo.stato": "errore"}, {"$set": {"brevo.attempts": 0}})
        return await process_pending(None, 2000)

    return {"router": r, "ensure_indexes": ensure_indexes, "touch_order": touch_order, "on_event": on_event, "tick": tick}
