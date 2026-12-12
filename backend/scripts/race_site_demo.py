"""Sito dimostrativo (solo sviluppo): organizzazione Demo → /demo, Christmas Run DEMO → /demo/christmasrun2027. Idempotente."""
import io, sys, uuid, requests
from datetime import datetime, timezone
from PIL import Image, ImageDraw
sys.path.insert(0, '/app/backend/tests')
import importlib.util
import race_shop as t
_sp = importlib.util.spec_from_file_location('race_site_backend', '/app/backend/race_site.py'); race_site = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(race_site)
now = datetime.now(timezone.utc).isoformat()
x = t.db.race_events.find_one({'demo': True}); org = x['org_id']; ev = t.db.events.find_one({'id': x['event_id']})
sa = t.login('hosptest.admin@example.com')
def up(name, size, c1, c2, text=''):
    im = Image.new('RGB', size, c1); d = ImageDraw.Draw(im)
    for i in range(size[1]):
        f = i / size[1]; d.line([(0, i), (size[0], i)], fill=tuple(int(a + (b - a) * f) for a, b in zip(c1, c2)))
    for k in range(40): d.ellipse([(k * 97) % size[0], (k * 53) % size[1], (k * 97) % size[0] + 6, (k * 53) % size[1] + 6], fill=(255, 255, 255))
    if text: d.text((size[0] // 2 - 4 * len(text), size[1] // 2 - 6), text, fill=(255, 255, 255))
    b = io.BytesIO(); im.save(b, 'PNG'); b.seek(0)
    r = sa.post(f'{t.API}/upload', files={'file': (name, b, 'image/png')}); assert r.status_code == 200, r.text
    return r.json().get('url') or r.json().get('file_url')
hero = up('hero.png', (1600, 900), (11, 61, 46), (200, 16, 46)); logo = up('logo.png', (300, 300), (200, 16, 46), (122, 0, 25), 'XR')
g1, g2 = up('g1.png', (800, 600), (20, 80, 60), (200, 16, 46)), up('g2.png', (800, 600), (200, 16, 46), (30, 30, 60))
t.db.organizations.update_one({'id': org}, {'$set': {'sito': {'slug': 'demo', 'home_attiva': True, 'nome_pubblico': 'ASD Demo Running', 'logo_url': logo, 'cover_url': hero, 'descrizione': 'Organizziamo corse per tutti: famiglie, camminatori e runner. Dati dimostrativi.',
    'colore': '#c8102e', 'colore2': '#0b3d2e', 'email': 'info@demo.example.com', 'telefono': '050 000000', 'indirizzo': 'Via di prova 1, Pisa', 'instagram': 'https://instagram.com/', 'dati_legali': 'ASD Demo Running · C.F. 00000000000 (dati dimostrativi)'}}})
if len(x['percorsi']) < 2:
    pid = uuid.uuid4().hex[:8]
    t.db.race_events.update_one({'id': x['id']}, {'$push': {'percorsi': {'id': pid, 'nome': 'Family Walk 2 km', 'distanza_km': 2, 'max': None, 'categorie': []},
        'quote': {'id': uuid.uuid4().hex[:8], 'nome': 'Family Walk', 'percorso_id': pid, 'tipo': 'singola', 'persone': 1, 'attiva': True, 'eta_min': None, 'eta_max': None, 'categoria_id': None, 'inclusi': [], 'fasce': [{'prezzo': 5, 'fino_al': None, 'posti': None}]}}})
    x = t.db.race_events.find_one({'id': x['id']})
c = None
class _F:  # contenuti predefiniti come nel backend
    pass
sez = {k: {} for k, _ in race_site.SECTIONS}
sez['presentazione'] = {'testo': 'La Christmas Run DEMO è una corsa non competitiva aperta a tutti: si corre o si cammina vestiti da Babbo Natale per le vie del centro.', 'immagini': [g1, g2]}
sez['info'] = {'partenza': 'Piazza dei Cavalieri', 'arrivo': 'Piazza dei Cavalieri', 'tipologia': 'Corsa non competitiva'}
sez['programma'] = {'voci': [{'data': ev.get('data_inizio'), 'ora': '08:30', 'titolo': 'Apertura villaggio', 'testo': 'Ritiro pettorali e pacco gara'}, {'data': ev.get('data_inizio'), 'ora': '10:00', 'titolo': 'Partenza', 'testo': 'Tutti i percorsi'}, {'data': ev.get('data_inizio'), 'ora': '12:00', 'titolo': 'Pasta party e premiazioni', 'testo': ''}]}
sez['pacco_gara'] = {'testo': 'Cappello di Babbo Natale, pettorale ricordo e gadget degli sponsor.', 'ritiro': 'Al villaggio gara, sabato e domenica mattina.'}
sez['ritiro_pettorali'] = {'luogo': 'Villaggio gara, Piazza dei Cavalieri', 'date': 'Sabato e domenica', 'orari': 'Sabato 15–19 · Domenica 8–9:30', 'documenti': 'Conferma di iscrizione (anche sullo smartphone)'}
sez['regolamento'] = {'testo': 'Evento ludico-motorio non competitivo. I minori partecipano sotto la responsabilità di un adulto. (Testo dimostrativo)'}
sez['info_utili'] = {'voci': [{'titolo': 'Parcheggi', 'testo': 'Parcheggio scambiatore con navetta gratuita.'}, {'titolo': 'Deposito borse', 'testo': 'Gratuito al villaggio gara.'}, {'titolo': 'Ristori', 'testo': 'A metà percorso e all\'arrivo.'}]}
sez['faq'] = {'voci': [{'titolo': 'Posso iscrivere tutta la famiglia?', 'testo': 'Sì, con un unico ordine e un unico pagamento.'}, {'titolo': 'Serve il certificato medico?', 'testo': 'No, è un evento non competitivo.'}, {'titolo': 'Posso partecipare con il passeggino?', 'testo': 'Sì, sul percorso Family Walk.'}]}
sez['galleria'] = {'voci': [{'titolo': 'Edizione 2026', 'immagini': [g1, g2]}]}
menu = ('percorsi', 'iscrizioni', 'programma', 'faq', 'contatti')
content = {'grafica': {'logo_url': logo, 'favicon_url': '', 'hero_url': hero, 'hero_mobile_url': '', 'colore': '#c8102e', 'colore2': '#0b3d2e', 'colore_btn': '#c8102e', 'sfondo': '#fffdf8', 'titolo': 'Christmas Run 2027', 'sottotitolo': 'La corsa di Natale più allegra della città. Corri, cammina, sorridi.', 'cta': 'Iscriviti', 'countdown': True, 'mostra_posti': True},
    'sezioni': [{'id': k, 'tipo': k, 'titolo': lab, 'attiva': True, 'menu': k in menu, 'dati': sez[k]} for k, lab in race_site.SECTIONS],
    'sponsor_categorie': race_site.SPONSOR_CATS, 'seo': {'titolo': 'Christmas Run 2027 – ASD Demo Running', 'descrizione': 'Corsa non competitiva di Natale: iscrizioni online, percorsi, programma e informazioni.', 'immagine_url': hero}, 'dominio': '',
    'sponsor': [{'id': uuid.uuid4().hex[:8], 'company_id': None, 'nome': n, 'logo_url': '', 'categoria': cat, 'descrizione': '', 'url': 'https://example.com', 'visibile': True, 'hero': cat == 'Title Sponsor', 'posizioni': ['home'] + (['footer', 'iscrizioni'] if cat in ('Title Sponsor', 'Main Sponsor') else []), 'dal': None, 'al': None}
                for n, cat in [('Panettoni Stella', 'Title Sponsor'), ('RunPeak Italia', 'Main Sponsor'), ('Banca Demo', 'Gold Sponsor'), ('Acqua Chiara', 'Official Supplier'), ('Radio Città Demo', 'Media Partner'), ('Comune Demo', 'Partner istituzionali'), ('Onlus Sorrisi', 'Charity Partner')]]}
t.db.race_events.update_one({'id': x['id']}, {'$set': {'site_slug': 'christmasrun2027', 'sito': {'stato': 'pubblicato', 'bozza': content, 'pubblicato': content, 'published_at': now, 'updated_at': now, 'preview_token': uuid.uuid4().hex}}})
print('ok /demo /demo/christmasrun2027')
