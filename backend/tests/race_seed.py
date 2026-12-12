"""Test API CRMEvent Race (Blocco 1). Solo org_hosptest + org di servizio race_t_*; `clean` rimuove solo questi dati."""
import sys, asyncio, requests
from concurrent.futures import ThreadPoolExecutor
from pymongo import MongoClient
from dotenv import dotenv_values
env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + '/api'
ORG = 'org_hosptest'
R = []
def ck(name, cond, extra=''):
    R.append(bool(cond)); print(('PASS' if cond else 'FAIL'), name, extra if not cond else '')
def login(email, pw='HospTest2026!'):
    s = requests.Session(); r = s.post(API + '/auth/login', json={'email': email, 'password': pw}); assert r.status_code == 200, r.text; return s
def clean():
    rids = [x['id'] for x in db.race_events.find({'org_id': ORG})]
    evs = [x['event_id'] for x in db.race_events.find({'org_id': ORG})]
    db.race_registrations.delete_many({'org_id': ORG}); db.race_orders.delete_many({'org_id': ORG})
    for rid in rids: db.race_counters.delete_many({'_id': {'$regex': '^' + rid}})
    db.race_events.delete_many({'org_id': ORG}); db.events.delete_many({'org_id': ORG, 'origine': 'race', 'id': {'$in': evs}})
    db.org_services.delete_many({'org_id': ORG, 'service': 'race'})
P = lambda n, c, **k: {'nome': n, 'cognome': c, 'data_nascita': k.get('dn', '1990-05-05'), 'email': k.get('em', ''), 'cellulare': ''}
def order(slug, items, buyer=None, cons=None, **kw):
    return requests.post(f'{API}/public/race/{slug}/orders', json={'buyer': buyer or {'nome': 'Anna', 'cognome': 'Prova', 'email': 'anna.prova@example.com'},
                         'items': items, 'consents': cons or {'privacy': True, 'regolamento': True}, **kw})
