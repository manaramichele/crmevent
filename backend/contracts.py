"""Documenti contrattuali (NDA, DPA): modelli versionati, stati, accettazione elettronica, PDF immutabile, archivio.
Solo aggiunte: collezioni contract_templates, contract_agreements, contract_intents, contract_counters, platform_settings, security_incidents."""
import asyncio
import base64
import hashlib
import logging
import re
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional, List
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

import contracts_pdf
import storage_utils
from contract_texts import NDA_V1

logger = logging.getLogger("crmevent.contracts")
ROME = ZoneInfo("Europe/Rome")
DOCS = {
    "nda": {"label": "Accordo di riservatezza", "prefix": "NDA", "title": "Accordo di riservatezza reciproco (NDA)"},
    "dpa": {"label": "Accordo sul trattamento dei dati (DPA)", "prefix": "DPA", "title": "Data Processing Agreement (DPA)"},
}
STATUS_LABEL = {"bozza": "BOZZA", "da_accettare": "DA ACCETTARE", "accettato": "ACCETTATO", "archiviato": "ARCHIVIATO"}
CHECKBOX_TEXT = ("Dichiaro di aver letto e accettato l'accordo di riservatezza reciproco di CRMEvent.it e di disporre dei poteri "
                 "necessari per rappresentare la mia organizzazione.")
FORNITORE_FIELDS = ("nominativo", "partita_iva", "codice_fiscale", "indirizzo", "cap", "comune", "provincia", "nazione", "email", "pec")
FORNITORE_REQUIRED = {"nominativo": "Nominativo o ragione sociale", "partita_iva": "Partita IVA", "codice_fiscale": "Codice fiscale", "indirizzo": "Indirizzo",
                      "cap": "CAP", "comune": "Comune", "provincia": "Provincia", "nazione": "Nazione", "email": "Email"}
# Dati già pubblici nelle pagine legali di CRMEvent: codice fiscale e PEC vanno completati dal Super Admin.
FORNITORE_DEFAULT = {"nominativo": "Michele Manara", "partita_iva": "02671780340", "codice_fiscale": "", "indirizzo": "Strada Due Castagne, 39", "cap": "43124",
                     "comune": "Parma", "provincia": "PR", "nazione": "Italia", "email": "support@crmevent.it", "pec": "", "verified": False}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _s(v) -> str:
    return str(v or "").strip()


def _sede(p: dict) -> str:
    city = " ".join(x for x in (_s(p.get("cap")), _s(p.get("comune"))) if x)
    if _s(p.get("provincia")):
        city = f"{city} ({_s(p['provincia'])})".strip()
    return ", ".join(x for x in (_s(p.get("indirizzo")), city, _s(p.get("nazione_label") or p.get("nazione"))) if x)


def _fmt_dt(iso: Optional[str]) -> str:
    return datetime.fromisoformat(iso).astimezone(ROME).strftime("%d/%m/%Y %H:%M:%S (ora italiana)") if iso else "—"


def _safe_name(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "", (s or "Organizzazione").title())[:60] or "Organizzazione"


class TemplateIn(BaseModel):
    version: str = Field(min_length=1, max_length=20, pattern=r"^[0-9]+(\.[0-9]+){0,2}$")
    title: str = Field(min_length=3, max_length=160)
    body: str = Field(min_length=200, max_length=200000)
    note: Optional[str] = Field(default=None, max_length=600)


class PublishIn(BaseModel):
    confirm: bool = False
    requires_reacceptance: bool = True


class SettingsIn(BaseModel):
    nda_enabled: bool = False
    dpa_enabled: bool = False


class FornitoreIn(BaseModel):
    nominativo: str = Field(default="", max_length=200)
    partita_iva: str = Field(default="", max_length=30)
    codice_fiscale: str = Field(default="", max_length=30)
    indirizzo: str = Field(default="", max_length=200)
    cap: str = Field(default="", max_length=12)
    comune: str = Field(default="", max_length=120)
    provincia: str = Field(default="", max_length=60)
    nazione: str = Field(default="", max_length=80)
    email: str = Field(default="", max_length=160)
    pec: str = Field(default="", max_length=160)
    verified: bool = False


class AcceptIn(BaseModel):
    declaration: bool = False
    version: str


class IncidentIn(BaseModel):
    titolo: str = Field(min_length=3, max_length=200)
    descrizione: str = Field(default="", max_length=6000)
    data_rilevazione: str = Field(min_length=10, max_length=40)
    gravita: str = Field(default="media", pattern="^(bassa|media|alta|critica)$")
    stato: str = Field(default="aperto", pattern="^(aperto|in_verifica|chiuso)$")
    org_ids: List[str] = []
    azioni: str = Field(default="", max_length=6000)
    comunicazioni: str = Field(default="", max_length=6000)


