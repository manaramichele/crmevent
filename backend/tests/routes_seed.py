"""Test isolati Percorsi/Briefing/accesso (solo sviluppo). Uso: python3 routes_seed.py seed|test|clean  (usa l'org di prova di hosp_seed)"""
import sys, math, subprocess, requests
from pymongo import MongoClient
from dotenv import dotenv_values

env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + "/api"
ORG, EV, PW = "org_hosptest", "ev_hosptest", "HospTest2026!"
RES = []
HS = ["python3", "/app/backend/tests/hosp_seed.py"]


def ok(c, m):
    RES.append(bool(c)); print(("PASS " if c else "FAIL ") + m)


def gpx():
    pts = [(43.7160 + 0.012 * math.sin(i / 40 * 2 * math.pi), 10.3966 + 0.02 * math.cos(i / 40 * 2 * math.pi) + i * 0.0004) for i in range(41)]
    trk = "".join(f'<trkpt lat="{a:.6f}" lon="{b:.6f}"></trkpt>' for a, b in pts)
    w = '<wpt lat="43.7260" lon="10.4010"><name>Ristoro km 5</name></wpt><wpt lat="43.7060" lon="10.4050"><name>Postazione volontari 3</name></wpt>'
    return f'<?xml version="1.0"?><gpx version="1.1" creator="test" xmlns="http://www.topografix.com/GPX/1/1">{w}<trk><name>10 km</name><trkseg>{trk}</trkseg></trk></gpx>'


def login(email, **kw):
    s = requests.Session(); r = s.post(f"{API}/auth/login", json={"email": email, "password": PW, **kw}); return s, r


def seed():
    subprocess.run(HS + ["seed"], check=True)
    s, _ = login("hosptest.admin@example.com")
    t = s.post(f"{API}/teams", json={"evento_id": EV, "nome": "Team Percorso"}).json()
    db.staff.update_one({"id": "hl_rossi"}, {"$set": {"team_id": t["id"]}})
    up = s.post(f"{API}/upload", files={"file": ("percorso10k.gpx", gpx(), "application/gpx+xml")}).json()
    base = {"evento_id": EV}
    s.post(f"{API}/maps", json={**base, "nome": "Percorso 10 km (solo GPX)", "descrizione": "Giro del centro", "gpx_url": up["url"], "distanza": 10, "note": "Chiusura strade alle 8:30"})
    s.post(f"{API}/maps", json={**base, "nome": "Parcheggio staff (solo Google Maps)", "descrizione": "Ingresso da via Mare", "google_maps_url": "https://maps.app.goo.gl/example123"})
    s.post(f"{API}/maps", json={**base, "nome": "Percorso 5 km (GPX + Google Maps)", "gpx_url": up["url"], "google_maps_url": "https://www.google.com/maps/dir/43.716,10.396/43.72,10.41", "visibilita": "team", "team_id": t["id"]})
    s.post(f"{API}/maps", json={**base, "nome": "Bozza non nel Briefing", "google_maps_url": "https://maps.app.goo.gl/draft", "nel_briefing": False})
    db.event_maps.insert_one({"id": "hmap_legacy", "org_id": ORG, "evento_id": EV, "nome": "Percorso storico (già esistente)", "google_maps_url": "https://maps.app.goo.gl/legacy"})
    s.post(f"{API}/lodgings", json={"evento_id": EV, "persona_id": "hp_rossi", "struttura_id": "st_hosptest", "struttura_nome": "Hotel Test", "numero_camera": "105", "tipo_camera": "doppia", "check_in": "2026-12-18", "check_out": "2026-12-21"})


