"""Ospitalità: camere e occupanti. Fonte unica = collezione `lodgings` (un pernottamento per persona, con le PROPRIE date).
Camera = stessa struttura + stesso numero camera (oppure stesso `camera_ref` se il numero non è indicato)."""
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

TIPO_LABEL = {"singola": "Singola", "doppia": "Doppia", "tripla": "Tripla", "multipla": "Multipla"}
CAPACITY = {"singola": 1, "doppia": 2, "tripla": 3}
ROOM_FIELDS = ("struttura_id", "struttura_nome", "tipo_struttura", "indirizzo", "tipo_camera", "numero_camera", "posti_letto", "referente", "telefono")
SERVIZIO_UP = {None: "solo_ospitalita", "": "solo_ospitalita", "da_definire": "solo_ospitalita", "nessun_servizio": "solo_ospitalita", "solo_pasti": "ospitalita_pasti"}


def _now():
    return datetime.now(timezone.utc).isoformat()


def _d(s) -> Optional[date]:
    try:
        return date.fromisoformat(str(s)[:10]) if s else None
    except ValueError:
        return None


def nights(ci, co) -> Optional[int]:
    a, b = _d(ci), _d(co)
    return (b - a).days if a and b and b > a else None


def check_dates(ci, co):
    a, b = _d(ci), _d(co)
    if a and b and b <= a:
        raise HTTPException(status_code=400, detail="La data di partenza deve essere successiva alla data di arrivo")


def struct_key(l: dict) -> str:
    return (l.get("struttura_id") or (l.get("struttura_nome") or "").strip().lower() or "")


def room_key(l: dict) -> Optional[str]:
    num = (l.get("numero_camera") or "").strip().lower()
    if num:
        return f"{struct_key(l)}|n:{num}"
    return f"ref:{l['camera_ref']}" if l.get("camera_ref") else None


def _ext(l: dict) -> list:
    return [o for o in (l.get("occupanti") or []) if isinstance(o, dict) and not o.get("persona_id") and (o.get("nome") or "").strip()]


def build_rooms(lodgings: list, persons: dict) -> list:
    """Camere con occupanti (date individuali), notti e controllo capienza per singola notte."""
    rooms = {}
    for l in lodgings:
        k = room_key(l)
        if not k:
            continue
        r = rooms.setdefault(k, {"key": k, "struttura_id": l.get("struttura_id"), "struttura_nome": l.get("struttura_nome") or "Struttura da definire",
                                 "numero_camera": (l.get("numero_camera") or "").strip() or None, "host_lodging_id": l["id"], "tipi": [], "posti": [], "occupanti": [], "_ext": set(),
                                 "_sk": struct_key(l), "_created": l.get("created_at") or ""})
        r["_created"] = min(r["_created"], l.get("created_at") or "")
        if l.get("posti_letto"):
            r["posti"].append(int(l["posti_letto"]))
        if l.get("tipo_camera"):
            r["tipi"].append(l["tipo_camera"])
        p = persons.get(l.get("persona_id")) or {}
        r["occupanti"].append({"lodging_id": l["id"], "persona_id": l.get("persona_id"), "cognome": p.get("cognome") or "", "nome": p.get("nome") or "",
                               "check_in": l.get("check_in"), "check_out": l.get("check_out")})
        for o in _ext(l):
            n = o["nome"].strip()
            if n.lower() not in r["_ext"]:
                r["_ext"].add(n.lower())
                r["occupanti"].append({"lodging_id": l["id"], "persona_id": None, "esterno": True, "cognome": n, "nome": "",
                                       "check_in": o.get("check_in"), "check_out": o.get("check_out")})
    out = []
    for r in rooms.values():
        r.pop("_ext")
        tipi = r.pop("tipi")
        r["tipo_camera"] = tipi[0] if tipi else None
        r["tipo_discordante"] = len(set(tipi)) > 1
        posti = r.pop("posti")
        r["posti_letto"] = max(posti) if posti and r["tipo_camera"] == "multipla" else None
        r["capienza"] = CAPACITY.get(r["tipo_camera"]) or r["posti_letto"]
        per_night = {}
        for o in r["occupanti"]:
            o["notti"] = nights(o["check_in"], o["check_out"])
            o["date_mancanti"] = o["notti"] is None
            a = _d(o["check_in"])
            for i in range(o["notti"] or 0):
                dd = (a + timedelta(days=i)).isoformat()
                per_night[dd] = per_night.get(dd, 0) + 1
        r["occupanti"].sort(key=lambda o: (o["cognome"].lower(), o["nome"].lower()))
        r["date_mancanti"] = any(o["date_mancanti"] for o in r["occupanti"])
        r["notti_oltre_capienza"] = sorted(d for d, n in per_night.items() if r["capienza"] and n > r["capienza"])
        r["max_presenti"] = max(per_night.values()) if per_night else 0
        r["per_notte"] = per_night
        out.append(r)
    # Camere senza numero: identificativo interno progressivo per struttura e tipologia (non è il numero ufficiale della struttura)
    seq = {}
    for r in sorted(out, key=lambda r: (r["_created"], r["key"])):
        if not r["numero_camera"]:
            k = (r["_sk"], r["tipo_camera"])
            seq[k] = seq.get(k, 0) + 1
            r["etichetta"] = f"{TIPO_LABEL.get(r['tipo_camera'], 'Camera')} {seq[k]:02d}"
        else:
            r["etichetta"] = r["numero_camera"]
    for r in out:
        r.pop("_created")
        r.pop("_sk")
    return sorted(out, key=lambda r: (r["struttura_nome"].lower(), (r["numero_camera"] or "~" + r["etichetta"]).zfill(8)))


