"""Event Web / Event Race separati + Sponsor & Partner condivisi: stati dei moduli, accessi, pagine pubbliche, associazioni, isolamento, reset."""
import time, requests
from pymongo import MongoClient
from dotenv import dotenv_values
env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + '/api'
ORG, ORG2 = 'org_hosptest', 'org_hosptest2'; R = []; U = str(int(time.time()))[-6:]
def ck(name, cond, extra=''):
    R.append(bool(cond)); print(('PASS' if cond else 'FAIL'), name, extra if not cond else '')
def login(email, pw='HospTest2026!'):
    s = requests.Session(); r = s.post(API + '/auth/login', json={'email': email, 'password': pw}); assert r.status_code == 200, r.text; return s
def cleanup():
    for x in db.race_events.find({'org_id': ORG2, 'slug': {'$regex': '^web-test'}}):
        db.events.delete_one({'id': x['event_id'], 'origine': 'race'}); db.race_events.delete_one({'id': x['id']})
    db.sponsor_links.delete_many({'org_id': ORG2}); db.companies.delete_many({'org_id': {'$in': [ORG, ORG2]}, 'nome': {'$regex': '^WT '}})
    db.race_slug_history.delete_many({'org_id': ORG2}); db.organizations.update_one({'id': ORG2}, {'$unset': {'sito': '', 'sponsor_categorie': ''}})
