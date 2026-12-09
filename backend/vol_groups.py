"""Gestione collettiva dei gruppi di volontari: quantità per evento sui Gruppi di appartenenza esistenti (nessuna anagrafica fittizia)."""
import io
import uuid
from datetime import datetime, timezone
from html import escape
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

import email_utils
import incarichi

CATS = {"staff", "collaboratore", "volontario"}
RINUNCIA = {"rinunciato", "non_disponibile"}
FX = {"mattina": "Mattina", "pomeriggio": "Pomeriggio"}
GG = ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"]


class SlotIn(BaseModel):
    date: str
    fascia: str
    n: int = Field(ge=0, le=100000)


class AsgIn(BaseModel):
    id: Optional[str] = None
    team_id: Optional[str] = None
    ruolo: Optional[str] = Field(default=None, max_length=120)
    date: Optional[str] = None
    fascia: Optional[str] = None
    n: int = Field(ge=1, le=100000)
    note: Optional[str] = Field(default=None, max_length=500)


class GroupIn(BaseModel):
    evento_id: str
    nome: str = Field(min_length=1, max_length=80)
    capogruppo_id: Optional[str] = None
    capogruppo_incluso: bool = True
    disponibili: int = Field(default=0, ge=0, le=100000)
    confermati: int = Field(default=0, ge=0, le=100000)
    disponibilita: List[SlotIn] = []
    assegnazioni: List[AsgIn] = []
    note: Optional[str] = Field(default=None, max_length=2000)
    istruzioni: Optional[str] = Field(default=None, max_length=4000)


class SendIn(BaseModel):
    messaggio: Optional[str] = Field(default=None, max_length=4000)


def _day(iso: str) -> str:
    try:
        d = datetime.strptime(iso[:10], "%Y-%m-%d")
        return f"{GG[d.weekday()]} {d.strftime('%d/%m/%Y')}"
    except (TypeError, ValueError):
        return iso or ""


