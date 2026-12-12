"""Control Room: visibilità per organizzazione decisa dal Super Admin (nascosto / visibile non attivo / visibile attivo) + stato Event Race con indirizzo. Solo org_hosptest."""
import sys, requests
sys.path.insert(0, '/app/backend'); sys.path.insert(0, '/app/backend/tests')
from race_shop import API, db, ORG, ck, login, R
def main():
    sa = login('manara.michele.pro@gmail.com', 'CrmEvent2026!'); adm = login('hosptest.admin@example.com'); usr = login('hosptest.gb@example.com')
    P = f'{API}/platform/orgs/{ORG}/modules'
    keep = db.organizations.find_one({'id': ORG}, {'controlroom_menu': 1, 'modules_disabled': 1})
    ev = db.events.find_one({'org_id': ORG, 'origine': {'$ne': 'race'}}) or db.events.find_one({'org_id': ORG}); eid = ev['id']
    cr = lambda s=adm: s.get(f'{API}/controlroom/events'); acc = lambda s=adm: s.get(f'{API}/org/modules/access').json()
    mod = lambda: next(m for m in sa.get(P).json()['modules'] if m['key'] == 'controlroom')
    vis = lambda v, s=sa: s.post(f'{P}/controlroom/visibility', json={'visible': v})
    # ---- nascosto ----
    ck('nascondi: solo Super Admin', vis(False, adm).status_code == 403 and vis(True, usr).status_code == 403 and requests.post(f'{P}/controlroom/visibility', json={'visible': True}).status_code == 401 and vis(False).status_code == 200)
    m = mod(); ck('nascosto implica non attivo, con data e autore', m['visible'] is False and m['active'] is False and m['disabled'] is True and m['visibility_updated_by'] == 'manara.michele.pro@gmail.com' and m['visibility_updated_at'])
    ck('nascosto: menu senza Control Room', acc() == {**acc(), 'controlroom_visible': False, 'controlroom': False} and acc(usr)['controlroom_visible'] is False)
    ck('nascosto: API operative bloccate (admin, utente, Super Admin nell\'organizzazione)', cr().status_code == 403 and cr(usr).status_code == 403 and adm.get(f'{API}/controlroom/events/{eid}/status').status_code == 403
       and adm.post(f'{API}/controlroom/events/{eid}/checkout', json={'origin_url': 'https://x.example.com'}).status_code == 403 and adm.get(f'{API}/controlroom/events/{eid}/ops').status_code in (402, 403))
    ck('nascosto: assente da Moduli e Attivazioni e dal Marketplace dell\'organizzazione', all(x['key'] != 'controlroom' for x in adm.get(f'{API}/org/modules').json()['modules']) and all(x['key'] != 'control-room' for x in adm.get(f'{API}/marketplace/services').json()['services']))
    ck('admin organizzazione non può attivare né rendere visibile', adm.post(f'{P}/controlroom/state', json={'enabled': True}).status_code == 403 and adm.post(f'{P}/controlroom/grant', json={'event_ids': [eid]}).status_code == 403 and acc()['controlroom_visible'] is False)
    # ---- visibile ma non attivo ----
    before = db.controlroom_purchases.count_documents({'org_id': ORG})
    ck('rendi visibile', vis(True).status_code == 200 and mod()['visible'] is True and mod()['disabled'] is True and acc() == {**acc(), 'controlroom_visible': True, 'controlroom': False})
    ck('visibile non attivo: pagina informativa sì, funzioni operative no', cr().status_code == 200 and cr().json()['module_disabled'] is True and adm.get(f'{API}/controlroom/events/{eid}/ops').status_code == 402)
    # ---- visibile e attivo ----
    ck('riattiva modulo', sa.post(f'{P}/controlroom/state', json={'enabled': True}).status_code == 200 and mod()['disabled'] is False)
    g = sa.post(f'{P}/controlroom/grant', json={'event_ids': [eid], 'note': 'test visibilità'}); pid = next((e['purchase_id'] for e in mod()['events'] if e['id'] == eid), None)
    ck('concessione: visibile e attivo', g.status_code == 200 and acc() == {**acc(), 'controlroom_visible': True, 'controlroom': True} and adm.get(f'{API}/controlroom/events/{eid}/status').json()['active'] is True and adm.get(f'{API}/controlroom/events/{eid}/ops').status_code == 200)
    # ---- nascondere un modulo operativo: accesso chiuso, dati conservati ----
    ck('nascondi modulo attivo: accesso chiuso subito', vis(False).status_code == 200 and cr().status_code == 403 and adm.get(f'{API}/controlroom/events/{eid}/ops').status_code in (402, 403) and acc()['controlroom'] is False)
    ck('dati e concessioni conservati', db.controlroom_purchases.count_documents({'org_id': ORG, 'status': 'active', 'event_id': eid}) == 1 and db.controlroom_purchases.count_documents({'org_id': ORG}) >= before)
    ck('riattivare rende di nuovo visibile e attivo senza nuova concessione', sa.post(f'{P}/controlroom/state', json={'enabled': True}).status_code == 200 and mod()['visible'] is True and acc()['controlroom'] is True and adm.get(f'{API}/controlroom/events/{eid}/ops').status_code == 200)
    ck('concessione su organizzazione nascosta la rende visibile', vis(False).status_code == 200 and sa.post(f'{P}/controlroom/grant', json={'event_ids': [eid]}).status_code == 200 and mod()['visible'] is True and mod()['active'] is False)
    hist = [h['action'] for h in sa.get(P).json()['history']]; ck('modifiche registrate', hist.count('module_visibility') >= 4 and 'module_enabled' in hist)
    row = next(o for o in sa.get(f'{API}/platform/modules/orgs').json() if o['id'] == ORG); ck('elenco organizzazioni: stato visibilità', row['modules']['controlroom']['visible'] is True and 'visibility_updated_at' in row['modules']['controlroom'])
    other = db.organizations.find_one({'id': {'$nin': [ORG, '__platform__']}, 'controlroom_menu.visible': {'$ne': True}})
    ck('altre organizzazioni non toccate; nuove organizzazioni nascoste', other is not None and db.organizations.count_documents({'controlroom_menu': {'$exists': False}}) == 0)
    # ---- Event Race: stato con indirizzo ----
    st = adm.get(f'{API}/race/status').json(); ck('stato Event Race con indirizzo dell\'organizzazione', st['can_manage'] is True and st['slug'] == (db.organizations.find_one({'id': ORG}).get('sito') or {}).get('slug') and 'home_attiva' in st and usr.get(f'{API}/race/status').json()['can_manage'] is False)
    ck('«gestione» non utilizzabile come indirizzo evento', adm.get(f'{API}/race/slug/check', params={'kind': 'evento', 'name': 'gestione'}).json()['available'] is False)
    # ---- ripristino ----
    if pid: sa.post(f'{P}/controlroom/{pid}/revoke')
    db.organizations.update_one({'id': ORG}, {'$set': {'controlroom_menu': keep.get('controlroom_menu') or {'visible': False}, 'modules_disabled': keep.get('modules_disabled') or []}})
    print(f'RISULTATO: {sum(R)}/{len(R)} PASS')
if __name__ == '__main__':
    main()