BUCKET = {"singola": "singole", "doppia": "doppie", "tripla": "triple"}


def room_stats(rooms: list, lodgings: list, persons: dict) -> dict:
    """Conteggi unici per tutte le viste: una camera = un identificativo (struttura + numero, oppure identificativo interno).
    Le date servono solo per l'occupazione delle singole notti; il giorno di partenza non è una notte."""
    zero = lambda: {"totali": 0, "singole": 0, "doppie": 0, "triple": 0, "altre": 0}  # noqa: E731
    tot, by_s, days = {**zero(), "occupanti": 0, "posti_letto": 0}, {}, {}
    cap_tot = sum(r["capienza"] or 0 for r in rooms)

    def day(d):
        return days.setdefault(d, {"data": d, "camere": 0, "singole": 0, "doppie": 0, "triple": 0, "altre": 0, "persone": set(), "posti_occupati": 0, "_liberi_occ": 0})

    for r in rooms:
        b = BUCKET.get(r["tipo_camera"], "altre")
        st = by_s.setdefault(r["struttura_nome"], {"struttura": r["struttura_nome"], **zero(), "occupanti": 0, "posti_letto": 0, "senza_camera": 0, "_n": {}})
        for t in (tot, st):
            t["totali"] += 1
            t[b] += 1
            t["occupanti"] += len(r["occupanti"])
            t["posti_letto"] += r["capienza"] or 0
        for d, n in r["per_notte"].items():
            g = day(d)
            g["camere"] += 1
            g[b] += 1
            g["posti_occupati"] += n
            g["_liberi_occ"] += min(n, r["capienza"] or n)
            sn = st["_n"].setdefault(d, {"data": d, "camere": 0, "persone": 0, "posti_letto": 0})
            sn["camere"] += 1
            sn["persone"] += n
            sn["posti_letto"] += r["capienza"] or 0
        for o in r["occupanti"]:
            a = _d(o["check_in"])
            for i in range(o["notti"] or 0):
                day((a + timedelta(days=i)).isoformat())["persone"].add(o["persona_id"] or f"ext:{r['key']}:{o['cognome']}")
    senza = []
    for l in lodgings:
        if room_key(l):
            continue
        p = persons.get(l.get("persona_id")) or {}
        nome = l.get("struttura_nome") or "Struttura da definire"
        senza.append({"lodging_id": l["id"], "persona": f"{p.get('cognome') or ''} {p.get('nome') or ''}".strip(), "struttura_nome": nome,
                      "tipo_camera": l.get("tipo_camera"), "check_in": l.get("check_in"), "check_out": l.get("check_out")})
        by_s.setdefault(nome, {"struttura": nome, **zero(), "occupanti": 0, "posti_letto": 0, "senza_camera": 0, "_n": {}})["senza_camera"] += 1
        a = _d(l.get("check_in"))
        for i in range(nights(l.get("check_in"), l.get("check_out")) or 0):
            day((a + timedelta(days=i)).isoformat())["persone"].add(l.get("persona_id"))
    per_giorno = {}
    for d, g in sorted(days.items()):
        g["persone"] = len(g["persone"])
        g["posti_disponibili"] = max(cap_tot - g.pop("_liberi_occ"), 0)
        per_giorno[d] = g
    for st in by_s.values():
        nn = st.pop("_n")
        st["notti"] = [nn[d] for d in sorted(nn)]
    return {**tot, "senza_camera": sorted(senza, key=lambda x: x["persona"].lower()), "per_giorno": per_giorno,
            "per_struttura": sorted(by_s.values(), key=lambda x: x["struttura"].lower())}


