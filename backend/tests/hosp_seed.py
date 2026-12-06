"""Test isolati Ospitalità/camere (solo sviluppo). Uso: python3 hosp_seed.py seed|test|clean"""
import sys, uuid, bcrypt, requests
from datetime import datetime, timezone
from pymongo import MongoClient
from dotenv import dotenv_values

env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + "/api"
ORG, ORG2, EV, EV2, PW = "org_hosptest", "org_hosptest2", "ev_hosptest", "ev_hosptest2", "HospTest2026!"
now = datetime.now(timezone.utc).isoformat()
RES = []
PEOPLE = [("rossi", "Mario", "Rossi"), ("bianchi", "Luca", "Bianchi"), ("verdi", "Anna", "Verdi"), ("neri", "Sara", "Neri"), ("gialli", "Ugo", "Gialli"), ("blu", "Ida", "Blu")]


def ok(c, m):
    RES.append(bool(c)); print(("PASS " if c else "FAIL ") + m)


def clean():
    for c in ("users", "memberships", "events", "persons", "staff", "lodgings", "meals", "structures", "audit_logs"):
        db[c].delete_many({"org_id": {"$in": [ORG, ORG2]}})
    db.users.delete_many({"email": {"$regex": "^hosptest\\."}})
    db.memberships.delete_many({"user_id": {"$regex": "^user_hosptest"}})
    db.organizations.delete_many({"id": {"$in": [ORG, ORG2]}})


def seed():
    clean()
    sub = {"status": "test", "plan": "crmevent"}
    h = bcrypt.hashpw(PW.encode(), bcrypt.gensalt()).decode()
    for o, n in ((ORG, ""), (ORG2, "2")):
        db.organizations.insert_one({"id": o, "nome": f"Hosp Test {n}", "type": "test", "status": "active", "owner_user_id": f"user_hosptest{n}", "subscription": sub, "created_at": now, "updated_at": now})
        db.users.insert_one({"user_id": f"user_hosptest{n}", "email": f"hosptest.admin{n}@example.com", "name": "Hosp Admin", "password_hash": h, "role": "admin", "auth_provider": "password",
                             "org_id": o, "telefono": "+393331112233", "active": True, "accepted_terms_at": now, "created_at": now, "welcome_demo": "done"})
        db.memberships.insert_one({"id": uuid.uuid4().hex, "user_id": f"user_hosptest{n}", "org_id": o, "role": "admin_org", "active": True, "permissions": {}, "created_at": now, "updated_at": now})
    for e, n in ((EV, "Hosp Maratona Test"), (EV2, "Hosp Altro Evento")):
        db.events.insert_one({"id": e, "org_id": ORG, "nome": n, "data_inizio": "2026-12-18", "data_fine": "2026-12-21", "stato": "attivo", "created_at": now})
    db.structures.insert_one({"id": "st_hosptest", "org_id": ORG, "nome": "Hotel Test", "tipologia": "Hotel", "indirizzo": "Via Mare 1", "citta": "Pisa", "created_at": now})
    for k, n, c in PEOPLE:
        db.persons.insert_one({"id": f"hp_{k}", "org_id": ORG, "nome": n, "cognome": c, "created_at": now})
        db.staff.insert_one({"id": f"hl_{k}", "org_id": ORG, "persona_id": f"hp_{k}", "evento_id": EV, "categoria": "staff", "stato": "confermato", "created_at": now})
    db.staff.insert_one({"id": "hl_rossi2", "org_id": ORG, "persona_id": "hp_rossi", "evento_id": EV2, "categoria": "staff", "stato": "confermato", "created_at": now})
    db.meals.insert_one({"id": "hm_rossi", "org_id": ORG, "evento_id": EV, "persona_id": "hp_rossi", "tipo_pasto": "cena", "data_inizio": "2026-12-18", "data_fine": "2026-12-18", "created_at": now})
    # dati "già presenti" in vecchio formato: Gialli ospita Blu come occupante, ma Blu non ha un proprio pernottamento
    db.lodgings.insert_one({"id": "hlod_old", "org_id": ORG, "evento_id": EV, "persona_id": "hp_gialli", "struttura_id": "st_hosptest", "struttura_nome": "Hotel Test", "numero_camera": "201",
                            "tipo_camera": "doppia", "check_in": "2026-12-18", "check_out": "2026-12-20", "occupanti": [{"persona_id": "hp_blu", "nome": "Ida Blu"}], "compagni_camera": "Ida Blu", "created_at": now})
    db.persons.insert_one({"id": "hp_other", "org_id": ORG2, "nome": "Altro", "cognome": "Tenant", "created_at": now})
    db.staff.insert_one({"id": "hl_other", "org_id": ORG2, "persona_id": "hp_other", "evento_id": "ev_x", "categoria": "staff"})
    db.lodgings.insert_one({"id": "hlod_other", "org_id": ORG2, "evento_id": "ev_x", "persona_id": "hp_other", "numero_camera": "105", "struttura_nome": "Hotel Test", "created_at": now})


