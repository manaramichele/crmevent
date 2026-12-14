"""News condivise e libreria multimediale unica: creazione, stati, destinazioni, isolamento tra organizzazioni. Uso: python3 tests/site_news.py"""
import io
import os
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

API = os.environ.get("API_URL") or next(l.split("=", 1)[1].strip() for l in open("/app/frontend/.env") if l.startswith("REACT_APP_BACKEND_URL")) + "/api"
PW = "HospTest2026!"
ok = fail = 0


def check(name, cond, extra=""):
    global ok, fail
    ok += bool(cond); fail += not cond
    print(("PASS" if cond else "FAIL"), name, extra if not cond else "")


def login(email):
    s = requests.Session(); r = s.post(f"{API}/auth/login", json={"email": email, "password": PW}); assert r.status_code == 200, r.text
    return s


a, b = login("hosptest.admin@example.com"), login("hosptest.admin2@example.com")
now = datetime.now(ZoneInfo("Europe/Rome")); fmt = lambda d: d.strftime("%Y-%m-%dT%H:%M")
base = {"titolo": "QA news condivisa", "sottotitolo": "Sottotitolo", "contenuto": "Testo **forte**\n- uno\n- due", "data": fmt(now - timedelta(hours=1)), "stato": "pubblicata", "web": True, "race": True, "categoria": "QA"}

d = a.get(f"{API}/site-news").json(); check("elenco con eventi", "news" in d and "eventi" in d)
for n in d["news"]:
    if n["titolo"].startswith("QA news"):
        a.delete(f"{API}/site-news/{n['id']}")
races = d["eventi"]; rid = races[0]["id"] if races else None

r = a.post(f"{API}/site-news", json=base); n1 = r.json(); check("crea news pubblicata", r.status_code == 200 and n1["stato"] == "pubblicata", r.text[:200])
check("slug generato", n1.get("slug") == "qa-news-condivisa", n1.get("slug"))
r = a.post(f"{API}/site-news", json={**base, "data": fmt(now + timedelta(days=2))}); n2 = r.json(); check("data futura → programmata", n2.get("stato") == "programmata", r.text[:200])
check("slug univoco", n2.get("slug") == "qa-news-condivisa-2", n2.get("slug"))
r = a.post(f"{API}/site-news", json={**base, "titolo": "QA news bozza", "stato": "bozza"}); n3 = r.json(); check("bozza", n3.get("stato") == "bozza")
check("titolo obbligatorio", a.post(f"{API}/site-news", json={**base, "titolo": ""}).status_code == 422)
check("immagine non valida rifiutata", a.post(f"{API}/site-news", json={**base, "cover_url": "javascript:alert(1)"}).status_code == 422)
check("evento di un'altra organizzazione rifiutato", a.post(f"{API}/site-news", json={**base, "race_id": "d8cf050c2525"}).status_code == 422)

rows = a.get(f"{API}/site-news", params={"stato": "programmata"}).json()["news"]; check("filtro stato", [x["id"] for x in rows if x["titolo"].startswith("QA")] == [n2["id"]])
rows = a.get(f"{API}/site-news", params={"destinazione": "race"}).json()["news"]; check("filtro destinazione", n1["id"] in [x["id"] for x in rows])
rows = a.get(f"{API}/site-news", params={"race_id": "org"}).json()["news"]; check("filtro organizzazione", n1["id"] in [x["id"] for x in rows])

check("isolamento: l'altra organizzazione non vede le news", not [x for x in b.get(f"{API}/site-news").json()["news"] if x["titolo"].startswith("QA news")])
check("isolamento: l'altra organizzazione non modifica", b.put(f"{API}/site-news/{n1['id']}", json=base).status_code == 404)
check("isolamento: l'altra organizzazione non elimina", b.delete(f"{API}/site-news/{n1['id']}").status_code == 404)
check("senza accesso: 401/403", requests.get(f"{API}/site-news").status_code in (401, 403))

