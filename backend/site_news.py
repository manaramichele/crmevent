"""News condivise tra Event Web ed Event Race: un'unica anagrafica per organizzazione, con destinazioni di pubblicazione. Nessun invio di email."""
import re
import uuid
from datetime import datetime, timezone
from typing import List, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

ROME = ZoneInfo("Europe/Rome")
WEB_DOVE = ("home_org", "home_evento", "pagina_news", "blocchi")
RACE_DOVE = ("evento", "iscrizioni", "area")
PUB = {"_id": 0, "org_id": 0, "origine": 0, "created_at": 0, "updated_at": 0, "by": 0}


def _iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _now() -> str:
    return datetime.now(ROME).strftime("%Y-%m-%dT%H:%M")


def plain(s) -> str:
    """Testo senza formattazione (anteprime, descrizioni, assistente)."""
    import html
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(s or "")))).strip()


def slugify(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:80] or "news"


class Seo(BaseModel):
    titolo: str = Field(default="", max_length=70)
    descrizione: str = Field(default="", max_length=170)


class NewsIn(BaseModel):
    titolo: str = Field(min_length=1, max_length=200)
    sottotitolo: str = Field(default="", max_length=300)
    cover_url: str = Field(default="", max_length=600)
    contenuto: str = Field(default="", max_length=30000)
    immagini: List[str] = Field(default_factory=list, max_length=20)
    data: str = Field(default="", max_length=16)
    stato: str = Field(default="bozza", pattern="^(bozza|programmata|pubblicata|archiviata)$")
    race_id: Optional[str] = None
    categoria: str = Field(default="", max_length=60)
    evidenza: bool = False
    seo: Seo = Seo()
    web: bool = True
    race: bool = False
    web_dove: List[str] = Field(default_factory=lambda: list(WEB_DOVE))
    race_dove: List[str] = Field(default_factory=lambda: list(RACE_DOVE))


def stato_di(n: dict, now: Optional[str] = None) -> str:
    """Stato effettivo: una news pubblicata con data futura è programmata; una programmata la cui data è passata è pubblicata."""
    st = n.get("stato") or "bozza"
    if st in ("pubblicata", "programmata"):
        return "programmata" if (n.get("data") or "") > (now or _now()) else "pubblicata"
    return st


