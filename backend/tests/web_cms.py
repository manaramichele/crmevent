"""Event Web – website builder: siti, pagine, versioni, menu, indirizzi, reindirizzamenti, moduli e isolamento tra due organizzazioni con lo stesso slug evento. Solo org di test."""
import io, time, requests
from pymongo import MongoClient
from dotenv import dotenv_values
env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
BASE = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL']; API = BASE + '/api'
ORG, ORG2 = 'org_hosptest', 'org_hosptest2'; R = []; U = str(int(time.time()))[-6:]; SL = 'cityrun'
def ck(name, cond, extra=''):
    R.append(bool(cond)); print(('PASS' if cond else 'FAIL'), name, extra if not cond else '')
def login(email, pw='HospTest2026!'):
    s = requests.Session(); r = s.post(API + '/auth/login', json={'email': email, 'password': pw}); assert r.status_code == 200, r.text; return s
def cleanup():
    for o in (ORG, ORG2):
        sites = [s['id'] for s in db.web_sites.find({'org_id': o})]
        for c in ('web_pages', 'web_requests', 'web_redirects'):
            db[c].delete_many({'site_id': {'$in': sites}})
        for c in ('web_sites', 'web_page_versions', 'web_saved_blocks', 'web_media'):
            db[c].delete_many({'org_id': o})
        cs = [c['id'] for c in db.companies.find({'org_id': o, 'nome': {'$regex': '^CMS Test '}})]
        db.deals.delete_many({'org_id': o, 'azienda_id': {'$in': cs}}); db.companies.delete_many({'id': {'$in': cs}})
        for x in db.race_events.find({'org_id': o, 'slug': {'$regex': f'^{SL}'}}):
            db.events.delete_one({'id': x['event_id'], 'origine': 'race'}); db.race_events.delete_one({'id': x['id']})
