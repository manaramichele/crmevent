"""Test isolati: Area personale per account gestionali (solo sviluppo). Richiede gantt_seed seed. Uso: python3 area_seed.py seed|test|clean"""
import sys, requests
from datetime import datetime, timezone
from pymongo import MongoClient
from dotenv import dotenv_values

env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + "/api"
ORG, ORG2, EV, EV2, PW = "org_hosptest", "org_hosptest2", "ev_hosptest", "ev_hosptest2", "HospTest2026!"
now = datetime.now(timezone.utc).isoformat()
RES = []
# (persona, org, email, [(evento, categoria, ruolo)])
PEOPLE = [("ap_admin", ORG, "hosptest.admin@example.com", [(EV, "staff", "Direttore di gara"), (EV2, "volontario", "Ristoro")]),
          ("ap_lim", ORG, "HospTest.Limitato@example.com", [(EV2, "staff", "Logistica"), (EV, "volontario", "Percorso")]),
          ("ap_ga", ORG, "hosptest.ga@example.com", [(EV, "staff", "Accrediti")]),
          ("ap_gb", ORG, "hosptest.gb@example.com", [(EV, "volontario", "Arrivo")]),
          ("ap_admin_org2", ORG2, "hosptest.admin@example.com", [("ev_org2", "staff", "Altra organizzazione")]),
          ("ap_super", ORG, "manara.michele.pro@gmail.com", [(EV, "staff", "Supervisione")]),
          ("ap_omonimo", ORG, "hosptest.altro.gc@example.com", [(EV, "staff", "Omonimo")])]


def ok(c, m):
    RES.append(bool(c)); print(("PASS " if c else "FAIL ") + m)


def login(email):
    s = requests.Session(); assert s.post(f"{API}/auth/login", json={"email": email, "password": PW}).status_code == 200, email; return s


def clean():
    db.staff.delete_many({"id": {"$regex": "^apl_"}, "org_id": {"$in": [ORG, ORG2]}})
    db.persons.delete_many({"id": {"$regex": "^ap_"}, "org_id": {"$in": [ORG, ORG2]}})


def seed():
    clean()
    for pid, org, email, links in PEOPLE:
        nome, cognome = ("Collab", "GC") if pid == "ap_omonimo" else ("Area", pid[3:].title())
        db.persons.insert_one({"id": pid, "org_id": org, "nome": nome, "cognome": cognome, "email": email, "created_at": now})
        for ev, cat, ruolo in links:
            db.staff.insert_one({"id": f"apl_{pid[3:]}_{ev}", "org_id": org, "persona_id": pid, "evento_id": ev, "categoria": cat, "stato": "confermato",
                                 "ruolo": ruolo, "orari": [{"data": "2026-12-20", "dalle": "08:00", "alle": "12:00"}], "created_at": now, "updated_at": now})


