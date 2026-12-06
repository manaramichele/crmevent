"""Test isolati accesso Utenti / link generico / logo mail (solo sviluppo). Uso: python3 access_seed.py seed|test|clean"""
import sys, io, uuid, time, subprocess, requests
from datetime import datetime, timezone
from pymongo import MongoClient
from dotenv import dotenv_values

env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
BASE = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL']; API = BASE + "/api"
ORG, ORG2, EV, PW = "org_hosptest", "org_hosptest2", "ev_hosptest", "HospTest2026!"
now = datetime.now(timezone.utc).isoformat()
RES = []
HS = ["python3", "/app/backend/tests/routes_seed.py"]
NEW = "hosptest.nuovo@example.com"


def ok(c, m):
    RES.append(bool(c)); print(("PASS " if c else "FAIL ") + m)


def login(email, pw=PW, **kw):
    s = requests.Session(); r = s.post(f"{API}/auth/login", json={"email": email, "password": pw, **kw}); return s, r


def seed():
    subprocess.run(HS + ["seed"], check=True)
    s, _ = login("hosptest.admin@example.com")
    from PIL import Image
    buf = io.BytesIO(); im = Image.new("RGB", (600, 200), (13, 148, 136)); im.paste((255, 255, 255), (40, 60, 560, 140)); im.save(buf, "WEBP")
    up = s.post(f"{API}/upload", files={"file": ("logo-evento.webp", buf.getvalue(), "image/webp")}).json()
    db.events.update_one({"id": EV}, {"$set": {"logo_url": up["url"]}})
    # anagrafiche con email (stessa email di Rossi anche nella seconda organizzazione)
    db.persons.update_one({"id": "hp_rossi"}, {"$set": {"email": "hosptest.rossi@example.com", "last_invite_at": now, "invite_status": "account_attivato"}})
    db.persons.update_one({"id": "hp_bianchi"}, {"$set": {"email": "hosptest.bianchi@example.com", "last_invite_at": now, "invite_status": "account_attivato"}})
    db.persons.insert_one({"id": "hp_nuovo", "org_id": ORG, "nome": "Nora", "cognome": "Nuovo", "email": NEW, "created_at": now})
    db.staff.insert_one({"id": "hl_nuovo", "org_id": ORG, "persona_id": "hp_nuovo", "evento_id": EV, "categoria": "volontario", "ruolo": "Ristoro", "stato": "confermato", "created_at": now})
    db.events.insert_one({"id": "ev_org2", "org_id": ORG2, "nome": "Evento Org Due", "data_inizio": "2027-03-01", "data_fine": "2027-03-01", "stato": "pianificato", "created_at": now})
    db.events.insert_one({"id": "ev_org2_secret", "org_id": ORG2, "nome": "Evento Riservato Org Due", "data_inizio": "2027-04-01", "created_at": now})
    db.persons.insert_one({"id": "hp_rossi_org2", "org_id": ORG2, "nome": "Mario", "cognome": "Rossi", "email": "Hosptest.Rossi@example.com", "created_at": now})
    db.staff.insert_one({"id": "hl_rossi_org2", "org_id": ORG2, "persona_id": "hp_rossi_org2", "evento_id": "ev_org2", "categoria": "staff", "ruolo": "Speaker", "stato": "confermato", "created_at": now})
    db.events.update_one({"id": "ev_hosptest2"}, {"$set": {"data_inizio": "2020-01-10", "data_fine": "2020-01-11"}})