def main():
    sa = login('manara.michele.pro@gmail.com', 'CrmEvent2026!'); adm = login('hosptest.admin@example.com'); a2 = login('hosptest.admin2@example.com'); usr = login('hosptest.gb@example.com')
    keep_sito = (db.organizations.find_one({'id': ORG2}) or {}).get('sito'); keep_svc = list(db.org_services.find({'org_id': ORG2, 'service': {'$in': ['web', 'race']}}, {'_id': 0}))
    race_org = db.org_services.find_one({'org_id': ORG, 'service': 'race'}, {'_id': 0}); sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True})
    cleanup()
    SV = lambda s, stato, **k: sa.put(f'{API}/platform/services/{ORG2}/{s}', json={'stato': stato, **k})
    st = lambda: a2.get(f'{API}/race/status').json(); P = lambda path, **p: requests.get(f'{API}/public/site/{path}', params=p)
    code = lambda s, path: s.get(API + path).status_code
    # ---- stati dei moduli, indipendenti
    SV('race', 'attivo'); SV('web', 'nascosto'); s = st()
    ck('Web nascosto + Race attivo: stato e accessi', s['active'] and s['can_manage'] and s['web'] == {'active': False, 'visible': False, 'can_manage': False} and code(a2, '/web/dashboard') == 403 and code(a2, '/web/events') == 403 and code(a2, '/race/events') == 200 and code(a2, '/sponsor-hub/meta') == 200, str(s))
    SV('web', 'visibile'); s = st()
    ck('Web visibile ma non attivo: voce visibile, nessun accesso', s['web'] == {'active': False, 'visible': True, 'can_manage': False} and code(a2, '/web/dashboard') == 403)
    SV('web', 'attivo'); SV('race', 'visibile'); s = st()
    ck('Web attivo + Race visibile non attivo: indipendenti', s['web']['can_manage'] and s['visible'] and not s['active'] and not s['can_manage'] and code(a2, '/web/dashboard') == 200 and code(a2, '/race/events') == 403 and code(a2, '/sponsor-hub/meta') == 200, str(s))
    SV('race', 'nascosto'); SV('web', 'nascosto'); s = st()
    ck('entrambi nascosti: nessun accesso nemmeno agli sponsor condivisi', not s['visible'] and not s['web']['visible'] and all(code(a2, p) == 403 for p in ('/web/dashboard', '/race/events', '/sponsor-hub/meta', '/sponsor-hub/companies', '/race/identity')))
    ck('stati modificabili solo dal Super Admin', a2.put(f'{API}/platform/services/{ORG2}/web', json={'stato': 'attivo'}).status_code == 403 and requests.put(f'{API}/platform/services/{ORG2}/web', json={'stato': 'attivo'}).status_code == 401 and not st()['web']['active'])
    ck('stato o modulo non valido rifiutato', SV('web', 'boh').status_code == 422 and SV('altro', 'attivo').status_code == 404)
    # ---- migrazione: senza scelta esplicita, Event Web attivo solo per chi ha già un sito pubblicato
    SV('race', 'attivo'); db.org_services.delete_one({'org_id': ORG2, 'service': 'web'})
    ck('migrazione: Race senza sito pubblicato → Event Web nascosto', st()['web'] == {'active': False, 'visible': False, 'can_manage': False})
    db.organizations.update_one({'id': ORG2}, {'$set': {'sito.home_attiva': True}}); row = next(o for o in sa.get(f'{API}/platform/web/monitor').json()['organizzazioni'] if o['org_id'] == ORG2)
    ck('migrazione: sito già pubblicato → Event Web visibile e attivo', st()['web']['can_manage'] and row['stato'] == 'attivo' and row['migrato'] is True)
    db.organizations.update_one({'id': ORG2}, {'$unset': {'sito': ''}}); SV('web', 'nascosto')
    # ---- solo Event Race: pagine essenziali
    W = 'webtest' + U; r = a2.put(f'{API}/race/identity', json={'slug': W, 'home_attiva': True, 'dati': {'descrizione': 'Testo istituzionale', 'email': 'info@example.com'}})
    ck('solo Race: indirizzo e dati essenziali, homepage istituzionale non attivabile', r.status_code == 200 and r.json()['slug'] == W and r.json()['home_attiva'] is False and r.json()['descrizione'] == '', r.text[:200])
    x1 = a2.post(API + '/race/events', json={'nome': 'Web Test Uno'}).json(); x2 = a2.post(API + '/race/events', json={'nome': 'Web Test Due'}).json(); E1, E2 = x1['event_id'], x2['event_id']
    for x in (x1, x2):
        a2.put(f'{API}/race/events/{x["id"]}', json={'evento': {'data_inizio': '2027-06-06', 'citta': 'Pisa'}})
    ck('solo Race: editor del sito non accessibile', code(a2, f'/race/events/{x1["id"]}/site') == 403 and a2.post(f'{API}/race/events/{x1["id"]}/site/stato', json={'azione': 'pubblica'}).status_code == 403)
    ck('evento non pubblicato: nessuna pagina pubblica', P(f'{W}/{x1["slug"]}').status_code == 404)
    a2.post(f'{API}/race/events/{x1["id"]}/stato', json={'stato': 'pubblicato'})
    CO = lambda s, nome, **k: s.post(f'{API}/sponsor-hub/companies', json={'nome': nome, **k}).json()
    LK = lambda cid, ev=None, **k: a2.post(f'{API}/sponsor-hub/links', json={'company_id': cid, 'event_id': ev, **k})
    A = CO(a2, 'WT Azienda A', nome_commerciale='Azienda A', sito_web='https://a.example.com', email='riservata@example.com', partita_iva='IT99999999999', note='Trattativa 5000 euro')
    B, C, D = CO(a2, 'WT Azienda B'), CO(a2, 'WT Azienda C'), CO(a2, 'WT Azienda D')
    ck('azienda unica: stesso nome non crea un duplicato', CO(a2, 'wt azienda a')['id'] == A['id'] and db.companies.count_documents({'org_id': ORG2, 'nome': {'$regex': '^WT Azienda A$', '$options': 'i'}}) == 1)
    la = LK(A['id'], E1, categoria='main-sponsor', pubblicato=True, canali=['iscrizioni', 'sezione', 'home_evento', 'hero', 'inventato']); lA = la.json()
    lc = LK(C['id'], E1, categoria='silver-sponsor', pubblicato=True, canali=['email_conferma']).json(); ld = LK(D['id'], E1, categoria='technical-partner', canali=['iscrizioni']).json()
    ck('associazione creata: canali validi, non pubblicata se non richiesto', la.status_code == 200 and lA['canali'] == ['hero', 'home_evento', 'iscrizioni', 'sezione'] and lA['azienda']['nome'] == 'WT Azienda A' and ld['pubblicato'] is False, la.text[:200])
    ck('stessa azienda due volte nello stesso evento: rifiutata', LK(A['id'], E1).status_code == 409)
    ck('categoria non valida rifiutata', LK(B['id'], E1, categoria='inesistente').status_code == 422)
    l2 = LK(A['id'], E2, categoria='silver-sponsor', pubblicato=True, canali=['iscrizioni']).json()
    ck('stessa azienda in due eventi con categorie diverse', l2['categoria'] == 'silver-sponsor' and lA['categoria'] == 'main-sponsor' and l2['company_id'] == lA['company_id'])
    h = P(W); e = P(f'{W}/{x1["slug"]}'); d = e.json() if e.status_code == 200 else {}
    ck('solo Race: /{org} elenco essenziale degli eventi con iscrizioni', h.status_code == 200 and h.json()['essenziale'] and not h.json()['home_attiva'] and [c['slug'] for c in h.json()['eventi']] == [x1['slug']] and h.json()['sponsor'] == [], h.text[:200])
    ck('solo Race: pagina essenziale dell\'evento', d.get('essenziale') is True and d['race_attivo'] and {z['tipo'] for z in d['sezioni']} <= {'info', 'percorsi', 'iscrizioni', 'sponsor', 'contatti'} and d['iscrizioni_stato'] == 'aperte', e.text[:200])
    ck('pagina essenziale: solo sponsor pubblicati e autorizzati per quel canale', [p['nome'] for p in d.get('sponsor', [])] == ['Azienda A'] and d['sponsor'][0]['categoria'] == 'Main Sponsor' and d['sponsor'][0]['url'] == 'https://a.example.com', str(d.get('sponsor')))
    pr = requests.get(f'{API}/public/race/{x1["slug"]}').json()
    ck('pagina iscrizioni: sponsor autorizzati dell\'evento, non quelli di altri eventi', [p['nome'] for p in pr['sito']['sponsor']] == ['Azienda A'] and pr['canonical_path'] == f'/{W}/{x1["slug"]}', str(pr.get('sito')))
    ck('dati commerciali mai pubblici', not any(k in (e.text + h.text + str(pr)) for k in ('riservata@example.com', 'IT99999999999', 'Trattativa', 'org_id', 'company_id')))
    # ---- Event Web attivo
    SV('web', 'attivo'); rows = a2.get(f'{API}/web/events').json(); r1 = next(x for x in rows if x['id'] == x1['id'])
    ck('eventi di Event Race disponibili in Event Web senza duplicati', len([x for x in rows if x['id'] in (x1['id'], x2['id'])]) == 2 and r1['sito_stato'] == 'da_configurare' and r1['sponsor'] == 3 and r1['event_id'] == E1 and db.events.count_documents({'org_id': ORG2, 'nome': 'Web Test Uno'}) == 1, str(r1))
    a2.put(f'{API}/race/identity', json={'home_attiva': True, 'dati': {'descrizione': 'Testo istituzionale'}})
    v = a2.get(f'{API}/race/events/{x1["id"]}/site').json(); S1 = 'webuno' + U
    a2.put(f'{API}/race/events/{x1["id"]}/site', json={'slug': S1, 'contenuto': v['contenuto']}); pb = a2.post(f'{API}/race/events/{x1["id"]}/site/stato', json={'azione': 'pubblica'})
    d = P(f'{W}/{S1}').json()
    ck('sito evento pubblicato da Event Web', pb.status_code == 200 and d['essenziale'] is False and d['stato'] == 'pubblicato' and len(d['sezioni']) > 5)
    ck('sito: sponsor per canale web (non quelli solo email), posizione privilegiata', [p['nome'] for p in d['sponsor']] == ['Azienda A'] and d['sponsor'][0]['hero'] is True, str(d['sponsor']))
    a2.put(f'{API}/sponsor-hub/links/{ld["id"]}', json={'pubblicato': True, 'canali': ['sezione', 'iscrizioni']})
    ck('modifica condivisa: lo sponsor pubblicato compare su sito e iscrizioni', [p['nome'] for p in P(f'{W}/{S1}').json()['sponsor']] == ['Azienda A', 'WT Azienda D'] and len(requests.get(f'{API}/public/race/{x1["slug"]}').json()['sito']['sponsor']) == 2)
    li = LK(B['id'], None, categoria='partner-istituzionale', pubblicato=True).json(); h = P(W).json()
    ck('sponsor istituzionale: sulla homepage dell\'organizzatore, non aggiunto agli eventi', li['scope'] == 'org' and h['home_attiva'] and [p['nome'] for p in h['sponsor']] == ['WT Azienda B'] and 'WT Azienda B' not in str(P(f'{W}/{S1}').json()['sponsor']))
    g = a2.get(f'{API}/sponsor-hub/links', params={'event_id': E1}).json()
    ck('elenco evento: associazioni + istituzionali proposti (non automatici)', len(g['links']) == 3 and [s_['azienda']['nome'] for s_ in g['istituzionali']] == ['WT Azienda B'] and g['links'][0]['azienda']['email'] == 'riservata@example.com')
    ck('evidenza in homepage', a2.put(f'{API}/web/events/{x1["id"]}/evidenza', json={'sospeso': True}).status_code == 200 and P(W).json()['eventi'][0]['evidenza'] is True)
    # ---- periodo, categorie
    a2.put(f'{API}/sponsor-hub/links/{ld["id"]}', json={'al': '2020-01-01'}); ck('periodo scaduto: non più visibile', 'WT Azienda D' not in str(P(f'{W}/{S1}').json()['sponsor']))
    a2.put(f'{API}/sponsor-hub/links/{ld["id"]}', json={'al': ''})
    cats = a2.get(f'{API}/sponsor-hub/meta').json()['categorie']
    ck('categorie iniziali', len(cats) == 15 and cats[0]['nome'] == 'Title Sponsor' and {'Media Partner', 'Charity Partner', 'Coorganizzatore'} <= {c['nome'] for c in cats})
    ck('categoria in uso non eliminabile', a2.put(f'{API}/sponsor-hub/categories', json={'categorie': [c for c in cats if c['id'] != 'main-sponsor']}).status_code == 409)
    new = a2.put(f'{API}/sponsor-hub/categories', json={'categorie': [{'nome': 'Sponsor del cuore', 'dimensione': 3}] + [{**c, 'attiva': c['id'] != 'technical-partner'} for c in cats]}).json()['categorie']
    ck('categoria personalizzata in testa alla gerarchia; categoria disattivata nasconde i suoi sponsor', new[0]['nome'] == 'Sponsor del cuore' and new[0]['id'] and 'WT Azienda D' not in str(P(f'{W}/{S1}').json()['sponsor']))
    # ---- isolamento tra organizzazioni e permessi
    X = CO(adm, 'WT Altra Org')
    ck('isolamento: un\'altra organizzazione non vede né modifica aziende e associazioni', all(not c['nome'].startswith('WT Azienda') for c in adm.get(f'{API}/sponsor-hub/companies').json())
       and adm.put(f'{API}/sponsor-hub/links/{lA["id"]}', json={'pubblicato': False}).status_code == 404 and adm.delete(f'{API}/sponsor-hub/links/{lA["id"]}').status_code == 404
       and adm.post(f'{API}/sponsor-hub/links', json={'company_id': A['id']}).status_code == 404 and adm.get(f'{API}/sponsor-hub/links', params={'event_id': E1}).status_code == 404
       and adm.put(f'{API}/sponsor-hub/companies/{A["id"]}', json={'nome': 'Rubata'}).status_code == 404 and LK(X['id'], E1).status_code == 404 and code(adm, f'/web/events/{x1["id"]}') == 404)
    ck('utente non amministratore: accesso negato', all(code(usr, p) == 403 for p in ('/sponsor-hub/meta', '/sponsor-hub/companies', '/web/dashboard', '/web/events')))
    ck('senza accesso: 401', all(requests.get(API + p).status_code == 401 for p in ('/sponsor-hub/meta', '/web/dashboard', '/platform/web/monitor')) and code(a2, '/platform/web/monitor') == 403)
    # ---- rimozione associazione, nuova edizione
    ck('rimuovere l\'associazione non elimina l\'azienda né gli altri eventi', a2.delete(f'{API}/sponsor-hub/links/{lc["id"]}').status_code == 200 and db.companies.find_one({'id': C['id']}) is not None and db.sponsor_links.find_one({'id': l2['id']}) is not None)
    n_co = db.companies.count_documents({'org_id': ORG2}); dup = a2.post(f'{API}/race/events/{x1["id"]}/duplicate', params={'sponsor': 'true'}).json()
    gl = a2.get(f'{API}/sponsor-hub/links', params={'event_id': dup['event_id']}).json()['links']
    ck('nuova edizione: associazioni copiate, non pubblicate, da verificare; aziende non duplicate', len(gl) == 2 and not any(k['pubblicato'] for k in gl) and all(k['verificato'] is False for k in gl) and db.companies.count_documents({'org_id': ORG2}) == n_co, str(gl)[:200])
    # ---- disattivazione dei moduli: nessun dato perso
    SV('web', 'visibile'); d = P(f'{W}/{S1}').json()
    ck('Event Web disattivato: pagina essenziale, contenuti conservati', d['essenziale'] is True and db.race_events.find_one({'id': x1['id']})['sito']['stato'] == 'pubblicato' and not P(W).json()['home_attiva'])
    SV('web', 'attivo'); ck('Event Web riattivato: sito di nuovo completo', P(f'{W}/{S1}').json()['essenziale'] is False and P(W).json()['home_attiva'])
    SV('race', 'nascosto'); d = P(f'{W}/{S1}')
    ck('solo Event Web: sito online, iscrizioni chiuse, dati Race conservati', d.status_code == 200 and d.json()['race_attivo'] is False and d.json()['iscrizioni_stato'] == 'chiuse' and db.race_events.count_documents({'org_id': ORG2, 'slug': {'$regex': '^web-test'}}) == 3 and code(a2, '/web/events') == 200 and code(a2, '/race/events') == 403, d.text[:300] + str([x['slug'] for x in db.race_events.find({'org_id': ORG2})]))
    SV('race', 'attivo')
    # ---- reset separati
    RW = lambda **b: sa.post(f'{API}/platform/web/orgs/{ORG2}/reset', json=b)
    ri = sa.get(f'{API}/platform/race/orgs/{ORG2}/reset-info').json()
    ck('reset Event Race con Event Web attivo: indirizzo e identità restano a Event Web', ri['web_attivo'] and ri['indirizzo'] is None and ri['identita'] is False and any('Event Web' in t for t in ri['dipendenze']))
    wi = sa.get(f'{API}/platform/web/orgs/{ORG2}/reset-info').json()
    ck('riepilogo reset Event Web', wi['race_in_uso'] and wi['indirizzo'] is None and wi['siti'] >= 1 and wi['sponsor_istituzionali'] == 1 and len(wi['conservati']) >= 4, str(wi)[:200])
    ck('reset Event Web: solo Super Admin, doppia conferma', a2.post(f'{API}/platform/web/orgs/{ORG2}/reset', json={'nome': 'Hosp Test 2', 'confermo': True}).status_code == 403 and RW(nome='Hosp Test 2', confermo=False).status_code == 422 and RW(nome='sbagliato', confermo=True).status_code == 422)
    rs = RW(nome=' hosp test 2 ', confermo=True); o = db.organizations.find_one({'id': ORG2})
    ck('reset Event Web: siti e sponsor istituzionali azzerati', rs.status_code == 200 and db.race_events.count_documents({'org_id': ORG2, 'sito': {'$exists': True}}) == 0 and db.sponsor_links.count_documents({'org_id': ORG2, 'scope': 'org'}) == 0 and not o['sito'].get('home_attiva') and 'descrizione' not in o['sito'], rs.text[:200])
    ck('reset Event Web: Race, indirizzo, aziende e sponsor degli eventi conservati', o['sito']['slug'] == W and db.race_events.count_documents({'org_id': ORG2, 'slug': {'$regex': '^web-test'}}) == 3 and db.sponsor_links.find_one({'id': lA['id']}) is not None and db.companies.count_documents({'org_id': ORG2}) == n_co and st()['active'] and st()['web']['active'] and P(f'{W}/{S1}').json().get('essenziale') is True)
    # ---- ripristino
    for e in (dup,):
        db.events.delete_one({'id': e['event_id']}); db.race_events.delete_one({'id': e['id']})
    cleanup(); db.companies.delete_many({'id': X['id']}); db.org_services.delete_many({'org_id': ORG2, 'service': {'$in': ['web', 'race']}})
    if keep_svc: db.org_services.insert_many(keep_svc)
    if keep_sito: db.organizations.update_one({'id': ORG2}, {'$set': {'sito': keep_sito}})
    if not (race_org or {}).get('active'): sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': False})
    print(f'RISULTATO: {sum(R)}/{len(R)} PASS')
if __name__ == '__main__':
    main()
