"""CRMEvent Race — pettorali: generazione casuale (500 e 6.000), numerazioni, modifica, scambio, pubblicazione, esportazione, permessi. Solo org_hosptest."""
import io, csv, time, uuid, requests
from concurrent.futures import ThreadPoolExecutor
from pymongo import MongoClient
from dotenv import dotenv_values
from openpyxl import load_workbook
env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + '/api'
ORG = 'org_hosptest'; R = []; U = str(int(time.time()))[-6:]
def ck(name, cond, extra=''):
    R.append(bool(cond)); print(('PASS' if cond else 'FAIL'), name, extra if not cond else '')
def login(email, pw='HospTest2026!'):
    s = requests.Session(); r = s.post(API + '/auth/login', json={'email': email, 'password': pw}); assert r.status_code == 200, r.text; return s
def cleanup():
    for x in db.race_events.find({'org_id': ORG, 'slug': {'$regex': '^bib-test'}}):
        for c in ('race_registrations', 'race_orders', 'race_locks', 'race_bib_log', 'race_errors'): db[c].delete_many({'race_id': x['id']})
        db.race_counters.delete_many({'_id': {'$regex': '^' + x['id']}}); db.events.delete_one({'id': x['event_id'], 'origine': 'race'}); db.race_events.delete_one({'id': x['id']})
def mk(adm, nome, percorsi):
    x = adm.post(API + '/race/events', json={'nome': nome}).json(); rid = x['id']; pid = x['percorsi'][0]['id']
    ps = [{'id': pid, 'nome': percorsi[0], 'distanza_km': 5}] + [{'nome': n, 'distanza_km': 10} for n in percorsi[1:]]
    r = adm.put(f'{API}/race/events/{rid}', json={'evento': {'data_inizio': '2027-12-19', 'citta': 'Pisa'}, 'mode': 'avanzata', 'percorsi': ps}); assert r.status_code == 200, r.text
    return r.json()
def seed(x, counts, stato='confermata', start=0, tag='S'):
    """Inserisce iscritti direttamente nel database (dati di prova) in ordine alfabetico e cronologico."""
    docs, i = [], start
    for p, n in zip(x['percorsi'], counts):
        for _ in range(n):
            i += 1; oid = uuid.uuid4().hex
            docs.append({'id': uuid.uuid4().hex, 'org_id': ORG, 'race_id': x['id'], 'event_id': x['event_id'], 'order_id': oid, 'ordine': f'BIB-{i:06d}', 'numero': f'{i:05d}',
                         'nome': f'Nome{i:05d}', 'cognome': f'{tag}{i:05d}', 'email': f'bib{i}@example.com', 'cellulare': '', 'dati': {'nome': f'Nome{i:05d}', 'cognome': f'{tag}{i:05d}', 'data_nascita': '1990-05-17', 'genere': 'Donna' if i % 2 else 'Uomo', 'societa': 'ASD Test' if i % 3 == 0 else ''},
                         'percorso_id': p['id'], 'percorso': p['nome'], 'categoria_id': None, 'categoria': None, 'quota_id': 'q', 'quota': 'Iscrizione', 'importo': 0, 'minore': False, 'gruppo': 'Gruppo Test' if i % 5 == 0 else None,
                         'acquirente': f'Nome{i:05d} {tag}{i:05d}', 'stato': stato, 'pagamento': 'non_dovuto', 'simulato': False, 'created_at': f'2026-12-01T10:{i // 60 % 60:02d}:{i % 60:02d}+00:00'})
    db.race_registrations.insert_many(docs)
    db.race_orders.insert_many([{'id': d['order_id'], 'org_id': ORG, 'race_id': x['id'], 'token': 'bt' + uuid.uuid4().hex, 'numero': d['ordine'], 'stato': 'confermato', 'simulato': False, 'totale': 0, 'buyer': {'nome': d['nome'], 'cognome': d['cognome'], 'email': d['email']},
                                 'righe': [], 'pagamento': {'stato': 'non_dovuto'}, 'hold_expires_at': None, 'riserve': {}, 'storico': []} for d in docs])
    return docs
