"""Dashboard operativa: sei widget calcolati sul server per l'organizzazione attiva, nel rispetto dei permessi.
Le attività arrivano dalla stessa fonte del Cronoprogramma (gantt._visible). Preferenze per utente + organizzazione."""
from datetime import datetime, timedelta, date
from fastapi import APIRouter, Depends
import incarichi

WIDGETS = [("summary", 12), ("readiness", 7), ("donut", 5), ("crono", 12), ("staff", 6), ("deadlines", 6)]
W = dict(WIDGETS)
CLOSED = ("concluso", "archiviato")
FINAL, INITIAL = "completata", "da_fare"


def classify(t: dict) -> str:
    """Categorie mutuamente esclusive; gli stati personalizzati (né iniziale né conclusivo) valgono «in corso»."""
    return "completate" if t["stato"] == FINAL else "in_ritardo" if t["late"] else "da_iniziare" if t["stato"] == INITIAL else "in_corso"


def norm_prefs(raw: dict) -> dict:
    raw = raw or {}
    seen, layout = set(), []
    for x in raw.get("layout") or []:
        if isinstance(x, dict) and x.get("id") in W and x["id"] not in seen:  # widget non più esistenti: scartati
            seen.add(x["id"])
            layout.append({"id": x["id"], "w": max(4, min(12, int(x.get("w") or W[x["id"]]))), "hidden": bool(x.get("hidden"))})
    layout += [{"id": k, "w": w, "hidden": False} for k, w in WIDGETS if k not in seen]  # widget nuovi: aggiunti in coda
    c = raw.get("crono") or {}
    return {"v": 1, "layout": layout, "events": [str(e) for e in raw["events"]][:200] if isinstance(raw.get("events"), list) else None,
            "include_closed": bool(raw.get("include_closed")), "deadlines_mine": bool(raw.get("deadlines_mine")),
            "crono": {"view": c.get("view") if c.get("view") in ("gantt", "elenco", "kanban") else "gantt",
                      "zoom": c.get("zoom") if c.get("zoom") in ("giorno", "settimana", "mese", "anno") else "settimana",
                      "group": c.get("group") if c.get("group") in ("area", "evento") else "area"}}


