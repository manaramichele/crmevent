"""Test isolati doppio incarico (solo sviluppo). Uso: python3 incarichi_seed.py seed|test|clean"""
import sys, io, subprocess, requests, bcrypt
from datetime import datetime, timezone
from pymongo import MongoClient
from dotenv import dotenv_values

env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + "/api"
ORG, EV, PW = "org_hosptest", "ev_hosptest", "HospTest2026!"
now = datetime.now(timezone.utc).isoformat()
RES = []
AS = ["python3", "/app/backend/tests/access_seed.py"]
D = "2026-12-20"


def ok(c, m):
    RES.append(bool(c)); print(("PASS " if c else "FAIL ") + m)


def login(email):
    s = requests.Session(); r = s.post(f"{API}/auth/login", json={"email": email, "password": PW}); assert r.status_code == 200, (email, r.text); return s


def seed():
    subprocess.run(AS + ["seed"], check=True)
    s = login("hosptest.admin@example.com")
    db.events.update_one({"id": EV}, {"$set": {"nome": "Maratona di Pisa", "edizione": "2026"}})
    db.persons.update_many({"org_id": ORG}, {"$set": {"cellulare": "+39 333 111 2233"}})
    for tid, nome, lead, tel in (("t_seg", "Segreteria", "hp_rossi", True), ("t_fin", "Finish Line", "hp_bianchi", False)):
        db.teams.insert_one({"id": tid, "org_id": ORG, "evento_id": EV, "nome": nome, "responsabile_id": lead, "mostra_telefono": tel, "punto_ritrovo": f"Gazebo {nome}", "created_at": now})
    h = bcrypt.hashpw(PW.encode(), bcrypt.gensalt()).decode()
    db.users.insert_one({"user_id": "user_hosptest_verdi", "email": "hosptest.verdi@example.com", "name": "Anna Verdi", "password_hash": h, "role": "volunteer", "auth_provider": "password", "org_id": ORG,
                         "person_id": "hp_verdi", "telefono": "+393331112233", "welcome_demo": "done", "active": True, "accepted_terms_at": now, "created_at": now})
    db.persons.update_one({"id": "hp_verdi"}, {"$set": {"email": "hosptest.verdi@example.com", "last_invite_at": now, "invite_status": "account_attivato"}})
    db.staff.update_one({"id": "hl_verdi"}, {"$set": {"categoria": "volontario"}})
    db.staff.update_one({"id": "hl_neri"}, {"$set": {"categoria": "volontario", "team_id": "t_seg", "ruolo": "Accoglienza"}})
    db.staff.update_one({"id": "hl_gialli"}, {"$set": {"team_id": "t_fin", "ruolo": "Ristoro finale"}})
    db.availabilities.insert_one({"id": "av_verdi", "org_id": ORG, "evento_id": EV, "persona_id": "hp_verdi", "days": [{"date": D, "disponibile": True, "dalle": "06:00", "alle": "16:00"}], "created_at": now, "updated_at": now})
    db.availabilities.insert_one({"id": "av_neri", "org_id": ORG, "evento_id": EV, "persona_id": "hp_neri", "days": [{"date": D, "disponibile": True, "dalle": "06:00", "alle": "12:00"}], "created_at": now, "updated_at": now})
    # Verdi: solo incarico principale (il secondo viene aggiunto nei test / nella demo)
    r = s.put(f"{API}/staff/hl_verdi", json={"team_id": "t_seg", "ruolo": "Distribuzione pettorali", "orari": [{"data": D, "dalle": "06:30", "alle": "09:00"}]})
    assert r.status_code == 200, r.text


EXTRA = {"incarichi_extra": [{"team_id": "t_fin", "ruolo": "Distribuzione medaglie", "orari": [{"data": D, "dalle": "09:30", "alle": "15:00"}]}]}


