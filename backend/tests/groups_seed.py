"""Test isolati: gestione collettiva dei gruppi di volontari (solo sviluppo). Richiede gantt_seed + area_seed già caricati. Uso: python3 groups_seed.py seed|test|clean"""
import io, sys, requests
from datetime import datetime, timezone
from pymongo import MongoClient
from dotenv import dotenv_values

env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + "/api"
ORG, ORG2, EV, EV2, PW = "org_hosptest", "org_hosptest2", "ev_hosptest", "ev_hosptest2", "HospTest2026!"
ALFA, BETA, D = "Associazione Alfa", "Gruppo Beta", "2026-12-20"
CAPO = "hosptest.capo@example.com"
FASCE = {"mattina": {"start": "06:00", "end": "12:00"}, "pomeriggio": {"start": "12:00", "end": "16:00"}}
now = datetime.now(timezone.utc).isoformat()
RES = []
G = f"{API}/staff/vol-groups"


def ok(c, m):
    RES.append(bool(c)); print(("PASS " if c else "FAIL ") + m)


def login(email):
    s = requests.Session(); assert s.post(f"{API}/auth/login", json={"email": email, "password": PW}).status_code == 200, email; return s


def clean():
    db.volunteer_groups.delete_many({"org_id": {"$in": [ORG, ORG2]}, "nome": {"$in": [ALFA, BETA]}})
    db.staff.delete_many({"org_id": ORG, "id": {"$regex": "^gpl_"}})
    db.persons.delete_many({"org_id": {"$in": [ORG, ORG2]}, "id": {"$regex": "^gp_"}})
    db.users.delete_many({"email": CAPO})
    db.settings.update_one({"id": ORG}, {"$pull": {"gruppi_appartenenza": {"$in": [ALFA, BETA]}}})
    db.events.update_one({"id": EV, "org_id": ORG}, {"$unset": {f"fasce_disponibilita.{D}": ""}})


def seed():
    clean()
    db.settings.update_one({"id": ORG}, {"$addToSet": {"gruppi_appartenenza": {"$each": [ALFA, BETA]}}}, upsert=True)
    db.events.update_one({"id": EV, "org_id": ORG}, {"$set": {f"fasce_disponibilita.{D}": FASCE}})
    for pid, org, nome, mail, grp in (("gp_capo", ORG, "Carlo", CAPO, ALFA), ("gp_m1", ORG, "Mara", None, ALFA), ("gp_m2", ORG, "Milo", None, ALFA), ("gp_other", ORG2, "Altro", None, None)):
        db.persons.insert_one({"id": pid, "org_id": org, "nome": nome, "cognome": "Gruppo", "email": mail, "cellulare": "+39 333 000 1122" if mail else None, "gruppo_appartenenza": grp, "created_at": now})


def link(pid):
    db.staff.insert_one({"id": f"gpl_{pid[3:]}", "org_id": ORG, "persona_id": pid, "evento_id": EV, "categoria": "volontario", "stato": "confermato", "ruolo": "", "orari": [], "created_at": now, "updated_at": now})


