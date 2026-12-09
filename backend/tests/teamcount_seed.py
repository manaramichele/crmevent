"""Test isolati: conteggio dei volontari collettivi nei Team (solo sviluppo). Richiede gantt_seed + groups_seed. Uso: python3 teamcount_seed.py seed|test|clean"""
import io, sys, requests
from datetime import datetime, timezone
from pymongo import MongoClient
from dotenv import dotenv_values

env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + "/api"
ORG, EV, EV2, PW, D = "org_hosptest", "ev_hosptest", "ev_hosptest2", "HospTest2026!", "2026-12-20"
LM, G2, TR, TB, TX = "Lucca Marathon", "Podisti Tirreno", "tc_ristoro4", "tc_borse", "tc_ev2"
now = datetime.now(timezone.utc).isoformat()
RES = []
G = f"{API}/staff/vol-groups"


def ok(c, m):
    RES.append(bool(c)); print(("PASS " if c else "FAIL ") + m)


def clean():
    db.volunteer_groups.delete_many({"org_id": ORG, "nome": {"$in": [LM, G2]}})
    db.staff.delete_many({"org_id": ORG, "id": {"$regex": "^tcl_"}})
    db.persons.delete_many({"org_id": ORG, "id": {"$regex": "^tc_p"}})
    db.teams.delete_many({"org_id": ORG, "id": {"$in": [TR, TB, TX]}})
    db.settings.update_one({"id": ORG}, {"$pull": {"gruppi_appartenenza": {"$in": [LM, G2]}}})


def link(n, team=TR, cat="volontario", ev=EV):
    db.staff.insert_one({"id": f"tcl_{n}_{team}", "org_id": ORG, "persona_id": f"tc_p{n}", "evento_id": ev, "categoria": cat, "stato": "confermato", "team_id": team, "ruolo": "", "orari": [], "created_at": now, "updated_at": now})


def seed():
    """Caso reale: Team con 15 richiesti, gruppo 20/20, 6 nominativi (capogruppo compreso) nel Team, assegnazione collettiva di 20."""
    clean()
    db.settings.update_one({"id": ORG}, {"$addToSet": {"gruppi_appartenenza": {"$each": [LM, G2]}}}, upsert=True)
    for tid, nome, ev, req in ((TR, "Ristoro 4 (20K Maratona) Lucca Marathon", EV, 15), (TB, "Deposito borse TC", EV, 4), (TX, "Team altro evento TC", EV2, 5)):
        db.teams.insert_one({"id": tid, "org_id": ORG, "evento_id": ev, "nome": nome, "volontari_richiesti": req, "created_at": now})
    for n in range(1, 13):
        db.persons.insert_one({"id": f"tc_p{n}", "org_id": ORG, "nome": f"Vol{n}", "cognome": "Lucca" if n <= 10 else "Staffino", "gruppo_appartenenza": LM if n <= 10 else None, "created_at": now})
    for n in range(1, 7):
        link(n)
    db.volunteer_groups.insert_one({"id": "tc_group_lm", "org_id": ORG, "evento_id": EV, "nome": LM, "capogruppo_id": "tc_p1", "capogruppo_incluso": True, "disponibili": 20, "confermati": 20, "disponibilita": [],
                                    "assegnazioni": [{"id": "tc_a1", "team_id": TR, "ruolo": None, "date": None, "fascia": None, "n": 20, "note": None}], "created_at": now, "updated_at": now})


def login(email):
    s = requests.Session(); assert s.post(f"{API}/auth/login", json={"email": email, "password": PW}).status_code == 200, email; return s


