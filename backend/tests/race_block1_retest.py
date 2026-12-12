"""Retest Block 1 nuove feature: duplicate event, duplicate prevention,
discover_trial, email_skipped storico, tenant isolation (hosptest vs demo),
volontaria 403. Pulisce solo i dati creati.
"""
import sys, requests
from concurrent.futures import ThreadPoolExecutor
from pymongo import MongoClient
from dotenv import dotenv_values

env = dotenv_values('/app/backend/.env')
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + '/api'
ORG = 'org_hosptest'
R = []

def ck(name, cond, extra=''):
    R.append(bool(cond))
    print(('PASS' if cond else 'FAIL'), name, '' if cond else (extra or ''))

def login(email, pw):
    s = requests.Session()
    r = s.post(API + '/auth/login', json={'email': email, 'password': pw})
    assert r.status_code == 200, f'login {email}: {r.status_code} {r.text}'
    return s

def P(n, c, dn='1990-05-05', em=''):
    return {'nome': n, 'cognome': c, 'data_nascita': dn, 'email': em, 'cellulare': ''}

def order(slug, items, buyer=None, cons=None, **kw):
    return requests.post(f'{API}/public/race/{slug}/orders', json={
        'buyer': buyer or {'nome': 'Anna', 'cognome': 'Prova', 'email': 'anna.prova@example.com'},
        'items': items, 'consents': cons or {'privacy': True, 'regolamento': True, 'minori': True}, **kw})

def clean_created(ids_events):
    for rid in ids_events:
        ev = db.race_events.find_one({'id': rid})
        if not ev:
            continue
        db.race_registrations.delete_many({'race_id': rid})
        db.race_orders.delete_many({'race_id': rid})
        db.race_counters.delete_many({'_id': {'$regex': '^' + rid}})
        db.race_locks.delete_many({'race_id': rid})
        db.race_events.delete_one({'id': rid})
        db.events.delete_one({'org_id': ev['org_id'], 'id': ev['event_id'], 'origine': 'race'})