def test():
    area = lambda s: s.get(f"{API}/me/area").json().get("personale")  # noqa: E731
    evs = lambda s: {x["event"]["id"]: x["presence"]["categoria"] for x in s.get(f"{API}/me/events").json()["events"]}  # noqa: E731
    A, L, GA, GB, GC, A2, V = (login(f"hosptest.{k}@example.com") for k in ("admin", "limitato", "ga", "gb", "gc", "admin2", "verdi"))

    ok(area(A) and evs(A) == {EV: "staff", EV2: "volontario"}, f"Organizzatore: Staff in un evento e Volontario in un altro, ruolo operativo per evento → {evs(A)}")
    ok(area(L) and evs(L) == {EV2: "staff", EV: "volontario"}, f"Amministratore (email con maiuscole diverse): Staff e Volontario su eventi diversi → {evs(L)}")
    ok(area(GA) and evs(GA) == {EV: "staff"}, "Collaboratore assegnato come Staff")
    ok(area(GB) and evs(GB) == {EV: "volontario"}, "Collaboratore assegnato come Volontario")
    ok(area(GC) is False and evs(GC) == {} and GC.get(f"{API}/me/events/{EV}").status_code == 404, "account senza assegnazioni (omonimo con altra email): nessuna Area personale, nessun collegamento per nome")
    ok(area(A2) is False and evs(A2) == {}, "account di un'altra organizzazione: nessuna Area personale")
    ok("ev_org2" not in evs(A) and A.get(f"{API}/me/events/ev_org2").status_code == 404, "stessa email in un'organizzazione di cui non si è membri: evento non visibile (404)")

    d = A.get(f"{API}/me/events/{EV}").json()
    ok(d["presence"]["persona_id"] == "ap_admin" and d["incarichi"] and d["incarichi"][0]["orari"] == [{"data": "2026-12-20", "dalle": "08:00", "alle": "12:00"}] and "disponibilita" in d,
       "dettaglio evento: incarichi, turni e disponibilità della propria anagrafica")
    ok(all(x.get("persona_id") == "ap_admin" for x in d["lodgings"] + d["meals"]) and all(set(c) <= {"nome", "cognome", "ruolo", "foto_url", "is_leader"} for c in d["colleagues"]),
       "nessun dato personale di altri partecipanti (ospitalità e pasti solo propri, colleghi solo nome/ruolo)")
    ok(d["briefing_visibile"] is False and A.get(f"{API}/me/events/{EV}/general-briefing").status_code == 404, "Briefing non autorizzato: non visibile nell'Area personale (404)")

    ok(A.get(f"{API}/events").status_code == 200 and A.get(f"{API}/gantt/overview?events={EV}").status_code == 200 and A.get(f"{API}/auth/me").json().get("role") == "admin",
       "permessi e ruolo del gestionale invariati dopo l'uso dell'Area personale")
    ok(GB.get(f"{API}/gantt/overview?events={EV}").status_code == 403 and GB.get(f"{API}/me/events/{EV}").status_code == 200,
       "Collaboratore senza permesso Cronoprogramma: Area personale sì, Cronoprogramma ancora 403")
    ok(area(V) and EV in evs(V), "account Volontario esistente: Area personale invariata")
    ok(db.persons.count_documents({"email": {"$regex": "^hosptest.admin@example.com$", "$options": "i"}, "org_id": ORG}) == 1 and "person_id" not in (db.users.find_one({"user_id": "user_hosptest"}) or {}),
       "nessuna anagrafica duplicata e nessuna modifica all'account")

    db.staff.update_one({"id": f"apl_ga_{EV}"}, {"$set": {"org_id": "org_revocata"}})  # revoca dell'assegnazione (ripristinata sotto)
    ok(area(GA) is False and GA.get(f"{API}/me/events/{EV}").status_code == 404, "revoca dell'assegnazione operativa: Area personale non più disponibile nella sessione attiva")
    db.staff.update_one({"id": f"apl_ga_{EV}"}, {"$set": {"org_id": ORG}})
    db.persons.update_one({"id": "ap_gb"}, {"$set": {"invite_status": "accesso_disabilitato"}})
    ok(area(GB) is False and GB.get(f"{API}/me/events/{EV}").status_code == 404, "anagrafica con accesso disabilitato: esclusa")
    db.persons.update_one({"id": "ap_gb"}, {"$unset": {"invite_status": ""}})
    S = requests.Session(); assert S.post(f"{API}/auth/login", json={"email": "manara.michele.pro@gmail.com", "password": "CrmEvent2026!"}).status_code == 200
    H = lambda o: {"X-Org-Id": o}  # noqa: E731
    ok(S.get(f"{API}/me/area", headers=H(ORG)).json()["personale"] is True and [x["event"]["id"] for x in S.get(f"{API}/me/events", headers=H(ORG)).json()["events"]] == [EV]
       and S.get(f"{API}/me/events/{EV}", headers=H(ORG)).json()["presence"]["persona_id"] == "ap_super", "Super Admin assegnato come Staff nell'organizzazione attiva: Area personale disponibile")
    ok(S.get(f"{API}/me/area", headers=H(ORG2)).json()["personale"] is False and S.get(f"{API}/me/events/{EV}", headers=H(ORG2)).status_code == 404, "Super Admin con un'altra organizzazione attiva: nessuna Area personale, evento 404")
    ok(S.get(f"{API}/events", headers=H(ORG)).status_code == 200 and S.get(f"{API}/auth/me").json()["role"] == "superadmin", "Super Admin: ruolo e gestionale invariati")
    ok(requests.get(f"{API}/me/area").status_code == 401, "senza autenticazione: 401")
    print(f"RISULTATO: {sum(RES)}/{len(RES)} PASS")


if __name__ == "__main__":
    {"seed": seed, "test": test, "clean": clean}[sys.argv[1]]()
