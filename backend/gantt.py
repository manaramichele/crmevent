"""Gantt: pianificazione collaborativa sulle stesse attività della Pipeline evento (pipeline_tasks / pipeline_categories).
Autorizzazione in un solo punto (`_ctx` + `_can`): Super Admin, Organizzatore e Amministratore pieno accesso;
Collaboratore solo con i permessi Gantt della membership, riletti a ogni richiesta."""
import asyncio
from datetime import datetime, timezone, timedelta, date
from html import escape
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
import permissions as P
import gantt_export

FULL = ("superadmin", "admin_org", "user")
FINAL, INITIAL = "completata", "da_fare"
DEFAULT_STATES = [
    {"key": "da_fare", "label": "Assegnato", "color": "#94a3b8"},
    {"key": "iniziato", "label": "Iniziato", "color": "#3b82f6"},
    {"key": "in_corso", "label": "In corso", "color": "#f59e0b"},
    {"key": "completata", "label": "Finito", "color": "#22c55e"},
]
DEFAULT_PHASES = ["Direzione organizzativa", "Commerciale", "Comunicazione", "Logistica", "Ospitalità", "Segreteria",
                  "Staff e Volontari", "Percorsi", "Ristori", "Allestimenti", "Finish Line", "Post evento"]
COLORS = ["#0abab5", "#6366f1", "#f59e0b", "#ef4444", "#22c55e", "#3b82f6", "#ec4899", "#8b5cf6", "#14b8a6", "#f97316", "#64748b", "#84cc16"]
DEFAULT_REM = {"due_days": 2, "overdue": True, "not_started_days": 0, "stale_days": 0, "to_assignee": True, "to_referente": True, "to_admins": False}
TASK_FIELDS = ("titolo", "descrizione", "categoria_id", "priorita", "data_inizio", "scadenza", "note", "allegati", "parent_id",
               "dipendenze", "responsabile_id")
DATE_FIELDS = ("data_inizio", "scadenza")


class PhaseIn(BaseModel):
    name: Optional[str] = None
    descrizione: Optional[str] = None
    colore: Optional[str] = None
    referente_id: Optional[str] = None
    data_inizio: Optional[str] = None
    data_fine: Optional[str] = None
    archived: Optional[bool] = None


class TaskIn(BaseModel):
    titolo: Optional[str] = None
    descrizione: Optional[str] = None
    categoria_id: Optional[str] = None
    priorita: Optional[str] = None
    data_inizio: Optional[str] = None
    scadenza: Optional[str] = None
    note: Optional[str] = None
    allegati: Optional[list] = None
    parent_id: Optional[str] = None
    dipendenze: Optional[list] = None
    responsabile_id: Optional[str] = None


class AssignIn(BaseModel):
    assignee_id: Optional[str] = None
    message: Optional[str] = None
    scadenza: Optional[str] = None
    allegati: Optional[list] = None


class StatusIn(BaseModel):
    stato: str
    message: Optional[str] = None


class MessageIn(BaseModel):
    text: Optional[str] = None
    allegati: Optional[list] = None
    kind: str = "message"


def _late(t, today=None) -> bool:  # `today` nel fuso dell'organizzazione (Europe/Rome)
    try:
        return bool(t.get("stato") != FINAL and t.get("scadenza") and date.fromisoformat(t["scadenza"][:10]) < (today or datetime.now(timezone.utc).date()))
    except ValueError:
        return False


