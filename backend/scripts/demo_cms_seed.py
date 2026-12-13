"""CRMEvent – Demo: costruisce con il website builder i siti «Bologna Running Events» e «Bologna City Run 2027» (template Sport Modern).
Usa solo le API di Event Web; riusa contenuti, fotografie, sponsor, percorsi e quote già presenti; non crea eventi né anagrafiche; rieseguibile senza duplicati.
Anteprima:  python3 scripts/demo_cms_seed.py --api https://api.crmevent.it --email <super admin> --org-id <id Demo>
Esecuzione: aggiungere --apply. Ripristino: in Event Web → Website builder → «Torna al sito precedente» (il sito precedente non viene modificato)."""
import argparse, getpass, os, uuid
import requests

ap = argparse.ArgumentParser(); ap.add_argument('--api', required=True); ap.add_argument('--email', required=True); ap.add_argument('--org-id', required=True); ap.add_argument('--apply', action='store_true')
A = ap.parse_args(); API = A.api.rstrip('/') + '/api'; S = requests.Session()


def ok(r):
    assert r.status_code < 300, f'{r.request.method} {r.url} -> {r.status_code} {r.text[:300]}'
    return r.json()


def B(_t, stile=None, **dati): return {'id': uuid.uuid4().hex[:12], 'tipo': _t, 'dati': dati, 'stile': stile or {}}
def cta(): return B('cta', titolo='Ci vediamo alla partenza.', testo='18 aprile 2027 · Bologna', btn='Iscriviti ora', btn_tipo='iscrizioni')