def decorate(lodgings: list, persons: dict) -> list:
    """Aggiunge a ogni pernottamento notti, flag date e occupanti derivati dalla camera (nessun dato duplicato)."""
    rooms = build_rooms(lodgings, persons)
    by_key = {r["key"]: r for r in rooms}
    for l in lodgings:
        l["notti"] = nights(l.get("check_in"), l.get("check_out"))
        l["date_mancanti"] = l["notti"] is None
        r = by_key.get(room_key(l))
        if r:
            others = [o for o in r["occupanti"] if o["persona_id"] != l.get("persona_id") or o.get("esterno")]
            l["occupanti"] = [{"persona_id": o["persona_id"], "nome": f"{o['nome']} {o['cognome']}".strip(), "check_in": o["check_in"], "check_out": o["check_out"]} for o in others]
            l["compagni_camera"] = ", ".join(o["nome"] for o in l["occupanti"]) or None
    return rooms


class DatesIn(BaseModel):
    lodging_id: str
    ext_name: Optional[str] = None
    check_in: Optional[str] = None
    check_out: Optional[str] = None


class MoveIn(BaseModel):
    lodging_id: str
    target_lodging_id: str


class AddIn(BaseModel):
    host_lodging_id: str
    persona_id: str


class CapacityIn(BaseModel):
    lodging_id: str
    posti_letto: Optional[int] = None


class UnlinkIn(BaseModel):
    lodging_id: str
    ext_name: Optional[str] = None


class ApplyIn(BaseModel):
    confirm: bool = False
    keys: Optional[List[str]] = None


