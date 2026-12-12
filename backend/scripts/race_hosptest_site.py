"""Ripristina i dati di prova dell'organizzazione hosptest dopo i test di regressione: evento «Christmas Run Shop TEST», sito /hosptest/christmasrun2027, due iscritti @example.com."""
import subprocess, sys
sys.path.insert(0, '/app/backend/tests')
import race_shop as t, requests
subprocess.run([sys.executable, '/app/backend/scripts/race_shop_demo.py'], check=True, capture_output=True)
API = t.API; adm = t.login('hosptest.admin@example.com')
adm.put(f'{API}/race/identity', json={'slug': 'hosptest', 'home_attiva': True})
x = [e for e in adm.get(f'{API}/race/events').json() if e['slug'] == 'christmas-run-shop-test'][0]; rid = x['id']
v = adm.get(f'{API}/race/events/{rid}/site').json()
adm.put(f'{API}/race/events/{rid}/site', json={'slug': 'christmasrun2027', 'contenuto': v['contenuto']}); adm.post(f'{API}/race/events/{rid}/site/stato', json={'azione': 'pubblica'})
q = adm.get(f'{API}/race/events/{rid}').json()['quote'][0]
for n, m in (('Luca', 'luca.smoke'), ('Marta', 'marta.smoke')):
    r = requests.post(f'{API}/public/race/christmas-run-shop-test/orders', json={'buyer': {'nome': n, 'cognome': 'Smoke', 'email': m + '@example.com'}, 'items': [{'quota_id': q['id'], 'partecipanti': [{'nome': n, 'cognome': 'Smoke', 'data_nascita': '1990-01-01', 'email': m + '@example.com'}]}], 'prodotti': [],
                                                                                    'consents': {'privacy': True, 'regolamento': True, 'marketing': n == 'Luca'}})
    if r.status_code == 200: t.sim(r.json()['token'])
print('ok', requests.get(f'{API}/public/site/hosptest/christmasrun2027').status_code)