def test():
    clean()
    sa = login('manara.michele.pro@gmail.com', 'CrmEvent2026!'); adm = login('hosptest.admin@example.com'); col = login('hosptest.gb@example.com')
    ck('status inattivo', adm.get(API + '/race/status').json()['active'] is False)
    ck('API chiusa se non attivo', adm.get(API + '/race/events').status_code == 403)
    ck('attivazione solo SA', adm.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True}).status_code == 403)
    ck('SA attiva', sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True}).status_code == 200)
    ck('status attivo', (lambda s: (s['active'], s['race_only'], s['can_manage']) == (True, False, True))(adm.get(API + '/race/status').json()))
    ck('collaboratore non gestisce', col.get(API + '/race/events').status_code == 403)
    r = adm.post(API + '/race/events', json={'nome': 'Camminata Test Race'}); x = r.json(); rid, slug = x['id'], x.get('slug')
    ck('creazione bozza', r.status_code == 200 and x['stato'] == 'bozza' and x['mode'] == 'semplice' and len(x['percorsi']) == 1 and len(x['modulo']) == 12)
    ck('bozza non pubblica', requests.get(f'{API}/public/race/{slug}').status_code == 404)
    ck('pubblicazione bloccata senza data', adm.post(f'{API}/race/events/{rid}/stato', json={'stato': 'pubblicato'}).status_code == 422)
    pid = x['percorsi'][0]['id']
    r = adm.put(f'{API}/race/events/{rid}', json={'evento': {'data_inizio': '2027-06-06', 'citta': 'Pisa'}, 'iscrizioni': {'max_totale': 6, 'multipla': True, 'max_per_ordine': 5, 'gruppi': True, 'hold_minuti': 15},
        'percorsi': [{'id': pid, 'nome': '5 km', 'distanza_km': 5, 'max': 5}],
        'quote': [{'nome': 'Gratuita', 'percorso_id': pid, 'fasce': [{'prezzo': 0}]},
                  {'nome': 'Adulto', 'percorso_id': pid, 'eta_min': 14, 'fasce': [{'prezzo': 10, 'posti': 2}, {'prezzo': 15, 'posti': 1}, {'prezzo': 20}]},
                  {'nome': 'Bambino', 'percorso_id': pid, 'eta_max': 13, 'fasce': [{'prezzo': 5}]},
                  {'nome': 'Famiglia', 'percorso_id': pid, 'tipo': 'pacchetto', 'persone': 4, 'fasce': [{'prezzo': 25}]}]})
    x = r.json(); Q = {q['nome']: q['id'] for q in x.get('quote', [])}
    ck('salvataggio configurazione', r.status_code == 200 and len(Q) == 4 and x['paid'] is True, r.text[:200])
    ck('evento condiviso aggiornato', db.events.find_one({'id': x['event_id']})['citta'] == 'Pisa')
    m1 = adm.put(f'{API}/race/events/{rid}', json={'modulo': x['modulo'] + [{'label': 'Come ci hai conosciuto?', 'type': 'tendina', 'options': ['Social', 'Amici']}]}).json()['modulo']
    ck_key = m1[-1]['key']
    r = adm.put(f'{API}/race/events/{rid}', json={'modulo': m1 + [{'label': 'Quale social?', 'type': 'testo', 'required': True, 'cond': {'key': ck_key, 'value': 'Social'}}]})
    ck('campi personalizzati e condizionali', r.status_code == 200 and len(r.json()['modulo']) == 14 and r.json()['modulo'][-1]['cond'] == {'key': ck_key, 'value': 'Social'})
    ck('campo condizionale obbligatorio solo se attivo', order(slug_tmp := x['slug'], [{'quota_id': 'x', 'partecipanti': [P('A', 'B')]}]).status_code in (404, 409))
    ck('nome non rimovibile', adm.put(f'{API}/race/events/{rid}', json={'modulo': [c for c in x['modulo'] if c['key'] != 'nome']}).status_code == 422)
    ck('pubblica', adm.post(f'{API}/race/events/{rid}/stato', json={'stato': 'pubblicato'}).status_code == 200)
    pub = requests.get(f'{API}/public/race/{slug}').json()
    ck('pagina pubblica', pub['aperte'] and pub['prova'] and len(pub['quote']) == 4 and 'org_id' not in pub and pub['disponibilita']['disponibili'] == 6)
    ad = next(q for q in pub['quote'] if q['nome'] == 'Adulto')
    ck('fascia attiva e successiva', ad['prezzo'] == 10 and ad['posti_rimasti'] == 2 and ad['prossima']['prezzo'] == 15)
    ck('condizionale richiesto quando attivo', order(slug, [{'quota_id': Q['Gratuita'], 'partecipanti': [{**P('A', 'B'), ck_key: 'Social'}]}]).status_code == 422)
    ck('consensi obbligatori', order(slug, [{'quota_id': Q['Gratuita'], 'partecipanti': [P('A', 'B')]}], cons={'privacy': True}).status_code == 422)
    ck('email acquirente valida', order(slug, [{'quota_id': Q['Gratuita'], 'partecipanti': [P('A', 'B')]}], buyer={'nome': 'A', 'cognome': 'B', 'email': 'x'}).status_code == 422)
    r = order(slug, [{'quota_id': Q['Gratuita'], 'partecipanti': [P('Gino', 'Gratis')]}]); o = r.json()
    ck('iscrizione gratuita confermata subito', r.status_code == 200 and o['stato'] == 'confermato' and o['da_pagare'] is False, r.text[:200])
    od = requests.get(f'{API}/public/race/orders/{o["token"]}').json()
    ck('conferma pubblica senza dati riservati', od['stato'] == 'confermato' and od['partecipanti'][0]['numero'] == '00001' and 'token' not in od and 'dati' not in od['partecipanti'][0])
    ck('limite età quota', order(slug, [{'quota_id': Q['Bambino'], 'partecipanti': [P('Gran', 'De')]}]).status_code == 422)
    ck('minore senza dichiarazione', order(slug, [{'quota_id': Q['Bambino'], 'partecipanti': [P('Bim', 'Bo', dn='2018-01-01')]}]).status_code == 422)
    ck('pacchetto incompleto', order(slug, [{'quota_id': Q['Famiglia'], 'partecipanti': [P('A', 'B')]}]).status_code == 422)
    r = order(slug, [{'quota_id': Q['Adulto'], 'partecipanti': [P('Uno', 'Adulto'), P('Due', 'Adulto')]}], gruppo='Amici del parco'); o2 = r.json()
    ck('multipla a pagamento in attesa', r.status_code == 200 and o2['stato'] == 'in_attesa' and o2['totale'] == 20 and o2['da_pagare'])
    ck('posti riservati', requests.get(f'{API}/public/race/{slug}').json()['disponibilita']['disponibili'] == 3)
    ck('cambio automatico tariffa', next(q for q in requests.get(f'{API}/public/race/{slug}').json()['quote'] if q['nome'] == 'Adulto')['prezzo'] == 15)
    r = requests.post(f'{API}/public/race/orders/{o2["token"]}/simulate', json={'esito': 'fallito'})
    ck('pagamento di prova fallito', r.status_code == 200 and r.json()['stato'] == 'in_attesa' and r.json()['pagamento'] == 'fallito')
    r = requests.post(f'{API}/public/race/orders/{o2["token"]}/simulate', json={'esito': 'riuscito'})
    ck('pagamento di prova riuscito', r.status_code == 200 and r.json()['stato'] == 'confermato' and r.json()['simulato'] and r.json()['gruppo'] == 'Amici del parco')
    ck('doppia conferma rifiutata', requests.post(f'{API}/public/race/orders/{o2["token"]}/simulate', json={'esito': 'riuscito'}).status_code == 409)
    ck('prezzo acquistato non cambia', requests.get(f'{API}/public/race/orders/{o2["token"]}').json()['totale'] == 20)
    # pagamento interrotto: scade e libera i posti
    r = order(slug, [{'quota_id': Q['Adulto'], 'partecipanti': [P('Tre', 'Scade')]}]); o3 = r.json()
    ck('terzo adulto a 15', o3['totale'] == 15)
    db.race_orders.update_one({'token': o3['token']}, {'$set': {'hold_expires_at': '2020-01-01T00:00:00+00:00'}})
    ck('posti liberati dopo la scadenza', requests.get(f'{API}/public/race/{slug}').json()['disponibilita']['disponibili'] == 3)
    ck('ordine scaduto', requests.get(f'{API}/public/race/orders/{o3["token"]}').json()['stato'] == 'scaduto')
    ck('simulazione su scaduto rifiutata', requests.post(f'{API}/public/race/orders/{o3["token"]}/simulate', json={'esito': 'riuscito'}).status_code == 409)
    # capienza percorso 5 (3 occupati): famiglia da 4 non entra
    ck('esaurimento disponibilità', order(slug, [{'quota_id': Q['Famiglia'], 'partecipanti': [P('F', str(i)) for i in range(4)]}]).status_code == 409)
    ck('contatori intatti dopo rifiuto', requests.get(f'{API}/public/race/{slug}').json()['disponibilita']['disponibili'] == 3)
    # ultimi 2 posti del percorso: 6 richieste contemporanee da 1
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda i: order(slug, [{'quota_id': Q['Gratuita'], 'partecipanti': [P('Conc', str(i))]}]).status_code, range(6)))
    ck('concorrenza sull\'ultimo posto', res.count(200) == 2 and res.count(409) == 4, str(res))
    regs = adm.get(f'{API}/race/registrations', params={'race_id': rid}).json()
    ck('elenco iscritti', regs['total'] == 6 and len([g for g in regs['items'] if g['stato'] == 'confermata']) == 5 and 'token' not in regs['items'][0])
    ck('ricerca', adm.get(f'{API}/race/registrations', params={'race_id': rid, 'q': 'gratis'}).json()['total'] == 1)
    g = next(g for g in regs['items'] if g['cognome'] == 'Gratis')
    ck('annullamento libera il posto', adm.post(f'{API}/race/registrations/{g["id"]}/cancel').status_code == 200 and adm.get(f'{API}/race/events/{rid}').json()['disponibilita']['percorsi'][pid]['disponibili'] == 1)
    ck('doppio annullamento', adm.post(f'{API}/race/registrations/{g["id"]}/cancel').status_code == 404)
    ck('percorso con iscritti non eliminabile', adm.put(f'{API}/race/events/{rid}', json={'percorsi': [{'nome': 'Altro'}]}).status_code == 409)
    ck('non torna in bozza con iscritti', adm.post(f'{API}/race/events/{rid}/stato', json={'stato': 'bozza'}).status_code == 409)
    r = adm.put(f'{API}/race/events/{rid}', json={'mode': 'avanzata', 'percorsi': [{'id': pid, 'nome': '5 km', 'max': 5, 'categorie': [{'nome': 'Tesserati'}, {'nome': 'Liberi'}]}]})
    ck('modalità avanzata senza perdita dati', r.status_code == 200 and len(r.json()['quote']) == 4 and 'Categorie nei percorsi' in r.json()['advanced_active'])
    r = adm.put(f'{API}/race/events/{rid}', json={'mode': 'semplice'})
    ck('ritorno a semplice conserva e segnala', r.json()['mode'] == 'semplice' and r.json()['advanced_active'] and len(r.json()['percorsi'][0]['categorie']) == 2)
    ck('categoria richiesta', order(slug, [{'quota_id': Q['Gratuita'], 'partecipanti': [P('Cat', 'Mancante')]}]).status_code == 422)
    ck('QR code', adm.get(f'{API}/race/events/{rid}/qr.png').headers.get('content-type') == 'image/png')
    ck('chiusura iscrizioni', adm.post(f'{API}/race/events/{rid}/stato', json={'stato': 'chiuso'}).status_code == 200 and requests.get(f'{API}/public/race/{slug}').json()['aperte'] is False
       and order(slug, [{'quota_id': Q['Gratuita'], 'partecipanti': [P('Z', 'Z')]}]).status_code == 409)
    # isolamento
    other = db.race_events.find_one({'org_id': {'$ne': ORG}})
    if other:
        ck('isolamento evento altra org', adm.get(f'{API}/race/events/{other["id"]}').status_code == 404 and adm.get(f'{API}/race/registrations', params={'race_id': other['id']}).json()['total'] == 0)
    # solo Race: CRMEvent chiuso lato server, Race aperto
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True, 'race_only': True})
    ck('solo Race: CRMEvent bloccato', adm.get(API + '/persons').status_code == 403 and adm.get(API + '/home-dashboard').status_code == 403)
    ck('solo Race: Race ed eventi disponibili', adm.get(API + '/race/events').status_code == 200 and adm.get(API + '/events').status_code == 200)
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True, 'race_only': False})
    ck('entrambi i servizi: CRMEvent torna disponibile', adm.get(API + '/persons').status_code == 200)
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': False})
    ck('disattivazione: pagina pubblica non raggiungibile', requests.get(f'{API}/public/race/{slug}').status_code == 404 and adm.get(API + '/race/events').status_code == 403)
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True})
    print(f'RISULTATO: {sum(R)}/{len(R)} PASS')
if __name__ == '__main__':
    {'test': test, 'clean': clean}[sys.argv[1] if len(sys.argv) > 1 else 'test']()