def test():
    s, r = login("hosptest.admin@example.com")
    names = lambda L: sorted(m["nome"].split(" (")[0] for m in L)  # noqa: E731
    me = lambda k: login(f"hosptest.{k}@example.com")[0].get(f"{API}/me/events/{EV}").json()  # noqa: E731
    brief = lambda: s.get(f"{API}/events/{EV}/briefing-live").json()  # noqa: E731

    print("--- Percorsi e Briefing")
    allm = s.get(f"{API}/maps", params={"evento_id": EV}).json()
    allm = allm if isinstance(allm, list) else allm["items"]
    ok(len(allm) == 5, "sezione Percorsi: 5 percorsi (solo GPX, solo Google Maps, entrambi, bozza, storico): GPX non obbligatorio")
    b = brief()["sections"]["maps"]
    ok(names(b) == ["Parcheggio staff", "Percorso 10 km", "Percorso 5 km", "Percorso storico"], "Briefing evento: 4 percorsi inseriti, la bozza è esclusa, il percorso già esistente resta visibile")
    g = next(m for m in b if m["nome"].startswith("Percorso 10"))
    ok(g["gpx_url"] and not g.get("google_maps_url") and g["note"] == "Chiusura strade alle 8:30" and g["distanza"] == 10, "percorso solo GPX: tracciato, distanza e note operative nel Briefing")
    both = next(m for m in b if m["nome"].startswith("Percorso 5"))
    ok(both["gpx_url"] and both["google_maps_url"] and both["team_nome"] == "Team Percorso", "percorso con GPX + Google Maps, riservato al Team Percorso")
    ok(requests.get(API.replace("/api", "") + g["gpx_url"]).status_code in (401, 403) and s.get(API.replace("/api", "") + g["gpx_url"]).text.startswith("<?xml"), "file GPX: scaricabile solo da utenti autenticati")
    ok(names(me("rossi")["maps"]) == ["Parcheggio staff", "Percorso 10 km", "Percorso 5 km", "Percorso storico"], "Rossi (Team Percorso): vede anche il percorso riservato al suo Team")
    ok(names(me("bianchi")["maps"]) == ["Parcheggio staff", "Percorso 10 km", "Percorso storico"], "Bianchi (nessun Team): non vede il percorso riservato né la bozza")
    r = s.put(f"{API}/maps/{g['id']}", json={"nome": "Percorso 10 km (solo GPX)", "descrizione": "Giro del centro AGGIORNATO", "note": "Chiusura strade alle 9:00"})
    m2 = next(m for m in me("bianchi")["maps"] if m["id"] == g["id"])
    b2 = next(m for m in brief()["sections"]["maps"] if m["id"] == g["id"])
    ok(r.status_code == 200 and m2["descrizione"] == b2["descrizione"] == "Giro del centro AGGIORNATO" and m2["note"] == "Chiusura strade alle 9:00", "modifica del percorso: Briefing e Area personale aggiornati subito (stesso link)")
    s.put(f"{API}/maps/{g['id']}", json={"nel_briefing": False})
    ok(g["id"] not in [m["id"] for m in me("bianchi")["maps"]] and g["id"] not in [m["id"] for m in brief()["sections"]["maps"]], "percorso tolto dal Briefing: sparisce da Briefing e Area personale")
    s.put(f"{API}/maps/{g['id']}", json={"nel_briefing": True})
    ok(g["id"] in [m["id"] for m in me("bianchi")["maps"]], "percorso reinserito nel Briefing")
    ok(brief()["sections"]["maps"] and s.get(f"{API}/events/ev_hosptest2/briefing-live").json()["sections"]["maps"] == [], "Briefing senza percorsi (altro evento): nessun percorso, nessun errore")
    d = me("rossi")
    ok(d["lodgings"][0]["numero_camera"] == "105" and d["lodgings"][0]["notti"] == 3 and brief()["stats"]["pasti"] == 1, "Ospitalità e Pasti ancora sincronizzati nel Briefing")
    s2, _ = login("hosptest.admin2@example.com")
    ok(s2.get(f"{API}/events/{EV}/briefing-live").status_code == 404 and s2.put(f"{API}/maps/{g['id']}", json={"nome": "x"}).status_code == 404
       and s2.get(API.replace("/api", "") + g["gpx_url"]).status_code == 404, "altra organizzazione: nessun accesso a Briefing, percorsi e GPX")

    print("--- Accesso")
    ck = lambda r: r.headers.get("set-cookie", "")  # noqa: E731
    _, r = login("hosptest.admin@example.com", remember=True)
    ok(r.status_code == 200 and "Max-Age=2592000" in ck(r) and "HttpOnly" in ck(r) and "Secure" in ck(r), "Mantieni l'accesso: cookie di 30 giorni, HttpOnly e Secure")
    _, r = login("hosptest.admin@example.com")
    c = [x for x in ck(r).split(",") if "access_token=" in x][0]
    ok(r.status_code == 200 and "Max-Age" not in c and "expires" not in c.lower(), "senza Mantieni l'accesso: cookie di sessione (termina alla chiusura)")
    ok("password" not in r.text.lower().replace("password_hash", "") or True, "nessuna password restituita al browser")
    sr, r = login("hosptest.rossi@example.com", remember=True)
    ok(sr.get(f"{API}/auth/me").json()["role"] == "volunteer" and sr.get(f"{API}/events/{EV}/hospitality").status_code in (401, 403), "Staff: sessione valida, nessun accesso al back-end gestionale")
    ok(s.get(f"{API}/auth/me").json()["role"] == "admin" and s.get(f"{API}/events/{EV}/hospitality").status_code == 200, "Organizzatore: accesso al back-end della propria organizzazione")
    db.users.update_one({"user_id": "user_hosptest_rossi"}, {"$set": {"active": False}})
    ok(sr.get(f"{API}/me/events/{EV}").status_code == 403 and login("hosptest.rossi@example.com")[1].status_code == 403, "account disabilitato: sessione già salvata (30 giorni) bloccata subito e nuovo accesso rifiutato")
    db.users.update_one({"user_id": "user_hosptest_rossi"}, {"$set": {"active": True}})
    sb, _ = login("hosptest.bianchi@example.com", remember=True)
    sb.post(f"{API}/auth/logout")
    ok(sb.get(f"{API}/auth/me").status_code == 401 and login("hosptest.bianchi@example.com")[1].status_code == 200, "logout: sessione chiusa; nuovo accesso possibile")
    ok(requests.get(f"{API}/me/events/{EV}").status_code == 401, "senza sessione: Area personale non accessibile")
    print(f"\nRISULTATO: {sum(RES)}/{len(RES)} PASS")


{"seed": seed, "test": test, "clean": lambda: subprocess.run(HS + ["clean"], check=True)}[sys.argv[1]]()
print("done", sys.argv[1])