def build(db, deps: dict):
    r = APIRouter(prefix="/api")
    sa, audit = deps["require_superadmin"], deps["record_audit"]

    async def ensure():
        await db.contract_agreements.create_index([("org_id", 1), ("doc", 1), ("version", 1)], unique=True)
        await db.contract_agreements.create_index("number", unique=True)
        await db.contract_templates.create_index([("doc", 1), ("version", 1)], unique=True)
        if not await db.contract_templates.find_one({"doc": "nda"}, {"_id": 1}):
            await db.contract_templates.insert_one({"id": uuid.uuid4().hex, "doc": "nda", "version": "1.0", "title": DOCS["nda"]["title"], "body": NDA_V1,
                                                    "status": "draft", "requires_reacceptance": True, "created_at": _now().isoformat(), "updated_at": _now().isoformat(), "by": "sistema"})
        if not await db.platform_settings.find_one({"id": "fornitore"}, {"_id": 1}):
            await db.platform_settings.insert_one({"id": "fornitore", **FORNITORE_DEFAULT, "updated_at": _now().isoformat()})

    # ---------- dati di base ----------
    async def settings() -> dict:
        d = await db.platform_settings.find_one({"id": "contracts"}, {"_id": 0}) or {}
        return {"nda_enabled": bool(d.get("nda_enabled")), "dpa_enabled": bool(d.get("dpa_enabled"))}

    async def fornitore() -> dict:
        d = await db.platform_settings.find_one({"id": "fornitore"}, {"_id": 0}) or {}
        f = {k: _s(d.get(k)) for k in FORNITORE_FIELDS}
        f["verified"] = bool(d.get("verified"))
        f["missing"] = [lbl for k, lbl in FORNITORE_REQUIRED.items() if not f[k]]
        f["ready"] = not f["missing"] and f["verified"]
        return f

    async def published(doc: str) -> Optional[dict]:
        return await db.contract_templates.find_one({"doc": doc, "status": "published"}, {"_id": 0})

    async def valid_versions(doc: str) -> set:
        """Versioni la cui accettazione vale ancora: dalla più recente indietro fino alla prima che richiede nuova accettazione."""
        out = set()
        for t in await db.contract_templates.find({"doc": doc, "status": {"$in": ["published", "superseded"]}}, {"_id": 0, "version": 1, "requires_reacceptance": 1}).sort("published_at", -1).to_list(500):
            out.add(t["version"])
            if t.get("requires_reacceptance", True):
                break
        return out

    async def org_party(org: dict) -> dict:
        b = org.get("billing") or {}
        privato = (b.get("tipo") or "azienda") == "privato"
        email = _s(b.get("email_fatturazione"))
        if not email and org.get("owner_user_id"):
            email = _s((await db.users.find_one({"user_id": org["owner_user_id"]}, {"_id": 0, "email": 1}) or {}).get("email"))
        p = {"ragione_sociale": " ".join(x for x in (_s(b.get("nome")), _s(b.get("cognome"))) if x) if privato else _s(b.get("ragione_sociale")),
             "indirizzo": _s(b.get("indirizzo")), "cap": _s(b.get("cap")), "comune": _s(b.get("citta")), "provincia": _s(b.get("provincia")),
             "nazione": _s(b.get("paese")).upper(), "nazione_label": {"IT": "Italia"}.get(_s(b.get("paese")).upper(), _s(b.get("paese")).upper()), "partita_iva": _s(b.get("partita_iva")), "codice_fiscale": _s(b.get("codice_fiscale")).upper(),
             "rappresentante": _s(b.get("legale_rappresentante")), "email": email, "pec": _s(b.get("pec")), "tipo": "privato" if privato else "azienda"}
        it = p["nazione"] in ("", "IT")
        need = [("ragione_sociale", "Nome e cognome" if privato else "Ragione sociale"), ("indirizzo", "Indirizzo"), ("cap", "CAP"), ("comune", "Comune"),
                ("nazione", "Nazione"), ("rappresentante", "Legale rappresentante o soggetto autorizzato"), ("email", "Email")]
        if it:
            need[4:4] = [("provincia", "Provincia")]
        miss = [lbl for k, lbl in need if not p[k]]
        if not p["codice_fiscale"] and (it or not p["partita_iva"]):
            miss.append("Codice fiscale" if it else "Identificativo fiscale")
        p["missing"] = miss
        return p

    def fill(body: str, tpl: dict, forn: dict, orgp: dict, ag: Optional[dict]) -> str:
        na = "[da completare]" if not ag else "—"
        v = lambda x: _s(x) or na  # noqa: E731
        ctx = {"VERSIONE_DOCUMENTO": tpl["version"], "ID_DOCUMENTO": ag["number"] if ag else "sarà assegnato all'accettazione",
               "FORNITORE_RAGIONE_SOCIALE": v(forn.get("nominativo")), "FORNITORE_SEDE_LEGALE": v(_sede(forn)), "FORNITORE_PARTITA_IVA": v(forn.get("partita_iva")),
               "FORNITORE_CODICE_FISCALE": v(forn.get("codice_fiscale")), "FORNITORE_EMAIL": v(forn.get("email")), "FORNITORE_PEC": _s(forn.get("pec")) or "—",
               "ORGANIZZATORE_RAGIONE_SOCIALE": v(orgp.get("ragione_sociale")), "ORGANIZZATORE_SEDE_LEGALE": v(_sede(orgp)),
               "ORGANIZZATORE_PARTITA_IVA": _s(orgp.get("partita_iva")) or "non presente", "ORGANIZZATORE_CODICE_FISCALE": v(orgp.get("codice_fiscale") or (orgp.get("partita_iva") if orgp.get("nazione") not in ("", "IT") else "")),
               "ORGANIZZATORE_RAPPRESENTANTE": v(orgp.get("rappresentante")), "ORGANIZZATORE_EMAIL": v(orgp.get("email")), "ORGANIZZATORE_PEC": _s(orgp.get("pec")) or "—",
               "NOME_COGNOME_UTENTE": ag["user_name"] if ag else "—", "EMAIL_UTENTE": ag["user_email"] if ag else "—",
               "DATA_ORA_ACCETTAZIONE": _fmt_dt(ag["accepted_at"]) if ag else "—", "STATO_DOCUMENTO": "ACCETTATO" if ag else "BOZZA – documento non accettato"}
        return re.sub(r"\[([A-Z_]+)\]", lambda m: ctx.get(m.group(1), m.group(0)), body)

    def header(doc: str, version: str, number: Optional[str]) -> str:
        return f"{DOCS[doc]['label']} · v{version} · {number or 'BOZZA'}"

    async def agreements(org_id: str, doc: str) -> list:
        return await db.contract_agreements.find({"org_id": org_id, "doc": doc}, {"_id": 0, "text": 0, "evidence": 0}).sort("accepted_at", -1).to_list(200)

    async def status_of(org: dict, doc: str) -> dict:
        tpl = await published(doc)
        ags = await agreements(org["id"], doc)
        valid = await valid_versions(doc)
        cur = next((a for a in ags if a["version"] in valid), None)
        kind = await deps["sub_kind"](org)
        if kind == "internal":
            st = "bozza"
        elif kind == "active":
            st = "accettato" if cur else "da_accettare"
        elif kind == "trial":
            st = "bozza"
        else:
            st = "archiviato" if ags else "bozza"
        shown = cur if st == "accettato" else (ags[0] if st == "archiviato" and ags else None)
        return {"status": st, "kind": kind, "tpl": tpl, "agreements": ags, "current": shown}

    def _pub(a: dict) -> dict:
        return {k: a.get(k) for k in ("id", "doc", "number", "version", "accepted_at", "user_name", "user_email", "user_role", "sha256", "method", "filename", "email_status")}

    # ---------- generazione del documento definitivo ----------
    async def _number(doc: str, year: int) -> str:
        c = await db.contract_counters.find_one_and_update({"_id": f"{doc}-{year}"}, {"$inc": {"seq": 1}}, upsert=True, return_document=True)
        return f"{DOCS[doc]['prefix']}-{year}-{c['seq']:06d}"

    async def finalize(org: dict, doc: str, tpl: dict, actor: dict, accepted_at: str, method: str, evidence: dict) -> dict:
        q = {"org_id": org["id"], "doc": doc, "version": tpl["version"]}
        ex = await db.contract_agreements.find_one(q, {"_id": 0})
        if ex:
            return ex
        forn, orgp = await fornitore(), await org_party(org)
        if not forn["ready"] or orgp["missing"]:
            raise HTTPException(status_code=409, detail={"code": "contract_data_missing", "missing": orgp["missing"],
                                                         "message": "Per generare il tuo accordo di riservatezza definitivo, completa i dati anagrafici e fiscali della tua organizzazione."
                                                         if orgp["missing"] else "Il documento definitivo non è ancora disponibile: i dati del Fornitore sono in fase di verifica."})
        number = await _number(doc, datetime.fromisoformat(accepted_at).astimezone(ROME).year)
        ag = {"id": uuid.uuid4().hex, "doc": doc, "number": number, "org_id": org["id"], "org_name": org.get("nome"), "version": tpl["version"], "template_id": tpl["id"],
              "title": tpl["title"], "user_id": actor["user_id"], "user_name": actor["name"], "user_email": actor["email"], "user_role": actor["role"],
              "accepted_at": accepted_at, "method": method, "status": "accettato",
              "fornitore": {k: forn[k] for k in FORNITORE_FIELDS}, "organizzatore": {k: v for k, v in orgp.items() if k != "missing"},
              "evidence": {**evidence, "checkbox_text": CHECKBOX_TEXT, "template_sha256": hashlib.sha256(tpl["body"].encode()).hexdigest()}, "created_at": _now().isoformat()}
        ag["text"] = fill(tpl["body"], tpl, forn, orgp, ag)
        pdf = await asyncio.to_thread(contracts_pdf.render, ag["text"], header=header(doc, tpl["version"], number), logo_path=deps["logo_path"], draft=False)
        ag["sha256"] = hashlib.sha256(pdf).hexdigest()
        ag["filename"] = f"CRMEvent_{DOCS[doc]['prefix']}_{_safe_name(orgp['ragione_sociale'] or org.get('nome'))}_{number}.pdf"
        saved = await asyncio.to_thread(storage_utils.save, f"contracts/{org['id']}/{number}.pdf", pdf, "application/pdf")
        ag["pdf"] = {"path": saved["path"], "backend": saved.get("backend"), "size": len(pdf)}
        try:
            await db.contract_agreements.insert_one(dict(ag))
        except DuplicateKeyError:
            return await db.contract_agreements.find_one(q, {"_id": 0})
        await audit({**actor, "role": actor.get("platform_role") or "user"}, "contract_accepted", org_id=org["id"], org_name=org.get("nome"),
                    detail=f"{DOCS[doc]['label']} v{tpl['version']} · {number} · {method}")
        asyncio.create_task(_confirm_email(ag, pdf))
        return ag

    async def _confirm_email(ag: dict, pdf: bytes):
        """Conferma via email con il PDF allegato: una sola volta per accordo."""
        got = await db.contract_agreements.find_one_and_update({"id": ag["id"], "email_status": {"$exists": False}}, {"$set": {"email_status": "sending"}})
        if not got:
            return
        try:
            html = deps["link_email"](name=ag["user_name"], cta_label="Apri l'accordo", url=f"{deps['app_url']}/profilo?tab={ag['doc']}",
                                      intro=f"confermiamo l'accettazione elettronica del documento «{DOCS[ag['doc']]['label']}» versione {ag['version']} per {ag['org_name']}. "
                                            f"Identificativo: {ag['number']} · {_fmt_dt(ag['accepted_at'])}. In allegato trovi il documento definitivo in PDF.",
                                      footer_note="Il documento resta sempre consultabile, scaricabile e stampabile dalla sezione Account e sicurezza di CRMEvent.")
            await deps["send_email"](to=ag["user_email"], subject=f"CRMEvent – {DOCS[ag['doc']]['label']} accettato ({ag['number']})", html=html,
                                     attachments=[{"filename": ag["filename"], "content": base64.b64encode(pdf).decode()}])
            st = "sent"
        except Exception as e:  # noqa: BLE001
            logger.error(f"contract confirmation email failed: {type(e).__name__}")
            st = "failed"
        await db.contract_agreements.update_one({"id": ag["id"]}, {"$set": {"email_status": st, "email_at": _now().isoformat()}})

    async def _read_pdf(ag: dict) -> bytes:
        data, _ = await asyncio.to_thread(storage_utils.read, ag["pdf"]["path"], ag["pdf"].get("backend"), "application/pdf")
        if hashlib.sha256(data).hexdigest() != ag["sha256"]:
            raise HTTPException(status_code=500, detail="Verifica di integrità del documento non riuscita")
        return data

    def _pdf_response(data: bytes, filename: str, inline: bool) -> Response:
        return Response(content=data, media_type="application/pdf", headers={
            "Content-Disposition": f'{"inline" if inline else "attachment"}; filename="{filename}"', "Cache-Control": "private, no-store"})

    async def _draft_pdf(org: Optional[dict], doc: str, tpl: dict) -> bytes:
        orgp = await org_party(org) if org else {}
        text = fill(tpl["body"], tpl, await fornitore(), orgp, None)
        return await asyncio.to_thread(contracts_pdf.render, text, header=header(doc, tpl["version"], None), logo_path=deps["logo_path"], draft=True)

    # ---------- checkout: intenzione di accettazione ----------
    def _is_rep(user: dict) -> bool:
        return user.get("org_role") == "admin_org" and user.get("role") != "superadmin" and not user.get("support")

    async def checkout_required(org: dict, user: dict) -> Optional[dict]:
        if not (await settings())["nda_enabled"] or not _is_rep(user):
            return None
        st = await status_of(org, "nda")
        valid = await valid_versions("nda")
        if not st["tpl"] or st["kind"] == "internal" or any(a["version"] in valid for a in st["agreements"]):
            return None
        if (await org_party(org))["missing"] or not (await fornitore())["ready"]:
            return None
        return st["tpl"]

    async def record_intent(org: dict, user: dict, tpl: dict, request: Request, session_id: str):
        await db.contract_intents.insert_one({"id": uuid.uuid4().hex, "org_id": org["id"], "doc": "nda", "version": tpl["version"], "session_id": session_id,
                                              "user_id": user["user_id"], "user_name": user.get("name") or user.get("email"), "user_email": user.get("email"),
                                              "user_role": user.get("org_role"), "created_at": _now().isoformat(),
                                              "evidence": _evidence(request, {"stripe_session_id": session_id})})

    def _evidence(request: Request, extra: Optional[dict] = None) -> dict:
        return {"ip": deps["client_ip"](request), "user_agent": (request.headers.get("user-agent") or "")[:400], **(extra or {})}

    async def finalize_pending(org_id: str):
        """Accettazione espressa al checkout: il definitivo nasce solo ad abbonamento attivo e pagamento confermato."""
        it = await db.contract_intents.find_one({"org_id": org_id, "confirmed_at": {"$exists": True}, "used_at": {"$exists": False}}, {"_id": 0}, sort=[("created_at", -1)])
        if not it:
            return
        org = await db.organizations.find_one({"id": org_id}, {"_id": 0})
        st = await status_of(org, it["doc"])
        if st["status"] != "da_accettare" or not st["tpl"] or st["tpl"]["version"] != it["version"]:
            return
        try:
            await finalize(org, it["doc"], st["tpl"], {"user_id": it["user_id"], "name": it["user_name"], "email": it["user_email"], "role": it["user_role"]},
                           it["created_at"], "checkout", it["evidence"])
            await db.contract_intents.update_one({"id": it["id"]}, {"$set": {"used_at": _now().isoformat()}})
        except HTTPException:
            pass

    async def on_sync(org_id: str, stripe_status: Optional[str]):
        if stripe_status in ("active", "trialing"):
            since = (_now() - timedelta(hours=24)).isoformat()
            it = await db.contract_intents.find_one({"org_id": org_id, "confirmed_at": {"$exists": False}, "created_at": {"$gte": since}}, {"_id": 0, "id": 1}, sort=[("created_at", -1)])
            if it:
                await db.contract_intents.update_one({"id": it["id"]}, {"$set": {"confirmed_at": _now().isoformat()}})
        await finalize_pending(org_id)

    # ---------- Organizzatore ----------
    def _viewer(user: dict):
        p = user.get("perm") or {}
        if not (user.get("org_role") in ("admin_org", "superadmin") or p.get("admin") or p.get("subscription_manage")):
            raise HTTPException(status_code=403, detail="Documento riservato agli utenti autorizzati dell'organizzazione")

    async def _available(doc: str):
        if doc not in DOCS:
            raise HTTPException(status_code=404, detail="Documento non trovato")
        if not (await settings())[f"{doc}_enabled"] or not await published(doc):
            raise HTTPException(status_code=404, detail="Documento non disponibile")

    async def _summary(org: dict, doc: str, user: dict) -> dict:
        st = await status_of(org, doc)
        orgp, forn = await org_party(org), await fornitore()
        cur = st["current"]
        return {"doc": doc, "label": DOCS[doc]["label"], "status": st["status"], "status_label": STATUS_LABEL[st["status"]],
                "version": (cur or {}).get("version") or st["tpl"]["version"], "published_version": st["tpl"]["version"],
                "current": _pub(cur) if cur else None, "history": [_pub(a) for a in st["agreements"]],
                "missing": orgp["missing"] if st["status"] in ("bozza", "da_accettare") else [], "fornitore_ready": forn["ready"],
                "is_representative": _is_rep(user),
                "can_accept": st["status"] == "da_accettare" and _is_rep(user) and not orgp["missing"] and forn["ready"],
                "checkout_checkbox": doc == "nda" and bool(await checkout_required(org, user))}

    @r.get("/contracts/me")
    async def my_contracts(user: dict = Depends(deps["require_admin"])):
        p = user.get("perm") or {}
        if not (user.get("org_role") in ("admin_org", "superadmin") or p.get("admin") or p.get("subscription_manage")):
            return {"docs": []}
        s, out = await settings(), []
        org = await db.organizations.find_one({"id": user["org_id"]}, {"_id": 0})
        if not org:
            return {"docs": []}
        for doc in DOCS:
            if s[f"{doc}_enabled"] and await published(doc):
                await finalize_pending(org["id"])
                out.append(await _summary(org, doc, user))
        return {"docs": out, "checkbox_text": CHECKBOX_TEXT}

    @r.get("/contracts/agreements/{agreement_id}/pdf")
    async def my_agreement_pdf(agreement_id: str, inline: bool = False, user: dict = Depends(deps["require_admin"])):
        _viewer(user)
        ag = await db.contract_agreements.find_one({"id": agreement_id, "org_id": user["org_id"]}, {"_id": 0})
        if not ag or not (await settings())[f"{ag['doc']}_enabled"]:
            raise HTTPException(status_code=404, detail="Documento non trovato")
        return _pdf_response(await _read_pdf(ag), ag["filename"], inline)

    @r.get("/contracts/{doc}")
    async def my_contract(doc: str, user: dict = Depends(deps["require_admin"])):
        _viewer(user)
        await _available(doc)
        org = await db.organizations.find_one({"id": user["org_id"]}, {"_id": 0})
        await finalize_pending(org["id"])
        out = await _summary(org, doc, user)
        st = await status_of(org, doc)
        if st["current"]:
            text = (await db.contract_agreements.find_one({"id": st["current"]["id"]}, {"_id": 0, "text": 1}))["text"]
        else:
            text = fill(st["tpl"]["body"], st["tpl"], await fornitore(), await org_party(org), None)
        return {**out, "title": st["tpl"]["title"], "watermark": st["status"] in ("bozza", "da_accettare"), "blocks": contracts_pdf.parse(text), "checkbox_text": CHECKBOX_TEXT}

    @r.get("/contracts/{doc}/draft.pdf")
    async def my_draft_pdf(doc: str, user: dict = Depends(deps["require_admin"])):
        _viewer(user)
        await _available(doc)
        org = await db.organizations.find_one({"id": user["org_id"]}, {"_id": 0})
        return _pdf_response(await _draft_pdf(org, doc, await published(doc)), f"CRMEvent_{DOCS[doc]['prefix']}_BOZZA.pdf", True)

    @r.post("/contracts/{doc}/accept")
    async def accept(doc: str, body: AcceptIn, request: Request, user: dict = Depends(deps["require_admin"])):
        await _available(doc)
        if not _is_rep(user):
            raise HTTPException(status_code=403, detail="Solo l'Organizzatore, in qualità di legale rappresentante o soggetto autorizzato, può accettare l'accordo")
        if not body.declaration:
            raise HTTPException(status_code=400, detail="Per accettare devi confermare la dichiarazione")
        org = await db.organizations.find_one({"id": user["org_id"]}, {"_id": 0})
        st = await status_of(org, doc)
        if st["status"] == "accettato":
            return _pub(st["current"])
        if st["status"] != "da_accettare":
            raise HTTPException(status_code=409, detail="L'accordo può essere accettato solo con un abbonamento attivo")
        if body.version != st["tpl"]["version"]:
            raise HTTPException(status_code=409, detail="È stata pubblicata una nuova versione: rileggi il documento prima di accettare")
        ag = await finalize(org, doc, st["tpl"], {"user_id": user["user_id"], "name": user.get("name") or user.get("email"), "email": user.get("email"), "role": user.get("org_role")},
                            _now().isoformat(), "account", _evidence(request))
        return _pub(ag)

    # ---------- Super Admin ----------
    @r.get("/platform/contracts/settings")
    async def get_settings(admin: dict = Depends(sa)):
        return await settings()

    @r.put("/platform/contracts/settings")
    async def put_settings(body: SettingsIn, admin: dict = Depends(sa)):
        await db.platform_settings.update_one({"id": "contracts"}, {"$set": {**body.model_dump(), "updated_at": _now().isoformat(), "by": admin.get("email")}}, upsert=True)
        await audit(admin, "contract_settings", detail=f"NDA {'attivo' if body.nda_enabled else 'disattivato'} · DPA {'attivo' if body.dpa_enabled else 'disattivato'}")
        return await settings()

    @r.get("/platform/contracts/fornitore")
    async def get_fornitore(admin: dict = Depends(sa)):
        return await fornitore()

    @r.put("/platform/contracts/fornitore")
    async def put_fornitore(body: FornitoreIn, admin: dict = Depends(sa)):
        d = {k: _s(v) if isinstance(v, str) else v for k, v in body.model_dump().items()}
        if d["verified"] and [k for k in FORNITORE_REQUIRED if not d[k]]:
            raise HTTPException(status_code=400, detail="Completa tutti i dati obbligatori prima di segnarli come verificati")
        await db.platform_settings.update_one({"id": "fornitore"}, {"$set": {**d, "updated_at": _now().isoformat(), "by": admin.get("email")}}, upsert=True)
        await audit(admin, "contract_fornitore", detail="Dati del Fornitore aggiornati" + (" e verificati" if d["verified"] else ""))
        return await fornitore()

    @r.get("/platform/contracts/org/{org_id}")
    async def org_contracts(org_id: str, admin: dict = Depends(sa)):
        org = await db.organizations.find_one({"id": org_id}, {"_id": 0})
        if not org:
            raise HTTPException(status_code=404, detail="Organizzazione non trovata")
        out = []
        for doc in DOCS:
            tpl = await published(doc)
            if not tpl:
                continue
            st = await status_of(org, doc)
            out.append({"doc": doc, "label": DOCS[doc]["label"], "status": st["status"], "status_label": STATUS_LABEL[st["status"]], "published_version": tpl["version"],
                        "current": _pub(st["current"]) if st["current"] else None, "history": [_pub(a) for a in st["agreements"]], "missing": (await org_party(org))["missing"]})
        return {"docs": out}

    @r.get("/platform/contracts/org/{org_id}/{doc}/draft.pdf")
    async def org_draft_pdf(org_id: str, doc: str, admin: dict = Depends(sa)):
        org = await db.organizations.find_one({"id": org_id}, {"_id": 0})
        tpl = await published(doc) if doc in DOCS else None
        if not org or not tpl:
            raise HTTPException(status_code=404, detail="Documento non trovato")
        return _pdf_response(await _draft_pdf(org, doc, tpl), f"CRMEvent_{DOCS[doc]['prefix']}_BOZZA.pdf", True)

    @r.get("/platform/contracts/agreements/{agreement_id}/pdf")
    async def sa_agreement_pdf(agreement_id: str, inline: bool = False, admin: dict = Depends(sa)):
        ag = await db.contract_agreements.find_one({"id": agreement_id}, {"_id": 0})
        if not ag:
            raise HTTPException(status_code=404, detail="Documento non trovato")
        await audit(admin, "contract_pdf_viewed", org_id=ag["org_id"], org_name=ag.get("org_name"), detail=ag["number"])
        return _pdf_response(await _read_pdf(ag), ag["filename"], inline)

    def _doc(doc: str):
        if doc not in DOCS:
            raise HTTPException(status_code=404, detail="Documento non trovato")

    @r.get("/platform/contracts/{doc}/templates")
    async def templates(doc: str, admin: dict = Depends(sa)):
        _doc(doc)
        rows = await db.contract_templates.find({"doc": doc}, {"_id": 0}).sort("created_at", -1).to_list(500)
        return {"label": DOCS[doc]["label"], "default_title": DOCS[doc]["title"], "templates": rows}

    @r.put("/platform/contracts/{doc}/draft")
    async def save_draft(doc: str, body: TemplateIn, admin: dict = Depends(sa)):
        _doc(doc)
        if await db.contract_templates.find_one({"doc": doc, "version": body.version, "status": {"$ne": "draft"}}, {"_id": 1}):
            raise HTTPException(status_code=409, detail=f"La versione {body.version} è già stata pubblicata: indica un nuovo numero di versione")
        cur = await db.contract_templates.find_one({"doc": doc, "status": "draft"}, {"_id": 0})
        d = {**body.model_dump(), "updated_at": _now().isoformat(), "by": admin.get("email")}
        if cur:
            await db.contract_templates.update_one({"id": cur["id"]}, {"$set": d})
        else:
            await db.contract_templates.insert_one({"id": uuid.uuid4().hex, "doc": doc, "status": "draft", "requires_reacceptance": True, "created_at": _now().isoformat(), **d})
        await audit(admin, "contract_draft_saved", detail=f"{DOCS[doc]['label']} v{body.version}")
        return await db.contract_templates.find_one({"doc": doc, "status": "draft"}, {"_id": 0})

    @r.get("/platform/contracts/{doc}/templates/{template_id}/preview.pdf")
    async def template_preview(doc: str, template_id: str, admin: dict = Depends(sa)):
        tpl = await db.contract_templates.find_one({"id": template_id, "doc": doc}, {"_id": 0})
        if not tpl:
            raise HTTPException(status_code=404, detail="Versione non trovata")
        return _pdf_response(await _draft_pdf(None, doc, tpl), f"CRMEvent_{DOCS[doc]['prefix']}_v{tpl['version']}_BOZZA.pdf", True)

    @r.post("/platform/contracts/{doc}/publish")
    async def publish(doc: str, body: PublishIn, admin: dict = Depends(sa)):
        _doc(doc)
        if not body.confirm:
            raise HTTPException(status_code=400, detail="Conferma la pubblicazione")
        draft = await db.contract_templates.find_one({"doc": doc, "status": "draft"}, {"_id": 0})
        if not draft:
            raise HTTPException(status_code=404, detail="Nessuna bozza da pubblicare")
        first = not await db.contract_templates.find_one({"doc": doc, "status": {"$in": ["published", "superseded"]}}, {"_id": 1})
        now = _now().isoformat()
        await db.contract_templates.update_many({"doc": doc, "status": "published"}, {"$set": {"status": "superseded", "superseded_at": now}})
        await db.contract_templates.update_one({"id": draft["id"]}, {"$set": {"status": "published", "published_at": now, "published_by": admin.get("email"),
                                                                              "requires_reacceptance": True if first else body.requires_reacceptance}})
        await audit(admin, "contract_published", detail=f"{DOCS[doc]['label']} v{draft['version']}" + (" · nuova accettazione richiesta" if first or body.requires_reacceptance else ""))
        return await published(doc)

    @r.get("/platform/contracts/{doc}/acceptances")
    async def acceptances(doc: str, admin: dict = Depends(sa)):
        _doc(doc)
        if not await published(doc):
            return {"rows": [], "counts": {}}
        rows = []
        for org in await db.organizations.find({}, {"_id": 0}).to_list(5000):
            st = await status_of(org, doc)
            c = st["current"] or {}
            rows.append({"org_id": org["id"], "org_name": org.get("nome"), "status": st["status"], "status_label": STATUS_LABEL[st["status"]], "kind": st["kind"],
                         "number": c.get("number"), "version": c.get("version"), "accepted_at": c.get("accepted_at"), "user_name": c.get("user_name")})
        counts = {k: len([x for x in rows if x["status"] == k]) for k in STATUS_LABEL}
        return {"rows": sorted(rows, key=lambda x: (x["status"] != "da_accettare", (x["org_name"] or "").lower())), "counts": counts}

    # ---------- Registro interno incidenti di sicurezza (solo Super Admin, nessuna notifica automatica) ----------
    @r.get("/platform/security-incidents")
    async def incidents(admin: dict = Depends(sa)):
        return await db.security_incidents.find({}, {"_id": 0}).sort("data_rilevazione", -1).to_list(1000)

    @r.post("/platform/security-incidents")
    async def incident_create(body: IncidentIn, admin: dict = Depends(sa)):
        d = {"id": uuid.uuid4().hex, **body.model_dump(), "created_at": _now().isoformat(), "updated_at": _now().isoformat(), "created_by": admin.get("email"),
             "log": [{"at": _now().isoformat(), "by": admin.get("email"), "action": "creato"}]}
        await db.security_incidents.insert_one(dict(d))
        await audit(admin, "security_incident", detail=f"Incidente registrato: {body.titolo}")
        return d

    @r.put("/platform/security-incidents/{incident_id}")
    async def incident_update(incident_id: str, body: IncidentIn, admin: dict = Depends(sa)):
        res = await db.security_incidents.update_one({"id": incident_id}, {"$set": {**body.model_dump(), "updated_at": _now().isoformat()},
                                                                         "$push": {"log": {"at": _now().isoformat(), "by": admin.get("email"), "action": f"aggiornato · stato {body.stato}"}}})
        if not res.matched_count:
            raise HTTPException(status_code=404, detail="Incidente non trovato")
        await audit(admin, "security_incident", detail=f"Incidente aggiornato: {body.titolo}")
        return await db.security_incidents.find_one({"id": incident_id}, {"_id": 0})

    return {"router": r, "ensure": ensure, "checkout_required": checkout_required, "record_intent": record_intent, "on_sync": on_sync}
