"""Test isolati: conteggio camere per identificativo univoco (solo sviluppo). Uso: python3 rooms_seed.py seed|test|clean"""
import sys, io, subprocess, requests
from datetime import datetime, timezone
from pymongo import MongoClient
from dotenv import dotenv_values

env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + "/api"
ORG, EV, EVX, PW = "org_hosptest", "ev_hosptest2", "ev_hosptest", "HospTest2026!"
now = datetime.now(timezone.utc).isoformat()
RES = []
VM = {"evento_id": EV, "struttura_id": "st_rvm", "struttura_nome": "Villa Madrè Apartments"}
HT = {"evento_id": EV, "struttura_id": "st_hosptest", "struttura_nome": "Hotel Test"}
D = {"check_in": "2026-12-18", "check_out": "2026-12-20"}


def ok(c, m):
    RES.append(bool(c)); print(("PASS " if c else "FAIL ") + m)


def old_count(lodgings):
    """Copia della logica precedente (`_compute_rooms`), solo per il confronto."""
    n = len(lodgings); parent = list(range(n))

    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x
    members = [{l.get("persona_id")} | {o["persona_id"] for o in (l.get("occupanti") or []) if isinstance(o, dict) and o.get("persona_id")} for l in lodgings]
    sig = [(l.get("struttura_nome") or "", l.get("check_in") or "", l.get("check_out") or "") for l in lodgings]
    room = [((l.get("struttura_id") or l.get("struttura_nome") or "").lower(), (l.get("numero_camera") or "").strip().lower()) for l in lodgings]
    for i in range(n):
        for j in range(i + 1, n):
            if (room[i][1] and room[i] == room[j]) or (not room[i][1] and not room[j][1] and sig[i] == sig[j] and members[i] & members[j]):
                parent[find(i)] = find(j)
    out = {"totali": 0, "singole": 0, "doppie": 0, "triple": 0, "altre": 0}
    for g in {find(i) for i in range(n)}:
        t = next((lodgings[i].get("tipo_camera") for i in range(n) if find(i) == g and lodgings[i].get("tipo_camera")), None)
        out[{"singola": "singole", "doppia": "doppie", "tripla": "triple"}.get(t, "altre")] += 1
        out["totali"] += 1
    return out


def seed():
    subprocess.run(["python3", "/app/backend/tests/final_seed.py", "seed"], check=True)
    db.structures.insert_one({"id": "st_rvm", "org_id": ORG, "nome": "Villa Madrè Apartments", "tipologia": "Appartamenti", "indirizzo": "Viale delle Cascine 142", "citta": "Pisa", "created_at": now})
    for i in range(1, 18):
        db.persons.insert_one({"id": f"hp_r{i}", "org_id": ORG, "nome": f"Nome{i:02d}", "cognome": f"Camere{i:02d}", "created_at": now})
        db.staff.insert_one({"id": f"hl_r{i}", "org_id": ORG, "persona_id": f"hp_r{i}", "evento_id": EV, "categoria": "staff", "stato": "confermato", "created_at": now})


