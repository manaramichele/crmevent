"""Dati dimostrativi «Prodotti e servizi» (solo sviluppo): catalogo nella Christmas Run DEMO e evento di prova in org_hosptest. Idempotente."""
import sys, uuid
from datetime import datetime, timezone
sys.path.insert(0, '/app/backend/tests')
import race_shop as t
now = datetime.now(timezone.utc).isoformat()
CAT = [dict(nome='Cappello Babbo Natale', prezzo=3, descrizione='Il classico cappello rosso, taglia unica.', categoria='Abbigliamento', disponibilita=300, per='partecipante', ritiro='Al ritiro del pettorale'),
       dict(nome='Vestito Babbo Natale', prezzo=10, descrizione='Giacca, pantaloni e cintura.', categoria='Abbigliamento', per='partecipante', ritiro='Al ritiro del pettorale',
            varianti=[dict(nome='Bambino', prezzo=8, disponibilita=60), dict(nome='Adulto S', disponibilita=40), dict(nome='Adulto M', disponibilita=80), dict(nome='Adulto L', disponibilita=80), dict(nome='Adulto XL', disponibilita=40), dict(nome='Adulto XXL', disponibilita=3)]),
       dict(nome='Medaglia personalizzata', prezzo=5, descrizione='Con nome inciso, consegnata al traguardo.', categoria='Ricordi'),
       dict(nome='Pasta party', tipo='servizio', prezzo=7, descrizione='Pranzo dopo la corsa al villaggio gara.', max_per_ordine=10),
       dict(nome='Donazione', tipo='servizio', prezzo=2, descrizione='Sostieni il progetto solidale dell\'evento.')]
def doc(org, rid, i, c):
    return {'tipo': 'prodotto', 'categoria': '', 'descrizione': '', 'immagine_url': None, 'iva': None, 'disponibilita': None, 'max_per_ordine': None, 'vendita_dal': None, 'vendita_al': None, 'percorsi': [], 'attivo': True, 'ritiro': '', 'per': 'ordine',
            **c, 'varianti': [{'id': uuid.uuid4().hex[:8], 'prezzo': None, 'disponibilita': None, **v} for v in c.get('varianti', [])], 'ordine': i, 'id': uuid.uuid4().hex[:12], 'org_id': org, 'race_id': rid, 'created_at': now, 'updated_at': now}
demo = t.db.race_events.find_one({'demo': True})
if demo and not t.db.race_products.count_documents({'race_id': demo['id'], 'deleted_at': None}):
    t.db.race_products.insert_many([doc(demo['org_id'], demo['id'], i, c) for i, c in enumerate(CAT)])
adm = t.login('hosptest.admin@example.com')
for x in t.db.race_events.find({'org_id': t.ORG, 'slug': {'$regex': '^christmas-run-shop-test'}}):
    for c in ('race_registrations', 'race_orders', 'race_locks', 'race_products'): t.db[c].delete_many({'race_id': x['id']})
    t.db.race_counters.delete_many({'_id': {'$regex': '^' + x['id']}}); t.db.events.delete_one({'id': x['event_id'], 'origine': 'race'}); t.db.race_events.delete_one({'id': x['id']})
x = t.setup(adm, 'Christmas Run Shop TEST'); rid, pid = x['id'], x['percorsi'][0]['id']
ids = {}
for c in CAT:
    r = adm.post(f'{t.API}/race/events/{rid}/products', json=c); assert r.status_code == 200, r.text; ids[c['nome']] = r.json()['id']
q0 = adm.get(f'{t.API}/race/events/{rid}').json()['quote'][0]
r = adm.put(f'{t.API}/race/events/{rid}', json={'quote': [{**q0, 'nome': 'Iscrizione standard'}, {'nome': 'Iscrizione con cappello', 'percorso_id': pid, 'fasce': [{'prezzo': 13}], 'inclusi': [ids['Cappello Babbo Natale']]},
    {'nome': 'Iscrizione con vestito completo', 'percorso_id': pid, 'fasce': [{'prezzo': 20}], 'inclusi': [ids['Vestito Babbo Natale']]}]}); assert r.status_code == 200, r.text
assert adm.post(f'{t.API}/race/events/{rid}/stato', json={'stato': 'pubblicato'}).status_code == 200
print(rid, x['slug'])
