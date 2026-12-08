"""Test isolati: Gantt collaborativo (solo sviluppo, email solo a example.com = mai consegnate). Uso: python3 gantt_seed.py seed|test|clean"""
import sys, io, time, subprocess, requests
from datetime import datetime, timezone, timedelta, date
from pymongo import MongoClient
from dotenv import dotenv_values

env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + "/api"
ORG, EV, EV2, PW = "org_hosptest", "ev_hosptest", "ev_hosptest2", "HospTest2026!"
now = datetime.now(timezone.utc).isoformat()
RES = []
FS = ["python3", "/app/backend/tests/final_seed.py"]
G = f"{API}/gantt"
COLL = ("dashboard_prefs", "coverage_team_needs", "gantt_settings", "gantt_history", "gantt_messages", "gantt_notifications", "gantt_templates", "gantt_reminders", "pipeline_tasks", "pipeline_categories", "event_pipelines")
ALL = {"access": True, "scope": "all", **{f: True for f in ("create", "edit", "assign", "status", "comms", "deadlines", "phases", "export")}}


def ok(c, m):
    RES.append(bool(c)); print(("PASS " if c else "FAIL ") + m)


def login(k):
    s = requests.Session(); assert s.post(f"{API}/auth/login", json={"email": f"hosptest.{k}@example.com", "password": PW}).status_code == 200, k; return s


def seed():
    subprocess.run(FS + ["seed"], check=True)
    h = db.users.find_one({"user_id": "user_hosptest"})["password_hash"]
    for k, role in (("ga", "collaboratore"), ("gb", "collaboratore"), ("gc", "collaboratore"), ("gref", "collaboratore")):
        uid = f"user_hosptest_{k}"
        db.users.insert_one({"user_id": uid, "email": f"hosptest.{k}@example.com", "name": f"Collab {k.upper()}", "telefono": "+393331112233", "password_hash": h, "role": "admin", "auth_provider": "password",
                             "org_id": ORG, "active": True, "accepted_terms_at": now, "created_at": now, "welcome_demo": "done"})
        db.memberships.insert_one({"id": f"mem_{uid}", "user_id": uid, "org_id": ORG, "role": role, "active": True, "permissions": {}, "created_at": now, "updated_at": now})
    # attività preesistente della vecchia Pipeline (deve restare)
    db.pipeline_categories.insert_one({"id": "pc_old", "org_id": ORG, "event_id": EV, "name": "Logistica", "order": 0, "created_at": now, "updated_at": now})
    db.pipeline_tasks.insert_one({"id": "pt_old", "org_id": ORG, "event_id": EV, "titolo": "Attività storica", "categoria_id": "pc_old", "stato": "da_fare", "priorita": "critica",
                                  "scadenza": "2026-11-01", "responsabile_id": "hp_rossi", "created_at": now, "updated_at": now})


