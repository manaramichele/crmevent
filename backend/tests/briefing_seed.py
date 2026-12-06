"""Scenari di prova del Briefing generale (solo sviluppo). Uso: python3 briefing_seed.py seed|pdf|test|clean"""
import sys, io, subprocess, requests
from datetime import datetime, timezone
from pymongo import MongoClient
from dotenv import dotenv_values

env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + "/api"
ORG, PW = "org_hosptest", "HospTest2026!"
now = datetime.now(timezone.utc).isoformat()
RES = []
AS = ["python3", "/app/backend/tests/access_seed.py"]
EVS = {"A": "ev_bA", "B": "ev_hosptest", "C": "ev_bC", "D": "ev_bD"}
LOREM = "Ritrovo presso la segreteria organizzativa. Presentarsi con abbigliamento Staff e documento di riconoscimento. Seguire le indicazioni dei Team Leader."


def ok(c, m):
    RES.append(bool(c)); print(("PASS " if c else "FAIL ") + m)


def login(email):
    s = requests.Session(); s.post(f"{API}/auth/login", json={"email": email, "password": PW}); return s


def seed():
    subprocess.run(AS + ["seed"], check=True)
    s = login("hosptest.admin@example.com")
    sys.path.insert(0, "/app/backend/tests"); sys.argv[1] = "noop"
    db.organizations.update_one({"id": ORG}, {"$set": {"nome": "ASD Corri Pisa"}})
    db.persons.update_many({"org_id": ORG}, {"$set": {"cellulare": "+39 333 111 2233"}})
    gpx = db.event_maps.find_one({"org_id": ORG, "gpx_url": {"$nin": [None, ""]}})["gpx_url"]
    logo = db.events.find_one({"id": "ev_hosptest"})["logo_url"]
    T = lambda eid, i, nome, **k: db.teams.insert_one({"id": f"t_{eid}_{i}", "org_id": ORG, "evento_id": eid, "nome": nome, "created_at": now, **k})  # noqa: E731
    ST = lambda i, nome, ind, citta, **k: db.structures.insert_one({"id": f"st_b{i}", "org_id": ORG, "nome": nome, "indirizzo": ind, "cap": "56100", "citta": citta, "provincia": "PI", "created_at": now, **k})  # noqa: E731
    ML = lambda eid, i, tipo, sid, d0, d1, ora, pid="hp_rossi": db.meals.insert_one({"id": f"m_{eid}_{i}", "org_id": ORG, "evento_id": eid, "persona_id": pid, "tipo_pasto": tipo, "struttura_id": sid, "data_inizio": d0, "data_fine": d1, "orario": ora, "note": "CELIACO - nota personale", "created_at": now})  # noqa: E731
    for i, (n, ind, c, k) in enumerate([("Ristorante La Torre", "Piazza dei Miracoli 4", "Pisa", {"telefono": "050 123456"}), ("Trattoria Da Gino", "Via Roma 21", "Pisa", {}), ("Mensa Palasport", "Via Atleti 2", "Pisa", {"telefono": "050 777888"}),
                                    ("Hotel Arno", "Lungarno Pacinotti 10", "Pisa", {"telefono": "050 998877", "note": "Check-in dalle 14:00, check-out entro le 10:30.", "google_maps_url": "https://maps.app.goo.gl/hotelarno"}),
                                    ("Ostello San Rossore", "Viale delle Cascine 60", "Pisa", {}), ("B&B Il Campanile", "Via Santa Maria 88", "Pisa", {"telefono": "050 445566"}), ("Agriturismo Le Vigne", "Strada del Vino 3", "Calci", {}),
                                    ("Pizzeria Il Ponte", "Ponte di Mezzo 1", "Pisa", {}), ("Circolo ARCI Porta a Mare", "Via Livornese 12", "Pisa", {})]):
        ST(i, n, ind, c, **k)
    # ---- B: evento completo (ev_hosptest)
    db.events.update_one({"id": "ev_hosptest"}, {"$set": {"nome": "Maratona di Pisa", "edizione": "2026", "localita": "Piazza dei Miracoli", "citta": "Pisa", "provincia": "PI", "ora_inizio": "09:00", "ora_fine": "15:00",
        "descrizione": "Ventisettesima edizione della maratona cittadina, con mezza maratona e family run. Partenza e arrivo in Piazza dei Miracoli.", "telefono": "050 112233", "email": "segreteria@maratonapisa.example", "responsabile": "Segreteria organizzativa",
        "giorni_descrizioni": {"2026-12-18": "Allestimento villaggio gara e consegna materiali (14:00–19:00).", "2026-12-19": "Expo e ritiro pettorali 10:00–19:00. Riunione Team Leader ore 18:00.", "2026-12-20": "Gara: ritrovo Staff ore 6:30, partenza ore 9:00, premiazioni ore 13:00.", "2026-12-21": "Disallestimento dalle 8:00."}}})
    for i, (n, lead, vice, tel) in enumerate([("Partenza e Arrivo", "hp_rossi", ["hp_verdi"], True), ("Ristori", "hp_neri", [], True), ("Segreteria", "hp_gialli", ["hp_blu", "hp_bianchi"], False)]):
        T("ev_hosptest", i, n, responsabile_id=lead, vice_ids=vice, mostra_telefono=tel)
    db.teams.update_one({"org_id": ORG, "nome": "Team Percorso"}, {"$set": {"responsabile_id": "hp_bianchi", "mostra_telefono": True}})
    db.lodgings.insert_one({"id": "l_b1", "org_id": ORG, "evento_id": "ev_hosptest", "persona_id": "hp_rossi", "struttura_id": "st_b3", "numero_camera": "12", "tipo_camera": "doppia", "check_in": "2026-12-18", "check_out": "2026-12-21"})
    db.lodgings.insert_one({"id": "l_b2", "org_id": ORG, "evento_id": "ev_hosptest", "persona_id": "hp_bianchi", "struttura_id": "st_b4", "numero_camera": "3", "check_in": "2026-12-19", "check_out": "2026-12-20"})
    ML("ev_hosptest", 1, "pranzo", "st_b2", "2026-12-19", "2026-12-20", "12:30"); ML("ev_hosptest", 2, "pranzo", "st_b2", "2026-12-20", "2026-12-20", "13:30", "hp_bianchi")
    ML("ev_hosptest", 3, "cena", "st_b0", "2026-12-18", "2026-12-19", "20:00"); ML("ev_hosptest", 4, "cena", "st_b1", "2026-12-20", "2026-12-20", "20:30"); ML("ev_hosptest", 5, "colazione", "st_b3", "2026-12-19", "2026-12-21", "07:00")
    s.put(f"{API}/events/ev_hosptest/general-briefing/settings", json={"info_extra": "Tutto lo Staff indossa la maglia ufficiale e il pass identificativo.", "ospitalita_note": "Le camere sono prenotate a nome dell'organizzazione.",
        "pranzo_note": "Presentare il pass Staff all'ingresso.", "operative": [{"titolo": "Parcheggi", "testo": "Parcheggio Staff in via Pietrasantina (navetta ogni 15 minuti)."}, {"titolo": "Ritiro abbigliamento Staff", "testo": "Venerdì 18/12 dalle 15:00 alle 19:00 presso la segreteria."},
        {"titolo": "Sicurezza", "testo": "Per emergenze sanitarie contattare subito la centrale operativa dell'evento. Numero unico di emergenza 112."}, {"titolo": "Nota nascosta", "testo": "NON DEVE COMPARIRE", "on": False}],
        "contatti": [{"titolo": "Centrale operativa", "testo": "Attiva dalle 6:00 alle 16:00", "telefono": "050 000111"}, {"titolo": "Direttore di gara", "telefono": "+39 333 000 1122"}]})
    for eid in ("ev_hosptest", "ev_bC"):
        s.put(f"{API}/events/{eid}/general-briefing/visibility", json={"published": True, "audience": {"staff": True, "volontari": True}})
    # ---- A: semplice
    db.events.insert_one({"id": "ev_bA", "org_id": ORG, "nome": "Camminata di Primavera", "data_inizio": "2027-04-11", "data_fine": "2027-04-11", "citta": "Calci", "descrizione": "Camminata non competitiva di 6 km aperta a tutti.", "ora_inizio": "09:30", "logo_url": logo, "created_at": now})
    T("ev_bA", 0, "Iscrizioni", responsabile_id="hp_verdi"); T("ev_bA", 1, "Percorso", responsabile_id="hp_neri")
    # ---- C: complesso
    db.events.insert_one({"id": "ev_bC", "org_id": ORG, "nome": "Giro della Toscana Running Festival", "edizione": "10ª edizione", "data_inizio": "2027-06-03", "data_fine": "2027-06-06", "localita": "Cittadella dello Sport", "indirizzo": "Via Atleti 2", "citta": "Pisa", "provincia": "PI", "logo_url": logo,
        "descrizione": "Quattro giorni di gare su strada e trail con villaggio, expo e area famiglie. " * 3, "telefono": "050 112233", "email": "info@girotoscana.example", "ora_inizio": "08:00", "ora_fine": "20:00",
        "giorni_descrizioni": {f"2027-06-0{d}": t for d, t in ((3, "Apertura villaggio ore 15:00. Briefing tecnico ore 18:30."), (4, "Trail 25 km ore 8:00. Kids run ore 16:00."), (5, "Mezza maratona ore 9:00. Pasta party ore 19:30."), (6, "10 km cittadina ore 9:30. Premiazioni e chiusura ore 13:00."))}, "created_at": now})
    names = ["Accoglienza", "Allestimenti", "Antidoping", "Area Bimbi", "Cronometraggio", "Deposito borse", "Expo", "Logistica", "Media e Stampa", "Medico", "Navette", "Partenza", "Percorso Trail", "Premiazioni", "Ristori", "Sicurezza", "Speaker", "Arrivo"]
    ppl = ["hp_rossi", "hp_bianchi", "hp_verdi", "hp_neri", "hp_gialli", "hp_blu"]
    for i, n in enumerate(names):
        T("ev_bC", i, n, responsabile_id=ppl[i % 6], vice_ids=[ppl[(i + 1) % 6]] if i % 3 == 0 else [], mostra_telefono=i % 2 == 0)
    for i, (n, kw) in enumerate([("Trail 25 km", {"gpx_url": gpx, "distanza": 25, "descrizione": "Percorso collinare con 900 m di dislivello.", "note": "Presidio fisso ai km 8 e 17."}), ("Mezza maratona", {"gpx_url": gpx, "distanza": 21.1, "google_maps_url": "https://maps.app.goo.gl/mezza", "descrizione": "Circuito cittadino omologato."}),
                                ("10 km cittadina", {"gpx_url": gpx, "distanza": 10}), ("Parcheggio P3 Staff", {"google_maps_url": "https://maps.app.goo.gl/p3staff", "descrizione": "Accesso riservato con pass."}), ("Area riservata Team Medico", {"google_maps_url": "https://maps.app.goo.gl/medico", "visibilita": "team", "team_id": "t_ev_bC_9"})]):
        db.event_maps.insert_one({"id": f"map_bC_{i}", "org_id": ORG, "evento_id": "ev_bC", "nome": n, "created_at": now, **kw})
    for i, sid in enumerate(["st_b3", "st_b4", "st_b5", "st_b6", "st_hosptest"]):
        db.lodgings.insert_one({"id": f"l_c{i}", "org_id": ORG, "evento_id": "ev_bC", "persona_id": ppl[i], "struttura_id": sid, "numero_camera": str(100 + i), "check_in": "2027-06-03", "check_out": "2027-06-06"})
    for i, (tipo, sid, d0, d1, ora) in enumerate([("pranzo", "st_b2", "2027-06-03", "2027-06-04", "12:30"), ("pranzo", "st_b7", "2027-06-05", "2027-06-05", "13:00"), ("pranzo", "st_b8", "2027-06-06", "2027-06-06", "13:30"), ("pranzo", "st_b1", "2027-06-04", "2027-06-04", "12:00"),
                                                  ("cena", "st_b0", "2027-06-03", "2027-06-03", "20:00"), ("cena", "st_b1", "2027-06-04", "2027-06-04", "20:00"), ("cena", "st_b2", "2027-06-05", "2027-06-05", "19:30"), ("cena", "st_b7", "2027-06-06", "2027-06-06", "20:30")]):
        ML("ev_bC", i, tipo, sid, d0, d1, ora, ppl[i % 6])
    s.put(f"{API}/events/ev_bC/general-briefing/settings", json={"operative": [{"titolo": t, "testo": LOREM} for t in ("Parcheggi", "Ritiro abbigliamento Staff", "Punti di ritrovo", "Accessi alle aree operative", "Segreteria organizzativa", "Indicazioni di sicurezza", "Comunicazioni generali")],
        "contatti": [{"titolo": f"Referente {x}", "telefono": f"050 55{i}0{i}"} for i, x in enumerate(("logistica", "sicurezza", "sanitario", "navette", "stampa"))], "programma_extra": "Il programma può subire variazioni in caso di maltempo."})
    # ---- D: informazioni mancanti (nessun logo, sezioni vuote)
    db.events.insert_one({"id": "ev_bD", "org_id": ORG, "nome": "Evento in preparazione", "data_inizio": "2027-09-12", "created_at": now})
    T("ev_bD", 0, "Team senza responsabile")
    db.event_maps.insert_one({"id": "map_bD_0", "org_id": ORG, "evento_id": "ev_bD", "nome": "Punto di ritrovo", "google_maps_url": "https://maps.app.goo.gl/ritrovo", "created_at": now})
    for eid in ("ev_bA", "ev_bC", "ev_bD"):
        db.staff.insert_one({"id": f"hl_{eid}_r", "org_id": ORG, "persona_id": "hp_rossi", "evento_id": eid, "categoria": "staff", "stato": "confermato", "created_at": now})