def test():
    s = requests.Session(); assert s.post(f"{API}/auth/login", json={"email": "hosptest.admin@example.com", "password": PW}).status_code == 200
    s2 = requests.Session(); s2.post(f"{API}/auth/login", json={"email": "hosptest.admin2@example.com", "password": PW})
    hosp = lambda: s.get(f"{API}/events/{EV}/hospitality").json()
    room = lambda n: next((r for r in hosp()["camere"] if r["numero_camera"] == n), None)
    pl = lambda k: next(p for p in hosp()["persons"] if p["persona_id"] == f"hp_{k}")
    mine = lambda k: list(db.lodgings.find({"org_id": ORG, "evento_id": EV, "persona_id": f"hp_{k}"}))
    base = {"evento_id": EV, "struttura_id": "st_hosptest", "struttura_nome": "Hotel Test", "tipo_struttura": "hotel", "numero_camera": "105", "tipo_camera": "doppia"}

    print("--- 1-2 assegnazione e creazione automatica")
    r = s.post(f"{API}/lodgings", json={**base, "persona_id": "hp_rossi", "check_in": "2026-12-18", "check_out": "2026-12-21", "occupanti": [{"persona_id": "hp_bianchi", "nome": "Luca Bianchi"}]})
    ok(r.status_code == 200, f"pernottamento Rossi in camera 105 con occupante Bianchi ({r.status_code})")
    b = mine("bianchi")
    ok(len(b) == 1 and b[0]["numero_camera"] == "105" and b[0]["struttura_id"] == "st_hosptest" and b[0]["tipo_camera"] == "doppia" and b[0]["evento_id"] == EV, "Bianchi: assegnazione creata automaticamente (evento, struttura, camera, tipologia)")
    ok(b[0].get("check_in") is None and b[0].get("check_out") is None and pl("bianchi")["lodgings"][0]["date_mancanti"], "Bianchi: date vuote, segnalate come Date da completare (nessuna data copiata da Rossi)")
    ok(pl("bianchi")["servizio_ospitalita"] == "solo_ospitalita" and pl("rossi")["servizio_ospitalita"] == "solo_ospitalita", "servizio ospitalità attivato nelle due schede")
    ok(db.meals.count_documents({"org_id": ORG, "persona_id": "hp_bianchi"}) == 0 and db.meals.count_documents({"org_id": ORG, "persona_id": "hp_rossi"}) == 1, "nessun pasto creato; pasto esistente conservato")

    print("--- 3-6 date differenti, notti, ordinamento")
    r = s.put(f"{API}/hospitality/rooms/dates", json={"lodging_id": b[0]["id"], "check_in": "2026-12-19", "check_out": "2026-12-20"})
    ok(r.status_code == 200 and r.json()["notti"] == 1, "date di Bianchi inserite dalla camera: 1 notte")
    rm = room("105")
    ok([(o["cognome"], o["check_in"], o["check_out"], o["notti"]) for o in rm["occupanti"]] == [("Bianchi", "2026-12-19", "2026-12-20", 1), ("Rossi", "2026-12-18", "2026-12-21", 3)], "camera 105: due occupanti con date diverse, ordine alfabetico, notti calcolate")
    ok(pl("bianchi")["lodgings"][0]["check_in"] == "2026-12-19" and pl("bianchi")["lodgings"][0]["compagni_camera"] == "Mario Rossi", "scheda di Bianchi aggiornata dalla camera")
    ok(s.put(f"{API}/hospitality/rooms/dates", json={"lodging_id": b[0]["id"], "check_in": "2026-12-20", "check_out": "2026-12-19"}).status_code == 400
       and s.put(f"{API}/lodgings/{b[0]['id']}", json={"check_out": "2026-12-19"}).status_code == 400, "partenza non successiva all'arrivo: rifiutata (camera e scheda)")

    print("--- 7 sincronizzazione bidirezionale")
    s.put(f"{API}/lodgings/{mine('rossi')[0]['id']}", json={"check_out": "2026-12-20"})
    ok(next(o for o in room("105")["occupanti"] if o["cognome"] == "Rossi")["notti"] == 2, "data modificata dalla scheda di Rossi: camera aggiornata")
    s.put(f"{API}/lodgings/{mine('rossi')[0]['id']}", json={"check_out": "2026-12-21"})

    print("--- 4 recupero date già presenti")
    s.post(f"{API}/lodgings", json={"evento_id": EV, "persona_id": "hp_verdi", "check_in": "2026-12-20", "check_out": "2026-12-21"})
    r = s.post(f"{API}/hospitality/rooms/add", json={"host_lodging_id": mine("rossi")[0]["id"], "persona_id": "hp_verdi"})
    v = mine("verdi")
    ok(r.json().get("esito") == "aggiornata" and len(v) == 1 and v[0]["numero_camera"] == "105" and v[0]["check_in"] == "2026-12-20", "Verdi aveva già le date: recuperate, nessun doppione")
    ok(s.post(f"{API}/hospitality/rooms/add", json={"host_lodging_id": mine("rossi")[0]["id"], "persona_id": "hp_verdi"}).json()["esito"] == "già presente" and len(mine("verdi")) == 1, "seconda assegnazione alla stessa camera: nessun duplicato")

    print("--- 10 capienza per singola notte")
    rm = room("105")
    ok(len(rm["occupanti"]) == 3 and rm["notti_oltre_capienza"] == [] and rm["max_presenti"] == 2, "doppia con 3 persone nell'evento ma mai più di 2 insieme: nessuna segnalazione")
    s.put(f"{API}/hospitality/rooms/dates", json={"lodging_id": v[0]["id"], "check_in": "2026-12-19", "check_out": "2026-12-21"})
    ok(room("105")["notti_oltre_capienza"] == ["2026-12-19"], "sovrapposizione oltre la capienza segnalata per la notte del 19/12")
    s.put(f"{API}/hospitality/rooms/dates", json={"lodging_id": v[0]["id"], "check_in": None, "check_out": None})
    rm = room("105")
    ok(rm["date_mancanti"] and rm["notti_oltre_capienza"] == [], "date mancanti: verifica della camera segnalata come incompleta")
    s.put(f"{API}/hospitality/rooms/dates", json={"lodging_id": v[0]["id"], "check_in": "2026-12-20", "check_out": "2026-12-21"})

    print("--- 8 spostamento")
    s.post(f"{API}/lodgings", json={**base, "numero_camera": "106", "tipo_camera": "singola", "persona_id": "hp_neri", "check_in": "2026-12-18", "check_out": "2026-12-19"})
    r = s.post(f"{API}/hospitality/rooms/move", json={"lodging_id": v[0]["id"], "target_lodging_id": mine("neri")[0]["id"]})
    v = mine("verdi")
    ok(r.status_code == 200 and len(v) == 1 and v[0]["numero_camera"] == "106" and v[0]["tipo_camera"] == "singola" and v[0]["check_in"] == "2026-12-20", "Verdi spostata nella 106: date conservate, tipologia aggiornata")
    ok(len(room("105")["occupanti"]) == 2 and len(room("106")["occupanti"]) == 2, "camere 105 e 106 aggiornate")

    print("--- 9 rimozione")
    r = s.post(f"{API}/hospitality/rooms/unlink", json={"lodging_id": v[0]["id"]})
    v = mine("verdi")
    ok(r.status_code == 200 and len(v) == 1 and not v[0].get("numero_camera") and v[0]["check_in"] == "2026-12-20" and db.persons.count_documents({"id": "hp_verdi"}) == 1 and len(room("106")["occupanti"]) == 1, "Verdi rimossa dalla camera: anagrafica e pernottamento restano, solo il collegamento alla camera è tolto")
    s.put(f"{API}/lodgings/{mine('rossi')[0]['id']}", json={"occupanti": []})
    bb = mine("bianchi")
    ok(len(bb) == 1 and not bb[0].get("numero_camera") and bb[0]["check_in"] == "2026-12-19" and len(room("105")["occupanti"]) == 1, "occupante tolto dalla scheda di Rossi: Bianchi scollegato dalla camera, date conservate")
    s.put(f"{API}/lodgings/{mine('rossi')[0]['id']}", json={"occupanti": [{"persona_id": "hp_bianchi", "nome": "Luca Bianchi"}, {"persona_id": None, "nome": "Ospite Esterno"}]})
    rm = room("105")
    ok(len(mine("bianchi")) == 1 and mine("bianchi")[0]["check_in"] == "2026-12-19" and [o["cognome"] for o in rm["occupanti"]] == ["Bianchi", "Ospite Esterno", "Rossi"], "Bianchi riaggiunto: stesso pernottamento e stesse date; ospite esterno gestito")

    print("--- 6 dati già presenti")
    pv = s.get(f"{API}/events/{EV}/hospitality/sync-preview").json()
    ok([x["persona"] for x in pv["da_sincronizzare"]] == ["Blu Ida"] and "201" in pv["da_sincronizzare"][0]["camera"] and len(mine("blu")) == 0, "riepilogo: Blu occupa la 201 senza assegnazione; nulla modificato prima della conferma")
    ok(s.post(f"{API}/events/{EV}/hospitality/sync-apply", json={}).status_code == 400, "sincronizzazione solo con conferma esplicita")
    r = s.post(f"{API}/events/{EV}/hospitality/sync-apply", json={"confirm": True}).json()
    bl, g = mine("blu"), mine("gialli")
    ok(r["sincronizzate"] == 1 and len(bl) == 1 and bl[0]["numero_camera"] == "201" and bl[0].get("check_in") is None and g[0]["check_in"] == "2026-12-18", "Blu sincronizzata senza inventare date; dati di Gialli non sovrascritti")
    ok(s.get(f"{API}/events/{EV}/hospitality/sync-preview").json()["da_sincronizzare"] == [] and s.post(f"{API}/events/{EV}/hospitality/sync-apply", json={"confirm": True}).json()["sincronizzate"] == 0 and len(mine("blu")) == 1, "seconda esecuzione: nessun duplicato")
    s.post(f"{API}/lodgings", json={**base, "numero_camera": "300", "persona_id": "hp_neri"})
    db.lodgings.update_one({"id": "hlod_old"}, {"$push": {"occupanti": {"persona_id": "hp_neri", "nome": "Sara Neri"}}})
    pv = s.get(f"{API}/events/{EV}/hospitality/sync-preview").json()
    ok(len(pv["discordanti"]) == 1 and pv["discordanti"][0]["persona"] == "Neri Sara" and pv["da_sincronizzare"] == [], "dato discordante evidenziato e non modificato")

    print("--- 11 stampe/esportazioni e area personale")
    br = s.get(f"{API}/events/{EV}/briefing-live").json()
    txt = str(br)
    cam = next((c for st in br.get("sections", br).get("lodging_structures", br.get("lodging_structures", [])) for c in st["camere"] if c["numero"] == "105"), None) if "lodging_structures" in txt else None
    ok(cam is not None and {(o["cognome"], o["check_in"], o["check_out"]) for o in cam["ospiti"] if not o.get("esterno")} == {("Rossi", "2026-12-18", "2026-12-21"), ("Bianchi", "2026-12-19", "2026-12-20")}, "briefing: camera 105 con le date individuali")

    print("--- 12-14 duplicati, pasti, separazione")
    dup = [k for k, _, _ in PEOPLE if len({(x.get("struttura_id"), x.get("numero_camera")) for x in mine(k)}) != len(mine(k))]
    ok(not dup, "nessuna assegnazione duplicata")
    ok(db.meals.count_documents({"org_id": ORG}) == 1, "pasti invariati")
    ok(db.lodgings.count_documents({"org_id": ORG, "evento_id": EV2}) == 0 and s.get(f"{API}/events/{EV2}/hospitality").json()["camere"] == [], "altro evento: nessuna assegnazione creata")
    ok(db.lodgings.count_documents({"org_id": ORG2}) == 1 and all(o["persona_id"] != "hp_other" for o in room("105")["occupanti"]), "altra organizzazione: stessa camera 105 non mescolata")
    lid = mine("rossi")[0]["id"]
    ok(s2.put(f"{API}/hospitality/rooms/dates", json={"lodging_id": lid, "check_in": "2026-12-01", "check_out": "2026-12-02"}).status_code == 404
       and s2.post(f"{API}/hospitality/rooms/unlink", json={"lodging_id": lid}).status_code == 404 and s2.get(f"{API}/events/{EV}/hospitality/sync-preview").status_code == 404
       and s.post(f"{API}/hospitality/rooms/add", json={"host_lodging_id": lid, "persona_id": "hp_other"}).status_code == 400, "altra organizzazione: nessun accesso né modifica")
    print(f"\nRISULTATO: {sum(RES)}/{len(RES)} PASS")


{"seed": seed, "test": test, "clean": clean}[sys.argv[1]]()
print("done", sys.argv[1])
