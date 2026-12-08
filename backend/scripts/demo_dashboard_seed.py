"""Popolamento dimostrativo della sola organizzazione «Demo» (ripetibile: identificativi fissi, nessun duplicato, nessuna email).
Uso: python3 demo_dashboard_seed.py            → attività, fasi, fabbisogni, follow-up
     python3 demo_dashboard_seed.py link       → dopo l'attivazione degli account: referenti, permessi, assegnazioni, conversazioni"""
import sys
from datetime import datetime, timezone, timedelta, date
from pymongo import MongoClient
from dotenv import dotenv_values

env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
org = db.organizations.find_one({"nome": "Demo", "type": "test"})
assert org, "Organizzazione «Demo» non trovata: nessuna modifica"
ORG = org["id"]
now = datetime.now(timezone.utc).isoformat(); today = date.today()
AREAS = [("Commerciale", ["Ricerca sponsor", "Invio proposte commerciali", "Conferma sponsor", "Raccolta loghi", "Verifica materiali promozionali"], -150, 18),
         ("Comunicazione", ["Preparazione piano editoriale", "Pubblicazione comunicati stampa", "Aggiornamento sito internet", "Preparazione grafiche evento"], -120, 22),
         ("Logistica", ["Prenotazione strutture ricettive", "Assegnazione camere", "Organizzazione pasti", "Trasporto materiali"], -90, 20),
         ("Segreteria", ["Verifica iscrizioni", "Preparazione pettorali", "Preparazione pacchi gara", "Organizzazione consegna pettorali"], -45, 10),
         ("Staff e Volontari", ["Ricerca volontari", "Raccolta disponibilità", "Assegnazione Team", "Preparazione briefing"], -75, 17),
         ("Percorsi", ["Verifica percorso", "Posizionamento segnaletica", "Organizzazione ristori", "Verifica punti di sicurezza"], -40, 9),
         ("Allestimenti", ["Montaggio area Expo", "Allestimento partenza", "Allestimento Finish Line", "Smontaggio strutture"], -6, 2),
         ("Post evento", ["Raccolta feedback", "Invio ringraziamenti", "Rendicontazione sponsor", "Report finale"], 3, 6)]
COLORS = ["#6366f1", "#ec4899", "#f59e0b", "#0abab5", "#22c55e", "#3b82f6", "#8b5cf6", "#64748b"]
COLLAB = [("Marco", "Rossi", "Commerciale", 10, "area+crea"), ("Laura", "Bianchi", "Comunicazione", 11, "area"), ("Andrea", "Ferrari", "Logistica", 12, "area+crea"), ("Sara", "Conti", "Segreteria", 13, "proprie"),
          ("Luca", "Ricci", "Staff e Volontari", 14, "area"), ("Giulia", "Moretti", "Percorsi", 15, "proprie"), ("Paolo", "Romano", "Allestimenti", 16, "proprie"), ("Elena", "Gallo", "Ospitalità", 17, "nessuno"),
          ("Matteo", "Costa", "Ristori", 18, "nessuno"), ("Francesca", "Fontana", "Post evento", 19, "proprie")]
PERM = {"area+crea": lambda a: {"access": True, "scope": "areas", "areas": [a.lower()], "create": True, "edit": True, "assign": True, "status": True, "comms": True, "deadlines": True},
        "area": lambda a: {"access": True, "scope": "areas", "areas": [a.lower()], "edit": True, "status": True, "comms": True}, "proprie": lambda a: {"access": True, "scope": "own", "status": True, "comms": True},
        "nessuno": lambda a: {"access": False}}
events = list(db.events.find({"org_id": ORG}, {"_id": 0, "id": 1, "nome": 1, "data_inizio": 1}))
mail = lambda n: f"demo.crevent+{n}@gmail.com"  # noqa: E731


def stato_demo(k, ei, start, due):
    """Distribuzione dimostrativa nei quattro stati, con ritardi, attività in scadenza e attività future."""
    if due < today:
        return ("in_corso", "iniziato", "da_fare")[k % 3] if k % (7 + ei) == 0 else "completata"
    if start <= today:
        return "in_corso" if k % 2 else "iniziato"
    return "completata" if k % 11 == 0 else "in_corso" if k % 7 == 0 else "iniziato" if k % 5 == 0 else "da_fare"