def build(db, ctx: dict):
    r = APIRouter()
    editor, audit = ctx["any_editor"], ctx["audit"]
    synced: set = set()

    async def ensure_indexes():
        await db.site_news.create_index([("org_id", 1), ("slug", 1)], unique=True)
        await db.site_news.create_index([("org_id", 1), ("data", -1)])

    async def _slug(org_id: str, titolo: str, skip: Optional[str] = None) -> str:
        base = slugify(titolo); s = base; i = 2
        while await db.site_news.find_one({"org_id": org_id, "slug": s, "id": {"$ne": skip}}, {"_id": 1}):
            s = f"{base}-{i}"; i += 1
        return s

    async def sync(org_id: str) -> None:
        """Recupera una sola volta le news già inserite nel sito dell'organizzazione e nei siti degli eventi. Gli originali non vengono toccati."""
        if org_id in synced:
            return
        if not await db.site_news_sync.find_one({"org_id": org_id, "v": 2}, {"_id": 1}):
            o = await db.organizations.find_one({"id": org_id}, {"_id": 0, "sito.news": 1}) or {}
            src = [(n, None) for n in (o.get("sito") or {}).get("news") or []]
            async for s in db.web_sites.find({"org_id": org_id}, {"_id": 0, "race_id": 1, "news": 1}):
                src += [(n, s.get("race_id")) for n in s.get("news") or []]
            sites = {s["id"]: s.get("race_id") async for s in db.web_sites.find({"org_id": org_id}, {"_id": 0, "id": 1, "race_id": 1})}
            async for p in db.web_pages.find({"org_id": org_id, "eliminata": {"$ne": True}}, {"_id": 0, "id": 1, "site_id": 1, "blocchi": 1, "pub": 1}):  # blocchi News compilati a mano: diventano news condivise
                upd = {}
                for path, bl in (("blocchi", p.get("blocchi") or []), ("pub.blocchi", (p.get("pub") or {}).get("blocchi") or [])):
                    for i, b in enumerate(bl):
                        d = b.get("dati") or {}
                        if b.get("tipo") == "news" and d.get("fonte") == "manuale" and d.get("voci"):
                            src += [(n, sites.get(p["site_id"])) for n in d["voci"]]; upd[f"{path}.{i}.dati.fonte"] = "sito"
                if upd:
                    await db.web_pages.update_one({"id": p["id"]}, {"$set": upd})
            seen: dict = {(n["titolo"].strip().lower(), n["data"][:10]): n["id"] async for n in db.site_news.find({"org_id": org_id, "origine": "sito_precedente"}, {"_id": 0, "id": 1, "titolo": 1, "data": 1})}
            for n, rid in src:
                tit = str(n.get("titolo") or "").strip()
                if not tit:
                    continue
                day = str(n.get("data") or "")[:10] or _now()[:10]; key = (tit.lower(), day); cover = n.get("immagine_url") or ""
                if key in seen:  # stessa notizia inserita in più siti: una sola scheda, con entrambe le destinazioni
                    upd = {"$addToSet": {"web_dove": "home_evento" if rid else "home_org"}, "$set": {"updated_at": _iso()}}
                    if rid and (n.get("immagine_url") or n.get("id")):  # inserita nel sito di un evento
                        upd["$set"]["race_id"] = rid
                    if cover:
                        upd["$set"]["cover_url"] = cover
                    await db.site_news.update_one({"id": seen[key], "org_id": org_id}, upd)
                    continue
                doc = {"id": uuid.uuid4().hex[:12], "org_id": org_id, "slug": await _slug(org_id, tit), "titolo": tit[:200], "sottotitolo": "", "cover_url": cover, "contenuto": str(n.get("testo") or ""), "immagini": [],
                       "data": f"{day}T09:00", "stato": "pubblicata" if n.get("pubblicata", True) else "bozza", "race_id": rid, "categoria": "", "evidenza": False, "seo": {"titolo": "", "descrizione": ""},
                       "web": True, "race": False, "web_dove": ["home_evento" if rid else "home_org", "pagina_news", "blocchi"], "race_dove": list(RACE_DOVE), "origine": "sito_precedente", "created_at": _iso(), "updated_at": _iso()}
                await db.site_news.insert_one({**doc}); seen[key] = doc["id"]
            await db.site_news_sync.update_one({"org_id": org_id}, {"$set": {"org_id": org_id, "at": _iso(), "recuperate": len(seen), "v": 2}}, upsert=True)
        synced.add(org_id)

    async def _visible(org_id: str, extra: dict, limit: int = 500) -> list:
        await sync(org_id)
        f = {"org_id": org_id, "eliminata": {"$ne": True}, "stato": {"$in": ["pubblicata", "programmata"]}, "data": {"$lte": _now()}, **extra}
        rows = await db.site_news.find(f, PUB).sort("data", -1).to_list(limit)
        return sorted(rows, key=lambda n: not n.get("evidenza"))

    async def web_list(org_id: str, race_id: Optional[str]) -> list:
        """News per un sito Event Web: sito dell'evento → news di quell'evento; sito dell'organizzazione → news generali e news degli eventi mostrate nella homepage dell'organizzazione."""
        scope = {"race_id": {"$in": [race_id, None]}} if race_id else {"$or": [{"race_id": None}, {"web_dove": "home_org"}]}  # sito evento: news dell'evento e news generali dell'organizzazione
        return [{**n, "immagine_url": n.get("cover_url") or "", "testo": n.get("sottotitolo") or plain(n.get("contenuto")), "data": n["data"][:10], "ora": n["data"][11:]} for n in await _visible(org_id, {"web": True, **scope})]

    async def race_list(org_id: str, race_id: str, dove: str) -> list:
        return await _visible(org_id, {"race": True, "race_dove": dove, "$or": [{"race_id": race_id}, {"race_id": None}]}, 30)

    async def _races(org_id: str) -> list:
        out = []
        async for x in db.race_events.find({"org_id": org_id, "archiviato": {"$ne": True}}, {"_id": 0, "id": 1, "event_id": 1, "slug": 1}):
            ev = await db.events.find_one({"org_id": org_id, "id": x.get("event_id")}, {"_id": 0, "nome": 1, "name": 1}) or {}
            out.append({"id": x["id"], "nome": ev.get("nome") or ev.get("name") or x.get("slug") or "Evento"})
        return sorted(out, key=lambda e: e["nome"])

    async def _doc(body: NewsIn, org_id: str) -> dict:
        d = body.model_dump()
        if d["race_id"] and not await db.race_events.find_one({"org_id": org_id, "id": d["race_id"]}, {"_id": 1}):
            raise HTTPException(status_code=422, detail="Evento non trovato")
        d["race_id"] = d["race_id"] or None
        d["web_dove"] = [k for k in WEB_DOVE if k in d["web_dove"]]; d["race_dove"] = [k for k in RACE_DOVE if k in d["race_dove"]]
        if not re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$", d["data"] or ""):
            d["data"] = _now()
        for k in ("cover_url", *range(len(d["immagini"]))):
            u = d["cover_url"] if k == "cover_url" else d["immagini"][k]
            if u and not re.match(r"^(https://|/api/files/)", u):
                raise HTTPException(status_code=422, detail="Indirizzo dell'immagine non valido")
        if d["stato"] in ("pubblicata", "programmata"):
            d["stato"] = stato_di(d)
        return d

    @r.get("/site-news")
    async def list_news(race_id: str = "", stato: str = "", destinazione: str = "", user: dict = Depends(editor)):
        await sync(user["org_id"])
        f: dict = {"org_id": user["org_id"], "eliminata": {"$ne": True}}
        if race_id:
            f["race_id"] = None if race_id == "org" else race_id
        if destinazione in ("web", "race"):
            f[destinazione] = True
        rows = [{**n, "stato": stato_di(n)} for n in await db.site_news.find(f, {"_id": 0, "org_id": 0}).sort("data", -1).to_list(1000)]
        return {"news": [n for n in rows if not stato or n["stato"] == stato], "eventi": await _races(user["org_id"])}

    @r.post("/site-news")
    async def create_news(body: NewsIn, user: dict = Depends(editor)):
        d = await _doc(body, user["org_id"])
        doc = {"id": uuid.uuid4().hex[:12], "org_id": user["org_id"], "slug": await _slug(user["org_id"], d["titolo"]), **d, "created_at": _iso(), "updated_at": _iso(), "by": user.get("email", "")}
        await db.site_news.insert_one({**doc})
        await audit(user, "site_news_created", org_id=user["org_id"], detail=d["titolo"])
        return {k: v for k, v in doc.items() if k != "org_id"}

    @r.put("/site-news/{nid}")
    async def update_news(nid: str, body: NewsIn, user: dict = Depends(editor)):
        d = await _doc(body, user["org_id"])
        res = await db.site_news.find_one_and_update({"id": nid, "org_id": user["org_id"], "eliminata": {"$ne": True}}, {"$set": {**d, "updated_at": _iso()}}, projection={"_id": 0, "org_id": 0}, return_document=True)
        if not res:
            raise HTTPException(status_code=404, detail="News non trovata")
        return {**res, "stato": stato_di(res)}

    @r.delete("/site-news/{nid}")
    async def delete_news(nid: str, user: dict = Depends(editor)):
        res = await db.site_news.update_one({"id": nid, "org_id": user["org_id"], "eliminata": {"$ne": True}}, {"$set": {"eliminata": True, "eliminata_at": _iso(), "slug": f"eliminata-{nid}"}})
        if not res.matched_count:
            raise HTTPException(status_code=404, detail="News non trovata")
        await audit(user, "site_news_deleted", org_id=user["org_id"], detail=nid)
        return {"ok": True}

    @r.get("/public/race-news/{key}")
    async def public_race_news(key: str, dove: str = "iscrizioni"):
        if dove not in RACE_DOVE:
            raise HTTPException(status_code=422, detail="Destinazione non valida")
        x = await db.race_events.find_one({"$or": [{"id": key}, {"slug": key}], "stato": {"$in": ["pubblicato", "chiuso"]}}, {"_id": 0, "id": 1, "org_id": 1})
        return {"news": await race_list(x["org_id"], x["id"], dove) if x else []}

    return {"router": r, "ensure_indexes": ensure_indexes, "web_list": web_list, "race_list": race_list, "sync": sync}