def main():
    assert S.post(API + '/auth/login', json={'email': A.email, 'password': os.environ.get('DEMO_SEED_PASSWORD') or getpass.getpass('Password Super Admin: ')}).status_code == 200, 'Accesso non riuscito'
    S.headers['X-Org-Id'] = A.org_id
    sites = ok(S.get(API + '/web/cms/sites')); org = sites[0]; bcr = next((x for x in sites if x['nome'] == 'Bologna City Run 2027'), None)
    assert bcr, 'Evento «Bologna City Run 2027» non trovato in questa organizzazione: eseguire prima demo_sites_seed.py'
    TITOLI = ['Presentazione', 'Programma', 'Regolamento', 'Percorsi', '21 km', '10 km', '5 km', 'Ritiro pettorali', 'Come arrivare', 'Dove dormire', 'FAQ', 'News', 'Gallery', 'I nostri sponsor', 'Diventa sponsor', 'Contatti', 'Informazioni utili', 'Pacco gara', 'Expo Village', 'Premiazioni']
    print(f"Sito organizzazione: {'già presente' if org['site'] else 'DA CREARE dai contenuti esistenti'} · Sito Bologna City Run 2027: {'già presente' if bcr['site'] else 'DA CREARE'}")
    print(f"Pagine previste per Bologna City Run: Home + {', '.join(TITOLI)} (create solo se mancanti) · template Sport Modern · menu con sottomenu")
    print('Il sito precedente resta salvato e ripristinabile. Nessun evento, iscrizione, sponsor o account viene creato o modificato.')
    if not A.apply:
        print('SOLA ANTEPRIMA: nessuna modifica eseguita.'); return
    # ---------- sito dell'organizzazione: home migrata dai contenuti esistenti
    so = ok(S.post(API + '/web/cms/sites', json={'race_id': None})); so = ok(S.get(f"{API}/web/cms/sites/{so['id']}"))
    if not so.get('attivo'):
        ok(S.put(f"{API}/web/cms/sites/{so['id']}", json={'template': 'sport_modern', 'tema': {**(so['bozza'].get('tema') or {}), 'primario': '#FF6B35', 'secondario': '#10243A'}, 'impostazioni': {'auto_sponsor': True, 'auto_expo': True, 'lingua': 'it'},
                                                         'menu': [{'id': 'm1', 'etichetta': 'Home', 'tipo': 'pagina', 'page_id': so['pages'][0]['id'], 'visibile': True, 'figli': []}, *[{'id': f'm{i}', 'etichetta': l, 'tipo': 'sezione', 'page_id': so['pages'][0]['id'], 'ancora': a, 'visibile': True, 'figli': []} for i, (l, a) in enumerate((('Eventi', 'eventi'), ('Chi siamo', 'chi-siamo'), ('News', 'news'), ('Gallery', 'gallery'), ('Sponsor & Partner', 'sponsor'), ('Contatti', 'contatti')), 2)]]}))
        hp = ok(S.get(f"{API}/web/cms/pages/{so['pages'][0]['id']}")); anc = {'eventi': 'eventi', 'testo': 'chi-siamo', 'news': 'news', 'galleria': 'gallery', 'sponsor': 'sponsor', 'form_contatti': 'contatti'}
        ok(S.put(f"{API}/web/cms/pages/{hp['id']}", json={'blocchi': [{**b, 'stile': {**(b.get('stile') or {}), **({'ancora': anc[b['tipo']]} if b['tipo'] in anc else {})}} for b in hp['blocchi']]}))
        ok(S.post(f"{API}/web/cms/pages/{hp['id']}/publish")); ok(S.post(f"{API}/web/cms/sites/{so['id']}/publish"))
    # ---------- Bologna City Run 2027
    sb = ok(S.post(API + '/web/cms/sites', json={'race_id': bcr['race_id']})); sb = ok(S.get(f"{API}/web/cms/sites/{sb['id']}")); sid = sb['id']
    leg = ok(requests.get(f"{API}/public/site{sb['base']}", params={'anteprima': sb['preview_token']})); Z = {z['tipo']: z['dati'] for z in leg['sezioni']}; r = leg['race']
    gal = [i for v in (Z.get('galleria') or {}).get('voci') or [] for i in v.get('immagini') or []]; foto = {p['nome']: p.get('immagine_url') or '' for p in r['percorsi']}; hero = leg['grafica'].get('hero_url') or r.get('cover_url') or ''
    pres = (Z.get('presentazione') or {}).get('testo') or r.get('descrizione') or ''; have = {p['titolo']: p for p in sb['pages']}
    def gara(nome, slogan): return [B('hero', fonte='manuale', titolo=nome, sottotitolo=slogan, immagine_url=foto.get(nome) or hero, altezza='media', btn='Iscriviti', btn_tipo='iscrizioni'), B('gara', fonte='race', percorso=nome, titolo='', testo=''), B('percorso', titolo='Il percorso', fonte='race', percorso=nome), B('altimetria', titolo='Altimetria', percorso=nome), cta()]
    def top(t, s=''): return B('hero', fonte='manuale', titolo=t, sottotitolo=s, immagine_url=gal[len(t) % len(gal)] if gal else hero, altezza='bassa', btn='', btn_tipo='iscrizioni')
    PAGES = {
        'Presentazione': [top('L\'evento', 'Una città. Tre distanze. Un\'unica passione.'), B('testo_immagine', titolo='Bologna City Run 2027', testo=pres, immagine_url=gal[0] if gal else hero, lato='destra'), B('statistiche', voci=[{'valore': str(len(r['percorsi'])), 'etichetta': 'Distanze'}, {'valore': '3.000', 'etichetta': 'Pettorali'}, {'valore': '18.04', 'etichetta': 'Aprile 2027'}, {'valore': '1', 'etichetta': 'Città da vivere'}]),
                          B('testo_immagine', titolo='Il territorio', testo='Portici, piazze e colli: il percorso attraversa il cuore di Bologna e i suoi luoghi più amati, tra storia, sport e accoglienza.\n\nContenuti dimostrativi.', immagine_url=gal[1] if len(gal) > 1 else hero, lato='sinistra'), cta()],
        'Programma': [top('Programma', 'Il weekend della Bologna City Run'), B('programma', titolo='Sabato e domenica', voci=(Z.get('programma') or {}).get('voci') or []), cta()],
        'Regolamento': [top('Regolamento'), B('regolamento', titolo='Regolamento dimostrativo', testo=(Z.get('regolamento') or {}).get('testo') or ''), B('schede', titolo='Informazioni utili', voci=(Z.get('info_utili') or {}).get('voci') or [])],
        'Percorsi': [top('Percorsi', 'Tracce dimostrative, non ufficiali'), B('percorso', titolo='I tre percorsi', fonte='race', percorso=''), cta()],
        '21 km': gara('Half Marathon', 'La distanza regina della Bologna City Run'), '10 km': gara('City Run', 'Dieci chilometri nel cuore della città'), '5 km': gara('Family Run', 'Cinque chilometri per tutti, non competitiva'),
        'Ritiro pettorali': [top('Ritiro pettorali'), B('schede', titolo='Come ritirare pettorale e pacco gara', voci=[{'titolo': {'luogo': 'Luogo', 'date': 'Date', 'orari': 'Orari', 'documenti': 'Documenti', 'modalita': 'Modalità'}.get(k, k), 'testo': v} for k, v in (Z.get('ritiro_pettorali') or {}).items() if isinstance(v, str) and v] or [{'titolo': 'Expo Village', 'testo': 'Sabato 17 aprile dalle 10:00 alle 19:00, Piazza Maggiore.'}]), B('testo', titolo='Pacco gara', testo=(Z.get('pacco_gara') or {}).get('testo') or 'Pettorale, chip, maglia tecnica e medaglia finisher (contenuti dimostrativi).')],
        'Informazioni utili': [top('Informazioni utili', 'Tutto quello che serve sapere'), B('info_evento', fonte='race', titolo='Informazioni principali', voci=[{'titolo': {'partenza': 'Partenza', 'arrivo': 'Arrivo', 'tipologia': 'Tipologia'}.get(k, k), 'testo': v} for k, v in (Z.get('info') or {}).items() if isinstance(v, str) and v]), B('schede', titolo='Servizi ai partecipanti', voci=(Z.get('info_utili') or {}).get('voci') or [])],
        'Pacco gara': [top('Pacco gara'), B('testo_immagine', titolo='Pacco gara', testo=((Z.get('pacco_gara') or {}).get('testo') or '') + (f"\n\nRitiro: {Z['pacco_gara']['ritiro']}" if (Z.get('pacco_gara') or {}).get('ritiro') else ''), immagine_url=((Z.get('pacco_gara') or {}).get('immagini') or [''])[0], lato='destra'), cta()],
        'Expo Village': [top('Expo Village'), B('testo_immagine', titolo='Expo Village', testo='In Piazza Maggiore, sabato 17 aprile dalle 10:00 alle 19:00: ritiro pettorali, stand dei partner, presentazione dell\'evento.\n\nContenuti dimostrativi.', immagine_url=gal[3] if len(gal) > 3 else hero, lato='sinistra', btn='Richiedi uno spazio', btn_tipo='url', btn_url=f"{sb['base']}/diventa-sponsor")],
        'Premiazioni': [top('Premiazioni'), B('schede', titolo='Premiazioni', voci=[{'titolo': 'Quando e dove', 'testo': 'Domenica 18 aprile alle 11:00, sul palco in Piazza Maggiore.'}, {'titolo': 'Classifica assoluta', 'testo': 'Primi tre uomini e prime tre donne di Half Marathon e City Run.'}, {'titolo': 'Medaglia finisher', 'testo': 'A tutti gli arrivati delle tre distanze.'}])],
        'Come arrivare': [top('Come arrivare'), B('mappa', titolo='Piazza Maggiore, Bologna', lat='44.4938', lon='11.3431', testo='Partenza e arrivo in Piazza Maggiore. In treno: stazione di Bologna Centrale, 15 minuti a piedi. In auto: parcheggi scambiatori e navetta. Informazioni dimostrative.')],
        'Dove dormire': [top('Dove dormire'), B('schede', titolo='Strutture convenzionate (dimostrative)', voci=[{'titolo': 'Hotel Portici Demo', 'testo': '300 m dalla partenza · tariffa runner con colazione anticipata.'}, {'titolo': 'B&B Due Torri Demo', 'testo': 'Centro storico · late check-out la domenica.'}, {'titolo': 'Ostello San Luca Demo', 'testo': 'Soluzione per gruppi e società sportive.'}])],
        'FAQ': [top('Domande frequenti'), B('faq', titolo='FAQ', voci=(Z.get('faq') or {}).get('voci') or [])],
        'News': [top('News'), B('news', titolo='Ultime notizie', fonte='sito')], 'Gallery': [top('Gallery'), B('galleria', titolo='Le immagini della manifestazione', immagini=gal)],
        'I nostri sponsor': [top('Sponsor & Partner'), B('sponsor', titolo='Chi corre con noi', sottotitolo='Sponsor dimostrativi', fonte='crm'), B('cta', titolo='Vuoi correre al nostro fianco?', btn='Diventa sponsor', btn_tipo='url', btn_url=f"{sb['base']}/diventa-sponsor")],
        'Diventa sponsor': [top('Diventa sponsor'), B('form_sponsor', tipo='sponsor', titolo='Corriamo insieme', testo='Raccontaci la tua azienda: ti ricontatteremo con le opportunità di visibilità.', conferma='Grazie! Ti ricontatteremo al più presto.', consenso_testo='Ho letto l\'informativa privacy e acconsento al trattamento dei dati per ricevere risposta.'),
                            B('form_expo', tipo='expo', titolo='Partecipa all\'Expo Village', testo='Richiedi informazioni per uno spazio espositivo.', conferma='Richiesta ricevuta.', consenso_testo='Acconsento al trattamento dei dati per ricevere risposta.')],
        'Contatti': [top('Contatti'), B('form_contatti', tipo='informazioni', titolo='Scrivici', testo=(Z.get('contatti') or {}).get('testo') or '', conferma='Grazie! Abbiamo ricevuto la tua richiesta.', consenso_testo='Acconsento al trattamento dei dati per ricevere risposta.'),
                     B('form_contatti', tipo='volontario', titolo='Diventa volontario', testo='Entra nella squadra dei volontari della Bologna City Run.', conferma='Grazie per la tua candidatura!', consenso_testo='Acconsento al trattamento dei dati per essere ricontattato.'), B('social', titolo='Seguici', fonte='crm')]}
    for t in TITOLI:
        if t not in have:
            p = ok(S.post(f'{API}/web/cms/sites/{sid}/pages', json={'titolo': t})); ok(S.put(f"{API}/web/cms/pages/{p['id']}", json={'blocchi': PAGES[t]})); ok(S.post(f"{API}/web/cms/pages/{p['id']}/publish")); have[t] = p
    if not (sb.get('impostazioni') or {}).get('demo_seed'):
        slug = {t: p['slug'] for t, p in have.items()}; u = lambda t: f"{sb['base']}/{slug[t]}"
        home = [B('hero', fonte='race', titolo='', sottotitolo='', immagine_url='', altezza='schermo', btn='Iscriviti ora', btn_tipo='iscrizioni'), B('countdown', {'sfondo': 'scuro'}, fonte='race', titolo='Ci vediamo alla partenza'),
                B('distanze', fonte='race', titolo='Tre distanze. Un\'unica passione.', sottotitolo='Scegli la tua gara', voci=[{'titolo': 'Half Marathon', 'testo': 'La distanza regina', 'url': u('21 km')}, {'titolo': 'City Run', 'testo': 'Dieci chilometri in centro', 'url': u('10 km')}, {'titolo': 'Family Run', 'testo': 'Per tutti, non competitiva', 'url': u('5 km')}]),
                B('programma', titolo='Il weekend', voci=((Z.get('programma') or {}).get('voci') or [])[:8]), B('testo_immagine', titolo='Bologna, da correre', testo=pres[:600], immagine_url=gal[2] if len(gal) > 2 else hero, lato='sinistra', btn='Scopri l\'evento', btn_tipo='url', btn_url=u('Presentazione')),
                B('quote', fonte='race', titolo='Quote di iscrizione'), B('news', titolo='News', fonte='sito'), B('galleria', titolo='Gallery', immagini=gal[:9]), B('sponsor', titolo='Sponsor & Partner', sottotitolo='Chi rende possibile la Bologna City Run', fonte='crm'), B('loghi', {'sfondo': 'chiaro', 'padding': 's'}, fonte='crm', titolo=''), cta()]
        hid = next(p['id'] for p in sb['pages'] if p.get('home')); ok(S.put(f'{API}/web/cms/pages/{hid}', json={'blocchi': home})); ok(S.post(f'{API}/web/cms/pages/{hid}/publish'))
        I = lambda l, t=None, **k: {'id': uuid.uuid4().hex[:10], 'etichetta': l, 'tipo': 'pagina' if t else 'gruppo', 'page_id': have[t]['id'] if t else None, 'visibile': True, 'figli': [], **k}
        menu = [{**I('Home'), 'tipo': 'pagina', 'page_id': hid}, I('L\'evento', figli=[I('Presentazione', 'Presentazione'), I('Programma', 'Programma'), I('Regolamento', 'Regolamento')]), I('Distanze', figli=[I('21 km', '21 km'), I('10 km', '10 km'), I('5 km', '5 km'), I('Percorsi', 'Percorsi')]),
                I('Info utili', figli=[I('Ritiro pettorali', 'Ritiro pettorali'), I('Come arrivare', 'Come arrivare'), I('Dove dormire', 'Dove dormire'), I('FAQ', 'FAQ')]), I('News', 'News'), I('Gallery', 'Gallery'), I('Sponsor', figli=[I('I nostri sponsor', 'I nostri sponsor'), I('Diventa sponsor', 'Diventa sponsor')]), I('Contatti', 'Contatti'), {**I('Iscriviti'), 'tipo': 'iscrizioni', 'evidenza': True}]
        news = [{'data': n.get('data'), 'titolo': n.get('titolo'), 'testo': n.get('testo'), 'immagine_url': gal[(i + 3) % len(gal)] if gal else '', 'pubblicata': True} for i, n in enumerate((Z.get('news') or {}).get('voci') or [])]
        ok(S.put(f'{API}/web/cms/sites/{sid}', json={'template': 'sport_modern', 'tema': {'primario': '#B5E600', 'secondario': '#10243A'}, 'menu': menu, 'news': news, 'footer': {'testo': 'Bologna City Run 2027 · sito dimostrativo CRMEvent.'}, 'impostazioni': {'auto_sponsor': True, 'auto_expo': True, 'lingua': 'it', 'demo_seed': True}}))
        ok(S.post(f'{API}/web/cms/sites/{sid}/publish'))
    cur = ok(S.get(f'{API}/web/cms/sites/{sid}'))
    if (cur.get('impostazioni') or {}).get('demo_seed') != 2:  # aggiornamento: informazioni principali, contatti dell'organizzazione e nuove pagine nel menu
        hid = next(p['id'] for p in cur['pages'] if p.get('home')); hp = ok(S.get(f'{API}/web/cms/pages/{hid}')); bl = hp['blocchi']
        if not any(b['tipo'] == 'info_evento' for b in bl):
            i = next((n + 1 for n, b in enumerate(bl) if b['tipo'] == 'countdown'), 1); bl[i:i] = [PAGES['Informazioni utili'][1]]; ok(S.put(f'{API}/web/cms/pages/{hid}', json={'blocchi': bl})); ok(S.post(f'{API}/web/cms/pages/{hid}/publish'))
        cp = ok(S.get(f"{API}/web/cms/pages/{have['Contatti']['id']}"))
        if not any(b['tipo'] == 'contatti' for b in cp['blocchi']):
            ok(S.put(f"{API}/web/cms/pages/{cp['id']}", json={'blocchi': [cp['blocchi'][0], B('contatti', fonte='crm', titolo='Segreteria organizzativa', testo=(Z.get('contatti') or {}).get('testo') or ''), *cp['blocchi'][1:]]})); ok(S.post(f"{API}/web/cms/pages/{cp['id']}/publish"))
        menu = cur['bozza']['menu']; g = next((m for m in menu if m['etichetta'] == 'Info utili'), None); ids = {k.get('page_id') for m in menu for k in [m, *(m.get('figli') or [])]}
        if g:
            g['figli'] = [*[{'id': uuid.uuid4().hex[:10], 'etichetta': t, 'tipo': 'pagina', 'page_id': have[t]['id'], 'visibile': True, 'figli': []} for t in ('Informazioni utili', 'Pacco gara', 'Expo Village', 'Premiazioni') if have[t]['id'] not in ids], *g['figli']]
        ok(S.put(f'{API}/web/cms/sites/{sid}', json={'menu': menu, 'impostazioni': {**(cur.get('impostazioni') or {}), 'demo_seed': 2}})); ok(S.post(f'{API}/web/cms/sites/{sid}/publish'))
    fin = ok(S.get(f'{API}/web/cms/sites/{sid}')); print(f"Fatto. Bologna City Run: {len(fin['pages'])} pagine, sito attivo: {fin['attivo']} · indirizzo {fin['base']}")


if __name__ == '__main__':
    main()
