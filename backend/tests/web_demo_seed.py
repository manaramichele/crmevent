"""Dati dimostrativi Event Web + Event Race: «Atletica Manara ASD DEMO» con sponsor istituzionali e sponsor diversi per evento. Solo dati di prova, ripetibile."""
import uuid, bcrypt, requests
from datetime import datetime, timezone
from pymongo import MongoClient
from dotenv import dotenv_values
env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + '/api'
ORG, UID, EMAIL, PW, SLUG = 'org_webdemo', 'user_webdemo', 'webdemo.admin@example.com', 'WebDemo2026!', 'atleticamanara-demo'
now = datetime.now(timezone.utc).isoformat()


def clean():
    for x in db.race_events.find({'org_id': ORG}):
        db.events.delete_one({'id': x['event_id'], 'org_id': ORG})
    for c in ('race_events', 'sponsor_links', 'companies', 'org_services', 'race_slug_history', 'memberships'):
        db[c].delete_many({'org_id': ORG})
    db.users.delete_one({'user_id': UID}); db.organizations.delete_one({'id': ORG})


def main():
    clean()
    db.organizations.insert_one({'id': ORG, 'nome': 'Atletica Manara ASD DEMO', 'type': 'test', 'status': 'active', 'owner_user_id': UID, 'subscription': {'status': 'test', 'plan': 'crmevent'}, 'created_at': now, 'updated_at': now})
    db.users.insert_one({'user_id': UID, 'email': EMAIL, 'name': 'Demo Admin', 'password_hash': bcrypt.hashpw(PW.encode(), bcrypt.gensalt()).decode(), 'role': 'admin', 'auth_provider': 'password', 'org_id': ORG,
                         'telefono': '+393331112233', 'active': True, 'accepted_terms_at': now, 'created_at': now, 'welcome_demo': 'done'})
    db.memberships.insert_one({'id': uuid.uuid4().hex, 'user_id': UID, 'org_id': ORG, 'role': 'admin_org', 'active': True, 'permissions': {}, 'created_at': now, 'updated_at': now})
    sa = requests.Session(); assert sa.post(API + '/auth/login', json={'email': 'manara.michele.pro@gmail.com', 'password': 'CrmEvent2026!'}).status_code == 200
    a = requests.Session(); assert a.post(API + '/auth/login', json={'email': EMAIL, 'password': PW}).status_code == 200
    for s in ('race', 'web'):
        assert sa.put(f'{API}/platform/services/{ORG}/{s}', json={'stato': 'attivo'}).status_code == 200
    r = a.put(f'{API}/race/identity', json={'slug': SLUG, 'home_attiva': True, 'dati': {'nome_pubblico': 'Atletica Manara ASD DEMO', 'descrizione': 'Associazione sportiva dimostrativa: organizziamo corse su strada per tutti.', 'email': 'info@example.com', 'colore': '#0e7490', 'colore2': '#0f172a'}}); assert r.status_code == 200, r.text
    co = {n: a.post(f'{API}/sponsor-hub/companies', json={'nome': f'Azienda {n}', 'sito_web': f'https://azienda-{n.lower()}.example.com', 'descrizione': 'Azienda dimostrativa'}).json()['id'] for n in 'ABCDEF'}
    link = lambda n, ev, cat, canali: a.post(f'{API}/sponsor-hub/links', json={'company_id': co[n], 'event_id': ev, 'categoria': cat, 'pubblicato': True, 'canali': canali})
    for n in 'AB':
        assert link(n, None, 'partner-istituzionale', ['home_org', 'footer']).status_code == 200
    WEB, ALL = ['home_evento', 'sezione', 'footer'], ['home_evento', 'sezione', 'footer', 'iscrizioni', 'conferma', 'email_conferma']
    plan = {'Manarace 2027': ('manarace2027', '2027-05-16', [('A', 'main-sponsor', ALL + ['hero']), ('C', 'silver-sponsor', WEB), ('D', 'technical-partner', ALL)]),
            'Christmas Run 2027': ('christmasrun2027', '2027-12-19', [('E', 'title-sponsor', ALL + ['hero']), ('A', 'silver-sponsor', WEB), ('F', 'official-partner', ALL)])}
    for nome, (slug, data, sp) in plan.items():
        x = a.post(API + '/race/events', json={'nome': nome}).json()
        a.put(f'{API}/race/events/{x["id"]}', json={'evento': {'data_inizio': data, 'citta': 'Pisa'}})
        for n, cat, canali in sp:
            assert link(n, x['event_id'], cat, canali).status_code == 200
        v = a.get(f'{API}/race/events/{x["id"]}/site').json()
        assert a.put(f'{API}/race/events/{x["id"]}/site', json={'slug': slug, 'contenuto': v['contenuto']}).status_code == 200
        assert a.post(f'{API}/race/events/{x["id"]}/site/stato', json={'azione': 'pubblica'}).status_code == 200
        a.post(f'{API}/race/events/{x["id"]}/stato', json={'stato': 'pubblicato'})
        d = requests.get(f'{API}/public/site/{SLUG}/{slug}').json()
        print(nome, '->', [(p['nome'], p['categoria']) for p in d['sponsor']])
    h = requests.get(f'{API}/public/site/{SLUG}').json()
    print('home ->', [p['nome'] for p in h['sponsor']], [e['slug'] for e in h['eventi']], '| aziende:', db.companies.count_documents({'org_id': ORG}))


if __name__ == '__main__':
    main()