def build(db, deps: dict) -> dict:
    r = APIRouter(prefix="/api/staff/vol-groups")
    adm, avail_days = deps["require_admin"], deps["avail_days"]
    now = lambda: datetime.now(timezone.utc).isoformat()  # noqa: E731

    async def compute(org: str, eids: list, nome: Optional[str] = None) -> list:
        """Gruppi con quantità collettive e nominativi già scalati (nessun doppio conteggio)."""
        q = {"org_id": org, "evento_id": {"$in": eids}}
        if nome:
            q["nome"] = nome
        gs = await db.volunteer_groups.find(q, {"_id": 0}).sort("nome", 1).to_list(5000)
        if not gs:
            return []
        links = await db.staff.find({"org_id": org, "evento_id": {"$in": list({g["evento_id"] for g in gs})}}, {"_id": 0}).to_list(100000)
        links = [x for x in links if x.get("categoria") in CATS and x.get("stato") not in RINUNCIA and x.get("persona_id")]
        capi = [g["capogruppo_id"] for g in gs if g.get("capogruppo_id")]
        pm = {p["id"]: p for p in await db.persons.find({"org_id": org, "archiviato": {"$ne": True}, "$or": [{"gruppo_appartenenza": {"$in": list({g["nome"] for g in gs})}}, {"id": {"$in": capi}}]},
                                                        {"_id": 0, "id": 1, "nome": 1, "cognome": 1, "cellulare": 1, "telefono": 1, "email": 1, "gruppo_appartenenza": 1}).to_list(50000)}
        for g in gs:
            ev_l = [x for x in links if x["evento_id"] == g["evento_id"]]
            vol = {x["persona_id"] for x in ev_l if x["categoria"] == "volontario"}
            named = {pid for pid in vol if (pm.get(pid) or {}).get("gruppo_appartenenza") == g["nome"]}
            capo = pm.get(g.get("capogruppo_id"))
            if capo and capo["id"] in {x["persona_id"] for x in ev_l}:
                named.add(capo["id"])
            in_team = {}  # nominativi del gruppo effettivamente assegnati a ogni Team di questo evento
            for x in ev_l:
                if x["persona_id"] in named:
                    for tid in incarichi.team_ids(x):
                        in_team.setdefault(tid, set()).add(x["persona_id"])
            g["nominativi_team"] = {tid: sorted(v) for tid, v in in_team.items()}
            extra = 1 if capo and not g.get("capogruppo_incluso", True) else 0
            tot = int(g.get("confermati") or 0) + extra
            g["capogruppo"] = {"id": capo["id"], "nome": capo.get("nome") or "", "cognome": capo.get("cognome") or "", "cellulare": capo.get("cellulare") or capo.get("telefono") or "", "email": capo.get("email") or ""} if capo else None
            g.update({"nominativi": len(named), "nominativi_ids": sorted(named), "totale": tot, "senza_nominativo": max(0, tot - len(named)), "capogruppo_extra": extra,
                      "in_attesa": max(0, int(g.get("disponibili") or 0) - int(g.get("confermati") or 0)), "warnings": _warnings(g),
                      "nominativi_eccedenza": max(0, len(named) - tot)})
            g["team_eccedenze"] = [{"team_id": tid, "assegnati": q, "nominativi": len(in_team.get(tid, ())), "eccedenza": len(in_team.get(tid, ())) - q}
                                   for tid, q in team_asg(g).items() if len(in_team.get(tid, ())) > q]
        return gs

    def _warnings(g: dict) -> list:
        av = {(s["date"], s["fascia"]): int(s["n"]) for s in g.get("disponibilita") or []}
        gen = sum(int(a["n"]) for a in g.get("assegnazioni") or [] if not (a.get("date") and a.get("fascia")))
        spec = {}
        for a in g.get("assegnazioni") or []:
            if a.get("date") and a.get("fascia"):
                spec[(a["date"], a["fascia"])] = spec.get((a["date"], a["fascia"]), 0) + int(a["n"])
        out = []
        for k in sorted(set(av) | set(spec)):
            cap = av.get(k, 0) if av else int(g.get("disponibili") or 0)
            used = spec.get(k, 0) + gen
            if used > cap:
                out.append({"date": k[0], "fascia": k[1], "assegnati": used, "disponibili": cap, "testo": f"{_day(k[0])} · {FX.get(k[1], k[1])}: assegnati {used}, disponibili {cap}"})
        if not (set(av) | set(spec)) and gen > int(g.get("disponibili") or 0):
            out.append({"date": None, "fascia": None, "assegnati": gen, "disponibili": int(g.get("disponibili") or 0), "testo": f"Assegnati {gen}, disponibili {g.get('disponibili') or 0}"})
        return out

    def team_asg(g: dict) -> dict:
        """Quantità collettiva assegnata a ogni Team: il massimo tra le fasce (giornate e fasce diverse non si sommano)."""
        per = {}
        for a in g.get("assegnazioni") or []:
            if a.get("team_id"):
                k = (a["team_id"], a.get("date") or "", a.get("fascia") or "")
                per[k] = per.get(k, 0) + int(a["n"])
        best = {}
        for (tid, d, f), n in per.items():
            best[tid] = max(best.get(tid, 0), n + (per.get((tid, "", ""), 0) if (d or f) else 0))
        return best

    def slot_qty(g: dict, date_: str, fascia: str, team_id: Optional[str] = None, ruolo: Optional[str] = None, named_here: int = 0) -> int:
        """Volontari senza nominativo del gruppo in un giorno/fascia: disponibili, oppure assegnati a un Team/qualifica.
        Le assegnazioni «Tutto l'evento» valgono solo nelle fasce in cui il gruppo ha dichiarato disponibilità; named_here = nominativi già contati lì."""
        av = next((int(s["n"]) for s in g.get("disponibilita") or [] if s["date"] == date_ and s["fascia"] == fascia), 0)
        if team_id or ruolo:
            n = sum(int(a["n"]) for a in g.get("assegnazioni") or [] if (not team_id or a.get("team_id") == team_id) and (not ruolo or a.get("ruolo") == ruolo)
                    and ((a.get("date") == date_ and a.get("fascia") == fascia) or (av and not (a.get("date") and a.get("fascia")))))
            return max(0, n - named_here)
        return max(0, av - g["nominativi"])

    def team_qty(gs: list) -> dict:
        """Volontari SENZA nominativo per Team: quantità collettiva meno i nominativi del gruppo già assegnati a quel Team."""
        out = {}
        for g in gs:
            for tid, q in team_asg(g).items():
                n = max(0, q - len((g.get("nominativi_team") or {}).get(tid, ())))
                if n:
                    out[tid] = out.get(tid, 0) + n
        return out

    async def team_detail(org: str, eids: list, gs: Optional[list] = None) -> dict:
        """Conteggio condiviso delle persone di ogni Team: Staff e Volontari nominativi + volontari senza nominativo dei gruppi."""
        gs = await compute(org, eids) if gs is None else gs
        teams = await db.teams.find({"org_id": org, "evento_id": {"$in": eids}}, {"_id": 0, "id": 1, "nome": 1, "evento_id": 1, "responsabile_id": 1, "volontari_richiesti": 1}).to_list(5000)
        links = [x for x in await db.staff.find({"org_id": org, "evento_id": {"$in": eids}}, {"_id": 0}).to_list(100000) if x.get("persona_id")]
        ids = {x["persona_id"] for x in links} | {t["responsabile_id"] for t in teams if t.get("responsabile_id")} | {g["capogruppo_id"] for g in gs if g.get("capogruppo_id")}
        pn = {p["id"]: f"{p.get('cognome') or ''} {p.get('nome') or ''}".strip() for p in await db.persons.find({"org_id": org, "id": {"$in": list(ids)}}, {"_id": 0, "id": 1, "nome": 1, "cognome": 1}).to_list(100000)}
        names = lambda st: sorted((pn.get(i) or "Senza nome" for i in st), key=str.lower)  # noqa: E731
        out = {}
        for t in teams:
            mine = [x for x in links if x["evento_id"] == t["evento_id"] and t["id"] in incarichi.team_ids(x)]
            staff = {x["persona_id"] for x in mine if x.get("categoria") != "volontario"}
            vol_all = {x["persona_id"] for x in mine if x.get("categoria") == "volontario"}
            vol = {x["persona_id"] for x in mine if x.get("categoria") == "volontario" and x.get("stato") not in RINUNCIA}
            if t.get("responsabile_id") and t["responsabile_id"] not in vol_all:
                staff.add(t["responsabile_id"])
            rows = []
            for g in gs:
                q = team_asg(g).get(t["id"]) if g["evento_id"] == t["evento_id"] else None
                if not q:
                    continue
                nm = (g.get("nominativi_team") or {}).get(t["id"], [])
                capo = g.get("capogruppo")
                rows.append({"nome": g["nome"], "assegnati": q, "nominativi": len(nm), "senza_nominativo": max(0, q - len(nm)), "eccedenza": max(0, len(nm) - q),
                             "capogruppo": f"{capo['cognome']} {capo['nome']}".strip() if capo else None, "capogruppo_nel_team": bool(capo and capo["id"] in nm), "capogruppo_incluso": g.get("capogruppo_incluso", True)})
            anon = sum(r_["senza_nominativo"] for r_ in rows)
            req, tot_vol = t.get("volontari_richiesti"), len(vol) + anon
            out[t["id"]] = {"staff": len(staff), "staff_nomi": names(staff), "volontari_nominativi": len(vol), "volontari_nomi": names(vol), "senza_nominativo": anon, "volontari": tot_vol,
                            "totale": len(staff) + tot_vol, "gruppi": rows, "richiesti": req, "mancanti": max(req - tot_vol, 0) if req is not None else None,
                            "esubero": max(tot_vol - req, 0) if req is not None else None, "percent": round(tot_vol / req * 100) if req else None}
        return out

    async def totals(org: str, eids: list, gs: Optional[list] = None) -> dict:
        gs = await compute(org, eids) if gs is None else gs
        links = await db.staff.find({"org_id": org, "evento_id": {"$in": eids}}, {"_id": 0, "persona_id": 1, "categoria": 1, "stato": 1}).to_list(100000)
        links = [x for x in links if x.get("categoria") in CATS and x.get("stato") not in RINUNCIA and x.get("persona_id")]
        staff = {x["persona_id"] for x in links if x["categoria"] != "volontario"}
        vol = {x["persona_id"] for x in links if x["categoria"] == "volontario"} - staff
        vg = sum(g["senza_nominativo"] for g in gs)
        return {"staff": len(staff), "volontari_individuali": len(vol), "volontari_gruppi": vg, "totale_volontari": len(vol) + vg, "totale_persone": len(staff) + len(vol) + vg,
                "in_attesa": sum(g["in_attesa"] for g in gs), "gruppi": len(gs), "team": team_qty(gs), "team_detail": await team_detail(org, eids, gs)}

    async def _event(org: str, eid: str) -> dict:
        ev = await db.events.find_one({"org_id": org, "id": eid}, {"_id": 0})
        if not ev:
            raise HTTPException(status_code=404, detail="Evento non trovato")
        return ev

    async def _names(org: str) -> list:
        st = await db.settings.find_one({"id": org}, {"_id": 0, "gruppi_appartenenza": 1}) or {}
        used = await db.persons.distinct("gruppo_appartenenza", {"org_id": org, "gruppo_appartenenza": {"$nin": [None, ""]}})
        return sorted(set(st.get("gruppi_appartenenza") or []) | set(used), key=str.lower)

    def _days(ev: dict) -> list:
        return [{"date": d["date"], "label": d.get("label"), "fase": d.get("fase"), "fasce": [{"id": f["id"], "label": FX.get(f["id"], f["id"]), "start": f.get("start"), "end": f.get("end")} for f in d.get("fasce") or []]} for d in avail_days(ev)]

    @r.get("")
    async def list_groups(evento_id: str, user: dict = Depends(adm)):
        org = user["org_id"]
        ev = await _event(org, evento_id)
        gs = await compute(org, [evento_id])
        teams = await db.teams.find({"org_id": org, "evento_id": evento_id}, {"_id": 0, "id": 1, "nome": 1}).sort("nome", 1).to_list(2000)
        return {"evento": {"id": ev["id"], "nome": ev.get("nome")}, "groups": gs, "names": await _names(org), "days": _days(ev), "teams": teams, "totals": await totals(org, [evento_id], gs)}

    @r.get("/summary")
    async def summary(evento_id: Optional[str] = None, user: dict = Depends(adm)):
        org = user["org_id"]
        eids = [evento_id] if evento_id else [e["id"] for e in await db.events.find({"org_id": org}, {"_id": 0, "id": 1}).to_list(5000)]
        return await totals(org, eids)

    @r.put("")
    async def save(body: GroupIn, user: dict = Depends(adm)):
        org = user["org_id"]
        ev = await _event(org, body.evento_id)
        if body.nome not in await _names(org):
            raise HTTPException(status_code=400, detail="Gruppo di appartenenza non presente nell'elenco dell'organizzazione")
        if body.confermati > body.disponibili:
            raise HTTPException(status_code=400, detail="I volontari confermati non possono superare quelli disponibili")
        if body.capogruppo_id and not await db.persons.find_one({"org_id": org, "id": body.capogruppo_id, "archiviato": {"$ne": True}}, {"_id": 1}):
            raise HTTPException(status_code=400, detail="Capogruppo non presente nell'anagrafica")
        valid = {(d["date"], f["id"]) for d in _days(ev) for f in d["fasce"]}
        tids = {t["id"] for t in await db.teams.find({"org_id": org, "evento_id": body.evento_id}, {"_id": 0, "id": 1}).to_list(2000)}
        slots = {}
        for s in body.disponibilita:
            if (s.date, s.fascia) not in valid:
                raise HTTPException(status_code=400, detail="Giorno o fascia oraria non previsti dall'evento")
            if s.n > body.disponibili:
                raise HTTPException(status_code=400, detail=f"{_day(s.date)} · {FX.get(s.fascia, s.fascia)}: la disponibilità supera i volontari disponibili del gruppo")
            if s.n:
                slots[(s.date, s.fascia)] = s.n
        asg = []
        for a in body.assegnazioni:
            if a.team_id and a.team_id not in tids:
                raise HTTPException(status_code=400, detail="Team non presente nell'evento")
            if bool(a.date) != bool(a.fascia) or (a.date and (a.date, a.fascia) not in valid):
                raise HTTPException(status_code=400, detail="Giorno o fascia oraria dell'assegnazione non validi")
            if not a.team_id and not (a.ruolo or "").strip():
                raise HTTPException(status_code=400, detail="Indica il Team oppure la qualifica/postazione dell'assegnazione")
            asg.append({"id": a.id or uuid.uuid4().hex[:10], "team_id": a.team_id or None, "ruolo": (a.ruolo or "").strip() or None, "date": a.date or None, "fascia": a.fascia or None, "n": a.n, "note": (a.note or "").strip() or None})
        doc = {"capogruppo_id": body.capogruppo_id or None, "capogruppo_incluso": body.capogruppo_incluso, "disponibili": body.disponibili, "confermati": body.confermati,
               "disponibilita": [{"date": d, "fascia": f, "n": n} for (d, f), n in sorted(slots.items())], "assegnazioni": asg, "note": (body.note or "").strip() or None,
               "istruzioni": (body.istruzioni or "").strip() or None, "updated_at": now(), "updated_by": user.get("email")}
        key = {"org_id": org, "evento_id": body.evento_id, "nome": body.nome}
        await db.volunteer_groups.update_one(key, {"$set": doc, "$setOnInsert": {"id": uuid.uuid4().hex[:12], "created_at": now()}}, upsert=True)
        await deps["audit"](user, "volunteer_group_saved", org_id=org, detail=f"{body.nome} · {ev.get('nome')} · confermati {body.confermati}/{body.disponibili}")
        return (await compute(org, [body.evento_id], body.nome))[0]

    # ---------------- Area personale del capogruppo ----------------
    async def led_by(org: str, pid: str, eid: Optional[str] = None) -> list:
        q = {"org_id": org, "capogruppo_id": pid}
        if eid:
            q["evento_id"] = eid
        return await db.volunteer_groups.find(q, {"_id": 0}).to_list(200)

    async def personal(org: str, pid: str, eid: str) -> list:
        """Schede dei gruppi di cui la persona è capogruppo: solo dati operativi, nessun dato di altri partecipanti."""
        mine = [g for g in await compute(org, [eid]) if g.get("capogruppo_id") == pid]
        if not mine:
            return []
        ev = await db.events.find_one({"org_id": org, "id": eid}, {"_id": 0}) or {}
        fx = {(d["date"], f["id"]): f for d in _days(ev) for f in d["fasce"]}
        teams = {t["id"]: t for t in await db.teams.find({"org_id": org, "evento_id": eid}, {"_id": 0}).to_list(2000)}
        lead = {p["id"]: p for p in await db.persons.find({"org_id": org, "id": {"$in": [t.get("responsabile_id") for t in teams.values() if t.get("responsabile_id")]}},
                                                          {"_id": 0, "id": 1, "nome": 1, "cognome": 1, "cellulare": 1, "telefono": 1}).to_list(500)}
        when = lambda d, f: {"giorno": _day(d) if d else "Tutto l'evento", "fascia": FX.get(f, "") if f else "", "dalle": (fx.get((d, f)) or {}).get("start"), "alle": (fx.get((d, f)) or {}).get("end")}  # noqa: E731
        out = []
        for g in mine:
            rows = []
            for a in sorted(g.get("assegnazioni") or [], key=lambda a: (a.get("date") or "9", a.get("fascia") or "", a.get("team_id") or "")):
                t = teams.get(a.get("team_id")) or {}
                lp = lead.get(t.get("responsabile_id"))
                rows.append({**when(a.get("date"), a.get("fascia")), "team": t.get("nome"), "postazione": a.get("ruolo"), "persone": a["n"], "luogo": t.get("luogo_operativo"), "ritrovo": t.get("punto_ritrovo"),
                             "note": a.get("note"), "responsabile": f"{lp.get('nome') or ''} {lp.get('cognome') or ''}".strip() if lp else None,
                             "responsabile_telefono": (lp.get("cellulare") or lp.get("telefono")) if lp and t.get("mostra_telefono") else None})
            out.append({"nome": g["nome"], "confermati": g["confermati"], "disponibili": g["disponibili"], "capogruppo_incluso": g.get("capogruppo_incluso", True),
                        "disponibilita": [{**when(s["date"], s["fascia"]), "persone": s["n"]} for s in g.get("disponibilita") or []], "assegnazioni": rows, "istruzioni": g.get("istruzioni")})
        return out

    # ---------------- Comunicazione al capogruppo ----------------
    async def _mail(org: str, g: dict, ev: dict, messaggio: Optional[str], url: str) -> tuple:
        card = next((c for c in await personal(org, g.get("capogruppo_id") or "", ev["id"]) if c["nome"] == g["nome"]), None)
        td = 'style="padding:7px 9px;border-bottom:1px solid #E2E8F0;font-size:13px;color:#0F172A;text-align:left;vertical-align:top"'
        th = 'style="padding:7px 9px;background:#F1F5F9;font-size:12px;color:#475569;text-align:left"'
        hrs = lambda x: f"{x['dalle']}–{x['alle']}" if x.get("dalle") and x.get("alle") else ""  # noqa: E731
        asg = "".join(f"<tr><td {td}>{escape(' · '.join(v for v in (x['team'], x['postazione']) if v) or '—')}</td><td {td}><b>{x['persone']}</b></td><td {td}>{escape(' '.join(v for v in (x['giorno'], x['fascia'], hrs(x)) if v))}</td>"
                      f"<td {td}>{escape(' · '.join(v for v in (x['ritrovo'], x['luogo'], x['note']) if v) or '—')}</td></tr>" for x in (card or {}).get("assegnazioni") or [])
        disp = "".join(f"<li>{escape(' '.join(v for v in (x['giorno'], x['fascia'], hrs(x)) if v))}: <b>{x['persone']}</b> volontari</li>" for x in (card or {}).get("disponibilita") or [])
        capo = g.get("capogruppo") or {}
        body = (f'<tr><td style="padding:26px 28px 8px;font-family:Arial,Helvetica,sans-serif;color:#0F172A">'
                f'<p style="margin:0 0 6px;font-size:13px;color:#64748B">{escape(ev.get("nome") or "")}</p>'
                f'<h1 style="margin:0 0 14px;font-size:20px">Gruppo {escape(g["nome"])}</h1>'
                f'<p style="margin:0 0 12px;font-size:14px;line-height:1.55">Ciao {escape(capo.get("nome") or "")}, ecco il riepilogo operativo del tuo gruppo.</p>'
                f'<p style="margin:0 0 14px;font-size:14px">Volontari confermati: <b>{g["confermati"]}</b></p>'
                + (f'<p style="margin:0 0 6px;font-size:13px;font-weight:bold">Disponibilità del gruppo</p><ul style="margin:0 0 14px;padding-left:18px;font-size:13px;line-height:1.6">{disp}</ul>' if disp else "")
                + (f'<p style="margin:0 0 6px;font-size:13px;font-weight:bold">Assegnazioni</p><table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="border-collapse:collapse;margin:0 0 14px">'
                   f'<tr><th {th}>Team / postazione</th><th {th}>Persone</th><th {th}>Giorno e orario</th><th {th}>Ritrovo e note</th></tr>{asg}</table>' if asg else "")
                + "".join(f'<p style="margin:0 0 6px;font-size:13px;font-weight:bold">{t}</p><p style="margin:0 0 14px;font-size:13px;line-height:1.55;white-space:pre-line">{escape(v)}</p>'
                          for t, v in (("Istruzioni", g.get("istruzioni")), ("Messaggio dell'organizzazione", messaggio)) if v)
                + f'<p style="margin:18px 0 8px"><a href="{url}" style="display:inline-block;background:#0ABAB5;color:#0F172A;font-weight:bold;font-size:14px;text-decoration:none;padding:11px 20px;border-radius:8px">Apri l\'area personale</a></p>'
                  '<p style="margin:0 0 18px;font-size:12px;color:#64748B">Nell\'area personale trovi sempre le informazioni aggiornate da condividere con i tuoi volontari.</p></td></tr>')
        return f"{ev.get('nome') or 'CRMEvent'} · Gruppo {g['nome']}: riepilogo operativo", email_utils._shell(body, logo_url=await deps["mail_logo"](org, ev), logo_alt=ev.get("nome") or "CRMEvent")

    async def _one(org: str, gid: str) -> tuple:
        raw = await db.volunteer_groups.find_one({"org_id": org, "id": gid}, {"_id": 0})
        if not raw:
            raise HTTPException(status_code=404, detail="Gruppo non trovato")
        return (await compute(org, [raw["evento_id"]], raw["nome"]))[0], await _event(org, raw["evento_id"])

    @r.get("/{gid}/email-preview")
    async def preview(gid: str, user: dict = Depends(adm)):
        g, ev = await _one(user["org_id"], gid)
        subject, html = await _mail(user["org_id"], g, ev, None, deps["access_url"])
        return {"subject": subject, "html": html, "to": (g.get("capogruppo") or {}).get("email") or None}

    @r.post("/{gid}/send")
    async def send(gid: str, body: SendIn, user: dict = Depends(adm)):
        org = user["org_id"]
        deps["can_invite"](user)
        g, ev = await _one(org, gid)
        capo = g.get("capogruppo")
        if not capo:
            raise HTTPException(status_code=400, detail="Seleziona prima il capogruppo")
        if not capo.get("email"):
            raise HTTPException(status_code=400, detail="Il capogruppo non ha un indirizzo email in anagrafica")
        url = await deps["portal_account"](user, capo["id"])
        subject, html = await _mail(org, g, ev, (body.messaggio or "").strip() or None, url)
        sent = True
        try:
            await email_utils.send_email(to=capo["email"], subject=subject, html=html)
        except Exception as e:  # noqa: BLE001
            deps["logger"].error(f"group email failed: {e}")
            sent = False
        if sent:
            await db.volunteer_groups.update_one({"org_id": org, "id": gid}, {"$set": {"last_comm_at": now(), "last_comm_by": user.get("name") or user.get("email")}, "$inc": {"comm_count": 1}})
        await deps["audit"](user, "volunteer_group_mail", org_id=org, target_email=capo["email"], detail=f"{g['nome']} · {ev.get('nome')}" + ("" if sent else " · email non inviata"))
        return {"ok": True, "email_sent": sent, "to": capo["email"]}

    # ---------------- Esportazione ----------------
    def sheets(wb, ev_names: dict, gs: list, tot: dict, team_names: dict):
        from openpyxl.styles import Font, PatternFill

        def sheet(title, head, rows, widths):
            ws = wb.create_sheet(title)
            ws.append(head)
            for c in ws[1]:
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = PatternFill("solid", fgColor="0ABAB5")
            for x in rows:
                ws.append(x)
            for i, w in enumerate(widths):
                ws.column_dimensions[chr(65 + i)].width = w
            return ws
        sheet("Riepilogo persone", ["Voce", "Numero"], [["Staff", tot["staff"]], ["Volontari individuali (con nominativo)", tot["volontari_individuali"]], ["Volontari dei gruppi (senza nominativo)", tot["volontari_gruppi"]],
                                                         ["Totale volontari", tot["totale_volontari"]], ["Totale persone", tot["totale_persone"]], ["Disponibili non ancora confermati (gruppi)", tot["in_attesa"]]], (44, 12))
        sheet("Team", ["Team", "Volontari richiesti", "Staff", "Volontari con nominativo", "Volontari senza nominativo (gruppi)", "Totale volontari assegnati", "Stato", "Gruppi di provenienza"],
              [[team_names.get(tid, ""), d["richiesti"] if d["richiesti"] is not None else "", d["staff"], d["volontari_nominativi"], d["senza_nominativo"], d["volontari"],
                "" if d["richiesti"] is None else f"{d['mancanti']} mancanti" if d["mancanti"] else f"{d['esubero']} in esubero" if d["esubero"] else "Copertura completa",
                " · ".join(f"{x['nome']}: {x['assegnati']} ({x['nominativi']} con nominativo)" for x in d["gruppi"])] for tid, d in sorted((tot.get("team_detail") or {}).items(), key=lambda kv: team_names.get(kv[0], "").lower())
               if tid in team_names], (36, 14, 10, 16, 20, 16, 22, 50))
        sheet("Gruppi", ["Evento", "Gruppo", "Capogruppo", "Cellulare", "Email", "Capogruppo compreso nel numero", "Disponibili", "Confermati", "Con nominativo", "Senza nominativo", "Disponibili non confermati", "Note"],
              [[ev_names.get(g["evento_id"], ""), g["nome"], f"{(g['capogruppo'] or {}).get('cognome', '')} {(g['capogruppo'] or {}).get('nome', '')}".strip(), (g["capogruppo"] or {}).get("cellulare", ""), (g["capogruppo"] or {}).get("email", ""),
                "Sì" if g.get("capogruppo_incluso", True) else "No (persona aggiuntiva)", g["disponibili"], g["confermati"], g["nominativi"], g["senza_nominativo"], g["in_attesa"], g.get("note") or ""] for g in gs],
              (24, 26, 24, 16, 28, 18, 12, 12, 14, 16, 16, 40))
        sheet("Disponibilità gruppi", ["Evento", "Gruppo", "Giorno", "Fascia", "Volontari disponibili"],
              [[ev_names.get(g["evento_id"], ""), g["nome"], _day(s["date"]), FX.get(s["fascia"], s["fascia"]), s["n"]] for g in gs for s in g.get("disponibilita") or []], (24, 26, 18, 14, 20))
        sheet("Assegnazioni gruppi", ["Evento", "Gruppo", "Team", "Qualifica / postazione", "Giorno", "Fascia", "Persone", "Note"],
              [[ev_names.get(g["evento_id"], ""), g["nome"], team_names.get(a.get("team_id"), ""), a.get("ruolo") or "", _day(a["date"]) if a.get("date") else "Tutto l'evento", FX.get(a.get("fascia"), "") if a.get("fascia") else "", a["n"], a.get("note") or ""]
               for g in gs for a in g.get("assegnazioni") or []], (24, 26, 22, 26, 18, 14, 10, 40))

    async def add_sheets(wb, org: str, eid: str):
        gs = await compute(org, [eid])
        ev = await db.events.find_one({"org_id": org, "id": eid}, {"_id": 0, "id": 1, "nome": 1}) or {}
        tn = {t["id"]: t.get("nome") or "" for t in await db.teams.find({"org_id": org, "evento_id": eid}, {"_id": 0, "id": 1, "nome": 1}).to_list(2000)}
        sheets(wb, {eid: ev.get("nome") or ""}, gs, await totals(org, [eid], gs), tn)

    async def sheets_for(org: str, eid: str):
        gs = await compute(org, [eid])
        ev = await db.events.find_one({"org_id": org, "id": eid}, {"_id": 0, "id": 1, "nome": 1}) or {}
        tn = {t["id"]: t.get("nome") or "" for t in await db.teams.find({"org_id": org, "evento_id": eid}, {"_id": 0, "id": 1, "nome": 1}).to_list(2000)}
        tot = await totals(org, [eid], gs)
        return lambda wb: sheets(wb, {eid: ev.get("nome") or ""}, gs, tot, tn)

    @r.get("/export")
    async def export(evento_id: str, user: dict = Depends(adm)):
        from openpyxl import Workbook
        org = user["org_id"]
        ev = await _event(org, evento_id)
        wb = Workbook()
        wb.remove(wb.active)
        await add_sheets(wb, org, evento_id)
        buf = io.BytesIO()
        wb.save(buf)
        name = "".join(c for c in (ev.get("nome") or "Evento") if c.isalnum())[:40] or "Evento"
        return Response(content=buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="CRMEvent_Gruppi_{name}.xlsx"'})

    return {"router": r, "compute": compute, "totals": totals, "slot_qty": slot_qty, "led_by": led_by, "personal": personal, "add_sheets": add_sheets, "sheets_for": sheets_for, "team_detail": team_detail, "team_qty": team_qty, "day": _day}
