"""CRMEvent Race — archivio partecipanti, collegamento Brevo (simulato + client reale con trasporto finto) e comunicazioni. Solo org_hosptest, solo indirizzi @example.com."""
import asyncio, json, sys, time, importlib.util, requests, httpx
sys.path.insert(0, '/app/backend'); sys.path.insert(0, '/app/backend/tests')
import race_shop as t
from race_shop import API, db, ORG, U, ck, login, R, env
_sp = importlib.util.spec_from_file_location('race_comms_backend', '/app/backend/race_comms.py'); rc = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(rc)
import os; os.environ['EMAIL_FROM_ADDRESS'] = env.get('EMAIL_FROM_ADDRESS') or 'noreply@example.com'
SIM = db.race_brevo_sim
sent = lambda mid: SIM.count_documents({'kind': 'email', 'tags': f'race-msg-{mid[:12]}', 'subject': {'$not': {'$regex': '^\\[PROVA'}}})
def wait(fn, sec=8):
    end = time.time() + sec
    while time.time() < end:
        v = fn()
        if v: return v
        time.sleep(0.3)
    return fn()
def cleanup():
    """Rimuove solo i dati creati da questo test: eventi «comms-test» dell'organizzazione di prova e i relativi indirizzi @example.com."""
    emails = set()
    for x in db.race_events.find({'org_id': ORG, 'slug': {'$regex': '^comms-test'}}):
        emails |= {(g.get('email') or '').lower() for g in db.race_registrations.find({'race_id': x['id']}, {'email': 1})}
        for c in ('race_registrations', 'race_orders', 'race_locks', 'race_messages', 'race_message_log'): db[c].delete_many({'race_id': x['id']})
        db.race_slug_history.delete_many({'org_id': ORG, 'race_id': x['id']}); db.race_brevo_map.delete_many({'org_id': ORG, 'ref': x['id']}); db.race_counters.delete_many({'_id': {'$regex': '^' + x['id']}})
        db.events.delete_one({'id': x['event_id'], 'origine': 'race'}); db.race_events.delete_one({'id': x['id']})
    emails = [e for e in emails if e.endswith('@example.com')]
    db.race_contacts.delete_many({'org_id': ORG, 'email': {'$in': emails}}); db.race_contacts.delete_many({'org_id': 'org_comms_altra_test'})
    db.race_messages.delete_many({'org_id': 'org_comms_altra_test'}); db.race_comms_orgs.delete_many({'org_id': ORG})
    SIM.delete_many({'kind': 'contact', 'email': {'$in': emails}}); SIM.delete_many({'kind': 'email', 'to': {'$in': emails + ['hosptest.admin@example.com']}})

