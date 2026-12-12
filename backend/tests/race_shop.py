"""CRMEvent Race — prodotti e servizi: catalogo, varianti, inclusi nella quota, carrello misto, disponibilità, consegne, rimborsi, esportazioni, permessi. Solo org_hosptest."""
import io, csv, sys, time, requests
from datetime import date, timedelta
from concurrent.futures import ThreadPoolExecutor
from pymongo import MongoClient
from dotenv import dotenv_values
from openpyxl import load_workbook
env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + '/api'
ORG = 'org_hosptest'; R = []; U = str(int(time.time()))[-6:]
D = lambda n: (date.today() + timedelta(days=n)).isoformat()
def ck(name, cond, extra=''):
    R.append(bool(cond)); print(('PASS' if cond else 'FAIL'), name, extra if not cond else '')
def login(email, pw='HospTest2026!'):
    s = requests.Session(); r = s.post(API + '/auth/login', json={'email': email, 'password': pw}); assert r.status_code == 200, r.text; return s
def cleanup():
    for x in db.race_events.find({'org_id': ORG, 'slug': {'$regex': '^shop-test'}}):
        for c in ('race_registrations', 'race_orders', 'race_locks', 'race_products', 'race_errors'): db[c].delete_many({'race_id': x['id']})
        db.race_counters.delete_many({'_id': {'$regex': '^' + x['id']}}); db.events.delete_one({'id': x['event_id'], 'origine': 'race'}); db.race_events.delete_one({'id': x['id']})
def P(n, c, dn='1990-05-05'): return {'nome': n, 'cognome': c + U, 'data_nascita': dn, 'email': '', 'cellulare': ''}
def order(slug, items, prodotti=(), email=None, **kw):
    return requests.post(f'{API}/public/race/{slug}/orders', json={'buyer': {'nome': 'Rita', 'cognome': 'Ref' + U, 'email': email or f'rita{U}@example.com'}, 'items': items, 'prodotti': list(prodotti),
                         'consents': {'privacy': True, 'regolamento': True, 'minori': True}, **kw})
def sim(tok, esito='riuscito'): return requests.post(f'{API}/public/race/orders/{tok}/simulate', json={'esito': esito})
def pub(slug): return requests.get(f'{API}/public/race/{slug}').json()

def setup(adm, nome='Shop Test'):
    x = adm.post(API + '/race/events', json={'nome': nome}).json(); rid = x['id']; pid = x['percorsi'][0]['id']
    r = adm.put(f'{API}/race/events/{rid}', json={'evento': {'data_inizio': D(200), 'citta': 'Pisa'}, 'iscrizioni': {'max_totale': 500, 'multipla': True, 'max_per_ordine': 10},
        'percorsi': [{'id': pid, 'nome': '5 km', 'distanza_km': 5}], 'quote': [{'nome': 'Standard', 'percorso_id': pid, 'fasce': [{'prezzo': 10}]}]}); assert r.status_code == 200, r.text
    return r.json()

