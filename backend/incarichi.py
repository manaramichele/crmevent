"""Incarichi di una persona in un evento. Il record `staff` resta l'assegnazione principale (team_id, ruolo, orari);
`incarichi_extra` è la lista degli incarichi aggiuntivi (l'interfaccia ne gestisce uno, i dati ne supportano di più)."""
import re
import uuid
from datetime import date

from fastapi import HTTPException

_HM = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
ORD = ["Primo", "Secondo", "Terzo", "Quarto", "Quinto"]


def _min(s):
    m = _HM.match(str(s or "").strip())
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def clean_orari(lst) -> list:
    out = []
    for o in lst or []:
        d, a, b = str(o.get("data") or "")[:10], _min(o.get("dalle")), _min(o.get("alle"))
        if not d and a is None and b is None:
            continue
        try:
            date.fromisoformat(d)
        except ValueError:
            raise HTTPException(status_code=400, detail="Turno: indica il giorno")
        if a is None or b is None:
            raise HTTPException(status_code=400, detail="Turno: indica orario di inizio e di fine")
        if b <= a:
            raise HTTPException(status_code=400, detail="Turno: l'orario di fine deve essere successivo all'inizio")
        out.append({"data": d, "dalle": f"{a // 60:02d}:{a % 60:02d}", "alle": f"{b // 60:02d}:{b % 60:02d}"})
    return sorted(out, key=lambda o: (o["data"], o["dalle"]))


def clean(data: dict) -> None:
    """Normalizza orari e incarichi aggiuntivi prima del salvataggio."""
    if "orari" in data:
        data["orari"] = clean_orari(data["orari"])
    if "incarichi_extra" in data:
        data["incarichi_extra"] = [{"id": x.get("id") or uuid.uuid4().hex[:10], "team_id": x.get("team_id") or "", "ruolo": (x.get("ruolo") or "").strip(),
                                    "note": x.get("note") or "", "orari": clean_orari(x.get("orari"))}
                                   for x in (data["incarichi_extra"] or [])[:5] if x.get("team_id") or (x.get("ruolo") or "").strip()]


def all_of(link: dict) -> list:
    out = [{"n": 1, "principale": True, "team_id": link.get("team_id") or "", "ruolo": link.get("ruolo") or "", "orari": link.get("orari") or [], "note": link.get("note_operative") or ""}]
    for i, x in enumerate(link.get("incarichi_extra") or []):
        out.append({"n": i + 2, "principale": False, "team_id": x.get("team_id") or "", "ruolo": x.get("ruolo") or "", "orari": x.get("orari") or [], "note": x.get("note") or ""})
    return out


def team_ids(link: dict) -> set:
    return {i["team_id"] for i in all_of(link) if i["team_id"]}


def team_q(tids: list) -> dict:
    return {"$or": [{"team_id": {"$in": tids}}, {"incarichi_extra.team_id": {"$in": tids}}]}


def it_day(d: str) -> str:
    return "/".join(reversed(d[:10].split("-")))


def overlaps(link: dict, team_names: dict) -> list:
    rows = [(o["data"], _min(o["dalle"]), _min(o["alle"]), i) for i in all_of(link) for o in i["orari"]]
    out = []
    for k, (d, a, b, i) in enumerate(rows):
        for d2, a2, b2, j in rows[k + 1:]:
            if d == d2 and a < b2 and a2 < b:
                out.append(f"{it_day(d)}: {team_names.get(i['team_id']) or i['ruolo'] or 'incarico'} {o_fmt(a, b)} si sovrappone a {team_names.get(j['team_id']) or j['ruolo'] or 'incarico'} {o_fmt(a2, b2)}")
    return out


def o_fmt(a, b) -> str:
    return f"{a // 60:02d}:{a % 60:02d}–{b // 60:02d}:{b % 60:02d}"


def outside_availability(link: dict, av: dict) -> list:
    """Turni fuori dalla disponibilità dichiarata (solo se la persona ha compilato la disponibilità)."""
    if not av:
        return []
    days = {d.get("date"): d for d in av.get("days") or []}
    out = []
    for i in all_of(link):
        for o in i["orari"]:
            a, b, d = _min(o["dalle"]), _min(o["alle"]), days.get(o["data"])
            if not d or d.get("disponibile") is False:
                out.append(f"{it_day(o['data'])} {o_fmt(a, b)}: la persona non ha dichiarato disponibilità in questo giorno")
                continue
            iv = [(_min(f.get("start")), _min(f.get("end"))) for f in d.get("fasce") or []] or [(_min(d.get("dalle")), _min(d.get("alle")))]
            iv = [(x, y if y > x else y + 1440) for x, y in iv if x is not None and y is not None]
            if iv and not any(x <= a and b <= y for x, y in iv):
                out.append(f"{it_day(o['data'])} {o_fmt(a, b)}: fuori dalla disponibilità dichiarata ({', '.join(o_fmt(x, min(y, 1439)) for x, y in iv)})")
    return out
