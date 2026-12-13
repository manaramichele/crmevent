"""Event Race — indirizzi pubblici (funzione unica) e tracciati GPX dei percorsi, condivisi con Event Map (stessa raccolta, nessun duplicato)."""
import hashlib
import re
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

import eventmap_render as ER
import storage_utils as SU

MAX_GPX = 15 * 1024 * 1024


def seg(x: dict) -> str:
    return x.get("site_slug") or x["slug"]


def links(base: str, o: Optional[dict], x: dict) -> dict:
    """Unico punto in cui nascono gli indirizzi pubblici: /{organizzazione}/{evento}[/iscrizioni]."""
    s = ((o or {}).get("sito") or {}).get("slug")
    if not s:  # organizzazione senza indirizzo: resta il vecchio collegamento, che reindirizza appena l'indirizzo viene scelto
        p = f"/iscrizioni/{x['slug']}"
        return {"org": None, "evento": None, "iscrizioni": base + p, "path_org": None, "path_evento": None, "path_iscrizioni": p}
    pe = f"/{s}/{seg(x)}"
    return {"org": f"{base}/{s}", "evento": base + pe, "iscrizioni": f"{base}{pe}/iscrizioni", "path_org": f"/{s}", "path_evento": pe, "path_iscrizioni": pe + "/iscrizioni"}


def order_link(lk: dict, token: str) -> str:
    return f"{lk['iscrizioni']}/ordine/{token}" if lk["path_evento"] else f"{lk['iscrizioni'].rsplit('/', 1)[0]}/ordine/{token}"


class TrackIn(BaseModel):
    track_id: str