def test():
    created = []
    sa = login('manara.michele.pro@gmail.com', 'CrmEvent2026!')
    adm = login('hosptest.admin@example.com', 'HospTest2026!')
    col = login('hosptest.gb@example.com', 'HospTest2026!')
    vol = login('hosptest.verdi@example.com', 'HospTest2026!')

    # Assicurati Race attivo + non race_only su Hosp Test
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True, 'race_only': False})

    # ---------- Volontaria 403 ----------
    ck('volontaria 403 su /race/events', vol.get(API + '/race/events').status_code == 403)
    ck('volontaria 403 su /race/registrations', vol.get(API + '/race/registrations', params={'race_id': 'x'}).status_code == 403)
    ck('collaboratore 403 su /race/events', col.get(API + '/race/events').status_code == 403)

    # ---------- Crea evento TEST per duplicate & duplicate prevention ----------
    r = adm.post(API + '/race/events', json={'nome': 'TEST_Duplicate_Retest'})
    assert r.status_code == 200, r.text
    ev = r.json(); rid, slug = ev['id'], ev['slug']
    created.append(rid)
    pid = ev['percorsi'][0]['id']
    r = adm.put(f'{API}/race/events/{rid}', json={
        'evento': {'data_inizio': '2027-07-07', 'citta': 'Roma'},
        'iscrizioni': {'max_totale': 10, 'multipla': True, 'max_per_ordine': 5, 'gruppi': True, 'hold_minuti': 15},
        'percorsi': [{'id': pid, 'nome': '5km', 'distanza_km': 5, 'max': 10}],
        'quote': [
            {'nome': 'Gratuita', 'percorso_id': pid, 'fasce': [{'prezzo': 0}]},
            {'nome': 'Adulto', 'percorso_id': pid, 'fasce': [{'prezzo': 10}]},
        ]})
    ck('config evento duplicate', r.status_code == 200)
    Q = {q['nome']: q['id'] for q in r.json()['quote']}
    adm.post(f'{API}/race/events/{rid}/stato', json={'stato': 'pubblicato'})

    # ---------- DUPLICATE ----------
    rd = adm.post(f'{API}/race/events/{rid}/duplicate')
    ck('duplicate 200', rd.status_code == 200, rd.text[:200])
    if rd.status_code == 200:
        dup = rd.json()
        created.append(dup['id'])
        ck('duplicate: nuovo id', dup['id'] != rid)
        ck('duplicate: slug diverso', dup['slug'] != slug)
        ck('duplicate: stato bozza', dup['stato'] == 'bozza')
        ck('duplicate: nome (copia)', '(copia)' in dup['evento']['nome'], dup['evento']['nome'])
        ck('duplicate: percorsi preservati', len(dup['percorsi']) == 1)
        ck('duplicate: quote preservate', len(dup['quote']) == 2)
        ck('duplicate: zero iscritti', dup['conteggi']['confermate'] == 0 and dup['conteggi']['in_attesa'] == 0)
        # originale intatto
        orig = adm.get(f'{API}/race/events/{rid}').json()
        ck('originale invariato dopo duplicate', orig['slug'] == slug and orig['stato'] == 'pubblicato')

    ck('duplicate su org altrui 404',
       adm.post(f'{API}/race/events/__nonesiste__/duplicate').status_code == 404)

    # ---------- DUPLICATE PREVENTION ----------
    # 1) stesso ordine, stessa persona due volte -> 422
    r = order(slug, [{'quota_id': Q['Gratuita'], 'partecipanti': [P('Mario', 'Rossi', dn='1990-01-01'), P('Mario', 'Rossi', dn='1990-01-01')]}])
    ck('stessa persona due volte in un ordine -> 422', r.status_code == 422)

    # 2) seconda iscrizione stessa persona stesso evento -> 409
    r1 = order(slug, [{'quota_id': Q['Gratuita'], 'partecipanti': [P('Luigi', 'Verdi', dn='1990-02-02')]}])
    ck('prima iscrizione Luigi Verdi 200', r1.status_code == 200)
    r2 = order(slug, [{'quota_id': Q['Gratuita'], 'partecipanti': [P('Luigi', 'Verdi', dn='1990-02-02')]}],
               buyer={'nome': 'X', 'cognome': 'Y', 'email': 'xy@example.com'})
    ck('duplicato stesso evento -> 409', r2.status_code == 409, r2.text[:200])

    # 3) ripresa ordine pending identico -> stesso token (ripreso:True)
    buyer = {'nome': 'Carlo', 'cognome': 'Blu', 'email': 'carlo.blu@example.com'}
    r3a = order(slug, [{'quota_id': Q['Adulto'], 'partecipanti': [P('Paolo', 'Neri', dn='1980-01-01')]}], buyer=buyer)
    ck('ordine pending creato', r3a.status_code == 200 and r3a.json()['stato'] == 'in_attesa', r3a.text[:200])
    t1 = r3a.json()['token']
    r3b = order(slug, [{'quota_id': Q['Adulto'], 'partecipanti': [P('Paolo', 'Neri', dn='1980-01-01')]}], buyer=buyer)
    ck('ripresa stesso ordine (ripreso:true, stesso token)',
       r3b.status_code == 200 and r3b.json().get('ripreso') is True and r3b.json()['token'] == t1,
       r3b.text[:200])

    # 4) concorrenza: 5 submit identiche => 1 solo ordine creato
    buyer_c = {'nome': 'Giulia', 'cognome': 'Concorrente', 'email': 'giulia.c@example.com'}
    part_c = [P('Sara', 'Concorrente', dn='1995-03-03')]
    with ThreadPoolExecutor(5) as ex:
        results = list(ex.map(lambda _: order(slug, [{'quota_id': Q['Adulto'], 'partecipanti': part_c}], buyer=buyer_c), range(5)))
    tokens = {r.json().get('token') for r in results if r.status_code == 200}
    ck('concorrenza identica: un solo ordine', len(tokens) == 1, str([r.status_code for r in results]))

    # 5) simulate riuscito + replay 409 (no duplicate registrations)
    tok = tokens.pop()
    s1 = requests.post(f'{API}/public/race/orders/{tok}/simulate', json={'esito': 'riuscito'})
    ck('simulate ok 1 -> confermato', s1.status_code == 200 and s1.json()['stato'] == 'confermato')
    s2 = requests.post(f'{API}/public/race/orders/{tok}/simulate', json={'esito': 'riuscito'})
    ck('simulate ok 2 -> 409 (no dup)', s2.status_code == 409)
    # Verifica nessun duplicato di Sara Concorrente
    sara_regs = db.race_registrations.count_documents({'race_id': rid, 'cognome': 'Concorrente'})
    ck('nessun duplicato partecipante confermato', sara_regs == 1, f'count={sara_regs}')

    # 6) dopo annullamento la persona può registrarsi di nuovo
    reg = db.race_registrations.find_one({'race_id': rid, 'cognome': 'Verdi', 'nome': 'Luigi'})
    if reg:
        adm.post(f'{API}/race/registrations/{reg["id"]}/cancel')
        r4 = order(slug, [{'quota_id': Q['Gratuita'], 'partecipanti': [P('Luigi', 'Verdi', dn='1990-02-02')]}],
                   buyer={'nome': 'Z', 'cognome': 'W', 'email': 'zw@example.com'})
        ck('re-register dopo annullamento -> 200', r4.status_code == 200, r4.text[:200])

    # 7) email_skipped storico per ordine confermato con @example.com
    ord_doc = db.race_orders.find_one({'token': tok})
    storico_txt = ' '.join([x.get('azione', '') for x in (ord_doc.get('storico') or [])])
    ck('storico contiene email di prova (example.com)',
       'indirizzo di prova' in storico_txt,
       storico_txt[:300])

    # ---------- TENANT ISOLATION: Demo org ----------
    demo_ev = db.race_events.find_one({'slug': 'christmas-run-demo'})
    if demo_ev:
        ck('hosptest NON vede evento demo', adm.get(f'{API}/race/events/{demo_ev["id"]}').status_code == 404)
        regs = adm.get(f'{API}/race/registrations', params={'race_id': demo_ev['id']}).json()
        ck('hosptest registrations per race demo = 0', regs.get('total', 0) == 0)
        # tentativo cancel su reg demo
        demo_reg = db.race_registrations.find_one({'race_id': demo_ev['id']})
        if demo_reg:
            rc = adm.post(f'{API}/race/registrations/{demo_reg["id"]}/cancel')
            ck('hosptest cancel reg demo -> 404/403', rc.status_code in (403, 404), str(rc.status_code))
    else:
        print('SKIP demo isolation: christmas-run-demo non trovato')

    # ---------- DISCOVER TRIAL (idempotenza + stato racoltato) ----------
    # Snapshot counts prima
    users_before = db.users.count_documents({})
    orgs_before = db.organizations.count_documents({})
    race_ev_before = db.race_events.count_documents({'org_id': ORG})
    race_reg_before = db.race_registrations.count_documents({'org_id': ORG})

    # Metti Hosp Test in race_only
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True, 'race_only': True})
    # Login fresh adm (sessione nuova per non avere stato in cache)
    adm2 = login('hosptest.admin@example.com', 'HospTest2026!')
    tr = adm2.post(f'{API}/race/discover/trial')
    ck('discover/trial 200', tr.status_code == 200, tr.text[:200])
    # Secondo call -> 400
    tr2 = adm2.post(f'{API}/race/discover/trial')
    ck('discover/trial secondo -> 400', tr2.status_code == 400, tr2.text[:200])

    ck('discover_trial: users count invariato', db.users.count_documents({}) == users_before)
    ck('discover_trial: orgs count invariato', db.organizations.count_documents({}) == orgs_before)
    ck('discover_trial: race_events invariato', db.race_events.count_documents({'org_id': ORG}) == race_ev_before)
    ck('discover_trial: race_regs invariato', db.race_registrations.count_documents({'org_id': ORG}) == race_reg_before)

    # CRMEvent ora accessibile
    ck('post trial: CRMEvent aperto', adm2.get(API + '/persons').status_code == 200)

    # ---------- RESTORE ----------
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True, 'race_only': False})
    clean_created(created)

    print(f'RISULTATO: {sum(R)}/{len(R)} PASS')
    return sum(R) == len(R)

if __name__ == '__main__':
    ok = test()
    sys.exit(0 if ok else 1)
