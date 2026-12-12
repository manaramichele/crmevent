"""Validazione Beta CRMEvent Race: quote dinamiche, gruppo da 5, sottodomini, monitoraggio, pagamenti disattivati (`off`). Solo org_hosptest."""
import sys, time, requests
from datetime import date, timedelta
from concurrent.futures import ThreadPoolExecutor
from pymongo import MongoClient
from dotenv import dotenv_values
env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + '/api'
ORG = 'org_hosptest'; R = []; U = str(int(time.time()))[-6:]
D = lambda n: (date.today() + timedelta(days=n)).isoformat()
def ck(name, cond, extra=''):
    R.append(bool(cond)); print(('PASS' if cond else 'FAIL'), name, extra if not cond else '')
def login(email, pw='HospTest2026!'):
    s = requests.Session(); r = s.post(API + '/auth/login', json={'email': email, 'password': pw}); assert r.status_code == 200, r.text; return s
def P(n, c, dn='1990-05-05', em=''):
    return {'nome': n, 'cognome': c + U, 'data_nascita': dn, 'email': em, 'cellulare': ''}
def order(slug, items, buyer=None, cons=None, **kw):
    return requests.post(f'{API}/public/race/{slug}/orders', json={'buyer': buyer or {'nome': 'Rita', 'cognome': 'Referente' + U, 'email': f'rita{U}@example.com'},
                         'items': items, 'consents': cons or {'privacy': True, 'regolamento': True}, **kw})
def pub(slug): return requests.get(f'{API}/public/race/{slug}').json()
def quota(slug, nome): return next(q for q in pub(slug)['quote'] if q['nome'] == nome)
def cleanup(adm):
    for x in db.race_events.find({'org_id': ORG, 'slug': {'$regex': '^beta-test'}}):
        db.race_registrations.delete_many({'race_id': x['id']}); db.race_orders.delete_many({'race_id': x['id']}); db.race_locks.delete_many({'race_id': x['id']})
        db.race_counters.delete_many({'_id': {'$regex': '^' + x['id']}}); db.race_errors.delete_many({'race_id': x['id']})
        db.events.delete_one({'id': x['event_id'], 'origine': 'race'}); db.race_events.delete_one({'id': x['id']})
def mk(adm, nome, quote, isc=None, publish=True):
    x = adm.post(API + '/race/events', json={'nome': nome}).json(); rid = x['id']; pid = x['percorsi'][0]['id']
    r = adm.put(f'{API}/race/events/{rid}', json={'evento': {'data_inizio': D(200), 'citta': 'Pisa'}, 'iscrizioni': {'max_totale': 500, 'multipla': True, 'max_per_ordine': 10, 'gruppi': True, **(isc or {})},
        'percorsi': [{'id': pid, 'nome': '5 km', 'distanza_km': 5}], 'quote': [{**q, 'percorso_id': pid} for q in quote]})
    assert r.status_code == 200, r.text
    x = r.json()
    if publish:
        r = adm.post(f'{API}/race/events/{rid}/stato', json={'stato': 'pubblicato'}); assert r.status_code == 200, r.text
    return x, {q['nome']: q['id'] for q in x['quote']}
def sim(tok, esito='riuscito'): return requests.post(f'{API}/public/race/orders/{tok}/simulate', json={'esito': esito})