def real_client():
    """Client Brevo reale con trasporto finto: verifica le richieste senza toccare Brevo."""
    calls = []; state = {'folders': [{'id': 1, 'name': 'Promo CRMEvent'}], 'lists': {}, 'n': 100, 'first429': True}
    def h(req):
        body = json.loads(req.content) if req.content else None; calls.append((req.method, req.url.path, body)); p = req.url.path
        if req.method == 'GET' and p == '/v3/contacts/folders': return httpx.Response(200, json={'folders': state['folders']})
        if req.method == 'POST' and p == '/v3/contacts/folders': state['n'] += 1; state['folders'].append({'id': state['n'], 'name': body['name']}); return httpx.Response(201, json={'id': state['n']})
        if req.method == 'GET' and p.endswith('/lists'): return httpx.Response(200, json={'lists': state['lists'].get(p.split('/')[4], [])})
        if req.method == 'POST' and p == '/v3/contacts/lists': state['n'] += 1; state['lists'].setdefault(str(body['folderId']), []).append({'id': state['n'], 'name': body['name']}); return httpx.Response(201, json={'id': state['n']})
        if req.method == 'POST' and p == '/v3/contacts':
            if state['first429']: state['first429'] = False; return httpx.Response(429, headers={'x-sib-ratelimit-reset': '0'}, json={'message': 'slow'})
            return httpx.Response(204)
        if p == '/v3/smtp/email': return httpx.Response(201, json={'messageId': '<m1@brevo>'})
        if p == '/v3/account': return httpx.Response(200, headers={'x-sib-ratelimit-limit': '100'}, json={'plan': [{'type': 'free', 'credits': 300, 'creditsType': 'sendLimit'}], 'email': 'x'})
        if p == '/v3/senders': return httpx.Response(200, json={'senders': [{'email': os.environ['EMAIL_FROM_ADDRESS'], 'active': True}]})
        return httpx.Response(404, json={'message': 'no'})
    async def run():
        b = rc.Real('k', transport=httpx.MockTransport(h))
        f1 = await b.ensure_folder('CRMEvent Race · X'); f2 = await b.ensure_folder('CRMEvent Race · X'); l1 = await b.ensure_list(f1, 'Evento · Iscritti'); l2 = await b.ensure_list(f1, 'Evento · Iscritti')
        await b.upsert_contact('a@example.com', {'NOME': 'A'}, [l1], [999]); await b.upsert_contact('a@example.com', {'NOME': 'A'}, [], [])
        mid = await b.send('a@example.com', 'A', 'Oggetto', '<p>x</p>', 'ASD', 'info@example.com', ['race']); chk = await b.check()
        try: await b._req('GET', '/boh'); err = None
        except rc.BrevoError as e: err = e.status
        await b.close(); return f1, f2, l1, l2, mid, chk, err
    f1, f2, l1, l2, mid, chk, err = asyncio.run(run())
    posts = [c for c in calls if c[0] == 'POST' and c[1] == '/v3/contacts']
    ck('client reale: cartella e lista create una sola volta, cartelle altrui ignorate', f1 == f2 and l1 == l2 and f1 != 1 and sum(1 for c in calls if c[:2] == ('POST', '/v3/contacts/folders')) == 1 and sum(1 for c in calls if c[:2] == ('POST', '/v3/contacts/lists')) == 1)
    ck('client reale: contatto con updateEnabled, mai emailBlacklisted, liste vuote omesse', len(posts) == 3 and posts[1][2] == {'email': 'a@example.com', 'updateEnabled': True, 'attributes': {'NOME': 'A'}, 'listIds': [l1], 'unlinkListIds': [999]} and 'listIds' not in posts[2][2] and all('emailBlacklisted' not in json.dumps(c[2]) for c in posts))
    ck('client reale: ritenta dopo limite di richieste (429)', posts[0][2] == posts[1][2])
    ck('client reale: nessuna cancellazione e nessuna scrittura fuori da cartelle/liste/contatti/email', all(c[0] in ('GET', 'POST') for c in calls) and {c[1] for c in calls if c[0] == 'POST'} <= {'/v3/contacts/folders', '/v3/contacts/lists', '/v3/contacts', '/v3/smtp/email'})
    em = next(c[2] for c in calls if c[1] == '/v3/smtp/email')
    ck('client reale: email con mittente verificato, risposta all\'organizzatore, etichette', mid == '<m1@brevo>' and em['sender']['name'] == 'ASD' and em['replyTo'] == {'email': 'info@example.com'} and em['tags'] == ['race'] and em['to'][0]['email'] == 'a@example.com')
    ck('client reale: verifica piano e mittente, errori senza chiave', chk['piano'][0]['crediti'] == 300 and chk['mittente_verificato'] is True and chk['limiti_richieste'].get('limit') == '100' and err == 404)

