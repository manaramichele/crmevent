"""Test isolati: mail con link generico, disponibilità, visibilità Briefing, duplicati, Colazione (solo sviluppo). Uso: python3 vis_seed.py seed|test|clean"""
import sys, subprocess, requests
from datetime import datetime, timezone
from pymongo import MongoClient
from dotenv import dotenv_values

env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + "/api"
ORG, EV, PW = "org_hosptest", "ev_hosptest", "HospTest2026!"
now = datetime.now(timezone.utc).isoformat()
RES = []
IS = ["python3", "/app/backend/tests/incarichi_seed.py"]
VIS = f"{API}/events/{EV}/general-briefing/visibility"


def ok(c, m):
    RES.append(bool(c)); print(("PASS " if c else "FAIL ") + m)


def login(email):
    s = requests.Session(); r = s.post(f"{API}/auth/login", json={"email": email, "password": PW}); assert r.status_code == 200, email; return s


def seed():
    subprocess.run(IS + ["seed"], check=True)
    s = login("hosptest.admin@example.com")
    db.events.update_one({"id": EV}, {"$set": {"fasce_disponibilita": {"2026-12-19": {"pomeriggio": {"start": "14:00", "end": "19:00"}}}}})
    # Verdi: due incarichi senza turni (il secondo con Team = Mansione) + disponibilità a fasce
    s.put(f"{API}/staff/hl_verdi", json={"ruolo": "Addetto segreteria", "orari": [], "incarichi_extra": [{"team_id": "t_fin", "ruolo": "Finish Line"}]})
    db.availabilities.update_one({"id": "av_verdi"}, {"$set": {"days": [{"date": "2026-12-20", "fasce": [{"id": "mattina"}, {"id": "pomeriggio"}]}, {"date": "2026-12-19", "fasce": [{"id": "pomeriggio"}]}]}})
    db.staff.update_one({"id": "hl_rossi"}, {"$set": {"team_id": "t_seg", "ruolo": "Coordinamento", "orari": [{"data": "2026-12-20", "dalle": "06:00", "alle": "10:00"}]}})
    # stessa struttura inserita due volte con indirizzi scritti in modo diverso + una omonima ma diversa
    S = lambda i, **k: db.structures.insert_one({"id": i, "org_id": ORG, "created_at": now, **k})  # noqa: E731
    S("st_vm1", nome="Villa Madrè Apartments", indirizzo="Viale delle Cascine, 142", citta="Pisa")
    S("st_vm2", nome="Villa Madrè Apartments", indirizzo="Viale delle Cascine, 142 - 144", cap="56122", citta="Pisa", provincia="Pisa", telefono="050 531605")
    S("st_vm3", nome="Villa Madrè Apartments", indirizzo="Via Roma 5", citta="Lucca")
    for i, (pid, sid) in enumerate((("hp_neri", "st_vm1"), ("hp_gialli", "st_vm2"), ("hp_blu", "st_vm2"), ("hp_bianchi", "st_vm3"))):
        db.lodgings.insert_one({"id": f"l_vm{i}", "org_id": ORG, "evento_id": EV, "persona_id": pid, "struttura_id": sid, "numero_camera": str(i + 1), "check_in": "2026-12-19", "check_out": "2026-12-21"})
    for i, (pid, tipo, sid, d0, ora) in enumerate((("hp_neri", "colazione", "st_vm1", "2026-12-20", "07:00"), ("hp_gialli", "colazione", "st_vm2", "2026-12-21", "07:30"), ("hp_blu", "colazione", "st_vm2", "2026-12-20", "07:00"),
                                                    ("hp_neri", "pranzo", "st_vm2", "2026-12-20", "13:00"), ("hp_blu", "cena", "st_hosptest", "2026-12-20", "20:00"))):
        db.meals.insert_one({"id": f"m_vm{i}", "org_id": ORG, "evento_id": EV, "persona_id": pid, "tipo_pasto": tipo, "struttura_id": sid, "data_inizio": d0, "data_fine": d0, "orario": ora, "note": "VEGANO personale", "created_at": now})


