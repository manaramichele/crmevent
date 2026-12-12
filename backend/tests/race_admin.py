"""Event Race — indirizzi delle organizzazioni (reindirizzamento, liberazione, Super Admin) ed eliminazione/archivio eventi. Solo org_hosptest e org_hosptest2."""
import sys, requests
sys.path.insert(0, '/app/backend'); sys.path.insert(0, '/app/backend/tests')
import race_shop as t
from race_shop import API, db, ORG, U, ck, login, R
ORG2 = 'org_hosptest2'
def main():
    sa = login('manara.michele.pro@gmail.com', 'CrmEvent2026!'); adm = login('hosptest.admin@example.com'); adm2 = login('hosptest.admin2@example.com'); usr = login('hosptest.gb@example.com')
    keep = {o: (db.organizations.find_one({'id': o}) or {}).get('sito') for o in (ORG, ORG2)}; svc2 = db.org_services.find_one({'org_id': ORG2, 'service': 'race'}) or {}
    sa.put(f'{API}/platform/race/orgs/{ORG2}', json={'active': True, 'race_only': False})
    db.race_slug_history.update_many({'kind': 'org', 'org_id': {'$in': [ORG, ORG2]}}, {'$set': {'annullato': True}})
    A, B, C = 'atleticatest' + U[-5:], 'nuovotest' + U[-5:], 'altrotest' + U[-5:]
    idn = lambda s, **b: s.put(f'{API}/race/identity', json={'dati': {}, **b}); chk = lambda s, n: s.get(f'{API}/race/slug/check', params={'kind': 'org', 'name': n}).json()
    own = lambda n: sa.get(f'{API}/platform/race/slugs/check', params={'name': n}).json(); P = lambda n: requests.get(f'{API}/public/site/{n}')
    # ---- indirizzi ----
    ck('assegna indirizzo; il proprio indirizzo risulta disponibile per sé, occupato per gli altri', idn(adm, slug=A, home_attiva=True).status_code == 200 and chk(adm, A)['available'] and not chk(adm2, A)['available'] and own(A)['stato'] == 'attivo' and own(A)['org_id'] == ORG)
    r = idn(adm, slug=B); ck('cambio indirizzo: il precedente resta come reindirizzamento (predefinito)', r.status_code == 200 and r.json()['slug'] == B and r.json()['precedenti'][0] == {'old': A, 'richiesta_liberazione': False} and own(A)['stato'] == 'reindirizzamento' and own(A)['destinazione'] == '/' + B, r.text[:200])
    pa = P(A); ck('vecchio indirizzo porta al nuovo; stato e sitemap aggiornati subito', pa.status_code == 200 and pa.json().get('redirect', '').endswith('/' + B) and adm.get(f'{API}/race/status').json()['slug'] == B and f'/{B}<' in requests.get(f'{API}/public/race-sitemap.xml').text and f'/{A}<' not in requests.get(f'{API}/public/race-sitemap.xml').text, pa.text[:200])
    c2 = chk(adm2, A); ck('causa del messaggio: indirizzo trattenuto come reindirizzamento, spiegato chiaramente', not c2['available'] and 'reindirizzamento' in c2['reason'] and idn(adm2, slug=A).status_code == 409 and chk(adm, A)['available'])
    ck('organizzatore non può liberare da solo; anonimo/utente no', adm.post(f'{API}/platform/race/slugs/release', json={'org_id': ORG, 'old': A}).status_code == 403 and requests.get(f'{API}/platform/race/slugs').status_code == 401 and adm.get(f'{API}/platform/race/slugs').status_code == 403 and usr.put(f'{API}/race/identity', json={'slug': C, 'dati': {}}).status_code == 403)
    r = idn(adm, slug=C, vecchio='libera'); row = next(x for x in sa.get(f'{API}/platform/race/slugs').json()['indirizzi'] if x['org_id'] == ORG); prev = {p['old']: p for p in row['precedenti']}
    ck('richiesta di liberazione: resta reindirizzamento finché il Super Admin non autorizza', r.status_code == 200 and own(B)['stato'] == 'reindirizzamento' and prev[B]['richiesta_liberazione'] and not prev[A]['richiesta_liberazione'] and row['slug'] == C and row['stato'] == 'attivo' and row['updated_at'] and row['url'].endswith('/' + C))
    ck('Super Admin: non libera un indirizzo attivo', sa.post(f'{API}/platform/race/slugs/release', json={'org_id': ORG, 'old': C}).status_code == 409 and sa.post(f'{API}/platform/race/slugs/release', json={'org_id': ORG2, 'old': A}).status_code == 404)
    r = sa.post(f'{API}/platform/race/slugs/release', json={'org_id': ORG, 'old': A}); ck('Super Admin libera il vecchio indirizzo: subito disponibile', r.status_code == 200 and r.json()['stato'] == 'disponibile' and chk(adm2, A)['available'] and P(A).status_code == 404)
    r = idn(adm2, slug=A); ck('indirizzo liberato assegnato a un\'altra organizzazione', r.status_code == 200 and own(A)['org_id'] == ORG2 and adm2.get(f'{API}/race/status').json()['slug'] == A and adm.get(f'{API}/race/status').json()['slug'] == C)
    r = sa.put(f'{API}/platform/race/slugs/orgs/{ORG}', json={'slug': 'hosptest', 'vecchio': 'libera'}); ck('Super Admin modifica un indirizzo e libera subito il precedente', r.status_code == 200 and r.json()['org_id'] == ORG and own(C)['stato'] == 'disponibile' and own('login')['stato'] == 'riservato' and own('demo')['stato'] == 'attivo')
    ck('ritorno a un proprio vecchio indirizzo consentito', idn(adm, slug=B).status_code == 200 and own(B)['stato'] == 'attivo' and own('hosptest')['stato'] == 'reindirizzamento')
    acts = [a['action'] for a in db.audit_logs.find({'org_id': ORG, 'action': {'$in': ['race_slug_changed', 'race_slug_released']}}).sort('created_at', -1).limit(8)]; ck('modifiche registrate', 'race_slug_released' in acts and acts.count('race_slug_changed') >= 3)
    # ---- eventi: archivio ed eliminazione ----
    E = lambda s=adm: {e['id']: e for e in s.get(f'{API}/race/events').json()}
    x = t.setup(adm, 'Elimina Test Vuoto'); rid = x['id']; eid = x['event_id']
    info = adm.get(f'{API}/race/events/{rid}/delete-info').json(); ck('evento vuoto creato in Race: eliminabile, non condiviso', info['eliminabile'] and not info['condiviso'] and info['creato_in_race'] and len(info['rimossi']) >= 5)
    ck('altra organizzazione / utente senza permesso / anonimo non eliminano', adm2.delete(f'{API}/race/events/{rid}').status_code == 404 and adm2.get(f'{API}/race/events/{rid}/delete-info').status_code == 404 and usr.delete(f'{API}/race/events/{rid}').status_code == 403 and requests.delete(f'{API}/race/events/{rid}').status_code == 401 and adm2.post(f'{API}/race/events/{rid}/archive', json={'archiviato': True}).status_code == 404)
    ck('archivia e ripristina', adm.post(f'{API}/race/events/{rid}/archive', json={'archiviato': True}).status_code == 200 and E()[rid]['archiviato'] is True and adm.post(f'{API}/race/events/{rid}/archive', json={'archiviato': False}).status_code == 200 and E()[rid]['archiviato'] is False)
    ck('eliminazione definitiva evento vuoto', adm.delete(f'{API}/race/events/{rid}', params={'modo': 'tutto'}).status_code == 200 and rid not in E() and db.events.find_one({'id': eid}) is None and adm.get(f'{API}/race/events/{rid}').status_code == 404)
    # pubblicato con sito, prodotto e bozza di comunicazione, senza iscritti
    x = t.setup(adm, 'Elimina Test Pubblicato'); rid = x['id']; eid = x['event_id']; pid = x['percorsi'][0]['id']; slug = x['slug']
    adm.put(f'{API}/race/events/{rid}', json={'quote': [{'nome': 'Gratis', 'percorso_id': pid, 'fasce': [{'prezzo': 0}]}]}); adm.post(f'{API}/race/events/{rid}/stato', json={'stato': 'pubblicato'})
    v = adm.get(f'{API}/race/events/{rid}/site').json(); adm.put(f'{API}/race/events/{rid}/site', json={'slug': 'eliminatest', 'contenuto': v['contenuto']}); adm.put(f'{API}/race/events/{rid}/site', json={'slug': 'eliminatest2', 'contenuto': v['contenuto']}); adm.post(f'{API}/race/events/{rid}/site/stato', json={'azione': 'pubblica'})
    adm.post(f'{API}/race/events/{rid}/products', json={'nome': 'Maglia test', 'prezzo': 0, 'tipo': 'prodotto'}); adm.post(f'{API}/race/events/{rid}/comms', json={'tipo': 'servizio', 'oggetto': 'Bozza', 'testo': 'Testo', 'pulsante': 'nessuno', 'filtri': {}})
    ck('preparazione: sito pubblicato e reindirizzamento evento', P(f'{B}/eliminatest2').status_code == 200 and P(f'{B}/eliminatest').json().get('redirect') and requests.get(f'{API}/public/race/{slug}').status_code == 200)
    ck('«rimuovi da Event Race»: l\'evento resta in CRMEvent', adm.delete(f'{API}/race/events/{rid}', params={'modo': 'race'}).status_code == 200 and db.events.find_one({'id': eid}) is not None and rid not in E())
    ck('rimossi sito, indirizzi, prodotti, comunicazioni; link pubblici spenti', P(f'{B}/eliminatest2').status_code == 404 and P(f'{B}/eliminatest').status_code == 404 and requests.get(f'{API}/public/race/{slug}').status_code == 404 and db.race_products.count_documents({'race_id': rid}) == 0 and db.race_messages.count_documents({'race_id': rid}) == 0 and db.race_slug_history.count_documents({'race_id': rid}) == 0)
    x2 = adm.post(f'{API}/race/events', json={'event_id': eid}).json(); v = adm.get(f'{API}/race/events/{x2["id"]}/site').json()
    ck('stesso evento ricollegabile e stesso indirizzo riutilizzabile', 'id' in x2 and adm.put(f'{API}/race/events/{x2["id"]}/site', json={'slug': 'eliminatest2', 'contenuto': v['contenuto']}).status_code == 200)
    db.volunteers_test_marker.insert_one({'event_id': eid, 'org_id': ORG, 'test': True}); info = adm.get(f'{API}/race/events/{x2["id"]}/delete-info').json()
    ck('evento con dati CRMEvent: solo «rimuovi da Event Race»', info['condiviso'] and info['eliminabile'] and adm.delete(f'{API}/race/events/{x2["id"]}', params={'modo': 'tutto'}).status_code == 409 and adm.delete(f'{API}/race/events/{x2["id"]}').status_code == 200 and db.events.find_one({'id': eid}) is not None)
    db.volunteers_test_marker.drop(); db.events.delete_one({'id': eid, 'org_id': ORG, 'origine': 'race'})
    # con iscrizioni
    x = t.setup(adm, 'Elimina Test Iscritti'); rid = x['id']; pid = x['percorsi'][0]['id']
    q = adm.put(f'{API}/race/events/{rid}', json={'quote': [{'nome': 'Gratis', 'percorso_id': pid, 'fasce': [{'prezzo': 0}]}, {'nome': 'Paga', 'percorso_id': pid, 'fasce': [{'prezzo': 5}]}]}).json()['quote']; adm.post(f'{API}/race/events/{rid}/stato', json={'stato': 'pubblicato'})
    o = lambda qi, n: requests.post(f'{API}/public/race/{x["slug"]}/orders', json={'buyer': {'nome': n, 'cognome': 'Del' + U, 'email': f'{n.lower()}{U}@example.com'}, 'items': [{'quota_id': q[qi]['id'], 'partecipanti': [{'nome': n, 'cognome': 'Del' + U, 'data_nascita': '1990-01-01', 'email': f'{n.lower()}{U}@example.com'}]}], 'prodotti': [], 'consents': {'privacy': True, 'regolamento': True}})
    r1 = o(0, 'Uno'); r2 = o(1, 'Due'); info = adm.get(f'{API}/race/events/{rid}/delete-info').json()
    ck('evento con iscrizioni e pagamento in attesa: eliminazione rifiutata', r1.status_code == 200 and r2.status_code == 200 and not info['eliminabile'] and info['iscrizioni'] == 2 and adm.delete(f'{API}/race/events/{rid}').status_code == 409 and adm.delete(f'{API}/race/events/{rid}', params={'modo': 'tutto'}).status_code == 409 and sa.delete(f'{API}/race/events/{rid}', headers={'X-Org-Id': ORG}).status_code == 409)
    reg = db.race_registrations.find_one({'race_id': rid, 'stato': 'confermata'}); adm.post(f'{API}/race/registrations/{reg["id"]}/cancel')
    ck('anche con iscrizioni annullate lo storico protegge l\'evento', adm.delete(f'{API}/race/events/{rid}').status_code == 409)
    ck('annulla evento e archivia: iscrizioni chiuse, storico conservato, fuori dall\'elenco operativo', adm.post(f'{API}/race/events/{rid}/stato', json={'stato': 'annullato'}).status_code == 200 and requests.get(f'{API}/public/race/{x["slug"]}').status_code in (200, 404) and o(0, 'Tre').status_code != 200
       and adm.post(f'{API}/race/events/{rid}/archive', json={'archiviato': True}).status_code == 200 and E()[rid]['archiviato'] and db.race_registrations.count_documents({'race_id': rid}) == 2 and adm.post(f'{API}/race/events/{rid}/stato', json={'stato': 'pubblicato'}).status_code == 409)
    demo = db.race_events.find_one({'demo': True}); ck('evento dimostrativo e di altre organizzazioni protetti', demo is None or (adm.delete(f'{API}/race/events/{demo["id"]}').status_code == 404 and db.race_events.find_one({'id': demo['id']}) is not None))
    acts = {a['action'] for a in db.audit_logs.find({'org_id': ORG, 'action': {'$regex': '^race_event_(deleted|removed|archived|restored)$'}}).sort('created_at', -1).limit(20)}; ck('operazioni registrate con utente, organizzazione ed evento', acts == {'race_event_deleted', 'race_event_removed', 'race_event_archived', 'race_event_restored'})
    # ---- ripristino dati di prova ----
    for y in db.race_events.find({'org_id': ORG, 'slug': {'$regex': '^elimina-test'}}):
        for c in ('race_registrations', 'race_orders', 'race_locks'): db[c].delete_many({'race_id': y['id']})
        db.race_contacts.delete_many({'org_id': ORG, 'email': {'$regex': U + '@example\\.com$'}}); db.race_slug_history.delete_many({'org_id': ORG, 'race_id': y['id']})
        db.events.delete_one({'id': y['event_id'], 'org_id': ORG, 'origine': 'race'}); db.race_events.delete_one({'id': y['id'], 'org_id': ORG})
    db.race_slug_history.delete_many({'kind': 'org', 'org_id': {'$in': [ORG, ORG2]}, 'old': {'$in': [A, B, C, 'hosptest']}})
    for o_, s_ in keep.items(): db.organizations.update_one({'id': o_}, {'$set': {'sito': s_}} if s_ else {'$unset': {'sito': ''}})
    sa.put(f'{API}/platform/race/orgs/{ORG2}', json={'active': bool(svc2.get('active')), 'race_only': bool(svc2.get('race_only'))})
    print(f'RISULTATO: {sum(R)}/{len(R)} PASS')
if __name__ == '__main__':
    main()
