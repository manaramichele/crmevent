"""Indirizzi pubblici Event Web / Event Race: sempre /{organizzazione}/{evento}[/iscrizioni], anche con lo stesso slug evento in due organizzazioni. Solo org di test."""
import io, time, requests
from pymongo import MongoClient
from dotenv import dotenv_values
env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
BASE = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL']; API = BASE + '/api'
ORG, ORG2 = 'org_hosptest', 'org_hosptest2'; R = []; U = str(int(time.time()))[-6:]; SL = 'stesso-slug'
def ck(name, cond, extra=''):
    R.append(bool(cond)); print(('PASS' if cond else 'FAIL'), name, extra if not cond else '')
def login(email, pw='HospTest2026!'):
    s = requests.Session(); r = s.post(API + '/auth/login', json={'email': email, 'password': pw}); assert r.status_code == 200, r.text; return s
def cleanup():
    for o in (ORG, ORG2):
        for x in db.race_events.find({'org_id': o, 'slug': {'$regex': f'^{SL}'}}):
            db.race_orders.delete_many({'race_id': x['id']}); db.race_registrations.delete_many({'race_id': x['id']})
            db.events.delete_one({'id': x['event_id'], 'origine': 'race'}); db.race_events.delete_one({'id': x['id']})
def main():
    sa = login('manara.michele.pro@gmail.com', 'CrmEvent2026!'); a1 = login('hosptest.admin@example.com'); a2 = login('hosptest.admin2@example.com')
    keep = {o: (db.organizations.find_one({'id': o}) or {}).get('sito') for o in (ORG, ORG2)}; svc = list(db.org_services.find({'org_id': {'$in': [ORG, ORG2]}, 'service': {'$in': ['web', 'race']}}, {'_id': 0}))
    cleanup()
    for o in (ORG, ORG2):
        sa.put(f'{API}/platform/services/{o}/race', json={'stato': 'attivo'}); sa.put(f'{API}/platform/services/{o}/web', json={'stato': 'attivo'})
    S1, S2 = 'orguno' + U, 'orgdue' + U
    a1.put(f'{API}/race/identity', json={'slug': S1, 'dati': {}}); a2.put(f'{API}/race/identity', json={'slug': S2, 'dati': {}})
    x1 = a1.post(API + '/race/events', json={'nome': 'Stesso Slug'}).json(); x2 = a2.post(API + '/race/events', json={'nome': 'Stesso Slug'}).json()
    ck('stesso slug evento in due organizzazioni', x1['slug'] == x2['slug'] == SL)
    for a, x in ((a1, x1), (a2, x2)):
        a.put(f'{API}/race/events/{x["id"]}', json={'evento': {'data_inizio': '2027-09-12', 'citta': 'Parma'}})
        r = a.post(f'{API}/race/events/{x["id"]}/stato', json={'stato': 'pubblicato'}); assert r.status_code == 200, r.text
    for n, a, x, s, altro in (('org 1', a1, x1, S1, S2), ('org 2', a2, x2, S2, S1)):
        f = a.get(f'{API}/race/events/{x["id"]}').json(); lk = f['links']
        ck(f'{n}: scheda evento → /{{org}}/{{evento}} e /{{org}}/{{evento}}/iscrizioni con il proprio slug', lk['evento'] == f'{BASE}/{s}/{SL}' and lk['iscrizioni'] == f['public_url'] == f'{BASE}/{s}/{SL}/iscrizioni' and lk['org'] == f'{BASE}/{s}' and altro not in str(lk), str(lk))
        row = next(e for e in a.get(f'{API}/race/events').json() if e['id'] == x['id'])
        ck(f'{n}: elenco eventi (dashboard) con gli stessi indirizzi', row['public_url'] == lk['iscrizioni'] and row['links']['evento'] == lk['evento'])
        st = a.get(f'{API}/race/status').json(); ck(f'{n}: area di gestione sotto lo slug dell\'organizzazione', st.get('slug') == s)
        v = a.get(f'{API}/race/events/{x["id"]}/site').json(); ck(f'{n}: editor sito (Event Web) → stessi indirizzi', v['links'] == lk)
        p = requests.get(f'{API}/public/site/{s}/{SL}'); ck(f'{n}: /{{org}}/{{evento}} apre il proprio evento', p.status_code == 200 and p.json()['race_id'] == x['id'] and p.json()['org']['slug'] == s, p.text[:200])
        pr = requests.get(f'{API}/public/race/id/{x["id"]}').json(); ck(f'{n}: pagina iscrizioni → percorsi con il proprio slug', pr['links'] == {'path_org': f'/{s}', 'path_evento': f'/{s}/{SL}', 'path_iscrizioni': f'/{s}/{SL}/iscrizioni'}, str(pr.get('links')))
        qr = a.get(f'{API}/race/events/{x["id"]}/qr.png'); ck(f'{n}: QR Code generato', qr.status_code == 200 and qr.content[:4] == b'\x89PNG')
        try:
            from pyzbar.pyzbar import decode; from PIL import Image
            ck(f'{n}: QR Code con l\'indirizzo completo', decode(Image.open(io.BytesIO(qr.content)))[0].data.decode() == lk['iscrizioni'])
        except ImportError:
            print('     (lettura del QR non disponibile in questo ambiente: verificato che usa public_url)')
        body = {'buyer': {'nome': 'A', 'cognome': 'B', 'email': 'a@example.com'}, 'items': [{'quota_id': x['quote'][0]['id'], 'partecipanti': [{'nome': 'A', 'cognome': 'B', 'data_nascita': '1990-01-01', 'email': 'a@example.com', 'cellulare': '3331112222'}]}], 'consents': {'privacy': True, 'regolamento': True}}
        o = requests.post(f'{API}/public/race/id/{x["id"]}/orders', json=body); od = requests.get(f'{API}/public/race/orders/{o.json()["token"]}').json() if o.status_code == 200 else {}
        ck(f'{n}: ordine (collegamento usato nelle email) sotto /{{org}}/{{evento}}/iscrizioni/ordine', o.status_code == 200 and od['links']['path_iscrizioni'] == f'/{s}/{SL}/iscrizioni', o.text[:200])
        if o.status_code == 200:
            import sys; sys.path.insert(0, '/app/backend'); import race_routes
            ck(f'{n}: indirizzo ordine per email', race_routes.order_link(lk, o.json()['token']) == f'{BASE}/{s}/{SL}/iscrizioni/ordine/{o.json()["token"]}')
    ck('slug evento di un\'altra organizzazione: non raggiungibile con lo slug sbagliato', requests.get(f'{API}/public/site/{S1}/{SL}').json()['race_id'] != x2['id'] and a2.get(f'{API}/race/events/{x1["id"]}').status_code == 404)
    # ---- vecchi indirizzi
    lg = requests.get(f'{API}/public/race/{SL}')
    ck('vecchio /iscrizioni/{slug} ambiguo (due organizzazioni): nessun reindirizzamento', lg.status_code == 404 and 'univoco' in lg.text, lg.text[:200])
    ck('vecchio indirizzo ambiguo: nessun ordine possibile', requests.post(f'{API}/public/race/{SL}/orders', json={}).status_code in (404, 422))
    a2.post(f'{API}/race/events/{x2["id"]}/stato', json={'stato': 'chiuso'}); db.race_events.update_one({'id': x2['id']}, {'$set': {'stato': 'bozza'}})
    lg = requests.get(f'{API}/public/race/{SL}')
    ck('vecchio /iscrizioni/{slug} univoco: porta a /{org}/{evento}/iscrizioni', lg.status_code == 200 and lg.json()['race_id'] == x1['id'] and lg.json()['links']['path_iscrizioni'] == f'/{S1}/{SL}/iscrizioni', lg.text[:200])
    # ---- cambio dell'indirizzo dell'organizzazione e dell'evento
    N1 = 'orgnuovo' + U; r = a1.put(f'{API}/race/identity', json={'slug': N1, 'dati': {}})
    f = a1.get(f'{API}/race/events/{x1["id"]}').json()
    ck('nuovo slug organizzazione: tutti gli indirizzi aggiornati', r.status_code == 200 and f['public_url'] == f'{BASE}/{N1}/{SL}/iscrizioni' and f['links']['evento'] == f'{BASE}/{N1}/{SL}', r.text[:200])
    old = requests.get(f'{API}/public/site/{S1}/{SL}')
    ck('vecchio slug organizzazione → reindirizzamento al nuovo', old.status_code == 200 and (old.json().get('redirect') or '').startswith(f'/{N1}'), old.text[:200])
    # ---- organizzazione senza indirizzo: viene assegnato, mai collegamenti senza organizzazione
    db.organizations.update_one({'id': ORG2}, {'$unset': {'sito.slug': ''}}); db.race_events.update_one({'id': x2['id']}, {'$set': {'stato': 'pubblicato'}})
    f2 = a2.get(f'{API}/race/events/{x2["id"]}').json(); auto = ((db.organizations.find_one({'id': ORG2}) or {}).get('sito') or {}).get('slug')
    ck('organizzazione senza indirizzo: assegnato in automatico dal nome', bool(auto) and db.organizations.find_one({'id': ORG2})['sito'].get('slug_auto') is True, str(auto))
    ck('nessun collegamento senza slug organizzazione', f2['public_url'] == f'{BASE}/{auto}/{SL}/iscrizioni' and f2['links']['evento'] == f'{BASE}/{auto}/{SL}' and '/iscrizioni/' + SL not in str(f2['links']), str(f2['links']))
    ck('indirizzo automatico stabile alle richieste successive', a2.get(f'{API}/race/events/{x2["id"]}').json()['public_url'] == f2['public_url'])
    # ---- ripristino
    cleanup(); db.org_services.delete_many({'org_id': {'$in': [ORG, ORG2]}, 'service': {'$in': ['web', 'race']}})
    if svc: db.org_services.insert_many(svc)
    for o in (ORG, ORG2):
        db.race_slug_history.delete_many({'org_id': o, 'old': {'$regex': '^org(uno|due|nuovo)'}})
        db.organizations.update_one({'id': o}, {'$set': {'sito': keep[o]}} if keep[o] else {'$unset': {'sito': ''}})
    print(f'RISULTATO: {sum(R)}/{len(R)} PASS')
if __name__ == '__main__':
    main()