def build(db, deps: dict):
    r = APIRouter(prefix="/api")
    adm, oq = deps["require_admin"], deps["oq"]

    async def _ensure_servizio(org_id: str, evento_id: str, pid: str):
        links = await db.staff.find({"org_id": org_id, "evento_id": evento_id, "persona_id": pid}, {"_id": 0, "id": 1, "servizio_ospitalita": 1}).to_list(50)
        if links and not any(x.get("servizio_ospitalita") in ("solo_ospitalita", "ospitalita_pasti") for x in links):
            x = links[0]
            await db.staff.update_one({"org_id": org_id, "id": x["id"]}, {"$set": {"servizio_ospitalita": SERVIZIO_UP.get(x.get("servizio_ospitalita"), "solo_ospitalita")}})

    async def _attach(org_id: str, host: dict, pid: str) -> str:
        """Collega una persona alla camera del pernottamento `host`: riusa il suo pernottamento se esiste (date conservate), altrimenti lo crea senza date."""
        room = {k: host.get(k) for k in ROOM_FIELDS}
        room["camera_ref"] = host.get("camera_ref")
        q = {"org_id": org_id, "evento_id": host["evento_id"], "persona_id": pid}
        mine = await db.lodgings.find(q, {"_id": 0}).to_list(50)
        if any(room_key(x) == room_key(host) for x in mine):
            res = "già presente"
        else:
            free = next((x for x in mine if not room_key(x) and (not struct_key(x) or struct_key(x) == struct_key(host))), None)
            if free:
                await db.lodgings.update_one({"org_id": org_id, "id": free["id"]}, {"$set": {**room, "updated_at": _now()}})
                res = "aggiornata"
            else:
                await db.lodgings.insert_one({"id": uuid.uuid4().hex, "org_id": org_id, "evento_id": host["evento_id"], "persona_id": pid, **room,
                                              "check_in": None, "check_out": None, "a_carico_di": host.get("a_carico_di"), "gruppo_id": host.get("gruppo_id"),
                                              "sync_auto": True, "created_at": _now(), "updated_at": _now()})
                res = "creata"
        await _ensure_servizio(org_id, host["evento_id"], pid)
        return res

    async def after_save(user: dict, lod: dict, wanted: Optional[list], before_key: Optional[str] = None, new: bool = False):
        """Dopo il salvataggio di un pernottamento: sincronizza gli occupanti indicati con le rispettive anagrafiche."""
        org = user["org_id"]
        if new and not room_key(lod) and struct_key(lod) and lod.get("tipo_camera"):
            # nuova assegnazione singola con struttura e tipologia ma senza numero: è una camera a sé, con identificativo interno
            lod["camera_ref"] = lod["id"]
            await db.lodgings.update_one({"org_id": org, "id": lod["id"]}, {"$set": {"camera_ref": lod["id"]}})
        await _ensure_servizio(org, lod["evento_id"], lod["persona_id"])
        if wanted is None:
            return
        ids = list(dict.fromkeys(o["persona_id"] for o in wanted if isinstance(o, dict) and o.get("persona_id") and o["persona_id"] != lod["persona_id"]))
        valid = set(await db.staff.distinct("persona_id", {"org_id": org, "evento_id": lod["evento_id"], "persona_id": {"$in": ids}}))
        ids = [i for i in ids if i in valid]
        if ids and not room_key(lod):
            lod["camera_ref"] = lod["id"]
        ext = [{"persona_id": None, "nome": o["nome"].strip(), "check_in": o.get("check_in"), "check_out": o.get("check_out")} for o in _ext({"occupanti": wanted})]
        await db.lodgings.update_one({"org_id": org, "id": lod["id"]}, {"$set": {"occupanti": ext, "compagni_camera": None, "camera_ref": lod.get("camera_ref")}})
        key = room_key(lod)
        all_l = await db.lodgings.find({"org_id": org, "evento_id": lod["evento_id"]}, {"_id": 0}).to_list(5000)
        if key:
            for x in all_l:
                if x["id"] == lod["id"]:
                    continue
                same_now, same_before = room_key(x) == key, bool(before_key) and room_key(x) == before_key
                if same_now and x["persona_id"] not in ids and x["persona_id"] != lod["persona_id"]:
                    await _unlink(org, x)  # tolto dall'elenco occupanti: resta l'anagrafica, si scollega solo la camera
                elif same_now and _ext(x):
                    await db.lodgings.update_one({"org_id": org, "id": x["id"]}, {"$set": {"occupanti": []}})  # esterni: un solo punto di salvataggio per camera
                elif same_before and not same_now and x["persona_id"] in ids:
                    await db.lodgings.update_one({"org_id": org, "id": x["id"]}, {"$set": {**{k: lod.get(k) for k in ROOM_FIELDS}, "camera_ref": lod.get("camera_ref"), "updated_at": _now()}})
        for pid in ids:
            await _attach(org, lod, pid)

    async def _unlink(org: str, x: dict):
        await db.lodgings.update_one({"org_id": org, "id": x["id"]}, {"$set": {"numero_camera": None, "camera_ref": None, "tipo_camera": None, "updated_at": _now()}})

    async def _lod(user: dict, lid: str) -> dict:
        x = await db.lodgings.find_one(oq(user, id=lid), {"_id": 0})
        if not x:
            raise HTTPException(status_code=404, detail="Pernottamento non trovato")
        deps["assert_ev"](user, x.get("evento_id"))
        return x

    @r.put("/hospitality/rooms/dates")
    async def set_dates(b: DatesIn, user: dict = Depends(adm)):
        x = await _lod(user, b.lodging_id)
        check_dates(b.check_in, b.check_out)
        ci, co = b.check_in or None, b.check_out or None
        if b.ext_name:
            occ = [({**o, "check_in": ci, "check_out": co} if not o.get("persona_id") and (o.get("nome") or "").strip().lower() == b.ext_name.strip().lower() else o) for o in x.get("occupanti") or []]
            await db.lodgings.update_one(oq(user, id=x["id"]), {"$set": {"occupanti": occ, "updated_at": _now()}})
        else:
            await db.lodgings.update_one(oq(user, id=x["id"]), {"$set": {"check_in": ci, "check_out": co, "updated_at": _now()}})
        return {"ok": True, "notti": nights(ci, co)}

    @r.post("/hospitality/rooms/move")
    async def move(b: MoveIn, user: dict = Depends(adm)):
        x, t = await _lod(user, b.lodging_id), await _lod(user, b.target_lodging_id)
        if x["evento_id"] != t["evento_id"] or not room_key(t):
            raise HTTPException(status_code=400, detail="Camera di destinazione non valida")
        await db.lodgings.update_one(oq(user, id=x["id"]), {"$set": {**{k: t.get(k) for k in ROOM_FIELDS}, "camera_ref": t.get("camera_ref"), "updated_at": _now()}})
        return {"ok": True}

    @r.post("/hospitality/rooms/add")
    async def add(b: AddIn, user: dict = Depends(adm)):
        h = await _lod(user, b.host_lodging_id)
        if not await db.staff.find_one(oq(user, evento_id=h["evento_id"], persona_id=b.persona_id), {"_id": 1}):
            raise HTTPException(status_code=400, detail="La persona non è collegata a questo evento")
        if not room_key(h):
            h["camera_ref"] = h["id"]
            await db.lodgings.update_one(oq(user, id=h["id"]), {"$set": {"camera_ref": h["id"]}})
        return {"ok": True, "esito": await _attach(user["org_id"], h, b.persona_id)}

    @r.post("/hospitality/rooms/new")
    async def new_room(b: UnlinkIn, user: dict = Depends(adm)):
        """Azione esplicita: il pernottamento senza camera identificata diventa una camera distinta (identificativo interno, nessun numero inventato)."""
        x = await _lod(user, b.lodging_id)
        if room_key(x):
            raise HTTPException(status_code=400, detail="Il pernottamento è già collegato a una camera")
        await db.lodgings.update_one(oq(user, id=x["id"]), {"$set": {"camera_ref": x["id"], "updated_at": _now()}})
        return {"ok": True}

    @r.post("/hospitality/rooms/unlink")
    async def unlink(b: UnlinkIn, user: dict = Depends(adm)):
        x = await _lod(user, b.lodging_id)
        if b.ext_name:
            occ = [o for o in x.get("occupanti") or [] if o.get("persona_id") or (o.get("nome") or "").strip().lower() != b.ext_name.strip().lower()]
            await db.lodgings.update_one(oq(user, id=x["id"]), {"$set": {"occupanti": occ, "updated_at": _now()}})
        else:
            await _unlink(user["org_id"], x)
        return {"ok": True}

    async def set_capacity(org: str, x: dict, n: Optional[int]):
        """Posti letto della camera multipla: stesso valore su tutti i pernottamenti della camera."""
        if n is not None and not 1 <= n <= 100:
            raise HTTPException(status_code=400, detail="Indica un numero di posti letto tra 1 e 100")
        key = room_key(x)
        same = [y["id"] for y in await db.lodgings.find({"org_id": org, "evento_id": x["evento_id"]}, {"_id": 0}).to_list(5000) if key and room_key(y) == key] or [x["id"]]
        await db.lodgings.update_many({"org_id": org, "id": {"$in": same}}, {"$set": {"posti_letto": n, "updated_at": _now()}})

    @r.put("/hospitality/rooms/capacity")
    async def capacity(b: CapacityIn, user: dict = Depends(adm)):
        await set_capacity(user["org_id"], await _lod(user, b.lodging_id), b.posti_letto)
        return {"ok": True}

    @r.get("/events/{event_id}/hospitality/export")
    async def export(event_id: str, format: str = "xlsx", user: dict = Depends(adm)):
        import hospitality_export as hx
        ev = await db.events.find_one(oq(user, id=event_id), {"_id": 0, "nome": 1})
        if not ev:
            raise HTTPException(status_code=404, detail="Evento non trovato")
        deps["assert_ev"](user, event_id)
        lods = await db.lodgings.find(oq(user, evento_id=event_id), {"_id": 0}).to_list(5000)
        await deps["attach_structures"](lods, user["org_id"])
        persons = {p["id"]: p for p in await db.persons.find(oq(user, id={"$in": [x["persona_id"] for x in lods]}), {"_id": 0, "id": 1, "nome": 1, "cognome": 1}).to_list(5000)}
        rep = hx.build_report(lods, persons)
        if format == "json":
            return rep
        if format == "pdf":
            return Response(hx.to_pdf(rep, ev.get("nome") or ""), media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="ospitalita.pdf"'})
        return Response(hx.to_xlsx(rep), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": 'attachment; filename="ospitalita.xlsx"'})

    async def _preview(user: dict, event_id: str) -> dict:
        if not await db.events.find_one(oq(user, id=event_id), {"_id": 1}):
            raise HTTPException(status_code=404, detail="Evento non trovato")
        lods = await db.lodgings.find(oq(user, evento_id=event_id), {"_id": 0}).to_list(5000)
        persons = {p["id"]: p for p in await db.persons.find(oq(user), {"_id": 0, "id": 1, "nome": 1, "cognome": 1}).to_list(50000)}
        name = lambda pid: f"{(persons.get(pid) or {}).get('cognome') or ''} {(persons.get(pid) or {}).get('nome') or ''}".strip() or "Persona non trovata"  # noqa: E731
        by_p = {}
        for x in lods:
            by_p.setdefault(x["persona_id"], []).append(x)
        create, conflicts, seen = [], [], set()
        for h in lods:
            for o in h.get("occupanti") or []:
                pid = isinstance(o, dict) and o.get("persona_id")
                if not pid or pid == h["persona_id"] or pid not in persons or (h["id"], pid) in seen:
                    continue
                seen.add((h["id"], pid))
                mine = by_p.get(pid, [])
                hk = room_key(h) or f"ref:{h['id']}"
                if any((room_key(x) or "") == hk for x in mine):
                    continue
                camera = f"{h.get('struttura_nome') or 'Struttura da definire'} · camera {h.get('numero_camera') or 'senza numero'}"
                row = {"key": f"{h['id']}:{pid}", "host_lodging_id": h["id"], "persona_id": pid, "persona": name(pid), "camera": camera,
                       "tipo_camera": h.get("tipo_camera"), "indicato_da": name(h["persona_id"])}
                other = [x for x in mine if room_key(x) or (struct_key(x) and struct_key(x) != struct_key(h))]
                if other:
                    x = other[0]
                    conflicts.append({**row, "motivo": f"Ha già un pernottamento diverso: {x.get('struttura_nome') or 'Struttura da definire'} · camera {x.get('numero_camera') or 'senza numero'}"})
                else:
                    free = next((x for x in mine if not room_key(x)), None)
                    create.append({**row, "azione": "Collega il pernottamento esistente alla camera (date conservate)" if free else "Crea il pernottamento (date da completare)",
                                   "check_in": (free or {}).get("check_in"), "check_out": (free or {}).get("check_out")})
        tipi = [{"camera": f"{x['struttura_nome']} · camera {x['etichetta']}", "motivo": "Tipologie di camera diverse tra gli occupanti"}
                for x in build_rooms(lods, persons) if x["tipo_discordante"]]
        return {"da_sincronizzare": sorted(create, key=lambda x: x["persona"].lower()), "discordanti": conflicts + tipi}

    @r.get("/events/{event_id}/hospitality/sync-preview")
    async def sync_preview(event_id: str, user: dict = Depends(adm)):
        return await _preview(user, event_id)

    @r.post("/events/{event_id}/hospitality/sync-apply")
    async def sync_apply(event_id: str, b: ApplyIn, user: dict = Depends(adm)):
        if not b.confirm:
            raise HTTPException(status_code=400, detail="Conferma la sincronizzazione")
        done = 0
        for row in (await _preview(user, event_id))["da_sincronizzare"]:
            if b.keys is not None and row["key"] not in b.keys:
                continue
            h = await db.lodgings.find_one(oq(user, id=row["host_lodging_id"]), {"_id": 0})
            if not room_key(h):
                h["camera_ref"] = h["id"]
                await db.lodgings.update_one(oq(user, id=h["id"]), {"$set": {"camera_ref": h["id"]}})
            await _attach(user["org_id"], h, row["persona_id"])
            done += 1
        await deps["audit"](user, "hospitality_sync", org_id=user["org_id"], detail=f"Evento {event_id}: {done} assegnazioni sincronizzate")
        return {"ok": True, "sincronizzate": done}

    return {"router": r, "after_save": after_save, "set_capacity": set_capacity}