def test_sim():
    sa = login('manara.michele.pro@gmail.com', 'CrmEvent2026!'); adm = login('hosptest.admin@example.com')
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True}); cleanup(adm)
    # ---- 1. quote dinamiche ----
    x, Q = mk(adm, 'Beta Test Quote', [
        {'nome': 'Data', 'fasce': [{'prezzo': 10, 'fino_al': D(-1)}, {'prezzo': 15, 'fino_al': D(0)}, {'prezzo': 20}]},
        {'nome': 'Numero', 'fasce': [{'prezzo': 10, 'posti': 2}, {'prezzo': 15, 'posti': 2}, {'prezzo': 20}]},
        {'nome': 'Combo', 'fasce': [{'prezzo': 10, 'fino_al': D(5), 'posti': 3}, {'prezzo': 15}]},
        {'nome': 'Gara', 'fasce': [{'prezzo': 10, 'posti': 3}, {'prezzo': 15}]}])
    slug, rid = x['slug'], x['id']
    q = quota(slug, 'Data'); ck('periodo: fascia scaduta saltata, attiva quella di oggi', q['prezzo'] == 15 and q['fino_al'] == D(0) and q['prossima']['prezzo'] == 20, str(q))
    q = quota(slug, 'Numero'); ck('numero: quota attuale e prossima', q['prezzo'] == 10 and q['posti_rimasti'] == 2 and q['prossima']['prezzo'] == 15, str(q))
    q = quota(slug, 'Combo'); ck('combinata: mostra data e posti', q['prezzo'] == 10 and q['fino_al'] == D(5) and q['posti_rimasti'] == 3, str(q))
    org_view = adm.get(f'{API}/race/events/{rid}').json()['quote_stato']
    ck('backend organizzatore: stato fasce', org_view[Q['Numero']]['prezzo'] == 10 and org_view[Q['Data']]['prezzo'] == 15 and org_view[Q['Numero']]['vendute'] == 0)
    r1 = order(slug, [{'quota_id': Q['Numero'], 'partecipanti': [P('Uno', 'Num'), P('Due', 'Num')]}]); o1 = r1.json()
    ck('ordine in attesa a 10', r1.status_code == 200 and o1['totale'] == 20 and o1['stato'] == 'in_attesa', r1.text[:200])
    q = quota(slug, 'Numero'); ck('pagamento in corso: i posti prenotati fanno scattare la quota successiva', q['prezzo'] == 15 and q['posti_rimasti'] == 2)
    ck('pagamento fallito: prezzo bloccato', sim(o1['token'], 'fallito').json()['totale'] == 20)
    c = sim(o1['token']).json(); ck('pagamento riuscito al prezzo iniziale', c['stato'] == 'confermato' and c['totale'] == 20)
    r2 = order(slug, [{'quota_id': Q['Numero'], 'partecipanti': [P('Tre', 'Num')]}], buyer={'nome': 'Tre', 'cognome': 'B', 'email': f'tre{U}@example.com'}); o2 = r2.json()
    ck('terzo iscritto paga 15', o2['totale'] == 15)
    db.race_orders.update_one({'token': o2['token']}, {'$set': {'hold_expires_at': '2020-01-01T00:00:00+00:00'}})
    q = quota(slug, 'Numero'); ck('mancato pagamento: posto liberato, fascia 15 torna con 2 posti', q['prezzo'] == 15 and q['posti_rimasti'] == 2, str(q))
    ck('ordine scaduto', requests.get(f'{API}/public/race/orders/{o2["token"]}').json()['stato'] == 'scaduto')
    regs = adm.get(f'{API}/race/registrations', params={'race_id': rid, 'stato': 'confermata'}).json()['items']
    ck('iscrizioni confermate conservano 10', len(regs) == 2 and all(g['importo'] == 10 for g in regs))
    # cambio periodo da parte dell'organizzatore: la quota combinata scade per data anche con posti liberi
    full = adm.get(f'{API}/race/events/{rid}').json()
    quote = [{**qq, 'fasce': [{'prezzo': 10, 'fino_al': D(-1), 'posti': 3}, {'prezzo': 15}]} if qq['nome'] == 'Combo' else qq for qq in full['quote']]
    ck('modifica quote', adm.put(f'{API}/race/events/{rid}', json={'quote': quote}).status_code == 200)
    ck('combinata: scaduta per data', quota(slug, 'Combo')['prezzo'] == 15)
    regs2 = adm.get(f'{API}/race/registrations', params={'race_id': rid, 'stato': 'confermata'}).json()['items']
    ck('prezzi confermati invariati dopo la modifica', all(g['importo'] == 10 for g in regs2))
    # concorrenza sulla fascia: 3 posti a 10, poi 15
    def one(i): return order(slug, [{'quota_id': Q['Gara'], 'partecipanti': [P(f'C{i}', 'Gara', dn=f'198{i % 10}-01-0{i % 9 + 1}')]}], buyer={'nome': f'C{i}', 'cognome': 'G', 'email': f'c{i}{U}@example.com'})
    with ThreadPoolExecutor(10) as ex: res = list(ex.map(one, range(10)))
    tot = sorted(r.json().get('totale') for r in res if r.status_code == 200)
    ck('contemporanee: esattamente 3 a 10 e 7 a 15', tot == [10] * 3 + [15] * 7, str(tot) + str([r.status_code for r in res]))
    ck('contatore vendute coerente', adm.get(f'{API}/race/events/{rid}').json()['quote_stato'][Q['Gara']]['vendute'] == 10)
    # ---- 2. gruppo di cinque con un referente ----
    x, Q = mk(adm, 'Beta Test Gruppo', [{'nome': 'Adulto', 'eta_min': 14, 'fasce': [{'prezzo': 10}]}, {'nome': 'Bambino', 'eta_max': 13, 'fasce': [{'prezzo': 5}]},
                                       {'nome': 'Famiglia', 'tipo': 'pacchetto', 'persone': 4, 'fasce': [{'prezzo': 25}]}])
    slug, rid = x['slug'], x['id']
    ppl = [P('Rita', 'Referente', em=f'rita{U}@example.com'), P('Aldo', 'Bianchi'), P('Bea', 'Bianchi')]
    kids = [P('Ciro', 'Bianchi', dn='2016-03-03'), P('Dina', 'Bianchi', dn='2018-04-04')]
    items = [{'quota_id': Q['Adulto'], 'partecipanti': ppl}, {'quota_id': Q['Bambino'], 'partecipanti': kids}]
    ck('minori senza autorizzazione rifiutati', order(slug, items, gruppo='ASD Pisa Runners').status_code == 422)
    r = order(slug, items, gruppo='ASD Pisa Runners', cons={'privacy': True, 'regolamento': True, 'minori': True, 'marketing': False}); o = r.json()
    ck('ordine di gruppo: totale 3x10 + 2x5 = 40', r.status_code == 200 and o['totale'] == 40 and o['stato'] == 'in_attesa', r.text[:200])
    av = pub(slug)['disponibilita']; ck('contatori: 5 posti occupati', av['disponibili'] == 495, str(av))
    ck('reinvio dello stesso ordine: stesso token', order(slug, items, gruppo='ASD Pisa Runners', cons={'privacy': True, 'regolamento': True, 'minori': True}).json().get('token') == o['token'])
    ck('duplicato da altro referente rifiutato', order(slug, [{'quota_id': Q['Adulto'], 'partecipanti': [ppl[1]]}], buyer={'nome': 'X', 'cognome': 'Y', 'email': f'x{U}@example.com'}).status_code == 409)
    f = sim(o['token'], 'fallito').json(); ck('pagamento fallito: resta in attesa', f['stato'] == 'in_attesa' and f['pagamento'] == 'fallito')
    c = sim(o['token']).json(); ck('pagamento riuscito: confermato', c['stato'] == 'confermato' and len(c['partecipanti']) == 5 and c['gruppo'] == 'ASD Pisa Runners')
    ck('doppio pagamento rifiutato', sim(o['token']).status_code == 409)
    regs = adm.get(f'{API}/race/registrations', params={'race_id': rid}).json()['items']
    ck('backend: 5 partecipanti singoli confermati', len(regs) == 5 and all(g['stato'] == 'confermata' for g in regs))
    ck('stesso ordine, referente e gruppo', len({g['ordine'] for g in regs}) == 1 and all(g['gruppo'] == 'ASD Pisa Runners' and g['acquirente'].startswith('Rita Referente') for g in regs))
    ck('minori contrassegnati e quote corrette', sorted(g['importo'] for g in regs) == [5, 5, 10, 10, 10] and sum(1 for g in regs if g['minore']) == 2)
    ck('numeri progressivi distinti', len({g['numero'] for g in regs}) == 5)
    ck('ricerca per numero ordine', adm.get(f'{API}/race/registrations', params={'race_id': rid, 'q': regs[0]['ordine']}).json()['total'] == 5)
    od = db.race_orders.find_one({'token': o['token']})
    ck('consensi registrati con data', od['consensi']['privacy'] and od['consensi']['minori'] and od['consensi']['marketing'] is False and od['consensi']['at'])
    ck('email di conferma non spedita a indirizzo di prova', any('non spedita' in h['azione'] for h in od['storico']))
    fam = [P('Papa', 'Rossi'), P('Mamma', 'Rossi'), P('Figlio', 'Rossi', dn='2015-01-01'), P('Figlia', 'Rossi', dn='2017-01-01')]
    r = order(slug, [{'quota_id': Q['Famiglia'], 'partecipanti': fam}, {'quota_id': Q['Adulto'], 'partecipanti': [P('Nonno', 'Rossi', dn='1950-01-01')]}],
              buyer={'nome': 'Papa', 'cognome': 'Rossi' + U, 'email': f'papa{U}@example.com'}, cons={'privacy': True, 'regolamento': True, 'minori': True})
    ck('pacchetto famiglia + adulto = 35, 5 persone', r.status_code == 200 and r.json()['totale'] == 35, r.text[:200])
    ck('pacchetto incompleto rifiutato', order(slug, [{'quota_id': Q['Famiglia'], 'partecipanti': fam[:3]}], buyer={'nome': 'Z', 'cognome': 'Z', 'email': f'z{U}@example.com'}).status_code == 422)
    ck('contatori dopo due ordini: 10 occupati', pub(slug)['disponibilita']['disponibili'] == 490)
    # ---- 8. sottodomini ----
    chk = lambda n: adm.get(f'{API}/race/subdomain/check', params={'name': n, 'rid': rid}).json()
    ck('sottodominio riservato', chk('www')['available'] is False and chk('admin')['available'] is False)
    ck('sottodominio non valido', chk('a')['available'] is False and chk('-abc')['available'] is False and chk('ab--cd')['available'] is False)
    sub = 'betatest' + U
    ck('sottodominio disponibile', chk(sub)['available'] is True)
    ck('salvataggio sottodominio', adm.put(f'{API}/race/events/{rid}', json={'sottodominio': sub}).json().get('sottodominio') == sub)
    h = requests.get(f'{API}/public/race/host/{sub}'); ck('risoluzione per sottodominio: evento corretto', h.status_code == 200 and h.json()['slug'] == slug)
    other = db.race_events.find_one({'org_id': ORG, 'slug': {'$regex': '^beta-test-quote'}})
    ck('unicità: stesso indirizzo su altro evento rifiutato', adm.put(f'{API}/race/events/{other["id"]}', json={'sottodominio': sub}).status_code == 409)
    ck('sottodominio inesistente 404', requests.get(f'{API}/public/race/host/nonexiste{U}').status_code == 404)
    adm.post(f'{API}/race/events/{rid}/stato', json={'stato': 'chiuso'})
    ck('evento chiuso: pagina raggiungibile ma iscrizioni chiuse', requests.get(f'{API}/public/race/host/{sub}').json()['aperte'] is False)
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': False})
    ck('modulo disattivato: sottodominio 404', requests.get(f'{API}/public/race/host/{sub}').status_code == 404)
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True})
    ck('riattivazione: dati conservati', adm.get(f'{API}/race/registrations', params={'race_id': rid}).json()['total'] == 10)
    dr, _ = mk(adm, 'Beta Test Bozza', [{'nome': 'Gratis', 'fasce': [{'prezzo': 0}]}], publish=False)
    adm.put(f'{API}/race/events/{dr["id"]}', json={'sottodominio': 'betabozza' + U})
    ck('evento non pubblicato: sottodominio 404', requests.get(f'{API}/public/race/host/betabozza{U}').status_code == 404)
    # ---- 12. monitoraggio ----
    ck('monitor riservato al Super Admin', adm.get(f'{API}/platform/race/monitor').status_code == 403)
    m = sa.get(f'{API}/platform/race/monitor').json()
    ck('monitor: conteggi', m['organizzazioni']['abilitate'] >= 1 and m['eventi']['creati'] >= 3 and m['iscrizioni']['confermate'] >= 5)
    ck('monitor: errori registrati senza dati personali', any(e['kind'] == 'iscrizione' for e in m['errori']['recenti']) and not any(U in (e.get('motivo') or '') for e in m['errori']['recenti']))
    ck('monitor: integrazioni', m['integrazioni']['stripe_connect'] == 'non_attivo' and m['integrazioni']['pagamenti_online'] == 'simulazione')
    ck('monitor: operazioni senza email', m['operazioni'] and not any('@' in str(o) for o in m['operazioni']))
    ck('demo esclusa dai conteggi', not any('DEMO' in (p.get('evento') or '') for p in m['pagine']))
    cleanup(adm)