def base():
    made = 0
    for ei, ev in enumerate(events):
        if not ev.get("data_inizio"):
            continue
        d0 = date.fromisoformat(ev["data_inizio"][:10])
        db.event_pipelines.update_one({"org_id": ORG, "event_id": ev["id"]}, {"$set": {"active": True}, "$setOnInsert": {"id": f"demo_ep_{ev['id']}", "activation_cost": 0, "created_at": now}}, upsert=True)
        for ai, (area, titles, off, step) in enumerate(AREAS):
            ph = db.pipeline_categories.find_one({"org_id": ORG, "event_id": ev["id"], "name": {"$regex": f"^{area}$", "$options": "i"}})
            pid = ph["id"] if ph else f"demo_gp_{ev['id']}_{ai}"
            if not ph:
                db.pipeline_categories.insert_one({"id": pid, "org_id": ORG, "event_id": ev["id"], "name": area, "colore": COLORS[ai], "order": 100 + ai, "descrizione": "Area dimostrativa", "created_at": now, "updated_at": now})
            for j, tit in enumerate(titles):
                tid = f"demo_gt_{ev['id']}_{ai}_{j}"
                if db.pipeline_tasks.find_one({"id": tid}, {"_id": 1}):
                    continue
                due = d0 + timedelta(days=off + step * (j + 1)); start = due - timedelta(days=max(step - 2, 2))
                k = (ai * 4 + j + ei)
                stato = stato_demo(k, ei, start, due)
                db.pipeline_tasks.insert_one({"id": tid, "org_id": ORG, "event_id": ev["id"], "titolo": tit, "descrizione": "Attività dimostrativa", "categoria_id": pid, "stato": stato,
                                              "priorita": ("critica", "importante", "normale", "normale")[k % 4], "data_inizio": start.isoformat(), "scadenza": due.isoformat(),
                                              "dipendenze": [f"demo_gt_{ev['id']}_{ai}_{j - 1}"] if j in (1, 3) else [], "demo": True, "created_at": now, "updated_at": now})
                made += 1
        teams = list(db.teams.find({"org_id": ORG, "evento_id": ev["id"]}, {"_id": 0, "id": 1}).sort("nome", 1))[:6]
        for ti, t in enumerate(teams):  # fabbisogni dimostrativi: copertura completa, parziale, insufficiente
            a = len({x["persona_id"] for x in db.staff.find({"org_id": ORG, "evento_id": ev["id"], "$or": [{"team_id": t["id"]}, {"incarichi_extra.team_id": t["id"]}]})})
            q = {"org_id": ORG, "evento_id": ev["id"], "team_id": t["id"], "date": ev["data_inizio"][:10], "fascia": "mattina"}
            db.coverage_team_needs.update_one(q, {"$setOnInsert": {**q, "needed": (max(a, 1), a + 2, a * 3 + 4)[ti % 3], "demo": True, "updated_at": now}}, upsert=True)
    for ei, ev in enumerate(events):  # riallinea solo le attività Demo mai toccate (nessuno storico)
        for t in db.pipeline_tasks.find({"org_id": ORG, "event_id": ev["id"], "demo": True, "stato_at": {"$exists": False}}):
            ai, j = (int(x) for x in t["id"].rsplit("_", 2)[1:])
            db.pipeline_tasks.update_one({"_id": t["_id"]}, {"$set": {"stato": stato_demo(ai * 4 + j + ei, ei, date.fromisoformat(t["data_inizio"]), date.fromisoformat(t["scadenza"]))}})
    for i, (tit, dd) in enumerate((("Richiamare sponsor tecnico", -3), ("Inviare contratto partner", 0), ("Conferma fornitura gadget", 1), ("Sollecito pagamento sponsor", 4), ("Verifica visibilità partner", 12), ("Proposta rinnovo sponsor", 25))):
        db.followups.update_one({"id": f"demo_fu_dash_{i}"}, {"$setOnInsert": {"id": f"demo_fu_dash_{i}", "org_id": ORG, "titolo": tit, "evento_id": events[i % len(events)]["id"], "scadenza": (today + timedelta(days=dd)).isoformat(),
                                                                           "stato": "aperto", "priorita": ("alta", "media", "bassa")[i % 3], "created_at": now, "updated_at": now}}, upsert=True)
    print(f"Organizzazione Demo ({ORG}): {made} attività create ora")
    st = {s["key"]: s["label"] for s in [{"key": "da_fare", "label": "Assegnato"}, {"key": "iniziato", "label": "Iniziato"}, {"key": "in_corso", "label": "In corso"}, {"key": "completata", "label": "Finito"}]}
    for ev in events:
        ts = list(db.pipeline_tasks.find({"org_id": ORG, "event_id": ev["id"]}, {"stato": 1, "scadenza": 1}))
        late = sum(1 for t in ts if t.get("stato") != "completata" and t.get("scadenza") and t["scadenza"][:10] < today.isoformat())
        print(f"  {ev['nome']} ({ev.get('data_inizio')}): {len(ts)} attività · " + " · ".join(f"{l} {sum(1 for t in ts if (t.get('stato') or 'da_fare') == k)}" for k, l in st.items()) + f" · in ritardo {late}")
    print("Collaboratori Demo da invitare (nessun account creato, nessuna email inviata):")
    for n, c, a, i, p in COLLAB:
        print(f"  {n} {c} · {a} · {mail(i)} · permessi: {p} · già presente: {bool(db.users.find_one({'email': mail(i)}))}")