def test_sim():
    sa = login('manara.michele.pro@gmail.com', 'CrmEvent2026!'); adm = login('hosptest.admin@example.com')
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True}); cleanup()
    x = setup(adm); rid, slug, pid = x['id'], x['slug'], x['percorsi'][0]['id']
    NP = lambda **b: adm.post(f'{API}/race/events/{rid}/products', json=b)
    # ---- catalogo ----
    ck('nome obbligatorio', NP(nome='').status_code == 422)
    r = NP(nome='Cappello Babbo Natale'); cap = r.json(); ck('prodotto con il solo nome (gratuito)', r.status_code == 200 and cap['prezzo'] == 0 and cap['attivo'] and cap['residuo'] is None, r.text[:200])
    r = adm.put(f'{API}/race/products/{cap["id"]}', json={**{k: cap[k] for k in ('nome', 'tipo')}, 'prezzo': 3, 'disponibilita': 5, 'max_per_ordine': 4, 'iva': 22, 'categoria': 'Abbigliamento', 'per': 'partecipante', 'ritiro': 'Al ritiro pettorali'})
    ck('modifica prodotto', r.status_code == 200 and r.json()['prezzo'] == 3 and r.json()['residuo'] == 5)
    r = NP(nome='Vestito Babbo Natale', prezzo=10, varianti=[{'nome': 'Bambino', 'prezzo': 8, 'disponibilita': 2}, {'nome': 'Adulto M', 'disponibilita': 3}, {'nome': 'Adulto L', 'prezzo': 12}]); ves = r.json()
    VB, VM, VL = [v['id'] for v in ves['varianti']]; ck('varianti con prezzo e disponibilità indipendenti', r.status_code == 200 and [v['residuo'] for v in ves['varianti']] == [2, 3, None])
    ck('varianti duplicate rifiutate', NP(nome='X', varianti=[{'nome': 'S'}, {'nome': 's'}]).status_code == 422)
    ck('date di vendita incoerenti rifiutate', NP(nome='X', vendita_dal=D(5), vendita_al=D(1)).status_code == 422)
    pasta = NP(nome='Pasta party', tipo='servizio', prezzo=7).json(); don = NP(nome='Gadget omaggio', prezzo=0, disponibilita=3).json()
    fut = NP(nome='Foto evento', tipo='servizio', prezzo=5, vendita_dal=D(3)).json(); off = NP(nome='Felpa', prezzo=30, attivo=False).json()
    r = adm.post(f'{API}/race/products/{ves["id"]}/duplicate'); dup = r.json(); ck('duplica prodotto (non attivo, nuove varianti)', r.status_code == 200 and dup['attivo'] is False and dup['nome'].endswith('(copia)') and dup['varianti'][0]['id'] != VB)
    ck('elimina prodotto mai venduto', adm.delete(f'{API}/race/products/{dup["id"]}').status_code == 200 and len(adm.get(f'{API}/race/events/{rid}/products').json()) == 6)
    # quota con prodotto incluso
    full = adm.get(f'{API}/race/events/{rid}').json(); q0 = full['quote'][0]
    r = adm.put(f'{API}/race/events/{rid}', json={'quote': [q0, {'nome': 'Con cappello', 'percorso_id': pid, 'fasce': [{'prezzo': 13}], 'inclusi': [cap['id']]}, {'nome': 'Con vestito', 'percorso_id': pid, 'fasce': [{'prezzo': 20}], 'inclusi': [ves['id'], 'inesistente']}]})
    Q = {q['nome']: q for q in r.json()['quote']}; ck('quote con prodotti inclusi', r.status_code == 200 and Q['Con cappello']['inclusi'] == [cap['id']] and Q['Con vestito']['inclusi'] == [ves['id']], r.text[:200])
    ck('prodotto incluso in una quota non eliminabile', adm.delete(f'{API}/race/products/{cap["id"]}').status_code == 409)
    adm.post(f'{API}/race/events/{rid}/stato', json={'stato': 'pubblicato'})
    p = pub(slug); names = [pr['nome'] for pr in p['prodotti']]
    ck('pagina pubblica: solo prodotti attivi e in vendita', names == ['Cappello Babbo Natale', 'Vestito Babbo Natale', 'Pasta party', 'Gadget omaggio'], str(names))
    ck('pagina pubblica: prezzi varianti e inclusi nella quota', [v['prezzo'] for v in p['prodotti'][1]['varianti']] == [8, 10, 12] and next(q for q in p['quote'] if q['nome'] == 'Con vestito')['inclusi'][0]['varianti'][0]['nome'] == 'Bambino')
    ck('nessun dato interno esposto', 'org_id' not in str(p['prodotti']) and 'disponibilita' not in str(p['prodotti']))
    S = lambda: {pr['nome']: pr for pr in adm.get(f'{API}/race/events/{rid}/products').json()}
    it = lambda q, *ppl, inclusi=None: {'quota_id': Q[q]['id'], 'partecipanti': list(ppl), **({'inclusi': inclusi} if inclusi else {})}
    L = lambda pr, n=1, v=None, i=None: {'product_id': pr['id'], 'quantita': n, 'variante_id': v, 'partecipante': i}
    # ---- acquisto singolo ----
    ck('variante obbligatoria', order(slug, [it('Standard', P('Uno', 'A'))], [L(ves)]).status_code == 422)
    ck('prodotto non in vendita rifiutato', order(slug, [it('Standard', P('Uno', 'A'))], [L(fut)]).status_code == 409 and order(slug, [it('Standard', P('Uno', 'A'))], [L(off)]).status_code == 409)
    ck('quantità massima per ordine', order(slug, [it('Standard', P('Uno', 'A'))], [L(cap, 5)]).status_code == 422)
    r = order(slug, [it('Standard', P('Uno', 'A'))], [L(cap, 1, i=0), L(pasta, 2)]); o1 = r.json()
    ck('acquisto singolo: 10 + 3 + 14 = 27', r.status_code == 200 and o1['totale'] == 27 and o1['stato'] == 'in_attesa', r.text[:200])
    s = S(); ck('prenotazione temporanea durante il checkout', s['Cappello Babbo Natale']['residuo'] == 4)
    ck('pagamento simulato fallito: ordine in attesa, prodotti ancora riservati', sim(o1['token'], 'fallito').json()['stato'] == 'in_attesa' and S()['Cappello Babbo Natale']['residuo'] == 4)
    c = sim(o1['token']).json(); t = c['totali']
    ck('conferma: totali separati', c['stato'] == 'confermato' and (t['iscrizioni'], t['prodotti'], t['servizi'], t['totale']) == (10, 3, 14, 27) and len(c['prodotti']) == 2 and c['prodotti'][0]['partecipante'].startswith('Uno'), str(t))
    # scadenza libera i prodotti
    r = order(slug, [it('Standard', P('Due', 'B'))], [L(ves, 2, VB)], email=f'due{U}@example.com'); o2 = r.json()
    ck('variante prenotata', r.status_code == 200 and o2['totale'] == 26 and S()['Vestito Babbo Natale']['varianti'][0]['residuo'] == 0)
    ck('variante esaurita segnalata al pubblico', pub(slug)['prodotti'][1]['varianti'][0]['esaurito'] is True)
    r = order(slug, [it('Standard', P('Tre', 'C'))], [L(ves, 1, VB)], email=f'tre{U}@example.com'); ck('oltre la disponibilità: rifiutato con messaggio chiaro', r.status_code == 409 and 'Bambino' in r.text, r.text[:200])
    ck('iscrizione non creata e posti non occupati dopo il rifiuto', not db.race_registrations.find_one({'race_id': rid, 'cognome': 'C' + U}) and pub(slug)['disponibilita']['disponibili'] == 498)
    db.race_orders.update_one({'token': o2['token']}, {'$set': {'hold_expires_at': '2020-01-01T00:00:00+00:00'}})
    ck('ordine scaduto: quantità liberate', pub(slug)['prodotti'][1]['varianti'][0]['esaurito'] is False and S()['Vestito Babbo Natale']['varianti'][0]['residuo'] == 2)
    # ---- famiglia: 4 persone, 4 cappelli, 2 vestiti di taglie diverse ----
    fam = [P('Papa', 'Fam'), P('Mamma', 'Fam'), P('Figlio', 'Fam', '2015-01-01'), P('Figlia', 'Fam', '2017-01-01')]
    r = order(slug, [it('Standard', *fam)], [L(cap, 1, i=0), L(cap, 1, i=1), L(cap, 1, i=2), L(cap, 1, i=3), L(ves, 1, VM, 0), L(ves, 1, VB, 2), L(don, 1)], email=f'fam{U}@example.com'); of = r.json()
    ck('famiglia: unico carrello 40 + 12 + 18 = 70', r.status_code == 200 and of['totale'] == 70, r.text[:200])
    cf = sim(of['token']).json(); ck('famiglia: unico pagamento, 7 righe prodotto', cf['stato'] == 'confermato' and len(cf['prodotti']) == 7 and cf['totali']['prodotti'] == 30)
    s = S(); ck('disponibilità aggiornate dopo la conferma', s['Cappello Babbo Natale']['residuo'] == 0 and s['Cappello Babbo Natale']['esaurito'] and s['Vestito Babbo Natale']['varianti'][1]['residuo'] == 2 and s['Gadget omaggio']['residuo'] == 2)
    ck('prodotto esaurito non acquistabile', order(slug, [it('Standard', P('Sei', 'G'))], [L(cap, 1)], email=f'sei{U}@example.com').status_code == 409)
    # ---- prodotti inclusi nella quota ----
    ck('incluso esaurito: iscrizione rifiutata', order(slug, [it('Con cappello', P('Set', 'H'))], email=f'set{U}@example.com').status_code == 409)
    adm.put(f'{API}/race/products/{cap["id"]}', json={'nome': 'Cappello Babbo Natale', 'prezzo': 3, 'disponibilita': 8, 'max_per_ordine': 4, 'per': 'partecipante'})
    ck('incluso con varianti: taglia obbligatoria', order(slug, [it('Con vestito', P('Ott', 'I'))], email=f'ott{U}@example.com').status_code == 422)
    r = order(slug, [it('Con vestito', P('Ott', 'I'), inclusi=[{ves['id']: VL}]), it('Con cappello', P('Nov', 'L'))], email=f'ott{U}@example.com'); oi = r.json()
    ck('quote con inclusi: 20 + 13 = 33, nessun sovrapprezzo', r.status_code == 200 and oi['totale'] == 33, r.text[:200])
    ci = sim(oi['token']).json(); ck('inclusi registrati a prezzo 0 con taglia', [(l['nome'], l['variante'], l['prezzo'], l['incluso']) for l in ci['prodotti']] == [('Vestito Babbo Natale', 'Adulto L', 0, True), ('Cappello Babbo Natale', None, 0, True)], str(ci['prodotti']))
    ck('inclusi scalano la disponibilità', S()['Cappello Babbo Natale']['impegnati'] == 6)
    # ---- prodotto gratuito, ordine gratuito ----
    adm.put(f'{API}/race/events/{rid}', json={'quote': list(Q.values()) + [{'nome': 'Gratis', 'percorso_id': pid, 'fasce': [{'prezzo': 0}]}]}); Q.update({q['nome']: q for q in adm.get(f'{API}/race/events/{rid}').json()['quote']})
    r = order(slug, [it('Gratis', P('Dieci', 'M'))], [L(don, 1)], email=f'dieci{U}@example.com'); ck('iscrizione e prodotto gratuiti: conferma immediata', r.status_code == 200 and r.json()['stato'] == 'confermato' and r.json()['totale'] == 0)
    # ---- acquisti contemporanei: 1 gadget rimasto ----
    def one(i): return order(slug, [it('Gratis', P(f'K{i}', 'Z', f'198{i}-02-0{i + 1}'))], [L(don, 1)], email=f'k{i}{U}@example.com')
    with ThreadPoolExecutor(8) as ex: res = [r.status_code for r in ex.map(one, range(8))]
    ck('acquisti contemporanei: venduto solo il residuo', sorted(res) == [200] + [409] * 7 and S()['Gadget omaggio']['residuo'] == 0, str(res))
    # ---- ordini, consegna, rimborsi ----
    O = lambda **p: adm.get(f'{API}/race/events/{rid}/shop/orders', params=p).json()
    rows = O(); ck('elenco ordini con prodotti', len(rows) == 5 and all(o['consegna'] == 'da_consegnare' for o in rows) and {'numero', 'buyer', 'prodotti', 'pagamento', 'partecipanti'} <= set(rows[0]), str(len(rows)))
    of_ = next(o for o in rows if o['buyer']['email'] == f'fam{U}@example.com')
    ck('ordine famiglia: partecipanti associati, varianti, importi', len(of_['partecipanti']) == 4 and of_['totale_prodotti'] == 30 and of_['pagamento'] == 'pagato' and sum(1 for l in of_['prodotti'] if l['partecipante']) == 6)
    ck('ricerca consegna: per cognome', [o['id'] for o in O(ritiro=True, q='Fam' + U)] == [of_['id']])
    ck('ricerca consegna: nome e cognome', [o['id'] for o in O(ritiro=True, q=f'Mamma Fam{U}')] == [of_['id']])
    ck('ricerca consegna: codice iscrizione e numero ordine', [o['id'] for o in O(ritiro=True, q=of_['partecipanti'][0]['numero'])] == [of_['id']] and [o['id'] for o in O(ritiro=True, q=of_['numero'])] == [of_['id']])
    ck('ricerca consegna: QR Code dell\'iscrizione', [o['id'] for o in O(ritiro=True, q=f'https://x.it/iscrizioni/ordine/{of["token"]}')] == [of_['id']])
    reg = db.race_registrations.find_one({'order_id': of_['id']}); db.race_registrations.update_one({'id': reg['id']}, {'$set': {'pettorale': 4321}})
    ck('ricerca consegna: numero di pettorale', [o['id'] for o in O(ritiro=True, q='4321')] == [of_['id']])
    ck('ricerca consegna vuota: nessun elenco', O(ritiro=True) == [])
    DV = lambda oid, rows_: adm.post(f'{API}/race/shop/orders/{oid}/delivery', json={'righe': rows_})
    l0, l1 = of_['prodotti'][0], of_['prodotti'][4]
    r = DV(of_['id'], [{'id': l0['id'], 'consegnati': 1, 'prima': 0}]); ck('consegna parziale', r.status_code == 200 and r.json()['consegna'] == 'parziale')
    ck('consegna duplicata bloccata', DV(of_['id'], [{'id': l0['id'], 'consegnati': 1, 'prima': 0}]).status_code == 409)
    ck('consegna oltre il venduto rifiutata', DV(of_['id'], [{'id': l0['id'], 'consegnati': 2, 'prima': 1}]).status_code == 422)
    r = DV(of_['id'], [{'id': l['id'], 'consegnati': l['quantita'], 'prima': 0} for l in of_['prodotti'][1:]]); ck('consegna completa', r.status_code == 200 and r.json()['consegna'] == 'consegnato')
    ck('filtro stato consegna', len(O(consegna='consegnato')) == 1 and len(O(consegna='da_consegnare')) == 4)
    o1_ = next(o for o in O() if o['buyer']['email'] == f'rita{U}@example.com'); pl = next(l for l in o1_['prodotti'] if l['nome'] == 'Pasta party'); cl = next(l for l in o1_['prodotti'] if l['nome'].startswith('Cappello'))
    RF = lambda oid, rows_, **kw: adm.post(f'{API}/race/shop/orders/{oid}/refund', json={'righe': rows_, **kw})
    before = S()['Cappello Babbo Natale']['impegnati']
    r = RF(o1_['id'], [{'id': pl['id'], 'quantita': 1}], motivo='Rinuncia'); ck('rimborso parziale', r.status_code == 200 and r.json()['rimborsato'] == 7 and r.json()['pagamento'] == 'rimborsato_parziale' and r.json()['totale_prodotti'] == 10, r.text[:200])
    ck('rimborso oltre la quantità rifiutato', RF(o1_['id'], [{'id': pl['id'], 'quantita': 2}]).status_code == 409)
    r = RF(o1_['id'], [{'id': pl['id'], 'quantita': 1}, {'id': cl['id'], 'quantita': 1}]); ck('rimborso totale dei prodotti: consegna annullata', r.status_code == 200 and r.json()['consegna'] == 'annullato' and r.json()['rimborsato'] == 17)
    ck('disponibilità ripristinata', S()['Cappello Babbo Natale']['impegnati'] == before - 1)
    od = db.race_orders.find_one({'id': o1_['id']}); ck('rimborso registrato per Stripe Connect (simulato)', len(od['rimborsi']) == 2 and od['rimborsi'][0]['esecuzione'] == 'simulato' and od['rimborsi'][0]['provider_ref'] is None)
    ck('prodotti consegnati non rimborsabili', RF(of_['id'], [{'id': l0['id'], 'quantita': 1}]).status_code == 409)
    r = RF(of_['id'], [{'id': l1['id'], 'quantita': 1}], ripristina=False); ck('rimborso senza ripristino rifiutato se consegnato', r.status_code == 409)
    ck('prodotto venduto non eliminabile', adm.delete(f'{API}/race/products/{pasta["id"]}').status_code == 409)
    ck('variante venduta non eliminabile', adm.put(f'{API}/race/products/{ves["id"]}', json={'nome': 'Vestito Babbo Natale', 'prezzo': 10, 'varianti': [{'id': VL, 'nome': 'Adulto L'}]}).status_code == 409)
    # ---- riepilogo ed esportazioni ----
    sm = adm.get(f'{API}/race/events/{rid}/shop/summary').json(); t = sm['totali']
    ck('riepilogo: venduti, incassi, consegne', t['venduti'] == 11 and t['incasso_prodotti'] == 30 and t['incasso_servizi'] == 0 and t['consegnati'] == 7 and t['da_consegnare'] == 4, str(t))
    ck('riepilogo: vendite per variante ed esauriti', any(v['variante'] == 'Adulto L' and v['inclusi'] == 1 for v in sm['vendite']) and 'Gadget omaggio' in sm['esauriti'])
    r = adm.get(f'{API}/race/events/{rid}/shop/export', params={'tipo': 'ordini', 'formato': 'csv'}); rows = list(csv.reader(io.StringIO(r.content.decode('utf-8-sig')), delimiter=';'))
    ck('CSV ordini', r.status_code == 200 and rows[0][:4] == ['Numero ordine', 'Acquirente', 'Email', 'Partecipante'] and len(rows) == 1 + sum(len(o['prodotti']) for o in O()) and any(x_[4] == '4321' for x_ in rows))
    r = adm.get(f'{API}/race/events/{rid}/shop/export', params={'tipo': 'quantita', 'formato': 'xlsx'}); xr = list(load_workbook(io.BytesIO(r.content)).active.iter_rows(values_only=True))
    ck('Excel quantità complessive', r.status_code == 200 and xr[0][0] == 'Prodotto' and len(xr) == 1 + len(sm['vendite']))
    # ---- annullamento/pagina partecipante ----
    pg = requests.get(f'{API}/public/race/orders/{of["token"]}').json(); ck('pagina partecipante: prodotti e totali', len(pg['prodotti']) == 7 and pg['totali']['totale'] == 70 and 'product_id' not in str(pg['prodotti']))
    # ---- commissioni Super Admin ----
    ck('commissioni: riservate al Super Admin', adm.get(f'{API}/platform/race/fees').status_code == 403)
    old = sa.get(f'{API}/platform/race/fees').json(); r = sa.put(f'{API}/platform/race/fees', json={'iscrizioni': {'percentuale': 5, 'fisso': 0.5}, 'prodotti': {'percentuale': 10}})
    ck('commissioni separate per iscrizioni e prodotti', r.status_code == 200 and r.json()['prodotti']['percentuale'] == 10)
    r = order(slug, [it('Standard', P('Fee', 'N'))], [L(pasta, 1)], email=f'fee{U}@example.com'); od = db.race_orders.find_one({'token': r.json()['token']})
    ck('commissioni previste calcolate senza modificare il totale', od['pagamento']['commissioni_previste'] == {'iscrizioni': 1.0, 'prodotti': 0.7} and od['totale'] == 17, str(od['pagamento'].get('commissioni_previste')))
    ck('ordine in attesa non consegnabile', adm.post(f'{API}/race/shop/orders/{od["id"]}/delivery', json={'righe': [{'id': od['prodotti'][0]['id'], 'consegnati': 1, 'prima': 0}]}).status_code == 409)
    sa.put(f'{API}/platform/race/fees', json=old)
    # ---- duplicazione evento ----
    d1 = adm.post(f'{API}/race/events/{rid}/duplicate', params={'prodotti': 'true'}).json(); pr = adm.get(f'{API}/race/events/{d1["id"]}/products').json()
    ck('duplica evento con catalogo: 6 prodotti, nessuna vendita', len(pr) == 6 and all(p_['impegnati'] == 0 for p_ in pr) and not adm.get(f'{API}/race/events/{d1["id"]}/shop/orders').json())
    ck('quote duplicate puntano ai nuovi prodotti', next(q for q in d1['quote'] if q['nome'] == 'Con cappello')['inclusi'] == [next(p_['id'] for p_ in pr if p_['nome'].startswith('Cappello'))])
    d2 = adm.post(f'{API}/race/events/{rid}/duplicate').json(); ck('duplica evento senza catalogo', adm.get(f'{API}/race/events/{d2["id"]}/products').json() == [] and all(not q['inclusi'] for q in d2['quote']))
    # ---- permessi e separazione ----
    for who in ('hosptest.gb@example.com', 'hosptest.verdi@example.com'):
        u = login(who); ck(f'{who.split("@")[0]}: accesso negato', all(c == 403 for c in (u.get(f'{API}/race/events/{rid}/products').status_code, u.post(f'{API}/race/events/{rid}/products', json={'nome': 'x'}).status_code,
            u.get(f'{API}/race/events/{rid}/shop/orders').status_code, u.post(f'{API}/race/shop/orders/{of_["id"]}/delivery', json={'righe': [{'id': l0['id'], 'consegnati': 0, 'prima': 1}]}).status_code, u.get(f'{API}/race/events/{rid}/shop/export').status_code)))
    ck('senza accesso: 401', requests.get(f'{API}/race/events/{rid}/products').status_code == 401)
    demo = db.race_events.find_one({'demo': True}); dord = db.race_orders.find_one({'race_id': demo['id']})
    ck('altra organizzazione: non raggiungibile', all(c == 404 for c in (adm.get(f'{API}/race/events/{demo["id"]}/products').status_code, adm.post(f'{API}/race/events/{demo["id"]}/products', json={'nome': 'x'}).status_code,
        adm.get(f'{API}/race/events/{demo["id"]}/shop/orders').status_code, adm.get(f'{API}/race/events/{demo["id"]}/shop/summary').status_code, adm.post(f'{API}/race/shop/orders/{dord["id"]}/refund', json={'righe': [{'id': 'x', 'quantita': 1}]}).status_code)))
    for e in (d1, d2):
        db.race_products.delete_many({'race_id': e['id']}); db.events.delete_one({'id': e['event_id']}); db.race_events.delete_one({'id': e['id']})
    cleanup()