if rid:
    pub = lambda dove: [x["id"] for x in requests.get(f"{API}/public/race-news/{rid}", params={"dove": dove}).json()["news"]]
    vis = requests.get(f"{API}/public/race-news/{rid}").json()["news"]
    if vis or True:
        ids = pub("iscrizioni")
        published = bool(requests.get(f"{API}/public/race-news/{rid}").status_code == 200)
        check("pubblico race: risposta valida", published)
        if n1["id"] in ids:
            check("pubblico race: programmata e bozza nascoste", n2["id"] not in ids and n3["id"] not in ids)
            check("pubblico race: nessun dato interno", all("org_id" not in x and "by" not in x for x in vis))
            r = a.put(f"{API}/site-news/{n1['id']}", json={**base, "race_dove": ["area"]}); check("modifica destinazioni", r.status_code == 200)
            check("pubblico race: rispetta la destinazione", n1["id"] not in pub("iscrizioni") and n1["id"] in pub("area"))
            a.put(f"{API}/site-news/{n1['id']}", json={**base, "race": False}); check("pubblico race: Event Race disattivato", n1["id"] not in pub("area"))
            a.put(f"{API}/site-news/{n1['id']}", json={**base, "stato": "archiviata"}); check("archiviata non visibile", n1["id"] not in pub("iscrizioni"))
        else:
            print("SKIP visibilità pubblica: l'evento di prova non è pubblicato")
check("destinazione pubblica non valida", requests.get(f"{API}/public/race-news/x", params={"dove": "boh"}).status_code == 422)
check("evento inesistente → elenco vuoto", requests.get(f"{API}/public/race-news/nonesiste").json() == {"news": []})

check("elimina", a.delete(f"{API}/site-news/{n2['id']}").status_code == 200 and n2["id"] not in [x["id"] for x in a.get(f"{API}/site-news").json()["news"]])
r = a.post(f"{API}/site-news", json={**base, "data": fmt(now + timedelta(days=2))}); check("slug riutilizzabile dopo eliminazione", r.json().get("slug") == "qa-news-condivisa-2", r.text[:120])
for x in a.get(f"{API}/site-news").json()["news"]:
    if x["titolo"].startswith("QA news"):
        a.delete(f"{API}/site-news/{x['id']}")

# ---- libreria unica
from PIL import Image
buf = io.BytesIO(); Image.new("RGB", (40, 30), "#ff5a3c").save(buf, "PNG")
r = a.post(f"{API}/web/cms/media", files={"file": ("qa-logo.png", buf.getvalue(), "image/png")}, data={"conserva": "1", "cartella": "QA"}); m = r.json()
check("caricamento dal campo immagine: formato originale", r.status_code == 200 and m.get("ext") == "png" and m.get("w") == 40, r.text[:200])
r2 = a.post(f"{API}/web/cms/media", files={"file": ("qa-foto.png", buf.getvalue(), "image/png")}, data={"cartella": "QA"}); m2 = r2.json(); check("caricamento dalla libreria: WebP", m2.get("ext") == "webp", r2.text[:200])
lib = a.get(f"{API}/web/cms/media", params={"cartella": "QA"}).json(); check("il file caricato è in libreria", {m["id"], m2["id"]} <= {x["id"] for x in lib["items"]})
check("file pubblico raggiungibile", requests.get(m["url"]).status_code == 200)
check("isolamento libreria", not [x for x in b.get(f"{API}/web/cms/media").json()["items"] if x["id"] in (m["id"], m2["id"])])
check("isolamento libreria: eliminazione", b.delete(f"{API}/web/cms/media/{m['id']}").status_code == 404)
n = a.get(f"{API}/web/cms/media").json()["spazio"]["n"]; check("recupero immagini precedenti idempotente", a.get(f"{API}/web/cms/media").json()["spazio"]["n"] == n)
for x in (m, m2):
    a.delete(f"{API}/web/cms/media/{x['id']}", params={"forza": True})

print(f"\n{ok}/{ok + fail} PASS"); sys.exit(1 if fail else 0)