def main():
    real_client()
    sa = login('manara.michele.pro@gmail.com', 'CrmEvent2026!'); adm = login('hosptest.admin@example.com')
    [sa.put(f'{API}/platform/services/{o_}/web', json={'stato': 'attivo'}) for o_ in ['org_hosptest']]
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True}); cleanup()
    ov = sa.get(f'{API}/platform/race/comms').json(); ck('ambiente di sviluppo: Brevo in simulazione, nessuna chiave', ov['mode'] == 'simulazione' and ov['chiave_presente'] is False and ov['impostazioni']['enabled'] is False, str(ov)[:200])
    ck('verifica collegamento: sola lettura', sa.post(f'{API}/platform/race/comms/check').json()['chiave_presente'] is False)
    x = t.setup(adm, 'Comms Test'); rid, slug, pid = x['id'], x['slug'], x['percorsi'][0]['id']
    r = adm.put(f'{API}/race/events/{rid}', json={'percorsi': x['percorsi'] + [{'nome': '10 km', 'distanza_km': 10}], 'quote': [{'nome': 'Gratis', 'percorso_id': pid, 'fasce': [{'prezzo': 0}]}]}); x = r.json(); p2 = x['percorsi'][1]['id']
    r = adm.put(f'{API}/race/events/{rid}', json={'quote': x['quote'] + [{'nome': 'Dieci', 'percorso_id': p2, 'fasce': [{'prezzo': 0}]}]}); Q = {q['nome']: q for q in r.json()['quote']}
    adm.post(f'{API}/race/events/{rid}/stato', json={'stato': 'pubblicato'})
    E = lambda n: f'{n}{U}@example.com'
    def enroll(quota, people, buyer, marketing):
        r = requests.post(f'{API}/public/race/{slug}/orders', json={'buyer': {'nome': 'Rita', 'cognome': 'Ref' + U, 'email': buyer}, 'items': [{'quota_id': Q[quota]['id'], 'partecipanti': people}], 'prodotti': [],
                                                                    'consents': {'privacy': True, 'regolamento': True, 'minori': True, 'marketing': marketing}}); assert r.status_code == 200, r.text; return r.json()
    P = lambda n, c, em: {'nome': n, 'cognome': c + U, 'data_nascita': '1990-05-05', 'email': em, 'cellulare': '3331112222'}
    o1 = enroll('Gratis', [P('Anna', 'Uno', E('anna')), P('Bruno', 'Due', E('bruno'))], E('anna'), True)
    o2 = enroll('Dieci', [P('Carla', 'Tre', E('carla'))], E('carla'), False)
    o5 = enroll('Dieci', [P('Elio', 'Sei', '')], E('carla'), False)
    o3 = enroll('Gratis', [P('Dino', 'Quattro', E('DINO').replace('dino', 'DINO'))], E('dino'), True)
    C = lambda **p: adm.get(f'{API}/race/contacts', params=p).json()
    cs = wait(lambda: (lambda d: d if d['totale'] >= 4 and d['riepilogo']['da_sincronizzare'] == 0 else None)(C(q=U)))
    by = {c['email']: c for c in cs['contatti']}
    ck('archivio: un contatto per indirizzo, senza doppioni', cs['totale'] == 4 and set(by) == {E('anna'), E('bruno'), E('carla'), E('dino')}, str(cs['totale']))
    ck('consenso solo a chi lo ha dato in prima persona', by[E('anna')]['marketing'] and by[E('dino')]['marketing'] and not by[E('bruno')]['marketing'] and not by[E('carla')]['marketing'] and by[E('anna')]['marketing_fonte'].startswith('Iscrizione'))
    ck('partecipazioni collegate all\'evento', by[E('carla')]['eventi'][0]['evento'] == 'Comms Test' and by[E('carla')]['eventi'][0]['percorso'] == '10 km' and by[E('carla')]['eventi'][0]['stato'] == 'confermata')
    ck('filtri archivio', C(q=U, consenso='si')['totale'] == 2 and C(q=U, consenso='no')['totale'] == 2 and C(race_id=rid)['totale'] == 4 and C(q='carla' + U)['totale'] == 1)
    # ---- Brevo (simulato): cartella per organizzazione, lista per evento, lista consenso ----
    maps = {(m['kind'], m['ref']): m for m in db.race_brevo_map.find({'org_id': ORG, 'mode': 'simulazione'})}
    ev_list, mk_list, folder = maps[('evento', rid)]['brevo_id'], maps[('marketing', '')]['brevo_id'], maps[('folder', '')]['brevo_id']
    sc = lambda em: SIM.find_one({'kind': 'contact', 'email': em})
    ck('Brevo: una cartella per organizzazione e una lista per evento', maps[('folder', '')]['name'].startswith('CRMEvent Race · ') and 'Comms Test · Iscritti' in maps[('evento', rid)]['name'] and SIM.find_one({'kind': 'list', 'id': ev_list})['folder_id'] == folder)
    ck('Brevo: iscritti nella lista evento, consenso nella lista dedicata', set(sc(E('anna'))['lists']) == {ev_list, mk_list} and sc(E('bruno'))['lists'] == [ev_list] and sc(E('carla'))['lists'] == [ev_list] and sc(E('anna'))['attrs'] == {'NOME': 'Anna', 'COGNOME': 'Uno' + U})
    calls = sc(E('anna'))['calls']; rb = adm.post(f'{API}/race/contacts/rebuild').json()
    ck('riallineamento ripetuto: nessuna chiamata né doppione', rb['brevo']['errore'] == 0 and sc(E('anna'))['calls'] == calls and SIM.count_documents({'kind': 'contact', 'email': E('anna')}) == 1 and db.race_brevo_map.count_documents({'org_id': ORG, 'mode': 'simulazione', 'kind': 'folder'}) == 1, str(rb))
    reg_b = db.race_registrations.find_one({'race_id': rid, 'email': E('bruno')})
    adm.post(f'{API}/race/registrations/{reg_b["id"]}/cancel'); ck('iscrizione annullata: tolto dalla lista evento, contatto conservato', wait(lambda: sc(E('bruno'))['lists'] == []) and C(q='bruno' + U)['contatti'][0]['eventi'][0]['stato'] == 'annullata')
    # ---- comunicazioni ----
    M = lambda **b: {'tipo': 'servizio', 'oggetto': 'Info {evento}', 'testo': 'Ciao {nome} {cognome},\npercorso {percorso}. <script>alert(1)</script>', 'pulsante': 'iscrizione', 'filtri': {}, **b}
    v = adm.get(f'{API}/race/events/{rid}/comms').json(); ck('pannello comunicazioni', v['mode'] == 'simulazione' and v['messaggi'] == [] and set(v['automazioni']) == {'promemoria', 'ringraziamento'} and len(v['variabili']) == 7)
    pv = adm.post(f'{API}/race/events/{rid}/comms/preview', json=M()).json()
    ck('anteprima: destinatari, testo personalizzato e reso innocuo', pv['destinatari'] == 3 and '&lt;script&gt;' in pv['html'] and '<script' not in pv['html'] and 'Ciao Anna Uno' in pv['html'] and pv['oggetto'] == 'Info Comms Test' and '/iscrizioni/ordine/' in pv['html'], str(pv)[:300])
    ck('partecipante senza email propria: una sola email a chi lo ha iscritto', db.race_registrations.count_documents({'race_id': rid, 'stato': 'confermata'}) == 4 and pv['destinatari'] == 3 and pv['esclusi']['senza_email'] == 0)
    ck('filtro per percorso', adm.post(f'{API}/race/events/{rid}/comms/preview', json=M(filtri={'percorso_id': p2})).json()['destinatari'] == 1)
    ck('promozionale: solo chi ha dato il consenso, con disiscrizione', (lambda d: d['destinatari'] == 2 and d['esclusi']['senza_consenso'] >= 2 and '/api/public/race/disiscrizione/' in d['html'])(adm.post(f'{API}/race/events/{rid}/comms/preview', json=M(tipo='promozionale', pulsante='nessuno', filtri={'solo_evento': True})).json()))
    ck('contenuti non ammessi rifiutati', adm.post(f'{API}/race/events/{rid}/comms/preview', json=M(testo='please reply with your password')).status_code == 422 and adm.post(f'{API}/race/events/{rid}/comms', json=M(oggetto='')).status_code == 422)
    m = adm.post(f'{API}/race/events/{rid}/comms', json=M()).json(); mid = m['id']
    ck('bozza creata e modificabile', m['stato'] == 'bozza' and adm.put(f'{API}/race/comms/{mid}', json=M(oggetto='Avviso {evento}')).json()['oggetto'] == 'Avviso {evento}')
    tr = adm.post(f'{API}/race/comms/{mid}/test').json(); ck('invio di prova: solo a chi è collegato', tr['a'] == 'hosptest.admin@example.com' and tr['esito'] == 'simulato' and SIM.find_one({'kind': 'email', 'to': 'hosptest.admin@example.com', 'subject': {'$regex': '^\\[PROVA\\]'}}) is not None, str(tr))
    ck('servizio: serve la dichiarazione', adm.post(f'{API}/race/comms/{mid}/send', json={}).status_code == 422)
    r = adm.post(f'{API}/race/comms/{mid}/send', json={'dichiarazione_servizio': True}); ck('invio avviato', r.status_code == 200 and r.json()['stato'] in ('programmato', 'in_invio', 'inviato'), r.text[:200])
    d = wait(lambda: (lambda d: d if d['stato'] == 'inviato' else None)(adm.get(f'{API}/race/comms/{mid}').json()))
    ck('inviato a ogni destinatario una sola volta (simulato)', d['stato'] == 'inviato' and d['stats']['simulati'] == 3 and d['stats']['destinatari'] == 3 and sorted(x_['email'] for x_ in d['destinatari']) == sorted([E('anna'), E('carla'), E('dino')]) and sent(mid) == 3, str(d.get('stats')))
    mail = SIM.find_one({'kind': 'email', 'to': E('carla'), 'tags': f'race-msg-{mid[:12]}'})
    ck('email: nome organizzazione come mittente, dati della persona giusta', mail['subject'] == 'Avviso Comms Test' and 'Ciao Carla Tre' in mail['html'] and 'percorso 10 km' in mail['html'] and o2['token'] in mail['html'] and o1['token'] not in mail['html'] and mail['sender_name'])
    ck('secondo invio rifiutato, modifica rifiutata', adm.post(f'{API}/race/comms/{mid}/send', json={'dichiarazione_servizio': True}).status_code == 409 and adm.put(f'{API}/race/comms/{mid}', json=M()).status_code == 409 and adm.post(f'{API}/race/comms/{mid}/cancel').status_code == 409)
    db.race_messages.update_one({'id': mid}, {'$set': {'stato': 'in_invio', 'in_invio_at': '2020-01-01'}}); CRON = {'Authorization': 'Bearer ' + env['WEBHOOK_CRON_SECRET']}
    ck('attività programmate protette', requests.post(f'{API}/cron/race-comms-tick').status_code == 401 and requests.post(f'{API}/cron/race-comms-tick', headers=CRON).status_code == 200)
    ck('ripresa di un invio interrotto: nessuna email doppia', wait(lambda: db.race_messages.find_one({'id': mid})['stato'] == 'inviato') and sent(mid) == 3)
    # ---- eventi di consegna ----
    HOOK = f'{API}/brevo/webhook/{env["BREVO_WEBHOOK_TOKEN"]}'; ts = int(time.time())
    for ev_ in ('delivered', 'opened', 'opened', 'click'): requests.post(HOOK, json={'event': ev_, 'email': E('carla'), 'message-id': mail['message_id'], 'ts': ts})
    d = adm.get(f'{API}/race/comms/{mid}').json(); row = next(x_ for x_ in d['destinatari'] if x_['email'] == E('carla'))
    ck('statistiche di consegna, apertura e clic senza doppi conteggi', d['stats'].get('delivered') == 1 and d['stats'].get('opened') == 1 and d['stats'].get('clicked') == 1 and set(row['eventi']) == {'delivered', 'opened', 'clicked'}, str(d['stats']))
    ck('webhook protetto', requests.post(f'{API}/brevo/webhook/sbagliato', json={}).status_code == 401)
    # ---- promozionale, disiscrizione, mancato recapito ----
    pm = adm.post(f'{API}/race/events/{rid}/comms', json=M(tipo='promozionale', oggetto='Novità', testo='Ciao {nome}', pulsante='nessuno', filtri={'solo_evento': True})).json()
    tok = db.race_contacts.find_one({'org_id': ORG, 'email': E('dino')})['unsub_token']
    g = requests.get(f'{API}/public/race/disiscrizione/{tok}'); p_ = requests.post(f'{API}/public/race/disiscrizione/{tok}')
    ck('disiscrizione in due passaggi', 'Conferma disiscrizione' in g.text and db.race_contacts.find_one({'unsub_token': tok})['disiscritto'] is True and 'confermata' in p_.text and 'non è più valido' in requests.get(f'{API}/public/race/disiscrizione/inesistente').text)
    ck('disiscritto: tolto dalla lista consenso ma resta tra gli iscritti', wait(lambda: sc(E('dino'))['lists'] == [ev_list]))
    requests.post(HOOK, json={'event': 'hard_bounce', 'email': E('carla'), 'message-id': 'x' + U, 'ts': ts})
    r = adm.post(f'{API}/race/comms/{pm["id"]}/send', json={}); d = wait(lambda: (lambda d: d if d['stato'] == 'inviato' else None)(adm.get(f'{API}/race/comms/{pm["id"]}').json()))
    ck('promozionale: solo consenso attivo', r.status_code == 200 and [x_['email'] for x_ in d['destinatari']] == [E('anna')], str(d.get('destinatari')))
    ck('indirizzo non raggiungibile escluso anche dalle comunicazioni di servizio', (lambda v_: v_['destinatari'] == 2 and v_['esclusi']['email_non_raggiungibile'] == 2)(adm.post(f'{API}/race/events/{rid}/comms/preview', json=M()).json()))
    cid = by[E('anna')]['id']
    ck('organizzatore: può registrare il ritiro del consenso, non concederlo', adm.put(f'{API}/race/contacts/{cid}/marketing', json={'consenso': True}).status_code == 422 and adm.put(f'{API}/race/contacts/{cid}/marketing', json={'consenso': False}).status_code == 200 and C(q='anna' + U)['contatti'][0]['marketing'] is False)
    o4 = enroll('Dieci', [P('Dina', 'Cinque', E('dino'))], E('dino'), True)
    ck('nuovo consenso dopo la disiscrizione: di nuovo valido', wait(lambda: C(q='dino' + U)['contatti'][0]['marketing'] is True) and wait(lambda: set(sc(E('dino'))['lists']) == {ev_list, mk_list}))
    # ---- programmazione, annullamento, automazioni ----
    s1 = adm.post(f'{API}/race/events/{rid}/comms', json=M(oggetto='Programmata')).json()
    r = adm.post(f'{API}/race/comms/{s1["id"]}/send', json={'dichiarazione_servizio': True, 'quando': '2031-01-01T10:00:00+00:00'}); ck('invio programmato', r.json()['stato'] == 'programmato' and r.json()['programmato_per'].startswith('2031') and sent(s1["id"]) == 0)
    ck('annullamento di un invio programmato', adm.post(f'{API}/race/comms/{s1["id"]}/cancel').json()['stato'] == 'annullato')
    s2 = adm.post(f'{API}/race/events/{rid}/comms', json=M(oggetto='Scaduta')).json(); adm.post(f'{API}/race/comms/{s2["id"]}/send', json={'dichiarazione_servizio': True, 'quando': '2031-01-01T10:00:00+00:00'})
    db.race_messages.update_one({'id': s2['id']}, {'$set': {'programmato_per': '2020-01-01T00:00:00+00:00'}}); requests.post(f'{API}/cron/race-comms-tick', headers=CRON)
    ck('invio programmato eseguito all\'ora prevista', wait(lambda: db.race_messages.find_one({'id': s2['id']})['stato'] == 'inviato'))
    a = adm.put(f'{API}/race/events/{rid}/comms/automations', json={'automazioni': {'promemoria': {'attiva': True, 'giorni': 200, 'oggetto': 'Tra poco {evento}'}, 'sconosciuta': {'attiva': True}}}).json()['automazioni']
    ck('automazioni salvate e ripulite', a['promemoria']['attiva'] and a['promemoria']['giorni'] == 60 and not a['ringraziamento']['attiva'] and 'sconosciuta' not in a)
    db.race_events.update_one({'id': rid}, {'$set': {'comunicazioni.automazioni.promemoria.giorni': 200}}); requests.post(f'{API}/cron/race-comms-tick', headers=CRON)
    am = wait(lambda: db.race_messages.find_one({'race_id': rid, 'automazione': 'promemoria', 'stato': 'inviato'})); requests.post(f'{API}/cron/race-comms-tick', headers=CRON); time.sleep(2)
    ck('promemoria automatico inviato una sola volta', am is not None and am['stats']['simulati'] == 2 and db.race_messages.count_documents({'race_id': rid, 'automazione': 'promemoria'}) == 1, str(am and am.get('stats')))
    # ---- pettorali pubblicati: sito e variabile {pettorale} ----
    adm.put(f'{API}/race/events/{rid}/bibs/config', json={'modo': 'unica', 'serie': {'evento': {'da': 1}}, 'ritiro': 'Sabato al villaggio'}); adm.post(f'{API}/race/events/{rid}/bibs/generate', json={'modo': 'genera'})
    pvb = adm.post(f'{API}/race/events/{rid}/comms/preview', json=M(testo='Numero {pettorale}.')).json(); ck('pettorale non ancora pubblicato: non compare nelle email', 'Numero .' in pvb['html'])
    adm.post(f'{API}/race/events/{rid}/bibs/publish', json={'pubblica': True}); pvb = adm.post(f'{API}/race/events/{rid}/comms/preview', json=M(testo='Numero {pettorale}.')).json()
    ck('pettorale pubblicato: compare nelle email', 'Numero .' not in pvb['html'] and 'Numero ' in pvb['html'])
    sv = adm.get(f'{API}/race/events/{rid}/site').json(); osl = adm.get(f'{API}/race/identity').json()['slug']
    adm.put(f'{API}/race/events/{rid}/site', json={'slug': 'commstest' + U, 'contenuto': sv['contenuto']}); adm.post(f'{API}/race/events/{rid}/site/stato', json={'azione': 'pubblica'})
    ps = requests.get(f'{API}/public/site/{osl}/commstest{U}').json() if osl else {}
    ck('sito: avviso pettorali pubblicati, nessun nome o numero esposto', not osl or (ps['pettorali'] == {'pubblicati': True, 'ritiro': 'Sabato al villaggio'} and ('Uno' + U) not in str(ps) and E('anna') not in str(ps)))
    ck('sito sospeso dalla piattaforma: non raggiungibile', not osl or (sa.put(f'{API}/platform/race/sites/{rid}', json={'sospeso': True}).status_code == 200 and requests.get(f'{API}/public/site/{osl}/commstest{U}').status_code == 404 and sa.put(f'{API}/platform/race/sites/{rid}', json={'sospeso': False}).status_code == 200))
    # ---- limiti e sospensione (Super Admin) ----
    sa.put(f'{API}/platform/race/comms/orgs/{ORG}', json={'limite_giornaliero': 1}); s3 = adm.post(f'{API}/race/events/{rid}/comms', json=M(oggetto='Oltre limite')).json()
    ck('limite giornaliero per organizzazione', adm.post(f'{API}/race/comms/{s3["id"]}/send', json={'dichiarazione_servizio': True}).status_code == 429)
    sa.put(f'{API}/platform/race/comms/orgs/{ORG}', json={'limite_giornaliero': 5000, 'sospeso': True})
    ck('organizzazione sospesa: invii bloccati', adm.post(f'{API}/race/comms/{s3["id"]}/send', json={'dichiarazione_servizio': True}).status_code == 403 and adm.get(f'{API}/race/events/{rid}/comms').json()['sospeso'] is True)
    row = next(o for o in sa.get(f'{API}/platform/race/comms').json()['organizzazioni'] if o['org_id'] == ORG)
    ck('controllo Super Admin: volumi per organizzazione', row['sospeso'] and row['contatti'] >= 4 and row['inviati_oggi'] >= 6 and row['limite_giornaliero'] == 5000, str(row))
    sa.put(f'{API}/platform/race/comms/orgs/{ORG}', json={'sospeso': False})
    ck('attivazione Brevo senza chiave: resta in simulazione', sa.put(f'{API}/platform/race/comms/settings', json={'enabled': True}).json()['enabled'] is True and sa.get(f'{API}/platform/race/comms').json()['mode'] == 'simulazione')
    sa.put(f'{API}/platform/race/comms/settings', json={'enabled': False})
    # ---- esportazione ----
    ex = adm.get(f'{API}/race/contacts/export', params={'race_id': rid}); ck('esportazione archivio', ex.status_code == 200 and E('anna') in ex.text and ex.text.count('\n') >= 5 and 'Consenso comunicazioni' in ex.text)
    # ---- separazione tra organizzazioni e permessi ----
    db.race_contacts.insert_one({'id': 'altra' + U, 'org_id': 'org_comms_altra_test', 'email': E('anna'), 'nome': 'Altra', 'marketing': True, 'unsub_token': 'tok' + U, 'eventi': [], 'brevo': {'stato': 'sincronizzato'}})
    db.race_messages.insert_one({'id': 'msgaltra' + U, 'org_id': 'org_comms_altra_test', 'race_id': 'x', 'tipo': 'servizio', 'oggetto': 'o', 'testo': 't', 'stato': 'bozza', 'stats': {}})
    ck('separazione: contatti e messaggi di un\'altra organizzazione invisibili', C(q='Altra')['totale'] == 0 and adm.put(f'{API}/race/contacts/altra{U}/marketing', json={'consenso': False}).status_code == 404 and adm.get(f'{API}/race/comms/msgaltra{U}').status_code == 404
       and adm.post(f'{API}/race/comms/msgaltra{U}/send', json={'dichiarazione_servizio': True}).status_code == 404 and adm.post(f'{API}/race/comms/msgaltra{U}/test').status_code == 404 and C(q='anna' + U)['totale'] == 1)
    demo = db.race_events.find_one({'org_id': {'$ne': ORG}, 'site_slug': {'$type': 'string'}})
    if demo: ck('separazione: comunicazioni di un evento altrui inaccessibili', adm.get(f'{API}/race/events/{demo["id"]}/comms').status_code == 404 and adm.post(f'{API}/race/events/{demo["id"]}/comms', json=M()).status_code == 404 and C(race_id=demo['id'])['totale'] == 0)
    ck('disiscrizione via Brevo vale per l\'indirizzo', requests.post(HOOK, json={'event': 'unsubscribed', 'email': E('anna'), 'ts': ts + 5}).status_code == 200 and db.race_contacts.find_one({'id': 'altra' + U})['disiscritto'] is True)
    for who in ('hosptest.gb@example.com', 'hosptest.verdi@example.com'):
        u = login(who); ck(f'{who.split("@")[0]}: accesso negato', all(c_ == 403 for c_ in (u.get(f'{API}/race/contacts').status_code, u.get(f'{API}/race/contacts/export').status_code, u.get(f'{API}/race/events/{rid}/comms').status_code,
            u.post(f'{API}/race/events/{rid}/comms', json=M()).status_code, u.post(f'{API}/race/comms/{mid}/send', json={'dichiarazione_servizio': True}).status_code, u.get(f'{API}/race/comms/{mid}').status_code)))
    ck('senza accesso: 401; pannello piattaforma solo Super Admin', requests.get(f'{API}/race/contacts').status_code == 401 and adm.get(f'{API}/platform/race/comms').status_code == 403 and adm.put(f'{API}/platform/race/comms/settings', json={'enabled': True}).status_code == 403 and adm.post(f'{API}/platform/race/comms/check').status_code == 403)
    ck('nessuna email reale: tutto simulato', db.race_message_log.count_documents({'org_id': ORG, 'stato': 'inviato'}) == 0)
    cleanup(); print(f'RISULTATO: {sum(R)}/{len(R)} PASS')
if __name__ == '__main__':
    main()
