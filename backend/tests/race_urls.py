"""Event Race/Web — indirizzi pubblici gerarchici, dati condivisi con il sito, anteprime delle bozze, percorsi con GPX. Solo org di test."""
import time, requests
from pymongo import MongoClient
from dotenv import dotenv_values
env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
BASE = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL']; API = BASE + '/api'
ORG, ORG2 = 'org_hosptest', 'org_hosptest2'; R = []; U = str(int(time.time()))[-6:]
def ck(name, cond, extra=''):
    R.append(bool(cond)); print(('PASS' if cond else 'FAIL'), name, extra if not cond else '')
def login(email, pw='HospTest2026!'):
    s = requests.Session(); r = s.post(API + '/auth/login', json={'email': email, 'password': pw}); assert r.status_code == 200, r.text; return s
def gpx(n=50, ele=True):
    pts = ''.join(f'<trkpt lat="{44.85 + i * 0.0009:.5f}" lon="{10.17 + i * 0.0004:.5f}">' + (f'<ele>{60 + (i % 10) * 3}</ele>' if ele else '') + '</trkpt>' for i in range(n))
    return f'<?xml version="1.0"?><gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>{pts}</trkseg></trk></gpx>'.encode()
def cleanup():
    for o in (ORG, ORG2):
        for x in db.race_events.find({'org_id': o, 'slug': {'$regex': '^url-test'}}):
            db.eventmap_tracks.delete_many({'org_id': o, 'event_id': x['event_id']}); db.race_orders.delete_many({'race_id': x['id']}); db.race_registrations.delete_many({'race_id': x['id']})
            db.events.delete_one({'id': x['event_id'], 'origine': 'race'}); db.race_events.delete_one({'id': x['id']})
