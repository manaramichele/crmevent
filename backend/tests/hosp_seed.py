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
    for k in ("rossi", "bianchi"):
        db.users.insert_one({"user_id": f"user_hosptest_{k}", "email": f"hosptest.{k}@example.com", "name": k, "password_hash": h, "role": "staff", "auth_provider": "password",
                             "org_id": ORG, "person_id": f"hp_{k}", "telefono": "+393331112233", "welcome_demo": "done", "active": True, "accepted_terms_at": now, "created_at": now})
        db.memberships.insert_one({"id": uuid.uuid4().hex, "user_id": f"user_hosptest_{k}", "org_id": ORG, "role": "staff", "person_id": f"hp_{k}", "active": True, "permissions": {}, "created_at": now, "updated_at": now})
    db.structures.insert_one({"id": "st_hosptest2", "org_id": ORG, "nome": "Albergo Due", "tipologia": "Hotel", "indirizzo": "Via Monti 9", "citta": "Lucca", "created_at": now})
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
    extra(s, s2, hosp, room, pl, mine, base)
    print(f"\nRISULTATO: {sum(RES)}/{len(RES)} PASS")


def extra(s, s2, hosp, room, pl, mine, base):
    import io, subprocess, openpyxl
    def me(k):
        x = requests.Session(); assert x.post(f"{API}/auth/login", json={"email": f"hosptest.{k}@example.com", "password": PW}).status_code == 200
        r = x.get(f"{API}/me/events/{EV}"); assert r.status_code == 200, r.text
        return r.json()["lodgings"]
    def brief(cognome):
        br = s.get(f"{API}/events/{EV}/briefing-live").json()
        return [(st["nome"], c["numero"], o) for st in br["sections"]["lodging_structures"] for c in st["camere"] + [{"numero": None, "ospiti": st["da_assegnare"]}] for o in c["ospiti"] if o["cognome"] == cognome]
    rid, bid = mine("rossi")[0]["id"], mine("bianchi")[0]["id"]

    print("--- B1 briefing individuale (area personale)")
    mr, mb = me("rossi"), me("bianchi")
    ok(len(mr) == 1 and (mr[0]["struttura"]["nome"], mr[0]["struttura"]["indirizzo"], mr[0]["numero_camera"], mr[0]["tipo_camera"], mr[0]["check_in"], mr[0]["check_out"], mr[0]["notti"]) == ("Hotel Test", "Via Mare 1", "105", "doppia", "2026-12-18", "2026-12-21", 3), "area personale di Rossi: struttura, indirizzo, camera 105 doppia, 18-21/12, 3 notti")
    ok(len(mb) == 1 and (mb[0]["numero_camera"], mb[0]["check_in"], mb[0]["check_out"], mb[0]["notti"]) == ("105", "2026-12-19", "2026-12-20", 1) and "Mario Rossi" in mb[0]["compagni_camera"], "area personale di Bianchi: stessa camera, date proprie 19-20/12, 1 notte, vede il nome di Rossi")
    ok("occupanti" not in mb[0] and "2026-12-18" not in str(mb[0]) and not any(f in mb[0] for f in ("costo", "a_carico_di", "codice_prenotazione")), "Bianchi non vede le date di Rossi né i dati economici")

    print("--- B2 svuotamento date da scheda e da camera")
    r = s.put(f"{API}/lodgings/{bid}", json={"check_in": "", "check_out": None})
    b = mine("bianchi")[0]
    ok(r.status_code == 200 and b["check_in"] is None and b["check_out"] is None and next(o for o in room("105")["occupanti"] if o["cognome"] == "Bianchi")["date_mancanti"] and me("bianchi")[0]["date_mancanti"], "date svuotate dalla scheda: camera e area personale mostrano Date da completare")
    s.put(f"{API}/lodgings/{bid}", json={"check_in": "2026-12-19", "check_out": "2026-12-20"})
    s.put(f"{API}/hospitality/rooms/dates", json={"lodging_id": bid, "check_in": None, "check_out": None})
    ok(pl("bianchi")["lodgings"][0]["date_mancanti"] and mine("rossi")[0]["check_in"] == "2026-12-18", "date svuotate dalla camera: scheda aggiornata, date di Rossi intatte")
    s.put(f"{API}/lodgings/{bid}", json={"check_in": "2026-12-19", "check_out": "2026-12-20"})
    ok(brief("Bianchi")[0][2]["notti"] == 1 and brief("Rossi")[0][2]["notti"] == 3, "briefing evento: notti individuali")

    print("--- B3 camera multipla")
    s.post(f"{API}/lodgings", json={**base, "numero_camera": "400", "tipo_camera": "multipla", "persona_id": "hp_verdi", "check_in": "2026-12-18", "check_out": "2026-12-20"})
    vid = next(x for x in mine("verdi") if x.get("numero_camera") == "400")["id"]
    for k in ("gialli", "blu"):
        s.post(f"{API}/hospitality/rooms/add", json={"host_lodging_id": vid, "persona_id": f"hp_{k}"})
    gid = next(x for x in mine("gialli") if x.get("numero_camera") == "400")["id"]
    lid = next(x for x in mine("blu") if x.get("numero_camera") == "400")["id"]
    s.put(f"{API}/hospitality/rooms/dates", json={"lodging_id": gid, "check_in": "2026-12-18", "check_out": "2026-12-20"})
    s.put(f"{API}/hospitality/rooms/dates", json={"lodging_id": lid, "check_in": "2026-12-19", "check_out": "2026-12-21"})
    rm = room("400")
    ok(rm["capienza"] is None and rm["notti_oltre_capienza"] == [], "multipla senza posti letto: capienza non verificabile")
    ok(s.put(f"{API}/hospitality/rooms/capacity", json={"lodging_id": vid, "posti_letto": 0}).status_code == 400, "posti letto non validi rifiutati")
    s.put(f"{API}/hospitality/rooms/capacity", json={"lodging_id": vid, "posti_letto": 2})
    rm = room("400")
    ok(rm["capienza"] == 2 and rm["notti_oltre_capienza"] == ["2026-12-19"] and db.lodgings.count_documents({"org_id": ORG, "numero_camera": "400", "posti_letto": 2}) == 3, "multipla da 2 posti: superata solo la notte del 19/12 (3 presenti)")
    s.put(f"{API}/lodgings/{gid}", json={"posti_letto": 3})
    ok(room("400")["capienza"] == 3 and room("400")["notti_oltre_capienza"] == [], "posti letto portati a 3 dalla scheda: nessuna segnalazione")
    s.put(f"{API}/hospitality/rooms/capacity", json={"lodging_id": vid, "posti_letto": 2})
    ok(s2.put(f"{API}/hospitality/rooms/capacity", json={"lodging_id": vid, "posti_letto": 9}).status_code == 404, "altra organizzazione: non può cambiare i posti letto")

    print("--- B4 esportazioni")
    r = s.get(f"{API}/events/{EV}/hospitality/export", params={"format": "xlsx"})
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    sh = {n: [list(x) for x in wb[n].iter_rows(values_only=True)] for n in wb.sheetnames}
    ok(wb.sheetnames == ["Occupanti", "Camere", "Strutture", "Per notte"], "Excel: fogli Occupanti, Camere, Strutture, Per notte")
    occ = {x[0]: x for x in sh["Occupanti"][1:] if x[3] == "105"}
    ok(occ["Bianchi Luca"][1:8] == ["Hotel Test", "Via Mare 1, Pisa", "105", "Doppia", "19/12/2026", "20/12/2026", "1 notte"] and occ["Rossi Mario"][5:8] == ["18/12/2026", "21/12/2026", "3 notti"] and "Rossi Mario" in occ["Bianchi Luca"][8], "Excel occupanti: date individuali, 1 notte / 3 notti, altri occupanti")
    ok(any(x[1] == "400" and x[3] == 2 and "Capienza superata: 19/12/2026" in (x[8] or "") for x in sh["Camere"][1:]), "Excel camere: multipla con 2 posti letto e segnalazione")
    n19 = next(x for x in sh["Per notte"][1:] if x[0] == "19/12/2026" and x[2] == "400")
    n18 = next(x for x in sh["Per notte"][1:] if x[0] == "18/12/2026" and x[2] == "105")
    ok(n19[4] == 3 and n19[7] == "Capienza superata" and n18[4] == 1 and n18[6] == "Rossi Mario", "Excel per notte: presenti per singola notte")
    ht = next(x for x in sh["Strutture"][1:] if x[0] == "Hotel Test")
    ok(ht[2] == len([c for c in hosp()["camere"] if c["struttura_nome"] == "Hotel Test"]) and "1 notti" not in str(sh), "Excel strutture: numero camere corretto; mai «1 notti»")
    r = s.get(f"{API}/events/{EV}/hospitality/export", params={"format": "pdf"})
    open("/tmp/ospitalita.pdf", "wb").write(r.content)
    txt = subprocess.run(["pdftotext", "-layout", "/tmp/ospitalita.pdf", "-"], capture_output=True, text=True).stdout
    ok(r.content[:4] == b"%PDF" and all(t in txt for t in ("Riepilogo per camera", "Riepilogo per occupante", "Riepilogo per struttura", "Riepilogo per singola notte", "Bianchi Luca", "19/12/2026", "1 notte", "3 notti")) and "1 notti" not in txt, "PDF: quattro riepiloghi con date individuali e notti")
    ok(s2.get(f"{API}/events/{EV}/hospitality/export").status_code == 404, "altra organizzazione: esportazione negata")

    print("--- B5 aggiornamento dinamico del briefing")
    s.post(f"{API}/hospitality/rooms/move", json={"lodging_id": bid, "target_lodging_id": mine("neri")[0]["id"] if mine("neri")[0].get("numero_camera") == "106" else next(x for x in mine("neri") if x.get("numero_camera") == "106")["id"]})
    mb, mr = me("bianchi"), me("rossi")
    ok((mb[0]["numero_camera"], mb[0]["tipo_camera"], mb[0]["check_in"], mb[0]["check_out"], mb[0]["notti"]) == ("106", "singola", "2026-12-19", "2026-12-20", 1) and "Rossi" not in (mb[0]["compagni_camera"] or "") and "Neri" in mb[0]["compagni_camera"], "spostamento: area personale di Bianchi mostra subito camera 106, stesse date")
    ok("Bianchi" not in (mr[0]["compagni_camera"] or ""), "spostamento: Bianchi non compare più tra gli occupanti visti da Rossi")
    ok(brief("Bianchi")[0][1] == "106", "spostamento: briefing evento aggiornato")
    s.put(f"{API}/lodgings/{bid}", json={"struttura_id": "st_hosptest2", "struttura_nome": "Albergo Due", "indirizzo": "Via Monti 9", "numero_camera": "7", "tipo_camera": "singola"})
    mb = me("bianchi")
    ok((mb[0]["struttura"]["nome"], mb[0]["struttura"]["indirizzo"], mb[0]["numero_camera"], mb[0]["check_in"]) == ("Albergo Due", "Via Monti 9", "7", "2026-12-19") and brief("Bianchi")[0][0] == "Albergo Due" and len(mine("neri")) == len([x for x in mine("neri") if x.get("struttura_id") != "st_hosptest2"]), "cambio struttura: area personale e briefing aggiornati, Neri non spostata")
    s.put(f"{API}/lodgings/{rid}", json={"check_in": "2026-12-17"})
    ok(me("rossi")[0]["notti"] == 4 and brief("Rossi")[0][2]["check_in"] == "2026-12-17", "modifica arrivo dalla scheda: 4 notti in area personale e briefing")
    s.put(f"{API}/hospitality/rooms/dates", json={"lodging_id": rid, "check_in": "2026-12-18", "check_out": "2026-12-20"})
    ok(me("rossi")[0]["notti"] == 2 and brief("Rossi")[0][2]["check_out"] == "2026-12-20", "modifica partenza dalla camera: 2 notti in area personale e briefing")
    s.post(f"{API}/hospitality/rooms/add", json={"host_lodging_id": rid, "persona_id": "hp_gialli"})
    ok("Ugo Gialli" in me("rossi")[0]["compagni_camera"], "occupante aggiunto: visibile a Rossi")
    s.post(f"{API}/hospitality/rooms/unlink", json={"lodging_id": next(x for x in mine("gialli") if x.get("numero_camera") == "105")["id"]})
    ok("Gialli" not in (me("rossi")[0]["compagni_camera"] or ""), "occupante rimosso: non più visibile a Rossi")
    s.post(f"{API}/hospitality/rooms/unlink", json={"lodging_id": bid})
    mb = me("bianchi")
    ok(len(mb) == 1 and not mb[0].get("numero_camera") and not mb[0].get("compagni_camera") and brief("Bianchi")[0][1] is None, "assegnazione camera rimossa: area personale senza camera, briefing «camera da assegnare»")
    r = s.delete(f"{API}/lodgings/{bid}")
    ok(r.status_code == 200 and me("bianchi") == [] and brief("Bianchi") == [], "pernottamento eliminato dalla scheda: sparisce da area personale e briefing")
    ok(db.meals.count_documents({"org_id": ORG}) == 1 and s.get(f"{API}/events/{EV}/briefing-live").json()["stats"]["pasti"] == 1, "pasti invariati e ancora presenti nel briefing")
    ok(all(len({(x.get("struttura_id"), x.get("numero_camera")) for x in mine(k)}) == len(mine(k)) for k, _, _ in PEOPLE), "nessun duplicato dopo tutte le operazioni")


{"seed": seed, "test": test, "clean": clean}[sys.argv[1]]()
print("done", sys.argv[1])