def pdf():
    s = login("hosptest.admin@example.com")
    for k, eid in EVS.items():
        r = s.get(f"{API}/events/{eid}/general-briefing/pdf")
        open(f"/tmp/briefing_{k}.pdf", "wb").write(r.content)
        pages = subprocess.run(["pdfinfo", f"/tmp/briefing_{k}.pdf"], capture_output=True, text=True).stdout
        print(k, eid, r.status_code, r.headers.get("content-disposition"), f"{len(r.content) / 1024:.0f} KB", [l for l in pages.splitlines() if l.startswith("Pages")])


def test():
    s, s2, sr, sb = login("hosptest.admin@example.com"), login("hosptest.admin2@example.com"), login("hosptest.rossi@example.com"), login("hosptest.bianchi@example.com")
    txt = lambda k: subprocess.run(["pdftotext", "-layout", f"/tmp/briefing_{k}.pdf", "-"], capture_output=True, text=True).stdout  # noqa: E731
    pdf()
    g = s.get(f"{API}/events/ev_hosptest/general-briefing").json()
    d, raw = g["data"], str(g["data"])
    ok(list(k for k in ("info", "programma", "organigramma", "percorsi", "ospitalita", "pranzo", "cena", "operative", "contatti") if d.get(k)) == ["info", "programma", "organigramma", "percorsi", "ospitalita", "pranzo", "cena", "operative", "contatti"], "B: tutte le sezioni presenti nell'ordine previsto")
    og = {t["team"]: t for t in d["organigramma"]}
    ok([t["team"] for t in d["organigramma"]] == sorted(og, key=str.lower) and og["Partenza e Arrivo"]["leader"] == "Mario Rossi" and og["Partenza e Arrivo"]["vice"] == ["Anna Verdi"] and og["Partenza e Arrivo"]["telefono"] and og["Segreteria"]["telefono"] is None
       and not any(k in raw for k in ("membri", "staff_count", "volontari_count")), "organigramma: Team in ordine alfabetico, Team Leader, vice, telefono solo se autorizzato, nessun conteggio o elenco componenti")
    ok(not any(x in raw for x in ("numero_camera", "check_in", "persona_id", "CELIACO", "occupanti", " notti")) and [x["nome"] for x in d["ospitalita"]["strutture"]] == ["Hotel Arno", "Hotel Test", "Ostello San Rossore"], "ospitalità: solo strutture, nessun nome, camera, data individuale")
    ok([(x["nome"], x["giorni"], x["orari"]) for x in d["pranzo"]["luoghi"]] == [("Mensa Palasport", "19/12 – 20/12", "12:30, 13:30")] and [x["nome"] for x in d["cena"]["luoghi"]] == ["Ristorante La Torre", "Trattoria Da Gino"], "pranzo e cena: luoghi, giorni e orari in ordine cronologico, senza persone né quantità")
    ok("NON DEVE COMPARIRE" not in raw and [o["titolo"] for o in d["operative"]] == ["Parcheggi", "Ritiro abbigliamento Staff", "Sicurezza"] and "Percorso 5 km" not in raw and "Bozza" not in raw, "informazioni operative selezionabili; percorsi riservati a un Team o non inseriti esclusi")
    ok(d["access_url"].endswith("/accesso") and "token" not in raw.lower() and d["filename"] == "Briefing_Maratona_di_Pisa_2026.pdf", "link generico di accesso, nessun token; nome file Briefing_Maratona_di_Pisa_2026.pdf")
    # aggiornamento automatico
    s.put(f"{API}/teams/t_ev_hosptest_1", json={"nome": "Ristori", "evento_id": "ev_hosptest", "responsabile_id": "hp_blu"})
    s.put(f"{API}/structures/st_b3", json={"nome": "Hotel Arno Palace", "indirizzo": "Lungarno Pacinotti 10", "citta": "Pisa"})
    d2 = s.get(f"{API}/events/ev_hosptest/general-briefing").json()["data"]
    ok(next(t for t in d2["organigramma"] if t["team"] == "Ristori")["leader"] == "Ida Blu" and "Hotel Arno Palace" in [x["nome"] for x in d2["ospitalita"]["strutture"]], "cambio Team Leader e struttura: Briefing aggiornato subito")
    s.put(f"{API}/events/ev_hosptest/general-briefing/settings", json={"sections": {"cena": False}})
    ok("cena" not in s.get(f"{API}/events/ev_hosptest/general-briefing").json()["data"] and db.briefing_settings.count_documents({"org_id": ORG, "event_id": "ev_hosptest"}) == 1, "sezione disattivata dall'organizzatore: esclusa; un solo Briefing per evento")
    s.put(f"{API}/events/ev_hosptest/general-briefing/settings", json={"sections": {"cena": True}})
    # area personale e separazione
    m = sr.get(f"{API}/me/events/ev_hosptest/general-briefing"); mb = sb.get(f"{API}/me/events/ev_hosptest/general-briefing")
    ok(m.status_code == 200 and mb.status_code == 200 and {k: v for k, v in m.json().items() if k != "updated_at"} == {k: v for k, v in mb.json().items() if k != "updated_at"}, "area personale: Rossi e Bianchi vedono lo stesso identico Briefing generale")
    ok(sr.get(f"{API}/me/events/ev_hosptest/general-briefing/pdf").content[:4] == b"%PDF" and sb.get(f"{API}/me/events/ev_bC/general-briefing").status_code == 404 and requests.get(f"{API}/me/events/ev_hosptest/general-briefing").status_code == 401, "PDF scaricabile dall'area personale; evento non assegnato o senza login: negato")
    ok(all(s2.get(f"{API}/events/ev_hosptest/general-briefing{x}").status_code == 404 for x in ("", "/pdf")) and s2.put(f"{API}/events/ev_hosptest/general-briefing/settings", json={"info_extra": "x"}).status_code == 404
       and sr.get(f"{API}/events/ev_hosptest/general-briefing").status_code == 403, "altra organizzazione e Utenti: nessun accesso alla gestione del Briefing")
    ok(sr.get(f"{API}/me/events/ev_hosptest").json()["lodgings"][0]["numero_camera"] == "105", "area personale individuale invariata (camera, date, pasti)")
    # PDF
    tb, tc, td, ta = txt("B"), txt("C"), txt("D"), txt("A")
    ok(all(x in tb for x in ("BRIEFING GENERALE", "Maratona di Pisa", "Organigramma", "Percorsi e mappe", "Ospitalità", "Pranzo", "Cena", "Informazioni operative", "Contatti utili", "Area personale CRMEvent", "Pagina 1 di", "Powered by CRMEvent")), "PDF B: intestazione, tutte le sezioni, numerazione e piè di pagina")
    ok(not any(x in tb + tc for x in ("CELIACO", "Camera 12", " notti", "NON DEVE COMPARIRE", "Area riservata Team Medico")), "PDF B e C: nessuna informazione individuale o riservata")
    ok("Percorsi e mappe" not in ta and "Ospitalità" not in ta and "Pranzo" not in ta and "Organigramma" in ta, "PDF A: sezioni vuote non mostrate")
    ok("da definire" in td and "Ospitalità" not in td and "Programma" not in td and "Punto di ritrovo" in td, "PDF D: senza logo, sezioni non compilate assenti, Team senza responsabile gestito")
    import fitz
    for k in EVS:
        doc = fitz.open(f"/tmp/briefing_{k}.pdf")
        blank = [i + 1 for i, p in enumerate(doc) if len(p.get_text().replace("Powered by CRMEvent", "").strip()) < 80]
        links = [l["uri"] for p in doc for l in p.get_links() if l.get("uri")]
        ok(not blank and any("/accesso" in u for u in links) and all(u.startswith(("https://", "tel:")) for u in links), f"PDF {k}: {len(doc)} pagine, nessuna pagina vuota, {len(links)} collegamenti cliccabili")
    print(f"\nRISULTATO: {sum(RES)}/{len(RES)} PASS")


def clean():
    db.briefing_settings.delete_many({"org_id": {"$in": [ORG, "org_hosptest2"]}})
    subprocess.run(AS + ["clean"], check=True)


{"seed": seed, "pdf": pdf, "test": test, "clean": clean}[sys.argv[1]]()
print("done", sys.argv[1])