def main():
    sa = login('manara.michele.pro@gmail.com', 'CrmEvent2026!'); a1 = login('hosptest.admin@example.com'); a2 = login('hosptest.admin2@example.com')
    keep = {o: (db.organizations.find_one({'id': o}) or {}).get('sito') for o in (ORG, ORG2)}; svc = list(db.org_services.find({'org_id': {'$in': [ORG, ORG2]}, 'service': {'$in': ['web', 'race']}}, {'_id': 0}))
    cleanup()
    for o in (ORG, ORG2):
        sa.put(f'{API}/platform/services/{o}/race', json={'stato': 'attivo'}); sa.put(f'{API}/platform/services/{o}/web', json={'stato': 'attivo' if o == ORG else 'nascosto'})
    S1, S2 = 'urluno' + U, 'urldue' + U
    a1.put(f'{API}/race/identity', json={'slug': S1, 'dati': {}}); a2.put(f'{API}/race/identity', json={'slug': S2, 'dati': {}})
    x1 = a1.post(API + '/race/events', json={'nome': 'Url Test'}).json(); x2 = a2.post(API + '/race/events', json={'nome': 'Url Test'}).json()
    # ---- indirizzi
    ck('stesso slug evento in due organizzazioni, senza conflitti', x1['slug'] == x2['slug'] == 'url-test')
    ck('indirizzi generati: /{org}/{evento} e /{org}/{evento}/iscrizioni', x1['links']['evento'] == f'{BASE}/{S1}/url-test' and x1['public_url'] == f'{BASE}/{S1}/url-test/iscrizioni' and x2['public_url'] == f'{BASE}/{S2}/url-test/iscrizioni', str(x1['links']))
    ck('secondo evento con lo stesso nome nella stessa org: slug diverso', a1.post(API + '/race/events', json={'nome': 'Url Test'}).json()['slug'].startswith('url-test-'))
    ck('nome riservato non diventa indirizzo', not a1.post(API + '/race/events', json={'nome': 'Iscrizioni'}).json()['slug'] == 'iscrizioni')
    db.race_events.delete_many({'org_id': ORG, 'slug': {'$in': ['evento-iscrizioni']}}); db.events.delete_many({'org_id': ORG, 'nome': 'Iscrizioni', 'origine': 'race'})
    qr = a1.get(f'{API}/race/events/{x1["id"]}/qr.png'); ck('QR Code generato', qr.status_code == 200 and qr.content[:4] == b'\x89PNG')
    try:
        from pyzbar.pyzbar import decode; from PIL import Image; import io
        ck('QR Code: contiene il nuovo indirizzo', decode(Image.open(io.BytesIO(qr.content)))[0].data.decode() == x1['public_url'])
    except Exception:
        pass
    # ---- anteprima delle bozze
    P = lambda path, **p: requests.get(f'{API}/public/site/{path}', params=p); tok = x1['preview_token']
    ck('bozza: pagine pubbliche non raggiungibili', P(f'{S1}/url-test').status_code == 404 and requests.get(f'{API}/public/race/id/{x1["id"]}').status_code == 404 and requests.get(f'{API}/public/race/url-test').status_code == 404)
    ck('bozza: codice di anteprima sbagliato rifiutato', P(f'{S1}/url-test', anteprima='x').status_code == 404 and requests.get(f'{API}/public/race/id/{x1["id"]}', params={'anteprima': 'x'}).status_code == 404)
    a1.put(f'{API}/race/events/{x1["id"]}', json={'evento': {'data_inizio': '2027-09-12', 'citta': 'Parma'}, 'colore': '#1d4ed8', 'colore2': '#0b1b3f', 'sottotitolo': 'Slogan di prova', 'descrizione': 'Descrizione condivisa', 'cover_url': '/api/files/cover-test'})
    pv = P(f'{S1}/url-test', anteprima=tok); d = pv.json() if pv.status_code == 200 else {}
    ck('anteprima sito evento in bozza con i dati salvati', d.get('anteprima') and d['noindex'] and d['grafica']['colore'] == '#1d4ed8' and d['grafica']['titolo'] == 'Url Test' and d['grafica']['sottotitolo'] == 'Slogan di prova' and d['grafica']['hero_url'] == '/api/files/cover-test' and d['race']['evento']['data_inizio'] == '2027-09-12', pv.text[:300])
    ck('anteprima: la presentazione usa la descrizione di Event Race', next(z for z in d['sezioni'] if z['tipo'] == 'presentazione')['dati']['testo'] == 'Descrizione condivisa')
    pr = requests.get(f'{API}/public/race/id/{x1["id"]}', params={'anteprima': tok}).json()
    ck('anteprima pagina iscrizioni: stessi dati, iscrizioni bloccate', pr.get('anteprima') and pr['aperte'] is True and pr['sito']['colore'] == '#1d4ed8' and pr['sito']['cover_url'] == '/api/files/cover-test')
    body = {'buyer': {'nome': 'A', 'cognome': 'B', 'email': 'a@example.com'}, 'items': [{'quota_id': x1['quote'][0]['id'], 'partecipanti': [{'nome': 'A', 'cognome': 'B', 'data_nascita': '1990-01-01', 'email': 'a@example.com', 'cellulare': '3331112222'}]}], 'consents': {'privacy': True, 'regolamento': True}}
    ck('anteprima: nessuna iscrizione possibile su evento in bozza', requests.post(f'{API}/public/race/id/{x1["id"]}/orders', json=body).status_code == 404)
    ot = a1.get(f'{API}/race/identity').json()['preview_token']
    ck('anteprima sito organizzatore non pubblicato', P(S1, anteprima=ot).json()['home_attiva'] is True and P(S1).json()['home_attiva'] is False and P(S1, anteprima='x').json()['home_attiva'] is False)
    ck('anteprima solo Event Race: pagina essenziale', P(f'{S2}/url-test', anteprima=x2['preview_token']).json().get('essenziale') is True)
    # ---- dati condivisi Event Race → Event Web
    v = a1.get(f'{API}/race/events/{x1["id"]}/site').json()
    ck('editor sito: valori condivisi separati dalle personalizzazioni', v['contenuto']['grafica']['colore'] == '' and v['condiviso']['colore'] == '#1d4ed8' and v['links']['evento'].endswith(f'/{S1}/url-test'))
    a1.put(f'{API}/race/events/{x1["id"]}/site', json={'slug': 'urlsito', 'contenuto': v['contenuto']}); a1.post(f'{API}/race/events/{x1["id"]}/site/stato', json={'azione': 'pubblica'}); a1.post(f'{API}/race/events/{x1["id"]}/stato', json={'stato': 'pubblicato'})
    a1.put(f'{API}/race/events/{x1["id"]}', json={'colore': '#059669', 'evento': {'data_inizio': '2027-10-03', 'nome': 'Url Test Nuovo'}}); d = P(f'{S1}/urlsito').json()
    ck('modifica in Event Race subito visibile sul sito pubblicato (colore, data, nome)', d['grafica']['colore'] == '#059669' and d['race']['evento']['data_inizio'] == '2027-10-03' and d['grafica']['titolo'] == 'Url Test Nuovo' and d['grafica']['personalizzati'] == [], str(d['grafica']))
    c = v['contenuto']; c['grafica']['colore'] = '#aa0000'; a1.put(f'{API}/race/events/{x1["id"]}/site', json={'contenuto': c}); a1.post(f'{API}/race/events/{x1["id"]}/site/stato', json={'azione': 'pubblica'})
    d = P(f'{S1}/urlsito').json(); br = requests.get(f'{API}/public/race/id/{x1["id"]}').json()
    ck('personalizzazione del solo sito indicata; ripristino torna al valore condiviso', d['grafica']['colore'] == '#aa0000' and d['grafica']['personalizzati'] == ['colore'] and br['sito']['colore'] == '#aa0000')
    c['grafica']['colore'] = '#059669'; ck('valore uguale a Event Race = condiviso', a1.put(f'{API}/race/events/{x1["id"]}/site', json={'contenuto': c}).json()['contenuto']['grafica']['colore'] == '')
    # ---- reindirizzamenti e indirizzo canonico
    full = a1.get(f'{API}/race/events/{x1["id"]}').json()
    ck('indirizzo aggiornato dopo la scelta in Event Web', full['public_url'] == f'{BASE}/{S1}/urlsito/iscrizioni')
    ck('indirizzo iniziale dell\'evento → nuovo', P(f'{S1}/url-test').json() == {'redirect': f'/{S1}/urlsito'})
    lg = requests.get(f'{API}/public/race/url-test').json()
    ck('vecchio /iscrizioni/{slug}: univoco, porta alla prima organizzazione', lg['race_id'] == x1['id'] and lg['links']['path_iscrizioni'] == f'/{S1}/urlsito/iscrizioni')
    ck('sito e JSON-LD: indirizzi canonici', d['canonical'] == f'{BASE}/{S1}/urlsito' and d['json_ld']['url'] == d['canonical'] and d['race_id'] == x1['id'])
    o = requests.post(f'{API}/public/race/id/{x1["id"]}/orders', json=body); od = requests.get(f'{API}/public/race/orders/{o.json()["token"]}').json() if o.status_code == 200 else {}
    ck('iscrizione per identificativo evento; pagina ordine sotto /{org}/{evento}/iscrizioni', o.status_code == 200 and od['links']['path_iscrizioni'] == f'/{S1}/urlsito/iscrizioni' and od['sito']['colore'], o.text[:300])
    ck('organizzazione diversa, stesso slug: iscrizione separata', requests.get(f'{API}/public/race/id/{x2["id"]}').status_code == 404 and a2.get(f'{API}/race/events/{x1["id"]}').status_code == 404)
    # ---- percorsi: campi, collegamenti, GPX
    pid = x1['percorsi'][0]['id']
    r = a1.put(f'{API}/race/events/{x1["id"]}', json={'percorsi': [{'id': pid, 'nome': 'Dieci', 'distanza_km': 10, 'descrizione': 'Bello', 'tipologia': 'Trail', 'luogo_partenza': 'Piazza', 'tempo_max': '2 ore', 'dislivello_neg_m': 40, 'alt_min_m': 50, 'alt_max_m': 90, 'terreno': 'Sterrato',
        'immagine_url': '/api/files/img1', 'profilo_url': 'javascript:alert(1)', 'link': [{'tipo': 'komoot', 'url': 'https://www.komoot.com/tour/1'}, {'tipo': 'strava', 'url': 'javascript:alert(1)'}, {'tipo': 'boh', 'url': 'https://example.com/p'}]}, {'nome': 'Semplice'}]})
    p = r.json()['percorsi'][0] if r.status_code == 200 else {}
    ck('percorso: campi facoltativi salvati, indirizzi non sicuri scartati', p.get('tipologia') == 'Trail' and p['immagine_url'] == '/api/files/img1' and p['profilo_url'] is None and [k['tipo'] for k in p['link']] == ['komoot', 'altro'] and r.json()['percorsi'][1]['distanza_km'] is None, r.text[:300])
    ck('altitudine massima < minima rifiutata', a1.put(f'{API}/race/events/{x1["id"]}', json={'percorsi': [{'id': pid, 'nome': 'Dieci', 'alt_min_m': 90, 'alt_max_m': 50}]}).status_code == 422)
    G = lambda s, f, name='t.gpx': s.post(f'{API}/race/events/{x1["id"]}/percorsi/{pid}/gpx', files={'file': (name, f, 'application/gpx+xml')})
    ck('GPX non valido rifiutato', G(a1, b'<gpx></gpx>').status_code == 400 and G(a1, b'non xml').status_code == 400 and G(a1, gpx(), 't.txt').status_code == 400 and G(a1, b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]>' + gpx()).status_code == 400)
    ck('GPX: altra organizzazione non può caricare', G(a2, gpx()).status_code == 404 and requests.post(f'{API}/race/events/{x1["id"]}/percorsi/{pid}/gpx', files={'file': ('t.gpx', gpx())}).status_code == 401)
    up = G(a1, gpx()); g = next(q for q in up.json()['percorsi'] if q['id'] == pid)['gpx'] if up.status_code == 200 else {}
    ck('GPX caricato: distanza e dislivello calcolati, distanza ufficiale invariata', up.status_code == 200 and 4 < g['distanza_km'] < 6 and g['ha_altimetria'] and g['dislivello_pos'] > 0 and up.json()['percorsi'][0]['distanza_km'] == 10, up.text[:300])
    t = requests.get(f'{API}/public/race/track/{g["id"]}'); dl = requests.get(f'{API}/public/race/track/{g["id"]}/gpx')
    ck('tracciato pubblico: punti, profilo altimetrico, download', t.status_code == 200 and len(t.json()['punti']) >= 2 and len(t.json()['profilo']) == 200 and dl.status_code == 200 and b'<trkpt' in dl.content and 'attachment' in dl.headers['content-disposition'])
    ck('pagina pubblica: percorso con GPX e campi; valori vuoti assenti', (pp := requests.get(f'{API}/public/race/id/{x1["id"]}').json()['percorsi'])[0]['gpx']['id'] == g['id'] and pp[0]['terreno'] == 'Sterrato' and pp[1]['gpx'] is None and pp[1]['dislivello_m'] is None)
    n = db.eventmap_tracks.count_documents({'org_id': ORG, 'event_id': x1['event_id']}); G(a1, gpx())
    ck('stesso file ricaricato: nessun duplicato (archivio condiviso con Event Map)', db.eventmap_tracks.count_documents({'org_id': ORG, 'event_id': x1['event_id']}) == n == 1 and db.eventmap_tracks.find_one({'id': g['id']})['origine'] == 'event_race')
    ck('GPX senza quote: accettato, senza profilo', (g2 := next(q for q in G(a1, gpx(30, False)).json()['percorsi'] if q['id'] == pid)['gpx'])['ha_altimetria'] is False and requests.get(f'{API}/public/race/track/{g2["id"]}').json()['profilo'] is None)
    ck('tracciato sostituito: il vecchio non è più pubblico ma resta in archivio', requests.get(f'{API}/public/race/track/{g["id"]}').status_code == 404 and len(a1.get(f'{API}/race/events/{x1["id"]}/tracks').json()) == 2)
    lk = a1.put(f'{API}/race/events/{x1["id"]}/percorsi/{pid}/track', json={'track_id': g['id']})
    ck('collegamento di un tracciato già presente (Event Map)', lk.status_code == 200 and lk.json()['percorsi'][0]['gpx']['id'] == g['id'] and a2.put(f'{API}/race/events/{x2["id"]}/percorsi/{x2["percorsi"][0]["id"]}/track', json={'track_id': g['id']}).status_code == 404)
    a1.put(f'{API}/race/events/{x1["id"]}', json={'percorsi': [{'id': pid, 'nome': 'Dieci bis', 'distanza_km': 10}]})
    ck('salvando i percorsi il tracciato resta collegato', a1.get(f'{API}/race/events/{x1["id"]}').json()['percorsi'][0]['gpx']['id'] == g['id'])
    un = a1.delete(f'{API}/race/events/{x1["id"]}/percorsi/{pid}/gpx')
    ck('tracciato rimosso dal percorso: file conservato in archivio', un.status_code == 200 and un.json()['percorsi'][0]['gpx'] is None and db.eventmap_tracks.count_documents({'id': g['id']}) == 1 and requests.get(f'{API}/public/race/track/{g["id"]}').status_code == 404)
    fl = a1.get(f'{API}/race/events/{x1["id"]}').json()
    ck('indicatore di completamento', 0 < fl['completamento']['percento'] <= 100 and 'Logo' in fl['completamento']['mancanti'])
    # ---- ripristino
    cleanup(); db.org_services.delete_many({'org_id': {'$in': [ORG, ORG2]}, 'service': {'$in': ['web', 'race']}})
    if svc: db.org_services.insert_many(svc)
    for o in (ORG, ORG2):
        db.race_slug_history.delete_many({'org_id': o, 'old': {'$regex': '^url'}})
        db.organizations.update_one({'id': o}, {'$set': {'sito': keep[o]}} if keep[o] else {'$unset': {'sito': ''}})
    print(f'RISULTATO: {sum(R)}/{len(R)} PASS')
if __name__ == '__main__':
    main()