def test():
    A, A2 = login("hosptest.admin@example.com"), login("hosptest.admin2@example.com")
    seed()
    det = lambda tid=TR, ev=EV: A.get(f"{G}/summary", params={"evento_id": ev}).json()["team_detail"].get(tid)  # noqa: E731
    grp = lambda nome=LM: next(g for g in A.get(G, params={"evento_id": EV}).json()["groups"] if g["nome"] == nome)  # noqa: E731
    base = {"evento_id": EV, "nome": LM, "capogruppo_id": "tc_p1", "capogruppo_incluso": True, "disponibili": 20, "confermati": 20, "disponibilita": [], "assegnazioni": [{"team_id": TR, "n": 20}]}
    put = lambda **k: A.put(G, json={**base, **k})  # noqa: E731
    t0 = A.get(f"{G}/summary", params={"evento_id": EV}).json()

    d = det()
    ok(d["richiesti"] == 15 and d["volontari"] == 20 and d["volontari_nominativi"] == 6 and d["senza_nominativo"] == 14 and d["esubero"] == 5 and d["mancanti"] == 0 and d["percent"] == 133,
       f"caso Lucca Marathon: 15 richiesti · 20 assegnati · 5 in esubero (6 nominativi + 14 senza nominativo, non 26) · 133% → {d['volontari']}/{d['esubero']}")
    g0 = d["gruppi"][0]
    ok(g0 == {"nome": LM, "assegnati": 20, "nominativi": 6, "senza_nominativo": 14, "eccedenza": 0, "capogruppo": "Lucca Vol1", "capogruppo_nel_team": True, "capogruppo_incluso": True} and len(d["volontari_nomi"]) == 6,
       "dettaglio Team: Staff, Volontari nominativi, senza nominativo, gruppo di provenienza, capogruppo, totale")
    ok(t0["team"][TR] == 14 and grp()["senza_nominativo"] == 14 and db.persons.count_documents({"org_id": ORG, "id": {"$regex": "^tc_p"}}) == 12, "nessuna anagrafica fittizia: i 14 sono solo una quantità")
    w = next(p for p in A.get(f"{API}/home-dashboard", params={"events": EV}).json()["widgets"]["staff"]["postazioni"] if p["id"] == TR)
    ok(w["assegnate"] == 20 and w["necessarie"] == 15 and w["esubero"] == 5 and w["percent"] == 133 and w["gruppi"] == 14, "Dashboard: stesso conteggio del Team (20 di 15 · 5 in esubero · 133%, percentuale non limitata a 100)")
    old = A.get(f"{API}/dashboard", params={"evento_id": EV})
    ok(old.status_code != 200 or old.json()["staff"]["volontari_esubero"] >= 5, "riepilogo dell'evento: esubero aggiornato")

    # inserimento successivo dei nominativi nella stessa assegnazione
    for n in range(7, 11):
        link(n)
    d = det()
    ok(d["volontari_nominativi"] == 10 and d["senza_nominativo"] == 10 and d["volontari"] == 20 and grp()["senza_nominativo"] == 10, "altri 4 nominativi nello stesso Team: 10 + 10, totale sempre 20")
    db.staff.delete_many({"org_id": ORG, "id": {"$regex": "^tcl_(7|8|9|10)_"}})
    # nominativi del gruppo in un ALTRO Team: non scalano da questo Team
    for n in range(7, 9):
        link(n, TB)
    d, b = det(), det(TB)
    ok(d["volontari_nominativi"] == 6 and d["senza_nominativo"] == 14 and d["volontari"] == 20 and b["volontari"] == 2 and b["senza_nominativo"] == 0 and b["mancanti"] == 2 and grp()["senza_nominativo"] == 12,
       "nominativi del gruppo assegnati a un altro Team: non sottratti da questo Team (20), contati solo nel loro (2 su 4, 2 mancanti)")
    db.staff.delete_many({"org_id": ORG, "id": {"$regex": "^tcl_(7|8)_"}})
    # Staff nominativo nel Team: non riduce la quantità dei volontari
    link(11, TR, "staff")
    d = det()
    ok(d["staff"] == 1 and d["volontari"] == 20 and d["totale"] == 21, "Staff assegnato individualmente: contato a parte (1 Staff + 20 volontari = 21 persone)")

    # mancanti / completa / esubero
    put(assegnazioni=[{"team_id": TR, "n": 15}]); d = det()
    ok(d["volontari"] == 15 and d["mancanti"] == 0 and d["esubero"] == 0 and d["percent"] == 100, "15 su 15: copertura completa")
    put(assegnazioni=[{"team_id": TR, "n": 9}]); d = det()
    ok(d["volontari"] == 9 and d["mancanti"] == 6 and d["senza_nominativo"] == 3, "modifica dell'assegnazione a 9: 6 mancanti")
    put(assegnazioni=[{"team_id": TR, "n": 4}]); d = det(); g = grp()
    ok(d["volontari"] == 6 and d["senza_nominativo"] == 0 and d["gruppi"][0]["eccedenza"] == 2 and g["team_eccedenze"] == [{"team_id": TR, "assegnati": 4, "nominativi": 6, "eccedenza": 2}],
       "nominativi oltre la quantità collettiva: differenza segnalata, le 6 persone restano conteggiate")
    put(assegnazioni=[]); d = det()
    ok(d["volontari"] == 6 and d["gruppi"] == [] and d["mancanti"] == 9, "rimozione dell'assegnazione collettiva: tornano i soli nominativi (6, 9 mancanti)")
    # un gruppo su più Team + più gruppi sullo stesso Team
    put(assegnazioni=[{"team_id": TR, "n": 12}, {"team_id": TB, "n": 5}])
    r = A.put(G, json={"evento_id": EV, "nome": G2, "capogruppo_id": None, "capogruppo_incluso": True, "disponibili": 8, "confermati": 8, "disponibilita": [], "assegnazioni": [{"team_id": TR, "n": 8}]})
    d, b = det(), det(TB)
    ok(r.status_code == 200 and d["volontari"] == 20 and d["senza_nominativo"] == 14 and [x["nome"] for x in d["gruppi"]] == [LM, G2] and b["volontari"] == 5 and b["esubero"] == 1,
       "un gruppo distribuito su due Team e due gruppi sullo stesso Team: 6 + 6 + 8 = 20; altro Team 5 su 4 (1 in esubero)")
    A.put(G, json={"evento_id": EV, "nome": G2, "capogruppo_id": None, "capogruppo_incluso": True, "disponibili": 0, "confermati": 0, "disponibilita": [], "assegnazioni": []})
    # gruppo senza nominativi / completamente nominativo / capogruppo escluso
    db.staff.delete_many({"org_id": ORG, "id": {"$regex": "^tcl_"}})
    put(); d = det()
    ok(d["volontari"] == 20 and d["volontari_nominativi"] == 0 and d["senza_nominativo"] == 20, "gruppo senza nominativi: 20 senza nominativo")
    for n in range(1, 7):
        link(n)
    put(disponibili=6, confermati=6, assegnazioni=[{"team_id": TR, "n": 6}]); d = det()
    ok(d["volontari"] == 6 and d["senza_nominativo"] == 0 and grp()["senza_nominativo"] == 0, "gruppo completamente nominativo: 6 nominativi, 0 senza nominativo")
    g = put(capogruppo_incluso=False).json(); d = det()
    ok(g["totale"] == 21 and g["senza_nominativo"] == 15 and d["volontari"] == 20 and d["gruppi"][0]["capogruppo_incluso"] is False, "capogruppo escluso dal numero: gruppo 21 persone, Team invariato a 20")
    put()

    # fasce: giornate diverse non sommate; «Tutto l'evento» solo nelle fasce selezionate
    db.events.update_one({"id": EV, "org_id": ORG}, {"$set": {f"fasce_disponibilita.{D}": {"mattina": {"start": "06:00", "end": "12:00"}, "pomeriggio": {"start": "12:00", "end": "16:00"}}}})
    put(disponibilita=[{"date": D, "fascia": "mattina", "n": 20}], assegnazioni=[{"team_id": TR, "date": D, "fascia": "mattina", "n": 20}, {"team_id": TR, "date": D, "fascia": "pomeriggio", "n": 12}])
    ok(det()["volontari"] == 20, "stesse persone al mattino (20) e al pomeriggio (12): il Team conta 20, non 32")
    put(disponibilita=[{"date": D, "fascia": "mattina", "n": 20}])
    cov = lambda **k: A.get(f"{API}/staff-coverage", params={"evento_id": EV, "date": D, "team_id": TR, **k}).json()  # noqa: E731
    sl = lambda c, h: next((x.get("groups", 0) for x in c["slots"] if x["start"] == h), 0)  # noqa: E731
    c = cov()
    ok(sl(c, "08:00") == 20 and sl(c, "13:00") == 0 and all(x.get("groups", 0) == 0 for x in A.get(f"{API}/staff-coverage", params={"evento_id": EV, "date": "2026-12-19", "team_id": TR}).json()["slots"]),
       "Copertura oraria: «Tutto l'evento» conta solo nella fascia selezionata dal gruppo (mattina 20, pomeriggio 0, altri giorni 0)")
    fr = [x for x in A.get(f"{API}/staff-coverage/fasce", params={"evento_id": EV}).json()["rows"] if x["team_id"] == TR and x["date"] == D]
    ok({x["fascia"]: x["group_assigned"] for x in fr} == {"mattina": 20, "pomeriggio": 0}, "copertura per fasce del Team coerente")
    put()

    # esportazioni, isolamento
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(A.get(f"{G}/export", params={"evento_id": EV}).content))
    row = next(r_ for r_ in wb["Team"].iter_rows(min_row=2, values_only=True) if r_[0].startswith("Ristoro 4"))
    ok(row[1:7] == (15, 0, 6, 14, 20, "5 in esubero"), f"Excel: foglio Team con nominativi, senza nominativo, totale ed esubero → {row[1:7]}")
    pdf = A.post(f"{API}/staff/export-pdf", json={"section": "team", "evento_id": EV, "columns": [], "team_ids": [TR]})
    ok(pdf.status_code == 200 and pdf.content[:4] == b"%PDF", "PDF Elenco Team generato con la riga dei volontari senza nominativo")
    ok(det(TX, EV2)["volontari"] == 0 and det(TX, EV2)["gruppi"] == [] and TR not in A.get(f"{G}/summary", params={"evento_id": EV2}).json()["team_detail"]
       and A2.get(f"{G}/summary").json()["team_detail"].get(TR) is None, "separazione tra eventi e organizzazioni: il gruppo non incide su altri eventi né è visibile ad altre organizzazioni")
    seed()
    print(f"RISULTATO: {sum(RES)}/{len(RES)} PASS")


if __name__ == "__main__":
    {"seed": seed, "clean": clean, "test": lambda: test()}[sys.argv[1]]()
