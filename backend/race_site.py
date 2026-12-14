"""CRMEvent Race — identità digitale dell'organizzatore e siti web degli eventi (crmevent.it/organizzazione/evento)."""
import re
import secrets
import unicodedata
import uuid
from datetime import date, datetime, timezone
from html import escape
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response
import os
import race_routes
import web_cms
import site_news
import event_ai
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

# Primo livello: tutti gli indirizzi usati dalla piattaforma (route del frontend e nomi tecnici).
RESERVED_ORG = set("""abbonamento accesso accesso-evento account account-sicurezza admin api app assets assistenza associazione attiva attivita audit aziende azioni-rapide
completa-organizzazione completa-profilo comunicati-stampa control-room cookie cookie-policy cr crmevent dashboard demo event-map event-planner eventi evento faq favicon followup funzionalita
gantt importazione impostazioni index invito iscritti iscrizioni lead login logout manifest marketing marketplace miei-eventi novita organizzatori organizzazione ospitalita partecipa permessi
persone piattaforma pipeline prezzi privacy privacy-policy profilo race registrati registrazione reset-password robots segnalazioni sitemap sponsor staff-volontari static supporto termini
video web event-web www""".split())
# Secondo livello: pagine dell'organizzazione e sotto-pagine dei siti evento.
RESERVED_EVENT = set("gestione eventi iscrizioni contatti sponsor chi-siamo news privacy cookie admin api login impostazioni percorso regolamento programma informazioni risultati galleria ordine".split())
SLUG_RX = re.compile(r"[a-z0-9](?:[a-z0-9-]{1,48})[a-z0-9]")
URL_RX = re.compile(r"^(https?://[^\s<>\"']+|/api/[^\s<>\"']+)$")
SECTIONS = [("info", "Informazioni principali"), ("presentazione", "L'evento"), ("percorsi", "Percorsi"), ("iscrizioni", "Iscrizioni"), ("programma", "Programma"), ("pacco_gara", "Pacco gara"),
            ("merchandising", "Merchandising"), ("ritiro_pettorali", "Ritiro pettorali"), ("regolamento", "Regolamento"), ("info_utili", "Informazioni utili"), ("faq", "Domande frequenti"),
            ("news", "News"), ("galleria", "Galleria fotografica"), ("risultati", "Risultati"), ("sponsor", "Sponsor e partner"), ("contatti", "Contatti")]
SPONSOR_CATS = ["Title Sponsor", "Main Sponsor", "Gold Sponsor", "Silver Sponsor", "Bronze Sponsor", "Official Partner", "Official Supplier", "Technical Partner", "Media Partner", "Local Partner",
                "Charity Partner", "Partner istituzionali", "Coorganizzatori"]
IDENTITY = ("news", "galleria", "titolo_hero", "claim", "chi_siamo", "nome_pubblico", "logo_url", "favicon_url", "cover_url", "descrizione", "colore", "colore2", "email", "telefono", "indirizzo", "sito_web", "facebook", "instagram", "youtube", "tiktok",
            "dati_legali", "privacy_url", "dominio")


def _iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def clean(v, key: str = "", depth: int = 0):
    """Solo testo semplice e indirizzi verificati: nessun HTML o JavaScript viene mai interpretato."""
    if depth > 6:
        return None
    if isinstance(v, str):
        v = v.replace("\x00", "").strip()[:6000]
        if key.endswith("url") or key in ("link", "immagini", "galleria", "sito_web", "facebook", "instagram", "youtube", "tiktok"):
            return v if URL_RX.match(v) else ""
        return v
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, list):
        return [c for c in (clean(i, key, depth + 1) for i in v[:80]) if c not in (None, "")]
    if isinstance(v, dict):
        return {str(k)[:40]: clean(val, str(k), depth + 1) for k, val in list(v.items())[:60]}
    return None


class IdentityIn(BaseModel):
    slug: Optional[str] = Field(default=None, max_length=50)
    vecchio: str = Field(default="reindirizza", pattern="^(reindirizza|libera)$")
    home_attiva: Optional[bool] = None
    dati: dict = {}


class ReleaseIn(BaseModel):
    org_id: Optional[str] = None
    old: str = Field(min_length=1, max_length=50)


class SiteIn(BaseModel):
    slug: Optional[str] = Field(default=None, max_length=50)
    contenuto: dict


class SiteStateIn(BaseModel):
    azione: str = Field(pattern="^(pubblica|sospendi|archivia|riattiva)$")


class AdminSiteIn(BaseModel):
    sospeso: bool