def test():
    A, A2, GBc, V = (login(f"hosptest.{k}@example.com") for k in ("admin", "admin2", "gb", "verdi"))
    db.staff.delete_many({"org_id": ORG, "id": {"$regex": "^gpl_"}}); db.volunteer_groups.delete_many({"org_id": ORG, "nome": {"$in": [ALFA, BETA]}}); db.users.delete_many({"email": CAPO})
    teams = {t["nome"]: t["id"] for t in db.teams.find({"org_id": ORG, "evento_id": EV})}
    TP, TF = teams["Team Percorso"], teams["Finish Line"]
    lst = lambda: A.get(G, params={"evento_id": EV}).json()  # noqa: E731
    alfa = lambda: next(g for g in lst()["groups"] if g["nome"] == ALFA)  # noqa: E731
    base = {"evento_id": EV, "nome": ALFA, "capogruppo_id": "gp_capo", "capogruppo_incluso": True, "disponibili": 30, "confermati": 24, "note": "Nota interna riservata", "istruzioni": "Ritrovo generale ore 5:30 al gazebo",
            "disponibilita": [{"date": D, "fascia": "mattina", "n": 30}, {"date": D, "fascia": "pomeriggio", "n": 20}],
            "assegnazioni": [{"team_id": TP, "date": D, "fascia": "mattina", "n": 15, "note": "Portare pettorina"}, {"team_id": TF, "date": D, "fascia": "mattina", "n": 10}, {"ruolo": "Deposito borse", "date": D, "fascia": "mattina", "n": 5}]}
    put = lambda **k: A.put(G, json={**base, **k})  # noqa: E731

    d0 = lst(); t0 = d0["totals"]; np0, ns0 = db.persons.count_documents({"org_id": ORG}), db.staff.count_documents({"org_id": ORG})
    ok(ALFA in d0["names"] and BETA in d0["names"] and d0["groups"] == [] and t0["volontari_gruppi"] == 0 and any(x["date"] == D and len(x["fasce"]) == 2 for x in d0["days"]),
       "elenco: i Gruppi di appartenenza esistenti sono riutilizzati, nessuna quantità collettiva iniziale")
    r = put(); g = r.json()
    ok(r.status_code == 200 and g["senza_nominativo"] == 24 and g["nominativi"] == 0 and g["in_attesa"] == 6 and g["warnings"] == [] and g["capogruppo"]["email"] == CAPO and g["capogruppo"]["cellulare"],
       "creazione gruppo senza nominativi: 30 disponibili, 24 confermati, capogruppo dall'anagrafica con cellulare ed email")
    t = lst()["totals"]
    ok(t["volontari_gruppi"] == 24 and t["totale_volontari"] == t0["volontari_individuali"] + 24 and t["totale_persone"] == t0["totale_persone"] + 24 and t["in_attesa"] == 6 and t["staff"] == t0["staff"]
       and t["volontari_individuali"] == t0["volontari_individuali"], f"totali: Staff, Volontari individuali, Volontari dei gruppi, Totale volontari, Totale persone; non confermati separati → {t}")
    ok(db.persons.count_documents({"org_id": ORG}) == np0 and db.staff.count_documents({"org_id": ORG}) == ns0, "nessuna anagrafica fittizia e nessuna assegnazione individuale creata")
    ok(t["team"] == {TP: 15, TF: 10}, "assegnazione a più Team indicando solo il numero di persone (15 + 10 + 5 a una postazione)")
    r = put(assegnazioni=base["assegnazioni"] + [{"team_id": TP, "date": D, "fascia": "pomeriggio", "n": 25}])
    ok(r.status_code == 200 and len(r.json()["warnings"]) == 1 and r.json()["warnings"][0]["assegnati"] == 25 and r.json()["warnings"][0]["disponibili"] == 20, "assegnazioni oltre i disponibili nella stessa fascia: segnalate (25 su 20)")
    ok(lst()["totals"]["team"][TP] == 25, "Team: giornate/fasce diverse non si sommano (massimo tra le fasce: 25, non 40)")
    put()
    ok(put(confermati=31).status_code == 400 and put(nome="Gruppo inesistente").status_code == 400 and put(capogruppo_id="gp_other").status_code == 400
       and put(disponibilita=[{"date": "2027-01-01", "fascia": "mattina", "n": 3}]).status_code == 400 and put(assegnazioni=[{"team_id": "t_altro", "n": 2}]).status_code == 400
       and put(assegnazioni=[{"n": 2}]).status_code == 400, "validazioni: confermati > disponibili, gruppo sconosciuto, capogruppo di altra organizzazione, giorno/Team non validi, assegnazione senza destinazione")
    g = put(capogruppo_incluso=False).json()
    ok(g["totale"] == 25 and g["senza_nominativo"] == 25, "capogruppo come persona aggiuntiva: 24 + 1")
    put()

    # Dashboard e copertura oraria
    w = A.get(f"{API}/home-dashboard", params={"events": EV}).json()["widgets"]
    st = w["staff"]
    ok(st["volontari_gruppi"] == 24 and st["totale_volontari"] == st["volontari"] + 24 and st["totale_persone"] == st["staff"] + st["volontari"] + 24 and st["gruppi_in_attesa"] == 6
       and next(p for p in st["postazioni"] if p["id"] == TP)["gruppi"] == 15, "Dashboard: widget Staff e volontari con volontari dei gruppi, totali e quantità per Team")
    cov = lambda **k: A.get(f"{API}/staff-coverage", params={"evento_id": EV, "date": D, **k}).json()  # noqa: E731
    sl = lambda c, h: next((x for x in c["slots"] if x["start"] == h), {"groups": 0, "full": [], "partial": [], "available": 0})  # noqa: E731
    c = cov(); c0 = cov(cat="staff")
    ok(sl(c, "06:00")["groups"] == 30 and sl(c, "13:00")["groups"] == 20 and sl(c, "06:00")["available"] == len(sl(c, "06:00")["full"]) + len(sl(c, "06:00")["partial"]) + 30 and c["kpis"]["day_groups"] == 30,
       "Copertura oraria: 30 la mattina e 20 il pomeriggio, non sommati tra fasce")
    ok(all(x.get("groups", 0) == 0 for x in c0["slots"]) and sl(cov(team_id=TP), "06:00")["groups"] == 15 and sl(cov(team_id=TP), "13:00")["groups"] == 0 and sl(cov(gruppo=BETA), "06:00")["groups"] == 0,
       "Copertura oraria: filtro Solo Staff senza gruppi; filtro Team = quantità assegnate; filtro altro gruppo = 0")
    other = A.get(f"{API}/staff-coverage", params={"evento_id": EV, "date": "2026-12-19"}).json()
    ok(all(x.get("groups", 0) == 0 for x in other["slots"]), "Copertura oraria: nessuna quantità nei giorni in cui il gruppo non è disponibile")
    m = A.get(f"{API}/staff-coverage/matrix", params={"evento_id": EV}).json()
    col = m["days"].index(D)
    ok(next(x for x in m["rows"] if x["start"] == "06:00")["cells"][col] >= 30, "matrice giorni × orari aggiornata")
    fr = next(x for x in A.get(f"{API}/staff-coverage/fasce", params={"evento_id": EV}).json()["rows"] if x["date"] == D and x["fascia"] == "mattina" and x["team_id"] == TP)
    ok(fr["group_assigned"] == 15 and fr["assigned"] >= 15 and fr["group_available"] == 30 and fr["groups"] == [{"nome": ALFA, "n": 15}], "copertura per fasce e Team: disponibilità del gruppo distinte dalle assegnazioni effettive")

    # Esportazioni
    from openpyxl import load_workbook
    x = A.get(f"{G}/export", params={"evento_id": EV}); wb = load_workbook(io.BytesIO(x.content)) if x.status_code == 200 else None
    rows = {r_[0].value: r_[1].value for r_ in wb["Riepilogo persone"].iter_rows(min_row=2)} if wb else {}
    ok(wb and wb.sheetnames == ["Riepilogo persone", "Team", "Gruppi", "Disponibilità gruppi", "Assegnazioni gruppi"] and rows.get("Volontari dei gruppi (senza nominativo)") == 24 and wb["Assegnazioni gruppi"].max_row == 4,
       "Excel gruppi: riepilogo persone, gruppi, disponibilità e assegnazioni")
    x = A.get(f"{API}/staff-coverage/export", params={"evento_id": EV, "kind": "xlsx"})
    ok(x.status_code == 200 and {"Disponibilità", "Incarichi", "Gruppi", "Riepilogo persone"} <= set(load_workbook(io.BytesIO(x.content)).sheetnames), "Excel copertura: fogli dei gruppi aggiunti a quelli esistenti")
    pdfs = [A.post(f"{API}/staff/groups-pdf", json={"evento_id": EV, "gruppo": None}), A.post(f"{API}/staff/groups-pdf", json={"evento_id": EV, "gruppo": ALFA}),
            A.get(f"{API}/staff-coverage/export", params={"evento_id": EV, "kind": "pdf", "date": D}), A.get(f"{API}/staff-coverage/export", params={"evento_id": EV, "kind": "pdf", "mode": "fasce"})]
    ok(all(p.status_code == 200 and p.content[:4] == b"%PDF" for p in pdfs), f"PDF gruppi (tutti e singolo) e PDF copertura generati → {[p.status_code for p in pdfs]}")

    # Comunicazione e area personale del capogruppo
    gid = alfa()["id"]
    pv = A.get(f"{G}/{gid}/email-preview").json()
    ok(pv["to"] == CAPO and all(k in pv["html"] for k in (ALFA, "Volontari confermati: <b>24</b>", "Team Percorso", "Deposito borse", "Ritrovo generale", "Apri l&#x27;area personale" if "&#x27;" in pv["html"] else "Apri l'area personale"))
       and "Nota interna riservata" not in pv["html"], "anteprima mail: gruppo, confermati, assegnazioni, orari, istruzioni, collegamento; note interne escluse")
    r = A.post(f"{G}/{gid}/send", json={"messaggio": "Grazie!"})
    u = db.users.find_one({"email": CAPO})
    ok(r.status_code == 200 and u and u["role"] == "volunteer" and u.get("person_id") == "gp_capo" and u.get("activation_token") and alfa().get("last_comm_at"), "invio al capogruppo: account Volontario da attivare (nessun permesso amministrativo), comunicazione registrata")
    db.users.update_one({"email": CAPO}, {"$set": {"password_hash": db.users.find_one({"user_id": "user_hosptest"})["password_hash"], "accepted_terms_at": now}, "$unset": {"activation_token": ""}})
    C = login(CAPO)
    me = C.get(f"{API}/me/events/{EV}").json()
    gr = (me.get("gruppi") or [{}])[0]
    ok(C.get(f"{API}/me/area").json()["personale"] and [e["event"]["id"] for e in C.get(f"{API}/me/events").json()["events"]] == [EV] and me["presence"].get("capogruppo") and gr.get("nome") == ALFA and gr["confermati"] == 24
       and len(gr["assegnazioni"]) == 3 and gr["assegnazioni"][0]["dalle"] == "06:00" and len(gr["disponibilita"]) == 2 and gr["istruzioni"], "area personale del capogruppo senza incarico individuale: gruppo, confermati, disponibilità, assegnazioni con orari")
    ok("Nota interna riservata" not in str(me) and me["colleagues"] == [] and me["lodgings"] == [] and C.get(G, params={"evento_id": EV}).status_code == 403 and C.get(f"{API}/events").status_code == 403
       and C.put(G, json=base).status_code == 403, "capogruppo: nessun permesso amministrativo, nessuna nota interna, nessun dato di altri partecipanti")
    ok(me["briefing_visibile"] is False and C.get(f"{API}/me/events/{EV}/general-briefing").status_code == 404 and C.get(f"{API}/me/events/{EV2}").status_code == 404, "Briefing solo se autorizzato; altri eventi non accessibili")
    put(capogruppo_id=None)
    ok(C.get(f"{API}/me/events/{EV}").status_code == 404 and C.get(f"{API}/me/area").json()["personale"] is False, "capogruppo rimosso: accesso revocato nella sessione attiva")
    put()

    # Nominativi inseriti in seguito: scalano dalla quantità collettiva
    tb = lst()["totals"]
    link("gp_m1"); link("gp_m2")
    g, t = alfa(), lst()["totals"]
    ok(g["nominativi"] == 2 and g["senza_nominativo"] == 22 and t["volontari_individuali"] == tb["volontari_individuali"] + 2 and t["volontari_gruppi"] == 22 and t["totale_volontari"] == tb["totale_volontari"]
       and t["totale_persone"] == tb["totale_persone"], "nominativi inseriti dopo: 2 individuali + 22 senza nominativo, totale invariato (nessun doppio conteggio)")
    link("gp_capo")
    g, t = alfa(), lst()["totals"]
    ok(g["nominativi"] == 3 and g["senza_nominativo"] == 21 and t["totale_persone"] == tb["totale_persone"], "capogruppo registrato anche come Volontario: contato una sola volta")
    ok(sl(cov(), "06:00")["groups"] == 27, "Copertura oraria: i nominativi scalano anche dalla disponibilità collettiva (30 − 3)")
    db.staff.delete_one({"id": "gpl_capo"})

    # Permessi e isolamento
    ok(A2.get(G, params={"evento_id": EV}).status_code == 404 and A2.put(G, json=base).status_code == 404 and A2.get(f"{G}/{gid}/email-preview").status_code == 404 and A2.post(f"{G}/{gid}/send", json={}).status_code == 404
       and A2.get(f"{G}/export", params={"evento_id": EV}).status_code == 404 and A2.get(f"{G}/summary").json()["volontari_gruppi"] == 0, "altra organizzazione: nessun accesso ai gruppi (404) e totali separati")
    ok(V.get(G, params={"evento_id": EV}).status_code == 403 and GBc.put(G, json=base).status_code == 403 and requests.get(G, params={"evento_id": EV}).status_code == 401,
       "Volontari e Collaboratori senza permesso di modifica Staff: 403; senza login: 401")
    print(f"RISULTATO: {sum(RES)}/{len(RES)} PASS")


if __name__ == "__main__":
    {"seed": seed, "test": test, "clean": clean}[sys.argv[1]]()