def build(deps: dict) -> dict:
    db, adm, now_iso, new_id, mail, APP_URL = (deps[k] for k in ("db", "adm", "now_iso", "new_id", "email_utils", "app_url"))
    r = APIRouter(prefix="/api/gantt")
    nf = HTTPException(status_code=404, detail="Elemento non trovato")
    deny = HTTPException(status_code=403, detail="Non hai i permessi Cronoprogramma per questa operazione")

    # ---------------- autorizzazione ----------------
    async def _ctx(user: dict) -> dict:
        if user.get("org_role") in FULL:
            return {"full": True, "uid": user["user_id"], "org": user["org_id"], "events": None, "g": None, "name": user.get("name") or user.get("email")}
        mem = await db.memberships.find_one({"user_id": user["user_id"], "org_id": user["org_id"], "active": True}, {"_id": 0})
        g = P.effective(mem)["gantt"] if mem and mem.get("role") == "collaboratore" else None
        if not g or not g["access"]:
            raise HTTPException(status_code=403, detail="Non hai accesso al Cronoprogramma")
        return {"full": False, "uid": user["user_id"], "org": user["org_id"], "events": (user.get("perm") or {}).get("event_ids"), "g": g,
                "name": user.get("name") or user.get("email")}

    def _sees(c: dict, t: dict, phase_name: str) -> bool:
        if c["full"]:
            return True
        if c["events"] is not None and t["event_id"] not in c["events"]:
            return False
        g = c["g"]
        mine = t.get("assignee_id") == c["uid"]
        return g["scope"] == "all" or mine or (g["scope"] == "areas" and (phase_name or "").strip().lower() in g["areas"])

    def _can(c: dict, action: str, t: dict = None, phase_name: str = "") -> bool:
        if c["full"]:
            return True
        if t is not None and not _sees(c, t, phase_name):
            return False
        if action == "view":
            return True
        if action == "status":
            return c["g"]["status"] and (t is None or t.get("assignee_id") == c["uid"] or c["g"]["edit"])
        return bool(c["g"].get(action))

    def _caps(c: dict) -> dict:
        return {"full": c["full"], **{a: _can(c, a) for a in P.GANTT_FLAGS}}

    async def _user_ctx(org: str, uid: str) -> Optional[dict]:
        """Contesto di un altro account (destinatario di notifiche / assegnatario). None = nessun accesso al Gantt."""
        mem = await db.memberships.find_one({"user_id": uid, "org_id": org, "active": True}, {"_id": 0})
        if not mem:
            return None
        if mem["role"] in FULL:
            return {"full": True, "uid": uid, "org": org, "events": None, "g": None}
        eff = P.effective(mem)
        if mem["role"] != "collaboratore" or not eff["gantt"]["access"]:
            return None
        return {"full": False, "uid": uid, "org": org, "events": None if eff["events"] == "all" else eff["events"], "g": eff["gantt"]}

    async def _phases(org: str, eid: str) -> dict:
        return {p["id"]: p for p in await db.pipeline_categories.find({"org_id": org, "event_id": eid}, {"_id": 0}).sort("order", 1).to_list(500)}

    async def _task(user: dict, task_id: str, action: str = "view"):
        """Carica l'attività nell'organizzazione attiva e verifica visibilità (404) e azione (403)."""
        c = await _ctx(user)
        t = await db.pipeline_tasks.find_one({"org_id": c["org"], "id": task_id}, {"_id": 0})
        if not t:
            raise nf
        ph = (await db.pipeline_categories.find_one({"org_id": c["org"], "id": t.get("categoria_id")}, {"_id": 0})) or {}
        if not _sees(c, t, ph.get("name")):
            raise nf
        if not _can(c, action, t, ph.get("name")):
            raise deny
        return c, t, ph

    async def _event(c: dict, eid: str) -> dict:
        ev = await db.events.find_one({"org_id": c["org"], "id": eid}, {"_id": 0, "id": 1, "nome": 1, "data_inizio": 1, "data_fine": 1})
        if not ev or (c["events"] is not None and eid not in c["events"]):
            raise HTTPException(status_code=404, detail="Evento non trovato")
        return ev

    # ---------------- configurazione ----------------
    async def _settings(org: str) -> dict:
        s = await db.gantt_settings.find_one({"org_id": org}, {"_id": 0}) or {}
        states = s.get("states")
        if not states:
            states = [dict(x) for x in DEFAULT_STATES]
            if await db.pipeline_tasks.count_documents({"org_id": org, "stato": "in_attesa"}):
                states.insert(3, {"key": "in_attesa", "label": "In attesa", "color": "#a855f7"})
        for i, x in enumerate(states):
            x.update({"order": i, "initial": x["key"] == INITIAL, "final": x["key"] == FINAL})
        return {"states": states, "reminders": {**DEFAULT_REM, **(s.get("reminders") or {})}, "notify_all": s.get("notify_all") or [],
                "standard_phases": s.get("standard_phases") or []}

    async def _members(org: str) -> list:
        mems = await db.memberships.find({"org_id": org, "active": True}, {"_id": 0}).to_list(1000)
        users = {u["user_id"]: u for u in await db.users.find({"user_id": {"$in": [m["user_id"] for m in mems]}, "role": {"$ne": "superadmin"}},
                                                             {"_id": 0, "user_id": 1, "name": 1, "email": 1, "active": 1}).to_list(1000)}
        out = []
        for m in mems:
            u = users.get(m["user_id"])
            if not u or u.get("active") is False or m["role"] not in P.ROLES:
                continue
            g = None if m["role"] in FULL else P.effective(m)["gantt"]
            out.append({"user_id": u["user_id"], "name": u.get("name") or u["email"], "email": u["email"], "role": m["role"], "role_label": P.ROLES[m["role"]],
                        "gantt": g, "has_access": g is None or g["access"]})
        return sorted(out, key=lambda x: x["name"].lower())

    @r.get("/config")
    async def config(user: dict = Depends(adm)):
        c = await _ctx(user)
        s = await _settings(c["org"])
        mem = await _members(c["org"])
        if not c["full"]:
            mem = [{k: m[k] for k in ("user_id", "name", "role_label")} for m in mem]
        return {"states": s["states"], "caps": _caps(c), "members": mem, "me": c["uid"], "reminders": s["reminders"] if c["full"] else None,
                "notify_all": c["uid"] in s["notify_all"], "has_standard": bool(s["standard_phases"])}

    @r.put("/settings")
    async def put_settings(body: dict, user: dict = Depends(adm)):
        c = await _ctx(user)
        if not c["full"]:
            raise deny
        cur, upd = await _settings(c["org"]), {}
        if isinstance(body.get("states"), list):
            keys, states = set(), []
            for x in body["states"]:
                label = (x.get("label") or "").strip()
                key = x.get("key") or f"s_{new_id()[:8]}"
                if not label or key in keys:
                    continue
                keys.add(key)
                states.append({"key": key, "label": label[:40], "color": x.get("color") or "#94a3b8", "next": [k for k in x["next"] if isinstance(k, str)] if isinstance(x.get("next"), list) else None})
            if not {INITIAL, FINAL} <= keys:
                raise HTTPException(status_code=400, detail="Lo stato iniziale e quello conclusivo non possono essere eliminati")
            gone = {x["key"] for x in cur["states"]} - keys
            if gone and await db.pipeline_tasks.count_documents({"org_id": c["org"], "stato": {"$in": list(gone)}}):
                raise HTTPException(status_code=409, detail="Uno stato eliminato è ancora usato da alcune attività: spostale prima in un altro stato")
            upd["states"] = states
        if isinstance(body.get("reminders"), dict):
            rem = {k: (bool(body["reminders"].get(k, v)) if isinstance(v, bool) else max(0, min(60, int(body["reminders"].get(k, v) or 0)))) for k, v in DEFAULT_REM.items()}
            upd["reminders"] = rem
        if "notify_all" in body:
            upd["notify_all"] = sorted((set(cur["notify_all"]) | {c["uid"]}) if body["notify_all"] else (set(cur["notify_all"]) - {c["uid"]}))
        await db.gantt_settings.update_one({"org_id": c["org"]}, {"$set": {**upd, "updated_at": now_iso()}}, upsert=True)
        return {"ok": True}

    @r.put("/collab-perms/{target_id}")
    async def collab_perms(target_id: str, body: dict, user: dict = Depends(adm)):
        """Permessi Gantt di un Collaboratore (solo chi ha accesso completo). Non tocca ruolo né altre sezioni."""
        c = await _ctx(user)
        if not c["full"]:
            raise deny
        m = await db.memberships.find_one({"org_id": c["org"], "user_id": target_id, "role": "collaboratore"}, {"_id": 0})
        if not m:
            raise HTTPException(status_code=404, detail="Collaboratore non trovato")
        perm = P.normalize_permissions(m.get("permissions"), "collaboratore")
        perm["gantt"] = P.normalize_gantt(body)
        await db.memberships.update_one({"org_id": c["org"], "user_id": target_id}, {"$set": {"permissions": perm, "updated_at": now_iso()}})
        await deps["audit"](user, "gantt_permissions_changed", org_id=c["org"], meta={"target": target_id, "gantt": perm["gantt"]})
        return {"ok": True, "gantt": perm["gantt"]}

    # ---------------- notifiche, storico ----------------
    async def _hist(c: dict, t: dict, action: str, **data):
        await db.gantt_history.insert_one({"id": new_id(), "org_id": c["org"], "event_id": t["event_id"], "task_id": t["id"], "action": action,
                                           "user_id": c["uid"], "user_name": c["name"], "data": data, "created_at": now_iso()})

    async def _notify(org: str, uids, t: dict, ph: dict, ev: dict, kind: str, title: str, lines: list, actor: str = None):
        admins_all = (await _settings(org))["notify_all"]
        link = f"{APP_URL}/app?evento={t['event_id']}&attivita={t['id']}"
        for uid in dict.fromkeys([u for u in list(uids) + admins_all if u and u != actor]):
            uc = await _user_ctx(org, uid)
            if not uc or not _sees(uc, t, ph.get("name")):  # permessi revocati: nessuna notifica
                continue
            body = " · ".join(x for x in lines if x)
            await db.gantt_notifications.insert_one({"id": new_id(), "org_id": org, "user_id": uid, "task_id": t["id"], "event_id": t["event_id"], "kind": kind,
                                                     "title": title, "body": body, "read": False, "created_at": now_iso()})
            u = await db.users.find_one({"user_id": uid}, {"_id": 0, "email": 1})
            evd = await db.events.find_one({"org_id": org, "id": t["event_id"]}, {"_id": 0, "id": 1, "logo_url": 1, "nome": 1}) or {}
            orgd = await db.organizations.find_one({"id": org}, {"_id": 0, "logo_url": 1}) or {}
            logo = deps["event_logo"](evd) if evd.get("logo_url") else orgd["logo_url"] if str(orgd.get("logo_url") or "").startswith("https://") else None
            if u and u.get("email"):
                rows = "".join(f'<p style="margin:0 0 6px;font-family:Arial,Helvetica,sans-serif;font-size:14px;color:#334155">{escape(x)}</p>' for x in lines if x)
                html = mail._shell(f'<tr><td style="padding:10px 32px 28px"><h2 style="font-family:Arial,Helvetica,sans-serif;font-size:18px;color:#0f172a;margin:0 0 12px">{escape(title)}</h2>{rows}'
                                   f'<p style="margin:18px 0 0"><a href="{link}" style="display:inline-block;background:#0abab5;color:#0f172a;font-family:Arial,Helvetica,sans-serif;font-weight:700;'
                                   f'font-size:14px;text-decoration:none;padding:11px 20px;border-radius:8px">Apri l\'attività</a></p></td></tr>', logo_url=logo, logo_alt=evd.get("nome") or "CRMEvent")
                asyncio.create_task(_send(u["email"], f"{ev.get('nome') or 'Evento'} – {title}", html))

    async def _send(to, subject, html):
        try:
            await mail.send_email(to=to, subject=subject, html=html)
        except Exception as e:  # la notifica interna resta comunque
            deps["logger"].error(f"gantt email error: {e}")

    def _when():
        return datetime.now(timezone.utc).astimezone(deps["tz"]).strftime("%d/%m/%Y %H:%M")

    @r.get("/notifications")
    async def notifications(user: dict = Depends(adm)):
        try:
            c = await _ctx(user)
        except HTTPException:
            return {"count": 0, "items": []}
        q = {"org_id": c["org"], "user_id": c["uid"]}
        items = await db.gantt_notifications.find(q, {"_id": 0}).sort("created_at", -1).to_list(40)
        return {"count": await db.gantt_notifications.count_documents({**q, "read": False}), "items": items}

    @r.post("/notifications/read")
    async def notifications_read(body: dict, user: dict = Depends(adm)):
        q = {"org_id": user["org_id"], "user_id": user["user_id"], "read": False}
        if body.get("id"):
            q["id"] = body["id"]
        await db.gantt_notifications.update_many(q, {"$set": {"read": True, "read_at": now_iso()}})
        return {"ok": True}

    # ---------------- lettura ----------------
    def _ser(t: dict, phases: dict, names: dict, today) -> dict:
        ph = phases.get(t.get("categoria_id")) or {}
        return {**t, "stato": t.get("stato") or INITIAL, "late": _late(t, today), "fase": ph.get("name"), "referente_id": ph.get("referente_id"),
                "referente": names.get(ph.get("referente_id")), "assignee": names.get(t.get("assignee_id"))}

    def _stats(tasks: list, states: list) -> dict:
        tot, done = len(tasks), sum(1 for t in tasks if t["stato"] == FINAL)
        return {"total": tot, "completate": done, "in_ritardo": sum(1 for t in tasks if t["late"]), "percent": round(done / tot * 100) if tot else 0,
                "per_stato": {s["key"]: sum(1 for t in tasks if t["stato"] == s["key"]) for s in states},
                "collaboratori": len({t["assignee_id"] for t in tasks if t.get("assignee_id")})}

    async def _visible(c: dict, eids: list) -> tuple:
        """Attività visibili al chiamante negli eventi indicati, già serializzate."""
        q = {"org_id": c["org"], "event_id": {"$in": eids}}
        phases = {p["id"]: p for p in await db.pipeline_categories.find(q, {"_id": 0}).sort("order", 1).to_list(5000)}
        names = {m["user_id"]: m["name"] for m in await _members(c["org"])}
        today = datetime.now(deps["tz"]).date()
        rows = await db.pipeline_tasks.find(q, {"_id": 0}).sort("created_at", 1).to_list(20000)
        return [_ser(t, phases, names, today) for t in rows if _sees(c, t, (phases.get(t.get("categoria_id")) or {}).get("name"))], phases

    @r.get("/events/{event_id}")
    async def event_gantt(event_id: str, user: dict = Depends(adm)):
        c = await _ctx(user)
        ev = await _event(c, event_id)
        if c["full"]:  # incluso per ogni evento: nessuna attivazione; fasi iniziali alla prima apertura
            if not await db.event_pipelines.find_one({"org_id": c["org"], "event_id": event_id, "active": True}, {"_id": 1}):
                await db.event_pipelines.update_one({"org_id": c["org"], "event_id": event_id}, {"$set": {"active": True, "updated_at": now_iso()},
                                                    "$setOnInsert": {"id": new_id(), "activated_at": now_iso(), "activation_cost": 0, "created_at": now_iso()}}, upsert=True)
            if not await db.pipeline_categories.count_documents({"org_id": c["org"], "event_id": event_id}):
                await _add_phases(c["org"], event_id, [{"name": n} for n in DEFAULT_PHASES])
        tasks, phases = await _visible(c, [event_id])
        st = await _settings(c["org"])
        vis = {t["categoria_id"] for t in tasks}
        ph = [p for p in phases.values() if c["full"] or c["g"]["scope"] == "all" or p["id"] in vis or p["name"].strip().lower() in c["g"]["areas"]]
        return {"event": ev, "phases": ph, "tasks": tasks, "stats": _stats(tasks, st["states"]), "caps": _caps(c)}

    async def _add_phases(org: str, eid: str, items: list):
        have = {p["name"].strip().lower() for p in (await _phases(org, eid)).values()}
        n = await db.pipeline_categories.count_documents({"org_id": org, "event_id": eid})
        for x in items:
            if x["name"].strip().lower() in have:
                continue
            have.add(x["name"].strip().lower())
            await db.pipeline_categories.insert_one({"id": new_id(), "org_id": org, "event_id": eid, "name": x["name"].strip(), "descrizione": x.get("descrizione"),
                                                     "colore": x.get("colore") or COLORS[n % len(COLORS)], "referente_id": x.get("referente_id"), "order": n,
                                                     "created_at": now_iso(), "updated_at": now_iso()})
            n += 1

    @r.get("/overview")
    async def overview(event_id: str = "", events: str = "", fase: str = "", referente: str = "", assignee: str = "", stato: str = "", user: dict = Depends(adm)):
        c = await _ctx(user)
        evs = await db.events.find({"org_id": c["org"], **({"id": {"$in": c["events"]}} if c["events"] is not None else {})},
                                   {"_id": 0, "id": 1, "nome": 1, "data_inizio": 1, "data_inizio_allestimento": 1}).sort("data_inizio", -1).to_list(2000)
        want = [x for x in events.split(",") if x] or ([event_id] if event_id else None)
        tasks, phases = await _visible(c, [e["id"] for e in evs if want is None or e["id"] in want])
        f = [t for t in tasks if (not fase or (t["fase"] or "").lower() == fase.lower()) and (not referente or t["referente_id"] == referente)
             and (not assignee or t.get("assignee_id") == assignee) and (not stato or t["stato"] == stato)]
        st = await _settings(c["org"])
        ids = [t["id"] for t in f]
        hist = await db.gantt_history.find({"org_id": c["org"], "task_id": {"$in": ids}}, {"_id": 0}).sort("created_at", -1).to_list(15)
        tt = {t["id"]: t["titolo"] for t in f}
        mine = [t for t in tasks if t.get("assignee_id") == c["uid"]]
        soon = (datetime.now(timezone.utc).date() + timedelta(days=7)).isoformat()
        return {"events": evs, "fasi": sorted({p["name"] for p in phases.values() if not p.get("archived")}), "tasks": f, "stats": _stats(f, st["states"]),
                "phases": [p for p in phases.values() if not p.get("archived")],
                "updates": [{**h, "titolo": tt.get(h["task_id"])} for h in hist],
                "unread": await db.gantt_notifications.count_documents({"org_id": c["org"], "user_id": c["uid"], "read": False, "kind": "message"}),
                "mine": {"tasks": mine, "assegnate": len(mine), "da_iniziare": sum(1 for t in mine if t["stato"] == INITIAL),
                         "in_corso": sum(1 for t in mine if t["stato"] not in (INITIAL, FINAL)), "completate": sum(1 for t in mine if t["stato"] == FINAL),
                         "scadute": sum(1 for t in mine if t["late"]),
                         "in_scadenza": sum(1 for t in mine if t["stato"] != FINAL and not t["late"] and t.get("scadenza") and t["scadenza"][:10] <= soon)},
                "caps": _caps(c)}

    # ---------------- fasi ----------------
    async def _phase_guard(user: dict):
        c = await _ctx(user)
        if not _can(c, "phases"):
            raise deny
        return c

    async def _check_ref(c: dict, uid: Optional[str]):
        if not uid:
            return
        m = next((x for x in await _members(c["org"]) if x["user_id"] == uid), None)
        if not m:
            raise HTTPException(status_code=400, detail="Il referente deve essere un account attivo dell'organizzazione")
        if not m["has_access"]:  # nessun permesso concesso in automatico
            raise HTTPException(status_code=409, detail={"code": "no_perm", "user_id": uid, "name": m["name"], "gantt": m["gantt"],
                                                         "message": f"{m['name']} non ha accesso al Cronoprogramma: come referente non riceverebbe le comunicazioni."})

    @r.post("/events/{event_id}/phases")
    async def phase_create(event_id: str, body: PhaseIn, user: dict = Depends(adm)):
        c = await _phase_guard(user)
        await _event(c, event_id)
        if not (body.name or "").strip():
            raise HTTPException(status_code=400, detail="Nome della fase obbligatorio")
        await _check_ref(c, body.referente_id)
        await _add_phases(c["org"], event_id, [body.model_dump()])
        return {"ok": True}

    @r.put("/phases/{cat_id}")
    async def phase_update(cat_id: str, body: PhaseIn, user: dict = Depends(adm)):
        c = await _phase_guard(user)
        p = await db.pipeline_categories.find_one({"org_id": c["org"], "id": cat_id}, {"_id": 0})
        if not p:
            raise nf
        upd = body.model_dump(exclude_unset=True)
        if "name" in upd and not (upd["name"] or "").strip():
            raise HTTPException(status_code=400, detail="Nome della fase obbligatorio")
        if upd.get("referente_id") != p.get("referente_id") and "referente_id" in upd:
            await _check_ref(c, upd["referente_id"])
            for t in await db.pipeline_tasks.find({"org_id": c["org"], "categoria_id": cat_id}, {"_id": 0, "id": 1, "event_id": 1}).to_list(5000):
                await _hist(c, t, "referente", da=p.get("referente_id"), a=upd["referente_id"])
        await db.pipeline_categories.update_one({"org_id": c["org"], "id": cat_id}, {"$set": {**upd, "updated_at": now_iso()}})
        return {"ok": True}

    @r.post("/events/{event_id}/phases/reorder")
    async def phase_reorder(event_id: str, body: dict, user: dict = Depends(adm)):
        c = await _phase_guard(user)
        await _event(c, event_id)
        for i, pid in enumerate(body.get("ids") or []):
            await db.pipeline_categories.update_one({"org_id": c["org"], "event_id": event_id, "id": pid}, {"$set": {"order": i}})
        return {"ok": True}

    @r.post("/events/{event_id}/phases/standard")
    async def phase_standard(event_id: str, body: dict, user: dict = Depends(adm)):
        c = await _ctx(user)
        if not c["full"]:
            raise deny
        await _event(c, event_id)
        if body.get("action") == "save":
            std = [{k: p.get(k) for k in ("name", "descrizione", "colore", "referente_id")} for p in (await _phases(c["org"], event_id)).values() if not p.get("archived")]
            await db.gantt_settings.update_one({"org_id": c["org"]}, {"$set": {"standard_phases": std}}, upsert=True)
            return {"ok": True, "count": len(std)}
        await _add_phases(c["org"], event_id, (await _settings(c["org"]))["standard_phases"])
        return {"ok": True}

    # ---------------- attività ----------------
    async def _clean(c: dict, eid: str, data: dict, cur: dict = None) -> dict:
        if "categoria_id" in data and data["categoria_id"] and data["categoria_id"] not in await _phases(c["org"], eid):
            raise HTTPException(status_code=400, detail="Fase non valida")
        for k in ("parent_id",):
            if data.get(k) and (data[k] == (cur or {}).get("id") or not await db.pipeline_tasks.find_one({"org_id": c["org"], "event_id": eid, "id": data[k]}, {"_id": 1})):
                raise HTTPException(status_code=400, detail="Attività collegata non valida")
        if data.get("dipendenze") is not None:
            ok = set(await db.pipeline_tasks.distinct("id", {"org_id": c["org"], "event_id": eid, "id": {"$in": data["dipendenze"]}}))
            data["dipendenze"] = [x for x in data["dipendenze"] if x in ok and x != (cur or {}).get("id")]
            if cur and data["dipendenze"]:
                dep = {t["id"]: t.get("dipendenze") or [] for t in await db.pipeline_tasks.find({"org_id": c["org"], "event_id": eid}, {"_id": 0, "id": 1, "dipendenze": 1}).to_list(20000)}
                todo, seen = list(data["dipendenze"]), set()
                while todo:
                    x = todo.pop()
                    if x == cur["id"]:
                        raise HTTPException(status_code=400, detail="Dipendenza circolare: l'attività scelta dipende già da questa")
                    if x not in seen:
                        seen.add(x)
                        todo += dep.get(x, [])
        a, b = data.get("data_inizio", (cur or {}).get("data_inizio")), data.get("scadenza", (cur or {}).get("scadenza"))
        if a and b and a[:10] > b[:10]:
            raise HTTPException(status_code=400, detail="La data di inizio non può essere successiva alla scadenza")
        return data

    @r.post("/events/{event_id}/tasks")
    async def task_create(event_id: str, body: TaskIn, user: dict = Depends(adm)):
        c = await _ctx(user)
        await _event(c, event_id)
        ph = (await _phases(c["org"], event_id)).get(body.categoria_id) or {}
        t = {"id": new_id(), "org_id": c["org"], "event_id": event_id, "stato": INITIAL, "priorita": "normale", "created_by": c["uid"],
             **await _clean(c, event_id, {k: v for k, v in body.model_dump().items() if v is not None}), "created_at": now_iso(), "updated_at": now_iso()}
        if not (t.get("titolo") or "").strip():
            raise HTTPException(status_code=400, detail="Titolo obbligatorio")
        if not c["full"] and not (c["g"]["create"] and (c["g"]["scope"] == "all" or (c["g"]["scope"] == "areas" and (ph.get("name") or "").strip().lower() in c["g"]["areas"]))):
            raise deny
        await db.pipeline_tasks.insert_one(dict(t))
        await _hist(c, t, "creazione", titolo=t["titolo"])
        return {"id": t["id"]}

    @r.put("/tasks/{task_id}")
    async def task_update(task_id: str, body: TaskIn, user: dict = Depends(adm)):
        data = body.model_dump(exclude_unset=True)
        only_dates = set(data) <= set(DATE_FIELDS)
        c, t, ph = await _task(user, task_id, "view")
        if not (_can(c, "edit", t, ph.get("name")) or (only_dates and _can(c, "deadlines", t, ph.get("name")))):
            raise deny
        if set(data) & set(DATE_FIELDS) and not _can(c, "deadlines", t, ph.get("name")):
            raise HTTPException(status_code=403, detail="Non hai il permesso di modificare le scadenze")
        data = await _clean(c, t["event_id"], data, t)
        ch = {k: v for k, v in data.items() if (t.get(k) or None) != (v or None)}
        if not ch:
            return {"ok": True}
        if "scadenza" in ch:
            ch["due_date_overridden"] = True
        await db.pipeline_tasks.update_one({"org_id": c["org"], "id": task_id}, {"$set": {**ch, "updated_at": now_iso()}})
        dates = {k: {"da": t.get(k), "a": ch[k]} for k in DATE_FIELDS if k in ch}
        if dates:
            await _hist(c, t, "date", **dates)
        if "allegati" in ch:
            await _hist(c, t, "allegati", numero=len(ch["allegati"] or []))
        rest = [k for k in ch if k not in (*DATE_FIELDS, "allegati", "due_date_overridden")]
        if rest:
            await _hist(c, t, "modifica", campi=rest)
        n, warn = {**t, **ch}, []
        if dates:
            await db.gantt_reminders.delete_many({"task_id": task_id})  # nuove date: i promemoria ripartono
            start = n.get("data_inizio") or n.get("scadenza")
            for d in await db.pipeline_tasks.find({"org_id": c["org"], "id": {"$in": n.get("dipendenze") or []}}, {"_id": 0, "titolo": 1, "scadenza": 1}).to_list(200):
                if start and d.get("scadenza") and d["scadenza"][:10] > start[:10]:
                    warn.append(f"Inizia prima della fine di «{d['titolo']}», da cui dipende")
            for d in await db.pipeline_tasks.find({"org_id": c["org"], "dipendenze": task_id}, {"_id": 0, "titolo": 1, "data_inizio": 1, "scadenza": 1}).to_list(200):
                ds = d.get("data_inizio") or d.get("scadenza")
                if n.get("scadenza") and ds and ds[:10] < n["scadenza"][:10]:
                    warn.append(f"«{d['titolo']}» dipende da questa attività ma inizia prima della sua scadenza")
        return {"ok": True, "warnings": warn}

    @r.post("/tasks/{task_id}/assign")
    async def task_assign(task_id: str, body: AssignIn, user: dict = Depends(adm)):
        c, t, ph = await _task(user, task_id, "assign")
        new = body.assignee_id or None
        t2 = {**t, "assignee_id": new}
        if new:
            uc = await _user_ctx(c["org"], new)
            m = next((x for x in await _members(c["org"]) if x["user_id"] == new), None)
            if not m:
                raise HTTPException(status_code=400, detail="Seleziona un account attivo dell'organizzazione")
            if not uc or not _sees(uc, t2, ph.get("name")) or not (uc["full"] or uc["g"]["status"]):
                # nessun permesso concesso in automatico: l'Amministratore li configura e ripete l'assegnazione
                raise HTTPException(status_code=409, detail={"code": "no_perm", "user_id": new, "name": m["name"], "gantt": m["gantt"],
                                                             "message": f"{m['name']} non ha i permessi Cronoprogramma necessari per vedere e aggiornare questa attività."})
        upd = {"assignee_id": new, "assigned_by": c["uid"], "assigned_at": now_iso(), "updated_at": now_iso()}
        if body.scadenza:
            if not _can(c, "deadlines", t, ph.get("name")):
                raise HTTPException(status_code=403, detail="Non hai il permesso di modificare le scadenze")
            upd.update({"scadenza": body.scadenza, "due_date_overridden": True})
        await db.pipeline_tasks.update_one({"org_id": c["org"], "id": task_id}, {"$set": upd})
        t2.update(upd)
        names = {m["user_id"]: m["name"] for m in await _members(c["org"])}
        await _hist(c, t, "assegnazione" if not t.get("assignee_id") else "cambio_collaboratore", da=names.get(t.get("assignee_id")), a=names.get(new), messaggio=body.message)
        if body.scadenza and body.scadenza != t.get("scadenza"):
            await _hist(c, t, "date", scadenza={"da": t.get("scadenza"), "a": body.scadenza})
        if new and (body.message or body.allegati):
            await db.gantt_messages.insert_one({"id": new_id(), "org_id": c["org"], "event_id": t["event_id"], "task_id": task_id, "user_id": c["uid"], "author": c["name"],
                                                "text": body.message or "", "allegati": body.allegati or [], "kind": "assign", "created_at": now_iso()})
        if new and new != t.get("assignee_id"):
            ev = await db.events.find_one({"org_id": c["org"], "id": t["event_id"]}, {"_id": 0, "nome": 1}) or {}
            lines = [f"Evento: {ev.get('nome')}", f"Area: {ph.get('name') or '—'}", f"Attività: {t['titolo']}", f"Collaboratore: {names.get(new)}",
                     f"Scadenza: {'/'.join(reversed(t2['scadenza'][:10].split('-')))}" if t2.get("scadenza") else "", f"Messaggio di {c['name']}: {body.message}" if body.message else ""]
            await _notify(c["org"], [new], t2, ph, ev, "assign", f"Nuova attività assegnata: «{t['titolo']}»", lines, c["uid"])
            await _notify(c["org"], [ph.get("referente_id")] if ph.get("referente_id") != new else [], t2, ph, ev, "assign_ref", f"Attività «{t['titolo']}» assegnata a {names.get(new)}", lines, c["uid"])
        return {"ok": True}

    @r.post("/tasks/{task_id}/status")
    async def task_status(task_id: str, body: StatusIn, user: dict = Depends(adm)):
        c, t, ph = await _task(user, task_id, "status")
        states = {s["key"]: s for s in (await _settings(c["org"]))["states"]}
        old = t.get("stato") or INITIAL
        if body.stato not in states:
            raise HTTPException(status_code=400, detail="Stato non valido")
        if body.stato == old:
            return {"ok": True, "changed": False}  # nessun cambio effettivo: nessuna notifica
        nxt = (states.get(old) or {}).get("next")
        if not c["full"] and nxt is not None and body.stato not in nxt:
            raise HTTPException(status_code=400, detail=f"Passaggio da «{(states.get(old) or {}).get('label', old)}» a «{states[body.stato]['label']}» non consentito")
        await db.pipeline_tasks.update_one({"org_id": c["org"], "id": task_id}, {"$set": {"stato": body.stato, "stato_at": now_iso(), "updated_at": now_iso()}})
        la, lb = (states.get(old) or {}).get("label", old), states[body.stato]["label"]
        action = "completamento" if body.stato == FINAL else "riapertura" if old == FINAL else "stato"
        await _hist(c, t, action, da=la, a=lb, messaggio=body.message)
        ev = await db.events.find_one({"org_id": c["org"], "id": t["event_id"]}, {"_id": 0, "nome": 1}) or {}
        names = {m["user_id"]: m["name"] for m in await _members(c["org"])}
        verb = f"ha completato l'attività «{t['titolo']}»" if body.stato == FINAL else f"ha iniziato l'attività «{t['titolo']}»" if old == INITIAL and body.stato != FINAL \
            else f"ha aggiornato lo stato dell'attività «{t['titolo']}» a {lb}"
        title = "Attività completata" if body.stato == FINAL else "Attività riaperta" if old == FINAL else "Attività iniziata" if old == INITIAL else f"Attività: {lb}"
        lines = [f"{c['name']} {verb}.", f"Evento: {ev.get('nome')}", f"Area: {ph.get('name') or '—'}", f"Collaboratore: {names.get(t.get('assignee_id')) or '—'}",
                 f"Stato precedente: {la}", f"Nuovo stato: {lb}", f"Aggiornamento: {_when()}", f"Messaggio: {body.message}" if body.message else ""]
        await _notify(c["org"], [ph.get("referente_id"), t.get("assignee_id")], {**t, "stato": body.stato}, ph, ev, "status", title, lines, c["uid"])
        return {"ok": True, "changed": True}

    @r.get("/tasks/{task_id}")
    async def task_get(task_id: str, user: dict = Depends(adm)):
        c, t, ph = await _task(user, task_id)
        q = {"org_id": c["org"], "task_id": task_id}
        await db.gantt_notifications.update_many({**q, "user_id": c["uid"], "read": False}, {"$set": {"read": True, "read_at": now_iso()}})
        names = {m["user_id"]: m["name"] for m in await _members(c["org"])}
        return {"task": _ser(t, {ph.get("id"): ph}, names, None), "messages": await db.gantt_messages.find(q, {"_id": 0}).sort("created_at", 1).to_list(2000),
                "history": await db.gantt_history.find(q, {"_id": 0}).sort("created_at", -1).to_list(2000),
                "can": {a: _can(c, a, t, ph.get("name")) for a in ("edit", "assign", "status", "comms", "deadlines")},
                "can_request": c["full"] or (ph.get("referente_id") == c["uid"] and c["g"]["comms"])}

    @r.post("/tasks/{task_id}/messages")
    async def task_message(task_id: str, body: MessageIn, user: dict = Depends(adm)):
        c, t, ph = await _task(user, task_id, "comms")
        req = body.kind == "request_update"
        if req and not (c["full"] or ph.get("referente_id") == c["uid"]):
            raise deny
        text = (body.text or "").strip() or ("Richiesta di aggiornamento sull'attività." if req else "")
        if not text and not body.allegati:
            raise HTTPException(status_code=400, detail="Scrivi un messaggio o allega un documento")
        await db.gantt_messages.insert_one({"id": new_id(), "org_id": c["org"], "event_id": t["event_id"], "task_id": task_id, "user_id": c["uid"], "author": c["name"],
                                            "text": text, "allegati": body.allegati or [], "kind": "request_update" if req else "message", "created_at": now_iso()})
        await _hist(c, t, "richiesta_aggiornamento" if req else "comunicazione", allegati=len(body.allegati or []))
        ev = await db.events.find_one({"org_id": c["org"], "id": t["event_id"]}, {"_id": 0, "nome": 1}) or {}
        to = [ph.get("referente_id"), t.get("assigned_by")] if c["uid"] == t.get("assignee_id") else [t.get("assignee_id"), ph.get("referente_id")]
        await _notify(c["org"], to, t, ph, ev, "message", f"{'Richiesta di aggiornamento' if req else 'Nuovo messaggio'}: «{t['titolo']}»",
                      [f"{c['name']}: {text}", f"Evento: {ev.get('nome')}", f"Area: {ph.get('name') or '—'}"], c["uid"])
        return {"ok": True}

    # ---------------- modelli ----------------
    def _off(d, ref):
        return (date.fromisoformat(d[:10]) - ref).days if d and ref else None

    @r.get("/templates")
    async def templates(user: dict = Depends(adm)):
        c = await _ctx(user)
        if not c["full"]:
            raise deny
        return [{"id": x["id"], "name": x["name"], "created_at": x["created_at"], "fasi": len(x["phases"]), "attivita": len(x["tasks"])}
                for x in await db.gantt_templates.find({"org_id": c["org"], "archived": {"$ne": True}}, {"_id": 0}).sort("created_at", -1).to_list(200)]

    @r.post("/events/{event_id}/templates")
    async def template_save(event_id: str, body: dict, user: dict = Depends(adm)):
        c = await _ctx(user)
        if not c["full"] or not (body.get("name") or "").strip():
            raise deny if not c["full"] else HTTPException(status_code=400, detail="Nome del modello obbligatorio")
        ev = await _event(c, event_id)
        ref = date.fromisoformat(ev["data_inizio"][:10]) if ev.get("data_inizio") else None
        phases = await _phases(c["org"], event_id)
        tasks = await db.pipeline_tasks.find({"org_id": c["org"], "event_id": event_id}, {"_id": 0}).to_list(5000)
        doc = {"id": new_id(), "org_id": c["org"], "name": body["name"].strip(), "created_by": c["uid"], "created_at": now_iso(),
               "states": (await _settings(c["org"]))["states"],
               "phases": [{k: p.get(k) for k in ("name", "descrizione", "colore", "order")} for p in phases.values() if not p.get("archived")],
               # niente comunicazioni, allegati, stati, assegnazioni o permessi
               "tasks": [{"ref": t["id"], "titolo": t["titolo"], "descrizione": t.get("descrizione"), "fase": (phases.get(t.get("categoria_id")) or {}).get("name"),
                          "priorita": t.get("priorita") or "normale", "off_start": _off(t.get("data_inizio"), ref), "off_end": _off(t.get("scadenza"), ref),
                          "durata": (_off(t.get("scadenza"), date.fromisoformat(t["data_inizio"][:10])) if t.get("data_inizio") and t.get("scadenza") else None),
                          "parent": t.get("parent_id"), "deps": t.get("dipendenze") or []} for t in tasks]}
        await db.gantt_templates.insert_one(dict(doc))
        return {"id": doc["id"], "fasi": len(doc["phases"]), "attivita": len(doc["tasks"])}

    @r.post("/events/{event_id}/templates/{tpl_id}/apply")
    async def template_apply(event_id: str, tpl_id: str, user: dict = Depends(adm)):
        c = await _ctx(user)
        if not c["full"]:
            raise deny
        ev = await _event(c, event_id)
        tpl = await db.gantt_templates.find_one({"org_id": c["org"], "id": tpl_id}, {"_id": 0})
        if not tpl:
            raise nf
        ref = date.fromisoformat(ev["data_inizio"][:10]) if ev.get("data_inizio") else None
        await _add_phases(c["org"], event_id, tpl["phases"])
        by_name = {p["name"].strip().lower(): p["id"] for p in (await _phases(c["org"], event_id)).values()}
        ids = {x["ref"]: new_id() for x in tpl["tasks"]}
        d = lambda o: (ref + timedelta(days=o)).isoformat() if ref and o is not None else None  # noqa: E731
        for x in tpl["tasks"]:
            t = {"id": ids[x["ref"]], "org_id": c["org"], "event_id": event_id, "titolo": x["titolo"], "descrizione": x.get("descrizione"),
                 "categoria_id": by_name.get((x.get("fase") or "").strip().lower()), "priorita": x.get("priorita") or "normale", "stato": INITIAL,
                 "data_inizio": d(x.get("off_start")), "scadenza": d(x.get("off_end")), "parent_id": ids.get(x.get("parent")),
                 "dipendenze": [ids[k] for k in x.get("deps") or [] if k in ids], "created_by": c["uid"], "created_at": now_iso(), "updated_at": now_iso()}
            await db.pipeline_tasks.insert_one(dict(t))
            await _hist(c, t, "creazione", titolo=t["titolo"], modello=tpl["name"])
        return {"ok": True, "attivita": len(ids)}

    # ---------------- esportazioni ----------------
    @r.get("/events/{event_id}/export")
    async def export(event_id: str, format: str = "xlsx", kind: str = "gantt", fase: str = "", stato: str = "", assignee: str = "", user: dict = Depends(adm)):
        c = await _ctx(user)
        if not _can(c, "export"):
            raise deny
        ev = await _event(c, event_id)
        tasks, phases = await _visible(c, [event_id])
        tasks = [t for t in tasks if (not fase or t.get("categoria_id") == fase) and (not stato or t["stato"] == stato) and (not assignee or t.get("assignee_id") == assignee)]
        states = (await _settings(c["org"]))["states"]
        if format == "json":
            return {"tasks": tasks}
        data, mime, ext = gantt_export.render(ev, tasks, list(phases.values()), states, format, kind)
        return Response(content=data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="gantt_{kind}.{ext}"'})

    # ---------------- promemoria ----------------
    async def tick() -> dict:
        today, sent = datetime.now(timezone.utc).date(), 0
        for s in await db.gantt_settings.find({}, {"_id": 0}).to_list(5000) + [{"org_id": o} for o in await db.pipeline_tasks.distinct("org_id", {"assignee_id": {"$ne": None}})
                                                                               if not await db.gantt_settings.find_one({"org_id": o}, {"_id": 1})]:
            org, rem = s["org_id"], {**DEFAULT_REM, **(s.get("reminders") or {})}
            admins = [m["user_id"] for m in await _members(org) if m["role"] in FULL] if rem["to_admins"] else []
            for t in await db.pipeline_tasks.find({"org_id": org, "stato": {"$ne": FINAL}, "assignee_id": {"$nin": [None, ""]}}, {"_id": 0}).to_list(20000):
                due = date.fromisoformat(t["scadenza"][:10]) if t.get("scadenza") else None
                upd = datetime.fromisoformat((t.get("stato_at") or t.get("assigned_at") or t["updated_at"]).replace("Z", "+00:00")).date()
                week = today.strftime("%G-%V")
                kind = ("scaduta", week, "Attività scaduta") if rem["overdue"] and due and due < today else \
                    ("in_scadenza", str(due), "Attività in scadenza") if rem["due_days"] and due and 0 <= (due - today).days <= rem["due_days"] else \
                    ("non_iniziata", week, "Attività non ancora iniziata") if rem["not_started_days"] and (t.get("stato") or INITIAL) == INITIAL and (today - upd).days >= rem["not_started_days"] else \
                    ("senza_aggiornamenti", week, "Attività senza aggiornamenti") if rem["stale_days"] and (today - upd).days >= rem["stale_days"] else None
                if not kind:
                    continue
                key = f"{t['id']}:{kind[0]}:{kind[1]}"
                if await db.gantt_reminders.find_one({"key": key}, {"_id": 1}):
                    continue  # già inviato: nessun duplicato
                await db.gantt_reminders.insert_one({"key": key, "org_id": org, "task_id": t["id"], "created_at": now_iso()})
                ph = await db.pipeline_categories.find_one({"org_id": org, "id": t.get("categoria_id")}, {"_id": 0}) or {}
                ev = await db.events.find_one({"org_id": org, "id": t["event_id"]}, {"_id": 0, "nome": 1}) or {}
                to = ([t["assignee_id"]] if rem["to_assignee"] else []) + ([ph.get("referente_id")] if rem["to_referente"] else []) + admins
                await _notify(org, to, t, ph, ev, "reminder", f"{kind[2]}: «{t['titolo']}»",
                              [f"Evento: {ev.get('nome')}", f"Area: {ph.get('name') or '—'}", f"Scadenza: {due.strftime('%d/%m/%Y')}" if due else ""])
                sent += 1
        return {"sent": sent}

    return {"router": r, "tick": tick, "ctx": _ctx, "visible": _visible, "notify": _notify}
