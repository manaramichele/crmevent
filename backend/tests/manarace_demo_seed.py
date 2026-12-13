"""Demo equivalente «Manarace – Fontevivo Run» nell'organizzazione demo (solo sviluppo): colore blu, logo, copertina, percorsi con GPX, quote. Ripetibile."""
import io, math, requests
from PIL import Image, ImageDraw
from pymongo import MongoClient
from dotenv import dotenv_values
env = dotenv_values('/app/backend/.env'); db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
API = dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL'] + '/api'
ORG, SLUG, BLUE = 'org_webdemo', 'atleticamanara-demo', '#1d4ed8'


def gpx(km: float, base: float = 60, amp: float = 25) -> bytes:
    """Anello di prova attorno a Fontevivo (PR) con quote."""
    n, lat0, lon0 = 240, 44.8575, 10.1762
    r = km / (2 * math.pi) / 111.0
    pts = "".join(f'<trkpt lat="{lat0 + r * math.sin(2 * math.pi * i / n):.6f}" lon="{lon0 + r * 1.41 * (math.cos(2 * math.pi * i / n) - 1):.6f}"><ele>{base + amp * math.sin(4 * math.pi * i / n) ** 2:.1f}</ele></trkpt>' for i in range(n + 1))
    return f'<?xml version="1.0"?><gpx version="1.1" creator="demo" xmlns="http://www.topografix.com/GPX/1/1"><trk><name>Manarace {km} km</name><trkseg>{pts}</trkseg></trk></gpx>'.encode()


def image(kind: str) -> bytes:
    if kind == 'logo':
        im = Image.new('RGB', (400, 400), '#ffffff'); d = ImageDraw.Draw(im); d.ellipse((30, 30, 370, 370), fill=BLUE); d.polygon([(120, 280), (200, 110), (280, 280)], fill='#ffffff')
    else:
        im = Image.new('RGB', (1600, 900)); d = ImageDraw.Draw(im)
        for y in range(900):
            d.line([(0, y), (1600, y)], fill=(20 + y // 12, 60 + y // 9, 140 + y // 10))
        d.polygon([(0, 900), (0, 620), (380, 430), (760, 640), (1100, 380), (1600, 600), (1600, 900)], fill=(18, 44, 92))
        d.polygon([(0, 900), (0, 760), (500, 640), (1000, 780), (1600, 690), (1600, 900)], fill=(34, 110, 80))
    b = io.BytesIO(); im.save(b, 'PNG'); return b.getvalue()


def main():
    a = requests.Session(); assert a.post(API + '/auth/login', json={'email': 'webdemo.admin@example.com', 'password': 'WebDemo2026!'}).status_code == 200
    for x in a.get(API + '/race/events').json():
        if x['evento']['nome'].startswith('Manarace – Fontevivo Run'):
            db.sponsor_links.delete_many({'org_id': ORG, 'event_id': x['event_id']}); db.events.delete_one({'org_id': ORG, 'id': x['event_id'], 'origine': 'race'}); db.race_events.delete_one({'org_id': ORG, 'id': x['id']})
    up = lambda kind: a.post(API + '/upload', files={'file': (f'{kind}.png', image(kind), 'image/png')}).json()['url']
    x = a.post(API + '/race/events', json={'nome': 'Manarace – Fontevivo Run'}).json(); rid = x['id']; p0 = x['percorsi'][0]['id']
    r = a.put(f'{API}/race/events/{rid}', json={
        'evento': {'data_inizio': '2027-05-16', 'ora_inizio': '09:30', 'localita': 'Piazza della Repubblica', 'citta': 'Fontevivo', 'provincia': 'PR', 'tipologia': 'Corsa non competitiva', 'logo_url': up('logo')},
        'cover_url': up('cover'), 'colore': BLUE, 'colore2': '#0b1b3f', 'sottotitolo': 'La corsa di primavera tra i campi e i canali della Bassa parmense.',
        'descrizione': 'Tre percorsi per tutti, dal centro di Fontevivo alla campagna.\nRistori lungo il tracciato, pacco gara e festa finale in piazza.', 'contatti': {'nome': 'Atletica Manara ASD DEMO', 'email': 'info@example.com', 'telefono': '+39 0521 000000'},
        'iscrizioni': {'apertura': '2026-11-01', 'chiusura': '2027-05-14', 'multipla': True, 'max_per_ordine': 10},
        'percorsi': [{'id': p0, 'nome': 'Manarace 10 km', 'distanza_km': 10, 'max': 500, 'tipologia': 'Corsa su strada', 'descrizione': 'Il percorso classico: asfalto e strade bianche, completamente pianeggiante.', 'partenza': '2027-05-16T09:30',
                      'luogo_partenza': 'Piazza della Repubblica', 'luogo_arrivo': 'Piazza della Repubblica', 'tempo_max': '1 ora e 45 minuti', 'terreno': 'Asfalto e sterrato', 'link': [{'tipo': 'komoot', 'url': 'https://www.komoot.com/it-it/tour/000000'}]},
                     {'id': 'fam5', 'nome': 'Family Run 5 km', 'distanza_km': 5, 'tipologia': 'Family run', 'descrizione': 'Per famiglie, bambini e camminatori.', 'partenza': '2027-05-16T10:00'},
                     {'id': 'half21', 'nome': 'Mezza di Fontevivo', 'distanza_km': 21.1, 'max': 300, 'competitivo': True, 'tipologia': 'Corsa su strada', 'partenza': '2027-05-16T09:00', 'tempo_max': '3 ore'}]})
    assert r.status_code == 200, r.text
    ids = {p['nome']: p['id'] for p in r.json()['percorsi']}
    q = lambda nome, pid, fasce: {'nome': nome, 'percorso_id': pid, 'fasce': fasce}
    r = a.put(f'{API}/race/events/{rid}', json={'quote': [q('Iscrizione 10 km', ids['Manarace 10 km'], [{'prezzo': 0}]), q('Family Run', ids['Family Run 5 km'], [{'prezzo': 0}]), q('Mezza maratona', ids['Mezza di Fontevivo'], [{'prezzo': 0}])]}); assert r.status_code == 200, r.text
    for nome, km in (('Manarace 10 km', 10.2), ('Mezza di Fontevivo', 21.1)):
        r = a.post(f'{API}/race/events/{rid}/percorsi/{ids[nome]}/gpx', files={'file': (f'{nome}.gpx', gpx(km), 'application/gpx+xml')}); assert r.status_code == 200, r.text
    cos = {c['nome']: c['id'] for c in a.get(f'{API}/sponsor-hub/companies').json()}
    for n, cat in (('Azienda A', 'main-sponsor'), ('Azienda D', 'technical-partner')):
        a.post(f'{API}/sponsor-hub/links', json={'company_id': cos[n], 'event_id': x['event_id'], 'categoria': cat, 'pubblicato': True, 'canali': ['home_evento', 'sezione', 'iscrizioni']})
    v = a.get(f'{API}/race/events/{rid}/site').json()
    assert a.put(f'{API}/race/events/{rid}/site', json={'slug': 'manarace', 'contenuto': v['contenuto']}).status_code == 200
    assert a.post(f'{API}/race/events/{rid}/site/stato', json={'azione': 'pubblica'}).status_code == 200
    f = a.post(f'{API}/race/events/{rid}/stato', json={'stato': 'pubblicato'}).json()
    print(rid, f['links'], f['completamento'])


if __name__ == '__main__':
    main()
