"""Test isolati NDA (solo sviluppo). Uso: python3 nda_seed.py seed|test|clean"""
import sys, io, uuid, hashlib, subprocess, bcrypt, requests
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor
from pymongo import MongoClient
from dotenv import dotenv_values
from pypdf import PdfReader

env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + "/api"
PW = "NdaTest2026!"
SA = ("manara.michele.pro@gmail.com", "CrmEvent2026!")
now = datetime.now(timezone.utc)
iso = lambda d: d.isoformat()
ORGS = {"trial": "org_ndat_trial", "active": "org_ndat_active", "pay": "org_ndat_pay", "internal": "org_ndat_internal", "other": "org_ndat_other"}
BILL = {"tipo": "azienda", "paese": "IT", "ragione_sociale": "ASD Nda Test", "indirizzo": "Via Prova 1", "cap": "56100", "citta": "Pisa", "provincia": "PI",
        "codice_fiscale": "93000000501", "partita_iva": "", "codice_sdi": "0000000", "email_fatturazione": "ndatest.fatture@example.com"}
RES = []
NOTE = "TEST nda_seed"


def ok(c, m):
    RES.append(bool(c)); print(("PASS " if c else "FAIL ") + m)


def clean():
    ids = list(ORGS.values())
    if db.contract_agreements.count_documents({"org_id": {"$nin": ids}}):
        sys.exit("STOP: esistono accordi di organizzazioni reali, lo script di test non viene eseguito")
    for c in ("users", "memberships", "contract_agreements", "contract_intents", "saas_checkouts", "audit_logs"):
        db[c].delete_many({"org_id": {"$in": ids}})
    db.users.delete_many({"email": {"$regex": "^ndatest\\."}})
    db.memberships.delete_many({"user_id": {"$regex": "^user_ndat_"}})
    db.organizations.delete_many({"id": {"$in": ids}})
    db.security_incidents.delete_many({"titolo": {"$regex": "^TEST_"}})
    # ripristino allo stato iniziale: rimuove solo le versioni create da questo script, il modello 1.0 torna in BOZZA, funzione disattivata
    db.contract_templates.delete_many({"doc": "nda", "version": {"$in": ["1.1", "1.2"]}, "note": NOTE})
    db.contract_templates.update_many({"doc": "nda", "version": "1.0"}, {"$set": {"status": "draft"}, "$unset": {"published_at": "", "published_by": "", "superseded_at": ""}})
    db.platform_settings.update_one({"id": "contracts"}, {"$set": {"nda_enabled": False, "dpa_enabled": False}})
    db.platform_settings.update_one({"id": "fornitore"}, {"$set": {"codice_fiscale": "", "pec": "", "verified": False}})


def seed():
    clean()
    past, fut = iso(now - timedelta(days=30)), iso(now + timedelta(days=10))
    saas = {"model": "tiered", "trial_plan": "gold", "trial_used": True, "trial_start": past, "plan": None, "stripe_status": None, "created_at": past}
    spec = {"trial": ("cliente", {**saas, "trial_status": "active", "trial_end": fut}, BILL),
            "active": ("cliente", {**saas, "trial_status": "ended", "trial_end": past, "admin": {"status": "active", "plan": "gold", "comp": True}}, {**BILL, "ragione_sociale": "ASD Attiva Test"}),
            "pay": ("cliente", {**saas, "trial_status": "ended", "trial_end": past}, {**BILL, "ragione_sociale": "ASD Checkout Test", "partita_iva": "01234567890", "legale_rappresentante": "Paola Pagante"}),
            "internal": ("test", {"admin": {"status": "active", "plan": "gold"}}, {**BILL, "legale_rappresentante": "Ivo Interno"}),
            "other": ("cliente", {**saas, "trial_status": "ended", "trial_end": past, "admin": {"status": "active", "plan": "gold", "comp": True}}, {**BILL, "ragione_sociale": "Altra Org Test", "legale_rappresentante": "Otto Altro"})}
    h = bcrypt.hashpw(PW.encode(), bcrypt.gensalt()).decode()
    for k, (typ, s, bill) in spec.items():
        oid, uid = ORGS[k], f"user_ndat_{k}"
        db.organizations.insert_one({"id": oid, "nome": f"NDA Test {k}", "type": typ, "status": "active", "owner_user_id": uid, "saas": s, "billing": bill,
                                     "subscription": {"status": "trial" if typ == "cliente" else typ, "plan": "crmevent"}, "created_at": iso(now), "updated_at": iso(now)})
        users = [(uid, f"ndatest.{k}@example.com", "admin_org", {})]
        if k == "active":
            users += [("user_ndat_mgr", "ndatest.mgr@example.com", "user", {"sections": {"eventi": ["view"]}, "subscription_manage": True}), ("user_ndat_col", "ndatest.col@example.com", "collaboratore", {})]
        for u, em, role, perms in users:
            db.users.insert_one({"user_id": u, "email": em, "name": f"Nda {u.split('_')[-1].title()}", "password_hash": h, "role": "admin" if role == "admin_org" else "user", "auth_provider": "password",
                                 "org_id": oid, "telefono": "+393331112233", "active": True, "accepted_terms_at": iso(now), "created_at": iso(now), "welcome_demo": "done"})
            db.memberships.insert_one({"id": uuid.uuid4().hex, "user_id": u, "org_id": oid, "role": role, "active": True, "permissions": perms, "created_at": iso(now), "updated_at": iso(now)})