def link():
    """Solo per gli account Demo già attivati: referenti, permessi, assegnazioni e una conversazione dimostrativa (nessuna email)."""
    for n, c, area, i, p in COLLAB:
        u = db.users.find_one({"email": mail(i)}); m = u and db.memberships.find_one({"user_id": u["user_id"], "org_id": ORG, "role": "collaboratore"})
        if not m:
            print("  in attesa di attivazione:", mail(i)); continue
        db.memberships.update_one({"_id": m["_id"]}, {"$set": {"permissions.gantt": PERM[p](area)}})
        if p == "nessuno":
            continue
        if p != "proprie":
            db.pipeline_categories.update_many({"org_id": ORG, "name": area, "referente_id": {"$in": [None, ""]}}, {"$set": {"referente_id": u["user_id"]}})
            db.pipeline_categories.update_many({"org_id": ORG, "name": area, "referente_id": {"$exists": False}}, {"$set": {"referente_id": u["user_id"]}})
        pids = [x["id"] for x in db.pipeline_categories.find({"org_id": ORG, "name": area})]
        r = db.pipeline_tasks.update_many({"org_id": ORG, "demo": True, "categoria_id": {"$in": pids}, "assignee_id": {"$in": [None, ""]}}, {"$set": {"assignee_id": u["user_id"], "assigned_at": now}})
        r2 = db.pipeline_tasks.update_many({"org_id": ORG, "demo": True, "categoria_id": {"$in": pids}, "assignee_id": {"$exists": False}}, {"$set": {"assignee_id": u["user_id"], "assigned_at": now}})
        t = db.pipeline_tasks.find_one({"org_id": ORG, "demo": True, "assignee_id": u["user_id"]})
        if t and not db.gantt_messages.find_one({"id": f"demo_gm_{i}_0"}):
            for k, (who, txt) in enumerate((("Amministratore Demo", "Ciao, mi aggiorni sullo stato di questa attività?"), (f"{n} {c}", "Sono a buon punto, chiudo entro la scadenza."))):
                db.gantt_messages.insert_one({"id": f"demo_gm_{i}_{k}", "org_id": ORG, "event_id": t["event_id"], "task_id": t["id"], "user_id": u["user_id"] if k else "demo_admin", "author": who, "text": txt, "allegati": [], "kind": "message", "created_at": now})
        print(f"  {n} {c}: permessi «{p}», {r.modified_count + r2.modified_count} attività assegnate")


(link if sys.argv[1:] == ["link"] else base)()