def main():
    sa = login('manara.michele.pro@gmail.com', 'CrmEvent2026!'); a1 = login('hosptest.admin@example.com'); a2 = login('hosptest.admin2@example.com')
    keep = {o: (db.organizations.find_one({'id': o}) or {}).get('sito') for o in (ORG, ORG2)}; svc = list(db.org_services.find({'org_id': {'$in': [ORG, ORG2]}, 'service': {'$in': ['web', 'race']}}, {'_id': 0}))
    n_demo = {c: db[c].count_documents({'org_id': {'$nin': [ORG, ORG2]}}) for c in ('web_sites', 'web_pages', 'companies', 'deals', 'race_events')}
    cleanup()
    for o in (ORG, ORG2):
        sa.put(f'{API}/platform/services/{o}/race', json={'stato': 'attivo'}); sa.put(f'{API}/platform/services/{o}/web', json={'stato': 'attivo'})
    S1, S2 = 'cmsuno' + U, 'cmsdue' + U
    a1.put(f'{API}/race/identity', json={'slug': S1, 'dati': {}}); a2.put(f'{API}/race/identity', json={'slug': S2, 'dati': {}})
    x1 = a1.post(API + '/race/events', json={'nome': 'Cityrun'}).json(); x2 = a2.post(API + '/race/events', json={'nome': 'Cityrun'}).json()
    ck('due organizzazioni, stesso slug evento «cityrun»', x1['slug'] == x2['slug'] == SL, f"{x1.get('slug')} {x2.get('slug')}")
    for a, x in ((a1, x1), (a2, x2)):
        a.put(f'{API}/race/events/{x["id"]}', json={'evento': {'data_inizio': '2027-09-12', 'citta': 'Parma'}})
        r = a.post(f'{API}/race/events/{x["id"]}/stato', json={'stato': 'pubblicato'}); assert r.status_code == 200, r.text
    P = lambda path, **p: requests.get(f'{API}/public/cms/{path}', params=p)
    ck('senza sito CMS: resta il sito precedente (cms nullo)', P(f'{S1}/{SL}').json() == {'cms': None})
    ck('gestione CMS riservata a chi è autenticato', requests.get(API + '/web/cms/sites').status_code in (401, 403))
    sites = {}
    for n, a, x, tpl, col, txt in (('org 1', a1, x1, 'sport_modern', '#ff0000', 'Contenuto UNO'), ('org 2', a2, x2, 'minimal_race', '#0000ff', 'Contenuto DUE')):
        s = a.post(API + '/web/cms/sites', json={'race_id': x['id']}).json(); s = a.get(f'{API}/web/cms/sites/{s["id"]}').json(); sites[n] = s
        ck(f'{n}: sito creato dai contenuti esistenti, non attivo, con homepage', s['attivo'] is False and len(s['pages']) == 1 and s['pages'][0]['home'] and a.post(API + '/web/cms/sites', json={'race_id': x['id']}).json()['id'] == s['id'])
        home = s['pages'][0]
        ck(f'{n}: non pubblicabile finché la homepage è in bozza', a.post(f'{API}/web/cms/sites/{s["id"]}/publish').status_code == 422)
        hp = a.get(f'{API}/web/cms/pages/{home["id"]}').json()
        r = a.put(f'{API}/web/cms/pages/{home["id"]}', json={'blocchi': hp['blocchi'] + [{'tipo': 'testo', 'dati': {'titolo': txt, 'testo': '<script>alert(1)</script>ciao'}, 'stile': {}}]})
        ck(f'{n}: salvataggio blocchi (solo testo semplice, mai interpretato come HTML)', r.status_code == 200 and r.json()['blocchi'][-1]['dati']['titolo'] == txt and r.json()['modifiche_non_pubblicate'], r.text[:200])
        pg = a.post(f'{API}/web/cms/sites/{s["id"]}/pages', json={'titolo': 'Programma'}).json()
        a.put(f'{API}/web/cms/pages/{pg["id"]}', json={'blocchi': [{'tipo': 'testo', 'dati': {'titolo': txt + ' programma', 'testo': ''}}, {'tipo': 'form_sponsor', 'dati': {'tipo': 'sponsor', 'titolo': 'Sponsor'}}]})
        menu = [{'etichetta': 'Home', 'tipo': 'pagina', 'page_id': home['id'], 'visibile': True, 'figli': []}, {'etichetta': 'Evento', 'tipo': 'pagina', 'page_id': pg['id'], 'visibile': True, 'figli': [{'etichetta': 'Programma', 'tipo': 'pagina', 'page_id': pg['id'], 'visibile': True, 'figli': []}, {'etichetta': 'Nascosta', 'tipo': 'esterno', 'url': 'https://example.com', 'visibile': False, 'figli': []}]},
                {'etichetta': 'Iscriviti', 'tipo': 'iscrizioni', 'evidenza': True, 'visibile': True, 'figli': []}]
        r = a.put(f'{API}/web/cms/sites/{s["id"]}', json={'template': tpl, 'tema': {'primario': col, 'font_titoli': 'Oswald'}, 'menu': menu, 'impostazioni': {'auto_sponsor': True}})
        ck(f'{n}: template, tema e menu salvati in bozza', r.status_code == 200 and r.json()['bozza']['template'] == tpl and r.json()['pubblicato'] is None, r.text[:200])
        ck(f'{n}: template inesistente rifiutato', a.put(f'{API}/web/cms/sites/{s["id"]}', json={'template': 'boh'}).status_code == 422)
        a.post(f'{API}/web/cms/pages/{home["id"]}/publish'); a.post(f'{API}/web/cms/pages/{pg["id"]}/publish')
        r = a.post(f'{API}/web/cms/sites/{s["id"]}/publish'); ck(f'{n}: sito pubblicato e attivo', r.status_code == 200 and r.json()['attivo'] and r.json()['pubblicato']['template'] == tpl, r.text[:200])
        sites[n].update(home=home, pg=pg, a=a, slug=(S1 if n == 'org 1' else S2), txt=txt, tpl=tpl, col=col)
    for n, altro in (('org 1', 'org 2'), ('org 2', 'org 1')):
        s, o = sites[n], sites[altro]; a = s['a']; b = f'{s["slug"]}/{SL}'
        c = P(b).json()['cms']
        ck(f'{n}: /{{org}}/cityrun mostra il proprio sito, template e grafica', c and c['site_id'] == s['id'] and c['template'] == s['tpl'] and c['tema']['primario'] == s['col'] and s['txt'] in str(c['pagina']['blocchi']) and o['txt'] not in str(c), str(c)[:200])
        ck(f'{n}: menu con sottomenu, voce nascosta esclusa, iscrizioni con il proprio slug', [m['etichetta'] for m in c['menu']] == ['Home', 'Evento', 'Iscriviti'] and [k['etichetta'] for k in c['menu'][1]['figli']] == ['Programma'] and c['menu'][2]['url'] == f'/{b}/iscrizioni' and c['menu'][1]['url'] == f'/{b}/programma' and o['slug'] not in str(c['menu']), str(c['menu'])[:300])
        c2 = P(f'{b}/programma'); j = c2.json().get('cms') or {}
        ck(f'{n}: /{{org}}/cityrun/programma apre la propria pagina', c2.status_code == 200 and j['pagina']['id'] == s['pg']['id'] and s['txt'] + ' programma' in str(j) and j['seo']['canonical'].endswith(f'/{b}/programma') and len(j['seo']['breadcrumb']) == 3, c2.text[:200])
        ck(f'{n}: pagina inesistente → 404', P(f'{b}/nonesiste').status_code == 404)
        ck(f'{n}: /iscrizioni non intercettato dal CMS', requests.get(f'{API}/public/site/{b}').status_code == 200 and a.put(f'{API}/web/cms/pages/{s["pg"]["id"]}', json={'slug': 'iscrizioni'}).status_code == 409)
        # isolamento
        ck(f'{n}: non può leggere né modificare sito e pagine dell\'altra organizzazione', a.get(f'{API}/web/cms/sites/{o["id"]}').status_code == 404 and a.get(f'{API}/web/cms/pages/{o["pg"]["id"]}').status_code == 404 and a.put(f'{API}/web/cms/pages/{o["pg"]["id"]}', json={'titolo': 'X'}).status_code == 404
           and a.post(f'{API}/web/cms/pages/{o["pg"]["id"]}/publish').status_code == 404 and a.delete(f'{API}/web/cms/pages/{o["pg"]["id"]}').status_code == 404 and a.post(f'{API}/web/cms/sites/{o["id"]}/publish').status_code == 404 and a.post(API + '/web/cms/sites', json={'race_id': o['race_id']}).status_code in (403, 404))
        ck(f'{n}: elenco siti solo propri', all(r_['site'] is None or r_['site']['id'] != o['id'] for r_ in a.get(API + '/web/cms/sites').json()))
    s = sites['org 1']; a = a1; b = f'{S1}/{SL}'; pid = s['pg']['id']
    # bozza / pubblicato / versioni
    a.put(f'{API}/web/cms/pages/{pid}', json={'titolo': 'Programma bozza', 'blocchi': [{'tipo': 'testo', 'dati': {'titolo': 'SOLO BOZZA'}}]})
    ck('le modifiche in bozza non sono pubbliche', 'SOLO BOZZA' not in P(f'{b}/programma').text and 'Programma bozza' not in P(f'{b}/programma').text)
    vs = a.get(f'{API}/web/cms/pages/{pid}/versions').json(); ck('storico versioni presente', len(vs) >= 1 and all('blocchi' not in v for v in vs))
    r = a.post(f'{API}/web/cms/pages/{pid}/versions/{vs[-1]["id"]}/restore'); ck('ripristino di una versione → torna in bozza', r.status_code == 200 and 'SOLO BOZZA' not in str(r.json()['blocchi']) and a2.post(f'{API}/web/cms/pages/{pid}/versions/{vs[-1]["id"]}/restore').status_code == 404)
    a.put(f'{API}/web/cms/sites/{s["id"]}', json={'template': 'premium_editorial'})
    ck('cambio template in bozza: pubblico invariato finché non si pubblica', P(b).json()['cms']['template'] == 'sport_modern')
    tok = a.get(f'{API}/web/cms/sites/{s["id"]}').json().get('preview_token')
    if tok:
        pv = P(b, anteprima=tok).json().get('cms') or {}; ck('anteprima con token: mostra la bozza, mai indicizzabile', pv.get('template') == 'premium_editorial' and pv['seo']['noindex'] is True, str(pv)[:200])
    a.post(f'{API}/web/cms/sites/{s["id"]}/publish'); ck('dopo la pubblicazione il nuovo template è pubblico; contenuti invariati', P(b).json()['cms']['template'] == 'premium_editorial' and s['txt'] in P(b).text)
    # indirizzi, collisioni, reindirizzamenti
    ck('indirizzo duplicato o non valido rifiutato', a.post(f'{API}/web/cms/sites/{s["id"]}/pages', json={'titolo': 'Altro', 'slug': 'programma'}).status_code == 409 and a.put(f'{API}/web/cms/pages/{pid}', json={'slug': 'Non Valido!'}).status_code in (409, 422))
    d = a.post(f'{API}/web/cms/sites/{s["id"]}/pages', json={'titolo': 'Programma'}).json(); ck('titolo duplicato → indirizzo univoco automatico', d['slug'] == 'programma-2', d.get('slug'))
    dup = a.post(f'{API}/web/cms/sites/{s["id"]}/pages', json={'titolo': 'Copia', 'da': s['home']['id']}).json(); ck('duplicazione pagina con blocchi (nuovi id)', len(dup['blocchi']) > 0 and dup['stato'] == 'bozza')
    ck('pagina in bozza non raggiungibile dal pubblico', P(f'{b}/copia').status_code == 404)
    a.post(f'{API}/web/cms/pages/{pid}/publish'); r = a.put(f'{API}/web/cms/pages/{pid}', json={'slug': 'orari'})
    ck('cambio indirizzo: nuovo attivo, vecchio reindirizza', r.status_code == 200 and P(f'{b}/orari').status_code == 200 and P(f'{b}/programma').json().get('redirect') == f'/{b}/orari', P(f'{b}/programma').text[:200])
    ck('il reindirizzamento vale solo nel proprio sito', P(f'{S2}/{SL}/orari').status_code == 404)
    a.put(f'{API}/web/cms/pages/{pid}', json={'stato': 'nascosta'}); ck('pagina nascosta → 404 e fuori dal menu', P(f'{b}/orari').status_code == 404 and 'Evento' not in [m['etichetta'] for m in P(b).json()['cms']['menu']])
    a.post(f'{API}/web/cms/pages/{pid}/publish')
    ck('homepage non eliminabile', a.delete(f'{API}/web/cms/pages/{s["home"]["id"]}').status_code == 409)
    ck('eliminazione pagina non distruttiva', a.delete(f'{API}/web/cms/pages/{d["id"]}').status_code == 200 and db.web_pages.find_one({'id': d['id']})['eliminata'] is True and a.get(f'{API}/web/cms/pages/{d["id"]}').status_code == 404)
    # sito dell'organizzazione + collisione pagina/evento
    so = a.post(API + '/web/cms/sites', json={'race_id': None}).json(); so = a.get(f'{API}/web/cms/sites/{so["id"]}').json()
    ck('sito organizzazione indipendente dal sito evento', so['id'] != s['id'] and so['race_id'] is None and so['base'] == f'/{S1}')
    ck('pagina organizzazione con lo slug di un evento rifiutata', a.post(f'{API}/web/cms/sites/{so["id"]}/pages', json={'titolo': 'X', 'slug': SL}).status_code == 409)
    ch = a.post(f'{API}/web/cms/sites/{so["id"]}/pages', json={'titolo': 'Chi siamo'}).json(); a.post(f'{API}/web/cms/pages/{so["pages"][0]["id"]}/publish'); a.post(f'{API}/web/cms/pages/{ch["id"]}/publish')
    db.organizations.update_one({'id': ORG}, {'$set': {'sito.home_attiva': True}}); a.post(f'{API}/web/cms/sites/{so["id"]}/publish')
    j = P(f'{S1}/chi-siamo'); ck('/{org}/{pagina} apre la pagina dell\'organizzazione', j.status_code == 200 and j.json()['cms']['scope'] == 'org' and j.json()['cms']['pagina']['id'] == ch['id'], j.text[:200])
    ck('/{org}/{evento} continua ad aprire l\'evento', P(f'{S1}/{SL}').json()['cms']['scope'] == 'evento' and P(f'{S2}/chi-siamo').status_code == 404)
    # migrazione dei contenuti del sito precedente
    old = [{'tipo': 'info', 'titolo': 'Informazioni principali', 'attiva': True, 'dati': {'partenza': 'Piazza A', 'tipologia': 'Corsa'}}, {'tipo': 'presentazione', 'titolo': "L'evento", 'attiva': True, 'dati': {'testo': '', 'immagini': []}}, {'tipo': 'programma', 'titolo': 'Programma', 'attiva': True, 'dati': {'voci': [{'data': '2027-09-12', 'ora': '09:00', 'titolo': 'Via', 'testo': ''}]}},
           {'tipo': 'info_utili', 'titolo': 'Informazioni utili', 'attiva': True, 'dati': {'voci': [{'titolo': 'Ristori', 'testo': 'Ogni 5 km'}]}}, {'tipo': 'pacco_gara', 'titolo': 'Pacco gara', 'attiva': True, 'dati': {'testo': 'Maglia', 'immagini': [], 'ritiro': 'Expo'}}, {'tipo': 'ritiro_pettorali', 'titolo': 'Ritiro pettorali', 'attiva': True, 'dati': {'luogo': 'Expo'}},
           {'tipo': 'contatti', 'titolo': 'Contatti', 'attiva': True, 'dati': {'testo': 'Segreteria'}}, {'tipo': 'faq', 'titolo': 'FAQ', 'attiva': False, 'dati': {'voci': [{'titolo': 'D', 'testo': 'R'}]}}]
    x3 = a.post(API + '/race/events', json={'nome': 'Cityrun Migra'}).json(); db.race_events.update_one({'id': x3['id']}, {'$set': {'descrizione': 'Descrizione da Event Race', 'sito.bozza': {'grafica': {}, 'sezioni': old}}})
    n_ev = db.race_events.count_documents({'org_id': ORG}); m3 = a.post(API + '/web/cms/sites', json={'race_id': x3['id']}).json(); m3 = a.get(f'{API}/web/cms/sites/{m3["id"]}').json(); hb = a.get(f'{API}/web/cms/pages/{m3["pages"][0]["id"]}').json()['blocchi']; by = {b.get('origine'): b for b in hb}
    ck('migrazione: programma, info utili, pacco gara, ritiro, contatti e informazioni principali recuperati come blocchi', all(k in by for k in ('info', 'presentazione', 'programma', 'info_utili', 'pacco_gara', 'ritiro_pettorali', 'contatti')) and 'faq' not in by, str(sorted(k for k in by if k)))
    ck('migrazione: tipi di blocco e testi corretti', by['info']['tipo'] == 'info_evento' and by['info']['dati']['voci'][0] == {'titolo': 'Partenza', 'testo': 'Piazza A'} and by['presentazione']['dati']['testo'] == 'Descrizione da Event Race' and by['programma']['dati']['voci'][0]['titolo'] == 'Via' and by['info_utili']['dati']['voci'][0]['testo'] == 'Ogni 5 km' and 'Maglia' in by['pacco_gara']['dati']['testo'] and 'Ritiro: Expo' in by['pacco_gara']['dati']['testo'] and by['contatti']['tipo'] == 'contatti' and by['contatti']['dati']['testo'] == 'Segreteria')
    ck('migrazione: sito precedente intatto, nessun duplicato di eventi, contenuti precedenti sempre disponibili per i blocchi pronti', db.race_events.find_one({'id': x3['id']})['sito']['bozza']['sezioni'] == old and db.race_events.count_documents({'org_id': ORG}) == n_ev and {b['origine'] for b in m3['legacy']} >= {'programma', 'pacco_gara', 'info_utili'} and a.post(API + '/web/cms/sites', json={'race_id': x3['id']}).json()['id'] == m3['id'])
    pg3 = a.post(f'{API}/web/cms/sites/{m3["id"]}/pages', json={'titolo': 'Pacco gara', 'blocchi': [b for b in m3['legacy'] if b['origine'] == 'pacco_gara']})
    ck('pagina dedicata creata da un contenuto pronto (con i testi recuperati)', pg3.status_code == 200 and pg3.json()['slug'] == 'pacco-gara' and 'Maglia' in pg3.json()['blocchi'][0]['dati']['testo'] and pg3.json()['blocchi'][0]['id'] != m3['legacy'][0]['id'], pg3.text[:200])
    a.put(f'{API}/web/cms/sites/{m3["id"]}', json={'template': 'minimal_race', 'tema': {'logo_h': '90', 'logo_pos': 'centro'}}); a.put(f'{API}/web/cms/sites/{m3["id"]}', json={'template': 'premium_editorial'})
    after = a.get(f'{API}/web/cms/sites/{m3["id"]}').json(); ck('cambio template: pagine, blocchi e impostazioni del logo conservati', after['bozza']['template'] == 'premium_editorial' and after['bozza']['tema']['logo_h'] == '90' and len(after['pages']) == 2 and a.get(f'{API}/web/cms/pages/{m3["pages"][0]["id"]}').json()['blocchi'] == hb)
    # sezioni: identificativi automatici, univoci e persistenti; voci di menu collegate al blocco
    hid3 = m3['pages'][0]['id']; sec = a.get(f'{API}/web/cms/sites/{m3["id"]}/sections').json(); hs = sec[hid3]; an = [x['ancora'] for x in hs]
    ck('sezioni: ogni blocco ha un identificativo univoco generato dal titolo', len(an) == len(set(an)) and all(an) and 'programma' in an and 'pacco-gara' in an, str(an))
    prog = next(x for x in hs if x['ancora'] == 'programma'); cur = a.get(f'{API}/web/cms/pages/{hid3}').json()['blocchi']; dup3 = [dict(b) for b in cur] + [{**next(b for b in cur if b['id'] == prog['id']), 'id': 'dupblock0001'}]
    for _b in dup3:
        if _b['id'] == prog['id']:
            _b['dati'] = {**_b['dati'], 'titolo': 'Orari del weekend'}
    sv = a.put(f'{API}/web/cms/pages/{hid3}', json={'blocchi': dup3}).json()['blocchi']; an2 = {b['id']: b['stile']['ancora'] for b in sv}
    ck('sezioni: identificativo stabile se cambia il titolo, nuovo identificativo per il blocco duplicato', an2[prog['id']] == 'programma' and an2['dupblock0001'] not in ('', 'programma') and len(set(an2.values())) == len(an2), str(an2))
    a.post(f'{API}/web/cms/pages/{hid3}/publish'); mm = a.get(f'{API}/web/cms/sites/{m3["id"]}').json()['bozza']['menu']
    a.put(f'{API}/web/cms/sites/{m3["id"]}', json={'menu': [*mm, {'id': 'sx1', 'etichetta': 'Orari', 'tipo': 'sezione', 'page_id': hid3, 'block_id': prog['id'], 'visibile': True, 'figli': []}, {'id': 'sx2', 'etichetta': 'Vecchia', 'tipo': 'sezione', 'page_id': hid3, 'ancora': 'pacco-gara', 'visibile': True, 'figli': []}]})
    fin3 = a.get(f'{API}/web/cms/sites/{m3["id"]}').json(); pv3 = requests.get(f"{API}/public/cms{fin3['base']}", params={'anteprima': fin3['preview_token']}).json()['cms']; it = {x['etichetta']: x for x in pv3['menu']}
    ck('menu: la voce «sezione» punta al blocco scelto (anche con identificativo scritto a mano in passato)', it['Orari']['url'] == fin3['base'] + '#programma' and it['Orari']['ancora'] == 'programma' and it['Vecchia']['url'].endswith('#pacco-gara'), str(it.get('Orari')))
    pv4 = requests.get(f"{API}/public/cms{fin3['base']}/pacco-gara", params={'anteprima': fin3['preview_token']}).json()['cms']; it4 = {x['etichetta']: x for x in pv4['menu']}
    ck('menu: da un\'altra pagina il collegamento porta alla pagina con la sezione', it4['Orari']['url'] == fin3['base'] + '#programma' and it4['Orari']['ancora'] is None)
    # blocchi salvati e libreria
    sb = a.post(API + '/web/cms/blocks', json={'nome': 'Mio blocco', 'blocco': {'tipo': 'cta', 'dati': {'titolo': 'Vai'}}}).json()
    ck('blocchi riutilizzabili: solo della propria organizzazione', any(x['id'] == sb['id'] for x in a.get(API + '/web/cms/blocks').json()) and not any(x['id'] == sb['id'] for x in a2.get(API + '/web/cms/blocks').json()))
    from PIL import Image
    buf = io.BytesIO(); Image.new('RGB', (3000, 1500), (200, 30, 30)).save(buf, 'JPEG'); m = a.post(API + '/web/cms/media', files={'file': ('foto gara.jpg', buf.getvalue(), 'image/jpeg')}, data={'cartella': 'Gara'})
    mj = m.json() if m.ok else {}; ck('caricamento immagine: WebP ottimizzato, max 2400px', m.status_code == 200 and mj['ext'] == 'webp' and mj['w'] == 2400 and requests.get(mj['url']).headers.get('content-type', '').startswith('image/webp'), m.text[:200])
    ck('file non ammesso rifiutato', a.post(API + '/web/cms/media', files={'file': ('x.exe', b'MZ', 'application/octet-stream')}).status_code == 400 and a.post(API + '/web/cms/media', files={'file': ('x.svg', b'<svg onload="x()"></svg>', 'image/svg+xml')}).status_code == 400)
    ck('testo alternativo e cartelle', a.put(f'{API}/web/cms/media/{mj["id"]}', json={'alt': 'Partenza'}).json()['alt'] == 'Partenza' and a.get(API + '/web/cms/media').json()['cartelle'] == ['Gara'])
    ck('libreria isolata per organizzazione', a2.get(API + '/web/cms/media').json()['items'] == [] and a2.put(f'{API}/web/cms/media/{mj["id"]}', json={'alt': 'x'}).status_code == 404 and a2.delete(f'{API}/web/cms/media/{mj["id"]}').status_code == 404)
    a.put(f'{API}/web/cms/pages/{dup["id"]}', json={'blocchi': [{'tipo': 'testo_immagine', 'dati': {'titolo': 'T', 'immagine_url': mj['url']}}]})
    ck('eliminazione di un file in uso: avviso, poi conferma', a.delete(f'{API}/web/cms/media/{mj["id"]}').status_code == 409 and a.delete(f'{API}/web/cms/media/{mj["id"]}', params={'forza': True}).status_code == 200 and requests.get(mj['url']).status_code == 200)
    ck('video: solo collegamenti YouTube/Vimeo', a.post(API + '/web/cms/media/link', json={'url': 'https://www.youtube.com/watch?v=abc', 'nome': 'Video'}).status_code == 200 and a.post(API + '/web/cms/media/link', json={'url': 'https://evil.example/x.js', 'nome': 'No'}).status_code == 422)
    # moduli
    pub = db.web_pages.find_one({'id': pid})['pub']; fb = next(x for x in pub['blocchi'] if x['tipo'] == 'form_sponsor'); F = f'{API}/public/cms/forms/{pid}/{fb["id"]}'
    body = {'dati': {'nome': 'Mario Rossi', 'email': 'mario@example.com', 'azienda': 'CMS Test Azienda ' + U, 'messaggio': 'Vorrei sponsorizzare'}, 'consenso': True, 't': 5000}
    ck('modulo: consenso obbligatorio, campi obbligatori, email valida', requests.post(F, json={**body, 'consenso': False}).status_code == 422 and requests.post(F, json={**body, 'dati': {'nome': 'x'}}).status_code == 422 and requests.post(F, json={**body, 'dati': {**body['dati'], 'email': 'no'}}).status_code == 422)
    n0 = db.web_requests.count_documents({'org_id': ORG}); requests.post(F, json={**body, 'sito': 'http://spam'}); requests.post(F, json={**body, 't': 100})
    ck('antispam: campo trappola e invio troppo rapido ignorati', db.web_requests.count_documents({'org_id': ORG}) == n0)
    r = requests.post(F, json=body, headers={'X-Forwarded-For': '203.0.113.' + U[-2:]}); r2 = requests.post(F, json=body, headers={'X-Forwarded-For': '203.0.113.' + U[-2:]})
    rq = a.get(API + '/web/cms/requests').json(); cs = list(db.companies.find({'org_id': ORG, 'nome': 'CMS Test Azienda ' + U}))
    ck('richiesta sponsor salvata in «Richieste dal sito»', r.status_code == 200 and r.json()['ok'] and len(rq) == n0 + 2 and rq[0]['tipo'] == 'sponsor' and 'ip' not in rq[0], r.text[:200])
    ck('sponsor: azienda e trattativa create una sola volta (niente duplicati)', len(cs) == 1 and db.deals.count_documents({'org_id': ORG, 'azienda_id': cs[0]['id']}) == 1 and r2.status_code == 200)
    ck('richieste isolate e aggiornabili solo dalla propria organizzazione', a2.get(API + '/web/cms/requests').json() == [] and a2.put(f'{API}/web/cms/requests/{rq[0]["id"]}', json={'stato': 'chiusa'}).status_code == 404 and a.put(f'{API}/web/cms/requests/{rq[0]["id"]}', json={'stato': 'in_lavorazione'}).json()['stato'] == 'in_lavorazione')
    ck('modulo inesistente → 404', requests.post(f'{API}/public/cms/forms/{pid}/nonesiste', json=body).status_code == 404)
    # ripristino del sito precedente
    a.post(f'{API}/web/cms/sites/{s["id"]}/disattiva'); ck('disattivazione: torna il sito precedente, pagine conservate', P(b).json() == {'cms': None} and db.web_pages.count_documents({'site_id': s['id']}) >= 3 and requests.get(f'{API}/public/site/{b}').status_code == 200)
    sm = requests.get(API + '/public/cms-sitemap.xml'); ck('sitemap: XML valido, senza la Demo protetta', sm.status_code == 200 and '<urlset' in sm.text and 'bolognarunningevents' not in sm.text and f'/{S2}/{SL}' in sm.text)
    dm = requests.get(f'{API}/public/cms/bolognarunningevents/bolognacityrun').json().get('cms'); ck('Demo protetta: sito CMS attivo e sempre noindex', bool(dm) and dm['seo']['noindex'] is True)
    cleanup()
    for o in (ORG, ORG2):
        db.organizations.update_one({'id': o}, {'$set': {'sito': keep[o]}} if keep[o] is not None else {'$unset': {'sito': ''}}); db.org_services.delete_many({'org_id': o, 'service': {'$in': ['web', 'race']}})
    if svc:
        db.org_services.insert_many(svc)
    ck('nessun dato di altre organizzazioni toccato', n_demo == {c: db[c].count_documents({'org_id': {'$nin': [ORG, ORG2]}}) for c in n_demo})
    print(f'\n{sum(R)}/{len(R)} PASS'); return all(R)
if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
