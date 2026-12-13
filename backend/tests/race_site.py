"""CRMEvent Race — identità digitale e siti evento: slug, riservati, bozza/pubblicazione, reindirizzamenti, sitemap, permessi, separazione."""
import time, requests
from pymongo import MongoClient
from dotenv import dotenv_values
env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + '/api'
ORG = 'org_hosptest'; R = []; U = str(int(time.time()))[-6:]
def ck(name, cond, extra=''):
    R.append(bool(cond)); print(('PASS' if cond else 'FAIL'), name, extra if not cond else '')
def login(email, pw='HospTest2026!'):
    s = requests.Session(); r = s.post(API + '/auth/login', json={'email': email, 'password': pw}); assert r.status_code == 200, r.text; return s
def cleanup():
    for x in db.race_events.find({'org_id': ORG, 'slug': {'$regex': '^site-test'}}):
        db.events.delete_one({'id': x['event_id'], 'origine': 'race'}); db.race_events.delete_one({'id': x['id']})
    db.sponsor_links.delete_many({'org_id': ORG}); db.companies.delete_many({'org_id': ORG, 'nome': {'$in': ['Main Spa', 'Title Spa', 'Nascosto', 'Scaduto']}})
    db.race_slug_history.delete_many({'org_id': ORG}); db.organizations.update_one({'id': ORG}, {'$unset': {'sito': ''}})
