"""Event Web — CMS: siti (organizzazione/evento), pagine a blocchi con bozza/pubblicato/versioni, menu, temi, libreria multimediale, moduli → CRM.
I contenuti sono solo testo e indirizzi verificati (race_site.clean): nessun HTML o JavaScript dell'organizzatore viene mai eseguito."""
import asyncio
import hashlib
import io
import re
import site_news
import unicodedata
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

import storage_utils as SU

TEMPLATES = ("sport_modern", "premium_editorial", "minimal_race")
RESERVED_PAGE = {"iscrizioni", "gestione", "ordine", "anteprima", "api", "home"}
FORM_TYPES = ("informazioni", "sponsor", "expo", "volontario", "staff", "collaborazione", "newsletter")
VIDEO_MAX = 60 * 1024 * 1024
MIME = {"webp": "image/webp", "pdf": "application/pdf", "gpx": "application/gpx+xml", "mp4": "video/mp4", "webm": "video/webm", "svg": "image/svg+xml", "gif": "image/gif"}


def _iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _id() -> str:
    return uuid.uuid4().hex[:12]


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).strip("-")[:50].strip("-")


def blk(_t: str, **dati) -> dict:
    return {"id": _id(), "tipo": _t, "dati": dati, "stile": {}}


def anchors(bl: list) -> list:
    """Ogni blocco riceve un identificativo di sezione univoco nella pagina e stabile nel tempo (non cambia se il titolo viene modificato)."""
    used, out = {"contenuto"}, []
    for b in bl or []:
        st = dict(b.get("stile") or {}); a = slugify(st.get("ancora") or "")
        if not a or a in used:
            base = (slugify(str((b.get("dati") or {}).get("titolo") or "")) or slugify(b.get("tipo") or "") or "sezione")[:40].strip("-"); a, n = base, 2
            while a in used:
                a = f"{base}-{n}"; n += 1
        used.add(a); st["ancora"] = a; out.append({**b, "stile": st})
    return out


def anchor_of(bl: list, block_id: Optional[str], name: Optional[str]) -> str:
    """Sezione di destinazione di un collegamento: stessa regola di `anchorOf` nel sito (blocco scelto, oppure nome scritto a mano in passato)."""
    a = lambda b: (b.get("stile") or {}).get("ancora") or ""; n = slugify(name or ""); t = lambda b: slugify(b.get("tipo") or "")
    b = next((x for x in bl if block_id and x.get("id") == block_id), None) or (n and (next((x for x in bl if a(x) == n), None) or next((x for x in bl if slugify(str((x.get("dati") or {}).get("titolo") or "")) == n), None) or next((x for x in bl if t(x) == n or t(x) in n.split("-")), None))) or None
    return a(b) if b else "" if block_id else n


def legacy_blocks(sezioni: list, descr: str = "") -> list:
    """Sezioni del sito precedente → blocchi modificabili, senza perdere testi e immagini. «origine» ricorda la sezione di partenza."""
    out = []

    def add(t, _t, **dati):
        out.append({**blk(_t, **dati), "origine": t})
    for z in sezioni or []:
        if not z.get("attiva", True):
            continue
        t, d, tit = z.get("tipo"), z.get("dati") or {}, z.get("titolo") or ""
        if t == "percorsi":
            add(t, "percorso", titolo=tit, fonte="race")
        elif t == "iscrizioni":
            add(t, "quote", titolo=tit, fonte="race")
        elif t == "sponsor":
            add(t, "sponsor", titolo=tit, fonte="crm")
        elif t == "contatti":
            add(t, "contatti", titolo=tit, fonte="crm", testo=d.get("testo") or "")
        elif t == "programma":
            add(t, "programma", titolo=tit, voci=d.get("voci") or [])
        elif t == "faq":
            add(t, "faq", titolo=tit, voci=d.get("voci") or [])
        elif t == "news":
            add(t, "news", titolo=tit, fonte="manuale", voci=d.get("voci") or [])
        elif t == "galleria":
            add(t, "galleria", titolo=tit, immagini=[i for v in d.get("voci") or [] for i in v.get("immagini") or []])
        elif t == "info_utili":
            add(t, "schede", titolo=tit, voci=d.get("voci") or [])
        elif t == "info":
            lab = {"partenza": "Partenza", "arrivo": "Arrivo", "tipologia": "Tipologia"}
            add(t, "info_evento", titolo=tit, fonte="race", voci=[{"titolo": lab.get(k, k.capitalize()), "testo": v} for k, v in d.items() if isinstance(v, str) and v])
        elif t == "ritiro_pettorali":
            lab = {"luogo": "Luogo", "date": "Date", "orari": "Orari", "documenti": "Documenti necessari", "modalita": "Modalità"}
            voci = [{"titolo": lab.get(k, k.capitalize()), "testo": v} for k, v in d.items() if isinstance(v, str) and v]
            if voci:
                add(t, "schede", titolo=tit, voci=voci)
        elif t == "regolamento":
            add(t, "regolamento", titolo=tit, testo=d.get("testo") or "", pdf_url=d.get("pdf_url") or "")
        else:
            im = d.get("immagini") or []; testo = d.get("testo") or (descr if t == "presentazione" else "")
            if testo or im:
                add(t, "testo_immagine", titolo=tit, testo=testo + (f"\n\nRitiro: {d['ritiro']}" if d.get("ritiro") else ""), immagine_url=im[0] if im else "")
                if len(im) > 1:
                    add(t, "galleria", titolo="", immagini=im[1:])
    return out


class SiteIn(BaseModel):
    race_id: Optional[str] = None


class SiteUpd(BaseModel):
    template: Optional[str] = None
    tema: Optional[dict] = None
    menu: Optional[list] = None
    footer: Optional[dict] = None
    impostazioni: Optional[dict] = None
    news: Optional[list] = None


class PageIn(BaseModel):
    titolo: str = Field(min_length=1, max_length=120)
    slug: Optional[str] = None
    da: Optional[str] = None
    blocchi: Optional[list] = None


class PageUpd(BaseModel):
    titolo: Optional[str] = Field(default=None, min_length=1, max_length=120)
    slug: Optional[str] = None
    seo: Optional[dict] = None
    in_menu: Optional[bool] = None
    home: Optional[bool] = None
    stato: Optional[str] = Field(default=None, pattern="^(bozza|nascosta|archiviata)$")
    blocchi: Optional[list] = None


class OrderIn(BaseModel):
    ids: list


class SavedIn(BaseModel):
    nome: str = Field(min_length=1, max_length=80)
    blocco: dict


class MediaUpd(BaseModel):
    nome: Optional[str] = Field(default=None, max_length=160)
    alt: Optional[str] = Field(default=None, max_length=300)
    cartella: Optional[str] = Field(default=None, max_length=120)


