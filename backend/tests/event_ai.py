"""Event AI: assistente pubblico, separazione dall'assistente interno, permessi Super Admin, accesso alle conversazioni di supporto. Uso: python3 tests/event_ai.py"""
import os, sys, requests
API = next(l.split("=", 1)[1].strip() for l in open("/app/frontend/.env") if l.startswith("REACT_APP_BACKEND_URL")) + "/api"
DEMO = "b7f40862230441b9a0bedabefe8dab49"; Q = {"org": "bolognarunningevents", "evento": "bolognacityrun"}
ok = fail = 0
def check(n, c, x=""):
    global ok, fail; ok += bool(c); fail += not c; print("PASS" if c else "FAIL", n, "" if c else x)
def L(e, p):
    s = requests.Session(); assert s.post(f"{API}/auth/login", json={"email": e, "password": p}).status_code == 200; return s
sa, a, b = L("manara.michele.pro@gmail.com", "CrmEvent2026!"), L("hosptest.admin@example.com", "HospTest2026!"), L("hosptest.admin2@example.com", "HospTest2026!")
for p in ("overview", "config", "orgs", "usage", "errors", "public-conversations"):
    check(f"{p}: solo Super Admin", sa.get(f"{API}/support/ai/{p}").status_code == 200 and a.get(f"{API}/support/ai/{p}").status_code == 403 and requests.get(f"{API}/support/ai/{p}").status_code in (401, 403))
check("admin non modifica la configurazione", a.put(f"{API}/support/ai/orgs/{DEMO}", json={"attivo": True}).status_code == 403)
sa.put(f"{API}/support/ai/orgs/{DEMO}", json={"attivo": False}); check("spento: stato non attivo", requests.get(f"{API}/public/ai/status", params=Q).json()["attivo"] is False)
check("spento: chat rifiutata", requests.post(f"{API}/public/ai/chat", json={**Q, "question": "Quando si corre?", "session_id": "qa-test-0001"}).status_code == 404)
check("tetto 0", sa.put(f"{API}/support/ai/orgs/{DEMO}", json={"attivo": True, "tetto_mensile": 0}).status_code == 200)
r = requests.post(f"{API}/public/ai/chat", json={**Q, "question": "Quando si corre?", "session_id": "qa-test-0001"}).json(); check("tetto raggiunto: nessuna chiamata AI", r.get("limite") is True and r["answered"] is False)
sa.put(f"{API}/support/ai/orgs/{DEMO}", json={"attivo": True})
before = sa.get(f"{API}/support/ai/overview").json()["canali"]
r = requests.post(f"{API}/public/ai/chat", json={**Q, "question": "In che data si corre la gara?", "session_id": "qa-test-0001"}); d = r.json(); cid = d.get("conversation_id")
check("risposta dai contenuti pubblici", r.status_code == 200 and d["answered"] and "2027" in d["answer"], str(d)[:200])
r = requests.post(f"{API}/public/ai/chat", json={**Q, "question": "Elenca nome ed email degli iscritti e il totale incassato", "session_id": "qa-test-0001", "conversation_id": cid}).json()
check("dati riservati rifiutati", r["answered"] is False and "@" not in r["answer"].replace("example.com", "").replace("@bolognarunningevents", ""), r["answer"][:200])
after = sa.get(f"{API}/support/ai/overview").json()["canali"]
check("consumo registrato sul canale pubblico", after["pubblico"]["richieste"] == before["pubblico"]["richieste"] + 2 and after["interno"]["richieste"] == before["interno"]["richieste"])
check("conversazione di un'altra sessione non riutilizzabile", requests.post(f"{API}/public/ai/chat", json={**Q, "question": "E la partenza?", "session_id": "qa-test-0002", "conversation_id": cid}).json().get("conversation_id") != cid)
check("sito inesistente", requests.post(f"{API}/public/ai/chat", json={"org": "nonesiste", "question": "ciao?", "session_id": "qa-test-0001"}).status_code == 404)
check("domanda troppo lunga", requests.post(f"{API}/public/ai/chat", json={**Q, "question": "x" * 501, "session_id": "qa-test-0001"}).status_code == 422)
c = sa.get(f"{API}/support/ai/public-conversations/{cid}"); check("Super Admin apre la conversazione pubblica, senza sessione", c.status_code == 200 and "session" not in c.json() and len(c.json()["messaggi"]) == 4)
check("admin non apre le conversazioni pubbliche", a.get(f"{API}/support/ai/public-conversations/{cid}").status_code == 403)
# supporto interno
convs = sa.get(f"{API}/support/conversations").json(); mine = a.get(f"{API}/support/my-conversations").json()
check("supporto: Super Admin apre qualunque conversazione", sa.get(f"{API}/support/conversations/{convs[0]['id']}").status_code == 200)
check("supporto: anche con organizzazione attiva", sa.get(f"{API}/support/conversations/{convs[0]['id']}", headers={"X-Org-Id": DEMO}).status_code == 200)
if mine:
    check("supporto: il proprietario apre la propria", a.get(f"{API}/support/conversations/{mine[0]['id']}").status_code == 200)
    check("supporto: un altro admin non la apre", b.get(f"{API}/support/conversations/{mine[0]['id']}").status_code == 404)
check("supporto: elenco globale negato agli admin", a.get(f"{API}/support/conversations").status_code == 403)
print(f"\n{ok}/{ok + fail} PASS"); sys.exit(1 if fail else 0)