def test():
    A, L, CA, CB, CC, RF = (login(k) for k in ("admin", "limitato", "ga", "gb", "gc", "gref"))
    uid = lambda k: f"user_hosptest_{k}"  # noqa: E731
    perms = lambda k, **g: A.put(f"{G}/collab-perms/{uid(k)}", json=g)  # noqa: E731
    notif = lambda s: s.get(f"{G}/notifications").json()  # noqa: E731
    nall = lambda k, kind=None: db.gantt_notifications.count_documents({"user_id": uid(k), **({"kind": kind} if kind else {})})  # noqa: E731

    print("--- conservazione e apertura")
    d = A.get(f"{G}/events/{EV}").json()
    old = next(t for t in d["tasks"] if t["id"] == "pt_old")
    ok(old["titolo"] == "Attività storica" and old["responsabile_id"] == "hp_rossi" and old["late"] and old["fase"] == "Logistica" and d["caps"]["full"], "attività preesistente conservata (stato, Staff di riferimento, ritardo)")
    ok(A.get(f"{API}/events/{EV}/pipeline/status").json()["active"] is True and len(A.get(f"{G}/events/{EV2}").json()["phases"]) == 12, "Gantt incluso senza attivazione; fasi iniziali create alla prima apertura")
    cfg = A.get(f"{G}/config").json()
    ok([(s["label"], s["color"]) for s in cfg["states"]] == [("Assegnato", "#94a3b8"), ("Iniziato", "#3b82f6"), ("In corso", "#f59e0b"), ("Finito", "#22c55e")], "quattro stati iniziali con i colori richiesti")

    print("--- fasi")
    perms("gref", access=True, scope="areas", areas=["Ospitalità"], status=True, comms=True)
    r = A.post(f"{G}/events/{EV}/phases", json={"name": "Ospitalità", "descrizione": "Hotel e pasti", "colore": "#6366f1", "referente_id": uid("gref"), "data_inizio": "2026-11-01", "data_fine": "2026-12-20"})
    A.post(f"{G}/events/{EV}/phases", json={"name": "Segreteria"})
    ph = {p["name"]: p for p in A.get(f"{G}/events/{EV}").json()["phases"]}
    ok(r.status_code == 200 and ph["Ospitalità"]["referente_id"] == uid("gref") and ph["Ospitalità"]["colore"] == "#6366f1", "fase creata con descrizione, colore, date e referente")
    ok(A.post(f"{G}/events/{EV}/phases", json={"name": "X", "referente_id": uid("ga")}).status_code == 409 and A.post(f"{G}/events/{EV}/phases", json={"name": "X", "referente_id": "user_hosptest_verdi"}).status_code == 400,
       "referente senza accesso al Gantt o non membro: rifiutato")
    A.post(f"{G}/events/{EV}/phases/reorder", json={"ids": [ph["Segreteria"]["id"], ph["Ospitalità"]["id"], "pc_old"]})
    A.put(f"{G}/phases/pc_old", json={"archived": True})
    p2 = A.get(f"{G}/events/{EV}").json()["phases"]
    ok([p["name"] for p in p2][:2] == ["Segreteria", "Ospitalità"] and next(p for p in p2 if p["id"] == "pc_old")["archived"] and db.pipeline_tasks.count_documents({"id": "pt_old"}) == 1, "riordino e archiviazione (attività della fase conservate)")
    A.post(f"{G}/events/{EV}/phases/standard", json={"action": "save"})
    A.post(f"{G}/events/{EV2}/phases/standard", json={"action": "apply"})
    ok(db.gantt_settings.find_one({"org_id": ORG})["standard_phases"][0]["name"] == "Segreteria", "configurazione standard dell'organizzazione salvata e riutilizzata")

    print("--- attività e assegnazione")
    OSP, SEG = ph["Ospitalità"]["id"], ph["Segreteria"]["id"]
    mk = lambda **k: A.post(f"{G}/events/{EV}/tasks", json=k).json()["id"]  # noqa: E731
    T1 = mk(titolo="Assegnazione camere hotel", categoria_id=OSP, data_inizio="2026-12-01", scadenza="2026-12-10", priorita="importante", descrizione="Rooming")
    T2 = mk(titolo="Stampa pettorali", categoria_id=SEG, data_inizio="2026-12-05", scadenza="2026-12-12", dipendenze=[T1])
    T3 = mk(titolo="Conferma hotel", categoria_id=OSP, parent_id=T1, scadenza="2026-12-08")
    t1 = next(t for t in A.get(f"{G}/events/{EV}").json()["tasks"] if t["id"] == T1)
    ok(t1["referente_id"] == uid("gref") and t1["stato"] == "da_fare" and A.post(f"{G}/events/{EV}/tasks", json={"titolo": "x", "categoria_id": OSP, "data_inizio": "2026-12-10", "scadenza": "2026-12-01"}).status_code == 400,
       "attività creata: referente ripreso dalla fase, stato iniziale, date coerenti; sottoattività e dipendenza")
    r = A.post(f"{G}/tasks/{T1}/assign", json={"assignee_id": uid("ga"), "message": "Istruzioni"})
    ok(r.status_code == 409 and r.json()["detail"]["code"] == "no_perm" and db.memberships.find_one({"user_id": uid("ga")})["permissions"] == {} and nall("ga") == 0, "assegnazione a Collaboratore senza permessi: avviso, nessun permesso concesso in automatico")
    ok(A.post(f"{G}/tasks/{T1}/assign", json={"assignee_id": "user_hosptest_verdi"}).status_code == 400 and A.post(f"{G}/tasks/{T1}/assign", json={"assignee_id": "user_hosptest2"}).status_code == 400, "assegnazione a Volontario o ad account di un'altra organizzazione: rifiutata")
    perms("ga", access=True, scope="own", status=True, comms=True)
    r = A.post(f"{G}/tasks/{T1}/assign", json={"assignee_id": uid("ga"), "message": "Segui il rooming allegato", "scadenza": "2026-12-11", "allegati": [{"url": "/api/files/x", "filename": "rooming.pdf"}]})
    n = notif(CA)
    ok(r.status_code == 200 and n["count"] == 1 and "Nuova attività assegnata" in n["items"][0]["title"] and "Segui il rooming" in n["items"][0]["body"] and nall("gref", "assign_ref") == 1,
       "assegnazione con messaggio, scadenza e allegato: notifica al Collaboratore e al referente")
    g = CA.get(f"{G}/tasks/{T1}").json()
    ok(g["task"]["scadenza"] == "2026-12-11" and g["messages"][0]["kind"] == "assign" and g["messages"][0]["allegati"][0]["filename"] == "rooming.pdf" and notif(CA)["count"] == 0
       and {h["action"] for h in g["history"]} >= {"creazione", "assegnazione", "date"}, "il Collaboratore apre l'attività dal collegamento: messaggio, allegato, storico; notifica letta")

    print("--- stati e comunicazioni")
    r = CA.post(f"{G}/tasks/{T1}/status", json={"stato": "iniziato", "message": "Parto oggi"})
    n = db.gantt_notifications.find_one({"user_id": uid("gref"), "kind": "status"})
    ok(r.json()["changed"] and n["title"] == "Attività iniziata" and all(x in n["body"] for x in ("Collab GA ha iniziato l'attività «Assegnazione camere hotel»", "Maratona di Pisa", "Ospitalità", "Stato precedente: Assegnato", "Nuovo stato: Iniziato", "Parto oggi")),
       "cambio di stato del Collaboratore: comunicazione automatica al referente con tutti i dati")
    CA.post(f"{G}/tasks/{T1}/status", json={"stato": "iniziato"})
    ok(nall("gref", "status") == 1, "aggiornamento ripetuto senza cambio di stato: nessuna comunicazione duplicata")
    CA.post(f"{G}/tasks/{T1}/status", json={"stato": "in_corso"}); CA.post(f"{G}/tasks/{T1}/status", json={"stato": "completata"})
    titles = [x["title"] for x in db.gantt_notifications.find({"user_id": uid("gref"), "kind": "status"}).sort("created_at", 1)]
    hist = [(h["action"], h["data"].get("da"), h["data"].get("a"), h["user_name"]) for h in A.get(f"{G}/tasks/{T1}").json()["history"] if h["action"] in ("stato", "completamento")]
    ok(titles == ["Attività iniziata", "Attività: In corso", "Attività completata"] and ("completamento", "In corso", "Finito", "Collab GA") in hist and len(hist) == 3, "ogni cambio di stato: notifica al referente e storico con stato precedente, nuovo stato, autore")
    A.post(f"{G}/tasks/{T1}/status", json={"stato": "in_corso", "message": "Manca una camera"})
    ok(any(h["action"] == "riapertura" for h in A.get(f"{G}/tasks/{T1}").json()["history"]) and nall("ga", "status") == 1, "riapertura da parte dell'Amministratore: storico e notifica al Collaboratore")
    r1 = RF.post(f"{G}/tasks/{T1}/messages", json={"kind": "request_update"})
    r2 = CA.post(f"{G}/tasks/{T1}/messages", json={"text": "Problema con la tripla", "allegati": [{"url": "/api/files/y", "filename": "nota.pdf"}]})
    r3 = A.post(f"{G}/tasks/{T1}/messages", json={"text": "Risolvo io"})
    msgs = A.get(f"{G}/tasks/{T1}").json()["messages"]
    ok(r1.status_code == r2.status_code == r3.status_code == 200 and [m["author"] for m in msgs][-3:] == ["Collab GREF", "Collab GA", "Hosp Admin"] and nall("ga", "message") == 2 and nall("gref", "message") == 2,
       "comunicazioni bidirezionali in ordine cronologico, «Richiedi aggiornamento», allegati, notifiche ai destinatari; l'Amministratore interviene")
    ok(CA.post(f"{G}/tasks/{T1}/messages", json={"kind": "request_update"}).status_code == 403 and CA.post(f"{G}/tasks/{T1}/messages", json={}).status_code == 400, "«Richiedi aggiornamento» riservato ad Amministratore e referente; messaggio vuoto rifiutato")
    A.put(f"{G}/settings", json={"notify_all": True})
    CA.post(f"{G}/tasks/{T1}/status", json={"stato": "completata"})
    ok(db.gantt_notifications.count_documents({"user_id": "user_hosptest", "kind": "status"}) == 1, "Amministratore: notifiche di tutte le aree solo se le attiva")
    A.put(f"{G}/settings", json={"notify_all": False})

    print("--- permessi del Collaboratore")
    ok(CB.get(f"{G}/config").status_code == 403 and CB.get(f"{G}/events/{EV}").status_code == 403 and CB.get(f"{G}/tasks/{T1}").status_code == 403 and CB.get(f"{G}/overview").status_code == 403
       and notif(CB) == {"count": 0, "items": []} and CB.get(f"{API}/events/{EV}/pipeline/tasks").status_code == 403, "Collaboratore senza permesso Gantt: nessun accesso (API e URL diretto)")
    own = CA.get(f"{G}/events/{EV}").json()
    ok([t["id"] for t in own["tasks"]] == [T1] and CA.get(f"{G}/tasks/{T2}").status_code == 404 and CA.put(f"{G}/tasks/{T1}", json={"titolo": "x"}).status_code == 403
       and CA.post(f"{G}/events/{EV}/tasks", json={"titolo": "x"}).status_code == 403 and CA.post(f"{G}/tasks/{T1}/assign", json={"assignee_id": uid("ga")}).status_code == 403
       and CA.get(f"{G}/events/{EV}/export").status_code == 403 and CA.post(f"{G}/events/{EV}/phases", json={"name": "x"}).status_code == 403 and CA.put(f"{G}/settings", json={}).status_code == 403,
       "Collaboratore «solo le proprie attività»: vede solo le sue; modifica, creazione, assegnazione, fasi, impostazioni, esportazione negate")
    ar = RF.get(f"{G}/events/{EV}").json()
    ok({t["id"] for t in ar["tasks"]} == {T1, T3} and [p["name"] for p in ar["phases"]] == ["Ospitalità"] and RF.get(f"{G}/tasks/{T2}").status_code == 404 and RF.post(f"{G}/tasks/{T3}/status", json={"stato": "iniziato"}).status_code == 403,
       "Collaboratore/referente autorizzato a un'area: vede solo quell'area; essere referente non aggiunge permessi")
    perms("gc", **ALL)
    r = CC.post(f"{G}/events/{EV}/tasks", json={"titolo": "Trasporti", "categoria_id": SEG, "scadenza": "2026-12-15"})
    T4 = r.json()["id"]
    ok(len(CC.get(f"{G}/events/{EV}").json()["tasks"]) == 5 and CC.put(f"{G}/tasks/{T4}", json={"data_inizio": "2026-12-10"}).status_code == 200 and CC.post(f"{G}/tasks/{T4}/assign", json={"assignee_id": uid("gc")}).status_code == 200
       and CC.get(f"{G}/events/{EV}/export", params={"format": "json"}).status_code == 200 and CC.put(f"{G}/settings", json={"states": []}).status_code == 403 and CC.put(f"{G}/collab-perms/{uid('ga')}", json=ALL).status_code == 403,
       "Collaboratore con autorizzazioni estese: crea, modifica, assegna, esporta; stati e permessi restano all'Amministratore")
    perms("gc", **{**ALL, "deadlines": False})
    ok(CC.put(f"{G}/tasks/{T4}", json={"scadenza": "2026-12-20"}).status_code == 403 and CC.put(f"{G}/tasks/{T4}", json={"note": "ok"}).status_code == 200, "senza permesso scadenze: date bloccate, altri campi modificabili")
    db.memberships.update_one({"user_id": uid("gc")}, {"$set": {"permissions.events": [EV2]}})
    ok(CC.get(f"{G}/events/{EV}").status_code == 404 and CC.get(f"{G}/tasks/{T4}").status_code == 404 and CC.get(f"{G}/events/{EV2}").status_code == 200, "Collaboratore limitato a un evento: gli altri eventi non esistono per lui")
    perms("ga", access=False)
    before = nall("ga")
    A.post(f"{G}/tasks/{T1}/messages", json={"text": "Dopo la revoca"})
    ok(CA.get(f"{G}/tasks/{T1}").status_code == 403 and CA.get(f"{G}/overview").status_code == 403 and nall("ga") == before, "revoca dei permessi: sessione già aperta bloccata subito e notifiche interrotte")
    perms("ga", access=True, scope="own", status=True, comms=True)

    print("--- Amministratore, organizzazioni")
    ok(L.get(f"{G}/config").json()["caps"]["full"] and len(L.get(f"{G}/events/{EV2}").json()["phases"]) >= 12 and L.put(f"{G}/collab-perms/{uid('gb')}", json={"access": False}).status_code == 200
       and L.get(f"{G}/events/{EV}").status_code == 404, "Amministratore: accesso completo al Gantt senza permessi aggiuntivi (nei propri eventi), gestisce i permessi Gantt")
    A2 = login("admin2")
    ok(A2.get(f"{G}/events/{EV}").status_code == 404 and A2.get(f"{G}/tasks/{T1}").status_code == 404 and A2.post(f"{G}/tasks/{T1}/status", json={"stato": "iniziato"}).status_code == 404
       and A2.put(f"{G}/phases/{OSP}", json={"name": "x"}).status_code == 404 and A2.put(f"{G}/collab-perms/{uid('ga')}", json=ALL).status_code == 404 and A2.get(f"{G}/overview").json()["tasks"] == [],
       "altra organizzazione: nessun dato, nessuna modifica")
    V = login("verdi")
    ok(V.get(f"{G}/config").status_code in (401, 403) and V.get(f"{G}/tasks/{T1}").status_code in (401, 403), "Staff e Volontari dell'area personale: nessun accesso al Gantt")
    SA = requests.Session(); SA.post(f"{API}/auth/login", json={"email": "manara.michele.pro@gmail.com", "password": "CrmEvent2026!"})
    ok(SA.get(f"{G}/events/{EV}", headers={"X-Org-Id": ORG}).json()["caps"]["full"] and SA.get(f"{G}/events/{EV}", headers={"X-Org-Id": "org_hosptest2"}).status_code == 404, "Super Admin: accesso completo nell'organizzazione attiva selezionata")

    print("--- stati configurabili, dashboard")
    st = A.get(f"{G}/config").json()["states"]
    st2 = [{**s, "next": ["iniziato"] if s["key"] == "da_fare" else None} for s in st[:3]] + [{"label": "In verifica", "color": "#a855f7"}] + st[3:]
    ok(A.put(f"{G}/settings", json={"states": st2}).status_code == 200 and [s["label"] for s in A.get(f"{G}/config").json()["states"]] == ["Assegnato", "Iniziato", "In corso", "In verifica", "Finito"]
       and A.put(f"{G}/settings", json={"states": st[:3]}).status_code == 400, "stati: aggiunta, ordine, colori; iniziale e conclusivo non eliminabili")
    A.post(f"{G}/tasks/{T3}/assign", json={"assignee_id": uid("ga")})
    ok(CA.post(f"{G}/tasks/{T3}/status", json={"stato": "completata"}).status_code == 400 and CA.post(f"{G}/tasks/{T3}/status", json={"stato": "iniziato"}).status_code == 200, "passaggi consentiti tra stati rispettati per il Collaboratore")
    A.put(f"{G}/settings", json={"states": st})
    A.put(f"{G}/tasks/{T3}", json={"scadenza": (date.today() - timedelta(days=2)).isoformat()})
    m = CA.get(f"{G}/overview").json()["mine"]
    ok((m["assegnate"], m["completate"], m["in_corso"], m["scadute"], m["da_iniziare"]) == (2, 1, 1, 1, 0), f"dashboard del Collaboratore «Le mie attività»: {m['assegnate']} assegnate, {m['completate']} completata, {m['in_corso']} in corso, {m['scadute']} scaduta")
    o = A.get(f"{G}/overview", params={"event_id": EV}).json()
    ok(o["stats"]["total"] == 5 and o["stats"]["completate"] == 1 and o["stats"]["percent"] == 20 and o["stats"]["in_ritardo"] == 2 and o["stats"]["collaboratori"] == 2 and o["updates"]
       and A.get(f"{G}/overview", params={"event_id": EV, "assignee": uid("ga")}).json()["stats"]["total"] == 2 and A.get(f"{G}/overview", params={"fase": "Segreteria"}).json()["stats"]["total"] == 2,
       "dashboard dell'Amministratore: totali, ritardi, percentuale solo sulle attività concluse (1 su 5 = 20%), filtri")
    ro = RF.get(f"{G}/overview").json()
    ok(ro["stats"]["total"] == 2 and {t["fase"] for t in ro["tasks"]} == {"Ospitalità"}, "dashboard del referente: solo le aree consentite")

    print("--- promemoria, modelli, esportazioni")
    sys.path.insert(0, "/app/backend")
    cron = lambda: requests.post(f"{API}/cron/gantt-reminders", headers={"Authorization": f"Bearer {env['WEBHOOK_CRON_SECRET']}"})  # noqa: E731
    b = nall("ga", "reminder"); cron(); time.sleep(4); a1 = nall("ga", "reminder"); cron(); time.sleep(4)
    ok(a1 == b + 1 and nall("ga", "reminder") == a1 and nall("gref", "reminder") >= 1 and requests.post(f"{API}/cron/gantt-reminders").status_code == 401, "promemoria attività scaduta ad assegnatario e referente, una sola volta (nessun duplicato)")
    tpl = A.post(f"{G}/events/{EV}/templates", json={"name": "Modello Maratona"}).json()
    doc = db.gantt_templates.find_one({"id": tpl["id"]})
    ok(tpl["attivita"] == 5 and not any(k in str(doc["tasks"]) for k in ("assignee", "allegati", "stato", "user_hosptest")), "modello salvato: fasi, attività, sottoattività, dipendenze, priorità; senza assegnazioni, allegati, stati")
    n0 = len(A.get(f"{G}/events/{EV2}").json()["tasks"])
    A.post(f"{G}/events/{EV2}/templates/{tpl['id']}/apply")
    t2 = {t["titolo"]: t for t in A.get(f"{G}/events/{EV2}").json()["tasks"]}
    ev, ev2 = (db.events.find_one({"id": e}) for e in (EV, EV2))
    shift = (date.fromisoformat(ev2["data_inizio"][:10]) - date.fromisoformat(ev["data_inizio"][:10])).days
    ok(len(t2) == n0 + 5 and t2["Assegnazione camere hotel"]["data_inizio"] == (date(2026, 12, 1) + timedelta(days=shift)).isoformat() and t2["Assegnazione camere hotel"]["stato"] == "da_fare" and not t2["Assegnazione camere hotel"].get("assignee_id")
       and t2["Stampa pettorali"]["dipendenze"] == [t2["Assegnazione camere hotel"]["id"]] and t2["Conferma hotel"]["parent_id"] == t2["Assegnazione camere hotel"]["id"],
       "modello applicato a un altro evento: date ricalcolate sulla data dell'evento, dipendenze e sottoattività ricollegate")
    from openpyxl import load_workbook
    x = load_workbook(io.BytesIO(A.get(f"{G}/events/{EV}/export").content)).active
    xf = load_workbook(io.BytesIO(A.get(f"{G}/events/{EV}/export", params={"fase": OSP}).content)).active
    ok(x.max_row == 6 and xf.max_row == 3 and [c.value for c in x[1]][:3] == ["Fase", "Attività", "Collaboratore"] and len(CA.get(f"{G}/events/{EV}/export", params={"format": "json"}).json().get("tasks", [])) == 0,
       "Excel delle attività: rispetta filtri; il Collaboratore senza permesso non esporta")
    for kind in ("gantt", "aree", "collaboratori"):
        pdf = A.get(f"{G}/events/{EV}/export", params={"format": "pdf", "kind": kind}).content; open(f"/tmp/gantt_{kind}.pdf", "wb").write(pdf)
        txt = subprocess.run(["pdftotext", "-layout", f"/tmp/gantt_{kind}.pdf", "-"], capture_output=True, text=True).stdout
        ok(pdf[:4] == b"%PDF" and "Assegnazione camere hotel" in txt and ("Collab GA" in txt), f"PDF «{kind}»")
    perms("ga", **{"access": True, "scope": "own", "status": True, "comms": True, "export": True})
    ok(len(CA.get(f"{G}/events/{EV}/export", params={"format": "json"}).json()["tasks"]) == 2, "Collaboratore con permesso di esportazione: solo i dati autorizzati")
    print("--- Dashboard, dipendenze, trascinamento")
    D = f"{API}/home-dashboard"
    d = A.get(D, params={"events": EV}).json()
    w = d["widgets"]; cat = {c["key"]: c["n"] for c in w["donut"]["categorie"]}
    ok(set(d["allowed"]) == {"summary", "readiness", "donut", "crono", "staff", "deadlines"} and sum(cat.values()) == w["donut"]["totale"] == w["summary"]["attivita"] == 5 and cat["completate"] == 1 and cat["in_ritardo"] == 2
       and w["summary"]["in_ritardo"] == 2, f"sei widget; anello senza doppi conteggi: {cat} = {w['donut']['totale']}")
    r1 = next(x for x in w["readiness"] if x["id"] == EV)
    ok((r1["totale"], r1["completate"], r1["percent"], r1["in_ritardo"]) == (5, 1, 20, 2), "stato preparazione: 1 di 5 completate = 20%, 2 in ritardo")
    both = A.get(D, params={"events": f"{EV},{EV2}"}).json(); allv = A.get(D).json()
    db.events.update_one({"id": EV2}, {"$set": {"stato": "concluso"}})
    dflt = A.get(D).json(); incl = A.get(D, params={"include_closed": True}).json()
    db.events.update_one({"id": EV2}, {"$set": {"stato": "attivo"}})
    ok(both["widgets"]["summary"]["attivita"] == 5 + len(t2) == allv["widgets"]["summary"]["attivita"] and EV2 not in dflt["selected"] and EV2 in incl["selected"], "filtro: un evento, più eventi, tutti gli attivi; conclusi esclusi salvo scelta esplicita")
    st = w["staff"]
    ok(st["staff"] + st["volontari"] + st["adesioni"] == len({x["persona_id"] for x in db.staff.find({"org_id": ORG, "evento_id": EV})}) and st["assegnate"] + st["da_assegnare"] == st["staff"] + st["volontari"]
       and all(p["percent"] is None for p in st["postazioni"] if not p["necessarie"]), f"Staff e volontari: {st['staff']} Staff, {st['volontari']} Volontari, {st['assegnate']} assegnate, nessun doppio conteggio; senza fabbisogno nessuna percentuale")
    tm = st["postazioni"][0]
    db.coverage_team_needs.insert_one({"org_id": ORG, "evento_id": EV, "team_id": tm["id"], "date": "2026-12-20", "fascia": "mattina", "needed": tm["assegnate"] + 2})
    p2 = next(p for p in A.get(D, params={"events": EV}).json()["widgets"]["staff"]["postazioni"] if p["id"] == tm["id"])
    ok(p2["necessarie"] == tm["assegnate"] + 2 and p2["mancanti"] == 2 and p2["percent"] == round(tm["assegnate"] / (tm["assegnate"] + 2) * 100), "postazione con fabbisogno: necessarie, assegnate, mancanti, percentuale")
    dl = w["deadlines"]
    ok(dl and all(x["stato"] != "completata" for x in dl) and {x["gruppo"] for x in dl} <= {"ritardo", "oggi", "domani", "sette", "trenta"} and len({(x["tipo"], x["id"]) for x in dl}) == len(dl), "scadenze: gruppi, nessuna attività completata, nessun duplicato")
    cb, ca = CB.get(D).json(), CA.get(D, params={"events": EV}).json()
    ok("crono" not in cb["allowed"] and "donut" not in cb["allowed"] and cb["widgets"]["summary"]["attivita"] is None and "deadlines" not in cb["widgets"] and ca["widgets"]["summary"]["attivita"] == 2 and ca["widgets"]["donut"]["totale"] == 2,
       "Collaboratore senza Cronoprogramma: Dashboard disponibile senza widget né conteggi attività; Collaboratore «proprie attività»: conteggi limitati")
    lay = [{"id": "donut", "w": 12}, {"id": "summary", "w": 6, "hidden": True}, {"id": "inesistente", "w": 3}]
    A.put(f"{D}/prefs", json={"layout": lay, "events": [EV], "deadlines_mine": True, "crono": {"view": "kanban", "zoom": "anno"}})
    pa, pc = login("admin").get(D).json()["prefs"], CA.get(D).json()["prefs"]
    ok([x["id"] for x in pa["layout"]][:2] == ["donut", "summary"] and len(pa["layout"]) == 6 and pa["layout"][1]["hidden"] and pa["events"] == [EV] and pa["crono"] == {"view": "kanban", "zoom": "anno", "group": "area"}
       and [x["id"] for x in pc["layout"]][0] == "summary" and pc["events"] is None, "preferenze salvate nel database (nuova sessione), widget sconosciuti scartati, indipendenti tra utenti")
    SAh = {"X-Org-Id": ORG}
    SA.put(f"{D}/prefs", json={"layout": [{"id": "staff", "w": 12}]}, headers=SAh)
    ok(SA.get(D, headers=SAh).json()["prefs"]["layout"][0]["id"] == "staff" and SA.get(D, headers={"X-Org-Id": "org_hosptest2"}).json()["prefs"]["layout"][0]["id"] == "summary"
       and A.put(f"{D}/prefs", json={"reset": True}).json()["layout"][0] == {"id": "summary", "w": 12, "hidden": False}, "preferenze indipendenti tra organizzazioni; ripristino della configurazione predefinita")
    ok(A2.get(D, params={"events": EV}).json()["widgets"]["summary"]["attivita"] == 0 and V.get(D).status_code in (401, 403), "Dashboard: altra organizzazione nessun dato; Staff/Volontari nessun accesso")
    ok(A.put(f"{G}/tasks/{T1}", json={"dipendenze": [T2]}).status_code == 400 and A.put(f"{G}/tasks/{T2}", json={"dipendenze": []}).status_code == 200 and A.put(f"{G}/tasks/{T2}", json={"dipendenze": [T1]}).status_code == 200
       and A.put(f"{G}/tasks/{T2}", json={"dipendenze": [t2["Stampa pettorali"]["id"]]}).status_code == 200 and A.get(f"{G}/tasks/{T2}").json()["task"]["dipendenze"] == [], "«Dipende da»: dipendenza circolare rifiutata, «Nessuno» la rimuove, attività di altri eventi ignorate")
    r = A.put(f"{G}/tasks/{T2}", json={"dipendenze": [T1]}); r = A.put(f"{G}/tasks/{T2}", json={"data_inizio": "2026-12-02", "scadenza": "2026-12-04"})
    g = A.get(f"{G}/tasks/{T2}").json()
    ok(r.json()["warnings"] and g["task"]["data_inizio"] == "2026-12-02" and g["task"]["scadenza"] == "2026-12-04" and g["history"][0]["action"] == "date" and next(t for t in A.get(f"{G}/tasks/{T1}").json()["task"].items() if t[0] == "scadenza")[1] == "2026-12-11"
       and A.put(f"{G}/tasks/{T2}", json={"scadenza": "2026-12-01"}).status_code == 400 and "responsabile_id" not in str(A.get(f"{G}/events/{EV}").json().get("staff")), "spostamento date: salvato, storico, avviso di conflitto con la dipendenza senza toccare le altre attività; scadenza prima dell'inizio rifiutata")
    import email_utils
    sys.modules.pop("x", None)
    html = email_utils._shell("<tr><td>x</td></tr>", logo_url="https://api.example/api/public/event-logo/ev.png", logo_alt="Maratona")
    ok('src="https://api.example/api/public/event-logo/ev.png"' in html and 'alt="Maratona"' in html and "CRMEvent" in html and email_utils.EMAIL_LOGO_URL in email_utils._shell("x"), "email: logo dell'evento in testata, CRMEvent nel footer; senza logo evento resta quello CRMEvent")
    print(f"\nRISULTATO: {sum(RES)}/{len(RES)} PASS")


def clean():
    for c in COLL:
        db[c].delete_many({"org_id": {"$regex": "^org_hosptest"}})
    db.gantt_reminders.delete_many({"org_id": {"$regex": "^org_hosptest"}})
    subprocess.run(FS + ["clean"], check=True)


{"seed": seed, "test": test, "clean": clean}[sys.argv[1]]()
print("done", sys.argv[1])