def test():
    s = requests.Session(); assert s.post(f"{API}/auth/login", json={"email": "hosptest.admin@example.com", "password": PW}).status_code == 200
    H = lambda e=EV: s.get(f"{API}/events/{e}/hospitality").json()  # noqa: E731
    R = lambda: H()["rooms"]  # noqa: E731
    T = lambda r=None: tuple((r or R())[k] for k in ("totali", "singole", "doppie", "triple", "altre"))  # noqa: E731
    lod = lambda i: db.lodgings.find_one({"org_id": ORG, "evento_id": EV, "persona_id": f"hp_r{i}"})  # noqa: E731
    lods = lambda: list(db.lodgings.find({"org_id": ORG, "evento_id": EV}, {"_id": 0}))  # noqa: E731

    def put(i, base, num, tipo, **kw):
        r = s.post(f"{API}/lodgings", json={**base, **({"numero_camera": num} if num else {}), "tipo_camera": tipo, "persona_id": f"hp_r{i}", **{**D, **kw}}); assert r.status_code == 200, r.text

    print("--- esempio Villa Madrè")
    for i, num, tipo in ((1, "101", "doppia"), (2, "101", "doppia"), (3, "102", "tripla"), (4, "102", "tripla"), (5, "102", "tripla"), (6, "103", "tripla"), (8, "104", "singola")):
        put(i, VM, num, tipo)
    put(7, VM, "103", "tripla", check_in="2026-12-19", check_out="2026-12-21")
    r = R()
    ok(T(r) == (4, 1, 1, 2, 0) and r["occupanti"] == 8 and r["posti_letto"] == 9, f"esempio: 4 camere (1 singola, 1 doppia, 2 triple, 0 altre), 8 occupanti → {T(r)}, occ {r['occupanti']}")
    ok(len(H()["camere"]) == 4 and H()["summary"]["camere"] == 4, "totale = camere distinte della linguetta Camere")
    ok(next(x for x in H()["camere"] if x["numero_camera"] == "103")["tipo_camera"] == "tripla", "tripla con due occupanti e date diverse: resta una tripla, contata una volta")
    put(9, HT, "101", "doppia")
    ok(T() == (5, 1, 2, 2, 0), "doppia con un solo occupante; stesso numero 101 in un'altra struttura: camera distinta")
    put(10, VM, "104", "singola", check_in="2026-12-20", check_out="2026-12-21")
    ok(T() == (5, 1, 2, 2, 0) and R()["occupanti"] == 10, "camera usata da persone diverse in giorni successivi: contata una volta")

    print("--- camere senza numero")
    put(11, VM, None, "doppia"); put(12, VM, None, "doppia")
    lab = sorted(x["etichetta"] for x in H()["camere"] if not x["numero_camera"])
    ok(T() == (7, 1, 4, 2, 0) and lab == ["Doppia 01", "Doppia 02"], f"due doppie senza numero nella stessa struttura: due camere distinte {lab}")
    r = s.post(f"{API}/hospitality/rooms/add", json={"host_lodging_id": lod(11)["id"], "persona_id": "hp_r13"})
    ok(r.status_code == 200 and T() == (7, 1, 4, 2, 0) and R()["occupanti"] == 13, "secondo occupante nella «Doppia 01»: nessuna nuova camera")
    s.post(f"{API}/lodgings", json={**VM, "tipo_camera": "tripla", "persona_id": "hp_r14"})
    r = R()
    ok(T(r) == (8, 1, 4, 3, 0) and r["occupanti"] == 14, "occupante senza date: la camera è contata nel totale")

    print("--- per giorno")
    g = r["per_giorno"]
    a, b = g["2026-12-18"], g["2026-12-20"]
    ok((a["camere"], a["singole"], a["doppie"], a["triple"], a["altre"], a["persone"], a["posti_occupati"], a["posti_disponibili"]) == (7, 1, 4, 2, 0, 10, 10, 8), f"notte 18: 7 camere, 10 persone, 10 posti occupati, 8 disponibili → {a}")
    ok((b["camere"], b["singole"], b["triple"], b["doppie"], b["persone"]) == (2, 1, 1, 0, 2), "notte 20: solo le camere realmente occupate (103 e 104)")
    ok("2026-12-21" not in g, "il giorno di partenza non è una notte")
    vm = next(x for x in r["per_struttura"] if x["struttura"].startswith("Villa"))
    ok((vm["totali"], vm["singole"], vm["doppie"], vm["triple"], vm["occupanti"], vm["posti_letto"]) == (7, 1, 3, 3, 13, 16) and [n["camere"] for n in vm["notti"]] == [6, 6, 2], f"per struttura: camere, tipologie, occupanti, posti letto e occupazione per notte → {vm['totali']} camere, notti {[(n['data'][-2:], n['camere'], n['persone']) for n in vm['notti']]}")

    print("--- assegnazioni precedenti senza identificativo")
    for i in (15, 16, 17):
        db.lodgings.insert_one({"id": f"l_old{i}", "org_id": ORG, **VM, "persona_id": f"hp_r{i}", "tipo_camera": "tripla", "check_in": "2026-12-18", "check_out": "2026-12-19", "created_at": now})
    r, old = R(), old_count(lods())
    print(f"     confronto → logica precedente: {old} | logica corretta: {dict(zip(('totali', 'singole', 'doppie', 'triple', 'altre'), T(r)))} + {len(r['senza_camera'])} da assegnare")
    ok(old["totali"] == 12 and T(r) == (8, 1, 4, 3, 0) and len(r["senza_camera"]) == 3 and r["per_giorno"]["2026-12-18"]["persone"] == 13, "tre persone in tripla senza identificativo: prima 12 camere (una per persona senza numero), ora 0 camere e 3 segnalazioni (persone presenti comunque contate)")
    ok(db.lodgings.count_documents({"id": {"$regex": "^l_old"}, "camera_ref": {"$exists": True}}) == 0, "nessuna modifica automatica alle assegnazioni esistenti")
    s.post(f"{API}/hospitality/rooms/new", json={"lodging_id": "l_old15"})
    s.post(f"{API}/hospitality/rooms/move", json={"lodging_id": "l_old16", "target_lodging_id": "l_old15"})
    r = R()
    ok(T(r) == (9, 1, 4, 4, 0) and len(r["senza_camera"]) == 1 and sorted(x["etichetta"] for x in H()["camere"] if x["tipo_camera"] == "tripla" and not x["numero_camera"]) == ["Tripla 01", "Tripla 02"], "scelta esplicita: «Nuova camera» + assegnazione di un secondo occupante = una sola camera in più")
    ok(s.post(f"{API}/hospitality/rooms/new", json={"lodging_id": "l_old15"}).status_code == 400, "«Nuova camera» su pernottamento già collegato: rifiutata")

    print("--- spostamento")
    s.post(f"{API}/hospitality/rooms/move", json={"lodging_id": lod(2)["id"], "target_lodging_id": lod(9)["id"]})
    cam = {(x["struttura_nome"][:5], x["numero_camera"]): len(x["occupanti"]) for x in H()["camere"]}
    ok(T() == (9, 1, 4, 4, 0) and cam[("Villa", "101")] == 1 and cam[("Hotel", "101")] == 2 and lod(2)["check_in"] == "2026-12-18", "spostamento tra due camere: totale invariato, occupanti aggiornati, date conservate")
    s.post(f"{API}/hospitality/rooms/unlink", json={"lodging_id": lod(1)["id"]})
    ok(T() == (8, 1, 3, 4, 0) and len(R()["senza_camera"]) == 2, "camera rimasta senza occupanti: non più conteggiata")

    print("--- esportazioni")
    rep, r = s.get(f"{API}/events/{EV}/hospitality/export", params={"format": "json"}).json(), R()
    ok(rep["Riepilogo"][1][0][:7] == [*T(r), r["occupanti"], r["posti_letto"]] and len({(x[0], x[1]) for x in rep["Camere"][1]}) == r["totali"]
       and sum(x[2] for x in rep["Strutture"][1]) == r["totali"] and len(rep["Per giorno"][1]) == len(r["per_giorno"]), "esportazione: stessi totali del riepilogo, camere distinte = totale")
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(s.get(f"{API}/events/{EV}/hospitality/export").content))
    ok(wb.sheetnames == ["Riepilogo", "Occupanti", "Camere", "Strutture", "Per giorno", "Per notte"] and [c.value for c in wb["Riepilogo"][2]][:5] == list(T(r))
       and "Doppia 01" in {c.value for c in wb["Camere"]["B"]}, "Excel: fogli Riepilogo e Per giorno, identificativi interni delle camere senza numero")
    pdf = s.get(f"{API}/events/{EV}/hospitality/export", params={"format": "pdf"}).content; open("/tmp/ospitalita.pdf", "wb").write(pdf)
    txt = subprocess.run(["pdftotext", "-layout", "/tmp/ospitalita.pdf", "-"], capture_output=True, text=True).stdout
    ok(pdf[:4] == b"%PDF" and "Riepilogo camere" in txt and "Riepilogo per giorno" in txt and "Tripla 02" in txt, "PDF: riepilogo camere, per giorno e identificativi interni")

    print("--- separazione")
    s2 = requests.Session(); s2.post(f"{API}/auth/login", json={"email": "hosptest.admin2@example.com", "password": PW})
    ok(H(EVX)["rooms"]["totali"] == len(H(EVX)["camere"]) and s2.get(f"{API}/events/{EV}/hospitality").status_code == 404
       and s2.post(f"{API}/hospitality/rooms/new", json={"lodging_id": "l_old17"}).status_code == 404, "altro evento: conteggio separato; altra organizzazione: nessun accesso")
    print(f"\nRISULTATO: {sum(RES)}/{len(RES)} PASS")


def clean():
    subprocess.run(["python3", "/app/backend/tests/final_seed.py", "clean"], check=True)


{"seed": seed, "test": test, "clean": clean}[sys.argv[1]]()
print("done", sys.argv[1])