def test():
    s, _ = login("hosptest.admin@example.com")
    s2, _ = login("hosptest.admin2@example.com")
    evs = lambda x: sorted(e["event"]["nome"] for e in x.get(f"{API}/me/events").json()["events"])  # noqa: E731

    R1 = ["Hosp Altro Evento", "Hosp Maratona Test"]
    print("--- Primo accesso")
    r0 = requests.post(f"{API}/auth/first-access", json={"email": "sconosciuto.hosptest@example.com"})
    r1 = requests.post(f"{API}/auth/first-access", json={"email": NEW})
    ok(r0.status_code == r1.status_code == 200 and r0.json() == r1.json() == {"ok": True} and not db.users.find_one({"email": NEW}), "email sconosciuta o solo in anagrafica (mai invitata): stessa risposta neutra, nessun account creato")
    ok(login(NEW, "qualsiasi")[1].status_code == 401, "nessun accesso senza invito dell'organizzazione")
    r = s.post(f"{API}/persons/hp_nuovo/invite", json={"role": "volunteer", "force": True, "evento_id": EV})
    u = db.users.find_one({"email": NEW})
    ok(r.status_code == 200 and u and not u.get("password_hash") and db.users.count_documents({"email": NEW}) == 1, f"invito dell'organizzazione: account predisposto senza password ({r.status_code})")
    db.users.update_one({"email": NEW}, {"$set": {"activation_token": None}})
    r = requests.post(f"{API}/auth/first-access", json={"email": NEW.upper()}); time.sleep(1.5)
    tok = db.users.find_one({"email": NEW}).get("activation_token")
    ok(r.json() == {"ok": True} and tok, "Primo accesso: generato un link temporaneo di verifica (inviato solo via email)")
    requests.post(f"{API}/auth/first-access", json={"email": NEW}); time.sleep(1)
    ok(db.users.find_one({"email": NEW})["activation_token"] == tok, "richieste ripetute ravvicinate: nessun nuovo invio")
    ok(requests.post(f"{API}/auth/activate", json={"token": "sbagliato", "password": "Password123!"}).status_code == 400
       and requests.post(f"{API}/auth/activate", json={"token": tok, "password": "corta"}).status_code == 400, "link non valido o password troppo corta: rifiutati")
    r = requests.post(f"{API}/auth/activate", json={"token": tok, "password": "NuovaPass2026!"})
    ok(r.status_code == 200 and db.persons.count_documents({"email": NEW}) == 1 and db.users.find_one({"email": NEW})["person_id"] == "hp_nuovo", "password impostata: account collegato all'anagrafica esistente, nessun doppione")
    ok(requests.post(f"{API}/auth/activate", json={"token": tok, "password": "AltraPass2026!"}).status_code == 400, "link di verifica utilizzabile una sola volta")

    print("--- Accessi successivi, più eventi, recupero password")
    sn, r = login(NEW, "NuovaPass2026!", remember=True)
    ok(r.status_code == 200 and evs(sn) == ["Hosp Maratona Test"] and sn.get(f"{API}/events/{EV}/hospitality").status_code == 403, "accesso con email e password: solo i propri eventi, nessun back-end")
    db.staff.insert_one({"id": "hl_nuovo2", "org_id": ORG, "persona_id": "hp_nuovo", "evento_id": "ev_hosptest2", "categoria": "volontario", "stato": "confermato", "created_at": now})
    ok(evs(sn) == ["Hosp Altro Evento", "Hosp Maratona Test"], "assegnazione a un nuovo evento: compare subito, senza nuova password")
    requests.post(f"{API}/auth/forgot-password", json={"email": NEW}); time.sleep(0.5)
    rt = db.password_reset_tokens.find_one({"user_id": db.users.find_one({"email": NEW})["user_id"], "used": False})
    r = requests.post(f"{API}/auth/reset-password", json={"token": rt["token"], "new_password": "Recuperata2026!"})
    ok(r.status_code == 200 and login(NEW, "Recuperata2026!")[1].status_code == 200 and login(NEW, "NuovaPass2026!")[1].status_code == 401, "password dimenticata: nuova password attiva, la vecchia non funziona più")

    print("--- Organizzazioni diverse")
    sr, _ = login("hosptest.rossi@example.com")
    ok(evs(sr) == R1, "Rossi è in anagrafica anche nell'org. 2 ma senza accesso concesso: vede solo l'org. 1")
    r = s2.post(f"{API}/persons/hp_rossi_org2/invite", json={"role": "staff", "force": True})
    u = db.users.find_one({"email": "hosptest.rossi@example.com"})
    ok(r.status_code == 200 and r.json().get("existing_account") and u["org_id"] == ORG and u["person_id"] == "hp_rossi" and db.users.count_documents({"email": "hosptest.rossi@example.com"}) == 1, "invito dall'org. 2: stesso account, nessun secondo account, non viene spostato")
    ok(evs(sr) == ["Evento Org Due"] + R1, "ora Rossi vede gli eventi di entrambe le organizzazioni con le stesse credenziali")
    d = sr.get(f"{API}/me/events/ev_org2")
    ok(d.status_code == 200 and d.json()["presence"]["ruolo"] == "Speaker" and sr.get(f"{API}/me/events/ev_org2_secret").status_code == 404, "dettaglio evento org. 2 visibile; evento org. 2 non assegnato: non visibile")
    ok(sr.get(f"{API}/events/ev_org2/hospitality").status_code in (403, 404) and sr.get(f"{API}/persons").status_code == 403, "nessun altro dato delle organizzazioni esposto")
    sb, _ = login("hosptest.bianchi@example.com")
    ok(evs(sb) == ["Hosp Maratona Test"] and sb.get(f"{API}/me/events/ev_org2").status_code == 404, "Bianchi non vede nulla dell'org. 2")

    print("--- Revoca")
    r = s2.put(f"{API}/persons/hp_rossi_org2/access", json={"enabled": False})
    ok(r.status_code == 200 and evs(sr) == R1 and sr.get(f"{API}/me/events/ev_org2").status_code == 404 and db.users.find_one({"email": "hosptest.rossi@example.com"})["active"] is True, "l'org. 2 revoca: spariscono solo i suoi eventi, l'accesso all'org. 1 resta")
    s.put(f"{API}/persons/hp_rossi/access", json={"enabled": False})
    ok(sr.get(f"{API}/me/events").status_code == 403 and login("hosptest.rossi@example.com")[1].status_code == 403, "revoca anche dall'org. 1: account disabilitato, sessione bloccata, login rifiutato")
    requests.post(f"{API}/auth/first-access", json={"email": "hosptest.rossi@example.com"}); time.sleep(1)
    ok(not db.password_reset_tokens.find_one({"user_id": "user_hosptest_rossi"}), "account disabilitato: Primo accesso non invia nulla")
    s.put(f"{API}/persons/hp_rossi/access", json={"enabled": True})
    ok(evs(login("hosptest.rossi@example.com")[0]) == R1, "riattivazione dall'org. 1: accesso ripristinato solo per l'org. 1")
    ok(s2.put(f"{API}/persons/hp_rossi/access", json={"enabled": False}).status_code == 404, "un'organizzazione non può revocare l'accesso concesso da un'altra")

    print("--- Link personale (Utente)")
    r = s.post(f"{API}/event-users", json={"event_id": EV, "email": "hosptest.link@example.com", "nome": "Lia", "cognome": "Link", "incarico": "Fotografa", "info": ["orari", "luogo"]})
    lu = db.users.find_one({"email": "hosptest.link@example.com"})
    ok(r.status_code == 200 and lu["role"] == "event_user" and db.event_user_links.count_documents({"user_id": lu["user_id"], "status": "active"}) == 1, "link personale: assegnazione e link creati come prima")
    requests.post(f"{API}/auth/first-access", json={"email": "hosptest.link@example.com"}); time.sleep(1.5)
    tok = db.users.find_one({"email": "hosptest.link@example.com"}).get("activation_token")
    r = requests.post(f"{API}/auth/activate", json={"token": tok, "password": "LinkPass2026!"}) if tok else None
    sl, r2 = login("hosptest.link@example.com", "LinkPass2026!")
    me = sl.get(f"{API}/my-event-access")
    ok(tok and r.status_code == 200 and r2.status_code == 200 and me.status_code == 200 and [e["incarico"] for e in me.json()["events"]] == ["Fotografa"] and r2.json()["role"] == "event_user", "Utente con link personale: può anche impostare una password e usare il link generico; vede solo il suo evento")
    ok(sl.get(f"{API}/me/events").status_code == 403 and sl.get(f"{API}/events/{EV}/hospitality").status_code == 403 and db.event_user_links.count_documents({"user_id": lu["user_id"], "status": "active"}) == 1, "Utente: nessun accesso ad altre aree; il link personale già inviato resta valido")

    print("--- Email e logo")
    pv = s.get(f"{API}/events/{EV}/staff-email-preview", params={"kind": "nuovo", "role": "volunteer"}).json()
    html = pv["html"]
    import re
    src = re.search(r'<img src="([^"]+)" alt="Hosp Maratona Test"', html)
    ok(src and src.group(1).startswith("https://") and "/api/public/event-logo/ev_hosptest.png" in src.group(1) and src.group(1).startswith(env["BACKEND_PUBLIC_URL"]), "mail: logo dell'evento con indirizzo HTTPS assoluto sul server delle API")
    r = requests.get(src.group(1).replace("&amp;", "&"), allow_redirects=False)
    from PIL import Image
    im = Image.open(io.BytesIO(r.content)) if r.status_code == 200 else None
    ok(r.status_code == 200 and r.headers["content-type"] == "image/png" and im.format == "PNG" and abs(im.size[0] / im.size[1] - 3) < 0.02, "logo raggiungibile senza login, servito come PNG (l'originale è WebP), proporzioni conservate")
    ok("Puoi accedere alla tua area personale anche direttamente da CRMEvent" in html and re.search(r'href="https://[^"]+/accesso"', html) and "/attiva?token=" in html and "NuovaPass" not in html, "mail: pulsante personale mantenuto + testo e link generico; nessuna password")
    open("/tmp/mail_con_logo.html", "w").write(html)
    pv2 = s.get(f"{API}/events/ev_hosptest2/staff-email-preview", params={"kind": "esistente"}).json()["html"]
    ok("event-logo" not in pv2 and pv2.count("<img") == 1, "evento senza logo: nessuna immagine mancante (iniziali dell'evento)")
    db.events.update_one({"id": "ev_hosptest2"}, {"$set": {"logo_url": "/api/files/inesistente"}})
    pv3 = s.get(f"{API}/events/ev_hosptest2/staff-email-preview", params={"kind": "esistente"}).json()["html"]
    db.events.update_one({"id": "ev_hosptest2"}, {"$unset": {"logo_url": ""}})
    ok("event-logo" not in pv3, "logo configurato ma file non leggibile: nessuna immagine rotta")
    print(f"\nRISULTATO: {sum(RES)}/{len(RES)} PASS")


def clean():
    for c in ("event_user_assignments",):
        db[c].delete_many({"org_id": {"$in": [ORG, ORG2]}})
    for u in db.users.find({"email": {"$regex": "^hosptest\\."}}, {"user_id": 1}):
        db.event_user_links.delete_many({"user_id": u["user_id"]}); db.password_reset_tokens.delete_many({"user_id": u["user_id"]})
    subprocess.run(HS + ["clean"], check=True)


{"seed": seed, "test": test, "clean": clean}[sys.argv[1]]()
print("done", sys.argv[1])