def build(deps: dict) -> dict:
    db, adm, G, tz = deps["db"], deps["adm"], deps["gantt"], deps["tz"]
    r = APIRouter(prefix="/api/home-dashboard")

    async def _prefs(user):
        d = await db.dashboard_prefs.find_one({"user_id": user["user_id"], "org_id": user["org_id"]}, {"_id": 0})
        return norm_prefs((d or {}).get("prefs"))

    @r.put("/prefs")
    async def put_prefs(body: dict, user: dict = Depends(adm)):
        p = norm_prefs({**(await _prefs(user)), **{k: body[k] for k in ("layout", "events", "include_closed", "deadlines_mine", "crono") if k in body}})
        if body.get("reset"):
            p = norm_prefs({})
        await db.dashboard_prefs.update_one({"user_id": user["user_id"], "org_id": user["org_id"]}, {"$set": {"prefs": p, "updated_at": deps["now_iso"]()}}, upsert=True)
        return p

    @r.get("")
    async def dashboard(events: str = "", include_closed: bool = False, user: dict = Depends(adm)):
        org, uid = user["org_id"], user["user_id"]
        full = user.get("org_role") in ("superadmin", "admin_org", "user")
        sec = (user.get("perm") or {}).get("sections") or {}
        try:
            c = await G["ctx"](user)
        except Exception:
            c = None  # nessun accesso al Cronoprogramma: niente widget né conteggi sulle attività
        ev_ids = (user.get("perm") or {}).get("event_ids")
        evs = await db.events.find({"org_id": org, **({"id": {"$in": ev_ids}} if ev_ids is not None else {})},
                                   {"_id": 0, "id": 1, "nome": 1, "data_inizio": 1, "data_fine": 1, "stato": 1, "logo_url": 1, "data_inizio_allestimento": 1}).sort("data_inizio", 1).to_list(3000)
        for e in evs:
            e["closed"] = e.get("stato") in CLOSED
        want = [x for x in events.split(",") if x]
        sel = [e for e in evs if (e["id"] in want if want else (include_closed or not e["closed"]))]
        ids = [e["id"] for e in sel]
        today = datetime.now(tz).date()
        allowed = ["summary", "readiness"] + (["donut", "crono"] if c else []) + (["staff"] if full or "view" in sec.get("staff", []) else []) + (["deadlines"] if c or full else [])
        out = {"events": evs, "selected": ids, "allowed": allowed, "full": full, "updated_at": deps["now_iso"](), "widgets": {}}
        tasks, links, fus = [], [], []
        if c:
            tasks, _ = await G["visible"](c, ids)
        if "staff" in allowed:
            links = await db.staff.find({"org_id": org, "evento_id": {"$in": ids}}, {"_id": 0}).to_list(50000)
        if full:
            fus = await db.followups.find({"org_id": org, "stato": {"$ne": "completato"}, "scadenza": {"$nin": [None, ""]},
                                           "$or": [{"evento_id": {"$in": ids}}, {"evento_id": {"$in": [None, ""]}}]}, {"_id": 0}).to_list(2000)
        gt = await deps["groups"]["totals"](org, ids) if "staff" in allowed and ids else {"volontari_gruppi": 0, "in_attesa": 0, "team": {}, "gruppi": 0, "team_detail": {}}
        cls = {k: 0 for k in ("completate", "in_corso", "da_iniziare", "in_ritardo")}
        for t in tasks:
            cls[classify(t)] += 1
        names = {e["id"]: e["nome"] for e in evs}

        def w_summary():
            cat = lambda k: len({x["persona_id"] for x in links if x.get("categoria") == k})  # noqa: E731
            soon = (today + timedelta(days=7)).isoformat()
            return {"eventi": len([e for e in sel if not e["closed"]]), "staff": cat("staff") if "staff" in allowed else None, "volontari": cat("volontario") + gt["volontari_gruppi"] if "staff" in allowed else None,
                    "attivita": len(tasks) if c else None, **({k: v for k, v in cls.items()} if c else {}),
                    "followup": sum(1 for f in fus if f["scadenza"][:10] <= soon) if full else None}

        def w_readiness():
            rows = []
            for e in sel:
                ts = [t for t in tasks if t["event_id"] == e["id"]]
                done = sum(1 for t in ts if t["stato"] == FINAL)
                try:
                    days = (date.fromisoformat(e["data_inizio"][:10]) - today).days if e.get("data_inizio") else None
                except ValueError:
                    days = None
                rows.append({"id": e["id"], "nome": e["nome"], "data": e.get("data_inizio"), "logo": bool(e.get("logo_url")), "giorni": days if days is not None and days >= 0 else None,
                             "concluso": e["closed"] or (days is not None and days < 0), "totale": len(ts) if c else None, "completate": done,
                             "in_ritardo": sum(1 for t in ts if t["late"]), "percent": round(done / len(ts) * 100) if ts else None})
            return rows

        def w_donut():
            tot = len(tasks)
            return {"totale": tot, "categorie": [{"key": k, "n": v, "percent": round(v / tot * 100) if tot else 0} for k, v in cls.items()]}

        async def w_staff():
            per = {}
            for x in links:
                p = per.setdefault(x["persona_id"], {"cat": set(), "teams": set()})
                p["cat"].add(x.get("categoria") or "da_classificare")
                p["teams"] |= {(x["evento_id"], t) for t in incarichi.team_ids(x)}
            cl = {k: v for k, v in per.items() if v["cat"] & {"staff", "volontario"}}
            teams = await db.teams.find({"org_id": org, "evento_id": {"$in": ids}}, {"_id": 0, "id": 1, "nome": 1, "evento_id": 1}).sort("nome", 1).to_list(2000)
            need = {}
            for n in await db.coverage_team_needs.find({"org_id": org, "evento_id": {"$in": ids}}, {"_id": 0}).to_list(50000):
                need[n["team_id"]] = max(need.get(n["team_id"], 0), int(n.get("needed") or 0))
            rows = []
            for t in teams:
                gq = gt["team"].get(t["id"], 0)
                a = len({x["persona_id"] for x in links if x["evento_id"] == t["evento_id"] and t["id"] in incarichi.team_ids(x)}) + gq
                nd = need.get(t["id"]) or None
                td = (gt.get("team_detail") or {}).get(t["id"])
                if not nd and td and td["richiesti"]:  # fabbisogno volontari del Team: stesso conteggio dell'elenco Team
                    a, nd = td["volontari"], td["richiesti"]
                rows.append({"id": t["id"], "nome": t["nome"], "evento_id": t["evento_id"], "evento": names.get(t["evento_id"]), "assegnate": a, "gruppi": gq, "necessarie": nd,
                             "mancanti": max(nd - a, 0) if nd else None, "esubero": max(a - nd, 0) if nd else None, "percent": round(a / nd * 100) if nd else None})
            n_staff, n_vol = sum(1 for v in cl.values() if "staff" in v["cat"]), sum(1 for v in cl.values() if "volontario" in v["cat"] and "staff" not in v["cat"])
            return {"staff": n_staff, "volontari": n_vol, "volontari_gruppi": gt["volontari_gruppi"], "totale_volontari": n_vol + gt["volontari_gruppi"],
                    "totale_persone": n_staff + n_vol + gt["volontari_gruppi"], "gruppi_in_attesa": gt["in_attesa"], "gruppi": gt["gruppi"],
                    "adesioni": sum(1 for v in per.values() if not v["cat"] & {"staff", "volontario"}), "assegnate": sum(1 for v in cl.values() if v["teams"]),
                    "da_assegnare": sum(1 for v in cl.values() if not v["teams"]), "da_coprire": sum(1 for x in rows if x["mancanti"]), "postazioni": rows}

        def w_deadlines():
            lim = (today + timedelta(days=30)).isoformat()
            it = [{"tipo": "attivita", "id": t["id"], "titolo": t["titolo"], "event_id": t["event_id"], "evento": names.get(t["event_id"]), "scadenza": t["scadenza"][:10],
                   "assignee": t.get("assignee"), "mine": t.get("assignee_id") == uid, "priorita": t.get("priorita"), "stato": t["stato"]}
                  for t in tasks if t["stato"] != FINAL and t.get("scadenza") and t["scadenza"][:10] <= lim]
            it += [{"tipo": "followup", "id": f["id"], "titolo": f["titolo"], "event_id": f.get("evento_id"), "evento": names.get(f.get("evento_id")), "scadenza": f["scadenza"][:10],
                    "assignee": None, "mine": False, "priorita": f.get("priorita"), "stato": f.get("stato"), "azienda_id": f.get("azienda_id")} for f in fus if f["scadenza"][:10] <= lim]
            t0, t1, t7 = today.isoformat(), (today + timedelta(days=1)).isoformat(), (today + timedelta(days=7)).isoformat()
            for x in it:
                d = x["scadenza"]
                x["gruppo"] = "ritardo" if d < t0 else "oggi" if d == t0 else "domani" if d == t1 else "sette" if d <= t7 else "trenta"
            return sorted(it, key=lambda x: x["scadenza"])

        for k, fn in (("summary", w_summary), ("readiness", w_readiness), ("donut", w_donut), ("staff", w_staff), ("deadlines", w_deadlines)):
            if k not in allowed:
                continue
            try:  # un widget in errore non blocca gli altri
                v = fn()
                out["widgets"][k] = await v if hasattr(v, "__await__") else v
            except Exception as e:
                deps["logger"].error(f"dashboard widget {k}: {e}")
                out["widgets"][k] = {"error": True}
        p = await _prefs(user)
        out["prefs"] = p
        return out

    return {"router": r}