def main():
    sa = login('manara.michele.pro@gmail.com', 'CrmEvent2026!'); adm = login('hosptest.admin@example.com')
    [sa.put(f'{API}/platform/services/{o_}/web', json={'stato': 'attivo'}) for o_ in ['org_hosptest']]
    keep_sito = (db.organizations.find_one({'id': ORG}) or {}).get('sito'); keep_ev = [(x['id'], x['site_slug']) for x in db.race_events.find({'org_id': ORG, 'site_slug': {'$type': 'string'}, 'slug': {'$not': {'$regex': '^site-test'}}})]
    for i_, _ in keep_ev: db.race_events.update_one({'id': i_}, {'$unset': {'site_slug': ''}})
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True}); cleanup()
    demo = db.organizations.find_one({'sito.slug': 'demo'}); dslug = 'demo' if demo else None
    chk = lambda kind, name, rid=None: adm.get(f'{API}/race/slug/check', params={'kind': kind, 'name': name, 'rid': rid}).json()
    # identità
    i = adm.get(f'{API}/race/identity').json(); ck('identità precompilata dall\'anagrafica', i['nome_pubblico'] and i['slug'] is None and i['home_attiva'] is False)
    ck('slug riservati rifiutati', all(chk('org', n)['available'] is False for n in ('admin', 'login', 'api', 'eventi', 'iscrizioni', 'race', 'demo', 'dashboard', 'registrazione', 'impostazioni')))
    ck('slug non validi', all(chk('org', n)['available'] is False for n in ('a', '-ab', 'ab--c', 'Ciao Mondo')))
    if dslug: ck('slug di un\'altra organizzazione non disponibile', adm.put(f'{API}/race/identity', json={'slug': dslug}).status_code in (409, 422))
    ck('homepage senza indirizzo rifiutata', adm.put(f'{API}/race/identity', json={'home_attiva': True}).status_code == 422)
    S1 = 'hosp' + U
    r = adm.put(f'{API}/race/identity', json={'slug': S1, 'home_attiva': True, 'dati': {'descrizione': 'ASD di prova', 'email': 'info@example.com', 'sito_web': 'javascript:alert(1)', 'instagram': 'https://instagram.com/x', 'colore': 'rosso'}})
    ck('identità salvata, link non sicuri scartati', r.status_code == 200 and r.json()['slug'] == S1 and r.json()['sito_web'] == '' and r.json()['instagram'].startswith('https') and r.json()['colore'].startswith('#'), r.text[:200])
    # sito evento
    x = adm.post(API + '/race/events', json={'nome': 'Site Test'}).json(); rid = x['id']
    adm.put(f'{API}/race/events/{rid}', json={'evento': {'data_inizio': '2027-12-19', 'citta': 'Pisa'}})
    v = adm.get(f'{API}/race/events/{rid}/site').json(); c = v['contenuto']
    ck('sito: contenuti predefiniti dall\'evento', v['stato'] == 'bozza' and c['grafica']['titolo'] == '' and v['condiviso']['titolo'] == 'Site Test' and v['links']['iscrizioni'].endswith('/iscrizioni') and len(c['sezioni']) == 16 and v['preview_token'])
    ck('slug evento riservati', all(chk('evento', n, rid)['available'] is False for n in ('eventi', 'iscrizioni', 'contatti')))
    ck('pubblicazione senza indirizzo rifiutata', adm.post(f'{API}/race/events/{rid}/site/stato', json={'azione': 'pubblica'}).status_code == 422)
    c['grafica'].update(sottotitolo='La corsa di Natale', colore='#c8102e', hero_url='javascript:x')
    c['sezioni'][4]['dati'] = {'voci': [{'data': '2027-12-19', 'ora': '09:00', 'titolo': 'Partenza', 'testo': '<script>alert(1)</script>'}]}
    c['sezioni'].append({'tipo': 'custom', 'titolo': 'Charity', 'attiva': True, 'menu': False, 'dati': {'testo': 'Sosteniamo', 'btn_url': 'https://example.org', 'btn_label': 'Dona'}})
    c['sezioni'].append({'tipo': 'hack', 'titolo': 'x', 'attiva': True})
    c['sponsor'] = [{'nome': 'Main Spa', 'categoria': 'Main Sponsor', 'visibile': True, 'url': 'https://example.com', 'posizioni': ['home', 'iscrizioni', 'boh']}, {'nome': 'Title Spa', 'categoria': 'Title Sponsor', 'visibile': True, 'hero': True},
                    {'nome': 'Nascosto', 'categoria': 'Gold Sponsor', 'visibile': False}, {'nome': 'Scaduto', 'categoria': 'Gold Sponsor', 'visibile': True, 'al': '2020-01-01'}]
    c['seo'] = {'titolo': 'Site Test 2027', 'descrizione': 'Corri con noi'}; c['dominio'] = 'https://www.sitetest.it/'
    E1 = 'christmasrun2027'
    r = adm.put(f'{API}/race/events/{rid}/site', json={'slug': E1, 'contenuto': c}); v = r.json()
    ck('bozza salvata e ripulita', r.status_code == 200 and v['slug'] == E1 and v['contenuto']['grafica']['hero_url'] == '' and len(v['contenuto']['sezioni']) == 17 and v['contenuto']['dominio'] == 'www.sitetest.it' and v['contenuto']['sponsor'] == [], r.text[:300])
    for nome, cat, kw in (('Main Spa', 'main-sponsor', {'pubblicato': True, 'canali': ['home_evento', 'sezione', 'iscrizioni']}), ('Title Spa', 'title-sponsor', {'pubblicato': True, 'canali': ['hero', 'sezione']}), ('Nascosto', 'gold-sponsor', {'pubblicato': False}), ('Scaduto', 'gold-sponsor', {'pubblicato': True, 'al': '2020-01-01'})):
        adm.post(f'{API}/sponsor-hub/links', json={'company_id': adm.post(f'{API}/sponsor-hub/companies', json={'nome': nome}).json()['id'], 'event_id': x['event_id'], 'categoria': cat, **kw})
    P = lambda path, **p: requests.get(f'{API}/public/site/{path}', params=p)
    ck('bozza non visibile al pubblico', P(f'{S1}/{E1}').status_code == 404)
    pv = P(f'{S1}/{E1}', anteprima=v['preview_token']); ck('anteprima con codice riservato, non indicizzabile', pv.status_code == 200 and pv.json()['noindex'] is True and P(f'{S1}/{E1}', anteprima='sbagliato').status_code == 404)
    r = adm.post(f'{API}/race/events/{rid}/site/stato', json={'azione': 'pubblica'}); ck('pubblica', r.status_code == 200 and r.json()['stato'] == 'pubblicato' and r.json()['url'].endswith(f'/{S1}/{E1}'), r.text[:200])
    d = P(f'{S1}/{E1}').json()
    ck('sito pubblico: grafica, sezioni attive, iscrizioni non ancora aperte', d['grafica']['sottotitolo'] == 'La corsa di Natale' and d['iscrizioni_stato'] == 'non_aperte' and d['race']['evento']['nome'] == 'Site Test' and d['canonical'].endswith(f'/{S1}/{E1}'))
    ck('sponsor: solo visibili e validi, ordinati per categoria', [p['nome'] for p in d['sponsor']] == ['Title Spa', 'Main Spa'], str([p['nome'] for p in d['sponsor']]))
    ck('testo mai interpretato come codice (resta testo)', d['sezioni'][4]['dati']['voci'][0]['testo'] == '<script>alert(1)</script>' and 'hack' not in [z['tipo'] for z in d['sezioni']])
    ck('nessun dato interno esposto', 'org_id' not in str(d) and 'preview_token' not in str(d) and 'bozza' not in d)
    # modifiche in bozza non alterano il sito pubblicato
    c2 = v['contenuto']; c2['grafica']['sottotitolo'] = 'Nuovo testo'
    v = adm.put(f'{API}/race/events/{rid}/site', json={'contenuto': c2}).json()
    ck('bozza modificata: sito pubblicato invariato', v['modificato'] is True and P(f'{S1}/{E1}').json()['grafica']['sottotitolo'] == 'La corsa di Natale')
    adm.post(f'{API}/race/events/{rid}/site/stato', json={'azione': 'pubblica'}); ck('aggiorna sito', P(f'{S1}/{E1}').json()['grafica']['sottotitolo'] == 'Nuovo testo')
    # iscrizioni aperte + collegamento vecchio link
    adm.post(f'{API}/race/events/{rid}/stato', json={'stato': 'pubblicato'})
    ck('iscrizioni aperte sul sito', P(f'{S1}/{E1}').json()['iscrizioni_stato'] == 'aperte')
    old = requests.get(f'{API}/public/race/{x["slug"]}').json(); ck('vecchio link iscrizioni: indica il nuovo indirizzo', old['canonical_path'] == f'/{S1}/{E1}' and old['sito']['sponsor'][0]['nome'] == 'Main Spa')
    # home organizzazione
    h = P(S1).json(); ck('homepage organizzazione con eventi', h['home_attiva'] and h['org']['slug'] == S1 and next(e for e in h['eventi'] if e['slug'] == E1)['iscrizioni'] == 'aperte')
    sm = requests.get(f'{API}/public/race-sitemap.xml').text; ck('sitemap dinamica', f'/{S1}/{E1}</loc>' in sm and f'/{S1}</loc>' in sm)
    m = requests.get(f'{API}/public/site-meta/{S1}/{E1}').text; ck('meta per condivisione: titolo SEO, Open Graph, Schema.org', '<title>Site Test 2027</title>' in m and 'og:title' in m and 'SportsEvent' in m and 'rel="canonical"' in m)
    # cambio slug → reindirizzamenti
    E2 = 'xmasrun27'; adm.put(f'{API}/race/events/{rid}/site', json={'slug': E2, 'contenuto': c2})
    ck('cambio slug evento: vecchio indirizzo reindirizza', P(f'{S1}/{E1}').json().get('redirect') == f'/{S1}/{E2}' and P(f'{S1}/{E2}').status_code == 200)
    S2 = 'hospnew' + U; adm.put(f'{API}/race/identity', json={'slug': S2})
    ck('cambio slug organizzazione: vecchi indirizzi reindirizzano', P(S1).json().get('redirect') == f'/{S2}' and P(f'{S1}/{E2}').json().get('redirect') == f'/{S2}/{E2}' and P(f'{S1}/{E1}').json().get('redirect') == f'/{S2}/{E2}')
    # sospensione / archivio / Super Admin
    adm.post(f'{API}/race/events/{rid}/site/stato', json={'azione': 'sospendi'}); ck('sospeso: resta solo la pagina essenziale delle iscrizioni, fuori sitemap', P(f'{S2}/{E2}').json().get('essenziale') is True and f'/{S2}/{E2}' not in requests.get(f'{API}/public/race-sitemap.xml').text)
    adm.post(f'{API}/race/events/{rid}/site/stato', json={'azione': 'riattiva'}); adm.post(f'{API}/race/events/{rid}/site/stato', json={'azione': 'archivia'})
    a = P(f'{S2}/{E2}').json(); ck('archiviato: visibile con iscrizioni chiuse', a['archiviato'] is True and a['iscrizioni_stato'] == 'chiuse')
    adm.post(f'{API}/race/events/{rid}/site/stato', json={'azione': 'riattiva'})
    ck('monitor siti riservato al Super Admin', adm.get(f'{API}/platform/race/sites').status_code == 403)
    ms = sa.get(f'{API}/platform/race/sites').json(); ck('monitor siti', any(s['id'] == rid and s['stato'] == 'pubblicato' for s in ms['siti']) and ms['pubblicati'] >= 1)
    sa.put(f'{API}/platform/race/sites/{rid}', json={'sospeso': True}); ck('sospensione dal Super Admin: sito irraggiungibile, dati conservati', P(f'{S2}/{E2}').status_code == 404 and adm.get(f'{API}/race/events/{rid}/site').json()['sospeso_admin'] is True)
    sa.put(f'{API}/platform/race/sites/{rid}', json={'sospeso': False})
    # stessa slug evento in due organizzazioni
    if dslug:
        dx = db.race_events.find_one({'org_id': demo['id'], 'site_slug': {'$type': 'string'}})
        if dx:
            r = adm.put(f'{API}/race/events/{rid}/site', json={'slug': dx['site_slug'], 'contenuto': c2})
            a_, b_ = P(f'{S2}/{dx["site_slug"]}').json(), P(f'{dslug}/{dx["site_slug"]}').json()
            ck('stesso slug evento in due organizzazioni: siti distinti', r.status_code == 200 and a_['org']['slug'] == S2 and b_['org']['slug'] == dslug and a_['race_slug'] != b_['race_slug'])
            ck('organizzatore non può modificare il sito di un\'altra organizzazione', adm.get(f'{API}/race/events/{dx["id"]}/site').status_code == 404 and adm.put(f'{API}/race/events/{dx["id"]}/site', json={'contenuto': c2}).status_code == 404)
    x2 = adm.post(API + '/race/events', json={'nome': 'Site Test Due'}).json()
    ck('slug evento univoco nella stessa organizzazione', adm.put(f'{API}/race/events/{x2["id"]}/site', json={'slug': adm.get(f'{API}/race/events/{rid}/site').json()['slug'], 'contenuto': c2}).status_code == 409)
    # nuova edizione
    d1 = adm.post(f'{API}/race/events/{rid}/duplicate', params={'sponsor': 'true'}).json(); v1 = adm.get(f'{API}/race/events/{d1["id"]}/site').json(); L = lambda e_: adm.get(f'{API}/sponsor-hub/links', params={'event_id': e_['event_id']}).json()['links']
    ck('nuova edizione: contenuti copiati, sito in bozza, sponsor da verificare', v1['stato'] == 'bozza' and v1['slug'] == '' and v1['contenuto']['grafica']['sottotitolo'] == 'Nuovo testo' and len(L(d1)) == 4 and not any(p['pubblicato'] or p['verificato'] for p in L(d1)))
    d2 = adm.post(f'{API}/race/events/{rid}/duplicate').json(); ck('nuova edizione senza sponsor', L(d2) == [])
    ck('edizione precedente ancora online', P(f'{S2}/{adm.get(f"{API}/race/events/{rid}/site").json()["slug"]}').status_code == 200)
    # permessi
    for who in ('hosptest.gb@example.com', 'hosptest.verdi@example.com'):
        u = login(who); ck(f'{who.split("@")[0]}: accesso negato', all(c_ == 403 for c_ in (u.get(f'{API}/race/identity').status_code, u.put(f'{API}/race/identity', json={'slug': 'x' + U}).status_code, u.get(f'{API}/race/events/{rid}/site').status_code, u.post(f'{API}/race/events/{rid}/site/stato', json={'azione': 'pubblica'}).status_code)))
    ck('senza accesso: 401', requests.get(f'{API}/race/identity').status_code == 401)
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': False}); sa.put(f'{API}/platform/services/{ORG}/web', json={'stato': 'nascosto'}); ck('modulo disattivato: sito e homepage irraggiungibili', P(S2).status_code == 404 and P(f'{S2}/{E2}').status_code == 404)
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True})
    for e in (d1, d2, x2):
        db.events.delete_one({'id': e['event_id']}); db.race_events.delete_one({'id': e['id']})
    cleanup()
    for i_, sl in keep_ev: db.race_events.update_one({'id': i_}, {'$set': {'site_slug': sl}})
    if keep_sito: db.organizations.update_one({'id': ORG}, {'$set': {'sito': keep_sito}})
    print(f'RISULTATO: {sum(R)}/{len(R)} PASS')
if __name__ == '__main__':
    main()