def test_off():
    """Con RACE_PAYMENTS_MODE=off (produzione): nessun acquisto a pagamento."""
    sa = login('manara.michele.pro@gmail.com', 'CrmEvent2026!'); adm = login('hosptest.admin@example.com')
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True}); cleanup()
    x = setup(adm); rid, slug, pid = x['id'], x['slug'], x['percorsi'][0]['id']
    adm.put(f'{API}/race/events/{rid}', json={'quote': [{'nome': 'Gratis', 'percorso_id': pid, 'fasce': [{'prezzo': 0}]}]}); q = adm.get(f'{API}/race/events/{rid}').json()['quote'][0]
    free = adm.post(f'{API}/race/events/{rid}/products', json={'nome': 'Omaggio'}).json(); paid = adm.post(f'{API}/race/events/{rid}/products', json={'nome': 'Felpa', 'prezzo': 30}).json()
    vp = adm.post(f'{API}/race/events/{rid}/products', json={'nome': 'Maglia', 'varianti': [{'nome': 'S', 'prezzo': 5}]}).json()
    ck('pubblicazione gratuita', adm.post(f'{API}/race/events/{rid}/stato', json={'stato': 'pubblicato'}).status_code == 200)
    ck('prodotti a pagamento nascosti al pubblico', [p['nome'] for p in pub(slug)['prodotti']] == ['Omaggio'])
    it = {'quota_id': q['id'], 'partecipanti': [P('Off', 'A')]}
    ck('acquisto a pagamento rifiutato dal backend', order(slug, [it], [{'product_id': paid['id'], 'quantita': 1}]).status_code == 409 and order(slug, [it], [{'product_id': vp['id'], 'quantita': 1, 'variante_id': vp['varianti'][0]['id']}]).status_code == 409)
    r = order(slug, [it], [{'product_id': free['id'], 'quantita': 1}]); ck('prodotto gratuito consentito', r.status_code == 200 and r.json()['stato'] == 'confermato')
    cleanup()

if __name__ == '__main__':
    (test_off if sys.argv[1:] == ['off'] else test_sim)()
    print(f'RISULTATO: {sum(R)}/{len(R)} PASS')
