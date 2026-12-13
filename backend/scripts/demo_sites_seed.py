"""CRMEvent – completamento dell'organizzazione Demo ufficiale: sito Event Web «Bologna Running Events» e sito Event Race «Bologna City Run 2027».
Agisce solo sull'organizzazione Demo: quella indicata con --org-id (deve chiamarsi «Demo», tipo test o interna) oppure l'unica già contrassegnata.
La classificazione (type) non viene mai modificata: viene aggiunto solo il contrassegno demo_protetta, che blocca email, Brevo e pagamenti reali. Usa le API dei moduli, carica le immagini
sul server su cui gira, riconosce per nome ciò che esiste già (nessun duplicato) e non elimina nulla.

Anteprima (nessuna scrittura):  python3 scripts/demo_sites_seed.py --env .env --api https://crmevent.it --email <super admin>
Esecuzione (salva prima un backup): aggiungere --apply      · senza ordini dimostrativi: --senza-partecipanti
Ripristino del backup:          python3 scripts/demo_sites_seed.py --env .env --email <super admin> --restore <file di backup>
La password del Super Admin viene chiesta a terminale (oppure variabile DEMO_SEED_PASSWORD)."""
import argparse, datetime, getpass, gzip, io, math, os, random, re, time, unicodedata
import requests
from bson import json_util
from PIL import Image, ImageDraw, ImageFont
from pymongo import MongoClient
from dotenv import dotenv_values