def test():
    s, s2, sv = login("hosptest.admin@example.com"), login("hosptest.admin2@example.com"), login("hosptest.verdi@example.com")
    me = lambda: sv.get(f"{API}/me/events/{EV}").json()  # noqa: E731
    plist = lambda: {p["id"]: p for p in (lambda d: d if isinstance(d, list) else d["items"])(s.get(f"{API}/persons-enriched").json())}  # noqa: E731
    cov = lambda **k: s.get(f"{API}/staff-coverage", params={"evento_id": EV, "date": D, "step": 30, **k}).json()  # noqa: E731
    slot = lambda c, hhmm: next((x for x in c["slots"] if x["start"] == hhmm), {"full": [], "teams": {}})  # noqa: E731
    inside = lambda c, hhmm: "hp_verdi" in slot(c, hhmm)["full"]  # noqa: E731

    print("--- un solo incarico")
    m = me()
    ok(len(m["incarichi"]) == 1 and m["incarichi"][0]["team"] == "Segreteria" and m["incarichi"][0]["team_leader"] == "Mario Rossi" and m["incarichi"][0]["orari"][0]["dalle"] == "06:30", "Volontario con un solo incarico: area personale con Team, Mansione, Team Leader e turno")
    ok(m["incarichi"][0]["team_leader_telefono"] and not any(a.get("secondario") for a in plist()["hp_verdi"]["assegnazioni"]), "telefono del Team Leader visibile (Team autorizzato); nessuna assegnazione secondaria creata in automatico")

    print("--- secondo incarico aggiunto dopo l'invio del link")
    r = s.put(f"{API}/staff/hl_verdi", json=EXTRA)
    m = me()
    ok(r.status_code == 200 and [(i["titolo"], i["team"], i["mansione"], i["team_leader"], i["orari"][0]["dalle"], i["orari"][0]["alle"]) for i in m["incarichi"]] ==
       [("Primo incarico", "Segreteria", "Distribuzione pettorali", "Mario Rossi", "06:30", "09:00"), ("Secondo incarico", "Finish Line", "Distribuzione medaglie", "Luca Bianchi", "09:30", "15:00")], "stesso accesso, senza nuovo link: compaiono i due incarichi in ordine cronologico")
    ok(m["incarichi"][1]["team_leader_telefono"] is None and m["incarichi"][1]["ritrovo"] == "Gazebo Finish Line" and len(sv.get(f"{API}/me/events").json()["events"]) == len({e["event"]["id"] for e in sv.get(f"{API}/me/events").json()["events"]}), "telefono non autorizzato nascosto; luogo di ritrovo dal Team; evento non duplicato")
    ok(db.staff.count_documents({"org_id": ORG, "persona_id": "hp_verdi", "evento_id": EV}) == 1 and db.persons.count_documents({"id": "hp_verdi"}) == 1 and db.staff.find_one({"id": "hl_rossi2"}).get("incarichi_extra") is None, "una sola anagrafica e un solo record per evento; altri eventi non toccati")

    print("--- elenco, filtri, Team")
    a = plist()["hp_verdi"]["assegnazioni"]
    ok(sorted((x["team_id"], x["ruolo"], bool(x.get("secondario"))) for x in a if x["evento_id"] == EV) == [("t_fin", "Distribuzione medaglie", True), ("t_seg", "Distribuzione pettorali", False)], "elenco: una riga per persona con entrambi i Team e le Mansioni (filtri Team e Mansione)")
    tl = s.get(f"{API}/team-leaders", params={"evento_id": EV}).json()
    ok(tl["t_seg"] == "Mario Rossi" and tl["t_fin"] == "Luca Bianchi", "Team Leader recuperato automaticamente dal Team")

    print("--- copertura oraria")
    c_all, c_seg, c_fin = cov(), cov(team_id="t_seg"), cov(team_id="t_fin")
    ok(inside(c_seg, "07:00") and not inside(c_seg, "10:00") and inside(c_fin, "10:00") and not inside(c_fin, "07:00"), "Verdi copre la Segreteria 06:30–09:00 e la Finish Line 09:30–15:00, non il contrario")
    ok(slot(c_all, "07:00")["full"].count("hp_verdi") == 1 and slot(c_all, "10:00")["full"].count("hp_verdi") == 1 and slot(c_all, "07:00")["teams"].get("Segreteria") and not slot(c_all, "07:00")["teams"].get("Finish Line") and slot(c_all, "10:00")["teams"].get("Finish Line"), "copertura complessiva: la persona è contata una sola volta per intervallo, sul Team giusto")
    ok("hp_neri" in slot(c_seg, "08:00")["full"] and "hp_blu" not in str(c_all["slots"]), "chi ha un solo incarico senza turni conta come prima (disponibilità dichiarata)")
    s.put(f"{API}/staff/hl_neri", json={"incarichi_extra": [{"team_id": "t_fin", "ruolo": "Ristoro finale"}]})
    ok("hp_neri" in slot(cov(team_id="t_seg"), "08:00")["full"] and "hp_neri" not in str(cov(team_id="t_fin")["slots"]) and len(sv.get(f"{API}/me/events/{EV}").json()["incarichi"]) == 2, "secondo incarico senza turni: la disponibilità non viene attribuita anche al secondo Team")

    print("--- controlli")
    r = s.put(f"{API}/staff/hl_gialli", json={"incarichi_extra": [{"team_id": "t_fin", "ruolo": "Consegna sacche", "orari": [{"data": D, "dalle": "10:00", "alle": "12:00"}]}], "orari": [{"data": D, "dalle": "09:00", "alle": "11:00"}]})
    w = s.get(f"{API}/staff/hl_gialli/incarichi-check").json()
    ok(r.status_code == 200 and len(w["sovrapposizioni"]) == 1 and "20/12/2026" in w["sovrapposizioni"][0], "due mansioni nello stesso Team; turni sovrapposti segnalati")
    s.put(f"{API}/staff/hl_verdi", json={"orari": [{"data": D, "dalle": "05:00", "alle": "09:00"}, {"data": "2026-12-19", "dalle": "15:00", "alle": "18:00"}]})
    w = s.get(f"{API}/staff/hl_verdi/incarichi-check").json()
    ok(len(w["fuori_disponibilita"]) == 2 and w["sovrapposizioni"] == [], "turni fuori dalla disponibilità dichiarata segnalati")
    days = [i["orari"][0]["data"] for i in me()["incarichi"]]
    ok(days == ["2026-12-19", D] and len(me()["incarichi"][0]["orari"]) == 2, "incarichi in giornate differenti e con più turni: ordine cronologico")
    s.put(f"{API}/staff/hl_verdi", json={"orari": [{"data": D, "dalle": "06:30", "alle": "09:00"}]})
    ok(s.put(f"{API}/staff/hl_verdi", json={"orari": [{"data": D, "dalle": "10:00", "alle": "09:00"}]}).status_code == 400, "orario di fine precedente all'inizio: rifiutato")

    print("--- aggiornamenti, mail, esportazioni")
    s.put(f"{API}/teams/t_fin", json={"nome": "Finish Line", "evento_id": EV, "responsabile_id": "hp_gialli"})
    s.put(f"{API}/staff/hl_verdi", json={"incarichi_extra": [{**EXTRA["incarichi_extra"][0], "ruolo": "Consegna medaglie", "orari": [{"data": D, "dalle": "10:00", "alle": "14:00"}]}]})
    i2 = me()["incarichi"][1]
    ok((i2["mansione"], i2["team_leader"], i2["orari"][0]["dalle"]) == ("Consegna medaglie", "Ugo Gialli", "10:00"), "cambio Mansione, Team Leader e orari: area personale aggiornata")
    html = s.get(f"{API}/events/{EV}/staff-email-preview", params={"kind": "esistente", "role": "volunteer", "person_id": "hp_verdi"}).json()["html"]
    open("/tmp/mail_incarichi.html", "w").write(html)
    ok(all(x in html for x in ("Incarichi", "Primo incarico", "Segreteria", "Distribuzione pettorali", "06:30 – 09:00", "Secondo incarico", "Finish Line", "10:00 – 14:00", "/accesso")) and "event-logo" in html, "mail di partecipazione: entrambi gli incarichi con orari; logo e link generico mantenuti")
    h1 = s.get(f"{API}/events/{EV}/staff-email-preview", params={"kind": "esistente", "person_id": "hp_blu"}).json()["html"]
    ok("Incarichi" not in h1 and "Primo incarico" not in h1, "persona senza incarichi definiti: nessun riquadro vuoto nella mail")
    import openpyxl
    x = s.get(f"{API}/staff-coverage/export", params={"evento_id": EV, "kind": "xlsx"})
    if x.status_code == 200 and x.content[:2] == b"PK":
        wb = openpyxl.load_workbook(io.BytesIO(x.content)); rows = [list(r) for r in wb["Incarichi"].iter_rows(values_only=True)]
        v = [r for r in rows if r[0] == "Verdi"]
        tot = {r[0]: r[1] for r in rows if r[0] in ("Numero di persone", "Numero di incarichi")}
        ok([(r[3], r[4], r[5]) for r in v] == [("Principale", "Segreteria", "Distribuzione pettorali"), ("Secondario", "Finish Line", "Consegna medaglie")] and tot["Numero di incarichi"] > tot["Numero di persone"], f"Excel: foglio Incarichi con entrambe le assegnazioni; persone {tot['Numero di persone']}, incarichi {tot['Numero di incarichi']}")
    else:
        ok(False, f"Excel copertura non scaricato ({x.status_code})")

    print("--- rimozione e compatibilità")
    s.put(f"{API}/staff/hl_verdi", json={"incarichi_extra": []})
    m = me()
    ok(len(m["incarichi"]) == 1 and m["incarichi"][0]["team"] == "Segreteria" and m["incarichi"][0]["orari"][0]["dalle"] == "06:30" and inside(cov(team_id="t_seg"), "07:00"), "secondo incarico rimosso: il primo resta intatto")
    ok(db.meals.count_documents({"org_id": ORG}) == 1 and m["lodgings"] == m["lodgings"] and db.lodgings.count_documents({"org_id": ORG, "persona_id": "hp_rossi"}) == 1, "ospitalità e pasti invariati")
    g = s.get(f"{API}/events/{EV}/general-briefing").json()["data"]
    ok("Distribuzione" not in str(g) and "Consegna" not in str(g) and {t["team"] for t in g["organigramma"]} >= {"Segreteria", "Finish Line"} and "orari" not in str(g["organigramma"]), "Briefing generale: solo Team e Team Leader, nessun incarico individuale")
    ok(s2.put(f"{API}/staff/hl_verdi", json=EXTRA).status_code == 404 and s2.get(f"{API}/staff/hl_verdi/incarichi-check").status_code == 404 and s2.get(f"{API}/team-leaders", params={"evento_id": EV}).json() == {}
       and sv.get(f"{API}/staff/hl_verdi/incarichi-check").status_code == 403, "altra organizzazione e Utenti: nessun accesso alla gestione degli incarichi")
    print(f"\nRISULTATO: {sum(RES)}/{len(RES)} PASS")


def clean():
    db.availabilities.delete_many({"org_id": ORG})
    subprocess.run(AS + ["clean"], check=True)


{"seed": seed, "test": test, "clean": clean}[sys.argv[1]]()
print("done", sys.argv[1])