def build(db, ctx: dict):
    r = APIRouter()
    editor, get_race, audit, full = ctx["editor"], ctx["race"], ctx["audit"], ctx["full"]

    def info(t: dict) -> dict:
        return {"id": t["id"], "nome_file": t.get("name") or "percorso.gpx", "distanza_km": round((t.get("distance_m") or 0) / 1000, 2), "ha_altimetria": bool(t.get("has_elevation")),
                "dislivello_pos": t.get("ele_gain"), "dislivello_neg": t.get("ele_loss"), "alt_min": t.get("ele_min"), "alt_max": t.get("ele_max"), "origine": t.get("origine") or "event_map"}

    async def infos(ids: list) -> dict:
        ids = [i for i in ids if i]
        return {t["id"]: info(t) async for t in db.eventmap_tracks.find({"id": {"$in": ids}}, {"_id": 0, "preview": 0, "storage": 0})} if ids else {}

    def _pid(x: dict, pid: str) -> dict:
        p = next((p for p in x.get("percorsi") or [] if p["id"] == pid), None)
        if not p:
            raise HTTPException(status_code=404, detail="Percorso non trovato")
        return p

    async def _link(x: dict, pid: str, tid: Optional[str]):
        await db.race_events.update_one({"id": x["id"], "percorsi.id": pid}, {"$set": {"percorsi.$.track_id": tid, "updated_at": datetime.now(timezone.utc).isoformat()}})

    @r.get("/race/events/{rid}/tracks")
    async def tracks(rid: str, user: dict = Depends(editor)):
        """Tracciati già presenti per questo evento (caricati qui o in Event Map): collegabili senza ricaricare il file."""
        x = await get_race(user, rid)
        return [info(t) async for t in db.eventmap_tracks.find({"org_id": x["org_id"], "event_id": x["event_id"]}, {"_id": 0, "preview": 0, "storage": 0}).sort("created_at", -1)]

    @r.post("/race/events/{rid}/percorsi/{pid}/gpx")
    async def upload(rid: str, pid: str, file: UploadFile = File(...), user: dict = Depends(editor)):
        x = await get_race(user, rid)
        _pid(x, pid)
        if not (file.filename or "").lower().endswith(".gpx"):
            raise HTTPException(status_code=400, detail="Carica un file con estensione .gpx")
        data = await file.read(MAX_GPX + 1)
        if len(data) > MAX_GPX:
            raise HTTPException(status_code=400, detail="File GPX troppo grande (max 15 MB)")
        if re.search(rb"<!(DOCTYPE|ENTITY)", data[:4096], re.I):
            raise HTTPException(status_code=400, detail="GPX non valido: il file contiene dichiarazioni non ammesse")
        try:
            sm = ER.summary(data)
            pts, _, eles = ER.parse_gpx(data)
            prof = ER.profile(eles, ER.cumdist(pts), 200)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"GPX non valido: {e}" if isinstance(e, ValueError) else "GPX non valido: il file non è leggibile")
        sha = hashlib.sha256(data).hexdigest()
        old = await db.eventmap_tracks.find_one({"org_id": x["org_id"], "event_id": x["event_id"], "sha256": sha}, {"_id": 0, "id": 1})
        if old:  # stesso file già presente (anche da Event Map): si collega quello, senza duplicarlo
            tid = old["id"]
        else:
            tid = uuid.uuid4().hex
            st = SU.save(f"eventmap/{x['org_id']}/{x['event_id']}/{tid}.gpx", data, "application/gpx+xml")
            await db.eventmap_tracks.insert_one({"id": tid, "org_id": x["org_id"], "event_id": x["event_id"], "name": (file.filename or "percorso.gpx")[:120], "storage": st, "sha256": sha, **sm,
                                                 "origine": "event_race", "created_by": user.get("email"), "created_at": datetime.now(timezone.utc).isoformat()})
        if prof:
            await db.eventmap_tracks.update_one({"id": tid}, {"$set": {"ele_loss": round(sum(max(0, a - b) for a, b in zip(prof, prof[1:])))}})
        await _link(x, pid, tid)
        await audit(user, "race_gpx_upload", org_id=x["org_id"], detail=f"{x['slug']} · {file.filename}")
        return await full(await get_race(user, rid))

    @r.put("/race/events/{rid}/percorsi/{pid}/track")
    async def link(rid: str, pid: str, body: TrackIn, user: dict = Depends(editor)):
        x = await get_race(user, rid)
        _pid(x, pid)
        if not await db.eventmap_tracks.find_one({"org_id": x["org_id"], "event_id": x["event_id"], "id": body.track_id}, {"_id": 1}):
            raise HTTPException(status_code=404, detail="Tracciato non trovato per questo evento")
        await _link(x, pid, body.track_id)
        return await full(await get_race(user, rid))

    @r.delete("/race/events/{rid}/percorsi/{pid}/gpx")
    async def unlink(rid: str, pid: str, user: dict = Depends(editor)):
        """Scollega il tracciato dal percorso. Il file resta nell'archivio dell'evento (lo usa anche Event Map)."""
        x = await get_race(user, rid)
        _pid(x, pid)
        await _link(x, pid, None)
        return await full(await get_race(user, rid))

    async def _track(tid: str) -> dict:
        t = await db.eventmap_tracks.find_one({"id": tid}, {"_id": 0})
        if not t or not await db.race_events.find_one({"org_id": t["org_id"], "event_id": t["event_id"], "percorsi.track_id": tid}, {"_id": 1}):
            raise HTTPException(status_code=404, detail="Tracciato non trovato")
        return t

    @r.get("/public/race/track/{tid}")
    async def public_track(tid: str):
        t = await _track(tid)
        if "race_profile" not in t:  # profilo altimetrico calcolato una sola volta dal file salvato
            prof = None
            try:
                pts, _, eles = ER.parse_gpx(SU.read(t["storage"]["path"], t["storage"].get("backend"))[0])
                p = ER.profile(eles, ER.cumdist(pts), 200)
                prof = [round(v, 1) for v in p] if p else None
            except Exception:
                pass
            t["race_profile"] = prof
            await db.eventmap_tracks.update_one({"id": tid}, {"$set": {"race_profile": prof, **({"ele_loss": round(sum(max(0, a - b) for a, b in zip(prof, prof[1:])))} if prof else {})}})
        return {**info(t), "punti": [[p[1], p[0]] for p in t.get("preview") or []], "profilo": t.get("race_profile")}

    @r.get("/public/race/track/{tid}/gpx")
    async def public_gpx(tid: str):
        t = await _track(tid)
        name = re.sub(r"[^\w.-]+", "-", t.get("name") or "percorso.gpx")
        return Response(SU.read(t["storage"]["path"], t["storage"].get("backend"))[0], media_type="application/gpx+xml",
                        headers={"Content-Disposition": f'attachment; filename="{name if name.lower().endswith(".gpx") else name + ".gpx"}"'})

    return {"router": r, "infos": infos}