def test_off():
    """Da eseguire con RACE_PAYMENTS_MODE=off (come in produzione)."""
    sa = login('manara.michele.pro@gmail.com', 'CrmEvent2026!'); adm = login('hosptest.admin@example.com')
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True}); cleanup(adm)
    ck('modalità off attiva', sa.get(f'{API}/platform/race/monitor').json()['integrazioni']['pagamenti_online'] == 'off')
    x, Q = mk(adm, 'Beta Test Off', [{'nome': 'Gratis', 'fasce': [{'prezzo': 0}]}, {'nome': 'Paga', 'fasce': [{'prezzo': 10}]}], publish=False)
    rid, slug = x['id'], x['slug']
    r = adm.post(f'{API}/race/events/{rid}/stato', json={'stato': 'pubblicato'})
    ck('pubblicazione con quote a pagamento bloccata', r.status_code == 422 and 'pagamenti online' in r.text, r.text[:200])
    ck('messaggio per l\'organizzatore', adm.get(f'{API}/race/events/{rid}').json()['pagamenti_online'] == 'off')
    full = adm.get(f'{API}/race/events/{rid}').json()
    adm.put(f'{API}/race/events/{rid}', json={'quote': [q for q in full['quote'] if q['nome'] == 'Gratis']})
    ck('pubblicazione gratuita consentita', adm.post(f'{API}/race/events/{rid}/stato', json={'stato': 'pubblicato'}).status_code == 200)
    r = order(slug, [{'quota_id': Q['Gratis'], 'partecipanti': [P('Free', 'Off')]}]); ck('iscrizione gratuita confermata', r.status_code == 200 and r.json()['stato'] == 'confermato', r.text[:200])
    # quota a pagamento aggiunta dopo la pubblicazione: nascosta e rifiutata
    full = adm.get(f'{API}/race/events/{rid}').json()
    r = adm.put(f'{API}/race/events/{rid}', json={'quote': full['quote'] + [{'nome': 'Paga2', 'percorso_id': full['percorsi'][0]['id'], 'fasce': [{'prezzo': 0, 'posti': 1}, {'prezzo': 12}]}]})
    pid2 = next(q['id'] for q in r.json()['quote'] if q['nome'] == 'Paga2')
    p = pub(slug); ck('quota a pagamento non mostrata al pubblico', [q['nome'] for q in p['quote']] == ['Gratis'] and p['prova'] is False and p['pagamenti_online'] is False, str([q['nome'] for q in p['quote']]))
    r = order(slug, [{'quota_id': pid2, 'partecipanti': [P('Paga', 'Off')]}], buyer={'nome': 'P', 'cognome': 'O', 'email': f'po{U}@example.com'})
    ck('ordine a pagamento rifiutato dal backend', r.status_code == 409, r.text[:200])
    tok = 'tok' + U
    db.race_orders.insert_one({'id': 'o' + U, 'org_id': ORG, 'race_id': rid, 'token': tok, 'numero': 'X', 'stato': 'in_attesa', 'simulato': True, 'totale': 10, 'buyer': {'nome': 'a', 'email': 'a@example.com'},
                               'righe': [], 'pagamento': {'stato': 'in_attesa'}, 'hold_expires_at': '2999-01-01T00:00:00+00:00', 'riserve': {}})
    ck('pagamento simulato impossibile', sim(tok).status_code == 403 and db.race_orders.find_one({'token': tok})['stato'] == 'in_attesa')
    routes = requests.get(API.replace('/api', '') + '/api/openapi.json')
    paths = list(routes.json().get('paths', {})) if routes.status_code == 200 else []
    ck('nessun endpoint di conferma manuale del pagamento', not any('confirm' in p or 'conferma' in p for p in paths if '/race' in p), str([p for p in paths if '/race' in p and 'conf' in p]))
    db.race_orders.delete_one({'token': tok}); cleanup(adm)

if __name__ == '__main__':
    (test_off if sys.argv[1:] == ['off'] else test_sim)()
    print(f'RISULTATO: {sum(R)}/{len(R)} PASS')