class MediaLink(BaseModel):
    url: str
    nome: str = Field(min_length=1, max_length=160)
    cartella: str = ""


class ReqUpd(BaseModel):
    stato: Optional[str] = Field(default=None, pattern="^(nuova|in_lavorazione|chiusa)$")
    assegnato: Optional[str] = Field(default=None, max_length=120)
    note: Optional[str] = Field(default=None, max_length=2000)


class FormIn(BaseModel):
    dati: dict
    consenso: bool = False
    sito: str = ""  # campo trappola antispam: deve restare vuoto
    t: int = 0


def build(db, ctx: dict):
    r = APIRouter()
    editor, get_race, audit, clean = ctx["web_editor"], ctx["race"], ctx["audit"], ctx["clean"]
    media_editor, news = ctx["any_editor"], ctx["news"]  # libreria e news: condivise tra Event Web ed Event Race
    media_synced: set = set()

    async def media_sync(org_id: str) -> None:
        """Una sola volta per organizzazione: le immagini già caricate (loghi, copertine, percorsi, sponsor, prodotti) entrano nella libreria. I file non vengono copiati."""
        if org_id in media_synced:
            return
        if not await db.web_media_sync.find_one({"org_id": org_id}, {"_id": 1}):
            have = set(await db.web_media.distinct("file_id", {"org_id": org_id})); n = 0
            async for f in db.files.find({"org_id": org_id, "is_deleted": {"$ne": True}, "public_token": {"$exists": True, "$ne": None}, "content_type": {"$regex": "^image/"}}, {"_id": 0}):
                if f["id"] in have:
                    continue
                name = f.get("original_filename") or "immagine"
                await db.web_media.insert_one({"id": _id(), "org_id": org_id, "file_id": f["id"], "nome": name.rsplit(".", 1)[0][:160], "alt": "", "cartella": "Caricati in precedenza", "tipo": "immagine", "ext": name.rsplit(".", 1)[-1].lower() if "." in name else "",
                                               "size": f.get("size") or 0, "w": None, "h": None, "url": f"{pub_base}/api/files/public/{f['public_token']}", "created_at": f.get("created_at") or _iso(), "origine": "archivio"})
                n += 1
            await db.web_media_sync.update_one({"org_id": org_id}, {"$set": {"org_id": org_id, "at": _iso(), "recuperati": n}}, upsert=True)
        media_synced.add(org_id)
    public_org, public_event, send_email, pub_base = ctx["public_org"], ctx["public_event"], ctx.get("send_email"), ctx["backend_url"]

    async def ensure_indexes():
        await db.web_sites.create_index([("org_id", 1), ("race_id", 1)], unique=True)
        await db.web_pages.create_index([("site_id", 1), ("slug", 1)])
        await db.web_media.create_index([("org_id", 1), ("cartella", 1)])
        await db.web_requests.create_index([("org_id", 1), ("created_at", -1)])

    async def is_demo(org_id: str) -> bool:
        return bool(await db.organizations.find_one({"id": org_id, "$or": [{"is_demo_official": True, "type": "test"}, {"demo_protetta": True}]}, {"_id": 1}))

    async def _site(user: dict, sid: str) -> dict:
        s = await db.web_sites.find_one({"id": sid, "org_id": user["org_id"]}, {"_id": 0})
        if not s:
            raise HTTPException(status_code=404, detail="Sito non trovato")
        return s

    async def _page(user: dict, pid: str) -> dict:
        p = await db.web_pages.find_one({"id": pid, "org_id": user["org_id"], "eliminata": {"$ne": True}}, {"_id": 0})
        if not p:
            raise HTTPException(status_code=404, detail="Pagina non trovata")
        return p

    async def slug_problem(site: dict, slug: str, pid: Optional[str]) -> Optional[str]:
        if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,48})[a-z0-9]", slug or "") or "--" in slug:
            return "Indirizzo non valido: usa lettere minuscole, numeri e trattini (da 2 a 50 caratteri)"
        if slug in RESERVED_PAGE:
            return "Questo indirizzo è riservato: scegline un altro"
        if await db.web_pages.find_one({"site_id": site["id"], "slug": slug, "id": {"$ne": pid}, "eliminata": {"$ne": True}}, {"_id": 1}):
            return "Esiste già una pagina con questo indirizzo"
        if not site.get("race_id") and (await db.race_events.find_one({"org_id": site["org_id"], "$or": [{"site_slug": slug}, {"slug": slug}]}, {"_id": 1})
                                        or await db.race_slug_history.find_one({"kind": "evento", "org_id": site["org_id"], "old": slug, "annullato": {"$ne": True}}, {"_id": 1})):
            return "Questo indirizzo è già usato da un tuo evento: scegline un altro"
        return None

    async def free_slug(site: dict, base: str) -> str:
        base = slugify(base) or "pagina"
        base = base if len(base) > 1 else base + "-1"
        for cand in [base, *(f"{base}-{i}" for i in range(2, 60))]:
            if not await slug_problem(site, cand, None):
                return cand
        return f"{base}-{_id()[:5]}"

    async def new_page(site: dict, titolo: str, blocchi: list, slug: Optional[str] = None, home: bool = False, publish: bool = False, by: str = "") -> dict:
        n = await db.web_pages.count_documents({"site_id": site["id"]})
        p = {"id": _id(), "site_id": site["id"], "org_id": site["org_id"], "titolo": titolo, "slug": "" if home else await free_slug(site, slug or titolo), "home": home, "ordine": n, "stato": "pubblicata" if publish else "bozza",
             "in_menu": not home, "seo": {}, "blocchi": (blocchi := anchors(blocchi)), "pub": {"titolo": titolo, "blocchi": blocchi, "seo": {}, "at": _iso()} if publish else None, "created_at": _iso(), "updated_at": _iso(), "updated_by": by}
        await db.web_pages.insert_one({**p})
        return p

    def default_menu(pages: list, race: bool) -> list:
        m = [{"id": _id(), "etichetta": p["titolo"], "tipo": "pagina", "page_id": p["id"], "visibile": True, "figli": []} for p in pages]
        return m + ([{"id": _id(), "etichetta": "Iscriviti", "tipo": "iscrizioni", "evidenza": True, "visibile": True, "figli": []}] if race else [])

    async def ensure_site(user: dict, race_id: Optional[str]) -> dict:
        """Crea il sito CMS partendo dai contenuti esistenti: il sito precedente non viene toccato e resta ripristinabile."""
        s = await db.web_sites.find_one({"org_id": user["org_id"], "race_id": race_id}, {"_id": 0})
        if s:
            return s
        o = await db.organizations.find_one({"id": user["org_id"]}, {"_id": 0}) or {}
        if race_id:
            x = await get_race(user, race_id); ls = x.get("sito") or {}; c = ls.get("bozza") or ls.get("pubblicato") or {}; g = c.get("grafica") or {}
            nome = g.get("titolo") or (await db.events.find_one({"id": x["event_id"]}, {"_id": 0, "nome": 1}) or {}).get("nome") or "Evento"
            home = [blk("hero", fonte="race", titolo="", sottotitolo="", immagine_url="", btn="Iscriviti", btn_tipo="iscrizioni"), blk("countdown", fonte="race", titolo="Ci vediamo alla partenza"),
                    blk("distanze", fonte="race", titolo="Le distanze"), *legacy_blocks(c.get("sezioni"), x.get("descrizione") or "")]
            tema = {k: v for k, v in (("primario", g.get("colore") or x.get("colore")), ("secondario", g.get("colore2") or x.get("colore2")), ("sfondo", g.get("sfondo")), ("pulsanti", g.get("colore_btn"))) if v}
        else:
            ls = o.get("sito") or {}; nome = ls.get("nome_pubblico") or o.get("nome") or "Organizzazione"
            home = [blk("hero", fonte="crm", titolo=ls.get("titolo_hero") or "", sottotitolo=ls.get("claim") or "", immagine_url=ls.get("cover_url") or "", btn="Scopri gli eventi", btn_tipo="ancora", btn_ancora="eventi"),
                    blk("eventi", titolo="I nostri eventi", fonte="crm"), *([blk("testo", titolo="Chi siamo", testo=ls["chi_siamo"])] if ls.get("chi_siamo") else []),
                    *([blk("news", titolo="News", fonte="sito")] if ls.get("news") else []), *([blk("galleria", titolo="Gallery", immagini=ls["galleria"])] if ls.get("galleria") else []),
                    blk("sponsor", titolo="Sponsor & Partner", fonte="crm"), blk("form_contatti", titolo="Contatti", tipo="informazioni")]
            tema = {k: v for k, v in (("primario", ls.get("colore")), ("secondario", ls.get("colore2"))) if v}
        s = {"id": _id(), "org_id": user["org_id"], "race_id": race_id, "nome": nome, "attivo": False, "news": [], "impostazioni": {}, "created_at": _iso(), "updated_at": _iso(), "migrato_da_sito_precedente": True,
             "bozza": {"template": "sport_modern", "tema": tema, "menu": [], "footer": {}}, "pubblicato": None}
        try:
            await db.web_sites.insert_one({**s})
        except Exception:
            return await db.web_sites.find_one({"org_id": user["org_id"], "race_id": race_id}, {"_id": 0})
        await new_page(s, "Home", clean(home, "blocchi"), home=True, by=user.get("email", ""))
        s["bozza"]["menu"] = default_menu([], bool(race_id))
        await db.web_sites.update_one({"id": s["id"]}, {"$set": {"bozza.menu": s["bozza"]["menu"]}})
        await audit(user, "web_cms_site_created", org_id=user["org_id"], detail=nome)
        return s

    async def fix_anchors(p: dict) -> dict:
        """Assegna (una sola volta) gli identificativi di sezione alle pagine create prima di questa funzione."""
        bl = anchors(p.get("blocchi")); upd = {} if bl == (p.get("blocchi") or []) else {"blocchi": bl}
        if p.get("pub"):
            by = {b.get("id"): b["stile"]["ancora"] for b in bl}; old = p["pub"].get("blocchi") or []
            pb = anchors([{**b, "stile": {**(b.get("stile") or {}), "ancora": (b.get("stile") or {}).get("ancora") or by.get(b.get("id")) or ""}} for b in old])
            if pb != old:
                upd["pub.blocchi"] = pb; p = {**p, "pub": {**p["pub"], "blocchi": pb}}
        if upd:
            await db.web_pages.update_one({"id": p["id"]}, {"$set": upd})
        return {**p, "blocchi": bl}

    async def pages_of(sid: str) -> list:
        return await db.web_pages.find({"site_id": sid, "eliminata": {"$ne": True}}, {"_id": 0, "blocchi": 0, "pub": 0}).sort("ordine", 1).to_list(300)

    # ---------------- siti ----------------
    @r.get("/web/cms/sites")
    async def sites(user: dict = Depends(editor)):
        have = {s["race_id"]: s async for s in db.web_sites.find({"org_id": user["org_id"]}, {"_id": 0, "bozza": 0, "pubblicato": 0, "news": 0})}
        out = [{"race_id": None, "nome": "Sito dell'organizzazione", "scope": "org", "site": have.get(None)}]
        async for x in db.race_events.find({"org_id": user["org_id"], "archiviato": {"$ne": True}}, {"_id": 0, "id": 1, "event_id": 1, "slug": 1, "site_slug": 1}).sort("created_at", 1):
            ev = await db.events.find_one({"id": x["event_id"]}, {"_id": 0, "nome": 1, "data_inizio": 1}) or {}
            out.append({"race_id": x["id"], "nome": ev.get("nome") or x["slug"], "data": ev.get("data_inizio"), "scope": "evento", "slug": x.get("site_slug") or x["slug"], "site": have.get(x["id"])})
        return out

    @r.post("/web/cms/sites")
    async def create_site(body: SiteIn, user: dict = Depends(editor)):
        return await ensure_site(user, body.race_id)

    @r.get("/web/cms/sites/{sid}")
    async def site_get(sid: str, user: dict = Depends(editor)):
        s = await _site(user, sid)
        o = await db.organizations.find_one({"id": user["org_id"]}, {"_id": 0, "sito": 1}) or {}
        x = await db.race_events.find_one({"id": s["race_id"]}, {"_id": 0, "slug": 1, "site_slug": 1, "descrizione": 1, "sito": 1}) if s.get("race_id") else None
        ls = (x or {}).get("sito") or {}; old = ls.get("bozza") or ls.get("pubblicato") or {}
        base = f"/{(o.get('sito') or {}).get('slug')}" + (f"/{x.get('site_slug') or x['slug']}" if x else "")
        tok = ((x or {}).get("sito") or {}).get("preview_token") if x else (o.get("sito") or {}).get("preview_token")
        return {**s, "footer_social": await footer_social(s, s.get("bozza") or {}, True), "pages": await pages_of(sid), "base": base, "preview_token": tok, "legacy": clean(legacy_blocks(old.get("sezioni"), (x or {}).get("descrizione") or ""), "blocchi") if x else [], "nuove_richieste": await db.web_requests.count_documents({"site_id": sid, "stato": "nuova"})}

    @r.put("/web/cms/sites/{sid}")
    async def site_put(sid: str, body: SiteUpd, user: dict = Depends(editor)):
        s = await _site(user, sid); upd = {"updated_at": _iso()}
        if body.template is not None:
            if body.template not in TEMPLATES:
                raise HTTPException(status_code=422, detail="Template non disponibile")
            upd["bozza.template"] = body.template
        for k in ("tema", "menu", "footer"):
            if getattr(body, k) is not None:
                upd[f"bozza.{k}"] = clean(getattr(body, k), k)
        if body.impostazioni is not None:
            upd["impostazioni"] = clean(body.impostazioni, "impostazioni")
        if body.news is not None:
            upd["news"] = [{**n, "id": n.get("id") or _id()} for n in clean(body.news, "news")]
        await db.web_sites.update_one({"id": sid}, {"$set": upd})
        return await site_get(sid, user)

    @r.post("/web/cms/sites/{sid}/publish")
    async def site_publish(sid: str, user: dict = Depends(editor)):
        """Rende pubblici template, grafica e menu; attiva il nuovo sito al posto del precedente (che resta salvato)."""
        s = await _site(user, sid)
        if not await db.web_pages.find_one({"site_id": sid, "home": True, "stato": "pubblicata"}, {"_id": 1}):
            raise HTTPException(status_code=422, detail="Pubblica prima la homepage")
        await db.web_sites.update_one({"id": sid}, {"$set": {"pubblicato": {**s["bozza"], "at": _iso()}, "attivo": True, "updated_at": _iso()}})
        await audit(user, "web_cms_site_published", org_id=user["org_id"], detail=s["nome"])
        return await site_get(sid, user)

    @r.post("/web/cms/sites/{sid}/disattiva")
    async def site_off(sid: str, user: dict = Depends(editor)):
        """Ripristino: torna visibile il sito precedente; pagine e blocchi restano salvati."""
        await _site(user, sid)
        await db.web_sites.update_one({"id": sid}, {"$set": {"attivo": False, "updated_at": _iso()}})
        return await site_get(sid, user)

    # ---------------- pagine ----------------
    @r.post("/web/cms/sites/{sid}/pages")
    async def page_create(sid: str, body: PageIn, user: dict = Depends(editor)):
        s = await _site(user, sid); src = await _page(user, body.da) if body.da else None
        if body.slug and (why := await slug_problem(s, body.slug, None)):
            raise HTTPException(status_code=409, detail=why)
        bl = [{**b, "id": _id()} for b in ((src or {}).get("blocchi") or clean(body.blocchi or [], "blocchi")) if isinstance(b, dict) and b.get("tipo")]
        return await new_page(s, body.titolo.strip(), bl, body.slug, by=user.get("email", ""))

    @r.get("/web/cms/pages/{pid}")
    async def page_get(pid: str, user: dict = Depends(editor)):
        p = await _page(user, pid)
        return {**p, "modifiche_non_pubblicate": not p.get("pub") or p["pub"].get("blocchi") != p.get("blocchi") or p["pub"].get("titolo") != p["titolo"]}

    async def snapshot(p: dict, motivo: str, by: str):
        await db.web_page_versions.insert_one({"id": _id(), "page_id": p["id"], "org_id": p["org_id"], "at": _iso(), "by": by, "motivo": motivo, "titolo": p["titolo"], "blocchi": p.get("blocchi") or []})
        old = await db.web_page_versions.find({"page_id": p["id"]}, {"_id": 0, "id": 1}).sort("at", -1).skip(30).to_list(200)
        if old:  # storico limitato alle ultime 30 versioni della pagina
            await db.web_page_versions.update_many({"id": {"$in": [v["id"] for v in old]}}, {"$set": {"scaduta": True, "blocchi": []}})

    @r.put("/web/cms/pages/{pid}")
    async def page_put(pid: str, body: PageUpd, user: dict = Depends(editor)):
        p = await _page(user, pid); s = await _site(user, p["site_id"]); upd = {"updated_at": _iso(), "updated_by": user.get("email", "")}
        if body.titolo is not None:
            upd["titolo"] = body.titolo.strip()
        if body.slug is not None and body.slug != p["slug"] and not p.get("home"):
            if why := await slug_problem(s, body.slug, pid):
                raise HTTPException(status_code=409, detail=why)
            upd["slug"] = body.slug
            await db.web_redirects.update_one({"site_id": s["id"], "old": p["slug"]}, {"$set": {"page_id": pid, "at": _iso()}}, upsert=True)
            await db.web_redirects.delete_many({"site_id": s["id"], "old": body.slug})
        if body.seo is not None:
            upd["seo"] = clean(body.seo, "seo")
        if body.in_menu is not None:
            upd["in_menu"] = body.in_menu
        if body.stato is not None and not p.get("home"):
            upd["stato"] = body.stato
        if body.home and not p.get("home") and p["stato"] == "pubblicata":
            old = await db.web_pages.find_one({"site_id": s["id"], "home": True}, {"_id": 0})
            if old:
                await db.web_pages.update_one({"id": old["id"]}, {"$set": {"home": False, "slug": await free_slug(s, old["titolo"])}})
            await db.web_redirects.update_one({"site_id": s["id"], "old": p["slug"]}, {"$set": {"page_id": pid, "at": _iso()}}, upsert=True)
            upd.update(home=True, slug="")
        if body.blocchi is not None:
            last = await db.web_page_versions.find_one({"page_id": pid}, {"_id": 0, "at": 1}, sort=[("at", -1)])
            if p.get("blocchi") and (not last or last["at"] < (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()):
                await snapshot(p, "salvataggio automatico", user.get("email", ""))
            upd["blocchi"] = anchors([{**b, "id": b.get("id") or _id()} for b in clean(body.blocchi, "blocchi") if isinstance(b, dict) and b.get("tipo")])
        await db.web_pages.update_one({"id": pid}, {"$set": upd})
        return await page_get(pid, user)

    @r.get("/web/cms/sites/{sid}/sections")
    async def site_sections(sid: str, user: dict = Depends(editor)):
        await _site(user, sid); out = {}
        async for p in db.web_pages.find({"site_id": sid, "eliminata": {"$ne": True}}, {"_id": 0}):
            p = await fix_anchors(p)
            out[p["id"]] = [{"id": b["id"], "tipo": b["tipo"], "titolo": str((b.get("dati") or {}).get("titolo") or ""), "ancora": b["stile"]["ancora"]} for b in p["blocchi"] if not (b.get("stile") or {}).get("nascosto")]
        return out

    @r.post("/web/cms/pages/{pid}/publish")
    async def page_publish(pid: str, user: dict = Depends(editor)):
        p = await _page(user, pid)
        await snapshot(p, "pubblicazione", user.get("email", ""))
        await db.web_pages.update_one({"id": pid}, {"$set": {"stato": "pubblicata", "pub": {"titolo": p["titolo"], "blocchi": p.get("blocchi") or [], "seo": p.get("seo") or {}, "at": _iso()}}})
        return await page_get(pid, user)

    @r.delete("/web/cms/pages/{pid}")
    async def page_delete(pid: str, user: dict = Depends(editor)):
        p = await _page(user, pid)
        if p.get("home"):
            raise HTTPException(status_code=409, detail="La homepage non può essere eliminata: imposta prima un'altra pagina come homepage")
        await db.web_pages.update_one({"id": pid}, {"$set": {"eliminata": True, "eliminata_at": _iso(), "stato": "archiviata"}})  # eliminazione reversibile dall'assistenza
        return {"ok": True}

    @r.put("/web/cms/sites/{sid}/pages/order")
    async def pages_order(sid: str, body: OrderIn, user: dict = Depends(editor)):
        await _site(user, sid)
        for i, pid in enumerate(body.ids[:300]):
            await db.web_pages.update_one({"id": pid, "site_id": sid}, {"$set": {"ordine": i}})
        return await pages_of(sid)

    @r.get("/web/cms/pages/{pid}/versions")
    async def versions(pid: str, user: dict = Depends(editor)):
        await _page(user, pid)
        return await db.web_page_versions.find({"page_id": pid, "scaduta": {"$ne": True}}, {"_id": 0, "blocchi": 0}).sort("at", -1).to_list(30)

    @r.post("/web/cms/pages/{pid}/versions/{vid}/restore")
    async def restore(pid: str, vid: str, user: dict = Depends(editor)):
        p = await _page(user, pid)
        v = await db.web_page_versions.find_one({"id": vid, "page_id": pid, "scaduta": {"$ne": True}}, {"_id": 0})
        if not v:
            raise HTTPException(status_code=404, detail="Versione non trovata")
        await snapshot(p, "prima del ripristino", user.get("email", ""))
        await db.web_pages.update_one({"id": pid}, {"$set": {"blocchi": v["blocchi"], "updated_at": _iso()}})  # torna in bozza: diventa pubblica solo con «Pubblica»
        return await page_get(pid, user)

    # ---------------- blocchi salvati ----------------
    @r.get("/web/cms/blocks")
    async def saved(user: dict = Depends(editor)):
        return await db.web_saved_blocks.find({"org_id": user["org_id"], "rimosso": {"$ne": True}}, {"_id": 0}).sort("nome", 1).to_list(200)

    @r.post("/web/cms/blocks")
    async def save_block(body: SavedIn, user: dict = Depends(editor)):
        d = {"id": _id(), "org_id": user["org_id"], "nome": body.nome.strip(), "blocco": clean(body.blocco, "blocco"), "created_at": _iso()}
        await db.web_saved_blocks.insert_one({**d})
        return d

    @r.delete("/web/cms/blocks/{bid}")
    async def del_block(bid: str, user: dict = Depends(editor)):
        await db.web_saved_blocks.update_one({"id": bid, "org_id": user["org_id"]}, {"$set": {"rimosso": True}})
        return {"ok": True}

    # ---------------- libreria multimediale ----------------
    @r.get("/web/cms/media")
    async def media(cartella: Optional[str] = None, q: str = "", tipo: str = "", user: dict = Depends(media_editor)):
        await media_sync(user["org_id"])
        f = {"org_id": user["org_id"], "rimosso": {"$ne": True}}
        if cartella is not None:
            f["cartella"] = cartella
        if q:
            f["nome"] = {"$regex": re.escape(q), "$options": "i"}
        if tipo:
            f["tipo"] = tipo
        items = await db.web_media.find(f, {"_id": 0}).sort("created_at", -1).to_list(500)
        tot = await db.web_media.aggregate([{"$match": {"org_id": user["org_id"], "rimosso": {"$ne": True}}}, {"$group": {"_id": None, "n": {"$sum": 1}, "size": {"$sum": "$size"}}}]).to_list(1)
        return {"items": items, "cartelle": sorted(c for c in await db.web_media.distinct("cartella", {"org_id": user["org_id"], "rimosso": {"$ne": True}}) if c), "spazio": (tot[0] if tot else {"n": 0, "size": 0})}

    @r.post("/web/cms/media")
    async def media_upload(file: UploadFile = File(...), cartella: str = Form(""), conserva: str = Form(""), user: dict = Depends(media_editor)):
        data = await file.read(VIDEO_MAX + 1); name = file.filename or "file"; ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""; w = h = None
        if ext in ("mp4", "webm"):
            if len(data) > VIDEO_MAX:
                raise HTTPException(status_code=400, detail="Video troppo grande (massimo 60 MB): usa un collegamento YouTube o Vimeo")
            kind = "video"
        else:
            try:
                kind, ext = SU.classify_and_validate(name, file.content_type, len(data))
            except ValueError as e:
                raise HTTPException(status_code=400, detail="File troppo grande" if str(e).startswith("too_large") else "Tipo di file non supportato")
        if kind == "image" and conserva and ext in ("png", "jpg", "jpeg"):  # loghi e immagini usate anche nelle email: formato originale
            try:
                from PIL import Image
                w, h = Image.open(io.BytesIO(data)).size
            except Exception:
                raise HTTPException(status_code=400, detail="Immagine non valida")
        elif kind == "image" and ext not in ("svg", "gif"):
            try:  # compressione automatica e conversione WebP
                from PIL import Image, ImageOps
                im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))); im.thumbnail((2400, 2400)); w, h = im.size
                b = io.BytesIO(); im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB").save(b, "WEBP", quality=82); data, ext = b.getvalue(), "webp"
            except Exception:
                raise HTTPException(status_code=400, detail="Immagine non valida")
        elif kind == "image" and ext == "svg" and re.search(rb"<script|on\w+\s*=|javascript:", data, re.I):
            raise HTTPException(status_code=400, detail="Immagine SVG non ammessa: contiene codice eseguibile")
        fid = uuid.uuid4().hex; ctype = MIME.get(ext) or file.content_type or "application/octet-stream"
        res = await asyncio.to_thread(SU.save, f"uploads/{user['org_id']}/{fid}.{ext}", data, ctype); tok = SU.make_token()
        await db.files.insert_one({"id": fid, "org_id": user["org_id"], "storage_path": res["path"], "storage_backend": res.get("backend"), "original_filename": name, "content_type": ctype, "size": len(data),
                                   "is_deleted": False, "created_at": _iso(), "public_token": tok, "origine": "event_web"})
        m = {"id": _id(), "org_id": user["org_id"], "file_id": fid, "nome": name.rsplit(".", 1)[0][:160], "alt": "", "cartella": cartella.strip()[:120], "tipo": {"image": "immagine", "video": "video"}.get(kind, "documento"),
             "ext": ext, "size": len(data), "w": w, "h": h, "url": f"{pub_base}/api/files/public/{tok}", "created_at": _iso(), "by": user.get("email", "")}
        await db.web_media.insert_one({**m})
        return m

    @r.post("/web/cms/media/link")
    async def media_link(body: MediaLink, user: dict = Depends(media_editor)):
        if not re.match(r"https://(www\.)?(youtube\.com|youtu\.be|vimeo\.com|player\.vimeo\.com)/", body.url):
            raise HTTPException(status_code=422, detail="Inserisci un collegamento YouTube o Vimeo")
        m = {"id": _id(), "org_id": user["org_id"], "nome": body.nome, "alt": "", "cartella": body.cartella, "tipo": "video_link", "size": 0, "url": body.url, "created_at": _iso()}
        await db.web_media.insert_one({**m})
        return m

    @r.put("/web/cms/media/{mid}")
    async def media_put(mid: str, body: MediaUpd, user: dict = Depends(media_editor)):
        upd = {k: v.strip() for k, v in body.model_dump(exclude_none=True).items()}
        res = await db.web_media.find_one_and_update({"id": mid, "org_id": user["org_id"]}, {"$set": upd}, projection={"_id": 0}, return_document=True)
        if not res:
            raise HTTPException(status_code=404, detail="File non trovato")
        return res

    @r.delete("/web/cms/media/{mid}")
    async def media_del(mid: str, forza: bool = False, user: dict = Depends(media_editor)):
        m = await db.web_media.find_one({"id": mid, "org_id": user["org_id"]}, {"_id": 0})
        if not m:
            raise HTTPException(status_code=404, detail="File non trovato")
        rx = {"$regex": re.escape(m["url"])}
        usi = [p["titolo"] async for p in db.web_pages.find({"org_id": user["org_id"], "eliminata": {"$ne": True}, "$or": [{"blocchi.dati.immagine_url": rx}, {"blocchi.dati.immagini": rx}, {"blocchi.dati.video_url": rx},
                                                                    {"blocchi.dati.voci.immagine_url": rx}, {"blocchi.dati.voci.file_url": rx}, {"blocchi.dati.pdf_url": rx}]}, {"_id": 0, "titolo": 1})]
        if usi and not forza:
            raise HTTPException(status_code=409, detail=f"Il file è usato in: {', '.join(usi[:5])}. Rimuovilo da quelle pagine oppure conferma l'eliminazione.")
        await db.web_media.update_one({"id": mid}, {"$set": {"rimosso": True, "rimosso_at": _iso()}})  # il file resta in archivio: le pagine pubblicate non si rompono
        return {"ok": True}

    # ---------------- richieste dal sito ----------------
    @r.get("/web/cms/requests")
    async def requests_list(site_id: str = "", tipo: str = "", user: dict = Depends(editor)):
        f = {"org_id": user["org_id"], **({"site_id": site_id} if site_id else {}), **({"tipo": tipo} if tipo else {})}
        return await db.web_requests.find(f, {"_id": 0, "ip": 0}).sort("created_at", -1).to_list(500)

    @r.put("/web/cms/requests/{qid}")
    async def request_put(qid: str, body: ReqUpd, user: dict = Depends(editor)):
        res = await db.web_requests.find_one_and_update({"id": qid, "org_id": user["org_id"]}, {"$set": {**body.model_dump(exclude_none=True), "updated_at": _iso()}}, projection={"_id": 0, "ip": 0}, return_document=True)
        if not res:
            raise HTTPException(status_code=404, detail="Richiesta non trovata")
        return res

    async def automations(s: dict, q: dict) -> dict:
        """Sponsor/Expo → Aziende (senza duplicati) e, per gli sponsor, trattativa nella pipeline Sponsor & Partner."""
        cfg, d, out = s.get("impostazioni") or {}, q["dati"], {}
        if q["tipo"] not in ("sponsor", "expo") or not cfg.get(f"auto_{q['tipo']}"):
            return out
        nome, email = (d.get("azienda") or d.get("nome") or "").strip(), (d.get("email") or "").strip().lower()
        if not nome:
            return out
        c = await db.companies.find_one({"org_id": s["org_id"], "$or": [{"nome": {"$regex": f"^{re.escape(nome)}$", "$options": "i"}}, *([{"email": {"$regex": f"^{re.escape(email)}$", "$options": "i"}}] if email else [])]}, {"_id": 0, "id": 1})
        if not c:
            c = {"id": uuid.uuid4().hex, "org_id": s["org_id"], "nome": nome, "email": email, "telefono": d.get("telefono") or "", "note": f"Richiesta dal sito ({q['tipo']}): {d.get('messaggio') or ''}"[:1000], "origine": "event_web", "created_at": _iso(), "updated_at": _iso()}
            await db.companies.insert_one({**c}); out["azienda_creata"] = True
        out["azienda_id"] = c["id"]
        if q["tipo"] == "sponsor":
            x = await db.race_events.find_one({"id": s.get("race_id")}, {"_id": 0, "event_id": 1}) if s.get("race_id") else None
            if not await db.deals.find_one({"org_id": s["org_id"], "azienda_id": c["id"], "tipo": "sponsor", "evento_id": (x or {}).get("event_id"), "stato": {"$nin": ["confermato", "perso"]}}, {"_id": 1}):
                deal = {"id": uuid.uuid4().hex, "org_id": s["org_id"], "azienda_id": c["id"], "evento_id": (x or {}).get("event_id"), "tipo": "sponsor", "fase": "lead", "stato": "lead", "valore": 0, "origine": "event_web", "created_at": _iso(), "updated_at": _iso()}
                await db.deals.insert_one({**deal}); out["trattativa_id"] = deal["id"]
        return out

    @r.post("/public/cms/forms/{page_id}/{block_id}")
    async def form_submit(page_id: str, block_id: str, body: FormIn, request: Request):
        p = await db.web_pages.find_one({"id": page_id, "stato": "pubblicata", "eliminata": {"$ne": True}}, {"_id": 0, "pub": 1, "site_id": 1, "org_id": 1})
        b = next((b for b in ((p or {}).get("pub") or {}).get("blocchi") or [] if b.get("id") == block_id and str(b.get("tipo", "")).startswith("form_")), None)
        if not b:
            raise HTTPException(status_code=404, detail="Modulo non trovato")
        if body.sito or body.t < 2500:  # antispam: campo trappola e tempo minimo di compilazione
            return {"ok": True}
        ip = hashlib.sha256((request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip().encode()).hexdigest()[:20]
        if await db.web_requests.count_documents({"ip": ip, "created_at": {"$gt": (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()}}) >= 5:
            raise HTTPException(status_code=429, detail="Troppe richieste: riprova tra qualche minuto")
        cfg = b.get("dati") or {}; campi = cfg.get("campi") or DEFAULT_FIELDS; dati = {}
        for c in campi:
            v = str(body.dati.get(c["k"]) or "").strip()[:3000]
            if c.get("obbligatorio") and not v:
                raise HTTPException(status_code=422, detail=f"Compila il campo «{c['label']}»")
            if c.get("tipo") == "email" and v and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
                raise HTTPException(status_code=422, detail="Indirizzo email non valido")
            if v:
                dati[c["k"]] = v
        if not body.consenso:
            raise HTTPException(status_code=422, detail="Per inviare la richiesta è necessario il consenso al trattamento dei dati")
        s = await db.web_sites.find_one({"id": p["site_id"]}, {"_id": 0})
        tipo = cfg.get("tipo") if cfg.get("tipo") in FORM_TYPES else {"form_sponsor": "sponsor", "form_expo": "expo"}.get(b["tipo"], "informazioni")
        q = {"id": _id(), "org_id": p["org_id"], "site_id": p["site_id"], "race_id": s.get("race_id"), "sito": s.get("nome"), "page_id": page_id, "tipo": tipo, "dati": dati, "consenso_at": _iso(), "stato": "nuova", "created_at": _iso(), "ip": ip}
        q["crm"] = await automations(s, q)
        await db.web_requests.insert_one({**q})
        to = (cfg.get("destinatari_email") or "").strip()
        if to and send_email and not await is_demo(p["org_id"]):  # la Demo protetta non invia mai email reali
            try:
                await send_email(to=to, subject=f"Nuova richiesta dal sito – {s.get('nome')}", html="<h3>Nuova richiesta dal sito</h3>" + "".join(f"<p><b>{re.sub(r'[<>&]', '', k)}</b>: {re.sub(r'[<>&]', '', v)}</p>" for k, v in dati.items()))
            except Exception:
                pass
        return {"ok": True, "messaggio": cfg.get("conferma") or "Grazie! Abbiamo ricevuto la tua richiesta."}

    SOCIAL = ("facebook", "instagram", "linkedin", "youtube", "tiktok", "x", "strava", "whatsapp")

    async def footer_social(s: dict, cfg: dict, preview: bool) -> list:
        """Social mostrati nel footer: quelli del sito oppure, per un evento che lo sceglie, quelli del sito dell'organizzatore."""
        f = (cfg or {}).get("footer") or {}
        if s.get("race_id") and f.get("social_org"):
            o = await db.web_sites.find_one({"org_id": s["org_id"], "race_id": None}, {"_id": 0, "bozza.footer": 1, "pubblicato.footer": 1}) or {}
            f = ((o.get("bozza") if preview else (o.get("pubblicato") or o.get("bozza"))) or {}).get("footer") or {}
        out, seen = [], set()
        for x in f.get("social") or []:
            if isinstance(x, dict) and x.get("rete") in SOCIAL and x["rete"] not in seen and x.get("attivo", True) and re.match(r"^https://[^\s\"'<>]+$", x.get("url") or ""):
                seen.add(x["rete"]); out.append({"rete": x["rete"], "url": x["url"], "attivo": True})
        return out

    # ---------------- sito pubblico ----------------
    def href(base: str, p: dict) -> str:
        return base if p.get("home") else f"{base}/{p['slug']}"

    async def render(s: dict, legacy: dict, base: str, slug: str, preview: bool, art: Optional[str] = None) -> dict:
        cfg = s["bozza"] if preview else s["pubblicato"]
        pages = [p for p in await db.web_pages.find({"site_id": s["id"], "eliminata": {"$ne": True}}, {"_id": 0}).sort("ordine", 1).to_list(300) if preview or (p["stato"] == "pubblicata" and p.get("pub"))]
        pages = [await fix_anchors(x) for x in pages]
        p = next((p for p in pages if (p.get("home") and not slug) or (slug and p["slug"] == slug)), None)
        all_news = await news["web_list"](s["org_id"], s.get("race_id"))
        if not p and slug == "news":  # pagina News automatica, se il sito non ne ha una propria
            vb = [{"id": "news-auto", "tipo": "news", "dati": {"titolo": "News", "fonte": "sito"}, "stile": {"ancora": "news"}}]
            p = {"id": "news-auto", "titolo": "News", "slug": "news", "home": False, "blocchi": vb, "pub": {"titolo": "News", "blocchi": vb}, "seo": {}}
        articolo = next((n for n in all_news if n["slug"] == art), None) if art else None
        if art and (not articolo or slug != "news"):
            raise HTTPException(status_code=404, detail="Notizia non trovata")
        if not p:
            h = await db.web_redirects.find_one({"site_id": s["id"], "old": slug}, {"_id": 0}) if slug else None
            tgt = next((x for x in pages if h and x["id"] == h["page_id"]), None)
            if tgt:
                return {"redirect": href(base, tgt)}
            raise HTTPException(status_code=404, detail="Pagina non trovata")
        by_id = {x["id"]: x for x in pages}; links = (legacy.get("race") or {}).get("links") or {}
        ext = (s.get("impostazioni") or {}).get("iscrizioni_url") or (legacy.get("grafica") or {}).get("iscrizioni_url")
        enroll = ext or links.get("path_iscrizioni")

        def item(m: dict) -> Optional[dict]:
            if not m.get("visibile", True):
                return None
            t = m.get("tipo"); pg = by_id.get(m.get("page_id"))
            anc = None
            if t == "sezione":
                tp = pg or next((x for x in pages if x.get("home")), None); bl = ((tp or {}).get("blocchi") if preview else ((tp or {}).get("pub") or {}).get("blocchi")) or []
                anc = anchor_of(bl, m.get("block_id"), m.get("ancora"))
                u = (href(base, tp) if tp else base) + (f"#{anc}" if anc else ""); pg = tp
            else:
                u = href(base, pg) if t == "pagina" and pg else enroll if t == "iscrizioni" else m.get("url") if t == "esterno" else None
            kids = [k for k in (item(c) for c in m.get("figli") or []) if k]
            if not u and not kids:
                return None
            return {"etichetta": m.get("etichetta") or (pg or {}).get("titolo") or "", "url": u, "nuova_scheda": bool(m.get("nuova_scheda")) or (t == "iscrizioni" and bool(ext)), "evidenza": bool(m.get("evidenza")), "figli": kids, "attiva": bool(pg and pg["id"] == p["id"]), "ancora": anc if pg and pg["id"] == p["id"] else None}
        src = p if preview else {**p, **p["pub"]}; seo = src.get("seo") or {}; canon = (legacy.get("canonical") or "").rstrip("/") + (f"/{p['slug']}" if not p.get("home") else "")
        crumbs = [{"nome": (legacy.get("org") or {}).get("nome_pubblico"), "url": f"/{(legacy.get('org') or {}).get('slug')}"}, *([{"nome": s["nome"], "url": base}] if s.get("race_id") else []), *([{"nome": src["titolo"], "url": href(base, p)}] if not p.get("home") else [])]
        return {"cms": {"site_id": s["id"], "scope": "evento" if s.get("race_id") else "org", "nome": s["nome"], "base": base, "template": cfg.get("template") or "sport_modern", "tema": cfg.get("tema") or {}, "footer": {**(cfg.get("footer") or {}), "social": await footer_social(s, cfg, preview)},
                        "menu": [k for k in (item(m) for m in cfg.get("menu") or []) if k], "iscrizioni_url": enroll, "iscrizioni_esterne": bool(ext), "news": all_news, "articolo": articolo, "news_url": f"{base}/news",
                        "pagina": {"id": p["id"], "titolo": src["titolo"], "home": bool(p.get("home")), "slug": p["slug"], "blocchi": [b for b in src.get("blocchi") or [] if not (b.get("stile") or {}).get("nascosto")]},
                        "seo": {"titolo": ((articolo.get("seo") or {}).get("titolo") or f"{articolo['titolo']} – {s['nome']}") if articolo else seo.get("titolo") or (s["nome"] if p.get("home") else f"{src['titolo']} – {s['nome']}"),
                                "descrizione": ((articolo.get("seo") or {}).get("descrizione") or articolo.get("sottotitolo") or re.sub(r"[*#\[\]]", "", site_news.plain(articolo.get("contenuto")))[:160]) if articolo else seo.get("descrizione") or (legacy.get("seo") or {}).get("descrizione") or "",
                                "immagine_url": (articolo or {}).get("cover_url") or seo.get("immagine_url") or (legacy.get("seo") or {}).get("immagine_url") or "",
                                "canonical": canon + (f"/{art}" if articolo else ""), "noindex": bool(legacy.get("noindex") or seo.get("noindex") or preview), "breadcrumb": crumbs, "lingua": (s.get("impostazioni") or {}).get("lingua") or "it"},
                        "tracciamento": {k: (s.get("impostazioni") or {}).get(k) for k in ("ga_id", "gtm_id")}}, "dati": legacy}

    async def resolve(org_slug: str, a: Optional[str], b: Optional[str], anteprima: Optional[str], c: Optional[str] = None) -> dict:
        if a and a != "iscrizioni":
            try:
                leg = await public_event(org_slug, a, anteprima)
            except HTTPException as e:
                if e.status_code != 404 or (b and a != "news") or c:
                    raise
                leg = None
            if leg is not None:
                if leg.get("redirect"):
                    return {"redirect": leg["redirect"] + (f"/{b}" if b else "")}
                s = await db.web_sites.find_one({"race_id": leg.get("race_id"), "org_id": {"$exists": True}}, {"_id": 0}) if leg.get("race_id") else None
                pv = bool(leg.get("anteprima"))
                if s and (pv or (s.get("attivo") and s.get("pubblicato"))):
                    return await render(s, leg, f"/{leg['org']['slug']}/{leg['slug']}", b or "", pv, c)
                if c:
                    raise HTTPException(status_code=404, detail="Pagina non trovata")
                return {"cms": None}
        leg = await public_org(org_slug, anteprima)
        if leg.get("redirect"):
            return {"redirect": leg["redirect"] + (f"/{a}" if a else "") + (f"/{b}" if b else "")}
        o = await db.organizations.find_one({"sito.slug": leg["org"]["slug"]}, {"_id": 0, "id": 1})
        s = await db.web_sites.find_one({"org_id": o["id"], "race_id": None}, {"_id": 0}) if o else None
        pv = bool(leg.get("anteprima"))
        if s and (pv or (s.get("attivo") and s.get("pubblicato") and leg.get("home_attiva"))):
            return await render(s, leg, f"/{leg['org']['slug']}", a or "", pv, b)
        if a:
            raise HTTPException(status_code=404, detail="Pagina non trovata")
        return {"cms": None}

    @r.get("/public/cms/{org_slug}")
    async def pub1(org_slug: str, anteprima: Optional[str] = None):
        return await resolve(org_slug, None, None, anteprima)

    @r.get("/public/cms/{org_slug}/{a}")
    async def pub2(org_slug: str, a: str, anteprima: Optional[str] = None):
        return await resolve(org_slug, a, None, anteprima)

    @r.get("/public/cms/{org_slug}/{a}/{b}")
    async def pub3(org_slug: str, a: str, b: str, anteprima: Optional[str] = None):
        return await resolve(org_slug, a, b, anteprima)

    @r.get("/public/cms/{org_slug}/{a}/{b}/{c}")
    async def pub4(org_slug: str, a: str, b: str, c: str, anteprima: Optional[str] = None):
        return await resolve(org_slug, a, b, anteprima, c)

    @r.get("/public/cms-sitemap.xml")
    async def sitemap():
        urls = []
        async for s in db.web_sites.find({"attivo": True, "pubblicato": {"$ne": None}}, {"_id": 0, "id": 1, "org_id": 1, "race_id": 1}):
            o = await db.organizations.find_one({"id": s["org_id"]}, {"_id": 0, "sito.slug": 1, "is_demo_official": 1, "demo_protetta": 1}) or {}
            if not (o.get("sito") or {}).get("slug") or o.get("is_demo_official") or o.get("demo_protetta"):
                continue
            x = await db.race_events.find_one({"id": s["race_id"], "archiviato": {"$ne": True}, "sito.sospeso_admin": {"$ne": True}, "$or": [{"sito.stato": "pubblicato"}, {"stato": "pubblicato"}]}, {"_id": 0, "slug": 1, "site_slug": 1}) if s.get("race_id") else None
            if s.get("race_id") and not x:
                continue
            base = f"{ctx['app_url']}/{o['sito']['slug']}" + (f"/{x.get('site_slug') or x['slug']}" if x else "")
            async for p in db.web_pages.find({"site_id": s["id"], "stato": "pubblicata", "eliminata": {"$ne": True}, "seo.noindex": {"$ne": True}}, {"_id": 0, "slug": 1, "home": 1, "updated_at": 1}):
                urls.append(f"<url><loc>{href(base, p)}</loc><lastmod>{(p.get('updated_at') or '')[:10]}</lastmod></url>")
            for n in await news["web_list"](s["org_id"], s.get("race_id")):
                if n.get("race_id") == s.get("race_id"):  # ogni notizia una sola volta, nel sito a cui appartiene
                    urls.append(f"<url><loc>{base}/news/{n['slug']}</loc><lastmod>{n['data'][:10]}</lastmod></url>")
        return Response(content='<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(urls) + "</urlset>", media_type="application/xml")

    return {"router": r, "ensure_indexes": ensure_indexes, "ensure_site": ensure_site, "new_page": new_page}


DEFAULT_FIELDS = [{"k": "nome", "label": "Nome e cognome", "tipo": "testo", "obbligatorio": True}, {"k": "email", "label": "Email", "tipo": "email", "obbligatorio": True}, {"k": "telefono", "label": "Telefono", "tipo": "testo"},
                  {"k": "azienda", "label": "Azienda / organizzazione", "tipo": "testo"}, {"k": "messaggio", "label": "Messaggio", "tipo": "area"}]