def build(db, ctx: dict):
    r = APIRouter()
    sa, get_race, get_event, audit, svc, app_url = ctx["sa"], ctx["race"], ctx["event"], ctx["audit"], ctx["svc"], ctx["app_url"]
    editor, any_editor, web_svc, hub = ctx["web_editor"], ctx["any_editor"], ctx["web_svc"], ctx["hub"]  # siti: Event Web; identità e indirizzi: Event Web oppure Event Race
    WEB_CH = {"home_evento", "hero", "sezione", "pagine", "footer", "banner"}

    async def ensure_indexes():
        await db.organizations.create_index("sito.slug", unique=True, partialFilterExpression={"sito.slug": {"$type": "string"}})
        await db.race_events.create_index([("org_id", 1), ("site_slug", 1)], unique=True, partialFilterExpression={"site_slug": {"$type": "string"}})
        await db.race_slug_history.create_index([("kind", 1), ("old", 1), ("org_id", 1)])

    # ---------------- slug ----------------
    async def org_slug_problem(name: str, org: dict) -> Optional[str]:
        if not SLUG_RX.fullmatch(name) or "--" in name:
            return "Usa da 3 a 50 caratteri: lettere minuscole, numeri e trattini (non all'inizio o alla fine)"
        if name in RESERVED_ORG and not (name == "demo" and (org.get("is_demo_official") or org.get("demo_protetta"))):
            return "Questo indirizzo è riservato alla piattaforma: scegline un altro"
        if await db.organizations.find_one({"sito.slug": name, "id": {"$ne": org["id"]}}, {"_id": 1}):
            return "Questo indirizzo è già utilizzato da un'altra organizzazione"
        if await db.race_slug_history.find_one({"kind": "org", "old": name, "annullato": {"$ne": True}, "org_id": {"$ne": org["id"]}}, {"_id": 1}):
            return "Questo indirizzo è già stato usato da un'altra organizzazione ed è ancora attivo come reindirizzamento: può liberarlo l'assistenza CRMEvent"
        return None

    async def set_org_slug(o: dict, new: str, vecchio: str, by: dict, is_sa: bool = False) -> None:
        """Cambia l'indirizzo: il precedente resta come reindirizzamento; solo il Super Admin lo libera subito, l'organizzatore ne chiede la liberazione."""
        old = (o.get("sito") or {}).get("slug")
        why = await org_slug_problem(new, o)
        if why:
            raise HTTPException(status_code=409 if "già" in why else 422, detail=why)
        try:
            await db.organizations.update_one({"id": o["id"]}, {"$set": {"sito.slug": new, "sito.slug_at": _iso(), **({} if old else {"sito.slug_creato_at": _iso()})}})
        except DuplicateKeyError:
            raise HTTPException(status_code=409, detail="Questo indirizzo è già utilizzato da un'altra organizzazione")
        if old:
            free = vecchio == "libera" and is_sa
            await db.race_slug_history.update_one({"kind": "org", "old": old, "org_id": o["id"]}, {"$set": {"at": _iso(), "annullato": free, "richiesta_liberazione": vecchio == "libera" and not is_sa,
                                                                                                         **({"liberato_at": _iso(), "liberato_da": by.get("email")} if free else {})}}, upsert=True)
        await db.race_slug_history.update_many({"kind": "org", "old": new, "org_id": o["id"]}, {"$set": {"annullato": True, "richiesta_liberazione": False}})
        await audit(by, "race_slug_changed", org_id=o["id"], org_name=o.get("nome"), detail=f"{old or '—'} → {new}" + (" · vecchio indirizzo liberato" if old and vecchio == "libera" and is_sa else " · richiesta di liberazione del vecchio indirizzo" if old and vecchio == "libera" else ""))

    async def event_slug_problem(name: str, org_id: str, rid: Optional[str]) -> Optional[str]:
        if not SLUG_RX.fullmatch(name) or "--" in name:
            return "Usa da 3 a 50 caratteri: lettere minuscole, numeri e trattini (non all'inizio o alla fine)"
        if name in RESERVED_EVENT:
            return "Questo indirizzo è riservato: scegline un altro"
        ws = await db.web_sites.find_one({"org_id": org_id, "race_id": None}, {"_id": 0, "id": 1})
        if ws and await db.web_pages.find_one({"site_id": ws["id"], "slug": name, "eliminata": {"$ne": True}}, {"_id": 1}):
            return "Questo indirizzo è già usato da una pagina del sito dell'organizzazione"
        if await db.race_events.find_one({"org_id": org_id, "id": {"$ne": rid}, "$or": [{"site_slug": name}, {"slug": name, "site_slug": {"$not": {"$type": "string"}}}]}, {"_id": 1}) or await db.race_slug_history.find_one({"kind": "evento", "org_id": org_id, "old": name, "annullato": {"$ne": True}, "race_id": {"$ne": rid}}, {"_id": 1}):
            return "Hai già un evento con questo indirizzo"
        return None

    async def _org(org_id: str) -> dict:
        return await db.organizations.find_one({"id": org_id}, {"_id": 0}) or {}

    async def ensure_org_slug(org_id: str) -> dict:
        """Ogni collegamento pubblico parte dall'indirizzo dell'organizzazione: se manca viene assegnato dal nome (modificabile poi, con reindirizzamento)."""
        o = await _org(org_id)
        if not o or (o.get("sito") or {}).get("slug"):
            return o
        base = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", o.get("nome") or "").encode("ascii", "ignore").decode().lower()).strip("-")[:40].strip("-")
        base = base if len(base) >= 3 else f"org-{o['id'][:6].lower()}"
        for cand in [base, *(f"{base}-{i}" for i in range(2, 30)), f"{base}-{uuid.uuid4().hex[:6]}"]:
            if await org_slug_problem(cand, o):
                continue
            try:
                res = await db.organizations.update_one({"id": org_id, "sito.slug": {"$not": {"$type": "string"}}}, {"$set": {"sito.slug": cand, "sito.slug_at": _iso(), "sito.slug_creato_at": _iso(), "sito.slug_auto": True}})
            except DuplicateKeyError:
                continue
            return await _org(org_id)
        return o

    def identity(o: dict) -> dict:
        s = o.get("sito") or {}
        return {"slug": s.get("slug"), "home_attiva": bool(s.get("home_attiva")), **{k: s.get(k) or ([] if k in ("news", "galleria") else "") for k in IDENTITY}, "nome_pubblico": s.get("nome_pubblico") or o.get("nome") or "",
                "logo_url": s.get("logo_url") or o.get("logo_url") or "", "colore": s.get("colore") or "#0f766e", "colore2": s.get("colore2") or "#0b1220"}

    @r.get("/race/slug/check")
    async def slug_check(kind: str, name: str, rid: Optional[str] = None, user: dict = Depends(any_editor)):
        name = name.strip().lower()
        why = await org_slug_problem(name, await _org(user["org_id"])) if kind == "org" else await event_slug_problem(name, user["org_id"], rid)
        if why and kind == "org" and user.get("role") == "superadmin":
            own = await slug_owner(name)
            if own["stato"] in ("attivo", "reindirizzamento"):
                why += f" — {'in uso da' if own['stato'] == 'attivo' else 'vecchio indirizzo di'} «{own['org']}». Puoi {'modificarlo' if own['stato'] == 'attivo' else 'liberarlo'} da Piattaforma → Moduli e Attivazioni → Event Race → Gestione indirizzi."
        return {"name": name, "available": why is None, "reason": why}

    async def identity_full(org_id: str) -> dict:
        prev = [{"old": h["old"], "richiesta_liberazione": bool(h.get("richiesta_liberazione"))} async for h in db.race_slug_history.find({"kind": "org", "org_id": org_id, "annullato": {"$ne": True}}, {"_id": 0}).sort("at", -1)]
        o = await _org(org_id)
        tok = (o.get("sito") or {}).get("preview_token")
        if not tok:
            tok = secrets.token_urlsafe(18)
            await db.organizations.update_one({"id": org_id}, {"$set": {"sito.preview_token": tok}})
        return {**identity(o), "base_url": app_url, "precedenti": prev, "preview_token": tok}

    @r.get("/race/identity")
    async def identity_get(user: dict = Depends(any_editor)):
        return await identity_full(user["org_id"])

    @r.put("/race/identity")
    async def identity_put(body: IdentityIn, user: dict = Depends(any_editor)):
        o = await _org(user["org_id"])
        upd = {f"sito.{k}": v for k, v in clean({k: body.dati[k] for k in IDENTITY if k in body.dati}).items()}
        for k in ("colore", "colore2"):
            if f"sito.{k}" in upd and not re.fullmatch(r"#[0-9a-fA-F]{6}", upd[f"sito.{k}"] or ""):
                upd.pop(f"sito.{k}")
        if not (await web_svc(o["id"]))["active"]:  # solo Event Race: indirizzo, nome, logo e colori; il sito istituzionale si gestisce da Event Web
            upd = {k: v for k, v in upd.items() if k in ("sito.nome_pubblico", "sito.logo_url", "sito.colore", "sito.colore2", "sito.email", "sito.telefono", "sito.privacy_url", "sito.dati_legali")}
        elif body.home_attiva is not None:
            upd["sito.home_attiva"] = body.home_attiva
        old = (o.get("sito") or {}).get("slug")
        if body.slug is not None:
            new = body.slug.strip().lower()
            if new != (old or ""):
                if (upd.get("sito.home_attiva") or (o.get("sito") or {}).get("home_attiva")) and not new:
                    raise HTTPException(status_code=422, detail="Scegli l'indirizzo della tua organizzazione prima di attivare la homepage")
                await set_org_slug(o, new, body.vecchio, user, user.get("role") == "superadmin")
                old = new
        if (upd.get("sito.home_attiva") or (o.get("sito") or {}).get("home_attiva")) and not old:
            raise HTTPException(status_code=422, detail="Scegli l'indirizzo della tua organizzazione prima di attivare la homepage")
        if upd:
            try:
                await db.organizations.update_one({"id": o["id"]}, {"$set": upd})
            except DuplicateKeyError:
                raise HTTPException(status_code=409, detail="Questo indirizzo è già utilizzato da un'altra organizzazione")
            await audit(user, "race_identity_updated", org_id=o["id"])
        return await identity_full(o["id"])

    # ---------------- sito evento ----------------
    def default_content(x: dict, ev: dict) -> dict:
        # logo, copertina, colori, titolo e sottotitolo vuoti = condivisi con Event Race (fonte unica); valorizzati = personalizzazione del solo sito
        return {"grafica": {"logo_url": "", "favicon_url": "", "hero_url": "", "hero_mobile_url": "", "colore": "", "colore2": "", "colore_btn": "",
                            "sfondo": "", "testo": "", "titolo": "", "sottotitolo": "", "cta": "Iscriviti", "countdown": True, "mostra_posti": False, "iscrizioni_url": ""},
                "sezioni": [{"id": t, "tipo": t, "titolo": lab, "attiva": True, "menu": t in ("percorsi", "iscrizioni", "programma", "regolamento", "faq", "contatti"),
                             "dati": {"testo": x.get("descrizione") or ""} if t == "presentazione" else {}} for t, lab in SECTIONS],
                "sponsor_categorie": SPONSOR_CATS, "sponsor": [], "seo": {"titolo": "", "descrizione": "", "immagine_url": ""}, "dominio": ""}

    def site_url(o: dict, x: dict) -> Optional[str]:
        return race_routes.links(app_url, o, x)["evento"] if x.get("site_slug") else None

    SHARED = ("logo_url", "hero_url", "colore", "colore2", "sfondo", "testo", "titolo", "sottotitolo")
    OLD_DEFAULTS = {"colore": ("#c8102e", "#0ea5a4"), "colore2": ("#0b1220",), "sfondo": ("#ffffff",)}

    def shared(pub: dict) -> dict:
        """Valori condivisi con Event Race: si inseriscono una volta sola nelle informazioni dell'evento."""
        return {"logo_url": pub["evento"].get("logo_url") or "", "hero_url": pub.get("cover_url") or "", "colore": pub.get("colore") or "#0ea5a4", "colore2": pub.get("colore2") or "#0b1220",
                "sfondo": pub.get("colore_sfondo") or "#ffffff", "testo": pub.get("colore_testo") or "#0f172a", "titolo": pub["evento"].get("nome") or "", "sottotitolo": pub.get("sottotitolo") or ""}

    def own(g: dict, sh: dict) -> dict:
        """Solo le personalizzazioni reali del sito: i valori uguali a quelli condivisi (o ai vecchi predefiniti) tornano «condivisi»."""
        return {**g, **{k: "" if (g.get(k) or "") == sh[k] or (g.get(k) or "").lower() in OLD_DEFAULTS.get(k, ()) else g.get(k) or "" for k in SHARED}}

    def eff(g: dict, pub: dict) -> dict:
        sh = shared(pub)
        o_ = own(g, sh)
        return {**o_, **{k: o_[k] or sh[k] for k in SHARED}, "personalizzati": [k for k in SHARED if o_[k]]}

    def canonical_path(o: dict, x: dict) -> Optional[str]:
        s = (o.get("sito") or {}).get("slug")
        live = (x.get("sito") or {}).get("stato") == "pubblicato" and not (x.get("sito") or {}).get("sospeso_admin")
        return f"/{s}/{x['site_slug']}" if s and x.get("site_slug") and live else None

    async def crm_sponsors(x: dict) -> list:
        """Sponsor confermati in CRMEvent per questo evento: proposti, mai pubblicati in automatico."""
        out = []
        async for d in db.deals.find({"org_id": x["org_id"], "evento_id": x["event_id"], "tipo": "sponsor", "stato": "confermato"}, {"_id": 0, "azienda_id": 1, "livello": 1}):
            c = await db.companies.find_one({"org_id": x["org_id"], "id": d.get("azienda_id")}, {"_id": 0, "id": 1, "nome": 1, "logo_url": 1, "sito_web": 1})
            if c:
                out.append({"company_id": c["id"], "nome": c["nome"], "logo_url": c.get("logo_url") or "", "url": c.get("sito_web") or "", "categoria": d.get("livello") or ""})
        return out

    async def _view(x: dict) -> dict:
        o, ev, s = await ensure_org_slug(x["org_id"]), await get_event(x["org_id"], x["event_id"]), x.get("sito") or {}
        sh = shared(await ctx["public"](x))
        return {"stato": s.get("stato") or "bozza", "sospeso_admin": bool(s.get("sospeso_admin")), "slug": x.get("site_slug") or "", "org_slug": (o.get("sito") or {}).get("slug") or "",
                "contenuto": (lambda c: {**c, "grafica": own(c["grafica"], sh)})(s.get("bozza") or default_content(x, ev)), "condiviso": sh, "links": race_routes.links(app_url, o, x), "race_id": x["id"], "ha_pubblicato": bool(s.get("pubblicato")), "modificato": bool(s.get("pubblicato")) and s.get("bozza") != s.get("pubblicato"),
                "url": site_url(o, x), "base_url": app_url, "preview_token": s.get("preview_token"), "published_at": s.get("published_at"), "crm_sponsor": await crm_sponsors(x),
                "tipi_sezione": [{"tipo": t, "titolo": lab} for t, lab in SECTIONS]}

    @r.get("/race/events/{rid}/site")
    async def site_get(rid: str, user: dict = Depends(editor)):
        x = await get_race(user, rid)
        if not (x.get("sito") or {}).get("preview_token"):
            await db.race_events.update_one({"id": rid}, {"$set": {"sito.preview_token": secrets.token_urlsafe(18)}})
            x = await get_race(user, rid)
        return await _view(x)

    @r.put("/race/events/{rid}/site")
    async def site_put(rid: str, body: SiteIn, user: dict = Depends(editor)):
        x = await get_race(user, rid)
        c = clean(body.contenuto)
        base = default_content(x, await get_event(x["org_id"], x["event_id"]))
        g = {**base["grafica"], **{k: v for k, v in (c.get("grafica") or {}).items() if k in base["grafica"]}}
        for k in ("colore", "colore2", "colore_btn", "sfondo", "testo"):
            if g[k] and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(g[k])):
                g[k] = ""
        g = own(g, shared(await ctx["public"](x)))
        types = {t for t, _ in SECTIONS} | {"custom"}
        sez, seen = [], set()
        for s in (c.get("sezioni") or [])[:40]:
            if not isinstance(s, dict) or s.get("tipo") not in types:
                continue
            sid = s["id"] if s.get("tipo") != "custom" else (s.get("id") if str(s.get("id") or "").startswith("c_") else "c_" + uuid.uuid4().hex[:8])
            if sid in seen:
                continue
            seen.add(sid)
            sez.append({"id": sid, "tipo": s["tipo"], "titolo": str(s.get("titolo") or "")[:80], "attiva": bool(s.get("attiva")), "menu": bool(s.get("menu")), "dati": s.get("dati") if isinstance(s.get("dati"), dict) else {}})
        cats = [str(k)[:40] for k in (c.get("sponsor_categorie") or []) if k][:30] or SPONSOR_CATS
        sp = ((x.get("sito") or {}).get("bozza") or {}).get("sponsor") or []  # gli sponsor si gestiscono in «Sponsor & Partner» (associazioni condivise): qui resta solo la copia storica
        dom = re.sub(r"^https?://", "", str(c.get("dominio") or "").strip().lower()).strip("/")[:120]
        content = {"grafica": g, "sezioni": sez or base["sezioni"], "sponsor_categorie": cats, "sponsor": sp, "seo": {k: (c.get("seo") or {}).get(k) or "" for k in ("titolo", "descrizione", "immagine_url")},
                   "dominio": dom if re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", dom) else ""}
        upd = {"sito.bozza": content, "sito.updated_at": _iso(), "updated_at": _iso()}
        if not (x.get("sito") or {}).get("stato"):
            upd["sito.stato"] = "bozza"
        if body.slug is not None:
            new = body.slug.strip().lower()
            if new != (x.get("site_slug") or ""):
                why = await event_slug_problem(new, x["org_id"], rid)
                if why:
                    raise HTTPException(status_code=409 if "già" in why else 422, detail=why)
                upd["site_slug"] = new
                if x.get("site_slug"):
                    await db.race_slug_history.update_one({"kind": "evento", "org_id": x["org_id"], "old": x["site_slug"]}, {"$set": {"race_id": rid, "at": _iso(), "annullato": False}}, upsert=True)
                await db.race_slug_history.update_many({"kind": "evento", "org_id": x["org_id"], "old": new, "race_id": rid}, {"$set": {"annullato": True}})
        try:
            await db.race_events.update_one({"id": rid}, {"$set": upd})
        except DuplicateKeyError:
            raise HTTPException(status_code=409, detail="Hai già un evento con questo indirizzo")
        return await _view(await get_race(user, rid))

    @r.post("/race/events/{rid}/site/stato")
    async def site_state(rid: str, body: SiteStateIn, user: dict = Depends(editor)):
        x = await get_race(user, rid)
        s, o = x.get("sito") or {}, await _org(x["org_id"])
        if body.azione == "pubblica":
            miss = [m for m, ok in (("scegli l'indirizzo della tua organizzazione in «Identità digitale»", (o.get("sito") or {}).get("slug")), ("scegli l'indirizzo del sito", x.get("site_slug")), ("salva almeno una volta i contenuti", s.get("bozza"))) if not ok]
            if miss:
                raise HTTPException(status_code=422, detail="Per pubblicare: " + "; ".join(miss))
            upd = {"sito.stato": "pubblicato", "sito.pubblicato": s["bozza"], "sito.published_at": _iso()}
        elif body.azione == "riattiva":
            if not s.get("pubblicato"):
                raise HTTPException(status_code=409, detail="Il sito non è mai stato pubblicato")
            upd = {"sito.stato": "pubblicato"}
        else:
            upd = {"sito.stato": "sospeso" if body.azione == "sospendi" else "archiviato"}
        await db.race_events.update_one({"id": rid}, {"$set": {**upd, "updated_at": _iso()}})
        await audit(user, f"race_site_{body.azione}", org_id=x["org_id"], detail=x.get("site_slug") or "")
        return await _view(await get_race(user, rid))

    # ---------------- pagine pubbliche ----------------
    def enroll_state(x: dict, pub: dict) -> str:
        isc, av = x.get("iscrizioni") or {}, pub.get("disponibilita") or {}
        if x.get("stato") == "bozza" or (isc.get("apertura") and isc["apertura"] > date.today().isoformat()):
            return "non_aperte"
        if pub.get("aperte"):
            return "ultimi_posti" if av.get("disponibili") is not None and (av.get("percento") or 0) >= 90 else "aperte"
        return "sold_out" if av.get("disponibili") == 0 else "chiuse"

    def org_public(o: dict) -> dict:
        i = identity(o)
        return {k: i[k] for k in ("slug", "nome_pubblico", "logo_url", "favicon_url", "cover_url", "descrizione", "colore", "colore2", "email", "telefono", "indirizzo", "sito_web", "facebook", "instagram", "youtube", "tiktok", "dati_legali", "privacy_url", "titolo_hero", "claim", "chi_siamo")}

    async def find_org(slug: str) -> tuple:
        slug = slug.strip().lower()
        o = await db.organizations.find_one({"sito.slug": slug}, {"_id": 0})
        if o:
            return o, None
        h = await db.race_slug_history.find_one({"kind": "org", "old": slug, "annullato": {"$ne": True}})
        o = await _org(h["org_id"]) if h else None
        return (o, (o.get("sito") or {}).get("slug")) if o and (o.get("sito") or {}).get("slug") else (None, None)

    def sponsors_live(c: dict) -> list:
        t, order = date.today().isoformat(), {k: i for i, k in enumerate(c.get("sponsor_categorie") or [])}
        live = [p for p in c.get("sponsor") or [] if p.get("visibile") and (not p.get("dal") or p["dal"] <= t) and (not p.get("al") or t <= p["al"])]
        return sorted(({k: p.get(k) for k in ("id", "nome", "logo_url", "categoria", "descrizione", "url", "hero", "posizioni")} for p in live), key=lambda p: order.get(p["categoria"], 99))

    seg = race_routes.seg

    def essential(x: dict, ev: dict) -> dict:
        """Pagina essenziale dell'evento (solo Event Race): logo, colori, data, percorsi, sponsor autorizzati e pulsante Iscriviti."""
        c = default_content(x, ev)
        c["sezioni"] = [z for z in c["sezioni"] if z["tipo"] in ("info", "percorsi", "iscrizioni", "sponsor", "contatti")]
        return c

    def race_live(x: dict) -> bool:
        return x.get("stato") in ("pubblicato", "chiuso") and not x.get("archiviato")

    async def card(o: dict, x: dict, full: bool, race_on: bool = True) -> dict:
        ev = await get_event(x["org_id"], x["event_id"])
        pub = await ctx["public"](x)
        g = eff((x["sito"]["pubblicato"] if full else essential(x, ev))["grafica"], pub)
        return {"slug": seg(x), "nome": g["titolo"], "data": ev.get("data_inizio"), "citta": ev.get("citta") or ev.get("localita"), "cover_url": g["hero_url"], "tipologia": ev.get("tipologia") or "",
                "logo_url": g["logo_url"], "descrizione": g["sottotitolo"], "evidenza": bool((x.get("sito") or {}).get("evidenza")), "distanze": [p["distanza_km"] for p in pub["percorsi"] if p.get("distanza_km")],
                "colore": g["colore"], "iscrizioni": "chiuse" if full and (not race_on or x["sito"].get("stato") == "archiviato") else enroll_state(x, pub),
                "passato": bool(ev.get("data_inizio") and ev["data_inizio"] < date.today().isoformat())}

    async def live_sites(org_id: str) -> list:
        return await db.race_events.find({"org_id": org_id, "sito.stato": "pubblicato", "sito.sospeso_admin": {"$ne": True}, "site_slug": {"$type": "string"}}, {"_id": 0}).to_list(300)

    @r.get("/public/site/{org_slug}")
    async def public_org(org_slug: str, anteprima: Optional[str] = None):
        o, moved = await find_org(org_slug)
        race_on, web = bool(o) and (await svc(o["id"]))["active"], bool(o) and (await web_svc(o["id"]))["active"]
        if not (race_on or web):
            raise HTTPException(status_code=404, detail="Pagina non trovata")
        if moved:
            return {"redirect": f"/{moved}"}
        full = await live_sites(o["id"]) if web else []
        cards = [await card(o, x, True, race_on) for x in full]
        if race_on:  # eventi con iscrizioni pubblicate ma senza sito: pagina essenziale
            done = {x["id"] for x in full}
            cards += [await card(o, x, False) async for x in db.race_events.find({"org_id": o["id"], "stato": {"$in": ["pubblicato", "chiuso"]}, "archiviato": {"$ne": True}, "sito.sospeso_admin": {"$ne": True}, "id": {"$nin": list(done)}}, {"_id": 0})]
        preview = web and bool(anteprima) and secrets.compare_digest(anteprima, (o.get("sito") or {}).get("preview_token") or "-")
        home = web and (preview or bool((o.get("sito") or {}).get("home_attiva")))
        return {"org": {**org_public(o), "galleria": (o.get("sito") or {}).get("galleria") or [], "news": [n for n in await nw["web_list"](o["id"], None) if "home_org" in n["web_dove"]]}, "anteprima": preview, "noindex": preview or bool((o.get("is_demo_official") or o.get("demo_protetta"))), "demo": bool((o.get("is_demo_official") or o.get("demo_protetta"))), "home_attiva": home, "essenziale": not home, "eventi": sorted(cards, key=lambda e: e["data"] or ""), "canonical": f"{app_url}/{o['sito']['slug']}",
                "sponsor": await hub["live"](o["id"], None, None, {"home_org"}) if home else []}

    @r.get("/public/site/{org_slug}/{event_slug}")
    async def public_event(org_slug: str, event_slug: str, anteprima: Optional[str] = None):
        o, moved = await find_org(org_slug)
        nf = HTTPException(status_code=404, detail="Pagina non trovata")
        race_on, web = bool(o) and (await svc(o["id"]))["active"], bool(o) and (await web_svc(o["id"]))["active"]
        if not (race_on or web):
            raise nf
        event_slug = event_slug.strip().lower()
        x = await db.race_events.find_one({"org_id": o["id"], "site_slug": event_slug}, {"_id": 0}) or await db.race_events.find_one({"org_id": o["id"], "slug": event_slug, "site_slug": {"$not": {"$type": "string"}}}, {"_id": 0})
        if not x:
            x = await db.race_events.find_one({"org_id": o["id"], "slug": event_slug}, {"_id": 0})  # indirizzo iniziale dell'evento, poi personalizzato in Event Web
            if x:
                return {"redirect": f"/{o['sito']['slug']}/{seg(x)}"}
            h = await db.race_slug_history.find_one({"kind": "evento", "org_id": o["id"], "old": event_slug, "annullato": {"$ne": True}})
            x = await db.race_events.find_one({"org_id": o["id"], "id": h["race_id"]}, {"_id": 0}) if h else None
            if not x or not x.get("site_slug"):
                raise nf
            return {"redirect": f"/{o['sito']['slug']}/{x['site_slug']}"}
        if moved:
            return {"redirect": f"/{moved}/{seg(x)}"}
        s = x.get("sito") or {}
        preview = bool(anteprima) and secrets.compare_digest(anteprima, s.get("preview_token") or "-")
        ess = False
        if preview and web:
            c = s.get("bozza") or default_content(x, await get_event(x["org_id"], x["event_id"]))
        elif preview:
            c, ess = essential(x, await get_event(x["org_id"], x["event_id"])), True
        elif web and x.get("site_slug") and not s.get("sospeso_admin") and s.get("stato") in ("pubblicato", "archiviato") and s.get("pubblicato"):
            c = s["pubblicato"]
        elif race_on and race_live(x) and not s.get("sospeso_admin"):  # solo Event Race, oppure sito non ancora pubblicato: pagina essenziale
            c, ess = essential(x, await get_event(x["org_id"], x["event_id"])), True
        else:
            raise nf
        pub = await ctx["public"](x)
        g = eff(c["grafica"], pub)
        sez = [{**z, "dati": {**(z.get("dati") or {}), "testo": (z.get("dati") or {}).get("testo") or pub.get("descrizione") or ""}} if z["tipo"] == "presentazione" else z for z in c["sezioni"] if z.get("attiva")]
        url = f"{app_url}/{o['sito']['slug']}/{seg(x)}"
        sp = [{**p, "hero": "hero" in p["canali"] and not ess, "posizioni": p["canali"]} for p in await hub["live"](o["id"], x["event_id"], x, {"iscrizioni", "home_evento", "sezione"} if ess else WEB_CH)]
        return {"org": org_public(o), "slug": seg(x), "race_slug": x["slug"], "stato": "anteprima" if preview else "pubblicato" if ess else s.get("stato"), "archiviato": s.get("stato") == "archiviato" and not ess, "noindex": preview or bool((o.get("is_demo_official") or o.get("demo_protetta"))), "demo": bool((o.get("is_demo_official") or o.get("demo_protetta"))),
                "essenziale": ess, "race_attivo": race_on, "race_id": x["id"], "anteprima": preview, "grafica": g, "sezioni": sez, "sponsor": sp, "sponsor_categorie": list(dict.fromkeys(p["categoria"] for p in sp)), "seo": c.get("seo") or {},
                "race": pub, "iscrizioni_stato": "chiuse" if (s.get("stato") == "archiviato" and not ess) or not race_on else enroll_state(x, pub), "apertura": (x.get("iscrizioni") or {}).get("apertura"), "canonical": url,
                "pettorali": {"pubblicati": bool((x.get("pettorali") or {}).get("pubblicati")), "ritiro": (x.get("pettorali") or {}).get("ritiro") or ""}, "json_ld": json_ld(d0 := {"race": pub, "grafica": g, "seo": c.get("seo") or {}, "org": org_public(o), "canonical": url}, enroll_state(x, pub))}

    def json_ld(d: dict, stato: str) -> dict:
        ev, g = d["race"]["evento"], d["grafica"]
        img = d["seo"].get("immagine_url") or g.get("hero_url") or ""
        prezzi = [q["prezzo"] for q in d["race"].get("quote") or [] if isinstance(q.get("prezzo"), (int, float))]
        ld = {"@context": "https://schema.org", "@type": "SportsEvent", "name": g.get("titolo") or ev.get("nome"), "description": d["seo"].get("descrizione") or g.get("sottotitolo") or "", "startDate": ev.get("data_inizio"),
              "endDate": ev.get("data_fine") or ev.get("data_inizio"), "eventStatus": "https://schema.org/EventScheduled", "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode", "url": d["canonical"],
              "image": (app_url + img if img.startswith("/") else img) or None, "location": {"@type": "Place", "name": ev.get("localita") or ev.get("citta") or "", "address": ev.get("citta") or ""},
              "organizer": {"@type": "Organization", "name": d["org"]["nome_pubblico"], "url": f"{app_url}/{d['org']['slug']}"}}
        if prezzi:
            ld["offers"] = {"@type": "AggregateOffer", "priceCurrency": "EUR", "lowPrice": min(prezzi), "highPrice": max(prezzi), "url": d["canonical"] + "/iscrizioni",
                            "availability": "https://schema.org/" + ("InStock" if stato in ("aperte", "ultimi_posti") else "SoldOut" if stato == "sold_out" else "PreOrder" if stato == "non_aperte" else "Discontinued")}
        return {k: v for k, v in ld.items() if v not in (None, "")}

    async def branding(x: dict) -> dict:
        """Dati del sito usati dalla pagina di iscrizione: indirizzo canonico, grafica, sponsor autorizzati."""
        o = await _org(x["org_id"])
        os_ = o.get("sito") or {}
        sp = await hub["live"](x["org_id"], x["event_id"], x, {"iscrizioni", "carrello", "conferma"})
        path = canonical_path(o, x) if (await web_svc(o["id"]))["active"] else None
        ev = await get_event(x["org_id"], x["event_id"])
        logo = (await ctx["logo_url"](x["org_id"], ev) if ev.get("logo_url") else "") or ""
        pub = {"evento": {"logo_url": logo, "nome": ev.get("nome")}, **{k: x.get(k) for k in ("cover_url", "colore", "colore2", "colore_sfondo", "colore_testo", "sottotitolo")}}
        # la pagina iscrizioni usa la grafica dell'evento; se il sito pubblicato ha personalizzazioni proprie, valgono quelle
        g = eff(x["sito"]["pubblicato"]["grafica"] if path else default_content(x, ev)["grafica"], pub)
        return {"canonical_path": path or (f"/{os_['slug']}/{seg(x)}" if os_.get("slug") and race_live(x) else None),
                "sito": {"logo_url": g["logo_url"] or os_.get("logo_url") or "", "colore": g.get("colore_btn") or g["colore"], "colore2": g["colore2"], "sfondo": g["sfondo"], "testo": g["testo"], "cover_url": g["hero_url"],
                         "titolo": g["titolo"], "sottotitolo": g["sottotitolo"], "org": os_.get("nome_pubblico") or o.get("nome"), "org_path": f"/{os_['slug']}" if os_.get("slug") else None, "ha_sito": bool(path), "sponsor": sp}}

    @r.get("/public/race-sitemap.xml")
    async def sitemap():
        urls = []
        async for o in db.organizations.find({"sito.slug": {"$type": "string"}}, {"_id": 0, "id": 1, "sito": 1}):
            if not (await web_svc(o["id"]))["active"]:
                continue
            sites = [x for x in await live_sites(o["id"])]
            if o["sito"].get("home_attiva"):
                urls.append((f"{app_url}/{o['sito']['slug']}", None))
            urls += [(f"{app_url}/{o['sito']['slug']}/{x['site_slug']}", (x["sito"].get("published_at") or "")[:10]) for x in sites]
        body = "".join(f"<url><loc>{escape(u)}</loc>{f'<lastmod>{d}</lastmod>' if d else ''}</url>" for u, d in urls)
        return Response(content=f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>', media_type="application/xml")

    @r.get("/public/site-meta/{org_slug}/{event_slug}")
    async def site_meta(org_slug: str, event_slug: str):
        """Pagina minima con titolo, descrizione, Open Graph e Schema.org per i lettori che non eseguono JavaScript (anteprime social)."""
        d = await public_event(org_slug, event_slug)
        if d.get("redirect"):
            return Response(status_code=301, headers={"Location": app_url + d["redirect"]})
        ev, g = d["race"]["evento"], d["grafica"]
        title = d["seo"].get("titolo") or f"{g.get('titolo') or ev.get('nome')} – {d['org']['nome_pubblico']}"
        desc = d["seo"].get("descrizione") or g.get("sottotitolo") or f"{ev.get('nome')} · {ev.get('citta') or ''} · iscrizioni online"
        img = d["seo"].get("immagine_url") or g.get("hero_url") or ""
        img = app_url + img if img.startswith("/") else img
        import json
        ld = d["json_ld"]
        html = (f'<!doctype html><html lang="it"><head><meta charset="utf-8"><title>{escape(title)}</title><meta name="description" content="{escape(desc)}"><link rel="canonical" href="{escape(d["canonical"])}">'
                f'<meta property="og:type" content="website"><meta property="og:title" content="{escape(title)}"><meta property="og:description" content="{escape(desc)}"><meta property="og:url" content="{escape(d["canonical"])}">'
                + (f'<meta property="og:image" content="{escape(img)}">' if img else "") + '<script type="application/ld+json">' + json.dumps(ld).replace("</", "<\\/") + "</script></head>"
                f'<body><h1>{escape(title)}</h1><p>{escape(desc)}</p><a href="{escape(d["canonical"])}">{escape(d["canonical"])}</a></body></html>')
        return Response(content=html, media_type="text/html; charset=utf-8")

    # ---------------- Super Admin ----------------
    @r.get("/platform/race/sites")
    async def sa_sites(admin: dict = Depends(sa)):
        names = {o["id"]: o async for o in db.organizations.find({}, {"_id": 0, "id": 1, "nome": 1, "sito": 1})}
        rows = []
        async for x in db.race_events.find({"sito.stato": {"$exists": True}}, {"_id": 0, "id": 1, "org_id": 1, "event_id": 1, "site_slug": 1, "sito.stato": 1, "sito.sospeso_admin": 1, "sito.updated_at": 1}).sort("sito.updated_at", -1).limit(300):
            o = names.get(x["org_id"]) or {}
            rows.append({"id": x["id"], "org": o.get("nome"), "evento": (await get_event(x["org_id"], x["event_id"])).get("nome"), "url": site_url(o, x), "stato": x["sito"].get("stato"),
                         "sospeso_admin": bool(x["sito"].get("sospeso_admin")), "updated_at": x["sito"].get("updated_at")})
        return {"organizzazioni_con_home": sum(1 for o in names.values() if (o.get("sito") or {}).get("home_attiva")), "creati": len(rows), "pubblicati": sum(1 for s in rows if s["stato"] == "pubblicato" and not s["sospeso_admin"]), "siti": rows}

    # ---------------- Super Admin: gestione indirizzi ----------------
    async def slug_owner(name: str) -> dict:
        o = await db.organizations.find_one({"sito.slug": name}, {"_id": 0, "id": 1, "nome": 1})
        if o:
            return {"name": name, "stato": "attivo", "org_id": o["id"], "org": o.get("nome"), "destinazione": f"/{name}"}
        h = await db.race_slug_history.find_one({"kind": "org", "old": name, "annullato": {"$ne": True}}, {"_id": 0})
        if h:
            o = await _org(h["org_id"]) or {"nome": "organizzazione non più esistente"}
            return {"name": name, "stato": "reindirizzamento", "org_id": h["org_id"], "org": o.get("nome"), "destinazione": f"/{(o.get('sito') or {}).get('slug') or ''}", "dal": h.get("at")}
        if name in RESERVED_ORG:
            return {"name": name, "stato": "riservato", "org_id": None, "org": "Piattaforma CRMEvent", "destinazione": None}
        ok = bool(SLUG_RX.fullmatch(name)) and "--" not in name
        return {"name": name, "stato": "disponibile" if ok else "non_valido", "org_id": None, "org": None, "destinazione": None}

    @r.get("/platform/race/slugs")
    async def sa_slugs(admin: dict = Depends(sa)):
        hist = {}
        async for h in db.race_slug_history.find({"kind": "org"}, {"_id": 0}).sort("at", -1):
            hist.setdefault(h["org_id"], []).append({"old": h["old"], "stato": "disponibile" if h.get("annullato") else "reindirizzamento", "at": h.get("at"), "richiesta_liberazione": bool(h.get("richiesta_liberazione")) and not h.get("annullato"),
                                                     "liberato_at": h.get("liberato_at"), "liberato_da": h.get("liberato_da")})
        rows = []
        async for o in db.organizations.find({"$or": [{"sito.slug": {"$type": "string"}}, {"id": {"$in": list(hist)}}]}, {"_id": 0, "id": 1, "nome": 1, "sito": 1}).sort("nome", 1):
            s = o.get("sito") or {}
            rows.append({"org_id": o["id"], "org": o.get("nome"), "slug": s.get("slug") or None, "stato": "attivo" if s.get("slug") else "senza indirizzo", "home_attiva": bool(s.get("home_attiva")),
                         "url": f"{app_url}/{s['slug']}" if s.get("slug") else None, "assegnato_at": s.get("slug_creato_at") or s.get("slug_at"), "updated_at": s.get("slug_at"), "precedenti": hist.get(o["id"], [])})
        for oid in sorted(set(hist) - {r_["org_id"] for r_ in rows}):  # reindirizzamenti rimasti senza organizzazione
            rows.append({"org_id": oid, "org": "Organizzazione non più esistente", "slug": None, "stato": "senza indirizzo", "home_attiva": False, "url": None, "assegnato_at": None, "updated_at": None, "precedenti": hist[oid]})
        return {"indirizzi": rows, "richieste": sum(1 for r_ in rows for p in r_["precedenti"] if p["richiesta_liberazione"])}

    @r.get("/platform/race/slugs/check")
    async def sa_slug_check(name: str, admin: dict = Depends(sa)):
        return await slug_owner(name.strip().lower())

    @r.put("/platform/race/slugs/orgs/{org_id}")
    async def sa_slug_set(org_id: str, body: IdentityIn, admin: dict = Depends(sa)):
        o = await _org(org_id)
        if not o or not body.slug:
            raise HTTPException(status_code=404 if not o else 422, detail="Organizzazione non trovata" if not o else "Indica il nuovo indirizzo")
        new = body.slug.strip().lower()
        if new != ((o.get("sito") or {}).get("slug") or ""):
            await set_org_slug(o, new, body.vecchio, admin, True)
        return await slug_owner(new)

    @r.post("/platform/race/slugs/release")
    async def sa_slug_release(body: ReleaseIn, admin: dict = Depends(sa)):
        """Libera un indirizzo precedente (elimina il reindirizzamento). Un indirizzo attivo non si libera: va prima cambiato."""
        name = body.old.strip().lower()
        if await db.organizations.find_one({"sito.slug": name}, {"_id": 1}):
            raise HTTPException(status_code=409, detail="Questo indirizzo è attivo: prima assegna un nuovo indirizzo all'organizzazione")
        res = await db.race_slug_history.update_many({"kind": "org", "old": name, **({"org_id": body.org_id} if body.org_id else {}), "annullato": {"$ne": True}}, {"$set": {"annullato": True, "richiesta_liberazione": False, "liberato_at": _iso(), "liberato_da": admin.get("email")}})
        if not res.matched_count:
            raise HTTPException(status_code=404, detail="Reindirizzamento non trovato")
        await audit(admin, "race_slug_released", org_id=body.org_id, detail=name)
        return await slug_owner(name)

    @r.put("/platform/race/sites/{rid}")
    async def sa_site_suspend(rid: str, body: AdminSiteIn, admin: dict = Depends(sa)):
        res = await db.race_events.update_one({"id": rid, "sito.stato": {"$exists": True}}, {"$set": {"sito.sospeso_admin": body.sospeso}})
        if not res.matched_count:
            raise HTTPException(status_code=404, detail="Sito non trovato")
        await audit(admin, "race_site_sospeso_admin" if body.sospeso else "race_site_riattivato_admin", detail=rid)
        return {"ok": True}

    # ---------------- Event Web: area gestionale ----------------
    async def web_rows(org_id: str) -> list:
        o, out = await _org(org_id), []
        race_on = (await svc(org_id))["active"]
        async for x in db.race_events.find({"org_id": org_id}, {"_id": 0}).sort("created_at", -1):
            ev, s = await get_event(org_id, x["event_id"]), x.get("sito") or {}
            g = (s.get("bozza") or {}).get("grafica") or {}
            out.append({"id": x["id"], "event_id": x["event_id"], "nome": ev.get("nome"), "logo_url": g.get("logo_url") or ev.get("logo_url") or "", "cover_url": g.get("hero_url") or x.get("cover_url") or "", "data": ev.get("data_inizio"),
                        "citta": ev.get("citta") or ev.get("localita"), "stato": "archiviato" if x.get("archiviato") else x.get("stato"), "sito_stato": s.get("stato") or "da_configurare", "sospeso_admin": bool(s.get("sospeso_admin")),
                        "iscrizioni": enroll_state(x, await ctx["public"](x)) if race_on else "chiuse", "sponsor": await db.sponsor_links.count_documents({"org_id": org_id, "scope": "evento", "event_id": x["event_id"]}),
                        "url": site_url(o, x) if s.get("stato") == "pubblicato" else None, "evidenza": bool(s.get("evidenza")), "updated_at": s.get("updated_at"), "demo": bool(x.get("demo"))})
        return out

    @r.get("/web/dashboard")
    async def web_dashboard(user: dict = Depends(editor)):
        o, rows = await _org(user["org_id"]), await web_rows(user["org_id"])
        s = o.get("sito") or {}
        ops = await db.audit_logs.find({"org_id": o["id"], "action": {"$regex": "^(race_site_|race_identity|race_slug|sponsor_|web_)"}}, {"_id": 0, "created_at": 1, "action": 1, "detail": 1, "actor_email": 1}).sort("created_at", -1).to_list(8)
        return {"indirizzo": f"{app_url}/{s['slug']}" if s.get("slug") else None, "slug": s.get("slug") or None, "home_attiva": bool(s.get("home_attiva")), "eventi": len(rows),
                "siti_pubblicati": sum(1 for x in rows if x["sito_stato"] == "pubblicato"), "siti_bozza": sum(1 for x in rows if x["sito_stato"] in ("bozza", "da_configurare")),
                "sponsor_istituzionali": await db.sponsor_links.count_documents({"org_id": o["id"], "scope": "org", "pubblicato": True}), "sponsor_eventi": await db.sponsor_links.count_documents({"org_id": o["id"], "scope": "evento"}),
                "race_attivo": (await svc(o["id"]))["active"], "ultime_modifiche": ops}

    @r.get("/web/events")
    async def web_events(user: dict = Depends(editor)):
        return await web_rows(user["org_id"])

    @r.get("/web/builder")
    async def web_builder(user: dict = Depends(editor)):
        """Fonte unica della schermata Website builder: stato del sito pubblico e stato del nuovo CMS, per organizzazione ed eventi."""
        o, rows = await _org(user["org_id"]), await web_rows(user["org_id"]); s = o.get("sito") or {}; cms = {}
        async for w in db.web_sites.find({"org_id": o["id"]}, {"_id": 0, "id": 1, "race_id": 1, "attivo": 1}):
            home = await db.web_pages.find_one({"site_id": w["id"], "home": True, "eliminata": {"$ne": True}}, {"_id": 0, "id": 1})
            cms[w.get("race_id")] = {"id": w["id"], "attivo": bool(w.get("attivo")), "home_page_id": (home or {}).get("id"), "pagine": await db.web_pages.count_documents({"site_id": w["id"], "eliminata": {"$ne": True}})}
        pub = org_public(o)
        return {"org": {"nome": pub.get("nome_pubblico") or o.get("nome"), "logo_url": pub.get("logo_url"), "cover_url": s.get("cover_url"), "slug": s.get("slug") or None, "url": f"{app_url}/{s['slug']}" if s.get("slug") else None,
                        "pubblicato": bool(s.get("home_attiva")), "cms": cms.get(None)}, "eventi": [{**x, "cms": cms.get(x["id"])} for x in rows]}

    @r.get("/web/events/{rid}")
    async def web_event(rid: str, user: dict = Depends(editor)):
        x = await get_race(user, rid)
        return {"id": x["id"], "event_id": x["event_id"], "slug": x["slug"], "evento": {"nome": (await get_event(x["org_id"], x["event_id"])).get("nome")}, "race_attivo": (await svc(x["org_id"]))["active"]}

    @r.put("/web/events/{rid}/evidenza")
    async def web_featured(rid: str, body: AdminSiteIn, user: dict = Depends(editor)):
        await get_race(user, rid)
        await db.race_events.update_one({"id": rid}, {"$set": {"sito.evidenza": body.sospeso}})
        return {"ok": True}

    @r.delete("/web/events/{rid}/site")
    async def web_site_delete(rid: str, user: dict = Depends(editor)):
        """Elimina solo il sito dell'evento (contenuti e pubblicazione): evento, iscrizioni e sponsor restano in Event Race."""
        x = await get_race(user, rid)
        await db.race_events.update_one({"id": rid}, {"$unset": {"sito": ""}, "$set": {"updated_at": _iso()}})
        await audit(user, "web_site_deleted", org_id=x["org_id"], detail=x.get("site_slug") or x["slug"])
        return {"ok": True}

    # ---------------- Super Admin: Event Web ----------------
    @r.get("/platform/web/monitor")
    async def sa_web(admin: dict = Depends(sa)):
        rows = []
        async for o in db.organizations.find({"id": {"$ne": "__platform__"}}, {"_id": 0, "id": 1, "nome": 1, "type": 1, "sito": 1}).sort("nome", 1):
            w, s = await web_svc(o["id"]), o.get("sito") or {}
            d = await db.org_services.find_one({"org_id": o["id"], "service": "web"}, {"_id": 0}) or {}
            rows.append({"org_id": o["id"], "nome": o.get("nome"), "tipo": o.get("type"), "stato": "attivo" if w["active"] else "visibile" if w["visible"] else "nascosto", "migrato": w["legacy"], "slug": s.get("slug") or None,
                         "home_attiva": bool(s.get("home_attiva")), "siti_pubblicati": await db.race_events.count_documents({"org_id": o["id"], "sito.stato": "pubblicato"}),
                         "siti_bozza": await db.race_events.count_documents({"org_id": o["id"], "sito.stato": "bozza"}), "updated_at": d.get("updated_at"), "updated_by": d.get("updated_by")})
        act = [x for x in rows if x["stato"] == "attivo"]
        return {"abilitate": len(act), "con_sito": sum(1 for x in act if x["home_attiva"] or x["siti_pubblicati"]), "home_pubblicate": sum(1 for x in act if x["home_attiva"]), "siti_pubblicati": sum(x["siti_pubblicati"] for x in rows),
                "siti_bozza": sum(x["siti_bozza"] for x in rows), "indirizzi": sum(1 for x in rows if x["slug"]), "reindirizzamenti": await db.race_slug_history.count_documents({"annullato": {"$ne": True}}),
                "errori": [{"at": e["at"], "motivo": e.get("motivo")} async for e in db.race_errors.find({"kind": "pubblicazione"}, {"_id": 0}).sort("at", -1).limit(10)], "organizzazioni": rows}

    KEEP = ("slug", "slug_at", "slug_creato_at", "nome_pubblico", "logo_url", "colore", "colore2", "email", "telefono", "privacy_url", "dati_legali")

    async def web_reset_info(o: dict) -> dict:
        race_on = (await svc(o["id"]))["active"] or bool(await db.race_events.find_one({"org_id": o["id"]}, {"_id": 1}))
        s = o.get("sito") or {}
        return {"org_id": o["id"], "org": o.get("nome"), "possibile": True, "motivo": None, "race_in_uso": race_on, "indirizzo": None if race_on else s.get("slug") or None, "home_attiva": bool(s.get("home_attiva")),
                "siti": await db.race_events.count_documents({"org_id": o["id"], "sito.stato": {"$exists": True}}), "sponsor_istituzionali": await db.sponsor_links.count_documents({"org_id": o["id"], "scope": "org"}),
                "reindirizzamenti": 0 if race_on else await db.race_slug_history.count_documents({"org_id": o["id"], "kind": "org", "annullato": {"$ne": True}}),
                "dipendenze": ([f"Event Race usa l'indirizzo «/{s['slug']}»: indirizzo, nome, logo e colori restano" if s.get("slug") else "Event Race è in uso: nome, logo e colori restano"] if race_on else [])
                + ["Le pagine degli eventi tornano alla versione essenziale di Event Race (se le iscrizioni sono pubblicate)"],
                "conservati": ["Organizzazione, utenti e abbonamenti", "Eventi, percorsi, quote, iscrizioni, ordini e pagamenti di Event Race", "Aziende e sponsor dei singoli eventi (condivisi con Event Race e CRMEvent)",
                               "Attivazione del modulo Event Web", "Immagini e documenti caricati (restano nello spazio di archiviazione)"]}

    @r.get("/platform/web/orgs/{org_id}/reset-info")
    async def sa_web_reset_info(org_id: str, admin: dict = Depends(sa)):
        o = await _org(org_id)
        if not o:
            raise HTTPException(status_code=404, detail="Organizzazione non trovata")
        return await web_reset_info(o)

    @r.post("/platform/web/orgs/{org_id}/reset")
    async def sa_web_reset(org_id: str, body: dict, admin: dict = Depends(sa)):
        o = await _org(org_id)
        if not o:
            raise HTTPException(status_code=404, detail="Organizzazione non trovata")
        if not body.get("confermo") or str(body.get("nome") or "").strip().casefold() != (o.get("nome") or "").strip().casefold():
            raise HTTPException(status_code=422, detail="Conferma non valida: spunta la casella e scrivi il nome esatto dell'organizzazione")
        info, s = await web_reset_info(o), o.get("sito") or {}
        await db.race_events.update_many({"org_id": org_id, "sito": {"$exists": True}}, {"$unset": {"sito": ""}})
        await db.sponsor_links.delete_many({"org_id": org_id, "scope": "org"})
        if info["race_in_uso"]:
            drop = {f"sito.{k}": "" for k in s if k not in KEEP}
            if drop:
                await db.organizations.update_one({"id": org_id}, {"$unset": drop})
        else:
            await db.organizations.update_one({"id": org_id}, {"$unset": {"sito": ""}})
            await db.race_slug_history.delete_many({"org_id": org_id})
        await audit(admin, "web_reset", org_id=org_id, org_name=o.get("nome"), detail=f"{info['siti']} siti evento · {info['sponsor_istituzionali']} sponsor istituzionali · indirizzo {'conservato' if info['race_in_uso'] else info['indirizzo'] or '—'}")
        return {"ok": True, "siti": info["siti"], "indirizzo_liberato": info["indirizzo"]}

    nw = site_news.build(db, ctx)
    r.include_router(nw["router"])
    cms = web_cms.build(db, {**ctx, "news": nw, "clean": clean, "public_org": public_org, "public_event": public_event, "backend_url": (os.environ.get("BACKEND_PUBLIC_URL") or app_url).rstrip("/")})
    ai = event_ai.build(db, {**ctx, "news": nw, "public_org": public_org, "public_event": public_event})
    r.include_router(ai["router"])
    r.include_router(cms["router"])

    async def all_indexes():
        await ensure_indexes()
        await cms["ensure_indexes"]()
        await nw["ensure_indexes"]()
        await ai["ensure_indexes"]()
    return {"router": r, "ensure_indexes": all_indexes, "branding": branding, "ensure_org_slug": ensure_org_slug}