def bibs_of(rid, **f): return list(db.race_registrations.find({'race_id': rid, 'pettorale': {'$type': 'number'}, **f}, {'_id': 0}))
def inversions(nums):
    return sum(1 for a, b in zip(nums, nums[1:]) if a > b) / max(1, len(nums) - 1)

def main():
    sa = login('manara.michele.pro@gmail.com', 'CrmEvent2026!'); adm = login('hosptest.admin@example.com')
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True}); cleanup()
    G = lambda rid, modo, **kw: adm.post(f'{API}/race/events/{rid}/bibs/generate', json={'modo': modo, **kw})
    S = lambda rid: adm.get(f'{API}/race/events/{rid}/bibs').json()
    C = lambda rid, **b: adm.put(f'{API}/race/events/{rid}/bibs/config', json=b)
    B = lambda g, n, sw=False: adm.put(f'{API}/race/registrations/{g["id"]}/bib', json={'pettorale': n, 'scambia': sw})
    # ---------- A. numerazione unica, 500 iscritti ----------
    x = mk(adm, 'Bib Test Unica', ['5 km']); rid = x['id']
    docs = seed(x, [500]); seed(x, [3], stato='in_attesa', start=9000, tag='W'); seed(x, [2], stato='annullata', start=9100, tag='X')
    s = S(rid); ck('nessun pettorale assegnato in iscrizione', s['assegnati'] == 0 and s['stato'] == 'da_assegnare' and s['confermati'] == 500 and s['da_assegnare'] == 500, str({k: s[k] for k in ('assegnati', 'stato', 'confermati')}))
    ck('codice iscrizione distinto dal pettorale', all('pettorale' not in d for d in db.race_registrations.find({'race_id': rid}).limit(5)))
    ck('numero finale minore di quello iniziale rifiutato', C(rid, modo='unica', serie={'evento': {'da': 100, 'a': 50}}).status_code == 422)
    ck('elenco numeri non valido rifiutato', C(rid, modo='unica', serie={'evento': {'da': 1, 'riservati': '1-x'}}).status_code == 422)
    r = C(rid, modo='unica', serie={'evento': {'da': 101, 'riservati': '101-110', 'esclusi': '113, 117, 200-204'}}, ritiro='Sabato 15-19 al villaggio gara')
    ck('configurazione salvata', r.status_code == 200 and r.json()['config']['serie']['evento']['da'] == 101, r.text[:200])
    ck('pubblicazione senza pettorali rifiutata', adm.post(f'{API}/race/events/{rid}/bibs/publish', json={'pubblica': True}).status_code == 409)
    r = G(rid, 'genera'); s = r.json()
    ck('generazione 500', r.status_code == 200 and s['assegnati_ora'] == 500 and s['assegnati'] == 500 and s['da_assegnare'] == 0 and s['stato'] == 'assegnati', r.text[:200])
    got = bibs_of(rid); nums = [g['pettorale'] for g in got]
    skip = set(range(101, 111)) | {113, 117} | set(range(200, 205))
    exp = [n for n in range(101, 101 + 500 + len(skip)) if n not in skip][:500]
    ck('500: nessun duplicato', len(set(nums)) == 500)
    ck('500: parte dal numero iniziale, salta riservati ed esclusi, numeri contigui', sorted(nums) == exp, f'{sorted(nums)[:5]} {sorted(nums)[-3:]}')
    ck('riepilogo primo/ultimo', s['primo'] == exp[0] and s['ultimo'] == exp[-1])
    ck('solo iscritti confermati', all(g['stato'] == 'confermata' for g in got))
    by = {g['id']: g['pettorale'] for g in got}; seq = [by[d['id']] for d in docs]
    ck('ordine casuale (né cronologico né alfabetico)', 0.4 < inversions(seq) < 0.6, str(inversions(seq)))
    ck('seconda «Genera» rifiutata', G(rid, 'genera').status_code == 409)
    ck('«Assegna mancanti» senza mancanti rifiutata', G(rid, 'mancanti').status_code == 409)
    # modifica manuale
    a, b = docs[0], docs[1]; na, nb = by[a['id']], by[b['id']]
    r = B(a, nb); d = r.json().get('detail', {})
    ck('numero già assegnato: mostra il titolare e propone lo scambio', r.status_code == 409 and d['holder']['cognome'] == b['cognome'] and d['can_swap'] is True and b['nome'] in d['message'], r.text[:200])
    ck('nessuna modifica senza conferma', db.race_registrations.find_one({'id': a['id']})['pettorale'] == na)
    r = B(a, nb, True); ck('scambio', r.status_code == 200 and db.race_registrations.find_one({'id': a['id']})['pettorale'] == nb and db.race_registrations.find_one({'id': b['id']})['pettorale'] == na, r.text[:200])
    ck('numero escluso rifiutato', B(a, 113).status_code == 422)
    ck('numero fuori intervallo rifiutato', B(a, 5).status_code == 422)
    r = B(a, 105); ck('assegnazione di un numero riservato', r.status_code == 200 and db.race_registrations.find_one({'id': a['id']})['pettorale_manuale'] is True)
    r = B(a, 9000); ck('assegnazione manuale di un numero disponibile', r.status_code == 200)
    r = B(b, None); ck('rimozione pettorale', r.status_code == 200 and 'pettorale' not in db.race_registrations.find_one({'id': b['id']}))
    w = db.race_registrations.find_one({'race_id': rid, 'stato': 'in_attesa'}); ck('pettorale a iscrizione non confermata rifiutato', B(w, 9001).status_code == 409)
    ck('nessun duplicato dopo le modifiche', len({g['pettorale'] for g in bibs_of(rid)}) == len(bibs_of(rid)) == 499)
    log = S(rid)['storico']; acts = {h['azione'] for h in log}
    ck('storico delle modifiche', {'Pettorali scambiati', 'Pettorale modificato', 'Pettorale rimosso', 'Pettorali generati', 'Numerazione configurata'} <= acts, str(acts))
    # ricerca, filtri, ordinamento
    L = lambda **p: adm.get(f'{API}/race/registrations', params={'race_id': rid, 'limit': 5000, **p}).json()
    ck('ricerca per numero di pettorale', any(g['id'] == a['id'] for g in L(q='9000')['items']))
    ck('ricerca per cognome', L(q=a['cognome'])['total'] == 1)
    ck('filtro pettorale mancante', L(pettorale='mancante', stato='confermata')['total'] == 1)
    ck('filtro pettorale assegnato', L(pettorale='assegnato')['total'] == 499)
    ck('filtro pubblicato (non ancora pubblicati)', L(pettorale='pubblicato')['total'] == 0)
    rg = L(bib_da=150, bib_a=159)['items']; ck('filtro intervallo numerico', len(rg) == 10 and all(150 <= g['pettorale'] <= 159 for g in rg), str(len(rg)))
    asc = [g['pettorale'] for g in L(sort='pettorale_asc')['items']]; desc = [g['pettorale'] for g in L(sort='pettorale_desc', pettorale='assegnato')['items']]
    ck('ordinamento crescente e decrescente', asc == sorted(asc) and desc == sorted(desc, reverse=True) and len(asc) == 499)
    # iscrizioni successive alla generazione
    before = {g['id']: g['pettorale'] for g in bibs_of(rid)}
    new = seed(x, [20], start=600, tag='N')
    s = S(rid); ck('nuovi iscritti: 21 da assegnare', s['da_assegnare'] == 21 and s['assegnati'] == 499)
    r = G(rid, 'mancanti'); ck('assegna pettorali mancanti', r.status_code == 200 and r.json()['assegnati_ora'] == 21, r.text[:200])
    after = {g['id']: g['pettorale'] for g in bibs_of(rid)}
    ck('pettorali già assegnati invariati', all(after[k] == v for k, v in before.items()))
    ck('nuovi numeri validi e senza duplicati', len(set(after.values())) == 520 and all(after[d['id']] not in skip and after[d['id']] >= 101 for d in new))
    # numeri esauriti
    C(rid, modo='unica', serie={'evento': {'da': 101, 'a': 640, 'riservati': '101-110', 'esclusi': '113, 117, 200-204'}}, ritiro='Sabato 15-19 al villaggio gara')
    seed(x, [30], start=700, tag='T'); s = S(rid)
    ck('avviso numeri insufficienti', s['serie'][0]['insufficienti'] is True and s['disponibili'] is not None and s['disponibili'] < 30, str(s['disponibili']))
    r = G(rid, 'mancanti'); ck('assegnazione bloccata con messaggio chiaro, nulla assegnato', r.status_code == 409 and 'Amplia' in r.text and S(rid)['da_assegnare'] == 30, r.text[:200])
    C(rid, modo='unica', serie={'evento': {'da': 101, 'a': 2000, 'riservati': '101-110', 'esclusi': '113, 117, 200-204'}}, ritiro='Sabato 15-19 al villaggio gara')
    ck('dopo aver ampliato l\'intervallo', G(rid, 'mancanti').json().get('assegnati_ora') == 30)
    # pubblicazione
    tok = db.race_orders.find_one({'id': a['order_id']})['token']; g0 = db.race_registrations.find_one({'id': a['id']})
    P = lambda: requests.get(f'{API}/public/race/orders/{tok}').json()
    ck('partecipante: pettorale non visibile prima della pubblicazione', P()['partecipanti'][0]['pettorale'] is None and P()['partecipanti'][0]['numero'] == g0['numero'])
    ck('comunicazione prima della pubblicazione rifiutata', adm.post(f'{API}/race/events/{rid}/bibs/notify').status_code == 409)
    r = adm.post(f'{API}/race/events/{rid}/bibs/publish', json={'pubblica': True}); ck('pubblica pettorali', r.status_code == 200 and r.json()['stato'] == 'pubblicati')
    p = P(); ck('partecipante: pettorale e ritiro visibili dopo la pubblicazione', p['partecipanti'][0]['pettorale'] == 9000 and 'villaggio' in p['pettorali']['ritiro'], str(p['partecipanti']))
    ck('filtro pubblicato', L(pettorale='pubblicato')['total'] == 550)
    ck('nessuna email inviata dalla pubblicazione', not any(h['azione'].startswith('Comunicazione') for h in S(rid)['storico']))
    r = B(a, 1999); ck('modifica dopo la pubblicazione con avviso', r.status_code == 200 and 'pubblicati' in (r.json().get('avviso') or ''))
    r = adm.post(f'{API}/race/events/{rid}/bibs/notify'); ck('invio comunicazione avviato', r.status_code == 200 and r.json()['ordini'] == 550, r.text[:200])
    for _ in range(60):
        iv = S(rid)['config'].get('invio') or {}
        if iv.get('stato') == 'completato': break
        time.sleep(1)
    ck('comunicazione completata, nessuna email a indirizzi di prova', iv.get('stato') == 'completato' and iv.get('inviate') == 0 and iv.get('non_spedite') == 550, str(iv))
    ck('secondo invio: nessuno da avvisare', adm.post(f'{API}/race/events/{rid}/bibs/notify').status_code == 409 and S(rid)['da_comunicare'] == 0)
    B(a, 1998); ck('dopo una modifica: 1 da ricomunicare', S(rid)['da_comunicare'] == 1)
    # annullamento libera il numero
    vict = new[0]; nv = db.race_registrations.find_one({'id': vict['id']})['pettorale']
    ck('annullamento iscrizione libera il pettorale', adm.post(f'{API}/race/registrations/{vict["id"]}/cancel').status_code == 200 and not db.race_registrations.find_one({'race_id': rid, 'pettorale': nv}))
    # esportazione
    r = adm.get(f'{API}/race/events/{rid}/bibs/export', params={'formato': 'csv'}); rows = list(csv.reader(io.StringIO(r.content.decode('utf-8-sig')), delimiter=';'))
    ck('CSV: intestazioni', r.status_code == 200 and rows[0] == ['Pettorale', 'Nome', 'Cognome', 'Data di nascita', 'Sesso', 'Percorso', 'Categoria', 'Società sportiva', 'Gruppo', 'Tempo dichiarato', 'Codice iscrizione', 'Numero ordine', 'Stato iscrizione'], str(rows[0]))
    ck('CSV: 549 confermati in ordine di pettorale', len(rows) == 550 and [int(x_[0]) for x_ in rows[1:]] == sorted(int(x_[0]) for x_ in rows[1:]), str(len(rows)))
    ck('CSV: dati (data, sesso, codice, stato)', rows[1][3] == '17/05/1990' and rows[1][4] in ('Donna', 'Uomo') and len(rows[1][10]) == 5 and rows[1][12] == 'Confermata')
    r = adm.get(f'{API}/race/events/{rid}/bibs/export', params={'formato': 'xlsx'}); ws = load_workbook(io.BytesIO(r.content)).active; xr = list(ws.iter_rows(values_only=True))
    ck('Excel: 549 righe con pettorale numerico', r.status_code == 200 and len(xr) == 550 and isinstance(xr[1][0], int) and xr[0][0] == 'Pettorale')
    # rigenerazione
    ck('rigenerazione senza conferma rifiutata', G(rid, 'rigenera').status_code == 422)
    man = {g['id']: g['pettorale'] for g in bibs_of(rid, pettorale_manuale=True)}; old = {g['id']: g['pettorale'] for g in bibs_of(rid)}
    r = G(rid, 'rigenera', conferma=True, mantieni_manuali=True); new_ = {g['id']: g['pettorale'] for g in bibs_of(rid)}
    ck('rigenerazione completa', r.status_code == 200 and r.json()['assegnati_ora'] == 549 - len(man) and len(set(new_.values())) == 549, r.text[:200])
    ck('pettorali manuali mantenuti', len(man) >= 1 and all(new_[k] == v for k, v in man.items()))
    ck('numeri cambiati', sum(1 for k in old if old[k] != new_[k]) > 400)
    r = G(rid, 'rigenera', conferma=True, mantieni_manuali=False); ck('rigenerazione senza mantenere i manuali', r.json()['assegnati_ora'] == 549 and not bibs_of(rid, pettorale_manuale=True))
    ck('rigenerazione nello storico', sum(1 for h in S(rid)['storico'] if h['azione'] == 'Pettorali rigenerati') == 2)
    ck('ritiro pubblicazione', adm.post(f'{API}/race/events/{rid}/bibs/publish', json={'pubblica': False}).json()['stato'] == 'assegnati' and P()['partecipanti'][0]['pettorale'] is None)
    # ---------- B. numerazione per percorso, 6.000 iscritti ----------
    y = mk(adm, 'Bib Test Percorsi', ['Maratona', 'Mezza maratona', 'Christmas Run']); yid = y['id']; pm, ph, pc = [p['id'] for p in y['percorsi']]
    ydocs = seed(y, [2500, 2700, 800])
    ck('intervalli sovrapposti rifiutati', C(yid, modo='percorso', serie={pm: {'da': 1, 'a': 3500}, ph: {'da': 3001, 'a': 5700}, pc: {'da': 6001}}).status_code == 422)
    ck('intervallo aperto sovrapposto rifiutato', C(yid, modo='percorso', serie={pm: {'da': 1}, ph: {'da': 3001, 'a': 5700}, pc: {'da': 6001}}).status_code == 422)
    r = C(yid, modo='percorso', serie={pm: {'da': 1, 'a': 2500}, ph: {'da': 3001, 'a': 5700}, pc: {'da': 6001, 'a': 6800}})
    ck('numerazione per percorso salvata', r.status_code == 200 and [s_['iscritti'] for s_ in r.json()['serie']] == [2500, 2700, 800], r.text[:200])
    with ThreadPoolExecutor(5) as ex: res = list(ex.map(lambda _: G(yid, 'genera'), range(5)))
    codes = sorted(r.status_code for r in res); ck('generazioni contemporanee: una sola eseguita', codes == [200, 409, 409, 409, 409], str(codes))
    t0 = time.time(); got = bibs_of(yid); nums = [g['pettorale'] for g in got]
    ck('6.000: tutti assegnati senza duplicati', len(nums) == 6000 and len(set(nums)) == 6000, str(len(nums)))
    per = {k: sorted(g['pettorale'] for g in got if g['percorso_id'] == k) for k in (pm, ph, pc)}
    ck('6.000: intervalli per percorso rispettati', per[pm] == list(range(1, 2501)) and per[ph] == list(range(3001, 5701)) and per[pc] == list(range(6001, 6801)))
    by = {g['id']: g['pettorale'] for g in got}; seq = [by[d['id']] for d in ydocs if d['percorso_id'] == ph]
    ck('6.000: distribuzione casuale', 0.45 < inversions(seq) < 0.55, str(inversions(seq)))
    s = S(yid); ck('riepilogo per percorso', s['primo'] == 1 and s['ultimo'] == 6800 and s['disponibili'] == 0 and [s_['ultimo'] for s_ in s['serie']] == [2500, 5700, 6800], str(s['disponibili']))
    t1 = time.time(); r = G(yid, 'rigenera', conferma=True); dtm = time.time() - t1
    ck(f'6.000: rigenerazione completa ({dtm:.1f}s)', r.status_code == 200 and r.json()['assegnati_ora'] == 6000 and len({g["pettorale"] for g in bibs_of(yid)}) == 6000 and dtm < 60, r.text[:200])
    m1, h1 = ydocs[0], ydocs[2500]
    r = B(m1, by[h1['id']] if False else db.race_registrations.find_one({'id': h1['id']})['pettorale'], True)
    ck('scambio tra numerazioni diverse non consentito', r.status_code == 409 and r.json()['detail']['can_swap'] is False, r.text[:200])
    ck('numero di un altro percorso rifiutato', B(m1, 7000).status_code == 422)
    seed(y, [0, 0, 1], start=8000, tag='Z'); r = G(yid, 'mancanti')
    ck('per percorso: intervallo esaurito segnalato', r.status_code == 409 and 'Christmas Run' in r.text, r.text[:200])
    r = adm.get(f'{API}/race/events/{yid}/bibs/export', params={'formato': 'xlsx'}); ck('Excel con 6.001 iscritti', r.status_code == 200 and len(list(load_workbook(io.BytesIO(r.content), read_only=True).active.iter_rows())) == 6002)
    # ---------- C. permessi e separazione ----------
    for who in ('hosptest.gb@example.com', 'hosptest.verdi@example.com'):
        u = login(who)
        ck(f'{who.split("@")[0]}: accesso negato', all(c == 403 for c in (u.get(f'{API}/race/events/{rid}/bibs').status_code, u.post(f'{API}/race/events/{rid}/bibs/generate', json={'modo': 'mancanti'}).status_code,
            u.put(f'{API}/race/registrations/{a["id"]}/bib', json={'pettorale': 1}).status_code, u.get(f'{API}/race/events/{rid}/bibs/export').status_code)))
    anon = requests.Session(); ck('senza accesso: 401', anon.get(f'{API}/race/events/{rid}/bibs').status_code == 401 and anon.post(f'{API}/race/events/{rid}/bibs/publish', json={}).status_code == 401)
    demo = db.race_events.find_one({'demo': True}); dreg = db.race_registrations.find_one({'race_id': demo['id'], 'stato': 'confermata'})
    ck('altra organizzazione: evento non raggiungibile', demo['org_id'] != ORG and all(c == 404 for c in (adm.get(f'{API}/race/events/{demo["id"]}/bibs').status_code, adm.post(f'{API}/race/events/{demo["id"]}/bibs/generate', json={'modo': 'genera'}).status_code,
        adm.put(f'{API}/race/events/{demo["id"]}/bibs/config', json={'modo': 'unica'}).status_code, adm.get(f'{API}/race/events/{demo["id"]}/bibs/export').status_code, adm.post(f'{API}/race/events/{demo["id"]}/bibs/publish', json={}).status_code)))
    ck('altra organizzazione: iscritto non modificabile', adm.put(f'{API}/race/registrations/{dreg["id"]}/bib', json={'pettorale': 1}).status_code == 404 and 'pettorale' not in db.race_registrations.find_one({'id': dreg['id']}))
    ck('stesso numero ammesso in eventi diversi', db.race_registrations.count_documents({'pettorale': 150}) >= 2)
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': False})
    ck('modulo disattivato: pettorali non accessibili', adm.get(f'{API}/race/events/{rid}/bibs').status_code == 403)
    sa.put(f'{API}/platform/race/orgs/{ORG}', json={'active': True})
    ck('riattivazione: pettorali conservati', S(yid)['assegnati'] == 6000)
    cleanup()
    print(f'RISULTATO: {sum(R)}/{len(R)} PASS')

if __name__ == '__main__':
    main()
