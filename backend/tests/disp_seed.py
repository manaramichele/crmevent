"""Test isolati: sezione Disponibilità nell'area personale (solo sviluppo). Uso: python3 disp_seed.py seed|test|clean"""
import sys, subprocess, requests
from datetime import datetime, timezone
from pymongo import MongoClient
from dotenv import dotenv_values

env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + "/api"
ORG, EV, PW = "org_hosptest", "ev_hosptest", "HospTest2026!"
now = datetime.now(timezone.utc).isoformat()
RES = []
FS = ["python3", "/app/backend/tests/final_seed.py"]


def ok(c, m):
    RES.append(bool(c)); print(("PASS " if c else "FAIL ") + m)


def login(email):
    s = requests.Session(); assert s.post(f"{API}/auth/login", json={"email": email, "password": PW}).status_code == 200, email; return s


def seed():
    subprocess.run(FS + ["seed"], check=True)
    db.events.update_one({"id": EV}, {"$set": {"fasce_disponibilita": {"2026-12-19": {"pomeriggio": {"start": "14:00", "end": "19:00"}},
                                                                     "2026-12-20": {"mattina": {"start": "06:00", "end": "12:00"}, "pomeriggio": {"start": "12:00", "end": "16:00"}}}}})
    # Rossi (un incarico con turno assegnato) dichiara anche una disponibilità
    db.availabilities.insert_one({"id": "av_disp_rossi", "org_id": ORG, "evento_id": EV, "persona_id": "hp_rossi", "stato": "confermata",
                                  "days": [{"date": "2026-12-20", "fasce": [{"id": "mattina"}]}], "created_at": now, "updated_at": now})


def test():
    s = login("hosptest.admin@example.com")
    me = lambda k: login(f"hosptest.{k}@example.com").get(f"{API}/me/events/{EV}").json()  # noqa: E731
    flat = lambda m: [(d["giorno"], [(r["fascia"], r["dalle"], r["alle"]) for r in d["righe"]]) for d in m["disponibilita"]]  # noqa: E731
    mail = lambda pid: s.get(f"{API}/events/{EV}/staff-email-preview", params={"kind": "esistente", "role": "volunteer", "person_id": pid}).json()["html"]  # noqa: E731
    cat = {x["persona_id"]: x.get("categoria") for x in db.staff.find({"org_id": ORG, "evento_id": EV})}

    v = me("verdi")
    exp = [("Sabato 19 dicembre", [("Pomeriggio", "14:00", "19:00")]), ("Domenica 20 dicembre", [("Mattina", "06:00", "12:00"), ("Pomeriggio", "12:00", "16:00")])]
    ok(flat(v) == exp, f"due incarichi senza turni: disponibilità su più giornate, Mattina e Pomeriggio con orari dell'evento, in ordine cronologico → {flat(v)}")
    ok(len(v["incarichi"]) == 2 and all("disponibilita" not in i for i in v["incarichi"]), "due incarichi: disponibilità complessive una sola volta, non sotto ogni incarico")
    h = mail("hp_verdi")
    rec = sorted(d["date"] for d in db.availabilities.find_one({"org_id": ORG, "evento_id": EV, "persona_id": "hp_verdi"}, sort=[("updated_at", -1)])["days"])
    ok(rec == [d["data"] for d in v["disponibilita"]] and all(f"{d['giorno']} – {d['fasce']}" in h for d in v["disponibilita"]), "anagrafica, mail e area personale: stessi giorni, stesse fasce, stessi orari")
    r = me("rossi")
    ok(flat(r) == [("Domenica 20 dicembre", [("Mattina", "06:00", "12:00")])] and r["incarichi"][0]["orari"] == [{"data": "2026-12-20", "dalle": "06:00", "alle": "10:00"}] and len(r["incarichi"]) == 1,
       "un incarico con turno assegnato: turno sotto l'incarico e disponibilità nella propria sezione, distinti")
    b = me("bianchi")
    ok(b["disponibilita"] == [] and "Orario da definire" not in str(b), "persona senza disponibilità: nessuna sezione, nessun testo sostitutivo")
    ok({cat["hp_verdi"], cat["hp_rossi"]} == {"staff", "volontario"}, f"verificato su Staff e Volontari ({cat['hp_rossi']}, {cat['hp_verdi']})")

    sv = login("hosptest.verdi@example.com")
    r = s.put(f"{API}/persons/hp_verdi/availability/{EV}", json={"days": [{"date": "2026-12-20", "fasce": ["mattina"]}, {"date": "2026-12-21", "fasce": ["mattina", "pomeriggio"]}]})
    v2 = sv.get(f"{API}/me/events/{EV}").json()
    ok(r.status_code == 200 and [d["data"] for d in v2["disponibilita"]] == ["2026-12-20", "2026-12-21"] and flat(v2)[0][1] == [("Mattina", "06:00", "12:00")] and flat(v2)[1][1] == [("Mattina", None, None), ("Pomeriggio", None, None)],
       "modifica dall'anagrafica dopo l'invio della mail: area aggiornata subito nella sessione già aperta; fascia senza orari configurati mostrata senza orari")
    s.put(f"{API}/persons/hp_verdi/availability/{EV}", json={"days": []})
    ok(sv.get(f"{API}/me/events/{EV}").json()["disponibilita"] == [], "disponibilità rimosse: la sezione scompare")
    ok(login("hosptest.admin2@example.com").put(f"{API}/persons/hp_verdi/availability/{EV}", json={"days": []}).status_code == 404 and v["briefing_visibile"] in (True, False), "altra organizzazione: nessuna modifica")
    s.put(f"{API}/persons/hp_verdi/availability/{EV}", json={"days": [{"date": "2026-12-19", "fasce": ["pomeriggio"]}, {"date": "2026-12-20", "fasce": ["mattina", "pomeriggio"]}]})
    print(f"\nRISULTATO: {sum(RES)}/{len(RES)} PASS")


def clean():
    subprocess.run(FS + ["clean"], check=True)


{"seed": seed, "test": test, "clean": clean}[sys.argv[1]]()
print("done", sys.argv[1])