def test():
    s, s2 = login("hosptest.admin@example.com"), login("hosptest.admin2@example.com")
    U = {k: login(f"hosptest.{k}@example.com") for k in ("verdi", "rossi", "bianchi")}
    me = lambda k: U[k].get(f"{API}/me/events/{EV}").json()  # noqa: E731
    bri = lambda k: (U[k].get(f"{API}/me/events/{EV}/general-briefing").status_code, U[k].get(f"{API}/me/events/{EV}/general-briefing/pdf").status_code)  # noqa: E731
    mail = lambda pid, kind="nuovo": s.get(f"{API}/events/{EV}/staff-email-preview", params={"kind": kind, "role": "volunteer", "person_id": pid}).json()["html"]  # noqa: E731
    gb = lambda: s.get(f"{API}/events/{EV}/general-briefing").json()  # noqa: E731

    print("--- mail")
    h = mail("hp_verdi"); open("/tmp/mail_due_incarichi.html", "w").write(h)
    ok("Accedi alla tua area personale" in h and h.count('href="https://crmevent.it/accesso"') == 1 and ">https://crmevent.it/accesso<" in h and "token" not in h and "/attiva" not in h and "7 giorni" not in h and "Attiva il mio account" not in h, "pulsante «Accedi alla tua area personale» e link testuale: solo https://crmevent.it/accesso, nessun token, nessuna scadenza")
    ok("Al primo accesso, utilizza la tua email" in h and "schermata Home" in h and "briefing" not in h.lower() and "event-logo" in h, "nuovo testo di accesso; nessun link al Briefing; logo evento presente")
    ok("Orario da definire" not in h and "Segreteria · Addetto segreteria" in h and "Finish Line · Finish Line" not in h and ">Finish Line<" in h and "Primo incarico" in h and "Secondo incarico" in h, "due incarichi; Team e Mansione uguali mostrati una volta; nessun «Orario da definire»")
    ok(h.index("Sabato 19 dicembre – Pomeriggio (14:00–19:00)") < h.index("Domenica 20 dicembre – Mattina e Pomeriggio") and h.count("Disponibilità") == 1, "disponibilità dichiarate mostrate una sola volta, in ordine cronologico, con orari della fascia se configurati")
    h2 = mail("hp_rossi", "esistente"); open("/tmp/mail_turni.html", "w").write(h2)
    ok("20/12/2026 · 06:00 – 10:00" in h2 and "Disponibilità" not in h2 and "Incarichi" not in h2 and "Incarico" in h2, "persona con turni assegnati: turni sotto l'incarico, nessuna disponibilità")
    h3 = mail("hp_gialli", "esistente"); open("/tmp/mail_senza_disp.html", "w").write(h3)
    ok("Disponibilità" not in h3 and "Orario da definire" not in h3 and "Ristoro finale" in h3 and "crmevent.it/accesso" in h3, "persona senza disponibilità: nessuna riga vuota")
    r = s.post(f"{API}/persons/hp_nuovo/invite", json={"role": "volunteer", "force": True, "evento_id": EV})
    requests.post(f"{API}/auth/first-access", json={"email": "hosptest.nuovo@example.com"})
    ok(r.status_code == 200 and db.users.find_one({"email": "hosptest.nuovo@example.com"}).get("activation_token"), "primo accesso: la verifica dell'email resta con link temporaneo inviato separatamente")

    print("--- area personale")
    m = me("verdi")
    ok([(i["titolo"], i["label"]) for i in m["incarichi"]] == [("Primo incarico", "Segreteria · Addetto segreteria"), ("Secondo incarico", "Finish Line")] and [d["fasce"] for d in m["disponibilita"]] == ["Pomeriggio (14:00–19:00)", "Mattina e Pomeriggio"] and "Orario da definire" not in str(m), "area personale: due incarichi, disponibilità distinte dai turni")
    ok(me("rossi")["disponibilita"] == [] and me("rossi")["incarichi"][0]["orari"], "con turni assegnati: solo turni")

    print("--- Briefing: duplicati e colazione")
    d = gb()["data"]
    vm = [x for x in d["ospitalita"]["strutture"] if x["nome"].startswith("Villa Madr")]
    ok(len(vm) == 2 and sorted(x["indirizzo"] for x in vm)[1].startswith("Viale delle Cascine, 142 - 144, 56122 Pisa") and any(x["telefono"] == "050 531605" for x in vm) and any("Lucca" in x["indirizzo"] for x in vm), "Villa Madrè (Pisa) una sola scheda con indirizzo completo e telefono; l'omonima di Lucca resta distinta")
    ok(db.structures.count_documents({"org_id": ORG, "nome": "Villa Madrè Apartments"}) == 3 and db.lodgings.count_documents({"org_id": ORG, "struttura_id": "st_vm1"}) == 1, "nessuna struttura eliminata, assegnazioni invariate")
    c = d["colazione"]["luoghi"]
    ok(len(c) == 1 and c[0]["giorni"] == "20/12 – 21/12" and c[0]["orari"] == "07:00, 07:30" and "VEGANO" not in str(d) and [x["nome"] for x in d["pranzo"]["luoghi"]] == ["Villa Madrè Apartments"], "Colazione: una sola scheda per struttura con giorni e orari riepilogati; stessa struttura anche nel Pranzo; nessun dato personale")
    s.put(f"{API}/events/{EV}/general-briefing/settings", json={"sections": {"colazione": False}})
    off = "colazione" not in gb()["data"]
    s.put(f"{API}/events/{EV}/general-briefing/settings", json={"sections": {"colazione": True}, "colazione_note": "Colazione a buffet."})
    ok(off and gb()["data"]["colazione"]["note"] == "Colazione a buffet." and gb()["settings"]["sections"]["pranzo"] is True, "Colazione selezionabile e deselezionabile; altre sezioni invariate")
    pdf = s.get(f"{API}/events/{EV}/general-briefing/pdf").content; open("/tmp/briefing_vis.pdf", "wb").write(pdf)
    txt = subprocess.run(["pdftotext", "-layout", "/tmp/briefing_vis.pdf", "-"], capture_output=True, text=True).stdout
    ok(pdf[:4] == b"%PDF" and "Colazione" in txt and txt.count("142 - 144") >= 1 and "Viale delle Cascine, 142, Pisa" not in txt and "VEGANO" not in txt, "PDF: Colazione presente, Villa Madrè non duplicata")

    print("--- visibilità")
    v = gb()["visibility"]
    ok(v["published"] is False and v["count"] == 0 and bri("verdi") == (404, 404) and me("verdi")["briefing_visibile"] is False and s.get(f"{API}/events/{EV}/general-briefing/pdf").status_code == 200, "non pubblicato (predefinito): nessun Utente lo vede, nemmeno da URL o PDF diretto; il back-end sì")
    s.put(VIS, json={"published": True, "audience": {"staff": True}})
    ok(bri("rossi") == (200, 200) and me("rossi")["briefing_visibile"] and bri("verdi") == (404, 404) and not me("verdi")["briefing_visibile"], "pubblicato per tutto lo Staff: Staff sì, Volontari no")
    s.put(VIS, json={"audience": {"volontari": True}})
    ok(bri("verdi") == (200, 200) and bri("rossi") == (404, 404), "pubblicato per tutti i Volontari: Volontari sì, Staff no (sessione già attiva)")
    s.put(VIS, json={"audience": {"team_ids": ["t_fin"]}})
    ok(bri("verdi") == (200, 200) and bri("rossi") == (404, 404), "Team selezionati: Verdi (secondo incarico nella Finish Line) autorizzata")
    r = s.put(VIS, json={"audience": {"team_ids": ["t_fin"], "person_ids": ["hp_verdi", "hp_rossi", "hp_rossi"]}}).json()
    v = gb()["visibility"]
    ok(bri("rossi") == (200, 200) and len(v["authorized_ids"]) == len(set(v["authorized_ids"])) == r["count"] and "hp_verdi" in v["authorized_ids"], f"Team + singole persone combinati, {r['count']} autorizzati senza doppioni")
    s.put(VIS, json={"audience": {"team_ids": ["t_fin"]}})
    m = me("rossi")
    ok(bri("rossi") == (404, 404) and not m["briefing_visibile"] and m["incarichi"] and m["lodgings"], "revoca a una persona: Briefing e PDF non più accessibili; incarichi e ospitalità restano visibili")
    s.put(VIS, json={"published": False})
    ok(bri("verdi") == (404, 404) and not me("verdi")["briefing_visibile"], "pubblicazione sospesa: nessun Utente accede")
    acts = [a["action"] for a in db.audit_logs.find({"org_id": ORG, "action": {"$regex": "^briefing_"}}).sort("created_at", 1)]
    last = db.audit_logs.find_one({"org_id": ORG, "action": "briefing_suspended"})
    ok(acts.count("briefing_published") == 1 and acts.count("briefing_suspended") == 1 and acts.count("briefing_audience_changed") >= 4 and "hosptest.admin@example.com" in str(last) and last.get("created_at"), "storico: pubblicazione, sospensione e modifiche con amministratore, data e ora")
    ok(s2.put(VIS, json={"published": True}).status_code == 404 and U["verdi"].put(VIS, json={"published": True}).status_code == 403 and gb()["visibility"]["published"] is False, "altra organizzazione e Utenti non possono pubblicare")
    print(f"\nRISULTATO: {sum(RES)}/{len(RES)} PASS")


{"seed": seed, "test": test, "clean": lambda: (db.briefing_settings.delete_many({"org_id": ORG}), subprocess.run(IS + ["clean"], check=True))}[sys.argv[1]]()
print("done", sys.argv[1])