ap = argparse.ArgumentParser(); ap.add_argument('--env', default='/app/backend/.env'); ap.add_argument('--api'); ap.add_argument('--email', required=True)
ap.add_argument('--apply', action='store_true'); ap.add_argument('--senza-partecipanti', action='store_true'); ap.add_argument('--restore'); ap.add_argument('--backup-dir', default='.')
ap.add_argument('--account', default='demo.crmevent@gmail.com', help='account con cui si accede alla Demo')
ap.add_argument('--unica-organizzazione', action='store_true', help="sospende (senza eliminare) l'accesso dell'account alle altre organizzazioni, solo se prive di contenuti")
ap.add_argument('--org-id', help="identificativo dell'organizzazione Demo di destinazione (deve chiamarsi «Demo» ed essere di tipo test o interna)"); ap.add_argument('--slug', default='bolognarunningevents')
ap.add_argument('--test-org', help='solo verifiche in sviluppo: organizzazione di prova marcata seed_test')
A = ap.parse_args()
env = dotenv_values(A.env); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = (A.api or dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL']).rstrip('/') + '/api'
PHOTOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'demo_assets')
SLUG = A.slug
NAVY, ORANGE, LIME = '#10243A', '#FF6B35', '#B5E600'
FONT = next((f for f in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf') if os.path.exists(f)), None)
S = requests.Session()


def org():
    """Individua con certezza l'organizzazione Demo: con --org-id quella indicata (dopo i controlli), altrimenti l'unica già contrassegnata."""
    F = {'_id': 0, 'id': 1, 'nome': 1, 'name': 1, 'sito': 1, 'type': 1, 'is_demo_official': 1, 'demo_protetta': 1}
    if A.test_org:
        o = db.organizations.find_one({'id': A.test_org, 'type': 'test', 'seed_test': True}, F)
        assert o, 'Organizzazione di prova non valida'
        return o
    if A.org_id:
        o = db.organizations.find_one({'id': A.org_id}, F)
        assert o, f'Nessuna organizzazione con id {A.org_id} in questo database'
        assert (o.get('nome') or o.get('name') or '').strip().lower() == 'demo', f"L'organizzazione {A.org_id} si chiama «{o.get('nome') or o.get('name')}», non «Demo»: operazione interrotta"
        assert o.get('type') in ('test', 'interna'), f"L'organizzazione {A.org_id} è di tipo «{o.get('type')}»: sono ammesse solo organizzazioni di tipo test o interna, mai clienti"
        altre = [x['id'] for x in db.organizations.find({'id': {'$ne': o['id']}, '$or': [{'demo_protetta': True}, {'is_demo_official': True, 'type': 'test'}]}, {'_id': 0, 'id': 1})]
        assert not altre or os.environ.get('DEMO_SEED_DEV_TEST'), f"Esiste già un'altra organizzazione Demo contrassegnata ({', '.join(altre)}): operazione interrotta, decidere prima quale completare"
        return o
    l = list(db.organizations.find({'$or': [{'is_demo_official': True, 'type': 'test'}, {'demo_protetta': True}]}, F))
    assert len(l) == 1, f"Attesa una sola organizzazione Demo contrassegnata, trovate {len(l)}: indicare l'organizzazione con --org-id <id>"
    return l[0]


def rgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
def mix(a, b, t): return tuple(round(x + (y - x) * t) for x, y in zip(rgb(a), rgb(b)))


def runner(d, x, y, s, col, phase=0.0):
    """Sagoma stilizzata di un runner."""
    w = max(3, int(s * 0.16)); a = math.sin(phase) * 0.9
    hip, sh = (x, y), (x + s * 0.12, y - s * 0.75)
    d.line([hip, sh], fill=col, width=int(w * 1.5))
    d.ellipse((sh[0] - s * 0.19 + s * 0.08, sh[1] - s * 0.5, sh[0] + s * 0.19 + s * 0.08, sh[1] - s * 0.12), fill=col)
    for sg in (1, -1):
        k = (x + sg * a * s * 0.45, y + s * 0.45); f = (k[0] - sg * s * 0.25 - s * 0.1, y + s * 0.95)
        d.line([hip, k, f], fill=col, width=w, joint='curve')
        e = (sh[0] - sg * a * s * 0.4, sh[1] + s * 0.32); hnd = (e[0] + s * 0.28, e[1] - s * 0.1 + sg * s * 0.1)
        d.line([sh, e, hnd], fill=col, width=int(w * 0.8), joint='curve')


def scene(seed, top, bottom, accent, size=(1600, 900), runners=5, label=None):
    """Illustrazione originale: cielo, profilo della città con le due torri, strada e runner."""
    rnd = random.Random(seed); w, h = size; im = Image.new('RGB', size); d = ImageDraw.Draw(im)
    for y in range(h):
        d.line([(0, y), (w, y)], fill=mix(top, bottom, y / h))
    d.ellipse((w * 0.68, h * 0.12, w * 0.68 + h * 0.3, h * 0.42), fill=mix(accent, '#ffffff', 0.25))
    base = int(h * 0.68)
    for layer, sh in ((0, 0.55), (1, 0.8)):
        x = -20
        while x < w:
            bw = rnd.randint(50, 130); bh = rnd.randint(int(h * 0.12), int(h * (0.3 + 0.1 * layer)))
            d.rectangle((x, base - bh, x + bw, base), fill=mix(top, '#000000', sh - 0.3)); x += bw + rnd.randint(-8, 18)
    for tx, th, lean in ((w * 0.3, h * 0.5, 0), (w * 0.36, h * 0.36, 14)):
        d.polygon([(tx, base), (tx + lean, base - th), (tx + lean + 34, base - th), (tx + 40, base)], fill=mix(top, '#000000', 0.62))
    d.rectangle((0, base, w, h), fill=mix(bottom, '#000000', 0.72)); d.polygon([(w * 0.1, h), (w * 0.42, base), (w * 0.58, base), (w * 0.9, h)], fill=mix(bottom, '#000000', 0.55))
    for i in range(6):
        d.line([(w * 0.5, base + i * (h - base) / 6), (w * 0.5, base + (i + 0.5) * (h - base) / 6)], fill='#ffffff', width=3 + i)
    for i in range(18):
        bx = i * w / 17; d.polygon([(bx - 26, 0), (bx + 26, 0), (bx, 58)], fill=accent if i % 2 else '#ffffff')
    for i in range(runners):
        s = h * (0.13 + 0.035 * i); runner(d, w * (0.18 + 0.66 * (i + 0.5) / runners) + rnd.randint(-30, 30), base + (h - base) * (0.2 + 0.11 * i) - s * 0.2, s, accent if i % 2 == 0 else '#ffffff', rnd.random() * 6)
    if label:
        f = ImageFont.truetype(FONT, int(h * 0.045)); d.text((36, h - int(h * 0.09)), label, font=f, fill='#ffffff')
    return im


def logo(text, sub, bg, fg, mark):
    im = Image.new('RGB', (600, 600), bg); d = ImageDraw.Draw(im)
    d.ellipse((60, 40, 540, 520), outline=fg, width=14); runner(d, 285, 300, 190, mark, 1.1)
    for t, y, sz in ((text, 440, 50), (sub, 510, 30)):
        f = ImageFont.truetype(FONT, sz); tw = d.textlength(t, font=f); d.rectangle((300 - tw / 2 - 14, y - 6, 300 + tw / 2 + 14, y + sz + 12), fill=bg); d.text((300 - tw / 2, y), t, font=f, fill=fg)
    return im


def brand(name, col, shape):
    im = Image.new('RGB', (640, 320), '#ffffff'); d = ImageDraw.Draw(im)
    [lambda: d.ellipse((40, 90, 180, 230), fill=col), lambda: d.polygon([(40, 230), (110, 80), (180, 230)], fill=col), lambda: d.rounded_rectangle((40, 90, 180, 230), 34, fill=col),
     lambda: d.polygon([(110, 80), (180, 160), (110, 240), (40, 160)], fill=col), lambda: (d.ellipse((40, 90, 180, 230), outline=col, width=26)), lambda: d.pieslice((40, 90, 180, 230), 30, 330, fill=col)][shape % 6]()
    sz = 54
    while d.textlength(name, font=ImageFont.truetype(FONT, sz)) > 410: sz -= 2
    d.text((210, 160 - sz * 0.6), name, font=ImageFont.truetype(FONT, sz), fill=NAVY)
    return im


def fname(key): return re.sub(r'[^A-Za-z0-9_-]+', '_', unicodedata.normalize('NFKD', key).encode('ascii', 'ignore').decode())


def asset(key, make=None):
    """Carica l'immagine una sola volta sul server e ne ricorda l'indirizzo. Le fotografie in demo_assets/ sostituiscono le illustrazioni."""
    f = os.path.join(PHOTOS, fname(key) + '.webp')
    if os.environ.get('DEMO_SAVE_GRAPHICS') and make and not os.path.exists(f): make().save(f, 'WEBP', quality=90)  # solo sviluppo: prepara il pacchetto
    src = 'foto' if os.path.exists(f) else 'grafica'
    a = db.demo_assets.find_one({'org_id': ORG, 'key': key})
    if a and a.get('src', 'grafica') == src:
        return a['url']
    if src == 'foto':
        data = open(f, 'rb').read()
    else:
        assert FONT, f'Immagine {key} assente dal pacchetto demo_assets e font non disponibile per generarla'
        b = io.BytesIO(); make().save(b, 'WEBP', quality=82); data = b.getvalue()
    r = S.post(API + '/upload', files={'file': (f'{fname(key)}.webp', data, 'image/webp')}); assert r.status_code == 200, r.text
    assert r.json()['url'].startswith(API.rsplit('/api', 1)[0]), f"Il server restituisce indirizzi immagine su un altro dominio ({r.json()['url'][:60]}): verificare BACKEND_PUBLIC_URL nel file .env. Operazione interrotta."
    db.demo_assets.update_one({'org_id': ORG, 'key': key}, {'$set': {'url': r.json()['url'], 'src': src}}, upsert=True); return r.json()['url']


def backup():
    """Copia di tutti i documenti della sola organizzazione Demo, prima di qualsiasi modifica."""
    _u = db.users.find_one({'email': A.account.lower()}, {'_id': 0, 'email': 1, 'org_id': 1, 'user_id': 1})
    out = {'account': _u, 'account_memberships': list(db.memberships.find({'user_id': _u['user_id']})) if _u else [], 'org_id': ORG, 'db': env['DB_NAME'], 'at': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'organization': db.organizations.find_one({'id': ORG}), 'collections': {}}
    for c in sorted(db.list_collection_names()):
        if c != 'organizations' and not c.startswith('system.'):
            docs = list(db[c].find({'org_id': ORG}))
            if docs: out['collections'][c] = docs
    path = os.path.join(A.backup_dir, f"demo_backup_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json.gz")
    with gzip.open(path, 'wt', encoding='utf-8') as f: f.write(json_util.dumps(out))
    print(f"Backup salvato: {path} · {sum(len(v) for v in out['collections'].values())} documenti in {len(out['collections'])} raccolte"); return path


def restore(path):
    """Riporta la sola organizzazione Demo allo stato del backup: nessun'altra organizzazione viene letta o modificata."""
    with gzip.open(path, 'rt', encoding='utf-8') as f: b = json_util.loads(f.read())
    assert b['org_id'] == ORG and b['db'] == env['DB_NAME'], 'Il backup non appartiene a questa organizzazione Demo o a questo database'
    now = {c: db[c].count_documents({'org_id': ORG}) for c in db.list_collection_names() if c != 'organizations' and not c.startswith('system.')}
    print(f"Ripristino della Demo ({ORG}) allo stato del {b['at']}")
    for c in sorted(set(now) | set(b['collections'])):
        if now.get(c) or c in b['collections']: print(f"  {c}: {now.get(c, 0)} documenti attuali -> {len(b['collections'].get(c, []))} dal backup")
    if not A.apply:
        print('SOLA ANTEPRIMA: nessuna modifica eseguita. Ripetere con --apply per procedere.'); return
    assert input(f'Per confermare scrivere l\'identificativo dell\'organizzazione Demo ({ORG}): ').strip() == ORG, 'Conferma non valida'
    backup()
    for c in sorted(set(now) | set(b['collections'])):
        if now.get(c): db[c].delete_many({'org_id': ORG})
        if b['collections'].get(c): db[c].insert_many(b['collections'][c])
    db.organizations.replace_one({'id': ORG}, b['organization'])
    if b.get('account'):
        db.users.update_one({'email': b['account']['email']}, {'$set': {'org_id': b['account'].get('org_id')}})
        for m in b.get('account_memberships') or []:
            if m['org_id'] != ORG: db.memberships.update_one({'id': m['id']}, {'$set': {'active': m.get('active', True)}})
    print('Ripristino completato. I file immagine caricati restano sul server ma non sono più collegati.')


def gpx(km, lat0=44.4939, lon0=11.3426, turns=1):
    n = 260; r = km / (2 * math.pi) / 111.0 / turns
    pts = ''.join(f'<trkpt lat="{lat0 + r * math.sin(2 * math.pi * turns * i / n) * (1 + 0.25 * math.sin(6 * math.pi * i / n)):.6f}" lon="{lon0 + r * 1.4 * (math.cos(2 * math.pi * turns * i / n) - 1):.6f}"><ele>{54 + 22 * math.sin(3 * math.pi * i / n) ** 2:.1f}</ele></trkpt>' for i in range(n + 1))
    return f'<?xml version="1.0"?><gpx version="1.1" creator="CRMEvent Demo" xmlns="http://www.topografix.com/GPX/1/1"><trk><name>Percorso dimostrativo {km} km</name><trkseg>{pts}</trkseg></trk></gpx>'.encode()


def ok(r):
    assert r.status_code == 200, f'{r.request.method} {r.url} {r.status_code} {r.text[:400]}'; return r.json()


GALLERY = ['Partenza', 'Runner lungo il percorso', 'Arrivo', 'Medaglie', 'Staff', 'Volontari', 'Ristori', 'Expo', 'Pubblico', 'Premiazioni', 'Allestimenti', 'La città']
PAL = [('#10243A', '#FF6B35'), ('#1b3a5c', '#f4a261'), ('#0b3954', '#ffb703'), ('#223a5e', '#e76f51'), ('#14213d', '#fca311'), ('#264653', '#e9c46a')]
NEWS = [('2026-12-01', 'Presentato il calendario degli eventi 2027', 'Quattro appuntamenti per vivere la città di corsa: Bologna City Run ad aprile, Summer Run a giugno, Half Marathon a ottobre e Christmas Run a dicembre. Il calendario dimostrativo 2027 unisce gare competitive, percorsi per famiglie e momenti di festa. Le iscrizioni aprono in date diverse per ogni evento: tutte le informazioni sono nelle pagine dedicate.'),
        ('2026-11-20', 'Bologna City Run: scopri i nuovi percorsi', 'Tre distanze per tutti: Half Marathon di 21,097 km, City Run di 10 km e Family Run di 5 km. I tracciati dimostrativi attraversano il centro storico, i viali e i parchi cittadini, con partenza e arrivo nello stesso punto. Mappe, profili altimetrici e file GPX sono disponibili nel sito della manifestazione.'),
        ('2026-11-05', 'Entra a far parte del nostro team di volontari', 'Dietro ogni evento ci sono centinaia di persone: ristori, percorso, segreteria, deposito borse, arrivo. Cerchiamo volontari che vogliano vivere la gara da protagonisti. A ogni volontario vengono consegnati la divisa ufficiale, il pasto e un ricordo della giornata. Candidarsi richiede pochi minuti.'),
        ('2026-10-15', 'Sport e sostenibilità: il nostro impegno', 'Meno plastica ai ristori, raccolta differenziata lungo il percorso, materiali riutilizzabili per gli allestimenti e incentivi a raggiungere la partenza con i mezzi pubblici. Il nostro impegno dimostrativo per eventi più sostenibili passa da scelte concrete, misurate a ogni edizione.')]
ORG_SP = [('Vento Sportswear', 'Abbigliamento tecnico per il running', 'main-sponsor'), ('Fonte Chiara', 'Acqua minerale', 'official-partner'), ('Banca dei Portici', 'Banca del territorio', 'gold-sponsor'),
          ('EnerVia', 'Energia per la città', 'silver-sponsor'), ('Radio Due Torri', 'La radio della città', 'media-partner'), ('Mobilità Felsinea', 'Trasporti urbani', 'technical-partner')]
EV_SP = [('Nordica Run', 'Scarpe e abbigliamento da corsa', 'title-sponsor'), ('Assicura Più', 'Assicurazioni', 'main-sponsor'), ('Frutta Viva', 'Frutta fresca e succhi', 'gold-sponsor'),
         ('AutoPorta', 'Concessionaria automobilistica', 'silver-sponsor'), ('Idra Sport Drink', 'Integratori e bevande isotoniche', 'official-partner'), ('ChronoPasso', 'Cronometraggio e classifiche', 'technical-partner')]
FAQ = [('Come mi iscrivo?', 'Dal pulsante Iscriviti: scegli la distanza, inserisci i dati dei partecipanti e completa il pagamento. Puoi iscrivere più persone con un solo ordine.'), ('Fino a quando posso iscrivermi?', 'Le iscrizioni chiudono venerdì 16 aprile 2027 o al raggiungimento del numero massimo di partecipanti.'),
       ('Le tariffe cambiano nel tempo?', 'Sì: per Half Marathon e City Run sono previste tre fasce di prezzo. Iscriversi prima conviene.'), ('Serve il certificato medico?', 'Per la Half Marathon è richiesto il certificato medico agonistico per l\'atletica leggera. City Run e Family Run sono aperte a tutti (esempio dimostrativo).'),
       ('Posso cedere la mia iscrizione?', 'Sì, entro il 4 aprile 2027, scrivendo alla segreteria organizzativa.'), ('Dove e quando ritiro il pettorale?', 'All\'Expo in Piazza Maggiore: sabato 17 aprile dalle 10:00 alle 19:00 e domenica 18 aprile dalle 7:00 alle 8:30.'),
       ('Un\'altra persona può ritirare il mio pettorale?', 'Sì, con delega firmata e copia di un documento.'), ('Cosa contiene il pacco gara?', 'Maglia tecnica, sacca, prodotti dei partner e pettorale con chip.'),
       ('C\'è il deposito borse?', 'Sì, gratuito, dalle 7:30 in zona partenza.'), ('Quanti ristori ci sono?', 'Un ristoro ogni 5 km circa e un ristoro finale all\'arrivo.'),
       ('È previsto un tempo massimo?', 'Sì: 3 ore per la Half Marathon e 1 ora e 45 minuti per la City Run. La Family Run non ha tempo massimo.'), ('Dove trovo le classifiche?', 'Le classifiche vengono pubblicate nel sito entro la sera della gara.'),
       ('Posso partecipare con il passeggino o con il cane?', 'Alla Family Run sì, partendo in coda al gruppo.')]
INFO = [('Ritiro pettorali', 'All\'Expo in Piazza Maggiore, sabato 10:00-19:00 e domenica 7:00-8:30, con documento e conferma di iscrizione.'), ('Pacco gara', 'Maglia tecnica ufficiale, sacca e prodotti dei partner: si ritira insieme al pettorale.'),
        ('Deposito borse', 'Gratuito e custodito, in zona partenza dalle 7:30 alle 13:30.'), ('Ristori', 'Acqua, sali e frutta ogni 5 km circa; ristoro finale completo all\'arrivo.'), ('Assistenza sanitaria', 'Ambulanze e personale medico in partenza, lungo il percorso e all\'arrivo.'),
        ('Servizi igienici', 'In zona partenza/arrivo e in corrispondenza dei ristori.'), ('Parcheggi', 'Parcheggi scambiatori ai margini del centro, collegati con navetta.'), ('Trasporti', 'La zona partenza è raggiungibile a piedi dalla stazione centrale in 15 minuti.'),
        ('Medaglia finisher', 'A tutti gli arrivati delle tre distanze.'), ('Classifiche', 'Cronometraggio con chip; classifiche online in giornata.'), ('Certificato medico e requisiti', 'Half Marathon: 18 anni compiuti e certificato agonistico. City Run: dai 16 anni. Family Run: aperta a tutti.')]
PROG = [('2027-04-17', '10:00', 'Apertura Expo'), ('2027-04-17', '10:00', 'Inizio ritiro pettorali'), ('2027-04-17', '16:00', 'Presentazione dell\'evento'), ('2027-04-17', '19:00', 'Chiusura Expo'), ('2027-04-18', '07:00', 'Apertura area evento'),
        ('2027-04-18', '07:30', 'Apertura deposito borse'), ('2027-04-18', '09:00', 'Partenza Half Marathon'), ('2027-04-18', '09:15', 'Partenza City Run'), ('2027-04-18', '09:30', 'Partenza Family Run'), ('2027-04-18', '11:00', 'Premiazioni'), ('2027-04-18', '14:00', 'Chiusura manifestazione')]
NOTE = 'Percorso dimostrativo: non è un tracciato ufficiale né autorizzato.'
NOMI = ['Luca', 'Giulia', 'Marco', 'Sara', 'Andrea', 'Chiara', 'Matteo', 'Elena', 'Davide', 'Martina', 'Paolo', 'Silvia', 'John', 'Emma', 'Pierre', 'Anna']
COGNOMI = ['Rossi', 'Bianchi', 'Ferrari', 'Russo', 'Gallo', 'Costa', 'Fontana', 'Conti', 'Greco', 'Bruno', 'Smith', 'Müller', 'Dubois', 'Marino', 'Rizzo', 'Lombardi']


def main():
    global ORG
    o = org(); ORG = o['id']
    if A.test_org:
        global SLUG; SLUG = 'bre-verifica-script'
    if A.restore:
        return restore(A.restore)
    names = ['Bologna City Run 2027', 'Bologna Summer Run 2027', 'Bologna Half Marathon 2027', 'Bologna Christmas Run 2027']; sp = [n for n, *_ in ORG_SP + EV_SP]
    slugs = dict(zip(names, ['bolognacityrun', 'summer-run', 'half-marathon', 'christmas-run'])); sito = o.get('sito') or {}
    crm = {e['nome']: e for e in db.events.find({'org_id': ORG, 'nome': {'$in': names + ['Christmas Run 2026']}}, {'_id': 0, 'id': 1, 'nome': 1, 'data_inizio': 1})}
    rc = {e['event_id']: e for e in db.race_events.find({'org_id': ORG}, {'_id': 0, 'id': 1, 'event_id': 1, 'slug': 1, 'site_slug': 1})}
    have_c = {c['nome'] for c in db.companies.find({'org_id': ORG, 'nome': {'$in': sp}})}; other = db.organizations.find_one({'sito.slug': SLUG, 'id': {'$ne': ORG}}, {'_id': 0, 'id': 1})
    assert not other, f'L\'indirizzo /{SLUG} è già usato da un\'altra organizzazione: operazione interrotta'
    foto = len([f for f in os.listdir(PHOTOS) if f.endswith('.webp')]) if os.path.isdir(PHOTOS) else 0; done = {fname(a['key']) for a in db.demo_assets.find({'org_id': ORG}) if a.get('src') == 'foto'}
    print(f"=== ANTEPRIMA · database {env['DB_NAME']} · server {API}")
    print(f"Organizzazione Demo: {o.get('nome') or o.get('name')} · id {ORG} · organizzazioni totali nel database: {db.organizations.count_documents({})} (le altre non vengono toccate)")
    prot = o.get('demo_protetta') or (o.get('is_demo_official') and o.get('type') == 'test')
    print(f"\nCLASSIFICAZIONE E PROTEZIONI\n  tipo: {o.get('type')} [invariato] · is_demo_official: {o.get('is_demo_official', 'assente')} [invariato]")
    print('  contrassegno demo_protetta: ' + ('già presente' if o.get('demo_protetta') else 'assente -> true  [MODIFICA: unico campo aggiunto all\'organizzazione]'))
    print('  effetto: per questa sola organizzazione pagamenti Event Race sempre di prova, nessuna email di conferma/pettorale, nessun invio o contatto Brevo, siti esclusi dai motori di ricerca' + ('' if prot else ' (attivo dopo --apply)'))
    print('\nINDIRIZZI PUBBLICI')
    print(f"  sito organizzazione: /{sito.get('slug') or '(nessuno)'} -> /{SLUG}" + ('  [invariato]' if sito.get('slug') == SLUG else '  [MODIFICA: il vecchio indirizzo reindirizza al nuovo]'))
    print('\nSOVRASCRITTURE sul sito dell\'organizzazione (valore attuale -> nuovo)')
    for k, v in (('nome_pubblico', 'Bologna Running Events'), ('colore', ORANGE), ('colore2', NAVY), ('email', 'info@bolognarunningevents.example.com')):
        print(f"  {k}: {sito.get(k) or '(vuoto)'} -> {v}" + ('  [invariato]' if sito.get(k) == v else ''))
    print(f"  news: {len(sito.get('news') or [])} presenti -> sostituite da 4 · gallery: {len(sito.get('galleria') or [])} immagini -> sostituite da 12 · logo, copertina, titolo, claim, presentazione, Chi siamo, contatti: sostituiti")
    print('\nEVENTI')
    for n in names:
        e = crm.get(n); r = e and rc.get(e['id']); cur = r and (r.get('site_slug') or r.get('slug'))
        print(f"  {n}: " + ('CREAZIONE in CRMEvent e in Event Race' if not e else 'presente in CRMEvent, AGGIUNTA a Event Race' if not r else f"AGGIORNAMENTO (dati evento, percorsi, quote, sito; indirizzo /{cur} -> /{slugs[n]}" + (' [invariato])' if cur == slugs[n] else ' [MODIFICA: il vecchio indirizzo reindirizza])')))
    if crm.get('Christmas Run 2026') and rc.get(crm['Christmas Run 2026']['id']): print('  Christmas Run 2026: AGGIORNAMENTO del solo titolo e indirizzo del sito -> /christmas-run-2026')
    print(f"  altri eventi della Demo: {db.events.count_documents({'org_id': ORG, 'nome': {'$nin': names + ['Christmas Run 2026']}})} · non toccati")
    print('\nSPONSOR\n  aziende da creare:', ', '.join(n for n in sp if n not in have_c) or 'nessuna', '· già presenti:', len(have_c), f"· altre aziende della Demo: {db.companies.count_documents({'org_id': ORG, 'nome': {'$nin': sp}})} non toccate")
    print(f"\nIMMAGINI\n  immagini nel pacchetto (fotografie e loghi): {foto} · da caricare su questo server: {len([1 for f in os.listdir(PHOTOS) if f.endswith('.webp') and f[:-5] not in done]) if foto else 0} · già caricate: {len(done)}")
    bcr = crm.get('Bologna City Run 2027') and rc.get(crm['Bologna City Run 2027']['id']); nreg = db.race_registrations.count_documents({'org_id': ORG, 'race_id': bcr['id']}) if bcr else 0
    print('\nPARTECIPANTI DIMOSTRATIVI\n  ' + ('non richiesti (--senza-partecipanti)' if A.senza_partecipanti else f'già presenti {nreg} iscrizioni a Bologna City Run: nessuna aggiunta' if nreg else '24 ordini fittizi (@example.com) su 3 distanze: pagati, in attesa, pagamento non riuscito · nessuna email, pagamento solo di prova'))
    print(f"  iscrizioni già presenti nella Demo: {db.race_registrations.count_documents({'org_id': ORG})} · conservate")
    beid = (crm.get('Bologna City Run 2027') or {}).get('id')
    print('\nEVENT PLANNER ED EVENT MAP (solo Bologna City Run 2027)')
    print(f"  attivazioni presenti: {sorted(x['product'] for x in db.addon_activations.find({'org_id': ORG, 'event_id': beid})) or 'nessuna'} -> planner ed eventmap attivi (inclusi, nessun acquisto)")
    print(f"  planimetrie dell'evento: {db.planner_projects.count_documents({'org_id': ORG, 'evento_id': beid})} presenti e conservate · «Piazza Maggiore · Expo, partenza e arrivo» creata solo se assente")
    print(f"  gare Event Map: {db.eventmap_races.count_documents({'org_id': ORG, 'event_id': beid})} presenti e conservate · aggiunte solo quelle delle tracce GPX non ancora usate · nessun video generato")
    acc = db.users.find_one({'email': A.account.lower()}, {'_id': 0, 'user_id': 1, 'org_id': 1, 'role': 1}); linked = False; others = {}
    print(f"\nACCOUNT DI ACCESSO ALLA DEMO ({A.account})")
    if not acc:
        print('  ATTENZIONE: account inesistente in questo database: i contenuti saranno visibili solo dopo averlo creato dalla Demo con «Invita utente».')
    else:
        mem = {m['org_id']: m for m in db.memberships.find({'user_id': acc['user_id'], 'active': True})}; linked = ORG in mem and acc.get('org_id') == ORG
        CONT = ('events', 'persons', 'staff', 'companies', 'sponsors', 'race_events', 'race_registrations', 'lodgings', 'meals', 'pipeline_tasks', 'files')
        for oid in mem:
            oo = db.organizations.find_one({'id': oid}, {'_id': 0, 'nome': 1, 'type': 1}) or {}; n = {c: db[c].count_documents({'org_id': oid}) for c in CONT}; n = {k: v for k, v in n.items() if v}
            if oid != ORG: others[oid] = n
            print(f"  oggi accede a: {oo.get('nome')} (id {oid}, tipo {oo.get('type')})" + (' <- organizzazione Demo ufficiale' if oid == ORG else ' <- NON è la Demo ufficiale') + f" · contenuti: {n or 'nessuno'}")
        print('  già collegato alla Demo ufficiale come organizzazione predefinita: nessuna modifica' if linked else '  MODIFICA: l\'account viene collegato alla Demo ufficiale come amministratore e la Demo diventa la sua organizzazione predefinita')
        full = [o_ for o_, n in others.items() if n]
        if full: print(f"  ATTENZIONE: l'account accede anche a un'altra organizzazione CON contenuti ({', '.join(full)}): nessuna modifica a quell'accesso; decidere prima quale organizzazione completare.")
        if [o_ for o_, n in others.items() if not n]:
            print('  MODIFICA (--unica-organizzazione): accesso alle altre organizzazioni prive di contenuti SOSPESO (non eliminato, ripristinabile): nel selettore resta solo la Demo' if A.unica_organizzazione else '  nel selettore resteranno più organizzazioni: aggiungere --unica-organizzazione per sospendere l\'accesso a quelle prive di contenuti')
    if not A.apply:
        print('\nSOLA ANTEPRIMA: nessuna modifica eseguita. Ripetere con --apply per procedere (viene prima salvato un backup).'); return
    code = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'race.py')
    assert 'demo_protetta' in open(code, encoding='utf-8').read(), 'Il codice del server non è aggiornato (manca il blocco di email e pagamenti reali per la Demo): aggiornare e riavviare il backend prima di procedere.'
    if not o.get('demo_protetta') and not (o.get('is_demo_official') and o.get('type') == 'test'):
        assert input(f"Per confermare scrivere l'identificativo dell'organizzazione Demo ({ORG}): ").strip() == ORG, 'Conferma non valida'
    backup()
    if not o.get('demo_protetta'): db.organizations.update_one({'id': ORG}, {'$set': {'demo_protetta': True}})  # solo contrassegno di protezione: type invariato
    assert S.post(API + '/auth/login', json={'email': A.email, 'password': os.environ.get('DEMO_SEED_PASSWORD') or getpass.getpass('Password Super Admin: ')}).status_code == 200, 'Accesso non riuscito'
    S.headers['X-Org-Id'] = ORG
    if acc and not linked and not A.test_org:
        if not db.memberships.find_one({'user_id': acc['user_id'], 'org_id': ORG, 'active': True}):
            st = list(db.staff.find({'org_id': ORG, 'categoria': {'$in': ['staff', 'collaboratore']}}, {'_id': 0, 'persona_id': 1, 'ruolo': 1}))
            assert st, 'Nella Demo non esiste una persona dello Staff a cui collegare l\'account: crearne una e ripetere.'
            pid = next((x for x in st if 'coordinat' in (x.get('ruolo') or '').lower()), st[0])['persona_id']
            ok(S.post(f'{API}/platform/organizations/{ORG}/members', json={'email': A.account.lower(), 'role': 'admin_org', 'persona_id': pid}))
        db.users.update_one({'user_id': acc['user_id']}, {'$set': {'org_id': ORG}}); print(f'Account {A.account} collegato alla Demo.')
    if acc and A.unica_organizzazione and not A.test_org:
        for oid, n in others.items():
            if not n: db.memberships.update_one({'user_id': acc['user_id'], 'org_id': oid}, {'$set': {'active': False, 'sospeso_da': 'demo_sites_seed'}}); print(f'Accesso a {oid} sospeso (non eliminato).')
    ok(S.put(f'{API}/platform/services/{ORG}/web', json={'stato': 'attivo'})); ok(S.put(f'{API}/platform/services/{ORG}/race', json={'stato': 'attivo'}))
    chan = ok(S.get(API + '/sponsor-hub/meta')); CH = [c['id'] for c in chan['canali_web'] + chan['canali_race']]
    gal = [asset(f'gal{i}', lambda i=i: scene(100 + i, PAL[i % 6][0], mix(PAL[i % 6][0], PAL[i % 6][1], 0.5 + 0.03 * i) and '#%02x%02x%02x' % mix(PAL[i % 6][0], PAL[i % 6][1], 0.55), PAL[i % 6][1], (1200, 900), 2 + i % 5, f'{t} · immagine dimostrativa')) for i, t in enumerate(GALLERY)]
    newsimg = [asset(f'news{i}', lambda i=i: scene(200 + i, PAL[(i + 2) % 6][0], '#33506e', ORANGE, (1200, 800), 3 + i)) for i in range(4)]
    bgal = [asset(f'bcr_gal{i}') for i in range(6)] if os.path.exists(os.path.join(PHOTOS, 'bcr_gal5.webp')) else gal[6:]
    # ---------- Event Web: identità e sito dell'organizzatore
    ok(S.put(API + '/race/identity', json={'slug': SLUG, 'home_attiva': True, 'dati': {
        'nome_pubblico': 'Bologna Running Events', 'logo_url': asset('org_logo', lambda: logo('BOLOGNA', 'RUNNING EVENTS', NAVY, '#ffffff', ORANGE)), 'cover_url': asset('org_hero', lambda: scene(1, NAVY, '#3d5a80', ORANGE, (1920, 1080), 7)),
        'colore': ORANGE, 'colore2': NAVY, 'email': 'info@bolognarunningevents.example.com', 'telefono': '+39 051 555 0100', 'indirizzo': 'Via dei Portici 12, 40121 Bologna', 'facebook': 'https://www.facebook.com/', 'instagram': 'https://www.instagram.com/',
        'dati_legali': 'Bologna Running Events ASD · organizzazione dimostrativa creata per CRMEvent Academy · P. IVA 00000000000',
        'titolo_hero': 'Corri con noi. Vivi la città.', 'claim': 'Lo sport, la città, la passione.',
        'descrizione': 'Bologna Running Events è un\'organizzazione sportiva dimostrativa dedicata alla promozione del running e alla realizzazione di manifestazioni sportive.',
        'chi_siamo': 'Organizziamo eventi pensati per coinvolgere atleti, appassionati, famiglie e territorio, valorizzando lo sport come occasione di incontro e partecipazione.\n\nLo staff organizzativo\nLuca Bianchi · Direzione evento\nGiulia Ferrari · Area arrivo e premiazioni\nMarco Colombo · Percorsi e sicurezza\nChiara Greco · Segreteria e iscrizioni\nMatteo Bruno · Logistica e allestimenti\nSara Ricci · Ristori e volontari\n\nAccanto a loro lavorano oltre duecento volontari.',
        'news': [{'data': d_, 'titolo': t, 'testo': x, 'immagine_url': newsimg[i]} for i, (d_, t, x) in enumerate(NEWS)], 'galleria': gal}}))
    _cl = ok(S.get(API + '/sponsor-hub/companies')); cos = {c['nome']: c['id'] for c in _cl}; full = {c['nome']: c for c in _cl}
    def company(i, n, descr, col):
        if n not in cos:
            cos[n] = ok(S.post(API + '/sponsor-hub/companies', json={'nome': n, 'descrizione': descr + ' (azienda dimostrativa)', 'logo_url': asset(f'sp_{n}', lambda: brand(n, col, i)), 'sito_web': 'https://www.example.com', 'email': f'marketing@{fname(n).lower().replace("_", "")}.example.com'}))['id']
        elif (full.get(n) or {}).get('email') == 'marketing@example.com':  # email distinta per ogni azienda dimostrativa
            c = full[n]; ok(S.put(f"{API}/sponsor-hub/companies/{c['id']}", json={**{f: c.get(f) for f in ('nome', 'nome_commerciale', 'logo_url', 'sito_web', 'descrizione', 'telefono', 'partita_iva', 'note') if c.get(f)}, 'email': f'marketing@{fname(n).lower().replace("_", "")}.example.com'}))
        return cos[n]
    for i, (n, descr, cat) in enumerate(ORG_SP):
        S.post(API + '/sponsor-hub/links', json={'company_id': company(i, n, descr, PAL[i % 6][1]), 'scope': 'org', 'categoria': cat, 'pubblicato': True, 'verificato': True, 'canali': CH, 'ordine': i})
    # ---------- Event Race: eventi
    evs = {e['evento']['nome']: e for e in ok(S.get(API + '/race/events'))}
    def race(nome, link=None):
        return ok(S.get(f"{API}/race/events/{evs[nome]['id']}")) if nome in evs else ok(S.post(API + '/race/events', json={'event_id': link} if link else {'nome': nome}))
    def publish(x, slug, sections=None, grafica=None):
        rid = x['id']; v = ok(S.get(f'{API}/race/events/{rid}/site')); c = v['contenuto']
        if sections: c['sezioni'] = sections(c['sezioni'])
        c['grafica'].update(grafica or {}); c['seo'] = {'titolo': '', 'descrizione': 'Sito dimostrativo creato con CRMEvent.', 'immagine_url': ''}
        ok(S.put(f'{API}/race/events/{rid}/site', json={'slug': slug, 'contenuto': c})); ok(S.post(f'{API}/race/events/{rid}/site/stato', json={'azione': 'pubblica'}))
        if ok(S.get(f'{API}/race/events/{rid}'))['stato'] == 'bozza': ok(S.post(f'{API}/race/events/{rid}/stato', json={'stato': 'pubblicato'}))
    # calendario: tre eventi con pagina essenziale e iscrizioni non ancora aperte
    for k, (nome, data, km, sub, col, slug, ap) in enumerate([('Bologna Summer Run 2027', '2027-06-19', [8], 'La corsa serale d\'estate tra i parchi della città.', '#f59e0b', 'summer-run', '2027-03-01'),
                                                              ('Bologna Half Marathon 2027', '2027-10-17', [21.097, 10], 'La mezza maratona d\'autunno sui viali e nel centro storico.', '#2563eb', 'half-marathon', '2027-05-03'),
                                                              ('Bologna Christmas Run 2027', '2027-12-12', [5], 'La corsa di Natale per famiglie, gruppi e aziende.', '#dc2626', 'christmas-run', '2027-09-01')]):
        x = race(nome, (crm.get(nome) or {}).get('id')); pid0 = x['percorsi'][0]['id']
        f = ok(S.put(f'{API}/race/events/{x["id"]}', json={'evento': {'data_inizio': data, 'ora_inizio': '09:30', 'citta': 'Bologna', 'provincia': 'BO', 'localita': 'Piazza Maggiore', 'tipologia': 'Running', 'logo_url': asset(f'logo_{slug}', lambda: logo(nome.split(' 2027')[0].replace('Bologna ', '').upper(), 'BOLOGNA 2027', NAVY, '#ffffff', col))},
            'cover_url': asset(f'cover_{slug}', lambda: scene(300 + k, NAVY, col, col, (1920, 1080), 6)), 'colore': col, 'colore2': NAVY, 'sottotitolo': sub, 'descrizione': sub + '\nEvento dimostrativo del calendario 2027 di Bologna Running Events.', 'contatti': {'nome': 'Bologna Running Events', 'email': 'info@bolognarunningevents.example.com'},
            'iscrizioni': {'apertura': ap, 'multipla': True, 'max_per_ordine': 10}, 'percorsi': [{'id': pid0 if i == 0 else f'{slug}{i}', 'nome': f'{d_:g} km'.replace('.', ','), 'distanza_km': d_, 'descrizione': NOTE} for i, d_ in enumerate(km)]}))
        ok(S.put(f'{API}/race/events/{x["id"]}', json={'quote': [{'nome': f'Iscrizione {p["nome"]}', 'percorso_id': p['id'], 'fasce': [{'prezzo': 15 if p['distanza_km'] < 15 else 28}]} for p in f['percorsi']]}))
        publish(x, slug)
    old = evs.get('Christmas Run 2026')  # edizione storica: titolo e indirizzo coerenti con la data
    if old:
        v = ok(S.get(f'{API}/race/events/{old["id"]}/site')); c = v['contenuto']; c['grafica']['titolo'] = ''; c['seo'] = {'titolo': '', 'descrizione': 'Sito dimostrativo creato con CRMEvent.', 'immagine_url': ''}
        ok(S.put(f'{API}/race/events/{old["id"]}/site', json={'slug': 'christmas-run-2026', 'contenuto': c})); ok(S.post(f'{API}/race/events/{old["id"]}/site/stato', json={'azione': 'pubblica'}))
    # ---------- Bologna City Run 2027: sito completo
    x = race('Bologna City Run 2027', (crm.get('Bologna City Run 2027') or {}).get('id')); rid = x['id']; EID = x['event_id']; had = {p['nome']: p['id'] for p in x['percorsi']}
    C = [('Half Marathon', 21.097, '09:00', 1500, 'hm', 'Ventuno chilometri nel cuore della città: viali, centro storico e parchi, con arrivo in Piazza Maggiore. Per runner allenati.', '3 ore', 2),
         ('City Run', 10, '09:15', 1000, 'cr', 'Dieci chilometri veloci e scorrevoli tra le vie del centro: la distanza ideale per mettersi alla prova.', '1 ora e 45 minuti', 1),
         ('Family Run', 5, '09:30', 500, 'fr', 'Cinque chilometri non competitivi da correre o camminare insieme: famiglie, scuole, gruppi e amici a quattro zampe.', None, 1)]
    per = [{'id': had.get(n) or (x['percorsi'][0]['id'] if i == 0 and len(had) == 1 else k), 'nome': n, 'distanza_km': km, 'max': mx, 'tipologia': 'Corsa su strada' if i < 2 else 'Family run', 'partenza': f'2027-04-18T{ora}', 'descrizione': f'{d_}\n{NOTE}',
            'luogo_partenza': 'Piazza Maggiore', 'luogo_arrivo': 'Piazza Maggiore', 'tempo_max': tm, 'terreno': 'Asfalto', 'immagine_url': asset(f'course_{k}', lambda i=i: scene(400 + i, NAVY, '#2f4b2f', LIME, (1200, 900), 3 + i)),
            'link': [{'tipo': 'google_maps', 'titolo': 'Zona partenza e arrivo', 'url': 'https://www.google.com/maps/search/?api=1&query=Piazza+Maggiore+Bologna'}]} for i, (n, km, ora, mx, k, d_, tm, _t) in enumerate(C)]
    f = ok(S.put(f'{API}/race/events/{rid}', json={'evento': {'data_inizio': '2027-04-18', 'ora_inizio': '09:00', 'citta': 'Bologna', 'provincia': 'BO', 'localita': 'Piazza Maggiore', 'tipologia': 'Running', 'logo_url': asset('bcr_logo', lambda: logo('CITY RUN', 'BOLOGNA 2027', NAVY, LIME, '#ffffff'))},
        'cover_url': asset('bcr_hero', lambda: scene(2, NAVY, '#1f5132', LIME, (1920, 1080), 8)), 'colore': LIME, 'colore2': NAVY, 'colore_sfondo': '#ffffff', 'sottotitolo': 'Una città. Tre distanze. Un\'unica passione.',
        'descrizione': 'Bologna City Run è una manifestazione podistica dimostrativa che unisce sport, divertimento e scoperta del territorio. Tre distanze pensate per runner esperti, appassionati e persone che desiderano vivere una giornata di sport.',
        'contatti': {'nome': 'Segreteria Bologna City Run', 'email': 'iscrizioni@bolognarunningevents.example.com', 'telefono': '+39 051 555 0100'}, 'iscrizioni': {'apertura': '2026-11-02', 'chiusura': '2027-04-16', 'max_totale': 3000, 'multipla': True, 'gruppi': True, 'max_per_ordine': 10}, 'percorsi': per}))
    ids = {p['nome']: p['id'] for p in f['percorsi']}; qh = {q['nome']: q['id'] for q in f['quote']}
    tiers = lambda a, b, c: [{'prezzo': a, 'fino_al': '2027-01-31'}, {'prezzo': b, 'fino_al': '2027-03-14'}, {'prezzo': c}]
    Q = [('Half Marathon', tiers(25, 30, 35)), ('City Run', tiers(15, 20, 25)), ('Family Run', [{'prezzo': 10}])]
    f = ok(S.put(f'{API}/race/events/{rid}', json={'quote': [{**({'id': qh[f'Iscrizione {n}']} if f'Iscrizione {n}' in qh else {}), 'nome': f'Iscrizione {n}', 'percorso_id': ids[n], 'descrizione': 'Pettorale con chip, pacco gara, ristori e medaglia finisher', 'fasce': fs} for n, fs in Q]}))
    for (n, km, *_r, turns) in C:
        if not next(p for p in f['percorsi'] if p['nome'] == n).get('gpx'):
            ok(S.post(f'{API}/race/events/{rid}/percorsi/{ids[n]}/gpx', files={'file': (f'{n} dimostrativo.gpx', gpx(km, turns=turns), 'application/gpx+xml')}))
    if not f.get('prodotti_catalogo'):
        for nome, prezzo in (('Maglia tecnica ufficiale', 18), ('Pasta party del sabato', 8)):
            S.post(f'{API}/race/events/{rid}/products', json={'nome': nome, 'prezzo': prezzo, 'tipo': 'prodotto', 'descrizione': 'Servizio aggiuntivo dimostrativo', 'attivo': True})
    for i, (n, descr, cat) in enumerate(EV_SP):
        S.post(API + '/sponsor-hub/links', json={'company_id': company(i + 6, n, descr, ['#0ea5e9', '#16a34a', '#f97316', '#7c3aed', '#06b6d4', '#e11d48'][i]), 'scope': 'evento', 'event_id': EID, 'categoria': cat, 'pubblicato': True, 'verificato': True, 'canali': CH, 'ordine': i})
    def sections(cur):
        by = {z['tipo']: z for z in cur}
        D = {'info': {'partenza': 'Piazza Maggiore', 'arrivo': 'Piazza Maggiore', 'tipologia': 'Corsa su strada · evento dimostrativo'}, 'presentazione': {'testo': '', 'immagini': bgal[:3]},
             'programma': {'voci': [{'data': d_, 'ora': o_, 'titolo': t, 'testo': ''} for d_, o_, t in PROG]}, 'info_utili': {'voci': [{'titolo': t, 'testo': x_} for t, x_ in INFO]}, 'faq': {'voci': [{'titolo': t, 'testo': x_} for t, x_ in FAQ]},
             'pacco_gara': {'testo': 'Maglia tecnica ufficiale, sacca, prodotti dei partner e pettorale con chip.', 'immagini': [gal[3]], 'ritiro': 'insieme al pettorale, all\'Expo in Piazza Maggiore'},
             'ritiro_pettorali': {'luogo': 'Expo · Piazza Maggiore, Bologna', 'date': 'Sabato 17 e domenica 18 aprile 2027', 'orari': 'Sabato 10:00-19:00 · domenica 7:00-8:30', 'documenti': 'Documento di identità e conferma di iscrizione', 'modalita': 'Ritiro personale o con delega firmata'},
             'regolamento': {'testo': 'REGOLAMENTO DIMOSTRATIVO – non è un regolamento ufficiale approvato.\n\n1. La manifestazione si svolge domenica 18 aprile 2027 con qualsiasi condizione meteo.\n2. Half Marathon: 18 anni compiuti e certificato medico agonistico per l\'atletica leggera. City Run: dai 16 anni. Family Run: aperta a tutti.\n3. Il pettorale è personale e va applicato sul petto, ben visibile.\n4. Tempo massimo: 3 ore per la Half Marathon, 1 ora e 45 minuti per la City Run.\n5. Le quote non sono rimborsabili; è ammesso il trasferimento dell\'iscrizione entro il 4 aprile 2027.\n6. Con l\'iscrizione il partecipante dichiara di conoscere e accettare il presente regolamento.'},
             'galleria': {'voci': [{'titolo': 'Le immagini della manifestazione', 'immagini': bgal + gal[:6]}]}, 'news': {'voci': [{'data': NEWS[1][0], 'titolo': NEWS[1][1], 'testo': NEWS[1][2]}]}, 'contatti': {'testo': 'Segreteria organizzativa a disposizione dal lunedì al venerdì, 9:00-18:00.'}}
        gare = {'id': 'le_gare', 'tipo': 'custom', 'titolo': 'Le gare', 'attiva': True, 'menu': True, 'dati': {'testo': '\n\n'.join(f'{n} · {str(km).replace(".", ",")} km · partenza ore {ora}\n{d_}\nMassimo {mx} partecipanti.' for n, km, ora, mx, _k, d_, *_ in C), 'immagini': [p['immagine_url'] for p in per]}}
        order = ['info', 'presentazione', 'le_gare', 'percorsi', 'programma', 'iscrizioni', 'info_utili', 'pacco_gara', 'ritiro_pettorali', 'regolamento', 'sponsor', 'galleria', 'news', 'faq', 'contatti']
        titles = {'iscrizioni': 'Iscrizioni', 'sponsor': 'Sponsor & Partner', 'faq': 'FAQ', 'info_utili': 'Informazioni utili'}; menu = {'le_gare', 'percorsi', 'programma', 'iscrizioni', 'info_utili', 'regolamento', 'sponsor', 'faq', 'contatti'}
        out = [gare if t == 'le_gare' else {**by[t], 'attiva': True, 'menu': t in menu, 'titolo': titles.get(t, by[t]['titolo']), 'dati': D.get(t, by[t].get('dati') or {})} for t in order]
        return out + [{**by[t], 'attiva': False} for t in ('merchandising', 'risultati')]
    publish(x, 'bolognacityrun', sections, {'cta': 'Iscriviti', 'countdown': True, 'mostra_posti': True})
    # ---------- partecipanti fittizi (pagamenti simulati, indirizzi @example.com: nessuna email reale)
    pub = ok(requests.get(f'{API}/public/race/id/{rid}')); rnd = random.Random(7); t0 = time.time()
    while not pub.get('prova') and not A.senza_partecipanti and time.time() - t0 < 90:  # il server rilegge il contrassegno entro un minuto
        time.sleep(10); pub = ok(requests.get(f'{API}/public/race/id/{rid}'))
    if not A.senza_partecipanti and not pub.get('prova'): print('Partecipanti dimostrativi SALTATI: su questo server i pagamenti di prova per la Demo non sono attivi (codice non aggiornato).')
    if not A.senza_partecipanti and pub.get('prova') and db.race_registrations.count_documents({'org_id': ORG, 'race_id': rid}) == 0:
        for i in range(24):
            q = pub['quote'][i % 3]; n = 1 + (i % 4 == 0) + (i % 9 == 0)
            P = [{'nome': rnd.choice(NOMI), 'cognome': rnd.choice(COGNOMI), 'data_nascita': f'{rnd.randint(1962, 2004)}-{rnd.randint(1, 12):02d}-{rnd.randint(1, 28):02d}', 'email': f'runner{i}{j}@example.com', 'cellulare': f'33355{i:02d}{j}00'} for j in range(n)]
            r = requests.post(f'{API}/public/race/id/{rid}/orders', json={'buyer': {'nome': P[0]['nome'], 'cognome': P[0]['cognome'], 'email': P[0]['email']}, 'items': [{'quota_id': q['id'], 'partecipanti': P}], 'consents': {'privacy': True, 'regolamento': True}})
            if r.status_code == 200 and r.json().get('da_pagare') and i % 6:  # 1 ordine su 6 resta in attesa di pagamento; 1 su 12 con pagamento non riuscito
                requests.post(f'{API}/public/race/orders/{r.json()["token"]}/simulate', json={'esito': 'fallito' if i % 12 == 5 else 'riuscito'})
            elif r.status_code != 200: print('ordine non creato', r.status_code, r.text[:200])
    # ---------- Event Planner ed Event Map: attivazione su Bologna City Run e contenuti dimostrativi
    noaddon = set()
    for prod in ('planner', 'eventmap'):
        st = next((e for e in ok(S.get(f'{API}/addons/{prod}'))['events'] if e['id'] == EID), {})
        if not st.get('active'):
            r_ = S.post(f'{API}/addons/{prod}/events/{EID}/activate')
            if r_.status_code >= 400: print(f'ATTENZIONE: {prod} non attivabile gratuitamente su questa organizzazione ({r_.text[:120]}): contenuti di {prod} saltati.'); noaddon.add(prod)
    PN = 'Piazza Maggiore · Expo, partenza e arrivo'
    if 'planner' not in noaddon and not any(p_['nome'] == PN for p_ in ok(S.get(f'{API}/planner/events/{EID}/projects'))['projects']):
        pr = ok(S.post(f'{API}/planner/events/{EID}/projects', json={'nome': PN})); lay = {l['nome']: l['id'] for l in pr['layers']}; LON, LAT = 11.3431, 44.4938; k = [0]
        def at(dx, dy): return [round(LON + dx / 78800, 6), round(LAT + dy / 111200, 6)]  # metri -> gradi alla latitudine di Bologna
        def P(layer, **kw): k[0] += 1; return {'id': f'bcr{k[0]}', 'quantita': 1, 'layer_id': lay[layer], **kw}
        def box(dx, dy, w, l, rot, layer, nome, col, cat, q=1): return {'type': 'Feature', 'geometry': None, 'properties': P(layer, tipo='box', center=at(dx, dy), larghezza=w, lunghezza=l, rotazione=rot, nome=nome, colore=col, categoria=cat, quantita=q)}
        def pt(dx, dy, layer, nome, col, cat): return {'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': at(dx, dy)}, 'properties': P(layer, tipo='point', nome=nome, colore=col, categoria=cat)}
        def line(pts, layer, nome, col, cat, **kw): return {'type': 'Feature', 'geometry': {'type': 'LineString', 'coordinates': [at(*q_) for q_ in pts]}, 'properties': P(layer, tipo='line', nome=nome, colore=col, categoria=cat, **kw)}
        def poly(pts, layer, nome, col, cat): return {'type': 'Feature', 'geometry': {'type': 'Polygon', 'coordinates': [[at(*q_) for q_ in pts + pts[:1]]]}, 'properties': P(layer, tipo='polygon', nome=nome, colore=col, categoria=cat)}
        F = [poly([(-55, -45), (55, -45), (55, 45), (-55, 45)], 'Aree operative', 'Expo Village', '#0F766E', 'Aree operative'),
             poly([(-55, 50), (-15, 50), (-15, 80), (-55, 80)], 'Aree operative', 'Area deposito borse', '#0F766E', 'Aree operative'),
             line([(-140, -60), (-70, -60), (70, -60), (140, -60)], 'Percorsi', 'Rettilineo di partenza e arrivo', '#E11D48', 'Percorsi', spessore=4),
             box(0, -60, 12, 1, 90, 'Partenza e arrivo', 'Arco partenza/arrivo 12 m', '#E11D48', 'Strutture'),
             line([(-70, -52), (70, -52)], 'Sicurezza', 'Transenne lato pubblico', '#DC2626', 'Sicurezza', spessore=2), line([(-70, -68), (70, -68)], 'Sicurezza', 'Transenne lato portico', '#DC2626', 'Sicurezza', spessore=2),
             box(-35, 30, 10, 20, 0, 'Strutture', 'Tensostruttura ritiro pettorali', '#0F766E', 'Strutture'), box(-5, 32, 6, 3, 0, 'Strutture', 'Gazebo segreteria', '#0ABAB5', 'Strutture'),
             box(-35, 65, 6, 3, 0, 'Strutture', 'Gazebo deposito borse', '#0ABAB5', 'Strutture', 3), box(35, 25, 8, 6, 0, 'Strutture', 'Palco premiazioni', '#7C3AED', 'Strutture'),
             box(-48, -10, 1.2, 1.2, 0, 'Strutture', 'Bagni chimici', '#2563EB', 'Servizi', 8), box(-48, -22, 1.6, 1.6, 0, 'Strutture', 'Bagno accessibile', '#1D4ED8', 'Servizi', 2),
             box(60, -40, 6, 2.5, 0, 'Sicurezza', 'Ambulanza', '#DC2626', 'Sicurezza'), box(48, -30, 3, 3, 0, 'Sicurezza', 'Gazebo assistenza medica', '#DC2626', 'Sicurezza'),
             box(20, -35, 6, 3, 0, 'Ristori', 'Ristoro finale', '#F59E0B', 'Ristori', 2), pt(95, -60, 'Ristori', 'Punto acqua dopo il traguardo', '#F59E0B', 'Ristori'),
             pt(-120, -60, 'Staff e volontari', 'Volontari griglie di partenza', '#16A34A', 'Staff e volontari'), pt(110, -52, 'Staff e volontari', 'Volontari consegna medaglie', '#16A34A', 'Staff e volontari'),
             pt(-70, 0, 'Viabilità', 'Varco di accesso fornitori', '#64748B', 'Viabilità'), pt(0, 48, 'Viabilità', 'Info point', '#64748B', 'Viabilità')]
        F += [box(-20 + i * 9, -8, 3, 3, 0, 'Sponsor', f'Stand {n}', '#9333EA', 'Sponsor') for i, (n, *_r) in enumerate(EV_SP)]
        ok(S.put(f"{API}/planner/projects/{pr['id']}/content", json={'version': pr['version'], 'features': F, 'layers': pr['layers']}))
        S.patch(f"{API}/planner/projects/{pr['id']}", json={'center': [LON, LAT], 'zoom': 17.6})
    if 'eventmap' not in noaddon: ok(S.post(f'{API}/eventmap/events/{EID}/races/from-tracks'))  # crea solo le gare delle tracce non ancora usate
    fin = ok(S.get(f'{API}/race/events/{rid}'))
    print('BCR', fin['links'], fin['completamento'], fin.get('conteggi'), '| immagini', db.demo_assets.count_documents({'org_id': ORG}))


if __name__ == '__main__':
    main()
