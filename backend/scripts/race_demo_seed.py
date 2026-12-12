"""Christmas Run DEMO nell'organizzazione «Demo»: ripetibile; tocca solo i propri dati (demo:true, race_demo_xmas)."""
import random, uuid, secrets, sys
from datetime import datetime, timedelta, timezone
from pymongo import MongoClient
from dotenv import dotenv_values
sys.path.insert(0, '/app/backend')
import race as R
env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
ORG, EV, RID, SLUG = 'b7f40862230441b9a0bedabefe8dab49', 'demo_evt_xmas', 'race_demo_xmas', 'christmas-run-demo'
assert db.organizations.find_one({'id': ORG, 'nome': 'Demo'}), 'Organizzazione Demo non trovata'
now = datetime.now(timezone.utc); iso = lambda d: d.isoformat()
day = (now + timedelta(days=9)).date().isoformat()
db.org_services.update_one({'org_id': ORG, 'service': 'race'}, {'$set': {'active': True, 'race_only': False, 'updated_at': iso(now), 'billing': 'attivazione_super_admin', 'activated_by': 'race_demo_seed'},
                                                                 '$setOnInsert': {'activated_at': iso(now)}}, upsert=True)
db.events.update_one({'org_id': ORG, 'id': EV}, {'$set': {'nome': 'Christmas Run DEMO', 'data_inizio': day, 'data_fine': day, 'ora_inizio': '10:00', 'localita': 'Piazza Maggiore', 'citta': 'Bologna',
    'provincia': 'BO', 'tipologia': 'Christmas Run', 'stato': 'pianificato', 'nazione': 'Italia', 'origine': 'race', 'updated_at': iso(now)}, '$setOnInsert': {'created_at': iso(now)}}, upsert=True)
P = 'xmas_5km'
quote = [
    {'id': 'xmas_adulto', 'nome': 'Adulto', 'descrizione': 'Pettorale ricordo e ristoro finale', 'percorso_id': P, 'categoria_id': None, 'tipo': 'singola', 'persone': 1, 'eta_min': 14, 'eta_max': None, 'attiva': True, 'fasce': [{'prezzo': 10, 'fino_al': None, 'posti': None}]},
    {'id': 'xmas_bambino', 'nome': 'Bambino', 'descrizione': None, 'percorso_id': P, 'categoria_id': None, 'tipo': 'singola', 'persone': 1, 'eta_min': None, 'eta_max': 13, 'attiva': True, 'fasce': [{'prezzo': 5, 'fino_al': None, 'posti': None}]},
    {'id': 'xmas_famiglia', 'nome': 'Pacchetto famiglia', 'descrizione': '2 adulti e 2 bambini', 'percorso_id': P, 'categoria_id': None, 'tipo': 'pacchetto', 'persone': 4, 'eta_min': None, 'eta_max': None, 'attiva': True, 'fasce': [{'prezzo': 25, 'fino_al': None, 'posti': None}]}]
db.race_events.update_one({'id': RID}, {'$set': {'org_id': ORG, 'event_id': EV, 'slug': SLUG, 'mode': 'semplice', 'stato': 'pubblicato', 'colore': '#c8102e', 'demo': True,
    'descrizione': 'EVENTO DIMOSTRATIVO. Una corsa non competitiva di 5 km nel centro città, vestiti da Babbo Natale. Aperta a tutti: adulti, bambini e famiglie.',
    'contatti': {'nome': 'Organizzazione Demo', 'email': 'info@example.com', 'telefono': ''}, 'regolamento_url': None,
    'iscrizioni': {'apertura': None, 'chiusura': None, 'max_totale': 1000, 'multipla': True, 'max_per_ordine': 10, 'gruppi': True, 'hold_minuti': 15},
    'percorsi': [{'id': P, 'nome': 'Christmas Run 5 km', 'distanza_km': 5, 'dislivello_m': None, 'partenza': None, 'competitivo': False, 'max': 1000, 'eta_min': None, 'eta_max': None, 'aperto': True, 'categorie': []}],
    'quote': quote, 'modulo': R.default_form(), 'pagamenti': {'modalita': 'simulazione', 'commissioni_a_carico': 'partecipante', 'provider': None}, 'updated_at': iso(now), 'published_at': iso(now)},
    '$setOnInsert': {'created_at': iso(now), 'cover_url': None, 'created_by': 'race_demo_seed'}}, upsert=True)
