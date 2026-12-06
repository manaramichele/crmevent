"""Test isolati: mail con ospitalità/pasti, Super Admin e Amministratori sul Briefing, Briefing da link personale (solo sviluppo). Uso: python3 final_seed.py seed|test|clean"""
import sys, subprocess, secrets, requests
from datetime import datetime, timezone, timedelta
from pymongo import MongoClient
from dotenv import dotenv_values

env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + "/api"
ORG, ORG2, EV, EV2, PW = "org_hosptest", "org_hosptest2", "ev_hosptest", "ev_hosptest2", "HospTest2026!"
now = datetime.now(timezone.utc).isoformat()
RES = []
VS = ["python3", "/app/backend/tests/vis_seed.py"]
VIS = lambda e=EV: f"{API}/events/{e}/general-briefing/visibility"  # noqa: E731


def ok(c, m):
    RES.append(bool(c)); print(("PASS " if c else "FAIL ") + m)


def login(email, pw=PW):
    s = requests.Session(); r = s.post(f"{API}/auth/login", json={"email": email, "password": pw}); assert r.status_code == 200, email; return s


def link_session(uid):
    """Sessione come dopo la verifica del codice del link personale."""
    st = secrets.token_urlsafe(32)
    db.user_sessions.insert_one({"user_id": uid, "session_token": st, "kind": "event_link", "expires_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(), "created_at": now})
    s = requests.Session(); s.cookies.set("session_token", st); return s


def seed():
    subprocess.run(VS + ["seed"], check=True)
    # Verdi: pernottamento di 1 notte + colazione/pranzo/cena; Rossi: solo pernottamento; Gialli: nessun servizio
    db.staff.update_one({"id": "hl_verdi"}, {"$set": {"servizio_ospitalita": "ospitalita_pasti"}})
    db.lodgings.insert_one({"id": "l_fin1", "org_id": ORG, "evento_id": EV, "persona_id": "hp_verdi", "struttura_id": "st_vm2", "numero_camera": "12", "check_in": "2026-12-19", "check_out": "2026-12-20", "costo": 80})
    for i, (tipo, sid, d0) in enumerate((("cena", "st_hosptest", "2026-12-19"), ("colazione", "st_vm2", "2026-12-20"), ("pranzo", "st_vm2", "2026-12-20"), ("pranzo", "st_vm2", "2026-12-21"))):
        db.meals.insert_one({"id": f"m_fin{i}", "org_id": ORG, "evento_id": EV, "persona_id": "hp_verdi", "tipo_pasto": tipo, "struttura_id": sid, "data_inizio": d0, "data_fine": d0, "orario": "13:00", "created_at": now})
    # Amministratore (non Organizzatore) abilitato al Briefing del solo secondo evento; Collaboratore con la stessa sezione
    h = db.users.find_one({"user_id": "user_hosptest"})["password_hash"]
    secs = {"briefing": ["view", "create", "edit", "delete"], "eventi": ["view"]}
    for uid, mail, role in (("user_hosptest_lim", "hosptest.limitato@example.com", "user"), ("user_hosptest_col", "hosptest.collab@example.com", "collaboratore")):
        db.users.insert_one({"user_id": uid, "email": mail, "name": "Hosp Limitato", "password_hash": h, "role": "admin", "auth_provider": "password", "org_id": ORG, "active": True, "accepted_terms_at": now, "created_at": now, "welcome_demo": "done"})
        db.memberships.insert_one({"id": f"mem_{uid}", "user_id": uid, "org_id": ORG, "role": role, "active": True, "permissions": {"sections": secs, "events": [EV2]}, "created_at": now, "updated_at": now})
    # Utenti con link personale: Neri (stessa email dell'anagrafica, assegnata all'evento) ed Esterno (nessuna anagrafica)
    db.persons.update_one({"id": "hp_neri"}, {"$set": {"email": "hosptest.neri@example.com"}})
    s = login("hosptest.admin@example.com")
    for nome, mail in (("Sara", "hosptest.neri@example.com"), ("Ezio", "hosptest.esterno@example.com")):
        r = s.post(f"{API}/event-users", json={"nome": nome, "cognome": "Link", "email": mail, "event_id": EV, "incarico": "Supporto", "info": ["orari"]}); assert r.status_code == 200, r.text


def test():
    s = login("hosptest.admin@example.com")
    mail = lambda pid, kind="nuovo": s.get(f"{API}/events/{EV}/staff-email-preview", params={"kind": kind, "role": "volunteer", "person_id": pid}).json()["html"]  # noqa: E731

    print("--- mail: ospitalità e pasti")
    h = mail("hp_verdi"); open("/tmp/mail_completa.html", "w").write(h)
    ok("Pernottamento" in h and "Villa Madrè Apartments" in h and "Viale delle Cascine, 142 - 144, Pisa" in h and "Camera 12" in h and "Arrivo 19/12/2026 · Partenza 20/12/2026 · 1 notte" in h and "1 notti" not in h, "pernottamento: struttura, indirizzo, camera, arrivo, partenza, «1 notte»")
    i = [h.index(f"<b>{t}</b>") for t in ("Colazione", "Pranzo", "Cena")]
    pasti = h[h.index(">Pasti<"):h.index("Accedi alla tua area personale")]
    ok(i == sorted(i) and h.count("<b>Pranzo</b>") == 1 and "/12" not in pasti and "13:00" not in pasti and "Hotel Test" in pasti, "pasti: Colazione, Pranzo, Cena una volta ciascuno, senza date né orari")
    ok("80" not in h[h.index("Pernottamento"):h.index("Accedi alla tua area personale")] and "Primo incarico" in h and "Disponibilità" in h and h.count('href="https://crmevent.it/accesso"') == 1 and "event-logo" in h, "mail completa: logo, incarichi, disponibilità, link generico; nessun dato economico")
    h2 = mail("hp_rossi", "esistente")
    ok("Pernottamento" in h2 and ">Pasti<" not in h2, "persona con solo pernottamento: nessuna sezione Pasti")
    h3 = mail("hp_gialli", "esistente")
    ok("Pernottamento" not in h3 and ">Pasti<" not in h3, "persona senza ospitalità né pasti: nessuna sezione")
    db.staff.update_one({"id": "hl_verdi"}, {"$set": {"servizio_ospitalita": "solo_pasti"}})
    h4 = mail("hp_verdi")
    db.staff.update_one({"id": "hl_verdi"}, {"$set": {"servizio_ospitalita": "ospitalita_pasti"}})
    ok("Pernottamento" not in h4 and ">Pasti<" in h4, "servizio «solo pasti»: il pernottamento non assegnato non compare")

    print("--- Super Admin e Amministratori")
    s.put(VIS(), json={"published": False, "audience": {}})
    sa = login("manara.michele.pro@gmail.com", "CrmEvent2026!")
    H = lambda o: {"X-Org-Id": o}  # noqa: E731
    r = sa.put(VIS(), json={"published": True, "audience": {"volontari": True}}, headers=H(ORG))
    g = sa.get(f"{API}/events/{EV}/general-briefing", headers=H(ORG))
    ok(r.status_code == 200 and r.json()["published"] and g.status_code == 200 and g.json()["visibility"]["count"] >= 1 and sa.get(f"{API}/events/{EV}/general-briefing/pdf", headers=H(ORG)).content[:4] == b"%PDF", "Super Admin: pubblica, sceglie i destinatari, vede anteprima e PDF nell'organizzazione 1")
    r2 = sa.put(VIS("ev_org2"), json={"published": True, "audience": {"staff": True}}, headers=H(ORG2))
    r3 = sa.put(VIS("ev_org2"), json={"published": False}, headers=H(ORG2))
    ok(r2.status_code == 200 and r2.json()["published"] and r3.status_code == 200 and not r3.json()["published"], "Super Admin: pubblica e sospende anche in un'altra organizzazione")
    ok(sa.put(VIS("ev_org2"), json={"published": True}, headers=H(ORG)).status_code == 404 and sa.put(VIS(), json={"published": False}).status_code == 428, "Super Admin: evento cercato nell'organizzazione sbagliata 404; senza organizzazione attiva 428")
    a = db.audit_logs.find_one({"org_id": ORG, "action": "briefing_published"}, sort=[("created_at", -1)])
    ok("manara.michele.pro@gmail.com" in str(a), "storico: pubblicazione del Super Admin registrata con il suo nome")
    lim, col = login("hosptest.limitato@example.com"), login("hosptest.collab@example.com")
    r = lim.put(VIS(EV2), json={"published": True, "audience": {"staff": True}})
    ok(r.status_code == 200 and lim.get(f"{API}/events/{EV2}/general-briefing").status_code == 200, "Amministratore abilitato: gestisce il Briefing del proprio evento")
    ok(lim.put(VIS(), json={"published": False}).status_code == 404 and lim.get(f"{API}/events/{EV}/general-briefing").status_code == 404 and lim.get(f"{API}/events/{EV}/general-briefing/pdf").status_code == 404
       and s.get(f"{API}/events/{EV}/general-briefing").json()["visibility"]["published"] is True, "Amministratore abilitato: evento non di sua competenza 404 (lettura, PDF, pubblicazione)")
    lim.put(VIS(EV2), json={"published": False})
    ok(col.put(VIS(EV2), json={"published": True}).status_code == 403 and col.put(VIS(), json={"published": False}).status_code in (403, 404), "Collaboratore: non può pubblicare né modificare le autorizzazioni")
    db.memberships.update_one({"user_id": "user_hosptest_lim"}, {"$set": {"permissions.sections": {"eventi": ["view"]}}})
    ok(lim.put(VIS(EV2), json={"published": True}).status_code == 403 and lim.get(f"{API}/events/{EV2}/general-briefing").status_code == 403, "Amministratore senza la sezione Briefing: nessun accesso")
    db.memberships.update_one({"user_id": "user_hosptest_lim"}, {"$set": {"permissions.sections": {"briefing": ["view", "create", "edit", "delete"], "eventi": ["view"]}}})
    s2 = login("hosptest.admin2@example.com")
    ok(s2.put(VIS(), json={"published": False}).status_code == 404 and login("hosptest.verdi@example.com").put(VIS(), json={"published": False}).status_code == 403, "Organizzatore di un'altra organizzazione e Staff/Volontari: nessuna gestione")

    print("--- Briefing da link personale")
    un, ue = (db.users.find_one({"email": f"hosptest.{k}@example.com"}) for k in ("neri", "esterno"))
    N, E = link_session(un["user_id"]), link_session(ue["user_id"])
    my = lambda x: x.get(f"{API}/my-event-access").json()["events"][0]  # noqa: E731
    bri = lambda x, e=EV: (x.get(f"{API}/me/events/{e}/general-briefing").status_code, x.get(f"{API}/me/events/{e}/general-briefing/pdf").status_code)  # noqa: E731
    ok(un["role"] == "event_user" and my(N)["briefing_visibile"] is True and my(N)["event_id"] == EV and bri(N) == (200, 200), "link personale, persona autorizzata (Volontaria): vede il Briefing e scarica il PDF")
    ok(my(E)["briefing_visibile"] is False and my(E)["event_id"] is None and "briefing" not in str({k: v for k, v in my(E).items() if k != "briefing_visibile"}).lower() and bri(E) == (404, 404), "link personale senza autorizzazione: nessun riferimento, 404 anche da URL diretto")
    ok(bri(N, EV2) == (404, 404) and bri(N, "ev_org2") == (404, 404), "link personale: altri eventi e altre organizzazioni 404")
    ok(N.get(f"{API}/me/events/{EV}").status_code == 403 and N.get(f"{API}/events/{EV}/general-briefing").status_code == 403 and N.get(f"{API}/persons").status_code == 403 and N.put(VIS(), json={"published": False}).status_code == 403, "link personale: resto dell'area e gestione sempre bloccati")
    s.put(VIS(), json={"audience": {"staff": True}})
    ok(bri(N) == (404, 404) and my(N)["briefing_visibile"] is False, "autorizzazione revocata: effetto immediato sulla sessione del link")
    s.put(VIS(), json={"audience": {"person_ids": ["hp_neri"]}})
    ok(bri(N) == (200, 200), "autorizzazione nominativa: di nuovo visibile")
    aid = db.event_user_assignments.find_one({"user_id": un["user_id"], "event_id": EV})["id"]
    s.post(f"{API}/event-users/assignments/{aid}/revoke")
    ok(bri(N) == (404, 404), "accesso tramite link revocato per l'evento: Briefing non più raggiungibile")
    db.event_user_assignments.update_one({"id": aid}, {"$set": {"status": "active"}})
    s.put(VIS(), json={"published": False})
    ok(bri(N) == (404, 404) and my(N)["briefing_visibile"] is False, "pubblicazione sospesa: nessun accesso nemmeno dal link")
    v = login("hosptest.verdi@example.com")
    s.put(VIS(), json={"published": True, "audience": {"volontari": True}})
    ok(v.get(f"{API}/me/events/{EV}/general-briefing").status_code == 200 and bri(N) == (200, 200), "stessa autorizzazione con email/password e con link personale")
    s.put(VIS(), json={"published": False, "audience": {}})
    print(f"\nRISULTATO: {sum(RES)}/{len(RES)} PASS")


def clean():
    uids = [u["user_id"] for u in db.users.find({"email": {"$regex": "^hosptest\\."}}, {"user_id": 1})]
    for c in ("user_sessions", "event_user_codes", "event_user_links", "memberships"):
        db[c].delete_many({"user_id": {"$in": uids}})
    subprocess.run(VS + ["clean"], check=True)
    T = {"$regex": "^(user|org)_hosptest"}  # solo tracce degli account/organizzazioni di prova
    for c in ("access_logins", "access_sessions", "access_users", "user_sessions", "brevo_tracker_log"):
        db[c].delete_many({"user_id": T})
    db.brevo_tracker_log.delete_many({"email": {"$regex": "^hosptest\\."}})
    db.settings.delete_many({"id": T})


{"seed": seed, "test": test, "clean": clean}[sys.argv[1]]()
print("done", sys.argv[1])