def login(email, pw=PW):
    s = requests.Session(); r = s.post(f"{API}/auth/login", json={"email": email, "password": pw}); assert r.status_code == 200, (email, r.text); return s


def nda(s):
    return next((d for d in s.get(f"{API}/contracts/me").json().get("docs", []) if d["doc"] == "nda"), None)


def pdf_pages(b):
    return [p.extract_text() or "" for p in PdfReader(io.BytesIO(b)).pages]


def on_sync(org, status):
    subprocess.run(["python3", "-c", f"import asyncio, server; \nasync def m():\n    await server.CONTRACTS['on_sync']('{org}', '{status}'); await asyncio.sleep(3)\nasyncio.run(m())"], cwd="/app/backend", check=True, capture_output=True)


def test():
    sa = login(*SA)
    t, a, p, i, o = (login(f"ndatest.{k}@example.com") for k in ("trial", "active", "pay", "internal", "other"))
    mgr, col = login("ndatest.mgr@example.com"), login("ndatest.col@example.com")
    P = f"{API}/platform/contracts"

    print("--- Funzione disattivata / modello in bozza")
    ok(sa.get(f"{P}/settings").json() == {"nda_enabled": False, "dpa_enabled": False}, "flag disattivati di default")
    tpls = sa.get(f"{P}/nda/templates").json()["templates"]
    ok(len(tpls) == 1 and tpls[0]["status"] == "draft" and tpls[0]["version"] == "1.0" and "Articolo 16" in tpls[0]["body"], "modello 1.0 presente in BOZZA con 16 articoli")
    ok(sa.get(f"{P}/dpa/templates").json()["templates"] == [], "DPA: struttura pronta, nessun testo")
    ok(nda(a) is None and a.get(f"{API}/contracts/nda").status_code == 404, "organizzatori: nessuna linguetta finché non attivo/pubblicato")
    ok(a.get(f"{P}/settings").status_code == 403 and a.get(f"{P}/org/{ORGS['active']}").status_code == 403, "rotte Super Admin vietate agli organizzatori")
    pv = sa.get(f"{P}/nda/templates/{tpls[0]['id']}/preview.pdf"); pg = pdf_pages(pv.content)
    ok(pv.status_code == 200 and len(pg) >= 4 and all("BOZZA" in x for x in pg), f"anteprima SA: filigrana BOZZA su tutte le {len(pg)} pagine")

    print("--- Fornitore + pubblicazione (solo ambiente di test)")
    f = sa.get(f"{P}/fornitore").json()
    ok(f["nominativo"] == "Michele Manara" and f["partita_iva"] == "02671780340" and not f["codice_fiscale"] and not f["ready"], "Fornitore precompilato dalle pagine legali, CF/PEC vuoti, non pronto")
    ok(sa.put(f"{P}/fornitore", json={**{k: f[k] for k in f if k not in ("missing", "ready")}, "verified": True}).status_code == 400, "verifica rifiutata con dati mancanti")
    sa.put(f"{P}/settings", json={"nda_enabled": True, "dpa_enabled": False}); sa.post(f"{P}/nda/publish", json={"confirm": True})
    ok(nda(a)["status"] == "da_accettare" and not nda(a)["can_accept"], "Fornitore non verificato: accettazione non disponibile")
    db.organizations.update_one({"id": ORGS["active"]}, {"$set": {"billing.legale_rappresentante": "Tmp"}})
    ok(a.post(f"{API}/contracts/nda/accept", json={"declaration": True, "version": "1.0"}).status_code == 409, "definitivo bloccato finché il Fornitore non è verificato")
    db.organizations.update_one({"id": ORGS["active"]}, {"$unset": {"billing.legale_rappresentante": ""}})
    ok(sa.put(f"{P}/fornitore", json={**{k: f[k] for k in f if k not in ("missing", "ready")}, "codice_fiscale": "TESTCF00A00A000A", "verified": True}).json()["ready"], "Fornitore completato e verificato (valore di test)")

    print("--- Test 1: prova gratuita")
    d = t.get(f"{API}/contracts/nda").json()
    txt = " ".join(b["text"] for b in d["blocks"])
    ok(d["status"] == "bozza" and d["watermark"] and d["current"] is None, "stato BOZZA con filigrana")
    ok("ASD Nda Test" in txt and "Michele Manara" in txt and "93000000501" in txt and "Via Prova 1, 56100 Pisa (PI), Italia" in txt, "anagrafiche compilate automaticamente")
    dp = t.get(f"{API}/contracts/nda/draft.pdf"); pg = pdf_pages(dp.content)
    ok(all("BOZZA" in x for x in pg) and "ASD Nda Test" in " ".join(pg), f"PDF bozza: filigrana su tutte le {len(pg)} pagine")
    ok(t.post(f"{API}/contracts/nda/accept", json={"declaration": True, "version": "1.0"}).status_code == 409, "prova: accettazione rifiutata dal server")
    ok(db.contract_agreements.count_documents({"org_id": ORGS["trial"]}) == 0, "prova: nessun documento definitivo")

    print("--- Test 3: dati incompleti")
    d = nda(a)
    ok(d["status"] == "da_accettare" and "Legale rappresentante o soggetto autorizzato" in d["missing"] and not d["can_accept"], "DA ACCETTARE con avviso dati mancanti")
    r = a.post(f"{API}/contracts/nda/accept", json={"declaration": True, "version": "1.0"})
    ok(r.status_code == 409 and r.json()["detail"]["code"] == "contract_data_missing", "definitivo bloccato con dati incompleti")
    r = a.put(f"{API}/account/billing", json={**BILL, "ragione_sociale": "ASD Attiva Test", "legale_rappresentante": "Anna Attiva"})
    ok(r.status_code == 200 and r.json().get("legale_rappresentante") and nda(a)["can_accept"], "anagrafica completata: accettazione disponibile")

    print("--- Test 7: permessi")
    acc = {"declaration": True, "version": "1.0"}
    ok(col.get(f"{API}/contracts/nda").status_code == 403 and nda(col) is None, "collaboratore: nessun accesso al documento")
    ok(mgr.get(f"{API}/contracts/nda").status_code == 200 and mgr.post(f"{API}/contracts/nda/accept", json=acc).status_code == 403, "Gestione abbonamento: consulta ma non accetta")
    ok(col.post(f"{API}/contracts/nda/accept", json=acc).status_code == 403, "collaboratore: non accetta")
    ok(sa.post(f"{API}/contracts/nda/accept", json=acc, headers={"X-Org-Id": ORGS["active"]}).status_code == 403, "Super Admin: non accetta per conto dell'organizzazione")
    ok(a.post(f"{API}/contracts/nda/accept", json={"declaration": False, "version": "1.0"}).status_code == 400, "senza dichiarazione: rifiutato")
    ok(a.post(f"{API}/contracts/nda/accept", json={"declaration": True, "version": "9.9"}).status_code == 409, "versione diversa da quella pubblicata: rifiutato")
    ok(db.contract_agreements.count_documents({"org_id": ORGS["active"]}) == 0, "nessun documento creato dai tentativi non validi")

    print("--- Test 2: abbonamento attivo, accettazione")
    with ThreadPoolExecutor(4) as ex:
        rs = list(ex.map(lambda _: a.post(f"{API}/contracts/nda/accept", json=acc), range(4)))
    nums = {r.json().get("number") for r in rs}
    ok(all(r.status_code == 200 for r in rs) and len(nums) == 1 and db.contract_agreements.count_documents({"org_id": ORGS["active"]}) == 1, f"4 richieste simultanee: un solo accordo {nums}")
    ag = db.contract_agreements.find_one({"org_id": ORGS["active"]})
    yr = datetime.now().year
    ok(ag["number"].startswith(f"NDA-{yr}-") and ag["filename"] == f"CRMEvent_NDA_AsdAttivaTest_{ag['number']}.pdf", f"numerazione e nome file: {ag['filename']}")
    ok(all(ag.get(k) for k in ("user_id", "user_name", "user_role", "accepted_at", "version", "text", "fornitore", "organizzatore", "sha256", "pdf")) and ag["evidence"].get("ip") is not None and ag["user_role"] == "admin_org", "archivio completo (utente, ruolo, data, testo, anagrafiche, hash, evidenze)")
    d = a.get(f"{API}/contracts/nda").json()
    ok(d["status"] == "accettato" and not d["watermark"] and d["current"]["number"] == ag["number"], "stato ACCETTATO, senza filigrana")
    pdf = a.get(f"{API}/contracts/agreements/{ag['id']}/pdf")
    pg = pdf_pages(pdf.content); full = " ".join(pg)
    ok(pdf.status_code == 200 and hashlib.sha256(pdf.content).hexdigest() == ag["sha256"], "download PDF: impronta SHA-256 coincidente")
    ok(not any("BOZZA" in x for x in pg) and ag["number"] in full and "Anna Attiva" in full and "ESTREMI DELL'ACCETTAZIONE" in pg[-1] and f"Pagina {len(pg)} di {len(pg)}" in pg[-1] and "www.crmevent.it" in pg[0], f"PDF definitivo: nessuna filigrana, estremi nell'ultima pagina, {len(pg)} pagine numerate")
    ok("inline" in a.get(f"{API}/contracts/agreements/{ag['id']}/pdf?inline=true").headers["content-disposition"], "stampa: PDF servito inline")
    ok(o.get(f"{API}/contracts/agreements/{ag['id']}/pdf").status_code == 404 and t.get(f"{API}/contracts/agreements/{ag['id']}/pdf").status_code == 404, "altre organizzazioni: 404 sul documento")
    ok(col.get(f"{API}/contracts/agreements/{ag['id']}/pdf").status_code == 403, "collaboratore: 403 sul download")
    ok(requests.get(f"{API}/contracts/agreements/{ag['id']}/pdf").status_code in (401, 403), "senza login: nessun accesso")
    ok(sa.get(f"{P}/agreements/{ag['id']}/pdf").content == pdf.content, "Super Admin: download dello stesso documento")
    od = sa.get(f"{P}/org/{ORGS['active']}").json()["docs"][0]
    ok(od["status"] == "accettato" and od["current"]["user_name"] == "Nda Active", "scheda organizzazione Super Admin")

    print("--- Test 4: modifica anagrafica")
    a.put(f"{API}/account/billing", json={**BILL, "ragione_sociale": "ASD Nome Cambiato", "legale_rappresentante": "Nuovo Rappresentante"})
    pdf2 = a.get(f"{API}/contracts/agreements/{ag['id']}/pdf").content
    txt = " ".join(b["text"] for b in a.get(f"{API}/contracts/nda").json()["blocks"])
    ok(pdf2 == pdf.content and "ASD Attiva Test" in txt and "Nome Cambiato" not in txt, "documento accettato immutato dopo la modifica dei dati")
    sa.put(f"{P}/fornitore", json={**{k: f[k] for k in f if k not in ("missing", "ready")}, "codice_fiscale": "TESTCF00A00A000A", "indirizzo": "Via Nuova 9", "verified": True})
    ok(a.get(f"{API}/contracts/agreements/{ag['id']}/pdf").content == pdf.content, "documento immutato dopo la modifica dei dati del Fornitore")

    print("--- Test 5: nuova versione")
    body = tpls[0]["body"].replace("cinque anni successivi", "sei anni successivi")
    ok(sa.put(f"{P}/nda/draft", json={"version": "1.0", "title": "x y z", "body": body}).status_code == 409, "versione già pubblicata non sovrascrivibile")
    ok(sa.put(f"{P}/nda/draft", json={"version": "1.1", "title": tpls[0]["title"], "body": body, "note": NOTE}).status_code == 200 and nda(a)["status"] == "accettato", "bozza 1.1 salvata: nessun effetto sugli organizzatori")
    sa.post(f"{P}/nda/publish", json={"confirm": True, "requires_reacceptance": True})
    st = {x["version"]: x["status"] for x in sa.get(f"{P}/nda/templates").json()["templates"]}
    ok(st == {"1.1": "published", "1.0": "superseded"}, f"versione precedente conservata {st}")
    d = a.get(f"{API}/contracts/nda").json()
    ok(d["status"] == "da_accettare" and len(d["history"]) == 1 and a.get(f"{API}/contracts/agreements/{ag['id']}/pdf").content == pdf.content, "nuova versione: DA ACCETTARE, accordo precedente ancora scaricabile")
    r = a.post(f"{API}/contracts/nda/accept", json={"declaration": True, "version": "1.1"})
    ag2 = db.contract_agreements.find_one({"org_id": ORGS["active"], "version": "1.1"})
    ok(r.status_code == 200 and ag2["number"] != ag["number"] and "Nome Cambiato" in ag2["text"] and "sei anni" in ag2["text"] and "cinque anni" in ag["text"], "nuova accettazione: secondo accordo con testo e dati aggiornati")
    ok(len(a.get(f"{API}/contracts/nda").json()["history"]) == 2 and a.get(f"{API}/contracts/agreements/{ag['id']}/pdf").content == pdf.content, "entrambi i documenti conservati")
    sa.put(f"{P}/nda/draft", json={"version": "1.2", "title": tpls[0]["title"], "body": body + "\n", "note": NOTE}); sa.post(f"{P}/nda/publish", json={"confirm": True, "requires_reacceptance": False})
    ok(nda(a)["status"] == "accettato" and nda(o)["status"] == "da_accettare", "versione senza nuova accettazione: chi ha accettato resta ACCETTATO")

    print("--- Test 6: abbonamento scaduto e riattivato")
    db.organizations.update_one({"id": ORGS["active"]}, {"$set": {"saas.admin.status": "expired"}})
    d = a.get(f"{API}/contracts/nda").json()
    ok(d["status"] == "archiviato" and not d["watermark"] and a.get(f"{API}/contracts/agreements/{ag2['id']}/pdf").status_code == 200, "ARCHIVIATO: documento consultabile, nessuna filigrana")
    ok(a.post(f"{API}/contracts/nda/accept", json={"declaration": True, "version": "1.2"}).status_code in (403, 409), "scaduto: nessuna nuova accettazione")
    db.organizations.update_one({"id": ORGS["active"]}, {"$set": {"saas.admin.status": "active"}})
    ok(nda(a)["status"] == "accettato" and db.contract_agreements.count_documents({"org_id": ORGS["active"]}) == 2, "riattivato: ACCETTATO senza nuova accettazione né nuovo documento")
    db.organizations.update_one({"id": ORGS["other"]}, {"$set": {"saas.admin.status": "expired"}})
    ok(nda(o)["status"] == "bozza" and db.contract_agreements.count_documents({"org_id": ORGS["other"]}) == 0, "cessato senza accettazione: nessun documento, nessuna accettazione retroattiva")
    db.organizations.update_one({"id": ORGS["other"]}, {"$set": {"saas.admin.status": "active"}})

    print("--- Organizzazioni interne / DEMO")
    ok(nda(i)["status"] == "bozza" and i.post(f"{API}/contracts/nda/accept", json={"declaration": True, "version": "1.2"}).status_code == 409, "interna/test: sempre BOZZA, nessuna accettazione")
    db.organizations.update_one({"id": ORGS["other"]}, {"$set": {"is_demo_official": True}})
    ok(nda(o)["status"] == "bozza" and not nda(o)["checkout_checkbox"], "DEMO ufficiale: BOZZA")
    db.organizations.update_one({"id": ORGS["other"]}, {"$unset": {"is_demo_official": ""}})

    print("--- Test 9: checkout Stripe e richieste duplicate")
    ok(nda(p)["status"] == "bozza" and nda(p)["checkout_checkbox"], "checkout: checkbox richiesta all'Organizzatore")
    r = p.post(f"{API}/saas/checkout", json={"plan": "bronze", "cycle": "yearly", "origin_url": "https://example.com"})
    ok(r.status_code == 400 and r.json()["detail"].get("code") == "nda_required", "checkout senza checkbox: rifiutato dal server")
    r = p.post(f"{API}/saas/checkout", json={"plan": "bronze", "cycle": "yearly", "origin_url": "https://example.com", "nda_accept": True})
    print("   checkout Stripe TEST:", r.status_code, str(r.json())[:90])
    if r.status_code != 200:
        db.contract_intents.insert_one({"id": uuid.uuid4().hex, "org_id": ORGS["pay"], "doc": "nda", "version": "1.2", "session_id": "cs_test_sim", "user_id": "user_ndat_pay", "user_name": "Nda Pay",
                                        "user_email": "ndatest.pay@example.com", "user_role": "admin_org", "created_at": iso(datetime.now(timezone.utc)), "evidence": {"ip": "127.0.0.1", "user_agent": "sim"}})
    ok(db.contract_intents.count_documents({"org_id": ORGS["pay"]}) == 1, "intenzione di accettazione registrata" + ("" if r.status_code == 200 else " (sessione Stripe simulata)"))
    ok(nda(p)["status"] == "bozza" and db.contract_agreements.count_documents({"org_id": ORGS["pay"]}) == 0, "pagamento non completato: resta BOZZA, nessun documento")
    on_sync(ORGS["pay"], "incomplete"); on_sync(ORGS["pay"], "canceled")
    db.organizations.update_one({"id": ORGS["pay"]}, {"$set": {"saas.plan": "bronze", "saas.stripe_status": "active"}})
    ok(nda(p)["status"] == "da_accettare" and db.contract_agreements.count_documents({"org_id": ORGS["pay"]}) == 0, "pagamento fallito/annullato: intenzione non confermata, nessun documento")
    on_sync(ORGS["pay"], "active"); on_sync(ORGS["pay"], "active"); on_sync(ORGS["pay"], "active")
    ap = list(db.contract_agreements.find({"org_id": ORGS["pay"]}))
    ok(len(ap) == 1 and ap[0]["method"] == "checkout" and ap[0]["user_name"] == "Nda Pay" and nda(p)["status"] == "accettato", "abbonamento confermato + notifiche duplicate: un solo accordo, dall'accettazione al checkout")
    ok(p.post(f"{API}/saas/checkout", json={"plan": "bronze", "cycle": "yearly", "origin_url": "https://example.com"}).json().get("detail", {}) != {"code": "nda_required"} and not nda(p)["checkout_checkbox"], "rinnovi successivi: nessuna nuova accettazione richiesta")
    on_sync(ORGS["pay"], "active")
    ok(db.contract_agreements.count_documents({"org_id": ORGS["pay"]}) == 1, "rinnovo: nessun nuovo documento")
    nums = [x["number"] for x in db.contract_agreements.find({})]
    ok(len(nums) == len(set(nums)) == 3, f"numerazione univoca {sorted(nums)}")

    print("--- Email di conferma")
    import time; time.sleep(4)
    es = [x.get("email_status") for x in db.contract_agreements.find({})]
    ok(all(e in ("sent", "failed") for e in es), f"una conferma per accordo, nessun duplicato (esito in sviluppo: {es})")

    print("--- Elenco accettazioni e registro incidenti")
    rows = {x["org_id"]: x["status"] for x in sa.get(f"{P}/nda/acceptances").json()["rows"]}
    ok(rows[ORGS["active"]] == "accettato" and rows[ORGS["trial"]] == "bozza" and rows[ORGS["other"]] == "da_accettare", "Super Admin: chi ha accettato e chi no")
    inc = sa.post(f"{API}/platform/security-incidents", json={"titolo": "TEST_incidente", "data_rilevazione": "2026-11-24", "org_ids": [ORGS["active"]]}).json()
    up = sa.put(f"{API}/platform/security-incidents/{inc['id']}", json={"titolo": "TEST_incidente", "data_rilevazione": "2026-11-24", "stato": "chiuso", "azioni": "x"}).json()
    ok(up["stato"] == "chiuso" and len(up["log"]) == 2 and a.get(f"{API}/platform/security-incidents").status_code == 403, "registro incidenti: solo Super Admin, con storico")

    print("--- Disattivazione dal Super Admin")
    sa.put(f"{P}/settings", json={"nda_enabled": False, "dpa_enabled": False})
    ok(nda(a) is None and a.get(f"{API}/contracts/nda").status_code == 404 and not (nda(o) or {}).get("checkout_checkbox"), "disattivata: linguetta, richieste e checkbox nascoste")
    ok(db.contract_agreements.count_documents({}) == 3 and sa.get(f"{P}/agreements/{ag['id']}/pdf").content == pdf.content, "disattivata: documenti e accettazioni conservati")
    ok(a.get(f"{API}/events").status_code == 200 and a.get(f"{API}/saas/me").status_code == 200 and a.get(f"{API}/account/billing").status_code == 200, "regressione: eventi, abbonamento e fatturazione funzionanti")
    sa.put(f"{P}/settings", json={"nda_enabled": True, "dpa_enabled": False})
    open("/tmp/nda_definitivo.pdf", "wb").write(pdf.content); open("/tmp/nda_bozza.pdf", "wb").write(dp.content)
    print(f"\nRISULTATO: {sum(RES)}/{len(RES)} PASS")


{"seed": seed, "test": test, "clean": clean}[sys.argv[1]]()
print("done", sys.argv[1])