db.race_registrations.delete_many({'race_id': RID, 'demo': True}); db.race_orders.delete_many({'race_id': RID, 'demo': True})
rnd = random.Random(2026)
NM = ['Luca', 'Giulia', 'Marco', 'Sara', 'Paolo', 'Elena', 'Davide', 'Chiara', 'Matteo', 'Anna', 'Simone', 'Marta', 'Andrea', 'Laura', 'Fabio', 'Irene']
CG = ['Rossi', 'Bianchi', 'Ferrari', 'Russo', 'Gallo', 'Costa', 'Fontana', 'Conti', 'Greco', 'Bruno', 'Marino', 'Rizzo', 'Moretti', 'Barbieri']
orders, regs, seq, used = [], [], 0, {'event': 0, f'course|{P}': 0}
def person(kind):
    yr = rnd.randint(2014, 2022) if kind == 'b' else rnd.randint(1960, 2006)
    return {'nome': rnd.choice(NM), 'cognome': rnd.choice(CG), 'data_nascita': f'{yr}-{rnd.randint(1,12):02d}-{rnd.randint(1,28):02d}', 'email': '', 'cellulare': ''}
for i in range(96):
    r = rnd.random()
    q, kinds = (quote[2], ['a', 'a', 'b', 'b']) if r < .22 else (quote[1], ['b']) if r < .34 else (quote[0], ['a'] * rnd.choice([1, 1, 1, 2, 3]))
    units = 1 if q['tipo'] == 'pacchetto' else len(kinds)
    when = now - timedelta(days=rnd.triangular(0, 30, 6), hours=rnd.randint(0, 23))
    stato = 'in_attesa' if i % 24 == 7 else 'confermato'
    ppl = [person(k) for k in kinds]; ppl[0]['email'] = f'demo.partecipante{i}@example.com'
    tot = q['fasce'][0]['prezzo'] * units; oid = uuid.uuid4().hex; num = f'CHR-{secrets.token_hex(3).upper()}'
    need = {'event': len(ppl), f'course|{P}': len(ppl), f'price|{q["id"]}': units}
    for k, v in need.items(): used[k] = used.get(k, 0) + v
    orders.append({'id': oid, 'org_id': ORG, 'race_id': RID, 'numero': num, 'token': secrets.token_urlsafe(24), 'demo': True, 'buyer': {'nome': ppl[0]['nome'], 'cognome': ppl[0]['cognome'], 'email': ppl[0]['email'], 'cellulare': ''},
        'gruppo': None, 'righe': [{'quota_id': q['id'], 'nome': q['nome'], 'percorso': 'Christmas Run 5 km', 'quantita': units, 'persone': q['persone'], 'prezzo': q['fasce'][0]['prezzo'], 'fascia': 0, 'totale': tot}],
        'partecipanti': len(ppl), 'totale': tot, 'valuta': 'EUR', 'stato': stato, 'simulato': True, 'riserve': need,
        'pagamento': {'stato': 'pagato' if stato == 'confermato' else 'in_attesa', 'metodo': 'prova' if stato == 'confermato' else None, 'provider': None, 'provider_ref': None, 'commissione': None, 'commissioni_a_carico': 'partecipante'},
        'consensi': {'privacy': True, 'regolamento': True, 'marketing': rnd.random() < .4, 'minori': 'b' in kinds, 'at': iso(when)},
        'hold_expires_at': iso(now + timedelta(days=3650)) if stato == 'in_attesa' else None, 'storico': [{'at': iso(when), 'azione': 'Ordine dimostrativo'}], 'created_at': iso(when), 'updated_at': iso(when)})
    for j, pp in enumerate(ppl):
        seq += 1
        regs.append({'id': uuid.uuid4().hex, 'org_id': ORG, 'race_id': RID, 'event_id': EV, 'order_id': oid, 'ordine': num, 'numero': f'{seq:05d}', 'demo': True, 'nome': pp['nome'], 'cognome': pp['cognome'],
            'email': pp['email'], 'cellulare': '', 'dati': pp, 'percorso_id': P, 'percorso': 'Christmas Run 5 km', 'categoria_id': None, 'categoria': None, 'quota_id': q['id'], 'quota': q['nome'],
            'importo': round(q['fasce'][0]['prezzo'] / q['persone'], 2), 'minore': kinds[j] == 'b', 'gruppo': None, 'acquirente': f"{ppl[0]['nome']} {ppl[0]['cognome']}",
            'stato': 'confermata' if stato == 'confermato' else 'in_attesa', 'pagamento': 'pagato' if stato == 'confermato' else 'in_attesa', 'simulato': True, 'created_at': iso(when)})
db.race_orders.insert_many(orders); db.race_registrations.insert_many(regs)
# contatori = dati dimostrativi + eventuali iscrizioni di prova fatte a mano (non demo) ancora attive
for o in db.race_orders.find({'race_id': RID, 'demo': {'$ne': True}, 'stato': {'$in': ['confermato', 'in_attesa']}}):
    for k, v in (o.get('riserve') or {}).items(): used[k] = used.get(k, 0) + v
for k, v in used.items(): db.race_counters.update_one({'_id': f'{RID}|{k}'}, {'$set': {'used': v}}, upsert=True)
db.race_counters.update_one({'_id': f'{RID}|seq'}, {'$max': {'used': seq}}, upsert=True)
print(f'Christmas Run DEMO pronta: {len(orders)} ordini, {len(regs)} partecipanti dimostrativi · /iscrizioni/{SLUG}')
