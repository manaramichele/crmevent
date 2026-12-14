# CRMEvent — PRD

## Problem Statement
CRMEvent (crmevent.it) — piattaforma operativa multi-evento per organizzatori, staff e volontari. Single-organization. Centralizza eventi, aziende, persone, sponsor/partner/fornitori/prospect, pipeline commerciale, staff, volontari, team, turni, presenze, mappe/percorsi, attività, follow-up. Accessi differenziati (admin CRM vs area personale staff/volontario). UI italiana, SaaS B2B, bianco + accento Tiffany RAL 6027 (#81D8D0).

> **Stato 2026-06 (ultima sessione)**: Completati e testati in preview — (1) Dashboard membro non mostra più `da contattare` (solo stati operativi), (2) mittente invito `hello@crmevent.it` (fix override in backend/.env), (3) occhio password su `/invito` e `/attiva`, (4) Persone con tab "Referenti aziende" / "Staff & Volontari" (+sotto-filtri) / "Da classificare" (classificazione non distruttiva via flag `is_evento`). ⚠️ PRODUZIONE: il secret `EMAIL_FROM_ADDRESS` è ancora ≠ hello@crmevent.it (confermato dal deployer) → l'utente deve aggiornarlo nel pannello Secrets PRIMA/insieme al redeploy, altrimenti resta noreply.

### Changelog 2026-06 (sessione corrente)
- **Fix UG · Letture messaggi Dashboard non aggiornate nel Super Admin** (backend `server.py`: `GET /api/platform/messages`, `GET /api/platform/messages/{mid}/stats`; frontend `PlatformMessages.jsx` + `OrgMessagesBanner.jsx`): la colonna "Letture" (X/Y) ora deriva da dati reali e si aggiorna. **ROOT CAUSE reale**: la lettura veniva registrata SOLO al click su "Segna come letto"; chi apriva la Dashboard e vedeva il messaggio senza cliccare non generava alcun record → contatore fermo a 0. **FIX (punto 7)**: "letto" = visualizzato → `OrgMessagesBanner` auto-registra la lettura dei messaggi SENZA `require_ack` all'apertura della Dashboard (POST `/my/messages/{id}/read`); i messaggi "importante" con `require_ack` restano da confermare col pulsante "Ho letto"; l'anteprima Super Admin non registra nulla. Inoltre: stats endpoint riscritto per il **dettaglio per-utente** (Organizzazione | Utente | Email | Stato | Data/ora) + header "N destinatari · N letti · N non letto", deduplicato per utente distinto; list endpoint conta per utente distinto limitato alle org destinatarie (lista↔dettaglio coerenti); frontend refetch on-focus + polling (lista 45s, modale 20s), no WebSocket. La lettura è idempotente (1 doc per `message_id`+`user_id`) e legata allo `user_id` dell'account CRMEvent autenticato (nessun mismatch person/member). Verificato: catena DB→API→UI con endpoint reali (apertura Dashboard senza click → DB record → API 1/1 → UI). Test backend pytest 5/5 + E2E iteration_59.
- **Messaggi · Anteprima Super Admin + dettaglio letture** (`OrgMessagesBanner.jsx`, `PlatformMessages.jsx`): quando il Super Admin opera con un'Organizzazione attiva, il banner Dashboard mostra un avviso esplicito "Anteprima Super Admin come <org> — questo accesso non viene conteggiato come lettura" (badge "Anteprima" + tooltip "Le visualizzazioni del Super Admin non modificano le statistiche di lettura"). Regola invariata: anteprima Super Admin NON registra letture; solo i veri utenti dell'Organizzazione incrementano il contatore. Colonne del dettaglio letture riordinate in **Utente | Organizzazione | Email | Stato | Letto il** per capire subito quale account usare per una verifica reale. Nessuna modifica alla logica di registrazione delle letture. Deploy in produzione avviato.



## Architecture
- Backend: FastAPI + MongoDB. Route sotto /api. Auth unificata JWT email/password + Emergent Google login. RBAC: admin/member → CRM; staff/volunteer → solo /me/*. `require_admin` gate su tutte le CRUD admin, dashboard, search, settings. Object-check per area volontario.
- Integrazioni: Resend gestito (email invito/reset), Object storage Emergent (upload mappe), Google Calendar OAuth (per-utente, richiede secrets).
- Frontend: React + Tailwind + shadcn + recharts + sonner. Routing role-based (VolunteerLayout mobile-first per staff/volunteer). EntityManager generico con filtri + rowActions.
- Collections: users, user_sessions, password_reset_tokens, events, companies, persons, deals, staff(presence), teams, shifts, event_maps, activities, followups, files, calendar_connections, calendar_event_links, settings.

## User Personas
- Admin/Organizzatore (manara.michele.pro@gmail.com): gestione completa.
- Commerciale: aziende, pipeline sponsor/partner con importi e livelli.
- Staff/Volontario: area personale (i miei eventi, presenza, ruolo, team, turni, mappe, Google Calendar). Nessun accesso a dati commerciali/anagrafiche complete.

## Implemented
### 2026-06 (MVP)
- Auth JWT + Google, Dashboard KPI+grafici, CRUD Eventi/Aziende/Persone, Pipeline Kanban Sponsor&Partner, Staff, Attività, Follow-up, Impostazioni, ricerca globale, notifiche, demo data.
### 2026-06 (Update grande — verificato 51/51 backend + frontend)
- [x] FIX Tipologia dinamica da Impostazioni (e settori/ruoli/aree/livelli) — no liste hardcoded; usage-check prima dell'eliminazione; rename.
- [x] Eventi: date ufficiali + ora inizio/fine + descrizione; sync Google Calendar per evento.
- [x] Presenza Persona↔Evento con arrivo/partenza, area, ruolo, team, responsabile, punto ritrovo, luogo, stato (7 stati).
- [x] Team (con Team Leader) e Turni (turni scoperti = persona vuota).
- [x] Mappe & Percorsi per evento con upload immagine/PDF/file + Google Maps URL.
- [x] Area personale Staff/Volontario mobile-first: I miei eventi, scheda evento (presenza/ruolo/team/turni/colleghi/mappe), profilo, Google Calendar; isolamento dati (403/404).
- [x] Cambio password, password dimenticata/reset (email Resend), invito Persona → account collegato (stati invito), abilita/disabilita accesso.
- [x] Google Calendar OAuth (connect/select/disconnect, sync eventi e turni senza duplicati via calendar_event_links) — richiede secrets.
- [x] Reset database operativo (endpoint + pulsante Impostazioni) con disabilitazione seed demo — NON ancora eseguito (su richiesta dopo validazione).

### 2026-06 (Unificazione anagrafiche + Rebranding CRMEvent — verificato 61/61 backend + frontend E2E)
- [x] REBRANDING ufficiale a **CRMEvent** (CRM maiuscolo, Event con E maiuscola) in tutte le parti visibili: landing, login, sidebar, email (Resend), prefisso eventi Google Calendar ("CRMEvent · ..."), SEO title/description/OG, manifest/PWA, alt logo. Domini/URL/email restano minuscoli (crmevent.emergent.host). Naming tecnico invariato.
- [x] Loghi: landing/sidebar/header = logo completo (bianco), login = logo completo fondo nero (logo-crmevent-dark.png), favicon/sidebar chiusa = solo icona.
- [x] UNIFICAZIONE Persone: rimossa voce sidebar "Staff & Volontari". Sezione unica **Persone** con viste a tab (Tutte, Referenti, Staff, Volontari, Team, Turni) come filtri/relazioni della stessa anagrafica (GET /api/persons-enriched con flag is_referente/is_staff/is_volontario, aziende_nomi, eventi_count).
- [x] Scheda Persona (PersonDetailDialog) con tab Anagrafica/Aziende/Eventi/Ruoli/Team/Turni/Attività/Accesso; associazione Persona↔Evento (staff/volontario/collaboratore) dal tab Eventi. Ruolo dipende dalla relazione, non dall'anagrafica.
- [x] Anagrafica Persona estesa: email secondaria, cellulare, data nascita, indirizzo/CAP/provincia/regione/nazione, LinkedIn, tag, foto.
- [x] Relazione molti-a-molti Persona↔Azienda (collection person_companies: qualifica, ruolo, referente_principale). Migrazione idempotente da person.azienda_id all'avvio.
- [x] UNIFICAZIONE Aziende: anagrafica unica; tipo (sponsor/partner/media/fornitore/prospect/istituzione/azienda) come caratteristica. Scheda Azienda (CompanyDetailDialog) con tab Anagrafica/Referenti/Eventi/Trattative/Sponsorship/Attività/Follow-up.
- [x] Referenti inline: creazione Azienda + N referenti in un'unica schermata (CompanyDialog); controllo duplicati via /api/persons-match (email/cellulare/nome+cognome) con "Collega persona esistente". Sponsor&Partner/Media leggono da Aziende + relazioni, nessuna anagrafica duplicata.
- Endpoints nuovi: GET /persons-enriched, POST /persons-match, GET /persons/{id}/detail, GET /companies/{id}/detail, GET/POST /companies/{id}/contacts, PUT/DELETE /company-contacts/{id}.

### 2026-06 (Assistente Virtuale AI + Supporto — verificato 13/13 backend + frontend E2E)
- [x] Assistente chat "Chiedi a CRMEvent": pulsante flottante + pannello responsive (`SupportChat.jsx`, montato nel Layout CRM). Contesto pagina passato automaticamente all'AI. Feedback 👍/👎 sotto ogni risposta.
- [x] Servizio AI ISOLATO (`support_service.py`) provider-agnostic (env `SUPPORT_AI_PROVIDER`/`SUPPORT_AI_MODEL`), modello OpenAI **gpt-5.4-mini** via Emergent LLM key. Risponde SOLO dalla Knowledge Base (no allucinazioni); se non sa → `answered=false` + bottone "Invia richiesta al supporto" che genera ticket automatico con cronologia.
- [x] Rilevamento richieste di nuove funzionalità (`is_feature_request`) → raggruppamento per similarità parole chiave in `support_feature_requests` (stati Nuova→Completata/Scartata).
- [x] Area SuperAdmin (ruolo `admin`) → **Supporto** (`Support.jsx`, nav filtrata, `require_superadmin`): Conversazioni (filtri periodo/categoria/feedback/risolto + ricerca testo + dettaglio + risolvi), Knowledge Base (CRUD, stati Bozza/Pubblicato/Archiviato; solo Pubblicato usato dall'assistente), FAQ (+ "Genera FAQ" AI da approvare, mai pubblicata automaticamente), Richieste funzionalità, Insights (KPI, % utili/non utili, senza risposta, ticket, categorie, trend, domande frequenti; domande senza risposta e 👎 convertibili in KB/FAQ con un click).
- [x] Isolamento dati per utente: organizzatore `member` vede solo le proprie conversazioni (`/support/my-conversations`); aggregati e insights riservati al SuperAdmin. Campo `org_id` presente su tutte le strutture (predisposizione multi-tenant). Architettura predisposta a vector embeddings futuri (campo `embedding` su KB).
- Collezioni: support_conversations, support_messages, support_feedback, support_categories, support_knowledge_base, support_faq, support_tickets, support_feature_requests, support_feature_request_matches.
- Endpoint: POST /support/chat|feedback|ticket|faq/generate, GET /support/my-conversations|conversations|conversations/{id}|insights, PUT /support/conversations/{id}/resolve, CRUD /support-kb|support-faq|support-categories|support-feature-requests|support-tickets.

### 2026-06 (Assistente role-aware + KB area personale staff/volontari — verificato 9/10 backend + frontend, nuance admin poi corretta)
- [x] KB ampliata a ~37 voci pubblicate; nuove procedure per l'AREA PERSONALE (staff/volontario): i miei eventi, i miei turni (data/ora/luogo), team + Team Leader, briefing/info operative, mappe/percorsi/documenti, disponibilità/presenza (sola lettura), modifiche/comunicazioni turno (sola lettura), uso da smartphone, accesso/recupero password, sync Google Calendar.
- [x] Campo `ruoli` su ogni voce KB (es. "staff,volontario", "tutti"); voci senza `ruoli` = solo admin.
- [x] Assistente ROLE-AWARE: `_support_role` + `_kb_visible` filtrano la KB per ruolo; `answer_question(role)` adatta la risposta ai permessi. Volontario che chiede "come modifico il mio turno" riceve risposta di sola lettura ("gestito dall'organizzatore"), NON la procedura admin; "come creo un evento" → answered=false. Admin riceve le procedure complete.
- [x] Funzioni area personale non ancora esistenti NON inventate: create 4 richieste funzionalità (stato da_valutare): conferma disponibilità, check-in presenze, modifica turno, comunicazioni/messaggi con Team Leader.
- [x] Assistente montato anche nel portale volontari (`VolunteerLayout`, pulsante sopra la bottom-nav). Isolamento confermato: volontario 403 su conversations/insights, 200 solo su my-conversations.
- [x] Account volontario di test creato (`/app/scripts/seed_test_volunteer.py`) → vedi test_credentials.md.

### 2026-06 (Rifiniture UI + fix navigazione/Sponsor — verificato 6/6 backend + frontend)
- [x] Homepage: logo CRMEvent ingrandito (h-14 mobile / h-16 desktop); rimossa scritta "Software SaaS per la gestione eventi"; hero → "Organizza il tuo evento. Tutto in un'unica piattaforma."
- [x] Nome "CRMEvent" mostrato in grassetto nelle copy della landing (e già bold in titoli/loghi).
- [x] Loghi PNG ufficiali aggiornati: "Logo per fondo bianco" → logo-crmevent.png (aree chiare), "Logo per fondo nero" → logo-crmevent-dark.png (login/aree scure). Nessuna ricreazione via testo/SVG/CSS.
- [x] Navigazione: sidebar "Dashboard" → /app (dashboard app); click sul logo in alto a sinistra → homepage pubblica (/). Verificato da più sezioni.
- [x] Persone: ruolo per relazione Persona↔Evento con opzioni Referente/Staff/Collaboratore/Volontario/Team; stessa persona con ruoli diversi in eventi diversi senza duplicare l'anagrafica (una sola Persona in /persons).
- [x] FIX Sponsor: modale "Modifica trattativa" non più coperta dalla sidebar/colonne (Dialog z-[100]); tutti i campi accessibili su desktop/tablet/mobile.

## Next Tasks

### 2026-06 (Briefing Evento — verificato: backend 8/8 pytest 100%, frontend e2e ~100% dopo fix)
- [x] **Briefing Evento**: documento operativo aggregato per evento, accessibile da Eventi (icona `briefing-{id}`) alla rotta `/eventi/:id/briefing` (admin-only).
- [x] **BOZZA LIVE** (`GET /api/events/{id}/briefing-live`): aggregazione in SOLA LETTURA da collection esistenti (staff, teams, shifts, event_maps, lodgings, meals, deals) — NESSUNA duplicazione dati. Sezioni: Team&responsabili, Staff&volontari, Turni (scoperti evidenziati), Mappe, Ospitalità (costi redatti se non SuperAdmin), Sponsor&Partner, Timeline. Stats card (staff/volontari/team/turni/scoperti/mappe/sponsor/pernottamenti/pasti).
- [x] **Completezza Briefing %** con 8 check (date, località, staff, team con responsabile, turni coperti, mappe, volontari con referente, ospitalità) → warning con dettaglio per dati mancanti.
- [x] **Versioning & Snapshot** (collection `briefing_versions`): `POST /api/events/{id}/briefing-versions` congela snapshot JSON con versione incrementale + content_hash + published_by; `GET` lista (senza content), `GET /api/briefing-versions/{id}` snapshot completo, `DELETE` rimozione. UI Storico versioni + visualizzazione read-only snapshot con banner "torna alla bozza live".
- [x] **Rilevamento dati obsoleti**: `is_stale` true quando i dati live differiscono dall'ultima versione pubblicata → banner ambra "Pubblica una nuova versione".
- [x] **Presentation Mode** fullscreen (slide deck cover→panoramica→sezioni, nav prev/next/ESC).
- [x] **Export PDF lato client** via `window.print()` + print CSS A4 (nasconde chrome, mantiene logo/mappe/tabelle).
- [x] Fix z-index: `AlertDialog` overlay/content portati a z-[110] (sopra `Dialog` z-[100]) — la conferma eliminazione versione dentro il dialog Storico era bloccata dall'overlay.
- Note: `briefing_versions` aggiunta a OPERATIONAL (reset). Briefing non ancora esposto in area personale staff/volontari (scelta rimandata).

### 2026-06-26 (Super Admin navigation + active-org scoping — verificato: backend 13/13 pytest 100%, frontend e2e 100%)
- [x] Super Admin vede il menu operativo CRMEvent completo + gruppo separato "Amministrazione piattaforma" (Dashboard piattaforma, Lead, Supporto).
- [x] Selettore "Org attiva" in header: frontend invia header `X-Org-Id`; `require_admin` lo valida SOLO per superadmin (428 senza header, 404 org inesistente) e restituisce principal effimero con `org_id` → `oq()` mantiene lo scoping per organizzazione (nessun bypass multi-tenant).
- [x] `AdminOnly` consente superadmin (blocca solo volontari); `HomeRoute` porta il superadmin alla Dashboard operativa; `SuperAdminOnly` continua a proteggere /piattaforma, /lead, /supporto.
- [x] Organizzatore: vede solo il menu operativo, nessun gruppo piattaforma/selettore, bloccato (redirect + 403) da rotte/API superadmin.
- [x] Nessuna modifica a Stripe/FIC. File: server.py, frontend/src/{lib/api.js, context/AuthContext.js, components/Layout.jsx, App.js}.


## Backlog (P1/P2)
- IN ATTESA UTENTE: URL reali iubenda per Cookie/Privacy (l'utente fornirà i link definitivi).
- SOSPESO su richiesta utente: refactoring `server.py` (rimandato fino a stabilizzazione funzionalità pre-lancio).
- Audit Log estendibile: predisposto per registrare azioni future (modifica stato abbonamento, interventi su account cliente) tramite `AUDIT_ACTION_LABELS` + `record_audit()`.
- P1: Drag&drop reale nel Kanban; scheda dettaglio evento con tab dedicata; Briefing in area personale staff/volontari (vista read-only per ruolo).
- P1: Cascade delete `briefing_versions` (+ staff/shifts/maps/lodgings/meals) all'eliminazione di un evento.
- P2: Export CSV/PDF altri moduli; calendario turni visuale; foto persona upload in anagrafica; notifiche email automatiche follow-up; pagina Prezzi/Piani SaaS; banner Cookie/CMP funzionante; completare dati legali `[DA COMPLETARE]` in Privacy Policy.
- P2: refactoring `server.py` (>2200 righe) in router per risorsa.

### 2026-06 (Pulizia database demo — PREVIEW eseguita + backup)
- [x] Backup completo preview: `mongodump` in `/app/backups/preview_20260925_112942` (persistente).
- [x] Reset PREVIEW via `/api/admin/reset-data`: azzerate le collection operative (events, companies, persons, deals, staff, teams, shifts, event_maps, activities, followups, files, calendar links, person_companies, lodgings, meals) + account demo staff/volontari; impostato `settings.demo_disabled=true` (seed_demo NON ripopola più). Preservati: admin, settings, Knowledge Base/categorie/procedure supporto, conversazioni. Config email/Resend/dominio = env (intatte).
- [x] Validato flusso da zero (event→company→person→staff→team→shift→deal→map) e login admin OK.
- [ ] **PRODUZIONE**: NON eseguita da qui (DB separato, nessun accesso/backup dal mio ambiente). L'utente deve lanciarla su crmevent.it: Impostazioni → "Azzera database operativo" (`reset-data-button`) → conferma. Nessun backup di produzione garantito dal mio lato.
- Ambiente demo: preview e produzione sono già DB separati; demo_disabled=true impedisce la generazione di dati demo.

- Team upgrade (parti 4-9): Responsabile Team (persona Staff dell'evento), componenti multipli (Staff/Volontari) senza cambiare il loro Ruolo evento, scheda Team con conteggi (Staff/Volontari/totale) e collegamento Turni. Predisporre per Briefing (Team→Responsabile→Staff→Volontari→Qualifiche→Turni).
- Eseguire il reset finale dopo validazione utente.

### 2026-06 (Ruolo evento semplificato a Staff/Volontario — verificato curl + UI)
- [x] Ruolo evento ora SOLO **Staff / Volontario / Nessun ruolo** (rimuove l'associazione), sia nella colonna "Ruolo eventi" (dialog `EventRolesDialog`) sia nella scheda Persona (tab Eventi). Salvato in Persona↔Evento (collection `staff`), non in anagrafica.
- [x] Rimossi come Ruolo evento: Referente, Collaboratore, Team, e il vecchio select "ruolo operativo" (la Qualifica resta in anagrafica Person.ruolo).
- [x] **Referente** resta gestito nelle Aziende (Persona↔Azienda); backend persons-enriched `is_referente` di nuovo solo company-based.
- [x] Team resta funzionalità separata (gruppo operativo per evento), non è un Ruolo evento; associazione Team ancora possibile dal dialog/scheda (opzionale) senza cambiare il ruolo.
- [x] Flusso obbligatorio testato: persona senza ruolo → Staff → Volontario → Nessun ruolo; le viste Staff/Volontari si aggiornano. Associazioni/Referenti/Team esistenti non toccati.

### 2026-06 (Ruolo evento gestibile in Persone — verificato frontend 100%, backend curl)
- [x] Distinzione **Qualifica** (Person.ruolo, anagrafica) vs **Ruolo evento** (link persona↔evento, collection `staff`, campo `categoria`: referente/staff/collaboratore/volontario/team + `ruolo` operativo + `team_id`). Una persona = una sola anagrafica, ruoli diversi in eventi diversi.
- [x] Colonna "Ruolo eventi" resa **interattiva** (`role-cell-<id>`): apre `EventRolesDialog` che elenca gli eventi collegati con select modificabili (categoria/ruolo/team), rimozione, e "Collega a nuovo evento" (anche più ruoli nello stesso evento).
- [x] Scheda Persona → tab Eventi: ogni associazione ora **modificabile inline** (categoria/ruolo/team salvano su PUT /staff/{id}); add/delete invariati.
- [x] I ruoli alimentano automaticamente le viste: backend persons-enriched → `is_referente` ora vero anche per event-role "referente", `is_staff` (staff/collaboratore), `is_volontario`, nuovo `is_team`. Cambiando Staff→Volontario la persona si sposta tra i tab.
- [x] Fix z-index: `SelectContent` z-[200] (Dialog usa z-[100]) — le Select dentro i Dialog erano bloccate dall'overlay.

### 2026-06 (Logo evento — verificato backend curl + UI)
- [x] Campo **Logo evento** nell'anagrafica Evento (crea/modifica): upload PNG/JPG, anteprima (object-contain, proporzioni mantenute), sostituzione ed eliminazione. Nuovo tipo campo `image` in `crm.jsx` (componente `ImageUpload`) usato da `EntityDialog`.
- [x] Backend `Event.logo_url` (Optional). Salvato in modo permanente come elemento dell'evento → riutilizzabile in futuro per documenti/PDF/accrediti/pass (parte 6).
- [ ] Integrazione nel **Briefing** (copertina con logo/nome/data/località + toggle "Mostra logo evento", parti 3-5): NON implementata perché la funzione **Briefing non esiste ancora** in CRMEvent. Il logo è già pronto e verrà usato automaticamente quando si costruirà il Briefing.

### 2026-06 (Mappe & Percorsi — view/edit + GPX + mappa — verificato frontend 100%)
- [x] Dialog "Mappe & Percorsi" (Events.jsx) riorganizzato: sezione "PERCORSI ESISTENTI" (righe con Nome, Tipologia, distanza, stato GPX + azioni Visualizza/Modifica/Elimina) e sezione "NUOVO/MODIFICA PERCORSO".
- [x] Modifica carica il record nel form; pulsante commuta tra "Aggiungi percorso" e "Salva modifiche"; "+ Nuovo percorso" svuota il form. La modifica NON crea duplicati (dopo POST resta in edit sul nuovo id).
- [x] Campo dedicato "File GPX (.gpx)": valida, calcola distanza (haversine), auto-compila Distanza se vuota, anteprima mappa interattiva Leaflet (traccia + partenza + arrivo, zoom/pan), download/sostituisci/elimina GPX.
- [x] Backend EventMap: aggiunti `gpx_url`, `distanza` (retrocompatibile, dati esistenti intatti). CRUD /maps invariato. Dipendenza frontend: leaflet 1.9.4.
- [x] Regression OK: Immagine/PDF/File/Google Maps/URL esterno continuano a funzionare.

### 2026-06 (Auth persistence + Email branding Resend + rimozione riferimenti Emergent — verificato in PRODUZIONE dall'utente)
- [x] **Bug password risolto**: `seed_admin()` reso idempotente — non sovrascrive più la password di un admin esistente ad ogni restart/deploy (causa reale del "devo rifare password dimenticata"). Testato: cambio password → restart → la nuova password persiste; logout/sessione non invalidano la password.
- [x] **Email mittente**: passaggio a Resend (account utente, dominio crmevent.it verificato SPF/DKIM/DMARC). Mittente reale **"CRMEvent <noreply@crmevent.it>"**. `email_utils.send_email` usa Resend quando `RESEND_API_KEY`+`EMAIL_FROM_ADDRESS` presenti, con fallback gestito non-bloccante. Nessun Reply-To. Nuovi env: `EMAIL_FROM_ADDRESS`, `RESEND_API_KEY`. Verificato in produzione dall'utente (email ricevuta, mittente/dominio/link/reset/login OK).
- [x] **Rimozione riferimenti Emergent visibili**: login page text, canonical/OpenGraph, sitemap.xml, robots.txt → `crmevent.it`. Riferimenti residui solo tecnici/invisibili (auth Google, script piattaforma, endpoint interni).
- [x] Secret produzione: APP_URL/FRONTEND_URL/REACT_APP_BACKEND_URL = https://crmevent.it; BACKEND_PUBLIC_URL corretto su URL backend; EMAIL_FROM_NAME=CRMEvent.

### 2026-06 (Ospitalità & Pasti — verificato: backend 13/13 pytest, frontend 95%)
- [x] Nuova sezione **Ospitalità & Pasti** (`/ospitalita`, voce menu con selettore evento), integrata con anagrafica Persone esistente (nessun duplicato). Dati legati alla relazione Persona↔Evento (collection `staff`).
- [x] Nuove collection `lodgings` (pernottamenti) e `meals` (colazione/pranzo/cena), aggiunte a OPERATIONAL. Modelli `Lodging`/`Meal` in server.py.
- [x] `Person` e `Presence` estesi con `esigenze_alimentari` + `esigenze_note` (default in anagrafica, override per evento).
- [x] Endpoint: crud `/lodgings` `/meals`; `POST /lodgings/bulk` e `/meals/bulk` (assegnazione multipla per persona_ids/categorie/ruoli/team); `DELETE /hospitality/group/{gruppo_id}?tipo=`; `GET /events/{id}/hospitality` (aggregato persons+lodgings+meals+summary, redazione campi costo se ruolo≠admin).
- [x] 3 viste: Per persona (tabella + dialog piano completo con CRUD pernottamenti/pasti + editor esigenze), Per giorno (colonne pernott./colazione/pranzo/cena con conteggi), Per struttura/servizio (raggruppamento + breakdown esigenze). Dashboard riepilogo (7 card), filtri (ricerca/ruolo/stato/esigenze/giorno), mobile-first.
- [x] Permessi: view/edit admin+member; costi/pagamenti/note amministrative solo SuperAdmin (`can_view_costs`).
- [x] Assegnazione multipla con selezione manuale / per categoria / per team / tutti; la modifica individuale prevale.
- Predisposizione futura (non implementata ora, come da scelta utente): briefing personale, export Excel/PDF, rooming list, voucher, budget.

### 2026-06 (Riferimenti legali + Footer — verificato via screenshot)
- [x] Footer condiviso (`components/Footer.jsx`) usato su landing + pagine legali; logo fondo nero, link Privacy Policy/Cookie Policy/Termini; riga legale "© 2026 CRMEvent – P. IVA 02671780340" (nome titolare NON mostrato).
- [x] Nuova rotta `/privacy-policy` (Privacy Policy completa per SaaS CRM eventi); `/privacy` reindirizza a `/privacy-policy`.
- [x] `Legal.jsx` riscritta: Privacy Policy (13 sezioni GDPR), Cookie Policy (tecnici + analitici + marketing, con banner/CMP), Termini. Titolare nel testo: MANARA MICHELE – P.IVA 02671780340. Dati non configurati (indirizzo, email privacy, data center, durate conservazione, fornitori analytics/marketing, CMP) marcati [DA COMPLETARE], nessuna info legale inventata.

## Funnel Demo CRMEvent (Brevo email automation) — stato: BOZZA (2026-06)
- Implementato e verificato in preview (testing iter 17: backend 100%, frontend 100%). Vedi CHANGELOG per dettaglio.
- IN ATTESA: test reale delle 4 email (richiede BREVO_API_KEY, vuota in preview) + attivazione esplicita dell'utente.
- Deploy: aggiungere in produzione i secret BREVO_WEBHOOK_TOKEN e WEBHOOK_CRON_SECRET; configurare webhook Brevo su /api/brevo/webhook/{BREVO_WEBHOOK_TOKEN}. Il funnel resta BOZZA dopo il deploy.
- Nuovi file: backend/brevo_funnel.py, frontend/src/components/FunnelPanel.jsx. Cron: .emergent/crons.yml (brevo-funnel-tick */15).

## Google Calendar OAuth — PKCE fix (2026-06)
- RCA prod: invalid_grant "Missing code verifier." → verifier non inviato (google-auth-oauthlib autogenera challenge). Risolto con PKCE server-side (verifier in Mongo calendar_oauth_pkce, monouso, TTL 10min). Solo codice; nessun cambio Google Cloud/secret.
- In attesa: verifica utente in produzione con "Collega Google Calendar" dopo il redeploy.

## E2E test cliente (2026-06) — predisposizione
- FIC: modalità SIMULAZIONE TEST implementata (POST /api/fic/simulate/{id}, org-scoped) — nessun documento FIC reale, nessun SDI. Flusso reale /fic/issue invariato.
- UI Account: sezione Fatture + pulsante "Simula fattura (TEST)".
- Stripe resta TEST (STRIPE_MODE=test verificato in prod).
- Funnel Demo: autorizzata attivazione TEMPORANEA per il test (B1), poi ripristino BOZZA (azioni SuperAdmin lato utente in prod).
- Pre-step SuperAdmin in prod (l'agente non ha auth SuperAdmin Google in prod): 1) Verifica/crea lista Brevo, 2) Collega template, 3) Attiva Funnel, poi test, poi Funnel→BOZZA.

## Marketing · Social (Social Media Manager AI) — roadmap- FASE A (fatto): DB + UI Marketing/Social + impostazioni + libreria media + calendario editoriale.
- FASE B (fatto): generazione AI contenuti (post singolo + piano editoriale) con dati evento sanitizzati; trigger intelligenti come SUGGERIMENTI (architettura predisposta).
- FASE C (fatto): generazione/suggerimento creatività immagini (Nano Banana / Pillow) — 6 template, 3 modalità (foto libreria / screenshot / AI), brand kit automatico, formati IG 1:1 / 4:5 / 9:16, creatività collegata al post e salvata in Libreria Media.
- FASE D (fatto in preview, publishing OFF): OAuth ufficiale Instagram Business Login (start/callback/deauthorize/data-deletion/status), token long-lived + refresh, collegamento multi-tenant su social_accounts, compliance callbacks. Richiede META_APP_ID/META_APP_SECRET in env. Non ancora deployato in produzione.
- FASE E (fatto in preview — immagine singola feed): pubblicazione Instagram (container media → media_publish), "Pubblica ora" con conferma esplicita, controlli pre-publish, JPEG pubblico per Meta, anti-duplicati, logging completo. Pilota automatico resta OFF. Da fare in seguito: caroselli, Stories, Reels; pubblicazione automatica degli scheduled via cron; Pilota Automatico ON con regole. Limiti Meta: 100 post/24h.
- Trigger intelligenti (P1): 90/60/30/7/1 giorni all'evento, nuovo sponsor/percorso → generano SOLO suggerimenti (nessuna pubblicazione automatica).

## Lead Finder — Scansione ENDU → Sito ufficiale → Organizzatore (2026-06)
- Nuova catena di scraping (`leadfinder_scraper.py`, requests + BeautifulSoup, NESSUN servizio a pagamento):
  ENDU (scoperta evento + "Link utili": sito ufficiale + pagina social) → visita sito ufficiale (home + pagine rilevanti auto-individuate: contatti/chi siamo/organizzazione/staff/associazione/team/privacy/footer) → estrae ragione sociale ASD/SSD/APS, email pubbliche (ranking per dominio del sito + role-inbox), telefono, Instagram/Facebook/LinkedIn.
- LinkedIn/social MAI inventati: associati solo se presenti esplicitamente su ENDU o sui siti ufficiali. Social dell'evento (da ENDU, alta affidabilità) distinti dai social dell'organizzatore (dal sito). Se il sito evento rimanda a un sito ASD su altro dominio, lo segue una volta.
- Tracciabilità granulare: per ogni dato (email/IG/FB/LinkedIn/telefono/ragione sociale) salva l'URL della pagina sorgente + label fonte ("ENDU"/"sito ufficiale"). Distinti URL ENDU, sito evento, sito organizzatore. `last_verified_at` aggiornato senza sovrascrivere dati confermati manualmente (fill-if-empty).
- Dedup organizzatore (email → dominio → nome → social): non fa merge automatico se incerto → segna `possibile_duplicato` con l'organizzatore candidato (visibile nel dettaglio). Relazione 1 organizzatore → N eventi mantenuta.
- Endpoint: `POST /leadfinder/scan-endu` (job async in background), `GET /leadfinder/scan/{id}` (progress+report+stats), `GET /leadfinder/scans`. Collection `lf_scans`. Tutti i risultati salvati in stato "Da verificare".
- UI (`LeadFinder.jsx`, tab "Lead Finder"): pulsante "Scansiona ENDU + Arricchisci" con polling progress, griglia metriche, tabella 20 eventi (evento/organizzatore/sito evento/sito org./email/IG/FB/LinkedIn/stato Completo|Parziale|Da verificare/note). Ultimo scan ricaricato al mount.
- Test controllato 20 eventi ENDU (2026-06): 13 con sito ufficiale su ENDU, 10 con social su ENDU, 9 siti visitati, 7 con email, 13 IG, 9 FB, 2 LinkedIn, 2 ragioni sociali identificate (SSD Neapolis Marathon, ASD Leaning Tower Runners), 1 possibile duplicato, 0 errori. Nessun Brevo, nessun servizio a pagamento.
- FIX diagnosi "0/0" (2026-06): il "Completata 0/0" in produzione era dovuto alla collection `lf_events` vuota (seed solo in preview). Ora: (1) estrazione ENDU di nome/data/città via JSON-LD SportsEvent; (2) auto-seed idempotente dei 20 eventi se il DB platform è vuoto (fix produzione, verificato: seeded=20 → 20/20); (3) stato onesto `empty` = "Nessun evento acquisito — scansione da verificare" con motivo quando 0 eventi o ENDU irraggiungibile (non più "Completata"); (4) endpoint `GET /leadfinder/diagnose?url=` + pulsante UI "Diagnostica su 1 evento" (HTTP status → nome/data/città → sito ufficiale → social → raggiungibilità → errore). ENDU verificato non-JS/non-anti-bot (HTTP 200, dati nell'HTML).
- Arricchimento potenziato (2026-06): `scrape_official_site` ora visita fino a 8 pagine interne + secondo livello se manca l'email; keyword estese (contatti/chi siamo/organizzazione/staff/associazione/società/privacy/cookie/note legali/about/impress); deoffuscamento email ("[at]/[dot]"); ragione sociale anche da copyright/footer; follow del sito organizzatore su dominio diverso. Diagnostica arricchita: organizzatore, email (main+lista con fonti), telefono, Instagram evento (ENDU) vs Instagram organizzatore (sito), Facebook, LinkedIn, elenco URL pagine analizzate, motivi dei dati non trovati. Verificato: Pisa → ASD Leaning Tower Runners + email; Monza → MG SPORT + IG/FB/LinkedIn su 7 pagine (email assente perché form di contatto).
- Inserimento manuale / Importazione email organizzatori (2026-06, solo Super Admin): pulsanti "Aggiungi organizzatore" e "Importa email" nel tab Organizzatori. Single-add: email obbligatoria + nome/sito/note facoltativi → record in stato `da_completare` (verify `non_verificato`, origine "Inserimento manuale"), dedup per email (se esiste mostra il record, nessun duplicato), nessun dato inventato. Import .xlsx/.xls/.csv (colonna `email`): endpoint preview restituisce total/valide/nuove/già presenti/duplicate nel file/non valide (+elenco non valide) senza scrivere; confirm crea solo le nuove (normalizzazione minuscolo+trim, validazione formato, dedup in-file e vs DB, no overwrite), origine "Importazione manuale". Nessun invio/sync Brevo. Selezione record + pulsante "Arricchisci selezionati" predisposto (azione automatica NON ancora attiva). Endpoint: `POST /leadfinder/organizers/manual`, `/import/preview` (multipart), `/import/confirm`.

## Brevo — sincronizzazione controllata Prospect (2026-06, solo Super Admin)
- Distinzione netta Prospect (trovati/importati da CRMEvent) vs Demo (richiesta reale). Funnel Demo esistente (`brevo_funnel`, lista "CRMEvent · Lead") NON toccato. Lista Prospect separata: **"CRMEvent – Prospect"**.
- Client backend `brevo_client.py` (httpx async, header `api-key`, base https://api.brevo.com/v3): account, lists, attributes, senders, folders, get_contact (404→None), create_contact (updateEnabled=false), add_existing_to_list (solo listIds → mai resubscribe), create_list. Chiave da env `BREVO_API_KEY` (mai restituita/loggata/salvata in DB). Nota: `BREVO_API_KEY` è VUOTA in preview, valorizzata nei Secrets di produzione (usata dal Demo funnel).
- Endpoint: `GET /brevo/status`, `POST /brevo/test` (account+liste+attributi+mittenti, individua lista Prospect, salva listId in `brevo_config`), `POST /brevo/create-list` (solo su conferma), `POST /leadfinder/organizers/approve-brevo`, `POST /leadfinder/organizers/sync-brevo` (solo record approvati, conferma lato UI). Audit in `brevo_sync_log` (email, contactId, listId, risultato, errore, utente, timestamp).
- Stati Brevo separati dallo stato commerciale, su `lf_organizers.brevo_status`: non_approvato / approvato / in_corso / sincronizzato / gia_presente / disiscritto_bloccato / errore. Campi: brevo_contact_id, brevo_list_id, brevo_synced_at, brevo_error.
- Regole rispettate: approvazione manuale obbligatoria (nessun auto-sync da Lead Finder/import/manuale); prima della sync legge stato contatto → se emailBlacklisted o unsubscribed dalla lista NON sincronizza e segna "Disiscritto/bloccato" (priorità assoluta anche su re-import); se già in lista → "gia_presente" (no re-trigger); attributi personalizzati inviati solo se già esistenti in Brevo (mostra i mancanti, non li crea). Email è l'unico dato minimo.
- UI: nuovo tab **Brevo** (stato connessione, lista+listId, ultimo test, Test connessione, attributi disponibili/mancanti, mittenti, crea lista con conferma); colonna Brevo + azioni "Approva per Brevo" e "Sincronizza con Brevo" (conferma "Stai per sincronizzare N prospect nella lista …") su singolo e selezione multipla; sezione Brevo nel dettaglio organizzatore. Webhook Demo esistente `/brevo/webhook/{token}` riusabile per unsubscribe/bounce (gestione lf_organizers da collegare in fase futura).
- Email 1 Prospect: template HTML pronto in `/app/frontend/public/email-templates/prospect-email-1.html` (branding Tiffany #147D74, sfondo bianco, logo, CTA "GUARDA LA DEMO" → `/demo?utm_source=brevo&utm_medium=email&utm_campaign=prospect&utm_content=email1`, footer con `{{ unsubscribe }}`). Route demo pubblica confermata: `/demo`. Da caricare in Brevo (UI); automazione/mittente da configurare manualmente (API Brevo non crea automazioni). Click demo ≠ Demo richiesta.
- Creazione template Brevo via API (2026-06): verificato che Brevo consente la creazione di template email via `POST /v3/smtp/templates`. Implementato `brevo_client.create_email_template`/`get_templates` + endpoint `POST /brevo/create-email-template` (Super Admin): crea il template **"CRMEvent · Funnel Prospect · Email 1"** come BOZZA (isActive=false, nessun invio), dedup per nome (non duplica), usa un mittente Brevo già verificato (preferendo CRMEvent; se nessun mittente verificato si ferma e NON ne crea). HTML generato dal builder backend `_prospect_email_html(domain)` con dominio pubblico da APP_URL (nessun placeholder nel template finale) e tag Brevo `{{ unsubscribe }}`/`{{ contact.EMAIL }}`. Il Test connessione ora rileva anche presenza/ID del template. UI: pulsante "Crea template in Brevo" nel tab Brevo. Le AUTOMAZIONI Brevo NON sono creabili via API → configurazione manuale in UI. Nota: esecuzione reale bloccata finché la chiave non è raggiungibile (preview vuota) e il deploy in produzione non è ripubblicato (deploy fallito per limite AWS ECR lato piattaforma, escalato a Platform; produzione resta sulla versione precedente).


## Raccolta pubblica disponibilità Staff/Volontari (2026-06)
- Obiettivo: link pubblico per evento (crmevent.it/partecipa/{code}) dove potenziali collaboratori indicano la disponibilità per giorno senza login; i dati confluiscono in anagrafica Persone + adesione all'Evento. Classificazione Staff/Volontario decisa dopo dall'organizzatore (default Ruolo evento "Da definire", Stato "Nuova").
- Codice Fiscale obbligatorio nel form pubblico (deriva data nascita, calcola età, resta su Persona per futura gestione rimborsi Staff); opzione stranieri -> Data di nascita. CF visibile solo in scheda Persona.
- Modelli: Event.data_inizio_allestimento; Person.codice_fiscale; collections `avail_links`, `availabilities`. Endpoint pubblici `/api/public/availability/{code}` (+logo) rate-limited; admin `/api/events/{id}/availability/link*`, `/api/events/{id}/availabilities`, `/api/availabilities/{id}`. File: `Partecipa.jsx`, `AvailabilityDialog.jsx`, `PersonDetailDialog.jsx` (Età+CF), `crm.jsx` (calcAge).
- Predisposto (non implementato ora): QR/WhatsApp/email link, reminder, richiesta a Persone esistenti, modifica disponibilità, conferma, assegnazione Turno, check-in; consultazione disponibilità durante creazione Team/Turni; segnale Disponibile/fuori-fascia; alimentazione Briefing tramite assegnazione reale.

### Backlog aggiornato
- P1: mappatura disponibilità in creazione Team/Turni (mostra chi è disponibile per giorno/fascia); webhook Brevo -> lf_organizers (unsubscribe/bounce).
- P1 (in attesa deploy): test E2E reale creazione template Brevo in produzione (Template ID + mittente).
- P2: QR/condivisione WhatsApp del link disponibilità; punteggio qualità lead; spostamento Prospect<->Demo; pubblicazione Instagram caroselli/Stories/Reel; Stripe/Fatture in Cloud LIVE.

## Brevo disponibilità + Conferma da tabella (2026-06)
- Pipeline: Raccolta disponibilità pubblica -> Persona (dedup email/cellulare/CF) -> adesione (ruolo Da definire, stato Nuova) -> sync Brevo lista "CRMEvent · Disponibilità eventi" (attributi dedicati, MAI il CF) -> 1ª email "Conferma disponibilità" -> Conferma organizzatore (tabella per evento: checkbox Confermato, ruolo inline, filtri, bulk) -> stato Confermata + confirmed_at/by -> 2ª email "Conferma partecipazione" (una sola volta) -> futura assegnazione Team/Turno/Briefing.
- Brevo GATED da env BREVO_AVAILABILITY_ENABLED (default off): in preview e finché non approvato, nessun invio reale; le intenzioni sono loggate in brevo_sync_log (pending) per retry. Template creati come BOZZA via POST /api/brevo/create-availability-templates. Consenso marketing separato e facoltativo (non blocca).
- Endpoint nuovi: POST /api/events/{id}/availabilities/confirm-bulk, POST /api/brevo/create-availability-templates. availability doc: confirmed_at/by, confirmation_email_sent_at/status/error, brevo_status, marketing_consent(+ts/source).

### 2026-06-30 (Nuova pagina /prezzi — FASE 1 frontend COMPLETATA)
- 3 piani FREE/PLUS/PREMIUM con selettore eventi (Fino a 3 / Più di 3) e prezzi dinamici. Solo frontend, Stripe intatto.
- FASE 2 da fare per rendere Plus/Premium acquistabili: vedi ROADMAP.



### MODELLO COMMERCIALE DEFINITIVO (2026-06-30) — SUPERSEDES tutte le regole FREE
- ❌ PIANO FREE ELIMINATO. Rimosse tutte le regole precedenti su FREE (1 evento gratuito/anno, gating FREE, downgrade a FREE). Non vanno implementate.
- ✅ 3 piani A PAGAMENTO per evento (prezzo per anno solare):
  - STARTER 49/99 · PROFESSIONAL 79/149 · PREMIUM 99/199 (€ + IVA, fino a 3 / oltre 3 eventi/anno).
- ✅ TRIAL 14 giorni con accesso PREMIUM sostituisce FREE. Alla scadenza senza acquisto → account in SOLA LETTURA (eventi non modificabili), nessun dato cancellato, CTA per acquistare un piano.
- ✅ Gating rivisto: STARTER=gestione staff · PROFESSIONAL=+gestione evento · PREMIUM=+organizzazione avanzata+marketing/social. Org-level sul miglior piano attivo (Professional/Premium) con evento attivo nell'anno.
- 🆕 FASE 2 — "Piani e prezzi" (Super Admin): listino prezzi gestibile da DB (NO hardcoding), 6 prezzi (3 piani × 2 fasce), sync Stripe con NUOVO Price ad ogni variazione (vecchi Price archiviati per riconciliazione), storico variazioni prezzo, snapshot immutabile del prezzo su ogni acquisto evento. Solo ruolo Super Admin. Gestione sicura errori di sync (DB e Stripe mai divergenti).

### MAPPA DI GATING DEFINITIVA (APPROVATA 2026-06-30) — FASE 2
STARTER — Gestisci il tuo team (49€ / 99€ +IVA per evento):
  Persone/anagrafiche (staff), Staff e volontari, Team, Turni, Disponibilità e conferme, Informazioni allo staff.
PROFESSIONAL — Gestisci tutto il tuo evento (79€ / 149€) [EVIDENZIATO]:
  Tutto Starter + Aziende, Contatti aziendali, Sponsor e partner, Attività, Follow-up, SCADENZE, Assegnazione RESPONSABILI, STATO attività, Ospitalità, Pernottamenti, Pasti, Briefing, Documenti, Mappe e percorsi.
PREMIUM — Organizza e promuovi (99€ / 199€):
  Tutto Professional + Checklist completa evento, Pipeline organizzativa pre-evento, Controllo avanzamento complessivo, Modelli/checklist per tipologia evento, automazioni future, Marketing, Piano editoriale, Calendario social, Libreria media, Creazione contenuti, Gestione+Pubblicazione social.
NOTE:
- Anagrafiche/Persone: gating PER SEZIONE (staff=Starter; aziende/contatti/sponsor=Professional). Mai bloccare l'intera pagina.
- Org-level: Aziende+Strutture da Professional; Libreria media+Impostazioni Social+strumenti marketing da Premium. Gating sul MIGLIOR piano con evento ATTIVO nell'anno, senza modificare il piano dei singoli eventi.
- Attività "normali" (incl. scadenze/responsabili/stato) in PROFESSIONAL; solo l'evoluto (checklist/pipeline/controllo avanzamento/modelli) in PREMIUM.
- Trial 14gg = tutte le funzionalità PREMIUM. Nessun FREE.

### FASE 2 — GESTIONE DINAMICA PREZZI (APPROVATA 2026-06-30)
Struttura a 3 livelli (APPROVATA):
1. `pricing_plans` → LISTINO ATTUALE = fonte di verità (6 doc: 3 piani × 2 fasce). Campi: plan, fascia, net, vat_rate(22), gross, currency, stripe_product_id, stripe_price_id(attivo), status, version, updated_at, updated_by.
2. `pricing_history` → storico append-only: plan, fascia, old_net, new_net, old_stripe_price_id, new_stripe_price_id, changed_at, changed_by.
3. Snapshot IMMUTABILE dell'acquisto su `events.entitlement` (mai toccato da variazioni listino).

/prezzi e Checkout LEGGONO il listino dal DB via API (GET /api/pricing). NESSUN prezzo hardcoded.

FLUSSO AGGIORNAMENTO PREZZO (ordine APPROVATO — archiviazione vecchio Price DOPO il DB):
1. crea NUOVO Price su Stripe;
2. verifica price_id restituito correttamente;
3. aggiorna `pricing_plans` (nuovo prezzo + nuovo stripe_price_id + version++);
4. registra variazione in `pricing_history`;
5. SOLO DOPO i passaggi 1-4 → archivia il vecchio Price Stripe (active:false).
- Se la creazione del nuovo Price fallisce → DB INVARIATO.
- Se errore dopo la creazione ma prima del completamento DB → il nuovo Price NON deve diventare utilizzabile dal Checkout (Checkout usa solo pricing_plans.stripe_price_id attivo); il Price resta ORFANO/non attivo da riconciliare.
- Checkout usa ESCLUSIVAMENTE lo stripe_price_id del record pricing_plans attivo; MAI cercare un Price autonomamente su Stripe.

SNAPSHOT ACQUISTO (immutabile) — campi APPROVATI:
plan, price_tier(fascia), net, vat, gross, currency, year, purchased_at,
event_id, organization_id, pricing_plan_version, quantita (default 1, per uso futuro),
payment_status, upgrade_amount_paid (importo upgrade già pagato),
stripe_price_id, stripe_payment/checkout_ref, invoice_id (FIC).
→ Ricostruibile sempre: cosa ha acquistato il cliente, per quale evento, a quale prezzo e con quale versione di listino.

REGOLA FONDAMENTALE: una modifica del listino interessa SOLO i nuovi acquisti.
Es.: acquisto Professional a 79€+IVA → cambio listino a 89€+IVA → l'anagrafica cliente/evento continua a mostrare 79€+IVA; i nuovi acquisti usano 89€+IVA.

SICUREZZA: solo Super Admin (require_superadmin) modifica il listino; tutte le modifiche tracciate (audit).

PIANI DEFINITIVI: STARTER / PROFESSIONAL / PREMIUM (nessun FREE). Trial Premium 14 giorni senza carta.

### FASE 2 — Logica TRIAL 14 giorni (da implementare, NON ancora fatta)
- Alla registrazione: 14 giorni di prova gratuita con accesso alle funzionalità PREMIUM (prova intera piattaforma).
- Nessuna carta richiesta per iniziare.
- Allo scadere dei 14 giorni senza acquisto: [SUPERSEDED] account resta ATTIVO ma in SOLA LETTURA (nessun piano FREE): l'utente deve scegliere Starter/Professional/Premium per continuare. I dati NON vengono cancellati.
- Per continuare con Plus/Premium l'utente acquista il piano per l'evento (modello per-evento).
- Da implementare in FASE 2 insieme all'adeguamento Stripe + Fatture in Cloud. In FASE 1 aggiornati solo testi/CTA della pagina prezzi.

### FASE 2 — Modello commerciale PER EVENTO (sostituisce mensile/annuale)
- Il nuovo modello NON è più ad abbonamento mensile/annuale ma a **prezzo per evento** su 3 piani FREE/PLUS/PREMIUM (fino a 3 eventi vs più di 3).
- Da adeguare in FASE 2: **Stripe** (nuovi prodotti/prezzi per-evento, checkout per piano+tier) e **Fatture in Cloud** (descrizione riga per piano, importo per-evento). Non ancora toccati.

### Backlog aggiornato (P1)
- Attivazione invii Brevo disponibilità (dopo approvazione utente): BREVO_AVAILABILITY_ENABLED=on in produzione + attivazione template + test invio singolo.
- Consultazione disponibilità in creazione Team/Turni; alimentazione Briefing da assegnazione reale.

### 2026-06-30 (Messaggio 304 — COMPLETATO E VERIFICATO)
- [x] Team Leader dropdown filtrato a Staff & Volontari dell'evento selezionato (esclusi referenti-only), alfabetico, event-aware.
- [x] Pasti con Data inizio | Data fine (retrocompat con `data` singola, no duplicazione, validazione fine≥inizio) — un record copre l'intero periodo.
- [x] Auto-compilazione Luogo/Indirizzo/Referente/Telefono/Google Maps da anagrafica Struttura nei form Pasto e Pernottamento, con nota "Dato non presente".
- [x] Viste aggiornate: Ospitalità Per-giorno (espansione), Per-struttura/Briefing/Area Staff (range leggibile "16–20 ottobre 2026").
- Prossimi P1: passaggio Stripe + Fatture in Cloud in modalità LIVE.

## Super Admin · Scheda "Email disponibilità eventi" (Marketing/Brevo) — 2026-06 (verificato frontend 100%)
- Sezione in /piattaforma (`AvailabilityEmailPanel.jsx`) SOLO Super Admin (org-admin/utenti esclusi; multi-tenant ready per CRMEvent Pro futuro, nessun riferimento Pro in UI pubblica). Mostra i 2 template master (nome, tipo Disponibilità/Conferma, Template ID, stato Attivo/Bozza/Non creato, ultimo aggiornamento) + badge "Invii automatici ATTIVI/DISATTIVATI" (da BREVO_AVAILABILITY_ENABLED, resta off).
- Pulsanti: Aggiorna stato · Crea template in Brevo (anti-duplicato, riusa Template ID esistenti) · Invia email di test per template (Evento di org type=test + email destinatario, dati reali evento+logo via HTML inline; invio manuale indipendente dal flag).
- Endpoint require_superadmin: GET /api/brevo/availability-templates (esteso type_label+updated_at), GET /api/brevo/availability-test-events, POST /api/brevo/availability-test-email (no-op informativo se BREVO_API_KEY assente), POST /api/brevo/create-availability-templates. CF mai a Brevo; chiave mai esposta.
- ORDINE GO-LIVE concordato (produzione): 1) Deploy 2) Crea 2 template master 3) Invio test reale (evento org Test) 4) Verifica utente (mittente/oggetto/logo/nome/data/località/grafica/no Emergent) 5) Attiva template in Brevo 6) Solo dopo conferma utente: BREVO_AVAILABILITY_ENABLED=on. Durante i test in produzione il flag resta off.

## FASE C — Acquisto reale crediti (Stripe TEST) — 2026-06-30 ✅ COMPLETATO e VERIFICATO
- Ricarica crediti dall'Area Account con Checkout Stripe (SOLO TEST): scelta taglio, breakdown IVA 22% esclusa (TaxRate manuale, no automatic_tax), pagamento, ritorno, accredito automatico. Crediti accreditati SOLO dopo conferma server-side (webhook autorevole + fallback confirmation con retrieve su Stripe). Atomico, idempotente (no doppio accredito), org-scoped, registrato nel ledger. Snapshot pacchetto immutabile. Bonus senza valore economico in fattura. Storico acquisti + fattura (simulazione FIC TEST). 6 tagli da credit_packages modificabili dal Super Admin.
- Endpoint: POST /api/credits/checkout, GET /api/credits/checkout-confirmation, GET /api/credits/purchases; webhook kind=credit_purchase.

### Backlog aperto (in attesa autorizzazione utente)
- FASE D — Sostituzione modello commerciale: rimuovere listino per-evento, sostituire /prezzi con acquisto Crediti, ripulire EventPlanManager, aggiornare /demo, migrare le org esistenti (+100 crediti). (P0, NON avviare senza ok utente)
- FASE E — Pagamenti LIVE: Stripe LIVE per i pacchetti crediti + Fatture in Cloud reale per ricariche + auto-ricarica. (P1)
- Attivazione consumi reali (era FASE C nel piano originale, ora rinviata): agganciare reserve→settle ai servizi IA/briefing/automazioni/email/Calendar/WhatsApp. credit_services restano DISATTIVATI finché l'utente non autorizza. (P0)
- Config Stripe account per checkout in EUR puro (opzionale).

## FASE D + Bilingue Partecipa — 2026-06-30 ✅ COMPLETATO e VERIFICATO (100%)
- Modello a crediti reso pubblico: /prezzi=pagina crediti, registrazione con 100 crediti + welcome, Account ripulito, /demo aggiornata, banner trial rimosso. Super Admin: tab Migrazione con dry-run (11 org, 4 idonee +400, 7 escluse) — migrazione NON eseguita (attende autorizzazione).
- Home hero title aggiornato. Pagina pubblica /partecipa bilingue IT/EN (?lang, selettore, logo fondo bianco, metadato compilation_lang, doppio link IT/EN nella maschera evento).

### Backlog aperto (attende autorizzazione utente)
- Eseguire migrazione org esistenti (+100 crediti alle 4 idonee) dopo approvazione del dry-run. (P0)
- Attivazione consumi reali reserve→settle su servizi IA/briefing/automazioni/email/Calendar/WhatsApp (credit_services off). (P0)
- Stripe LIVE + Fatture in Cloud reale + auto-ricarica. (P1)
- Rimozione definitiva vecchio sistema commerciale per-evento (verifica separata). (P2)

## FASE E — Prima attivazione consumi crediti — 2026-06-30 ✅ backend COMPLETATO e VERIFICATO (24/24)
- Catalogo consumi configurato (Super Admin, non hardcoded): Assistente IA=1, Contenuti=2, Briefing IA=3, Analisi evento=5, Checklist/piano IA=5, Immagini=5 (attivi). Google Calendar gratis (consumo off). Newsletter/WhatsApp/SMS/Automazioni NON attivi.
- Motore reserve→settle/release agganciato via `_charge_begin`. Endpoint REALI a consumo: /api/social/generate, /social/posts/{id}/regenerate, /social/plan/generate (ai_content=2). Saldo insufficiente→402 (no esecuzione), idempotenza, isolamento, ledger completo. Storico invariato alle modifiche costo.
- PENDING: (a) transparency UI (costo prima + "Ricarica crediti" su 402) sulle azioni AI; (b) collegamento consumi alle funzioni AI non ancora esistenti come endpoint (briefing IA, analisi evento, checklist/piano IA, generazione immagini, assistente IA) — costi già configurati, si agganceranno alla creazione delle feature.

### Backlog aperto (attende autorizzazione)
- Transparency UI consumi + gestione 402 con apertura ricarica. (P1)
- Collegare consumi alle future funzioni AI (briefing/analisi/checklist/immagini/assistente). (P1)
- Definire costi/contabilizzazione per Newsletter/WhatsApp/SMS/Automazioni prima di attivarli. (P1)
- Migrazione org esistenti (+100), Stripe LIVE + FIC reale. (P0/P1)

## FASE E.1 fix + E.2 Evento attivo a crediti — 2026-06-30 ✅ backend COMPLETATO e VERIFICATO
- E.1: consumo ai_content scollegato dal Social (marketing piattaforma). Catalogo distingue active (disponibilità) vs consumo_active (consumo). Bugfix idempotenza su saldo insufficiente (claim cancellato).
- E.2: evento attivo = 20 crediti/30gg (catalogo event_active_period, configurabile). Stati preparazione/attivo/sospeso/concluso. Attivazione/riattivazione, motore rinnovo idempotente, guardia centralizzata scritture, dry-run, UI EventCreditDialog. Eventi legacy non bloccati/migrati.
- Test: test_credits_faseE2.py 18/18, test_credits_faseE.py 24/24.

### Backlog aperto (attende autorizzazione)
- Attivare cron rinnovi (proposta in EVENT_RENEWAL_CRON_PROPOSAL.md). (P0)
- Migrazione eventi/org esistenti (solo dopo revisione dry-run). (P0)
- Aggiornare copy pubblico Home/prezzi al modello "attivi l'evento con i crediti". (P1)
- Futura funzione "contenuti evento" lato org che usi ai_content. UI trasparenza consumi lato org quando esisterà. (P1)
- Stripe LIVE + FIC reale. (P1)

## FASE prep LIVE (Stripe mode + billing + FIC emissione reale + pannello SA) — 2026-10 ✅ (resta TEST/dry-run)
- Stripe: modalità esplicita `STRIPE_MODE` (test|live) con risoluzione secret per-mode (`*_LIVE`/`*_TEST`, generico solo in test), coerenza all'avvio (nessun fallback LIVE→TEST), `_assert_stripe_ready()` blocca checkout se incoerente. `_get_tax_rate_id` usa `STRIPE_TAX_RATE_ID` se presente.
- Billing: `_billing_missing()` (Privato: nome/cognome/CF IT; Azienda IT: ragione sociale/P.IVA/indirizzo + SDI o PEC). Gate HARD in `/credits/checkout` (400 billing_incomplete) + endpoint `/account/billing/validate`. Form frontend già Privato/Azienda.
- FIC: `FIC_MODE` (test=dry-run|live). `_emit_credit_invoice()` emette automaticamente dopo accredito, NON blocca pagamento/accredito, idempotente anti-duplicato, salva attempts/last_attempt/error/stato/doc_id/numero/importi. Metodo di pagamento aggiunto solo in live (FIC_PAYMENT_ACCOUNT_ID/METHOD, non hardcodato). Retry `/platform/invoices/{id}/retry-emit`.
- Super Admin: `/platform/integrations/status` (no secret) + `/platform/credit-invoices` + tab "Fatture & Integrazioni" (Pagamento/Crediti/Fattura + Riprova emissione).
- Testato: Stripe config_ok test, gate billing 400 con lista campi mancanti, SA list, retry 404, badge stato. Tutto resta TEST/dry-run; nessuna transazione reale.

## FASE 1 — Audit pagamenti LIVE (Stripe + Fatture in Cloud) — 2026-10 (sola lettura)
- Stripe ricariche (`/credits/checkout`): modalità TEST. `STRIPE_MODE` presente in .env ma NON usato nel codice → modalità dipende solo dalla chiave. Flusso completo e robusto: IVA 22% exclusive EUR via TaxRate on-demand, metadata credit_purchase (org_id/purchase_id/importi), success/cancel su origin_url client, webhook firmato `/api/stripe/webhook`, accredito idempotente (`credit_purchase:{session}` + status paid, indice unico), nessun doppio accredito su retry, storico `credit_purchases`.
- Fatture in Cloud: SOLO simulazione/dry-run. Webhook crea solo record fattura (`da_emettere`), non emette. `/fic/issue` forzato dry_run=True; `/fic/simulate` nessuna chiamata FIC/SDI. Manca flusso emissione reale su pagamento + metodo di pagamento nel payload. OAuth predisposto (token in `fic_settings`).
- Dati fatturazione (`BillingDetails` su org.billing): struttura OK ma validazione debole (checkout blocca solo su `paese` mancante). Da rafforzare per azienda/professionista (P.IVA, indirizzo, SDI/PEC) e privato (CF) prima del LIVE.
- Mancano per LIVE: switch LIVE/TEST da secret; secrets Stripe LIVE (SECRET/PUBLISHABLE/WEBHOOK_SECRET); nell'account LIVE webhook + TaxRate 22% + dominio crmevent.it; OAuth FIC produzione + flusso emissione reale.
- NESSUNA modifica effettuata in questa fase. In attesa secrets/decisioni utente prima della FASE 2.

## Percorsi: pulsanti allegati + Meet per demo confermate — 2026-10-08 ✅ VERIFICATO (iter 88 UI 5/5; regex query-string corretta e riverificata)
- GET /api/maps-attachments?evento_id= (sezione mappe, org + team): allegati da gpx_url/pdf_url/immagine_url/file_url solo se esistenti in db.files (stessa org, non cancellati; query string ignorata) o link esterni http. Events.jsx: rimosse etichette GPX presente/assente; AttachmentButtons (Apri GPX → gpx-viewer con mappa e Scarica; Apri PDF/immagine nuova scheda; Apri file download).
- demo_booking.meet_for_demo: confirm/reschedule crea/aggiorna Meet sul calendario dell'assistenza (SIMULATO in preview), cancel lo rimuove; link nelle email operative e nel DemoBox (lead-demo-meet).


## Prenota una Demo → Brevo lista Lead ID 8 — 2026-10-08 ✅ VERIFICATO (iter 87, backend 11/11)
- backend/demo_booking.py: sync_lead (upsert per email, updateEnabled, listIds=[BREVO_LEAD_LIST_ID=8], SOURCE "Prenotazione Demo CRMEvent", attributi TELEFONO/DATA_RICHIESTA/DATA_DEMO/STATO_PRENOTAZIONE/CONSENSO_MARKETING/DATA_CONSENSO_MARKETING), stato in lead.brevo_sync; email operative (ricevuta/confermata/riprogrammata/annullata/promemoria); tick nel cron brevo-funnel-tick (retry 1/h max 5, promemoria giorno prima una sola volta).
- create_lead: demo_slot + demo_status "da_confermare", marketing_consent(+_at); funnel commerciale solo con consenso, mai ripetuto per email, mai se opt-out; nessuna creazione di liste. POST /leads/{id}/demo (SA confirm/reschedule/cancel), POST /leads/{id}/brevo-sync.
- Form pubblico: data/ora preferite + consenso marketing facoltativo. Leads (SA): DemoBox.
- PRODUZIONE: aggiungere BREVO_LEAD_LIST_ID=8 ai secret (altrimenti usa l'ID salvato nelle impostazioni).


## Colonna "Mansione" in Staff / Volontari — 2026-10-08 ✅ verificato con screenshot (1440/375/430)
- Persons.jsx (tab Staff/Volontari): colonna Mansione subito dopo Team, valore = campo esistente Qualifica (persons.ruolo) o "—", ordinabile; card mobile con righe etichettate Team e Mansione. Ordinamento predefinito Cognome→Nome invariato.


## Rimossa voce "Assistenza" dal menu laterale — 2026-10-08 ✅ verificato con screenshot (desktop + 390px)
- ORG_NAV senza /assistenza (desktop e mobile); l'accesso resta dal pulsante Tiffany nell'header. Pagina e route /assistenza invariate.


## Header: pulsante Assistenza + Cerca compatto — 2026-10-08 ✅ verificato con screenshot (375/390/430/1440)
- Layout.jsx header: spacer + Cerca 220px (lg 260px, placeholder "Cerca...", dropdown risultati 22rem a destra) → pulsante "Assistenza" (Tiffany #0ABAB5, testo nero, icona Headset, link /assistenza, sempre visibile) → Tutorial → Novità → Notifiche → Profilo. Mobile: lente che apre la riga di ricerca esistente; nessuno scroll orizzontale.


## 5 nuovi Modelli Pipeline sportivi — 2026-10-08 ✅ VERIFICATO (iter 86, backend 22/22)
- backend/pipeline_seed_sports.py: Triathlon (92), Nuoto in acque libere (77), Ciclismo su strada (77), Mountain Bike (76), Trail Running (93) = blocco comune + attività specifiche, ordinate per offset; fornitore/referente nelle note; nota di verifica normativa su autorizzazioni/sicurezza. Seed idempotente per key in _ensure_pipeline_templates (Running/Generico invariati).
- SA Modelli Pipeline: ordine A–Z, flag in_use, delete 409 se usato da un evento (pulsante disabilitato).
- GET /events/{id}/pipeline/templates → `suggested` da tipologia (suggest_template); EventPipeline preseleziona + badge "Consigliato". Aggiunta tipologia standard "Mountain Bike".


## Pagamenti e Crediti (Super Admin) + rimozione link Impostazioni dal menu profilo — 2026-10-08 ✅ VERIFICATO (iter 85)
- Rimosso solo il link duplicato "Impostazioni" dal menu profilo (aggiunto il 2026-10-08 con il fix header mobile). Pagina /impostazioni e voce nel menu laterale Admin invariate.
- Analisi MASSIMO GHEZZI: "Trial" = organizations.subscription.status legacy (mai aggiornato dagli acquisti crediti); Stripe Customer ≠ pagamento; "non_inviato" = valore scritto alla creazione del documento FIC (CRMEvent non invia allo SDI e prima non rileggeva lo stato). Nel DB di produzione Emergent l'org NON ha acquisti/fatture/stripe customer → i dati citati dall'utente sono in un altro ambiente (probabilmente Aruba).
- GET /api/platform/payments (A–Z, tipo Cliente/Trial/Test/Interna, saldo, ultimo acquisto, importo, stato Stripe, stato fattura, stato SDI) + POST /api/platform/payments/refresh {org_id?}: SOLA LETTURA Stripe (Session/PaymentIntent) e FIC (issued_documents fieldset detailed → ei_status → fic_stato_sdi), acquisti TEST saltati; audit payments_status_refresh.
- UI: components/PaymentsCredits.jsx (tabella + card mobile, Aggiorna stato / Aggiorna tutte) + "Storico abbonamenti" collassabile (dati legacy conservati, nessun ID Stripe o documento fiscale cancellato).


## Assistenza in videochiamata (Google Meet) a crediti — 2026-10-08 ✅ VERIFICATO (iter 84, backend 25/25 + frontend)
- backend/video_support.py (router dedicato): config disponibilità SA (fasce settimanali, chiusure, preavviso, orizzonte; calendario = SA che salva), slot 30 min che escludono le prenotazioni e il free/busy di Google, prenotazione reserve → Meet (conferenceData) → settle (release + stato errore se il Meet fallisce), indice unico slot_lock, idempotency_key, email di conferma. Annullo org ≥24h riaccredito / <24h no; SA sempre riaccredito; riprogrammazione org 1 volta ≥24h, SA sempre. Note interne SA.
- Meet SIMULATO solo fuori produzione con VIDEO_SUPPORT_MEET_SIMULATION=1 (backend/.env preview); email saltate in simulazione. In produzione serve Google Calendar del SA collegato (credenziali OAuth già usate da CRMEvent).
- Catalogo: servizio video_support (disattivato di default, checkbox "Prenotabile" nel catalogo SA). service-costs lo mostra solo se attivo → Simulatore costi in Account (ServiceCosts).
- UI: /assistenza (+ /assistenza/prenotazioni) per tutti i membri dell'org (admin vede tutte le prenotazioni dell'org); /piattaforma/assistenza-video per SA.
- Novità: release "2026-10-08-assistenza-video" in releases.json (fixed_text, requires_service): bozza creata solo in produzione; pubblicazione bloccata finché il servizio non è attivo.
- Fix: al login viene rimosso acting_org_id stale (X-Org-Id di un account precedente).


## Super Admin: Accedi come utente (assistenza) — 2026-10-08 ✅ VERIFICATO (iter 83, backend 13/13 + frontend)
- /piattaforma/utenti (PlatformUsers.jsx, nav "Gestione Utenti"): Cognome e Nome, Email, Org, Ruolo, Stato, Ultimo accesso, "Accedi come". Ordine Cognome→Nome; ricerca SOLO cognome/nome (scelta utente); filtri org/ruolo/stato; card su mobile.
- Backend: POST /api/platform/impersonate {user_id, org_id} (require_base_superadmin) → support_sessions (token solo hash, cookie httpOnly `support_session`, 30 min). get_current_user restituisce l'utente target con `support`; _resolve_active_org usa l'org della sessione e il ruolo reale (X-Org-Id ignorato); nessun privilegio SA. Multi-org: 409 choose_org + cambio dal banner. POST /api/platform/impersonate/stop; logout chiude anche l'assistenza.
- Scelta utente: NON sola lettura per account attivi (ogni scrittura → audit impersonation_action; /api/auth/* bloccato); sola lettura per account/membership disabilitati.
- Audit: impersonation_started / ended / expired / action.
- UI: SupportBanner (sticky sopra l'header, anche in VolunteerLayout e CompleteProfile/CompleteOrg) con tempo rimanente, cambio org, Anteprima mobile (iframe 390px), Torna a Super Admin (ripristina pagina di partenza via sessionStorage).


## Permessi e accessi Team Leader — 2026-10-08 ✅ VERIFICATO (iter 82, backend 22/22 + frontend)
- Nomina automatica da teams.responsabile_id (persona collegata o stessa email), uno o più team, revoca immediata al cambio Team Leader (calcolata a ogni richiesta).
- permissions.py: `team_leader` {edit_members, manage_shifts} (default off) + TL_RULES/tl_allows. _enforce_perm: se la sezione non concede l'azione ma l'utente guida Team → accesso `via_tl` limitato ai Team guidati (lettura garantita: staff, teams, shifts, disponibilità, persons-enriched, scheda persona, dashboard). Team sempre in sola lettura via nomina.
- Filtri: Anagrafiche/persone per utenti con ambito Team = componenti dei Team accessibili + contatti non Staff solo con sezione Anagrafiche. Via TL solo componenti già nel team (niente persone senza team). Disponibilità filtrate per team. Inviti: senza sezione Staff solo team guidati.
- Dashboard: blocco `my_teams` (componenti, staff/volontari, richiesti/assegnati/mancanti, turni/scoperti, disponibilità, inviti inviati, registrati) → components/MyTeams.jsx.
- UI: blocco "Permessi Team Leader" in Permissions.jsx; perms.js tlCan + pseudo-sezioni teams/turni; colonna "Invito" in Staff/Volontari (etichetta "Registrato"). Attività escluse per scelta utente.


## Permesso "Invio inviti email" — 2026-10-08 ✅ VERIFICATO (iter 81, backend 11/11 + frontend)
- permissions.py: `send_invites` (default False per tutti; Admin Org sempre abilitato). Toggle Attivo/Disattivo in PermFields (Utenti e Permessi), incluso nello storico.
- Copre SOLO l'invito area personale (POST /api/persons/{id}/invite, template/link esistenti) con ruolo staff/volunteer. L'invito account CRM (org_invites) resta solo Admin.
- Destinatari verificati server-side: presenze staff in Team/eventi accessibili + flag manage_staff/manage_volunteers. Non-admin bloccati su accesso disabilitato e su email con account CRM esistente.
- Anti-doppione 24h: singolo 409 `recent_invite` salvo `force` dopo conferma; multiplo POST /api/person-invites/bulk salta e segnala. Tracciati last_invite_at / last_invite_by / invite_count + audit `person_invite_sent`.
- UI: components/PersonInvites.jsx (dialog con conferma + Reinvia + ultimo invito; barra invio multiplo con checkbox). Pulsanti nascosti senza permesso (canSendInvites).


## Dashboard dinamica per permessi — 2026-10-08 ✅ VERIFICATO (iter 80, backend 9/9 + frontend)
- GET /api/dashboard: restituisce `sections` (permessi effettivi letti a ogni richiesta) e rimuove i blocchi non autorizzati (eventi, crm parziale aziende/anagrafiche, commerciale+grafici senza sponsor, attività/follow-up separati, staff con scope Team/eventi). Nessuna query sulle sezioni non autorizzate.
- Dashboard.jsx: KpiGroup mostra solo i blocchi presenti, griglia adattiva (niente spazi vuoti), PipelineAttention solo con permesso pipeline, filtro eventi solo con eventi, messaggio "dashboard-empty"; ricarica al ritorno sulla scheda (permessi aggiornati senza nuovo login).

## Ospitalità & Pasti: filtro Ruolo predefinito "Staff" — 2026-10-08 ✅ verificato (screenshot)
- Hospitality.jsx: fRuolo iniziale "staff" (tutte le org); "Tutti i ruoli"/Volontario ecc. restano selezionabili. Altri filtri invariati.

## Header mobile + menu profilo — 2026-10-08 ✅ VERIFICATO (iter 79)
- Layout.jsx: su <640px la ricerca diventa icona (riga di ricerca sotto l'header), lo switcher org si sposta nel drawer (mobile-org-switcher), il Tutorial va nel menu profilo; profilo sempre visibile a destra (shrink-0). Menu profilo: Profilo & Account · Impostazioni (solo se can(user,"admin")) · Tutorial (mobile, non superadmin) · Esci; chiusura toccando fuori. Pannello notifiche a larghezza schermo su mobile. Desktop invariato.
- Ruoli Utente/Collaboratore non testati con login reale (nessun account di prova): logica verificata nel codice.

## REGOLA PERMANENTE: persone "Cognome Nome" + ordinamento A–Z per cognome — 2026-10-08 ✅ VERIFICATO (iter 78)
- Helper `frontend/src/lib/names.js` (personName, sortPersons, personOptions) da usare in ogni nuovo elenco/dropdown di persone. Backend: `_fmt_person`, persona_nome briefing, label ricerca, _member_view (preferisce persona collegata) in formato Cognome Nome.
- Applicato a Staff/Volontari/Da classificare/Anagrafiche (header "Cognome e Nome"), Team, Turni (colonna Persona ordinabile; default turni resta cronologico), Utenti (OrgUsers), Invito, Ospitalità, Briefing, Lead, Disponibilità, Aziende, dropdown Referente (Attività, Follow-up, Sponsor), StaffAssignSelect, Pipeline. Solo visualizzazione: nessun dato DB modificato.

## Automazioni email centralizzate in Email & Brevo — 2026-10-08 ✅ VERIFICATO (iter 77)
- Rimossi FunnelPanel e AvailabilityEmailPanel dalla Dashboard Amministrazione (Platform.jsx). /marketing/brevo a schede: Funnel CRMEvent (FunnelPanel) | Staff & Volontari (AvailabilityEmailPanel, unica istanza, card su mobile) | Liste e contatti (RegisteredUsersPanel + OrgListsPanel). Deep link ?tab=funnel|staff|liste. Solo spostamento UI: API, stato, trigger, webhook, liste e template invariati.

## Liste Brevo per organizzazione (liste esistenti preservate) — 2026-10-08 ✅ VERIFICATO (iter 76, 10/10 + frontend)
- Liste esistenti INVARIATE: CRMEvent · Lead (+Funnel Demo), CRMEvent · Utenti registrati, CRMEvent · Disponibilità eventi (ha già attributo ORGANIZZAZIONE), CRMEvent – Prospect.
- Nuove liste per (org_id, categoria): {OrgSlug}_Staff/_Collaboratori/_Utenti_invitati/_Volontari/_Referenti_Aziendali in cartella "CRMEvent · Organizzazioni"; mappa in `brevo_org_lists` (org_id, category, list_id, list_name); create solo se ci sono contatti; solo aggiunte (add_existing_to_list), mai rimozioni, mai riattivazione dei disiscritti, nessun funnel. Modulo `backend/brevo_org_lists.py`, UI `OrgListsPanel.jsx` in /marketing/brevo.
- Interruttore Super Admin (`settings.brevo_org_lists_enabled`, default OFF) + anteprima + "Approva e sincronizza" per org; audit brevo_org_lists_toggle/sync.
- Percorsi: registrazione autonoma → invariato (users.self_registered=True o owner org). Invitati (invite accettato / member_added) → NON più in "Utenti registrati"; vanno in {Org}_Utenti_invitati (solo se interruttore ON). Nessuna migrazione: chi è già in Utenti registrati resta.
- In preview la chiave Brevo non è valida (401): sync reale da provare in produzione.

## Invita utente dallo Staff + Avviso rinnovo + Riepilogo costi + Profilo unificato — 2026-10-07 ✅ VERIFICATO (iter 75: backend 13/13, frontend OK)
- Relazione: Persona (persons) → Account (users, solo auth) → membership (role, permissions, persona_id) → accessi Eventi/Team. "Staff" = persone con presenza staff/collaboratore.
- `GET/POST /api/platform/organizations/{org_id}/staff-candidates` (ricerca A–Z cognome; aggiunta allo Staff con evento). `POST .../invites` richiede persona_id Staff; 409 se esiste già un account; email mancante salvata sulla stessa persona; `POST .../members` richiede persona_id. Componente `StaffInviteDialog.jsx` (OrgUsers + OrgDetail Super Admin).
- Avviso saldo insufficiente: in run_event_renewals, 7 giorni prima (MAINT_NOTICE_DAYS) email agli Admin org, una volta per scadenza (events.maint_notice_for), audit maint_low_balance_notice.
- `GET /api/credits/service-costs` + card "Costi dei servizi". "Account e abbonamento" rimosso dal menu: tab "Crediti e fatturazione" in /profilo (/account → redirect con query; Stripe success_url aggiornato).
- releases.json: aggiunte 2 voci al rilascio 2026-10-08-novita.

## Costi per servizio semplificati + addebiti reali — 2026-10-07 ✅ VERIFICATO (iter 74)
- Super Admin → Servizi e crediti → Servizi: solo Servizio | Descrizione completa | Costo in crediti (A–Z, card su mobile). Modalità/unità/flag restano interni (non modificabili da UI). Costo intero ≥0, letto a runtime dal catalogo.
- Mostrati solo i servizi collegati a un addebito reale (LINKED_CREDIT_SERVICES): Assistente CRMEvent (1/risposta utile), Attivazione evento (30 una tantum), Mantenimento evento (20/mese fino alla data evento), Pipeline Evento Pro (20 una tantum/evento), Google Calendar (20 una tantum/org, ORA dal catalogo), Generazione briefing (30, NUOVO: addebitato alla prima pubblicazione versione per evento, idempotency ai_briefing:{event_id}; org legacy esenti; dialog Pubblica mostra l'addebito). Nascosti finché non collegati: analisi, checklist, contenuti, immagini, automazioni, newsletter, WhatsApp, SMS.
- Descrizioni iniziali applicate una sola volta (flag desc_v2), poi modificabili.
- Rinnovo automatico Mantenimento: POST /api/cron/event-renewals (Bearer WEBHOOK_CRON_SECRET) + `.emergent/crons.yml` ogni giorno 03:00 UTC. Su Aruba serve crontab di sistema equivalente.
- NB: il briefing NON è generato con AI (è costruito dai dati evento).

## Prova automatica alla registrazione + niente "Attiva evento" — 2026-10-08 ✅ VERIFICATO (iter 95 + fix)
- La prova parte alla registrazione (organizations.saas.trial_start/trial_end). Per le org ad abbonamento: eventi creati già operativi (credit_state attivo), nessuna colonna o badge crediti, nessuna azione "Crediti", nessun ActivationGate né dialog "crediti insufficienti"; POST /events/{id}/activate → 400. Org legacy a crediti invariate.
- Fix: crash del menu "Altre" in Eventi (azione undefined filtrata). Header mobile: "Prenota una demo" solo icona sotto i 640px, così il profilo resta visibile a 375px.

## Header interno riorganizzato + tipografia −10% — 2026-10-08 ✅ VERIFICATO (iter 94)
- Pulsante unico: "Prenota una demo" (`header-demo-button`, apre WelcomeDemo sul calendario) finché `saas.trial_active`, poi "Assistenza" (regole del piano). Tolta la voce Demo dal menu profilo; la Demo è prenotabile da qualsiasi membro dell'organizzazione in prova.
- Ricerca: GlobalSearch in alto a sinistra nella Dashboard; nelle altre pagine icona Cerca nell'header che apre la stessa ricerca.
- Novità: solo icona + contatore delle non lette (title/aria "Novità").
- Tipografia: `src/app-typography.css` riduce del 10% le classi text-* (prefissi responsive inclusi, text-xs minimo 0,72rem) solo con `body.app-shell`, impostata dal Layout autenticato; sito pubblico invariato.
- "Lo farò in seguito" uniforme nel flusso di benvenuto e Demo.

## Rimozione "100 crediti" + benvenuto unico — 2026-10-08 ✅ VERIFICATO (iter 93)
- Registrazione: nuovo sottotitolo "prova CRMEvent gratuitamente per 14 giorni", rimosso il popup "Hai ricevuto 100 crediti" (dopo la registrazione si va su /app → unico popup WelcomeDemo). Footer: "Prezzi" e "14 giorni di prova gratuita". Tolto "GOLD" dai testi della prova (/prezzi, /demo, email benvenuto/3 giorni/scadenza, header).
- WelcomeDemo: "La tua prova gratuita di 14 giorni è attiva", pulsanti "Prenota una demo" / "Lo farò in seguito" (anche il link nel calendario). Per i nuovi organizzatori il tutorial non si apre più da solo (resta disponibile dal pulsante Tutorial).
- Backend: le nuove org cliente ricevono la prova (init_trial) e NON il bonus di 100 crediti (`_grant_signup_bonus` resta solo per le org non cliente e per lo strumento di migrazione Super Admin). Crediti, saldi, movimenti e fatture storici invariati.

## Azioni rapide + Marketplace — 2026-10-08 ✅ VERIFICATO (iter 92: backend 9/9, frontend OK)
- Menu: Dashboard → Azioni rapide (/azioni-rapide, scorciatoie filtrate per piano e permessi "create") → Marketplace (/marketplace), poi le voci esistenti. "Cosa richiede attenzione" rinominata "To Do List" (resta in Dashboard).
- `marketplace.py`: catalogo `marketplace_services` (6 servizi iniziali "Prossimamente", non acquistabili), acquisti `marketplace_purchases` per org/evento, checkout Stripe TEST (una tantum con fattura / mensile / annuale), attivazione solo con verifica su Stripe (webhook o conferma lato server), rinnovi, pagamenti falliti e annullamenti, fatture (forfettario, FIC LIVE tramite `_emit_saas_invoice`). Il pagamento a consumo e l'addebito a crediti sono solo configurabili. LIVE bloccato finché non si imposta MARKETPLACE_STRIPE_LIVE_ENABLED=1.
- Nuovo permesso `marketplace_purchase` ("Acquisto servizi Marketplace"); Super Admin /piattaforma/marketplace (catalogo + acquisti); Profilo → "Servizi aggiuntivi".

## Home senza "GOLD" nella prova + pulsante prova nell'header — 2026-10-08 ✅ VERIFICATO (iter 91)
- Home: testi della prova senza "GOLD" ("14 giorni di prova gratuita"), rimosso "Guarda la demo", CTA "Registrati gratis" → /registrati (PlansSection accetta la prop `claim`, usata solo in Home).
- Header interno: `TrialButton.jsx` ("N giorni rimasti" / "N gg" su mobile, ambra negli ultimi 3 giorni, "Prova terminata"), popup con riepilogo BRONZE/SILVER/GOLD e "Scopri i piani" → /profilo?tab=abbonamento; dati da /api/saas/me (aggiornati al focus della scheda e ogni 15 minuti). Nascosto con abbonamento acquistato, per le org legacy e per il Super Admin. Su mobile durante la prova il pulsante Assistenza mostra solo l'icona. Il vecchio indicatore resta solo per "pagamento non riuscito".

## Home "Registrati gratis" + Benvenuto con Demo post-registrazione — 2026-10-08 ✅ VERIFICATO (iter 90: backend 11/11, frontend OK)
Richiesta utente: sostituire il form della Home con una sezione promozionale Tiffany a due colonne; tutte le CTA di registrazione con la dicitura "Registrati gratis"; dopo la registrazione una schermata "Benvenuto in CRMEvent!" con Demo facoltativa (30 min, Google Meet), disponibilità da Super Admin → Demo. Scelte: il form Demo della Home è sostituito (la Demo resta su /demo e nel benvenuto); nuova sezione Super Admin → Demo con fasce orarie proprie sul calendario dell'assistenza; illustrazione generata.
- Backend `demo_slots.py`: config `demo_slot_config`, slot condivisi senza sovrapposizioni (`demo_slot_locks` + bookings assistenza + freebusy), `/api/demo/welcome`, `/api/demo/slots`, `/api/demo/welcome/book` (lead esistente riusato, Meet obbligatorio altrimenti 502, email di conferma), `/api/demo/welcome/dismiss`, `/api/platform/demo/config`. `users.welcome_demo` = pending | dismissed | booked (impostato alla registrazione autonoma).
- Frontend: `WelcomeDemo.jsx` (passaggi, calendario mensile, orari, dati precompilati, conferma), voce di menu profilo "Prenota una demo gratuita", tutorial rinviato finché il benvenuto è aperto, pagina `/piattaforma/demo`, sezione `home-register-cta`.
- Fasce Demo iniziali impostate: lun-ven 10:00-12:00, preavviso 12h (da modificare in Super Admin → Demo).

## Abbonamenti BRONZE / SILVER / GOLD — 2026-10-08 ✅ VERIFICATO (iter 89: backend 22/22, frontend 100%)
Richiesta utente: nuovo modello commerciale a 3 abbonamenti (BRONZE €19/€182,40 · SILVER €49/€470,40 · GOLD €79/€758,40), prova GOLD 14 giorni senza carta (max 3 videochiamate), gating funzionalità frontend+backend, header giorni rimanenti, sezione Prezzi pubblica, "Il mio abbonamento", quote Google Meet, Stripe TEST ricorrente, FIC, Super Admin, migrazione crediti, email. Scelte utente: org esistenti restano sul modello a crediti finché non si approva la migrazione; crediti nascosti per le org in abbonamento; fatture dei pagamenti TEST registrate come documenti di prova non inviati a FIC; tutto in un'unica sessione.
- Backend `subscriptions.py`: config piani in `saas_config` (+ `saas_config_history`), stato in `organizations.saas`, controllo dei piani centralizzato `_enforce_plan` in require_admin/require_org_admin (403 plan_feature / plan_readonly), Stripe Checkout in modalità subscription (trial_end = fine della prova), upgrade immediato con conguaglio in anteprima, downgrade tramite Subscription Schedule alla scadenza, cancel/resume, webhook (rilegge la subscription), quote video atomiche `saas_video_quota`, cron `saas-trial-tick` (08:00 Roma), email idempotenti `saas_emails`.
- Prezzi Stripe senza IVA (regime forfettario); abbonamenti LIVE bloccati finché non si imposta SAAS_STRIPE_LIVE_ENABLED=1.
- Frontend: PlansSection (Home #prezzi + /prezzi), MySubscription (Profilo → Il mio abbonamento), TrialChip nell'header (+ barra su mobile), voci menu bloccate con lucchetto e pagina PlanUpgrade, Assistenza con quote del piano, Super Admin /piattaforma/abbonamenti (Organizzazioni / Piani e prezzi / Migrazione crediti).
- Backlog: approvare la strategia di migrazione delle org legacy; limiti di uso equo per l'IA nelle org in abbonamento; bollo €2 sopra €77,47 in attesa del commercialista (non attivo).
- 2026-10-08 Attivazione LIVE preparata: abbonamenti LIVE attivi di default al deploy (interruttore di emergenza SAAS_STRIPE_LIVE_ENABLED=0); fattura reale automatica `_emit_saas_invoice` su FIC LIVE: aliquota 0% natura N2.2 (o FIC_VAT_ID_FORFETTARIO), dicitura forfettario L. 190/2014, sezionale FIC_SAAS_NUMERATION="/FVL", invio SDI, idempotente (lock + fic_document_id), nuovi tentativi giornalieri (max 6) dal cron saas-trial-tick; diagnostica LIVE controlla gli eventi webhook degli abbonamenti. Verificato con test simulato (payload FIC, nessuna chiamata reale).

## Sistema "Novità" (rilascio → bozza AI → approvazione Super Admin → pubblicazione → badge) — 2026-10-07 ✅ VERIFICATO (iter 73: backend 18/18, frontend 20/20)
- Rilevamento rilascio REALE: registro `backend/releases.json` distribuito col codice; all'avvio, SOLO se `CRMEVENT_ENV=production`, `news.sync_releases` registra i rilasci mai visti (lock atomico `news_releases.id` unico) e crea le bozze. Preview/branch/sviluppo: mai bozze automatiche. Ad ogni nuovo rilascio aggiungere una voce in releases.json (id, date, changes[area, kind, note, fallback_title/text, user_visible]); kind bugfix/tecnica/refactoring/server o user_visible=false vengono ignorati; più modifiche della stessa area = una sola Novità.
- Testo generato da GPT (openai gpt-5.6-terra, chiave Emergent) per l'utente finale; fallback al testo di riserva.
- Super Admin `/piattaforma/novita`: Da approvare | Pubblicate; Approva e pubblica · Modifica (solo bozze) · Elimina (non pubblicate) · Ritira/Ripubblica; tracciabilità (rilascio, testo generato/modificato, approvatore, data pubblicazione) solo admin; audit news_*. In preview: "Simula rilascio in produzione" (bozze marcate TEST; 403 in produzione).
- Utenti: `/novita` card mobile-first (solo pubblicate, dalla più recente); header "Novità · N" (badge su mobile), azzerato con POST /news/mark-read (`news_reads`).
- Backend `backend/news.py` (router incluso in server.py). Collezioni: news_items, news_releases, news_reads.
- In preview esistono 2 bozze simulate (TEST) per prova.

## Team "Nota" + REGOLA PERMANENTE Mobile First — 2026-10-07 ✅ VERIFICATO (iter 72, 30/30)
- Tabella Team: nessuna colonna Descrizione. In Azioni: Modifica (matita) | Nota (icona+etichetta) | Elimina. Nota = campo esistente `descrizione` (nessun nuovo campo DB). Nota presente → Tiffany #0ABAB5; assente → neutro. Dialog: lettura; Aggiungi/Modifica solo con permesso staff.edit (backend PUT /teams/{id} già protetto da _enforce_perm + team scope). Componente `components/TeamNote.jsx`.
- Team mobile: card (NOME, Team Leader, Staff N · Volontari a/b, badge mancanti, [Modifica] [Nota] [Elimina]); evento nascosto se filtro evento attivo. Scheda Team (TeamMembersDialog) a sezioni: Dati Team, Team Leader, Volontari (Necessari/Assegnati/Mancanti), Nota, Staff (X), Volontari del Team (X/Y); su mobile full-screen dal basso, membri a card con Modifica/Rimuovi testuali.
- REGOLA DESIGN SYSTEM (permanente): ogni funzione va verificata desktop + smartphone (375/390/430/tablet/desktop). Componenti condivisi: `ui/dialog.jsx` → bottom sheet automatico <640px (MOBILE_SHEET); `ui/button.jsx` → min 40px touch su pointer coarse; `index.css` → niente funzioni solo-hover (hover:none), input 16px (no zoom iOS), no scroll orizzontale; `crm.jsx` EntityManager → card automatiche <768px (props `mobileCard`, `extraActions`; helper `TextAction`, `DeleteConfirm`). Card mobile anche in Persons (Staff/Volontari/Anagrafiche), Aziende, Lead, OrgUsers, Ospitalità (per persona).

## Fix visibilità "Utenti e accessi" — 2026-10 ✅
- Il gate era solo `org_role === "admin_org"` → nascondeva la sezione al Super Admin (il cui payload non ha org_role/active_org_id; l'org attiva è in `localStorage.acting_org_id`).
- Nuova regola in `Profile.jsx`: `canManageUsers = org_role === "admin_org" || role === "superadmin"`. Per il Super Admin `manageOrgId = localStorage.acting_org_id` (org attiva); fallback messaggio "Seleziona un'organizzazione per gestire utenti e accessi." se nessuna org attiva. Utente normale: non visibile.
- Verificato in preview i 3 casi (Super Admin+org → visibile, Super Admin → org attiva, Utente → nascosto). Richiede redeploy per la produzione.

## Multiutenza Admin Organizzazione — "Utenti e accessi" in Profilo & Account — 2026-10 ✅ VERIFICATO (preview)
- Riuso TOTALE del backend esistente (nessuna nuova tabella/sistema/endpoint): `/platform/organizations/{org_id}/members` (GET/POST/PATCH) e `/invites` (GET/POST, resend, revoke) — già gated da `_require_manage` (Admin Org gestisce solo la propria org; cross-tenant 403).
- Estensione MINIMA e retrocompatibile dell'invito: `InviteCreateIn`/`_create_invite`/`_invite_view`/`get_invite` ora includono nome/cognome/telefono; `_member_view` include telefono. `create_org_invite` richiede nome+cognome+telefono (telefono validato con `_normalize_phone`, stesso sistema della registrazione). Vecchi inviti senza questi campi continuano a funzionare.
- Registrazione via invito: nome (nome+cognome) e telefono precompilati; email dell'invito NON sostituibile. Frontend `Invite.jsx` precompila Nome e Cellulare dai dati invito.
- Nuovo componente `frontend/src/components/OrgUsers.jsx` montato in `Profile.jsx` come scheda "Utenti e accessi", visibile SOLO se `user.org_role === "admin_org"`. Tabella unica membri+inviti: Nome | Email | Cellulare | Ruolo | Stato (Invito inviato/Attivo/Invito scaduto) | Ultimo accesso | Azioni. "+ Invita utente" (Nome, Cognome, Email, Cellulare con PhoneInput intl, Ruolo). Azioni: Reinvia · Cambia ruolo · Disattiva/Riattiva accesso. Scadenza invito 7gg. Nessun consumo crediti; nessuna modifica a Stripe/wallet/ledger/FIC.
- Test (curl+UI): crea invito (nome/cognome/telefono) · 400 senza telefono · prefill GET /invites/{token} · registrazione→membro Attivo (nome "Marco Rossi", telefono) · cambio ruolo 200 · disattiva/riattiva · reinvio 200 · guardia ultimo admin 400 · cross-tenant 403 · bypass utente normale (lista/crea) 403 · UI desktop/mobile. NOTA: in preview `email_sent=false` (Resend non configurato): il token funziona, l'invio email reale dipende dalla config Resend gestita in produzione.

## To Do List: assegnazione rapida responsabile — 2026-10-09 ✅ VERIFICATO (iteration_105 + build)
- Activity/Followup: nuovo campo `responsabile_id` (persona). home_widgets: GET /api/my/todo/assignees (persone org ordinate cognome/nome), POST /api/my/todo/assign (solo responsabile_id, permesso edit sezione); filtro non-Admin "assegnate a me o senza responsabile" ora su tutti i tipi.
- Frontend: AssignSelect (popover con ricerca, "Assegna ▾" Tiffany / nome ▾, rimozione) in TodoPanel; colonna/campo Responsabile in Attività e campo in Follow-up.

## Home pubblica: rimossa voce "Contatti" dal menu — 2026-10-09 ✅ VERIFICATO (screenshot desktop + mobile)
- LandingPage.jsx NAV: tolta voce "Contatti" (ancora #demo). Sezione/ancora, footer e area riservata invariati.

## Gestione completa abbonamenti da Super Admin — 2026-10-09 ✅ VERIFICATO (iteration_104 + build)
- subscriptions.py: override amministrativo `saas.admin` {plan, status auto|trial|active|expired|suspended, billing_cycle, access_start/end, renewal_date, comp, max_events/max_users, notes}; org_state applica stato/limiti (sospeso/scaduto = sola consultazione); PUT /api/platform/saas/orgs/{id}/admin (solo Super Admin, valida, scrive saas_admin_history per campo con motivazione), GET .../history. Stripe e fatture mai toccati.
- Frontend: SaasAdmin OrgsTab con ricerca/filtri, colonne utenti/eventi, "Modifica" → SubscriptionEditDialog (tab Formula/Date e rinnovi/Stato/Personalizzazioni/Storico, riepilogo prima del salvataggio, info prossimo addebito Stripe). Stato "Sospeso" gestito in header/TrialButton/MySubscription.

## Prenotazioni demo + formattazione automatica anagrafiche — 2026-10-09 ✅ VERIFICATO (iteration_103 + fix PUT + build)
- "Demo" → "Prenotazioni demo" (sidebar + titolo PlatformDemo).
- backend/text_normalize.py: person_name (tutto maiuscolo → Capitalizzato, D'Amico, De Luca, McDonald), business_name (sigle/marchi conservati, connettori minuscoli), FIELD_RULES per persons/companies/structures/teams/organizations/users/leads/demo_requests/billing; hook in _create/_update e PUT CRUD generici, registrazione organizzatore, Google, invito, staff/Partecipa, profilo Super Admin, fatturazione, demo request, disponibilità pubblica.
- Super Admin: GET/POST /api/platform/normalize/preview|apply + card "Formattazione anagrafiche esistenti" (righe deselezionate di default).
- Frontend lib/textCase.js (stessa logica) on blur: EntityDialog caseRules (Persone/Staff), CompanyDialog, Registrazione, Partecipa, Invito. Team/Strutture: normalizzati dal backend al salvataggio.

## Dashboard Piattaforma a pulsanti — 2026-10-09 ✅ VERIFICATO (iteration_102 + build)
- Platform.jsx: SectionSwitch "Organizzazioni | Utenti | Abbonamenti" (?sezione= + sessionStorage). Utenti = PlatformUsers embedded + tabella account; Abbonamenti = SaasAdmin embedded. /piattaforma/utenti e /piattaforma/abbonamenti → redirect; voci sidebar rimosse.

## Form Staff e Volontari semplificato — 2026-10-09 ✅ VERIFICATO (iteration_101)
- Persons.jsx: in mode "staff" nascosti "Email secondaria" e "Azienda principale" (dati esistenti preservati: PUT parziale). Anagrafiche invariata; Partecipa non aveva i campi.

## Dashboard: To Do List + Note e appunti — 2026-10-09 ✅ VERIFICATO (iteration_100 + test permessi manuale + build)
- backend/home_widgets.py: GET /api/my/todo (pipeline_tasks + activities + followups non completati, permessi sezione/eventi/piano; non Admin: pipeline assegnate alla propria persona o senza responsabile), POST /api/my/todo/complete; note personali /api/my/notes CRUD (collection user_notes per user_id, indipendenti dall'organizzazione).
- Filtri rapidi To Do (2026-10-09): chip tipo (Tutti/Pipeline/Attività/Follow-up, solo tipi presenti) + select evento (incl. "Senza evento"), lato client; contatore aggiornato.
- Frontend: Dashboard.jsx solo titolo + OrgMessagesBanner + TodoPanel/NotesPanel 50/50 (stack su mobile). Riepiloghi KPI rimossi (scelta utente). Endpoint /api/dashboard invariato.

## Limiti piani BRONZE/SILVER — 2026-10-09 ✅ VERIFICATO (iteration_99 + test check_limit + build)
- subscriptions.py: DEFAULT_LIMITS (bronze 1 evento/10 utenti, silver ∞/30, gold ∞/∞), `plan_limits`, `check_limit` (403 code plan_limit; prova = illimitato; utenti = membership attive + inviti pendenti), limiti in plans-public e saas/me, modificabili in Super Admin.
- server.py: controllo su creazione evento, creazione invito, accettazione invito, aggiunta membro esistente, riattivazione membro. Nessuna rimozione utenti in downgrade. Staff/volontari non conteggiati.
- Frontend: PlansSection (card + tabella), SaasAdmin (Max eventi/Max utenti), PlanLimitDialog globale con "Cambia piano".

## Home pubblica: spazio sotto header e ancore — 2026-10-09 ✅ VERIFICATO (screenshot desktop/tablet/mobile + build)
- LandingPage.jsx: scrollTo calcola altezza reale header sticky → 48px visibili prima dei contenuti (menu desktop, menu mobile chiuso prima dello scroll, hash /#sezione anche da altre pagine e hashchange; correzione dopo caricamento immagini).
- index.css: su mobile `overflow-x: clip` per pagine pubbliche (prima `hidden` rompeva l'header sticky). App interna invariata.

## Sistema a crediti eliminato — 2026-10-08 ✅ VERIFICATO (iteration_98)
- Backend kill-switch: `_charge_begin`→None, `_apply_credit_movement` ignora addebiti, `_assert_org_operational`/`_is_credit_model_org` disattivati, `/credits/estimate` will_charge=false, `/credits/checkout` 410, `_gcal_unlocked` sempre True, Pipeline status senza costi. Marketplace: solo addebito Stripe.
- Migrazione startup idempotente `migrate_legacy_orgs_to_trial`: org cliente senza saas → prova GOLD 14 gg (`saas.migrated_from_credits`). In preview 32 org migrate. NB: in produzione avverrà al primo avvio dopo il deploy. Nessuna email di benvenuto inviata.
- Frontend: rimossi tab "Crediti e fatturazione", banner crediti esauriti, menu/route Super Admin "Servizi e crediti", blocco "Pagamenti e Crediti", tab "Migrazione crediti", dialoghi crediti Pipeline, opzione addebito crediti Marketplace; Fatture visibili nel tab "Il mio abbonamento"; Termini §7 → "Abbonamenti e funzionalità a pagamento". Storico DB (ledger, acquisti, fatture) conservato.

## Pulizia riferimenti attivazione/mantenimento evento — 2026-10-08 ✅ VERIFICATO (curl)
- server.py: servizi event_activation/event_maintenance/event_active_period dismessi (active/visible False) e esclusi da /credits/services, /credits/service-costs e catalogo Super Admin; rimossa etichetta audit "mantenimento". releases.json: tolta frase sul mantenimento mensile. Etichette storiche nel registro movimenti crediti mantenute.

## Eventi senza attivazione + header compatto — 2026-10-08 ✅ VERIFICATO (iteration_97)
- Events.jsx: rimossa colonna "CRMEvent", azione Crediti, EventCreditDialog e controllo "Crediti insufficienti" alla creazione. Colonna Fase invariata.
- server.py: creazione evento senza credit_state/controllo saldo; consentito stato "attivo" (In corso) in modifica; `_assert_event_operational` e `run_event_renewals` disattivati (no-op, nessun addebito). Dati eventi esistenti invariati. ActivationGate rimosso dal Layout.
- Header: rimossi lente/ricerca globale e Tutorial (contenuto Onboarding invariato); icona account piccola circolare; gap ridotti, icone 36px.

## Assistente IA senza crediti per abbonamenti — 2026-10-08 ✅ VERIFICATO (curl)
- server.py /support/chat: se org.saas enabled → nessun ai_charge; se abbonamento non attivo (prova scaduta/annullata) → 402 "scegli un piano". Org legacy invariate (crediti).
- SupportChat.jsx: per org con abbonamento niente "Crediti insufficienti"/"Ricarica crediti"; eventuale 402 mostra "Scopri i piani" → /profilo?tab=abbonamento.

## Header: pulsante prova + "?" Assistente IA; Dashboard senza Cerca — 2026-10-08 ✅ VERIFICATO (screenshot desktop/mobile)
- TrialButton riportato nell'header (Layout.jsx) subito dopo menu/OrgSwitcher, a sinistra; rimosso da Dashboard. Campo Cerca rimosso dalla Dashboard (il pulsante Cerca dell'header resta nascosto su /app come prima).
- FAB Assistente rimosso nel Layout principale (SupportChat fab={false}); nuovo pulsante header `header-assistant-button` (icona ?) accanto alla campanella → evento `support-chat:open`. VolunteerLayout invariato (mantiene FAB). Logica assistente invariata.

## Pulsante prova in Dashboard + titolo Marketplace — 2026-10-08 (superato dalla voce sopra per la posizione)
- TrialButton rimosso dall'header (Layout.jsx) e spostato in Dashboard.jsx accanto al titolo (gap 16px, flex-wrap su mobile). Stile stato normale: bianco, bordo 1.5px #0ABAB5, testo/icona Tiffany. Stati ultimi 3 giorni: stesso stile bianco/Tiffany (ambra rimosso); rosso solo a prova terminata. Logica prova invariata.
- Marketplace.jsx: titolo "Marketplace" (senza "CRMEvent").


## Popup "Prenota una demo" + Super Admin "Richieste demo" — 2026-10-08 ✅ VERIFICATO (iteration_96)
- Componente unico `WelcomeDemo.jsx`: auto-apertura al primo accesso (users.welcome_demo=pending → dismissed/requested), pulsante header `header-demo-button` apre la stessa maschera (fix: endpoint ora con dipendenza solo-membership `require_org_member`, nessun redirect a /app alla chiusura).
- Form: Nome e cognome, Email (bloccata), Organizzazione, Telefono, Data/ora preferite (calendario slot Super Admin → Demo, SOLO preferenza, niente Google Meet), Note. Pulsanti "Richiedi una demo" / "Non ora".
- Backend `demo_slots.py`: POST /api/demo/requests → db.demo_requests (status nuova), upsert Lead (demo_status da_confermare) + sync Brevo, email utente ("ricevuta") + notifica ADMIN_EMAIL. Rimosso /demo/welcome/book.
- Super Admin `/piattaforma/richieste-demo` (PlatformDemoRequests.jsx): GET/PATCH /api/platform/demo/requests, stati Nuova/Da confermare/Confermata/Completata/Annullata, filtro.
- Backlog: note interne Super Admin sulla richiesta; sincronizzare stato richiesta ↔ stato demo del Lead.


## Super Admin → Servizi e crediti → Organizzazioni — ricerca + gestione crediti — 2026-10 ✅ VERIFICATO
- Sostituita la ricerca per ID con un unico campo "Cerca organizzazione, referente o email...": ricerca live (≥2 caratteri) per nome org / nome-cognome admin / email / telefono / ID (criterio tecnico). Click sul risultato → recupera internamente org_id e apre la scheda crediti.
- Scheda org selezionata: Organizzazione, Admin, Email, Crediti disponibili / Acquistati-accreditati / Utilizzati. Sotto: Storico movimenti con filtri (data da/a, tipo accredito/addebito, servizio).
- Nuova tabella "Tutte le organizzazioni" (Organizzazione | Admin | Email | Crediti | Utilizzati | Gestisci), filtrabile dallo stesso campo, senza bisogno di conoscere ID.
- Dialog "Gestisci crediti": + Aggiungi / − Rimuovi, quantità, motivazione obbligatoria (preset Bonus commerciale/Assistenza cliente/Correzione saldo/Promozione + testo libero), anteprima Saldo attuale → Variazione → Nuovo saldo, "Conferma accredito/rimozione".
- Backend: nuovo endpoint SOLA LETTURA GET /api/platform/orgs-overview (superadmin) con admin + crediti. Rettifica via endpoint ESISTENTE POST /api/platform/orgs/{org_id}/credits/adjust (ledger reason_code=manual_adjustment, note=motivazione, user_id=admin, created_at, balance_after; guardia sotto-zero via _apply_credit_movement → HTTP 402). Nessuna modifica a wallet/ledger/logica crediti, né a Stripe/FIC.
- Solo Super Admin (route SuperAdminOnly + require_superadmin). Verificato: ricerca, dropdown, scheda, dialog con anteprima, creazione movimento ledger (+10 Bonus commerciale / −10 Correzione saldo), guardia sotto-zero (402), mobile.

## Consumo crediti AI centralizzato — 2026-06 ✅ Assistente CRMEvent COMPLETATO e VERIFICATO
- RCA: l'endpoint `POST /api/support/chat` (widget Assistente CRMEvent) non aveva ALCUNA logica crediti → risposte AI gratuite. Inoltre l'infrastruttura reserve/settle (`_charge_begin`/`_credits_reserve`/`_credits_settle`/`_credits_release`) era definita ma NON agganciata a nessun endpoint.
- Fix: helper CENTRALIZZATO `ai_charge(org_id, service_key, ...)` + classe `_AiChargeCtl` (server.py ~8960): legge costo dal catalogo (mai hardcoded) → verifica saldo e PRENOTA prima della chiamata AI (402 se insufficiente, AI non eseguita) → `ctl.settle()` solo su risultato utile, altrimenti release → idempotenza via `idempotency_key`.
- Assistente collegato a servizio `ai_assistant` (1 credito). Addebita SOLO se `answered=true` e NON feature-request (regola 2B). Idempotency key = `ai_assistant:{request_id}` (request_id UUID generato dal widget). Ledger note "Assistente CRMEvent" con org_id/user_id/event_id/timestamp. Org risolta con `_resolve_org_for_support` (il wallet addebitato è quello dell'org reale, non DEFAULT_ORG).
- Frontend `SupportChat.jsx`: invia `request_id`; su 402 mostra "Crediti insufficienti…" + CTA "Ricarica crediti" (RechargeDialog).
- Test: iteration_40 backend 8/8 (addebito utile, no-addebito non-utile=released, idempotenza stesso request_id, 2 addebiti request_id diversi, 402 saldo insufficiente senza chiamata AI, isolamento multi-tenant, saldo aggiornato subito). File: backend/tests/test_iter40_ai_assistant_credits.py.
- SOSPESO (decisione utente): modulo Social (`/social/generate`, `/social/posts/{id}/regenerate`, `/social/plan/generate`) NON consuma ancora crediti — l'utente deciderà nome/costo di un servizio dedicato (per il piano: 2 crediti flat per generazione, non per post).
- SEGNALATO (nessun endpoint AI collegato, nulla da agganciare): `ai_briefing`/`ai_analysis`/`ai_checklist` (_build_briefing è sola aggregazione) e `image_generation` (`social_creative.generate_background` definita ma mai chiamata).
- NESSUN addebito retroattivo su richieste già effettuate (incl. account prod manara.michele+60@gmail.com).

## Modello crediti — regole DEFINITIVE (agg. 2026-06)
- Attivazione evento: 20 crediti UNA TANTUM, copre fino alla data evento. Nessun rinnovo 30gg, nessuno stato 'sospeso'.
- Primo evento di ogni org: attivazione GRATIS (flag org welcome_event_activation_used, una volta per org). 100 crediti benvenuto restano interi.
- Stati evento: In preparazione | Attivo (fino alla data) | Concluso (data trascorsa).
- Saldo minimo: org su modello crediti deve avere saldo>0 per scritture (saldo 0 = sola consultazione; ripristino automatico dopo ricarica, nessuna riattivazione). Creare evento richiede saldo>=1, nessun consumo. Guardie backend: _assert_org_operational, _assert_can_create_event, _assert_event_operational.
- Legacy org/eventi (senza signup_bonus_granted): esentati, non bloccati.
- Servizio catalogo: key event_active_period, nome 'Attivazione evento', 20 crediti (configurabile da superadmin).
- run_event_renewals: solo manuale (superadmin), conclude eventi a data trascorsa. NESSUN cron. Stripe TEST.
- Account test preview Demo: demo.crmevent@gmail.com / DemoCrm#2026pv (org 4cdfbd7aed3d43b882032892885feef3).

## Changelog 2026-06 (fork corrente)
- **2026-10-08 · Utenti e Permessi in Profilo & Account (validato iteration_71, backend 9/9 + frontend) — NON ancora su GitHub/Aruba**. Rimossa voce menu "Permessi" (/permessi → /profilo). OrgUsers (Profilo e Super Admin → Servizi e crediti, stesse API /api/org/permissions con X-Org-Id): colonne Utente|Email|Ruolo|Accesso Team|Permessi|Stato|Azioni, pulsanti Modifica|Permessi|Disattiva, PermissionsDialog + storico audit. Invito: permessi e persona collegata salvati su org_invites e applicati alla membership all'accettazione. `memberships.persona_id` = collegamento account ↔ anagrafica Staff (Team Leader riconosciuto anche così, oltre all'email). `teams.manage_staff` / `teams.manage_volunteers` (default true) verificati in update staff (cambio team_id). Pages/Permissions.jsx ora è libreria di componenti.

- **2026-10-08 · Nuova favicon (validato iteration_70)** — sorgente `public/favicon_calendario_nero.png` (allegato utente, 725x725); generati favicon-16/32/48/192/512.png, apple-touch-icon.png (180), favicon.ico (16/32/48); index.html e manifest con ?v=6. Logo principale e icon-crmevent.png (logo sidebar compatta) invariati.

- **2026-10-08 · Team: matita apre scheda completa + ordinamento alfabetico default (validato iteration_69, backend 11/11 + regressione 16/16, frontend OK) — NON ancora su GitHub/Aruba**. Nome Team testo normale; in EntityManager se `renderDetail` la matita apre la scheda (anche in sola lettura), "Modifica dati Team" solo con staff:edit; barra "Necessari | Assegnati | Mancanti | Staff"; aggiungi/rimuovi solo con permesso (rimuovi = team_id vuoto, nessuna cancellazione). Utenti limitati ai propri Team: vedono/assegnano (GET/PUT) presenze senza Team, non le eliminano; 404 su Team altrui. Regola ordinamento: EntityManager default = prima colonna A-Z (localeCompare it), `defaultSort` per eccezioni (Turni data+ora, Attività data, Follow-up scadenza, Eventi data inizio); Staff/Anagrafiche cognome+nome, Aziende nome. Sponsor (pipeline per fase) invariato.

- **2026-10-07 · FIC ei_data.payment_method (iteration_68)** — `FIC_EI_PAYMENT_METHOD` (env, default "MP08" = FatturaPA ModalitaPagamento "carta di pagamento") inviato come `data.ei_data.payment_method` in `_fic_issue_document` e `_fic_build_payload`. Nessun altro campo cambiato. Da pubblicare su Aruba prima di "Riprova emissione".

- **2026-10-07 · FIC senza rivalsa/cassa/ritenuta (validato iteration_67, 6/6, FIC mockato) — NON ancora su GitHub/Aruba**. `FIC_NO_WITHHOLDING_DOC` (rivalsa, cassa, cassa2, withholding_tax, withholding_tax_taxable, other_withholding_tax = 0; use_gross_prices=false) e `FIC_NO_WITHHOLDING_ITEM` (apply_withholding_taxes=false), campi verificati su FIC API v2 (IssuedDocument / IssuedDocumentItemsListItem), applicati sia in `_fic_issue_document` (emissione reale) sia in `_fic_build_payload` (Simula fattura TEST). Ricarica 550 crediti: 250 + IVA 55 = 305 = pagamento Stripe. Fattura reale €305 in produzione ancora da riemettere (non usato "Riprova emissione").

- **2026-10-07 · Pagina Team + accesso Team per collaboratori (validato iteration_66, backend 16/16 + frontend) — NON ancora su GitHub/Aruba**. Tabella Team: Team (nome cliccabile) | Evento | Team Leader | Staff | Volontari; Area/Luogo/Componenti rimossi dalla tabella (dati invariati). Scheda unica (TeamMembersDialog) con dettagli, fabbisogno, Staff e Volontari separati, pulsante Modifica (EntityManager `renderDetail`). `teamCounts()`: Staff unici + Team Leader contato una volta. Permessi membership `teams: {scope: all|leader|selected, ids}` (default collaboratore=leader, user=all); Team Leader = persona con email dell'utente come responsabile_id. Backend: `_allowed_team_ids`, filtri teams/staff/shifts/dashboard, 404 su Team/presenze/turni non autorizzati, 403 creazione Team per utenti limitati. UX generale (pulsanti con testo, menu) SOSPESA su richiesta utente. Seed: `backend/tests/seed_team_leader_test.py`.

- **2026-10-07 · Fabbisogno volontari per Team (validato iteration_65, backend 7/7 + frontend) — NON ancora su GitHub/Aruba**. `teams.volontari_richiesti` (int ≥0, facoltativo). Assegnati = presenze `staff` con team_id del team, categoria "volontario", stato non in {rinunciato, non_disponibile} (calcolo identico: backend `_team_coverage`, frontend `assignedVol` in Persons.jsx). Lista Team: colonna "Volontari" (rosso "N mancanti", verde "Completo", "+N in esubero"). Dashboard: KPI volontari richiesti/assegnati/mancanti (+esubero) da `/api/dashboard` staff.*. Seed test: `backend/tests/seed_team_coverage_test.py`.

- **2026-10-07 · Ruoli e permessi per organizzazione (validato iteration_64: backend 22/22, frontend OK) — NON ancora su GitHub/Aruba**. Ruoli membership: admin_org | user | collaboratore. `memberships.permissions` = {sections:{sez:[view,create,edit,delete]}, events:"all"|[ids]}; vuoto = predefiniti del ruolo (user: tutto; collaboratore: solo view, no Sponsor/Pipeline). `backend/permissions.py` (sezioni, predefiniti, mappa path→sezione/azione, fail-closed: path non mappato = solo Admin). `server.py`: `_enforce_perm` dentro `require_admin` (sezione/azione + evento su path/query/oggetto), filtri evento in crud list/create/update, bulk ospitalità, staff quick-add, dashboard (deal nascosti senza Sponsor), search, notifications, pipeline/attention; API `/api/org/permissions` (GET), `/api/org/permissions/{user_id}` (PUT), `/api/org/permissions/audit`; audit `permissions_changed` con before/after. Frontend: `lib/perms.js`, pagina `/permessi` (Permissions.jsx), menu e route filtrati (Perm guard + NoAccess), pulsanti Aggiungi/Modifica/Elimina nascosti in EntityManager (section), Aziende, Staff/Anagrafiche, Sponsor; ruolo Collaboratore in inviti/cambio ruolo. Super Admin invariato (nessuna voce Permessi nel suo menu, bypass come admin).

- **2026-10-07 · Valore credito dinamico**: costante backend `CREDIT_UNIT_EUR = 0.50` (server.py, accanto a SIGNUP_BONUS_CREDITS) restituita da /api/credits/packages, /api/credits/packages-public e /api/platform/credit-packages; Pricing.jsx e PlatformCredits.jsx (tab Ricariche) mostrano "1 credito = € X" dal backend, nessun valore hardcoded. Rimossa frase "I pagamenti non sono ancora attivi". Nota: export-aruba/ e frontend/public/*.tar.gz sono copie obsolete (ancora 0.20).

- **2026-10-07 · Valore credito 0,20 € → 0,50 €**: `credit_unit_eur` = 0.50 in /api/credits/packages e /api/credits/packages-public; testi "1 credito = € 0,50" in Pricing.jsx e PlatformCredits.jsx; CREDIT_PACKAGES_SEED ricalcolato (20€=40, 50€=100, 100€=200+20, 200€=400+60, 500€=1000+200, 1000€=2000+500; usato solo con DB vuoto). SIGNUP_BONUS_CREDITS invariato (100 = 50 €). Pacchetti esistenti nel DB, saldi e storico NON modificati (da aggiornare manualmente dal Super Admin).

- **2026-10-07 · Briefing: Pasti per servizio + Ospitalità per Struttura→Camera (validato iteration_62, 13/13 backend + 14/14 frontend)** (server.py `_briefing_meals`, `_briefing_lodgings`, `_build_briefing` → sections.meals_by_day / lodging_structures, rimosso sections.hospitality; Briefing.jsx MealsList/LodgingList + fallback LegacyHosp per versioni vecchie; Hospitality.jsx campo "Numero camera"). Nuovo campo `lodgings.numero_camera`: stessa struttura + stesso numero = stessa camera, date check-in/out per singola persona; `_compute_rooms` aggiornato. Pasti: data → Colazione/Pranzo/Cena → luogo/orario, solo "Persone: N" + esigenze aggregate, nessun nominativo. Ospitalità: strutture A-Z, camere numeriche, ospiti per cognome, "Camera da assegnare" in fondo. PDF = stessa pagina (print). 2026-10-07: verifica pre-deploy iteration_63 (18/18 backend, persistenza numero_camera, isolamento org/evento OK); ripristinati titolo dialog "Nuova persona" e placeholder "Cerca persone..." in Staff/Volontari; nessuna migrazione dei briefing già pubblicati. Scenario di test: `backend/tests/seed_briefing_hosp_test.py` (`--clean` per rimuoverlo). NON ancora su GitHub/Aruba.

- **2026-10-06 · Tutorial = GUIDA INFORMATIVA read-only (validata E2E 37/37, iteration_61)** (Onboarding.jsx, Layout.jsx, server.py /api/onboarding/status, Persons.jsx). Indice "? Tutorial" con 15 sezioni (Dashboard, Eventi, Checklist Evento, Staff / Volontari, Team, Turni, Aziende, Anagrafiche, Attività, Follow-up, Sponsor & Partner, Ospitalità & Pasti, Briefing, Mappe / GPX, Pipeline Evento Pro). Highlight ad anello sugli elementi reali (pointer-events none), selettore "Evento di riferimento" (localStorage crm_tutorial_event), link alla scheda dell'evento selezionato, messaggio se l'organizzatore non ha eventi, avviso "puoi proseguire comunque" se l'elemento non è visibile. Backend status restituisce solo events + state{seen,later} (rimosso ogni conteggio/avanzamento). Super Admin escluso, staff/volunteer non lo vedono. Checklist Evento = elenco attività della Pipeline evento (non esiste un modulo checklist separato). Rimossa sezione "File / Documenti" (nessuna UI dedicata). Etichette Staff / Volontari (pulsante, dialog, sottotitolo). NON ancora su GitHub/Aruba.

- **Dropdown entità: "+ Aggiungi" generalizzato (componente condiviso)** (crm.jsx: `EntityManager` ora inoltra `entityCreators` a `EntityDialog` e passa `form` al creator; nuovo TeamQuickCreate.jsx; Persons.jsx Turni). Il meccanismo condiviso già usato per Azienda (SponsorsPartners) ora è disponibile per QUALSIASI select-entità gestita da EntityManager. Implementato **Turni → Team → "+ Aggiungi nuovo Team"**: chiude il dropdown, apre la maschera, mantiene i dati del form, crea il Team **associato all'evento corrente**, aggiorna l'elenco e auto-seleziona il nuovo Team senza reload. Verificato E2E (POST 200, auto-select, nessuna sovrapposizione).
  - AUDIT dropdown: (a) valori personalizzabili con "+ Aggiungi" via SettingSelect già attivi: Area (Team/Turni), Ruolo (Turni), Tipologia evento, Settore/Tipo azienda, Tipo sponsor, Tipologia struttura; (b) relazioni con azione specifica: Responsabile/Team Leader → +Staff, Azienda/Fornitore → +Azienda, **Team → +Team (nuovo)**; (c) valori di sistema (nessuna aggiunta): Stato, Priorità, categoria Staff/Volontario, fase pipeline, permessi, stato commerciale.
  - DA ESTENDERE (meccanismo pronto, manca solo il wiring del creator): Referente (persona_id in Attività/Follow-up/Sponsor) → +Referente; Struttura (Ospitalità) → +Struttura; eventuali altri select Evento.
- **Google Calendar: sblocco a crediti + sync Attività/Follow-up** (backend server.py: endpoint /api/calendar/feature, /unlock, /platform/orgs/{id}/calendar-feature, /activities|followups/{id}/calendar-sync|calendar-status|calendar-event; frontend CalendarSyncField.jsx + crm.jsx Field tipi "time"/"gcalcheck" + EntityManager.onSaved; Activities.jsx/Followups.jsx). Riusa integrazione gcal esistente (gcal_utils, _sync_object, calendar_event_links) e wallet crediti (_apply_credit_movement). Sblocco **20 crediti una-tantum per Organizzazione** (idempotency `gcal_unlock:{org}`, movimento "-20 · Attivazione Google Calendar", flag `organizations.features.google_calendar`); collegamento Google resta **personale** per utente. Form Attività/Follow-up: campo **Ora** facoltativo + checkbox "Aggiungi a Google Calendar" in basso; prompt sblocco/collega; "✓ Presente su Google Calendar" se già collegato. Super Admin: endpoint attivazione manuale senza addebito. **TESTATO E2E** lo sblocco crediti (feature→unlock −20→idempotente) e il rendering form. **La sync reale Google richiede credenziali** (vedi sotto). NON ancora deployato (deploy unico finale dopo test reale Google).
  - FIX config necessario (causa passato invalid_client): `gcal_utils` usa `BACKEND_PUBLIC_URL` che era assente → aggiunto in backend/.env (valore preview). `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` ancora vuoti: da inserire nei Secrets. Google Cloud Console: Authorized redirect URI = `{BACKEND_PUBLIC_URL}/api/oauth/calendar/callback`, abilitare Google Calendar API.
  - PENDING: conferma "Eliminare anche da Google Calendar?" sull'eliminazione record (endpoint DELETE backend pronto, UI non ancora agganciata al delete generico della tabella).
- **Dropdown configurabili uniformi (SettingSelect)** (SettingSelect.jsx riscritto, Persons.jsx): tutti i menu a tendina collegati a liste gestibili dall'utente (org-level, settings) ora hanno: ordinamento A→Z case-insensitive ("altro" in fondo), ricerca "Cerca..." fissa in alto per elenchi lunghi (>=8 voci), "+ Aggiungi nuova voce/Area/Tipologia..." **fisso in basso** (sticky), deduplica case-insensitive+trim, selezione automatica della nuova voce, persistenza org-level con isolamento multi-tenant, form mantenuto aperto. Scroll nativo Radix (wheel/tastiera/touch) funzionante anche in modale. Convertiti a SettingSelect i campi **Area** (Team e Turni, es. "+ Aggiungi nuova Area") e **Ruolo** (Turni). Invariati: valori di sistema (Stato/Priorità/categoria Staff-Volontario/permessi/ruoli account) restano chiusi; relazioni anagrafiche (Responsabile/Team Leader → +Staff, Azienda/Fornitore → +Azienda) mantengono le azioni specifiche. Già configurati e beneficiati: tipologie_evento, settori, tipi_azienda, livelli_sponsorship, tipologie_struttura. Verificato via screenshot (Area: ordine, ricerca, add, persistenza). Da deployare.
- **FIX scroll selettore Staff (rotellina/tastiera)** (nuovo lib/useWheelScroll.js, StaffAssignSelect.jsx, TeamMembersDialog.jsx): dentro una modale, react-remove-scroll bloccava gli eventi wheel sul Popover portalizzato → l'elenco Staff non scrollava con la rotellina. Aggiunto un listener `wheel` non-passive che scrolla manualmente il contenitore (gestisce deltaMode line/page). Aggiunta navigazione tastiera ↑↓ tra le voci con focus (ArrowDown dalla ricerca → prima voce, Enter seleziona). Struttura mantenuta: "Cerca staff..." fisso in alto, elenco scrollabile al centro, "+ Aggiungi nuovo Staff" fisso in basso. Ordine Cognome→Nome invariato. Applicato al componente condiviso → vale per Pipeline, Checklist, Team Leader, assegnazioni Staff e lista "Aggiungi componente" del Team. Verificato desktop (wheel 0→360, tastiera) via screenshot. Da deployare.
- **Staff/Volontari · tab separati** (Persons.jsx, backend persons-enriched): sostituito il tab unico "Staff & Volontari" con due tab distinti **Staff** e **Volontari** (più Da classificare | Team | Turni). Staff mostra solo chi ha ruolo Staff/Collaboratore nell'evento, Volontari solo chi ha ruolo Volontario; chi ha entrambi i ruoli compare in entrambi i tab con la stessa anagrafica (nessun duplicato). Rimosso il sotto-filtro interno Tutti|Staff|Volontario (ora inutile). Mantenuti colonna Team e ordinamenti cliccabili; aggiunto filtro **Evento** (+ ricerca) sulle tabelle persone (backend ora restituisce `eventi_ids`). Invariate le regole: Responsabile Pipeline/Checklist e Team Leader = solo Staff; componenti Team = Staff o Volontari. Verificato via screenshot (desktop). Da deployare.
- **Modali · dimensioni standard adattive** (nuovo /app/frontend/src/lib/modal.js: MODAL small/medium/large/table + MODAL_SCROLL + MODAL_TABLE_LAYOUT): le finestre non usano più una larghezza fissa unica. Varianti: small (conferme) max-w-md, medium (form) max-w-2xl, large (form complessi/schede) max-w-4xl, table (elenchi) w-[95vw] max-w-[1400px]; tutte w-[95vw] (quasi full-width su mobile) con altezza fino a 90vh e scroll interno. EntityDialog (crm.jsx) ora accetta prop `size` (default medium) → copre tutti i form generati (Staff/Volontari, Aziende, Anagrafiche, Ospitalità, Team/Turni). TeamMembersDialog passato a variante table con header/filtri fissi, thead sticky e scroll interno sulla tabella (risolto "Rimuovi dal Team" tagliato). Allargate anche PersonDetailDialog/CompanyDetailDialog (large), CompanyDialog/EventRolesDialog/structures (medium), Pipeline task (medium)/dup (large), Hospitality person-plan/bulk (large). AvailabilityDialog già responsive. Verificato desktop (1920) e mobile (390) via screenshot. Da deployare.
- **Team Leader · solo Staff dell'evento + quick-add** (Persons.jsx teamFields, crm.jsx Field 'staffselect', StaffAssignSelect): il campo Team Leader (dialog Aggiungi/Modifica Team) ora mostra ESCLUSIVAMENTE gli Staff dell'evento selezionato (esclusi Volontari, Da classificare, referenti non-staff, staff di altri eventi), ordinati Cognome→Nome, placeholder "Solo Staff dell'evento"; usa il componente condiviso StaffAssignSelect con "+ Aggiungi nuovo Staff" (dedup + associazione automatica all'evento, auto-selezione come leader). Hint "Seleziona prima l'Evento" se evento non scelto. Fix: type='button' sui bottoni dello StaffAssignSelect + guard onInteractOutside su EntityDialog (non si chiude interagendo con un Popover). Unico punto di scelta leader in tutto CRMEvent. Testato (iteration_49/50, 100%).
- **Checklist (Cosa richiede attenzione) · ordinamento + Assegna condiviso** (PipelineAttention.jsx, PipelineAttentionPage.jsx, StaffAssignSelect.jsx, backend /api/pipeline/attention): la pagina completa /pipeline/attenzione ordina SEMPRE per scadenza crescente (vuote in fondo); il widget Dashboard mantiene l'ordine backend per severità (voluto). Il pulsante "Assegna" usa lo stesso componente della Pipeline (StaffAssignSelect): solo Staff dell'evento, "Cerca staff...", "+ Aggiungi nuovo Staff" (dedup, auto-assegnazione, refresh), coerenza bidirezionale Checklist↔Pipeline (stesso responsabile_id). Backend attention ora restituisce responsabile_id. Testato E2E (iteration_46).
- **Componente condiviso StaffAssignSelect** (nuovo /app/frontend/src/components/StaffAssignSelect.jsx): Popover unico per selezione Responsabile + quick-add Staff, usato da Pipeline (campo Responsabile, sostituisce il vecchio Select) e Checklist. Ordina per Cognome→Nome; "—" prima voce, "+ Aggiungi nuovo Staff" ultima; ricerca mantiene l'ordine; dopo quick-add inserisce il nuovo Staff in posizione alfabetica. FIX sovrapposizione: la maschera quick-add sostituisce il contenuto nello stesso popover (nessun dropdown sovrapposto); PopoverContent z-[200] per stare sopra ai Dialog. Testato (iteration_46, 48).
- **Scheda persona · semplificazione + modifica inline** (PersonDetailDialog.jsx): rimossi tab Aziende e Attività (restano Anagrafica|Eventi|Ruoli|Team|Turni|Accesso). "Modifica" ora apre un editor INLINE nella stessa scheda (aggiornamento in-place senza chiudere): Nome, Cognome, Email, Cellulare (PhoneInput internazionale, E.164), Data di nascita (Età auto, sola lettura), Codice fiscale, Note; dedup client-side su Email/Cellulare via /api/persons-match con avviso e blocco salvataggio. Codice fiscale resta solo lato CRM (persons CRUD non sincronizza Brevo). Testato (iteration_47 TASK A 100%).
- **Team · finestra Componenti** (nuovo /app/frontend/src/components/TeamMembersDialog.jsx + colonna in Persons.jsx teamCols): colonna "Componenti" con pulsante "Vedi componenti (N)"; finestra con membri (Cognome Nome|Tipo|Cellulare|Ruolo|Turno), filtri Tutti/Staff/Volontari + ricerca, badge Team Leader, nome cliccabile→scheda persona, "+ Aggiungi componente" (solo Staff/Volontari dell'evento senza team), "Rimuovi dal Team" (solo associazione, via staff.team_id), riepilogo "Totale componenti Team: N" / "Visualizzati: X · Totale Team: N", conteggi live. Legge le stesse relazioni staff.team_id (sync bidirezionale). Testato (iteration_47/48).
- **Pipeline · ordinamento predefinito Scadenza** (EventPipeline.jsx): sort di default ad ogni apertura/reload = Scadenza crescente (vuote in fondo), freccia ↑ già visibile; l'utente può cambiare cliccando le intestazioni; compatibile coi filtri. Testato (iteration_48).

### Changelog precedente 2026-06
- **Ordinamento colonne generico** (/app/frontend/src/lib/sortable.jsx: useSort/SortIcon/sortRows): applicato a EntityManager (crm.jsx, tutte le tabelle entità), PeopleTable (/staff-volontari, tutte le colonne dato), Companies.jsx (/aziende), Pipeline (già presente). 1° click asc / 2° desc con ↑/↓; Azioni non ordinabile; vuoti/— sempre in fondo (entrambe direzioni); Nome per Cognome+Nome; numerici/date/testo auto + priorityOrder; lavora sui risultati filtrati. Testato (iteration_45).
- **Pipeline · aggiunta rapida Staff** (EventPipeline.jsx + POST /api/staff/quick-add): nel campo Responsabile '+ Aggiungi nuovo Staff' e 'Nessuno Staff trovato'; mini-maschera (Nome*/Cognome*/Cellulare/Email) che crea la persona, la classifica Staff dell'evento corrente, dedupe per email/cellulare (propone 'Usa esistente', nessun duplicato), aggiorna il menu e auto-seleziona il responsabile senza perdere i dati dell'attività. Non crea volontario/referente. Testato backend 6/6 + frontend E2E (iteration_45).
- **Staff/Volontari · colonna Team** (Persons.jsx + persons-enriched): tabella staff ora Nome e Cognome | Cellulare | Ruolo evento | Team | Evento | Azioni (rimosse Qualifica e Aziende, solo per i tab staff). Team mostra i team assegnati (badge multipli, — se nessuno); Evento mostra gli eventi. Intestazione Team cliccabile per ordinamento alfabetico (↑/↓, vuoti in fondo). Backend persons-enriched aggiunge teams_nomi/eventi_nomi (da link staff, nessuna duplicazione). Aggiornamento immediato via reload dopo Assegna ruolo. Filtri Tutti/Staff/Volontario invariati. Tab referenti (Anagrafiche) invariato. Verificato backend+frontend in preview.
- **Pipeline · ordinamento colonne cliccabile** (EventPipeline.jsx, frontend): intestazioni Attività/Categoria/Responsabile/Scadenza/Stato/Priorità cliccabili (asc/desc con freccia ↑/↓). Responsabile per Cognome+Nome; Scadenza con vuote sempre in fondo (entrambe direzioni); Priorità ordine logico Critica→Importante→Normale (PRIO_RANK). Ordinamento client-only (refresh ripristina ordine DB) e composable coi filtri. Testato 21/21 (iteration_44). Deploy avviato.
- **Disponibilità ricevute · modale responsive** (AvailabilityDialog.jsx, frontend): DialogContent w-95vw/max-w-1200px/max-h-90vh flex-col, singolo scroll interno alla tabella con thead sticky, KPI/filtri shrink-0; proporzionata con pochi record, fino a 90vh con molti; mobile invariato. Testato (iteration_44). Deploy avviato.
- **Pipeline · Responsabile solo Staff dell'evento** (EventPipeline.jsx, solo frontend): il campo Responsabile delle attività elenca solo le persone con link /staff categoria staff|collaboratore per l'evento della pipeline (eventStaffIds/staffPersons via useMemo), ordinate per Cognome+Nome, con box ricerca (task-responsabile-search). Assegnazioni esistenti preservate: responsabile non più staff mostrato con "· non più nello Staff" (resp-opt-stale) e non proposto per nuove assegnazioni. Vale su Nuova e Modifica attività. Testato 5/5 (iteration_43). Deploy in produzione avviato.
- **Riorganizzazione Anagrafiche / Staff-Volontari** (solo navigazione+filtri, nessuna migrazione dati): sidebar riordinata (Dashboard, Eventi, Staff/Volontari, Aziende, Anagrafiche, …). Nuova rotta `/staff-volontari` e `/persone` usano lo stesso componente `Persons` con prop `mode` ('staff' | 'anagrafiche'). Staff/Volontari: tab Staff & Volontari (solo is_staff||is_volontario, sub-filtro) · Da classificare (!referente&&!staff&&!volontario) · Team · Turni. Anagrafiche: solo referenti aziende (is_referente), sottotitolo "Referenti e contatti delle aziende". Anagrafica unica (persona con più relazioni compare in entrambe, nessuna duplicazione). Team Leader continua a pescare solo staff/volontari. Testato frontend 14/14 (iteration_42).
- **Super Admin · Modifica anagrafica utenti org**: nuovo `PATCH /api/platform/users/{user_id}/profile` (superadmin) per Nome/Cognome/Email/Cellulare; cellulare obbligatorio E.164 (permette backfill utenti legacy), unicità email, aggiorna solo contatto Brevo (sync_registered_user), non tocca crediti/ruoli/org. `_member_view` ora include nome/cognome. Frontend: `OrgUsers.jsx` ha prop `allowProfileEdit` (gate superadmin) con dialog "Modifica anagrafica"; `OrgUsers` renderizzato dentro la scheda Organizzazione (OrgsTab in PlatformCredits.jsx) come "Utenti dell'organizzazione". Testato backend (400 telefono invalido, 200 + E.164 salvato) e frontend (lista + dialog).
- **Cellulare obbligatorio (E.164) su tutti i percorsi**: flag `needs_phone` in user_payload, gate in App.js, pagina /completa-profilo, endpoint /api/auth/complete-profile; routing AuthCallback/Invite. Testato (iteration_41, backend 9/9, frontend 4/4).
- **Stripe LIVE switch**: modalità Stripe risolta via `_resolve_stripe_mode()` con priorità `CRMEVENT_STRIPE_MODE` → `STRIPE_MODE` → default `test` (server.py ~4475). In `live` usa ESCLUSIVAMENTE i secret `CRMEVENT_STRIPE_*_LIVE`, nessun fallback TEST. Motivo: i secret con prefisso `STRIPE_` sono intercettati/bloccati dall'integrazione Stripe nativa di Emergent (read-only), quindi serve una custom key `CRMEVENT_STRIPE_MODE` modificabile dall'utente. Aggiunta `CRMEVENT_STRIPE_MODE="test"` in backend/.env. **PENDING**: l'utente deve impostare `CRMEVENT_STRIPE_MODE=live` dalla UI Secrets + redeploy, poi verifica finale (mode LIVE, diagnostica PRONTA).
- **Diagnostica Stripe LIVE**: endpoint `GET /api/platform/stripe/live-diagnostics` (Super Admin) read-only, legge i `CRMEVENT_STRIPE_*_LIVE` da env anche in STRIPE_MODE=test con client Stripe isolato; chiamate non transazionali (Balance/TaxRate/WebhookEndpoint). UI: pannello "Diagnostica Stripe LIVE" + pulsante in PlatformCredits.jsx tab "Fatture & Integrazioni". Non espone valori.
- **UI colonna Azioni Eventi (Events.jsx)**: desktop = pulsanti icona+testo (Disponibilità, Pipeline, Percorsi, Calendario) + dropdown "Altre" (Crediti, Briefing) + Modifica/Elimina come icone 9x9; mobile = singolo dropdown "Azioni" con tutte le voci icona+testo. Aggiunto prop `fullActions` a EntityManager (crm.jsx) che delega l'intera cella Azioni alla pagina passando helper {openEdit, onDelete}. Route/permessi/comportamento invariati. Tooltip via attributo `title`.

## Privacy Policy – sezione 6-bis Google Calendar (verifica OAuth Google, progetto crmevent-509712) — 2026-10-16 ✅
- Legal.jsx: aggiunta sezione "6-bis. Integrazione Google Calendar e utilizzo dei dati Google" (anchor /privacy#google-calendar), resto invariato; data aggiornamento 16 ottobre 2026.
- Basata su analisi codice: scope openid/userinfo.email/calendar.events/calendar.readonly; salvati in calendar_connections (token AES-256-GCM, email, sub, calendar_id) e calendar_event_links; free/busy solo calendario Super Admin; nessun uso AI; nessuna condivisione oltre Google + hosting Aruba; disconnect = revoke Google + delete record; eliminazione account cancella connessioni e link; dichiarazione Limited Use.
- Richiede deploy frontend per pubblicazione su crmevent.it.



## Brevo Tracker (SDK 2.0 + eventi server-side) — 2026-10-17 ✅ (verifica manuale + Brevo mock)
- index.html: coda window.Brevo + init SDK 2.0 (client key pubblica k9vpo2b6t6r859eigzo79xki) bloccato da iubenda (`_iub_cs_activate-inline`, finalità 5 Marketing), solo host *.crmevent.it, caricato una volta.
- lib/brevoTracker.js: page su ogni cambio rotta SPA; identify (email + NOME/COGNOME/CRM_*) via GET /api/brevo-tracker/identity; esclusi superadmin/staff/volontari/impersonazione.
- backend/brevo_tracker.py: eventi via POST /v3/events (chiave solo server): registration_completed, login_completed, trial_started, event_created (primo evento), first_activity (primo tra persons/deals/activities/shifts/teams), subscription_started/renewed (hook record_payment in subscriptions.py, solo fatture Stripe pagate >0; prima = started). Dedup `brevo_tracker_once` (unique key), log `brevo_tracker_log` TTL 90gg; su errore la chiave viene rilasciata.
- Super Admin: Marketing → Email & Brevo → tab "Tracker & eventi" (GET /api/platform/brevo-tracker).
- Test: tests/check_brevo_tracker.py (mock). Da fare in produzione: aggiungere Brevo come servizio Marketing in iubenda, deploy, verificare eventi nei log Brevo.


## Consent Manager proprietario (sostituisce Iubenda) — 2026-10-17 ✅ (testing agent iteration_141 + fix)
- index.html: primo script = Consent Mode v2 default denied (4 chiavi), loader GA4 (solo crmevent.it), PostHog (solo con Analitici), Brevo SDK 2.0 (solo Marketing, *.crmevent.it); purge cookie ph_/_ga/sib_/brevo se consenso assente. Iubenda rimosso ovunque (anche CSS).
- lib/consent.js (localStorage crmevent_consent, 6 mesi o nuova versione → banner); revoca = opt-out PostHog + purge + reload.
- components/Cookie/*: banner IT/EN (lingua browser + switch), 3 pulsanti pari evidenza, finestra Preferenze con servizi/cookie; link footer + menu utente area riservata.
- backend/privacy_consent.py: GET /api/privacy/config, POST /api/privacy/consents (registro pseudonimo, TTL 24 mesi, no IP/UA), Super Admin /api/platform/privacy/{settings,publish,consents,stats} (registro audit-logged; servizi ga4/posthog/brevo/crmevent_core bloccati).
- Super Admin: /piattaforma/privacy-cookie. Pagine /privacy-policy e /cookie-policy (anche /privacy, /cookie). Copia testi precedenti: /app/memory/legal_archive/Legal_iubenda_2026-10-17.jsx.
- Da fare: revisione legale testi, deploy, verifica produzione (GA4 DebugView, Brevo rilevamento tracker), poi chiudere account Iubenda.

## Demo prenotata dal Super Admin per conto degli utenti — 2026-10-17 ✅ (iteration_142 + fix)
- backend/demo_slots.py: GET /api/demo/on-behalf/context, POST /api/demo/on-behalf (solo SA diretto o in assistenza; org = quella visualizzata in assistenza), crea demo_request "confermata" + lead con demo_booked_by_admin/demo_booked_by, conferma via demo_booking.apply_action (Meet, email destinatario, Brevo; nessuna email admin), 409 su duplicato utente/slot occupato, audit demo_booked_on_behalf. GET /api/demo/mine (destinatario; admin org vede tutte).
- Anche le richieste utente bloccano subito l'orario (demo_slot_locks) → nessuna sovrapposizione.
- Frontend: OnBehalfDemo.jsx condiviso; WelcomeDemo in assistenza (pulsante header sempre visibile in assistenza) + sezione "Demo prenotate"; PlatformDemo "+ Prenota per un utente" e badge "Prenotata dal Super Admin".



## Google Calendar – calendari multipli per la disponibilità — 2026-10-18 ✅ (test con Google simulato)
- backend/gcal_availability.py: free/busy in tempo reale su tutti i calendari monitorati (availability_calendar_ids, default = calendario di destinazione), stato in calendar_connections.availability {status ok/partial/error, last_ok_at, monitored, errors}; nessun evento salvato.
- gcal_utils.freebusy_multi; video_support.assert_calendar_free (strict alla conferma: 409 conflitto, 503 se Google non risponde) usato da assistenza (_assert_free_slot) e demo (_do confirm/reschedule, on-behalf prima dei salvataggi).
- API: POST /api/calendar/availability, POST /api/calendar/sync-now, cron /api/cron/calendar-availability-tick ogni 15 min (crons.yml).
- UI Profilo → Integrazioni Google Calendar: "Calendario di destinazione" + checkbox "Calendari da controllare", Salva, Sincronizza ora, stato/ultima riuscita/numero/errori.
- Test: tests/check_gcal_availability.py. In preview Google Calendar non è configurato: verifica reale da fare in produzione.

## Elenco Iscritti (Marketplace archivio-iscritti) — 2026-10-18 ✅ (iteration_143 + fix)
- backend/iscritti.py: collezioni iscritti (dedup_key email>CF>nome+cognome+nascita, unique per org), iscritti_partecipazioni (unique org+iscritto+edizione+gara), iscritti_edizioni (collegate a events, anche storiche), iscritti_imports + iscritti_import_files (file a blocchi in Mongo, cancellati a fine import), iscritti_templates, iscritti_settings (campi personalizzati, lista Brevo, ultimo sync), iscritti_segments.
- Import guidato 5 fasi asincrono (XLSX/XLS/CSV ≤25MB), suggerimento colonne, nuovi campi custom, anteprima, modalità update/skip, modelli riutilizzabili. Consenso solo se colonna esplicita "sì".
- Brevo: lista "CRMEvent – [Org] – Iscritti" solo con consenso; mai riattiva disiscritti/blacklist; 429 → retry cron; liste per edizione su richiesta; link disiscrizione /api/public/iscritti/unsubscribe/{token}; SA retry + force-sync senza consenso (audit).
- Permessi: admin org modifica/importa/esporta/cancella, membri solo vista (permissions.py "/iscritti" "*"). Attivazione: acquisto Marketplace (prezzo SA nel Catalogo) o SA manuale (org_services). Cron iscritti-tick 03:30: retry sync + anonimizzazione >5 anni senza partecipazioni (grazia 90 gg dall'import).
- Servizio centrale select_recipients → Comunicati stampa (destinatari iscritti con consenso per edizione).
- Frontend: /iscritti (Iscritti.jsx + components/iscritti/*), menu dopo Anagrafiche solo se attivo, Marketplace attivi in testa + "Apri servizio", SA tab "Elenco Iscritti" in Marketplace admin.



## 2026-10-18 · Marketplace Stripe LIVE + Video tutorial YouTube (testato iteration_144: backend 26/26, frontend 100%)
- Rimosso blocco "Acquisti Marketplace non ancora attivi per i pagamenti reali". Marketplace/iscritti/press esenti dalla sola lettura piano (subscriptions.WRITE_EXEMPT): acquistabili e utilizzabili con piano gratuito/prova/scaduto.
- Checkout Stripe con Price ID per servizio e per modalità (stripe_prices.{test|live}): creato in automatico (prodotto+prezzo) o inserito manualmente dal SA (validato su importo/valuta/intervallo); "Crea/aggiorna su Stripe". Attivazione solo da webhook/conferma verificata, controllo org_id. Una sola sessione aperta per org+servizio (le precedenti vengono chiuse); acquisto doppio segnalato duplicate_of_active.
- Webhook: completed/async_succeeded → attivo; expired/async_failed → expired/failed; invoice.paid → rinnovo, current_period_end, fattura kind "marketplace" (FIC, nessun doppio, controllo cliente); invoice.payment_failed → past_due + errore; subscription.* → stato/disdetta.
- Prezzo 0 € → "Attiva gratuitamente" (source free, nessuno Stripe). Disdetta per singolo servizio (cancel_at_period_end) / annulla disdetta / Customer Portal (/marketplace/portal).
- SA: attivazione gratuita per organizzazione (grant, source manual), tab Acquisti con Origine/Pagamenti.
- Video: video_url/video_title per servizio (youtube.com, youtu.be, Shorts → video_id), anteprima nell'editor SA; nel dettaglio "Scopri come funziona", player youtube-nocookie 16:9 caricato solo al Play, "Guarda su YouTube"; azioni sticky.
- Nota: l'account Stripe TEST ha Managed Payments (tasse automatiche obbligatorie); il record fattura resta forfettario 0% come per gli abbonamenti SaaS → da verificare con il commercialista/config account LIVE.



## 2026-10-18 · Elenco Iscritti: dati DEMO + Statistiche (testato iteration_145: backend 13/13, frontend OK)
- iscritti_demo.py: seed deterministico idempotente per org "Demo" (type test): evento "Maratona Demo", edizioni 2024 (1850), 2025 (2640), 2026 (3420) = 7910 partecipazioni, 6220 persone (ricorrenti 610 nel 2025, 1080 nel 2026), email @example.com, demo:true, brevo_status demo_escluso; modulo attivato via org_services (nessuno Stripe). Endpoint SA POST /api/platform/iscritti/demo-seed + pulsante "Popola organizzazione Demo" (Marketplace admin › Elenco Iscritti).
- Record demo esclusi da sync Brevo, force-sync, select_recipients (Comunicati stampa) e cron conservazione; l'aggiornamento mantiene demo_escluso.
- iscritti_stats.py + GET /api/iscritti/stats (event_id, anni multipli, edizione_id, gara, stato, mode days|months): 7 KPI e 7 grafici calcolati dal DB; edizioni con data_evento per l'allineamento "giorni mancanti".
- Frontend: tab "Statistiche" (components/iscritti/StatsPanel.jsx, recharts), badge DEMO, responsive.




## 2026-10-18 · Marketplace gratuito per Demo ufficiale (verificato via API + screenshot)
- Contrassegno org `is_demo_official` (solo org type "test"; toggle in OrgDetail SA, badge "Demo ufficiale"; bootstrap una tantum su org "Demo"/test se unica — schema_meta demo_official_v1).
- marketplace: gratuità decisa dall'org attiva (_is_demo_org), mai dal ruolo SA. Demo: prezzo di listino + "Gratuito per organizzazione Demo", "Attiva gratuitamente", nessuno Stripe/fattura, purchase source "demo", causale DEMO, price 0, list_price, nessuna scadenza. Nova Events (test senza flag), clienti e SA che impersona un cliente → Stripe.


## 2026-11-07 · Fatturazione Stripe → Fatture in Cloud in BOZZA (test in-process con mock Stripe/FIC: 15/15)
- _emit_saas_invoice riscritto: verifica Stripe (Invoice status paid + amount_paid, cliente = org, PaymentIntent/Charge succeeded; compatibile InvoicePayment API nuove), salva stripe_verified (importo, valuta, data, sconto, payment_ref).
- Bozza FIC: subject "CRMEvent {payment_ref}", riga "Abbonamento CRMEvent — PLAN (ciclo)" + descrizione con periodo, pagamento Stripe, sconto, metodo Stripe; importo pagato; aliquota N2.2 dalle impostazioni FIC. RIMOSSO ogni e_invoice/send (anche dry-run in _fic_issue_document): invio SDI solo manuale.
- Anti-duplicati: lock con scadenza 10 min, un documento per payment_ref, ricerca FIC per subject prima di ogni tentativo. Errore → stato errore; dati mancanti → dati_mancanti (SA completa via PUT /api/platform/invoices/{id}/billing).
- Auto su webhook (solo FIC_MODE=live) + retry cron (saas + marketplace); manuale: POST /api/platform/invoices/{id}/fic-generate, GET /api/platform/invoices/{id}/fic.
- UI: colonna "Fattura" + filtro (Tutte/Da fatturare/Fattura creata/Errore) in Abbonamenti › Stato abbonamenti, dialog per pagamento (components/saas/InvoiceCell.jsx).




## 2026-11-07 · Fix "Non disponibile" su pagamenti già incassati
- Cause in codice: colonna Fattura mostrata solo per org con saas "enabled"; invoice.paid arrivato prima del salvataggio dell'ID abbonamento → pagamento non classificato saas_subscription. Fix: lista pagamenti per tutte le org; fallback webhook su metadata Subscription (kind saas, org_id).
- Recupero Stripe: _reconcile_stripe_payments / POST /api/platform/invoices/reconcile[?org_id] (Invoice.list paid del cliente) → crea/collega record locali (kind, piano, ciclo, periodo) con fic_auto False: mai generazione automatica, solo pulsante. Avvio: migrazione fic_manual_backlog_v1 → fic_auto False su pagamenti già registrati senza fattura.
- UI: cella Fattura sempre cliccabile (verifica Stripe al click), pulsante "Recupera pagamenti Stripe", stato "Dati mancanti" con elenco campi.



## 2026-11-07 · Fix FIC "Cannot filter by subject field"
- _fic_find_existing: rimosso filtro `subject` (non supportato). Ricerca con filtro documentato `amount_net = X` (type=invoice, fieldset detailed, sort -created_at) e confronto locale del riferimento Stripe (subject/visible_subject/note/righe). Se trovato → documento recuperato (fic_recovered_existing) senza crearne un altro.
- Salvati su invoices: stripe_payment_ref (+ stripe_verified.payment_ref) e fic_document_id; controllo duplicati DB su entrambi. Auto + Riprova usano la stessa funzione. Test mock 15/15.


## 2026-11-07 · Fix aliquota FIC "Contribuenti forfettari" + bollo
- _fic_vat_forfettario: legge GET /c/{cid}/info/vat_types (fallback /settings/vat_types), sceglie l'aliquota 0% natura N2.2 (accetta "N2.2"/"2.2") con descrizione "Contribuenti forfettari", salva l'ID in fic_settings.vat_forfettario (per company_id); se FIC rifiuta l'aliquota → nuova ricerca + 1 tentativo. Override env facoltativo. Nessuna aliquota creata.
- Payload in _fic_build_draft; bollo: stamp_duty 2.0 se importo > 77,47 € (fattura elettronica → a carico emittente, totale = incassato Stripe).
- POST /api/platform/invoices/{id}/fic-preview: verifica Stripe, duplicati FIC, aliquota e bozza senza creare nulla (pulsante "Verifica"); "Genera/Riprova" chiede conferma. Test mock 18/18.


## 2026-11-07 · Fix definitivo ricerca aliquota FIC
- Causa: GET /info/vat_types senza fieldset=detailed restituisce solo id/value/description/is_disabled (niente ei_type) → il filtro natura N2.2 scartava tutto. Ora _fic_vat_list usa fieldset=detailed + paginazione; _vat_pick accetta solo aliquote con "forfettar" nel nome/note/descr. e-fattura, 0%, natura N2.2 (se indicata) — mai altre 0%.
- Priorità ID: env FIC_VAT_ID_FORFETTARIO > ID manuale SA verificato (PUT /api/fic/vat-forfettario) > ID trovato via API (cache fic_settings.vat_forfettario).
- GET /api/fic/vat-diagnostics (sola lettura): azienda collegata + aziende account, totale aliquote, pagine, esito, errori, tabella aliquote 0%. UI: FicVatPanel nella card Fatture in Cloud (Piattaforma).




## 2026-11-07 · Calendario Eventi Italia — FASE 1 (testato iteration_146: frontend 95% → bug corretti; backend via script API)
- Scelte utente: solo Fase 1 ora; fonti esterne da verificare (API/feed/ToS) in Fase 2 prima di collegarle; stato privacy "Idoneo" solo manuale SA con fonte+finalità+base giuridica.
- Backend calendario_italia.py (prefix /api/platform/cal, solo SA; collezioni separate cal_events, cal_organizers, cal_duplicates, cal_conflicts, cal_history, cal_imports, cal_settings, cal_sources): CRUD eventi/organizzatori, unione organizzatori, privacy/contattabilità, dedup con punteggio (anni diversi mai uniti; ≥0.85 + stessa data → collega fonte; ≥0.6 → possibili duplicati), conflitti date tra fonti → data_da_verificare (blocca data comunicazione), cronologia (valore precedente/nuovo/fonte/modalità), campi confermati manualmente non sovrascritti, import CSV/XLSX in background con mappatura, export CSV/XLSX, dashboard, impostazioni (7/10/custom giorni, intervallo 60, modalità forzata manuale), registro fonti (tutte "Disabilitata – Da verificare (Fase 2)" tranne import manuale).
- Frontend: /piattaforma/calendario-eventi-italia (voce menu SA), tab Dashboard, Calendario nazionale (tabella + mese/settimana/anno, colori disciplina, filtri, import/export), Organizzatori, Fonti e sincronizzazioni (+ duplicati/conflitti), Campagne Brevo e Storico (placeholder Fase 3), Impostazioni.
- Backlog: Fase 2 (verifica accesso fonti, connettori consentiti, cron 03:00 Europe/Rome, retry, stato fonti), Fase 3 (Brevo lista "CRMEvent — Organizzatori Eventi Italia", attributi, template, simulazione, storico), Fase 4 (invio automatico controllato, anti-duplicati 60gg, disiscrizioni). Mancano: DELETE/archivio eventi e organizzatori.


## Event Planner — Fase B motore mappa (2026-11-13) — IN CORSO
- Scelte utente: MapTiler, trasformare "Planimetrie & Mappe" nel Marketplace (fase D), ora solo Fase B.
- Backend `planner.py`: progetti per evento, livelli, oggetti GeoJSON, salvataggio con versione (409 su conflitto), revisioni + ripristino, duplica, isolamento per organizzazione (404 cross-org, 401 senza login). Testato via API: OK.
- Frontend `/eventi/:id/planner` (EventPlanner.jsx, components/planner/*, lib/geo.js): toolbar disegno/misura, 10 livelli, libreria 38 oggetti, pannello proprietà. La pagina si carica (desktop e mobile).
- BLOCCATO: la chiave MAPTILER_API_KEY restituisce 403 "Key usage restricted" sia per il dominio di anteprima sia per crmevent.it → la mappa di base resta vuota. L'utente deve aggiungere i domini consentiti in MapTiler Cloud.
- Da fare dopo lo sblocco: test completo con testing agent (disegno, misure, livelli, salvataggio automatico, mobile), poi Fasi C–E.


## Event Planner in homepage con demo interattiva (2026-11-13) — ANTEPRIMA, NON PUBBLICATA
- Scelte utente: sviluppo subito (la mappa si vede quando si sblocca MapTiler), scenario Running, progetto ritrovato nel primo evento dopo la registrazione, conteggi anonimi sempre.
- Backend `planner_demo.py`: GET /api/public/planner-demo, POST /api/public/planner-demo/track (eventi in whitelist, limite 120 richieste/ora per IP), GET/PUT /api/planner-demo/settings e GET /api/planner-demo/stats (solo superadmin). planner_projects/planner_revisions aggiunte alla cancellazione a cascata dell'organizzazione.
- Frontend: `landing/PlannerDemoSection.jsx` (prima di Funzionalità, anteprima SVG leggera, demo caricata solo al click), `planner/PlannerDemo.jsx` (stesso PlannerMap, pannelli e makeFeature/useHistory dell'Event Planner; bounds, minZoom 13, gesti cooperativi, schermo intero, invito alla registrazione), `demoScenarios.js`, `PlannerDemoAdmin.jsx` (/piattaforma/event-planner-demo), import del progetto demo in EventPlanner + banner nella pagina Eventi; WelcomeDemo rimandato finché c'è un progetto demo.
- Test iteration_154: backend 100%, frontend 100% (escluso il disegno sulla mappa: MapTiler 403).
- Backlog: scenari Trail/Triathlon/Festival/Fiera; unire i livelli demo con quelli predefiniti all'importazione; attribuzione della registrazione anche con Google.


## Deploy GitHub → Aruba: readiness backend (2026-11-13)
- Causa: /opt/crmevent/backend/deploy-backend.sh faceva `sleep 3` + un solo curl su https://api.crmevent.it → 502 durante l'avvio → rollback.
- Aggiunto GET /api/health (ping MongoDB in sola lettura, 200 {"status":"ok"} / 503).
- Blocco sostitutivo in /app/deploy/backend-readiness.sh: tentativi ogni 5s fino a 120s, verifica systemd + HTTP, 502/503/000 temporanei, riserva /docs se /api/health risponde 404, `false` finale → rollback come prima. Testato con simulazioni (502→200, mai pronto, 404→/docs).
- Da applicare a mano sul server Aruba (backup dello script originale); non ancora applicato.

## Semplificazione menu e referenti in Aziende (2026-11-14) — ANTEPRIMA, NON PUBBLICATA
- Rimossi dall'interfaccia Follow-up, Attività (sezioni autonome) e Anagrafiche: menu, rotte (redirect /persone→/aziende, /attivita e /followup→/app), azioni rapide, tour, assistente, tab scheda azienda, campanella notifiche (solo follow-up), To Do List (solo Pipeline), homepage, piani /prezzi (VISIBLE_FEATURES), editor permessi (HIDDEN_SECTIONS). Dati e endpoint backend conservati. KB assistente: voci archiviate.
- Referenti: GET/PUT /api/companies/{id}/referenti (Nome, Cognome, Email, Cellulare) sui contatti esistenti collegati (person_companies + azienda_id legacy), dedupe per email/cellulare, rimozione = scollegamento. UI: components/ReferentiFields.jsx in CompanyDialog.
- Super Admin /piattaforma/integrazione-referenti (backend/referenti_integrazione.py): anteprima, esecuzione con backup (referenti_integrazione_runs), ripristino; idempotente.
- Test iteration_155: backend 100%, frontend OK (testo homepage corretto dopo il test). Aperto: Legal.jsx cita ancora "attività e follow-up" (testo legale, da confermare con l'utente).
- In pausa: video promozionale Event Planner (scripts/planner_video/record.py, registrazione con Playwright + MapTiler; bloccata da lentezza WebGL in registrazione).

## Video dimostrativo Event Planner in homepage (2026-11-14) — ANTEPRIMA, NON PUBBLICATO
- Video reale 38 s registrato dall'interfaccia vera di Event Planner (anteprima, mappa MapTiler stradale, Milano Parco Sempione): /app/frontend/public/media/event-planner-demo.mp4 (4,5 MB, H.264) + .webm (3,8 MB, VP9) + event-planner-poster.jpg.
- Produzione: scripts/planner_video/render_frames.py (Playwright, fotogramma per fotogramma, organizzazione TEST_ temporanea poi cancellata) + encode.sh (ffmpeg). Hook di registrazione in PlannerMap: window.__PLANNER_RECORDING (nessun effetto per gli utenti).
- Homepage: components/landing/PlannerDemoSection.jsx ora mostra il video (autoplay muto, loop, playsInline, caricamento solo quando visibile, pausa fuori schermo) e un solo pulsante "Registrati a CRMEvent". Demo interattiva rimossa dalla homepage; endpoint pubblico non espone più la chiave MapTiler. Admin /piattaforma/event-planner-demo: solo on/off + statistiche.
- In attesa: Event Map (nuovo applicativo video GPX) — pacchetti Marketplace, assegnazioni, campagne: da confermare l'avvio.

## Homepage: video Event Planner (Pisa) + sezione Event Map (2026-11-14) — ANTEPRIMA, NON PUBBLICATO
- Event Planner: nuovo video reale 44,6 s dall'interfaccia vera (Pisa, percorso DIMOSTRATIVO 3,8 km che segue le strade, da OSRM foot/OpenStreetMap; area arrivo nel Parco Urbano della Cittadella con arco, corridoio transenne, ristoro, segreteria/ritiro pettorali, palco + area pubblico, stand sponsor, arco sponsor, volontari, trascinamento). File: frontend/public/media/event-planner-demo.mp4/.webm + -poster.jpg. Script: scripts/planner_video/render_pisa.py.
- Event Map: video verticale 20 s 540x960 (event-map-demo.mp4/.webm + poster), generato con MapLibre/MapTiler (scripts/planner_video/render_eventmap.py), dichiarato "Esempio dimostrativo · risultato previsto" (Event Map non esiste ancora). Logo evento fittizio "PISA RUN" grande, "Powered by CRMEvent" piccolo.
- Homepage: components/landing/EventMapSection.jsx (sotto Event Planner), CTA unica "Registrati a CRMEvent" in entrambe. Video: autoplay muto, loop, playsInline, preload none + caricamento solo se visibile.
- In attesa: Event Map applicativo vero + pacchetti/assegnazioni/campagne Super Admin (prezzi da approvare dall'utente).

## Riorganizzazione homepage (2026-11-14) — ANTEPRIMA, NON PUBBLICATA
- Ordine: Hero (immagine reale Event Planner, /media/hero-event-planner.webp|jpg) → Funzionalità (10 schede, Event Map "In arrivo") → Staff & Volontari (mock Maratona di Pisa, 13 Dic 2026 esempio) → Sponsor (pipeline sponsor sportivi, esempio) → Event Planner video → Event Map video → Come funziona (4 passi) → CTA registrati → Prezzi.
- Rimosse: Problema, Multi-evento, Per chi è, Meno fogli Excel, Guarda CRMEvent in azione, DashboardMock. Tutti i CTA "Registrati gratis" → /registrati. Menu desktop da xl (≥1280px), sotto hamburger.
- Test: iteration_156 ok (header affollato a lg sistemato dopo).


## Formule, Event Planner, Event Map e Marketplace (2026-11-14) — ANTEPRIMA, NON PUBBLICATA
- Prezzi: durata predefinita 12 mesi (pagina pubblica e "Il mio abbonamento").
- Silver: max 50 Staff e Volontari (DEFAULT_LIMITS + migrazione silver_limits_v3), blocco backend con invito a Gold.
- backend/addons.py: eventi inclusi per piano (Bronze 0, Silver 1, Gold 3; prova 0), attivazioni per evento (addon_activations), diritti (addon_grants: purchase/superadmin/promo), Stripe one-time con attivazione solo a pagamento confermato (webhook kind=addon + confirmation), contatori video Event Map (addon_usage, consume_video pronto per il generatore). Planner API bloccate (403 addon_required) su eventi non coperti.
- Menu: Event Planner (/event-planner) ed Event Map (/event-map) sempre visibili; pagina informativa con video e "Attiva dal Marketplace"; Marketplace con prodotti event-planner/event-map.
- Super Admin: /piattaforma/event-planner-map (configurazione, pacchetti, omaggi, promozioni con scadenza, revoca).
- Prezzi vuoti finché non impostati dal Super Admin; video inclusi 0. Generazione video Event Map non ancora sviluppata.
- Test: iteration_157 (backend 10/10, frontend ok), fix minori applicati dopo.


## Event Map: generatore video GPX → MP4 (2026-11-14) — ANTEPRIMA, NON PUBBLICATO
- backend/eventmap_render.py: renderer in processo separato (PIL + FFmpeg da imageio-ffmpeg), dati OpenStreetMap da tile vettoriali OpenFreeMap disegnati localmente (stili Scuro/Stradale), provider sostituibile (EVENTMAP_MAP_PROVIDER=maptiler + MAPTILER_VIDEO_KEY per satellite in futuro). Scene: intro, partenza, camera che segue, punti di interesse (wpt), arrivo, finale panoramico; km progressivi, logo evento, Powered by CRMEvent, attribuzione OSM. Formati 9:16/1:1/16:9 a 1080p, 15/30/60 s.
- Musica: 4 brani originali sintetizzati (backend/scripts/make_music.py) in backend/eventmap_assets/music e frontend/public/media/music.
- backend/eventmap.py: tracce GPX (upload o da Mappe evento), anteprima, coda (concorrenza 1), stati queued/processing/completed/error, video scalato solo dopo MP4 salvato, slot riservati per i video in coda, limitazione formati per pacchetto, download con Range (Safari).
- Frontend: /event-map/:id (EventMapStudio), tabella formule con righe Event Planner/Event Map, homepage senza "In arrivo" e con video generato dal renderer.
- Prestazioni misurate in preview: ~1 core CPU, ~125 MB RAM; 15 s ≈ 50 s, 30 s ≈ 100 s, 60 s 16:9 ≈ 190 s; file 6–15 MB.
- Test: iteration_158 (backend 14/14, frontend ok) + fix (Range, controllo attivazione su upload/anteprima, nome file, evento non trovato).
- Org demo mantenuta: TEST_EventMap Org (vedi test_credentials.md).


## Fix dipendenze deploy Aruba (2026-11-14) — NON pubblicato
- Causa 1: riga esplicita `litellm @ ...whl#sha256=...` vs requisito di emergentintegrations 0.2.1 `litellm @ ...whl` (stesso file, URL diverso per il frammento hash) → pip ResolutionImpossible. Rimossa la riga: litellm 1.80.0 arriva da emergentintegrations. litellm non è importato direttamente dal codice.
- Causa 2 (emersa dopo): mapbox-vector-tile 2.2.0 richiede protobuf>=6.31, incompatibile con google-ai-generativelanguage 0.6.15 / grpcio-status 1.71.2 (<6). Fissati mapbox-vector-tile==2.1.0 e protobuf==5.29.6.
- Verifica: venv pulito Python 3.11.18, install completa EXIT 0, pip check ok, uvicorn avviato, LLM reale ok, anteprima e render MP4 Event Map ok.


## Fix video Event Map per eventi inclusi (2026-11-14) — NON pubblicato
- Causa: config eventmap.included_videos = 0 (anche in produzione) → videos_total = 0 × eventi inclusi; caso Trio Events / Maratona di Pisa (GOLD, 1/3) con 0 video.
- Fix: addons._included_videos = max(1, config) per ogni evento incluso Silver/Gold; config default 1 e minimo 1 in Super Admin; nessuna modifica al DB di produzione necessaria.
- Contatori unificati: summary espone videos_in_progress e videos_available già al netto dei video in coda; hub e pagina evento mostrano disponibili · generati · in elaborazione.
- Errore di generazione con messaggio leggibile (nessun percorso interno), video non scalato.
- Cancellazione organizzazione: aggiunte collezioni addon_* ed eventmap_* al cascade (i file MP4 su storage non vengono ancora rimossi).
- Test: iteration_159 (12/12 backend) + rerun 12/12 dopo i fix.
- Aperto: acquisto Bronze "Attivazione per evento" senza video nel pacchetto → 0 video (decisione commerciale).

## Fix Event Planner 500 KeyError org_id (2026-11-14) — NON pubblicato
- Causa: GET /api/planner/events/{eid}/projects, /projects/{pid}, /projects/{pid}/revisions usavano get_current_user (senza org attiva) e leggevano user["org_id"] → KeyError per Super Admin "Accedi come" e utenti senza org_id sul documento utente.
- Fix: letture con require_org_member (→ _resolve_active_org: membership attiva, X-Org-Id validato, sessioni assistenza); scritture invariate con require_admin (permessi + piano). Query sempre filtrate per org risolta dal backend.
- File: backend/planner.py, backend/server.py (dep require_member), backend/tests/test_planner_org_scope.py (nuovo).
- Test: 4/4 nuovi + 10/10 test_addons_planner_eventmap; pip check ok; requirements.txt invariato.



## Logo evento nei video Event Map + Home page (2026-11-14) — NON pubblicato
- Event Map: sezione "6. Logo evento" (logo anagrafica proposto, upload PNG max 5 MB, miniature, rimozione, "Senza logo"). Endpoint: POST/DELETE /api/eventmap/events/{eid}/logos, GET .../logos/{lid}/image; campo `logo` in anteprima e video. Collezione eventmap_logos (nel cascade org).
- Renderer: logo fisso in alto a destra per tutto il video (riquadro bianco semitrasparente, proporzioni originali, LOGO_BOX per formato); scheda titolo spostata sotto il logo. Verificato nel file MP4 in 9:16, 1:1, 16:9.
- Home: card "Mappe & Percorsi" rimossa, Event Planner con nuova descrizione; nomi demo → City Run Festival / Urban Marathon / Auto City Mobility; video Event Map e Event Planner rigenerati con gli stessi percorso, mappa, zoom e animazioni (cambiano solo i testi). Le etichette della mappa (nomi di vie/città) restano quelle reali.
- Test: iteration_160 (backend 17/17, frontend ok) + delete logo.


## SEO: rapporto testo/HTML e compressione (2026-11-14) — NON pubblicato
- index.html: script consenso spostato in public/consent.js (stesso comportamento, sempre primo script); contenuto testuale statico dentro #root (sostituito da React); emergent-main.js caricato solo fuori da crmevent.it. Rapporto testo/HTML build: ~39% (prima ~0%).
- Build: compression-webpack-plugin genera .gz per JS/CSS (CSS 199 KB → 36 KB). Serve `gzip_static on;` (o `gzip on; gzip_types text/css application/javascript;`) nell'nginx Aruba.
- (2026-11-14) Testo statico ampliato: "Come funziona" + piani con prezzi mensili, limiti e inclusioni (valori presi da /api/saas/plans-public di produzione). Rapporto testo/HTML build 54%. Da aggiornare a mano se cambiano i prezzi.

## Fix download Event Map + organizzazioni omaggio (2026-11-14) — NON pubblicato
- Causa download: link diretto <a href> e <video src> senza header X-Org-Id → per Super Admin 428 "Seleziona un'organizzazione attiva". Fix: EventMapStudio VideoCard scarica/riproduce via api (axios, cookie + X-Org-Id) come blob; nome file come backend; errori leggibili.
- Causa elenco: GET /api/platform/addons/orgs filtrava type in [cliente, None] → escluse le org Interne/Test (formula omaggio assegnata dal SA). Ora tutte le org tranne __platform__; campo `type` in risposta. Diritti (summary) già identici per pagante / omaggio cliente / interna con formula.
- Test: tests/test_eventmap_download_free_orgs.py (8) + regressione planner/rights/addons; UI SA download verificato.
- Nota test: test_addons_planner_eventmap imposta included_videos=2 senza ripristino (inquina altri test in preview).




## Event Map: data, velocità, ristori, altimetria (2026-11-14) — NON pubblicato
- Data modificabile: eventmap_settings.date (PUT /api/eventmap/events/{eid}/settings, date reali validate, 422 altrimenti); anagrafica invariata.
- Velocità: SPEEDS slow/normal/fast (fasi, zoom, smussamento camera); percorso sempre completo a t_end; scena finale ferma (t_settle ≤ 0.95).
- Ristori: rilevati solo da waypoint GPX chiari (AID_RE con confini di parola, sym Drinking Water ecc., entro 300 m dal tracciato); modifica manuale PUT /api/eventmap/tracks/{tid}/aid-stations; icona, evidenziazione all'arrivo della camera, tacca sul profilo; interruttore.
- Altimetria: profilo da <ele> (≥80% punti), fascia in basso adattata ai formati, indicatore sincronizzato con quota e km; nascosta con avviso se assente; interruttore.
- Inquadratura finale calcolata tra scheda titolo e grafico. Anteprima a 2 pannelli (momento sul percorso + finale), non consuma video.
- Snapshot impostazioni nel video doc; tracce vecchie aggiornate al primo accesso (_upgrade_track).
- Frontend: components/eventmap/EventMapExtras.jsx (DateField, SpeedPick, AidEditor, ElevationToggle).
- Test: iteration_161 (19/19 + 3 MP4 reali 15/30/60, credito non scalato in errore) + fix date/AID_RE/finale veloce/etichetta.
- Aperto: nessun endpoint per eliminare tracce GPX duplicate; logo di default "event" via API senza logo anagrafica → nessun logo.


## Event Planner in abbonamento per organizzazione (2026-11-14) — NON pubblicato
- Accesso: (1) evento incluso nel piano SILVER/GOLD = 1 (config planner.included gold 1); attivazioni piano esistenti marcate `legacy` e conservate; (2) abbonamento Stripe per organizzazione (addon_grants scope "org", cycle semester/yearly, expires_at = current_period_end, aggiornato da customer.subscription.*); (3) omaggio Super Admin scope "org" con scadenza o illimitato.
- Prezzo: marketplace_services key event-planner, price mensile (migrazione: annuale/12 → 29 €/mese), billing_cycles; totali ×6 / ×12 senza sconti. Price Stripe ricorrenti per ciclo in planner_prices.{mode}.{cycle}: riuso salvato → ricerca prezzo identico sul prodotto → creazione; mai modificati/disattivati prezzi esistenti (il vecchio Price ID non è più usato).
- Scadenza: progetti consultabili in sola lettura (read_only), modifica bloccata; banner in EventPlanner.
- Marketplace: card "Da 29 €/mese · Pagamento semestrale o annuale · Per organizzazione", dettaglio con selettore modalità e totale, stato abbonamento se attivo; ordinamento per campo Ordine crescente (+ nome), anche per categoria.
- Super Admin: Modifica servizio Event Planner con prezzo mensile e modalità abilitate; AddonAdmin omaggio "tutti gli eventi".
- Test: 22 pytest + verifica Stripe test (sessione subscription 174 € / 6 mesi e 348 € / 12 mesi, riuso price, webhook firmato attivazione/disdetta), UI Marketplace.


## Event Map — gare indipendenti (2026-11-14) — NON pubblicato
- Collezione `eventmap_races` (org_id, event_id, name, title, subtitle, date, distance_km, track_id, logo, style, format, duration, music, speed, show_aid, show_elevation, order). Endpoint: POST /api/eventmap/events/{eid}/races, POST .../races/from-tracks, PUT/DELETE /api/eventmap/races/{rid}, POST /races/{rid}/copy-from/{src}, /races/{rid}/preview, /races/{rid}/videos.
- Video: race_id, race_name, title, subtitle, distance_display_m, date, version (rigenera = nuova versione). Crediti invariati (org, solo a completamento).
- Compatibilità: evento con 1 GPX → scheda gara creata una sola volta (eventmap_settings.races_initialized); più GPX → banner «Crea schede gara dai GPX». GPX dedup via sha256. Eliminare una gara non tocca GPX/video. eventmap_races nella cascata eliminazione org.
- Render: sottotitolo sotto il titolo, distanza ufficiale (scala km mostrati).
- UI: RaceBar (Seleziona gara, Nuova, Modifica, Duplica), salvataggio automatico con flush al cambio gara, archivio con etichetta gara + filtro + Rigenera; anteprima sticky.
- Test: tests/test_eventmap_races.py 13/13. Test legacy stale: test_eventmap_video.py (upload prima dell'attivazione), soglia pixel in test_eventmap_logo.py (render identico al commit precedente).

## Rimozione testo "Silver ne include 1, Gold 3." (2026-11-14)
- AddonHub.jsx (pagine /event-planner e /event-map, utenti senza eventi inclusi): frase rimossa; solo testo, nessuna regola cambiata. Verificato desktop e mobile.


## Nuovo video demo Event Map "Green Valley Trail" (2026-11-14) — in attesa di approvazione
- Pisa (mappa del vecchio demo) è piatta: quote reali 4–18 m (DEM Copernicus), profilo poco dimostrativo. Scelto percorso reale su strade OpenStreetMap (OSRM foot) Calci → Monte Serra (Monte Pisano, stessa zona di Pisa): 13,0 km, quote reali DEM Copernicus via Open-Meteo 41–919 m, D+ 1013 m. Nessun ristoro (nessuno nel GPX).
- Generato con eventmap_render.py (sistema Event Map): 16:9 1920x1080, 30 s, stile scuro, musica originale «sportiva», logo fittizio generato con AI, «Powered by CRMEvent».
- File: frontend/public/media/event-map-demo-gvt.mp4 (+ -poster.jpg); GPX e logo in /app/memory/demo_assets/. Homepage NON ancora aggiornata (usa ancora event-map-demo.mp4 in 9:16).
- Prossimi passi dopo l'ok: sostituire il video in homepage (riquadro 16:9), anteprima Brevo con Play, pagina pubblica + URL stabili, download per il Super Admin, materiali Event Planner.


## Materiali promozionali Brevo (2026-11-14) — NON pubblicato
- Anteprime 16:9 1200×675 JPG (fascia titolo, Play centrale, logo CRMEvent): /media/brevo/event-planner-anteprima.jpg, /media/brevo/event-map-anteprima.jpg; script backend/scripts/make_brevo_previews.py.
- Pagine pubbliche senza login: /video/event-planner, /video/event-map (PromoVideo.jsx, config lib/promoMaterials.js) con player, download MP4, CTA /registrati.
- Event Map usa il video Green Valley Trail (event-map-demo-gvt.mp4); la homepage usa ancora il vecchio demo 9:16 finché non approvato lo scambio.
- Super Admin: Marketing → Email & Brevo → tab «Materiali promozionali» (anteprime, download immagine/MP4, copia URL pagina/MP4/immagine, copia HTML Brevo).

## Aggiornamento Event Planner + Event Map (2026-11-14) — NON pubblicato
- Planner: auto-zoom fitBounds (PlannerMap fitReq, features.boundsOf) all'apertura/cambio progetto + pulsante «Inquadra tutti gli elementi» (planner-fit-all).
- Planner: Distinta materiali (backend/planner_bom.py, collezione planner_bom {rows overrides, manual, components}); quantità da mappa calcolata dal backend (oggetti libreria, linee a pezzi); componenti sostituiscono la riga padre; riepilogo evento; export XLSX/PDF/Stampa; copia su duplica progetto. UI components/planner/BomPanel.jsx.
- Event Map: gruppi video (eventmap_video_groups): credito una volta per gruppo; rigenerazioni gratuite (POST /video-groups/{gid}/versions) fino al primo download (conferma, ?confirm=1 → definitivo, first_download); SA: unlock/restore/storico; download SA non finalizza. Video precedenti migrati: completati = definitivi (nessuno storico download).
- Event Map render: timeline con rampe e soste ai ristori (aid_pause 0/2/3/5/custom, aid_pause_auto), riquadro RISTORO · KM; timing() condiviso per avviso durata.
- Event Map Marketplace: abbonamento annuale per organizzazione, prezzo dal servizio event-map (price, price_type yearly), videos_per_year (1), price Stripe ricorrente eventmap_prices.{mode}.yearly; pacchetti non più in vendita (grant esistenti validi); rinnovo +videos_per_year. Preview DB: price impostato a 29.
- Test: iteration_163 (backend nuovo 11/11). Da aggiornare test legacy tests/test_eventmap_races.py (3 test sulle versioni con il vecchio modello).

## Percorsi Eventi ↔ Event Map/Planner, SA elimina video, postazioni staff (2026-11-14) — NON pubblicato
- Event Map SA: DELETE /api/eventmap/video-groups/{gid} (logica, deleted_at/by), POST /undelete, DELETE /purge (solo dopo eliminazione logica), POST /refund-credit (una volta, tracciato). Crediti invariati da elimina/ripristina.
- backend/event_routes.py: percorsi GPX/KML/KMZ da event_maps (gpx_url/file_url → db.files tramite server._route_file_rec), conversione KML/KMZ, version = id file. Event Map track: source_map_id/source_version/source_format, race.route_update; Planner: linee con source_map_id/source_version, banner aggiornamento.
- backend/planner_staff.py: /planner/events/{eid}/people, /routes, /projects/{pid}/stations/{fid} → turni in db.shifts (source event_planner, planner_station_id, planner_project_id), conflitti 409 + force; salvataggio progetto elimina solo i turni Planner delle postazioni rimosse; /events/{eid}/assignments (+export xlsx/pdf).
- DB: nessuna migrazione richiesta; nuovi campi opzionali (shifts.planner_*, eventmap_tracks.source_*, eventmap_video_groups.deleted_*/credit_refunded).
- Noto: il ripristino di una revisione Planner non ricrea i turni delle postazioni.
- Test: iteration_164 (backend 8/8).




## Materiali promozionali: Eventi, Staff e Volontari, Sponsor e Partner (2026-11-15) — NON pubblicato
- Video reali 1920×1080 con musica originale (sportiva/elettronica/emozionale), registrati sull'org Demo ufficiale (dati di fantasia): /media/eventi-demo.mp4 (45.9s), staff-volontari-demo.mp4 (36.8s), sponsor-partner-demo.mp4 (43.5s) + poster; anteprime Brevo /media/brevo/{slug}-anteprima.jpg. Script: scripts/promo_video (recorder.py, rec_eventi/rec_staff/rec_sponsor.py; dati creati durante la registrazione rimossi).
- backend/promo_materials.py: collezioni promo_materials (5 raccolte, seed idempotente) e promo_material_versions; API SA /api/promo-materials (list, html?base, PUT con snapshot, status bozza|pubblicato, versions, restore senza cambiare stato); pubbliche /api/public/promo[/slug] solo pubblicati (SA vede bozze). Newsletter HTML generata (tabelle, CSS inline, 600px, VML Outlook, {{ unsubscribe }} Brevo, nessun prezzo); html_override senza JS.
- UI: Email & Brevo → Materiali promozionali (components/promo/*); /video/:slug dinamico con link a ricaricamento completo verso tutti i video pubblicati.
- I 3 nuovi materiali sono in BOZZA: il Super Admin li approva con «Approva e pubblica».
- Test: iteration_165 (backend 25/25; fix anteprima email immagini).



## Campagna Reels verticali (2026-11-15) — NON pubblicato
- Email & Brevo → tab «Video promozionali»: «CAMPAGNA CRMEVENT – PRESENTAZIONE PIATTAFORMA» con 7 video 1080×1920 H.264 (presentazione-45 ≈44s + eventi/staff/sponsor/planner/map/organizzazione-15 ≈15s), ciascuno con MP4 con musica, MP4 senza musica, copertina JPG, descrizione e hashtag Instagram, stato/data pubblicazione, link Instagram/Facebook/YouTube.
- Progetto di montaggio: backend/promo_reels.py (timeline in db.promo_reels, versioni in db.promo_reel_versions), renderer backend/promo_reels_render.py (PIL + ffmpeg), elementi originali in backend/promo_reels/assets (schermate reali org Demo, clip, logo, font); musica eventmap_assets/music. Rigenera = nuova versione su storage, le precedenti restano.
- v1 statiche in frontend/public/media/reels (23 MB) + backend/promo_reels/v1_manifest.json; script scripts/promo_video/capture_reels.py e render_reels_v1.py.
- Test: testing agent (backend 18/19 → corretti 500 su durata non numerica, rigenerazioni bloccate dopo riavvio; fix progress callback e tab). Aperti: dialog progetto poco leggibile su mobile, guard 409 non atomico.

## Event Planner contatore planimetrie + rinomina menu (2026-11-15)
- AddonHub (Event Planner): riquadro «Planimetrie · Create X · Progetti Y» al posto di «Evento aggiuntivo» (X = planimetrie non archiviate dell'org, Y = eventi con almeno una planimetria; da /api/addons/planner campi planimetrie/planner_events, ricalcolati a ogni apertura).
- Menu e titolo «Email & Brevo» → «Marketing» (URL /marketing/brevo, permessi e schede invariati).


## Schermata di caricamento pulita (2026-11-16)
- Causa del testo visibile al caricamento: il blocco SEO dentro <div id="root"> di public/index.html (reso senza stile dopo la rimozione dello stile inline) restava visibile finché React non montava.
- Fix: #root contiene solo #boot (sfondo bianco, logo centrato, spinner; compare dopo 150 ms, sparisce al primo render React); il testo SEO è in <noscript> (letto dai motori di ricerca, mai mostrato con JS attivo). Unico file: frontend/public/index.html.


## Ottimizzazione per motori di ricerca AI (2026-11-17) — NON pubblicato
- Audit: robots ok e nessun blocco bot (OAI-SearchBot, GPTBot, Googlebot, Bingbot, Perplexity, Claude = 200); canonical unico verso home su tutte le pagine; sitemap con 4 URL; www senza redirect; contenuti solo via JS.
- Fatto: 10 pagine SEO (frontend/src/seo/seoPages.json → pages/SeoPage.jsx): /funzionalita/{eventi,staff-volontari,sponsor-partner,event-planner,event-map}, /organizzatori/{gare-podistiche-maratone,trail-corse-montagna,triathlon,ciclismo-granfondo}, /faq (12 domande). useHead (seo/head.js): title/description/canonical/og + JSON-LD Organization, SoftwareApplication, BreadcrumbList, FAQPage. Footer con link interni.
- postbuild.js: HTML statico per ogni pagina pubblica (contenuto leggibile senza JS dietro overlay #boot) + sitemap 17 URL + .gz. robots.txt aggiornato.
- Attribuzione: lib/attribution.js (referrer/utm, AI = chatgpt/perplexity/gemini/copilot/claude, solo con consenso analitico, una visita per visitatore al giorno) → POST /api/public/visit (db.web_visits); organizations.attribution alla registrazione; evento GA4 ai_assistant_visit. Report SA: GET /api/platform/ai-traffic, tab Marketing «Assistenti AI».
- Da fare su Aruba: memory/seo_nginx_ga4.md (redirect www, try_files $uri/index.html, gzip; gruppo canali GA4).

## Event Map: nuovo layout titolo/logo (2026-11-17)
- eventmap_render.py: fascia iniziale compatta semitrasparente in alto (area sicura: 5,5% altezza nei verticali, 32U negli altri) con logo evento a sinistra, titolo adattivo (56→34U, max 2 righe) e sottotitolo · data; la fascia scompare dopo l'apertura, il logo resta fisso nella stessa posizione fino alla fine; rimossa la scheda finale con titolo. Logo più contenuto (LOGO_BOX ridotto). Solo nuove generazioni/rigenerazioni; video esistenti invariati.
- Script di verifica: scripts/promo_video/em_layout_check.py.


## Control Room — Fase 1 (2026-11-17) — NON pubblicato
- backend/controlroom.py: servizio Marketplace «control-room» (119 € + IVA per evento, price_type per_event, nessuna inclusione nei piani); db.controlroom_purchases (pending/active/expired/failed/duplicate_paid/refunded); POST /api/controlroom/events/{eid}/checkout (solo admin, dati fatturazione, Stripe payment, riga «CONTROL ROOM — 119,00 € / EVENTO», descrizione evento, tax rate, fattura Stripe, adaptive pricing off); attivazione solo con sessione complete+paid (webhook o /confirmation), idempotente; rimborso via charge.refunded; require_active(org, evento) per le fasi successive; /api/platform/controlroom/purchases (SA); cascade eliminazione org.
- Frontend: voce menu «Control Room» sotto Staff / Volontari; /control-room (selezione evento, presentazione + ATTIVA CONTROL ROOM, stato attivo con segnaposto dashboard); card Marketplace; scheda nella griglia funzionalità della home (senza prezzo) → /funzionalita/control-room (pagina pubblica SEO senza prezzo).
- Test: iteration_167 (14 test backend + UI; corretto dal tester tax_code/managed_payments; poi corretti pulsante dopo annullamento, errore 500 su sessione non valida, cascade, fattura).
- Prossime fasi: 2 dashboard/mappa/risorse/postazioni, 3 interventi/assegnazioni/comunicazioni/mobile, 4 GPS/diario/report, 5 test completi.

- Test: iteration_166 (backend 10/10, frontend ok; corretti tab AI, spinner, scroll-to-top, revoca consenso, dedup visite).


## Control Room — Fase 2 (2026-11-17) — NON pubblicato
- backend/controlroom_ops.py (agganciato da controlroom.build): API /api/controlroom/events/{event_id}/ops (stato completo, /rev, /route, /settings, /staff, CRUD generico sectors|posts|resources|interventions, posts/{id}/position + duplicate, resources/from-staff, resources/{id}/presence|status). Collezioni cr_settings/cr_sectors/cr_posts/cr_resources/cr_interventions/cr_log (in cascade org). Acquisto attivo obbligatorio (402), isolamento org/evento, view = eventi|staff view, modifica = staff edit, telefoni solo con staff|anagrafiche view; version per concorrenza (409); cr_log autore/data; GPS solo modello (device, stato, ultima posizione mai simulata); PUT con merge.
- permissions.py: ROUTE_RULES "/controlroom/events/{event_id}/ops" = "*" (controlli nel modulo, nessun gating piano). Endpoint Fase 1 ora usano require_org_member (X-Org-Id).
- Frontend components/controlroom/*: TopBar (evento, data, orologio, stato, responsabile, NUOVO INTERVENTO, 8 KPI), OpsMap (MapLibre MapTiler con ripiego OSM, GPX, partenza/arrivo, km, settori evidenziabili, postazioni trascinabili, mezzi, interventi), filtri a chip, SidePanel richiudibile (Risorse/Postazioni/Settori/Interventi/Avvisi), schede dettaglio, import da Staff/Volontari, impostazioni con categorie personalizzabili, polling 5 s + banner connessione persa, schermo intero via portal.
- Categorie postazioni: 12 iniziali + Vigili del Fuoco e Chiusura stradale (richieste dalla mappa).
- Test: iteration_168 (15+14 backend, UI) → 6 correzioni → iteration_169 39/39, UI ok. Dati test TEST_CR rimossi; ricrearli con backend/scripts/seed_cr_test.py.
- Prossime fasi: 3 interventi completi/assegnazioni/notifiche/accesso mobile e check-in operatori; 4 GPS reale/diario/report PDF-Excel; 5 test completi.



## Control Room — Fase 3 (2026-11-17) — NON pubblicato
- Scelte utente: invito operatori senza account = link personale + QR condiviso manualmente (nessun invio automatico); segnale acustico critici disattivato di default (toggle per browser).
- backend/controlroom_itv.py (agganciato da controlroom_ops.attach): interventi con codice atomico INT-001 (cr_counters), 11 tipologie configurabili (itv_types in cr_settings), priorità bassa/media/alta/critica, flusso stati con history, annullo con motivo, riapertura/forzatura solo responsabile con motivo/nota, chiusura solo responsabile, orari server; posizione (coordinate/postazione/settore/km/riferimento, da_confermare, postazione più vicina ≤1,5 km); assegnazioni NON CONFERMATA→CONFERMATA (app o via radio)/RIFIUTATA/REVOCATA/COMPLETATA, risorsa impegnata (configurabile), mezzi enti esterni con autorizzazione + conferma accordo, sovrapposizioni; allegati foto privati (magic bytes, max 8 MB); note sanitarie separate solo responsabile; comunicazioni (operatore/squadra/settore/coordinatori/tutti) con consegna/lettura reali; notifiche con non lette; diario operativo + export CSV; ruoli CR per evento (cr_roles: responsabile/coordinatore con settori/visualizzatore; admin = responsabile); inviti mobile (token hash, scadenza, revoca, ruolo operatore/coordinatore, priorità opzionale).
- API mobile pubblica /api/cr-mobile/{token}: home, checkin, reports (client_id idempotente), azioni con avanzamento lineare, foto, messaggi.
- Frontend: viste Operativa/Interventi (tabella/schede, filtri, ordinamento)/Comunicazioni/Diario; banner + flash critici; campanella; "Intervento qui" sulla mappa; ItvDetail; Ruoli e accessi con QR; pagina operatore /cr/op/:token.
- Test: iteration_170 (21/21 + UI) → correzioni → iteration_171 (fix verificati) → ultimo fix 409 su intervento chiuso verificato con pytest. Dati TEST_CR rimossi (seed: backend/scripts/seed_cr_test.py).
- Prossime fasi: 4 GPS reale, report PDF/Excel, statistiche; 5 test completi.


## Event Planner — verifica qualità Satellite (2026-11-17)
- Diagnosi: lo stile MapTiler "hybrid" usa satellite-v2 (tiles.json maxzoom 22, tile 512 px) → configurazione corretta. A Milano centro oltre z19 i tile MapTiler sono riscalati (dettaglio reale assente); Esri World Imagery z19 molto più nitido.
- Scelta utente: restare solo su MapTiler → nessuna modifica al codice.

## Control Room — Fase 4 (2026-11-17) — NON pubblicato
- Scelte utente: 4 priorità mantenute + semaforo (bassa=Verde, media=Giallo, alta/critica=Rosso); voce menu sempre visibile.
- 12 KPI dashboard; banner rosso alta+critica non risolte; anello stato postazioni sulla mappa; marker interventi colori semaforo e impilati.
- Diario: righe anche per postazioni/risorse/settori, filtri data/ora, categoria, priorità, operatore; più recente in alto; non cancellabile.
- backend/controlroom_report.py: /ops/report.pdf e /ops/report.xlsx (solo responsabile; logo evento se presente).
- Mobile operatore: MAPPA e contatti responsabili.
- Test: iteration_172 (16/16 + 74/74 regressione, UI ok) → correzioni minori verificate. Dati TEST_CR rimossi.
- Non fatto: import postazioni da Event Planner, uso Briefing in Control Room.


## Control Room: pagina di presentazione + video dimostrativo (2026-11-17)
- Scelta utente: GPS mostrato nel video come simulazione etichettata ("Simulazione dimostrativa GPS"); nella pagina la voce GPS è "disponibile prossimamente".
- ControlRoom.jsx: se nessun evento attivo o modulo disattivato → InfoPage di AddonHub (stesso componente di Event Planner) con video, testi, prezzo da backend (price_net), stato marketplace, CTA /marketplace?servizio=control-room (nascosta se disattivato). Con almeno un evento attivo → dashboard operativa invariata.
- Video: scripts/cr_video/seed.py (dati demo su Demo org/demo_evt_bcr: 3 settori, 6 postazioni, risorse, 1 intervento simulato) + record.py (Playwright, UI reale, badge "Dimostrazione · dati fittizi", schermata finale logo + www.crmevent.it) → /media/control-room-demo.mp4 (56s 1920x1080), poster, /media/brevo/control-room-anteprima.jpg. Concessione demo revocata (dati demo conservati).
- Marketing: promo material "control-room" (pubblicato, pagina /video/control-room); POST /api/promo-materials/{slug}/media (SA) + pulsanti "Sostituisci video/miniatura" in PromoCard; validazione estensioni/percorsi; versioni includono mp4/poster.
- Test: iteration_178 (tutto ok) + correzioni minori (validazione media, CTA nascosta se disattivato, anteprima email brandizzata).


## Staff e Volontari: maschera unica e provenienza (2026-11-17)
- Scelta utente: Ruolo Staff/Volontario per ogni evento (come prima).
- PersonMask.jsx: stessa maschera per matita, "Aggiungi Staff", "Aggiungi Volontario" (A anagrafica completa, B provenienza + preferenze dai link, C eventi con evento ricercabile, ruolo, preferenza, team, mansione; Aggiungi evento/rimuovi; conferma modifiche non salvate; retry senza doppioni).
- Persons.jsx: colonne Cognome, Nome, Cellulare, Ruolo, Preferenza, Team, Mansione, Evento, Azioni (matita ultima); rimossi dialog ruoli dalla cella e pulsanti inline preferenza/mansione; "N associazioni" senza filtro evento; filtri team, mansione, provenienza; assegnazioni filtrate per scheda.
- Backend: persons.provenienza {tipo manuale|link_disponibilita, at, by/evento_id/link_code} impostata solo dal sistema (crud, quick-add, staff-candidates, link pubblico); storici = non_determinata; Presence.preferenza; persons-enriched espone assegnazioni + provenienza_tipo; _assert_refs_in_org su crud (evento/persona/team della stessa org); 409 duplicato persona+evento+ruolo su POST e PUT.
- Test: iteration_176/177 (tutti i flussi ok).


## Menu: rimossa voce laterale Profilo & Account (2026-11-17)
- Gruppo "Account" eliminato dal menu laterale; /profilo resta raggiungibile dal menu utente in alto a destra (desktop e mobile). Utenti e Permessi invariato.


## Moduli e Attivazioni come 4ª scheda di Piattaforma CRMEvent (2026-11-17)
- Platform.jsx: SEZIONI + "moduli" → <ModulesAdmin embedded /> (stesso componente; parametri org/tab mantengono sezione=moduli). Voce laterale rimossa; /piattaforma/moduli e /piattaforma/event-planner-map reindirizzano alla scheda.


## Menu: "Organizzatori" → "Lead organizzatori" (2026-11-17)
- La voce di Marketing & Admin era la ricerca lead (LeadFinder), non un duplicato di Organizzazioni: su richiesta utente solo rinominata. URL /marketing/organizzatori invariato.


## Attivazione gratuita Marketplace: Control Room aggiunto, Planimetrie & Mappe ritirato (2026-11-17)
- Finestra esistente "Attivazione gratuita" (Piattaforma → Marketplace → Acquisti): Control Room dopo Event Map; scelto Control Room compare il campo Evento (singolo o "Tutti gli eventi attuali"). Backend marketplace admin_grant → modules_hub.grant_cr (controlroom_purchases source superadmin, 0 €, audit), errore se già attiva.
- Planimetrie & Mappe: seed rimosso, servizio marcato retired/visible=False (migrazione retire_maps_v1), escluso da catalogo admin/org e dalla concessione; nessun dato cancellato.
- Verifica: curl (accesso solo all'org scelta, altre org invariate, doppia concessione bloccata) + screenshot del dialogo. Concessioni di prova rimosse.


## Duplica evento (2026-11-17)
- Non era mai stato implementato (era in coda). Ora: Eventi → Azioni (Altre su desktop / Azioni su mobile) → "Duplica evento".
- backend/event_duplicate.py: POST /api/events/{id}/duplicate {nome, edizione, data_inizio, copy_maps, copy_teams, copy_activities, copy_planner}. Copia configurazione evento (date spostate dello stesso intervallo, stato pianificato, senza entitlement/homepage_logo), percorsi/mappe, team senza responsabile, attività "da fare" senza persone, opzionalmente progetti Event Planner + distinta materiali. Mai: staff/turni, iscritti, sponsor, ospitalità, pagamenti, video/tracce Event Map, crediti/attivazioni, pipeline. Rollback in caso di errore; org attiva, permessi e limiti piano rispettati; audit event_duplicated.
- Frontend: DuplicateEventDialog.jsx; lista ricaricata dopo la duplicazione. Nessuna pagina dettaglio evento esiste nell'app.
- Test: iteration_175 (backend 7/8 + UI desktop/mobile) + fix data non valida (400) e copia distinta materiali.


## Marketing → Home Page e carosello loghi eventi (2026-11-17)
- Scelte utente: la pubblicazione la decide il Super Admin (non l'organizzatore); in pubblico solo il logo (nome evento come alt/title).
- Voce "Event Planner in homepage" rimossa; nuova /marketing/home-page (solo SA) con tab "Sezioni homepage" (PlannerDemoAdmin: visibilità video + statistiche invariate) e "Carosello loghi eventi". Vecchio URL → redirect.
- backend/homepage.py: GET /public/home-carousel, GET /public/home-logos/{id}.webp (miniatura webp ottimizzata, cache Mongo homepage_logo_cache per file, immutable + ?v=hash del file), GET/PUT /homepage/settings (titolo, mostra/nascondi, auto_new = pubblica automaticamente i nuovi eventi creati dopo l'attivazione), GET /homepage/logos, GET /homepage/logos/{id}/thumb.webp (SA), POST /homepage/logos/{id} {approved|excluded|null}. Stato salvato in events.homepage_logo; approvazione legata al file: se il logo cambia l'evento torna "Non pubblicato". Solo loghi caricati su CRMEvent (png/jpg/webp/gif); esterni/SVG/corrotti non pubblicabili. Ordinamento casefold + id.
- Frontend: EventLogosCarousel.jsx (scorrimento automatico, pausa su interazione, swipe, frecce desktop, riduzione movimento, nessuna duplicazione se pochi loghi) tra PlannerDemoSection ed EventMapSection; HomePageAdmin.jsx con anteprima desktop/smartphone, tabella con ricerca/filtri, Pubblica/Escludi.
- Test: iteration_174 + correzioni (500 su immagini non leggibili → 404, anteprima protetta SA, riapprovazione al cambio logo) verificate via curl.


## Moduli e Attivazioni centralizzato in Dashboard piattaforma (2026-11-17)
- Gruppo SA rinominato "Dashboard piattaforma": Dashboard, Organizzazioni (/piattaforma?sezione=organizzazioni), Moduli e Attivazioni (/piattaforma/moduli), poi le voci esistenti. Voce rimossa dal gruppo Organizzazione per il SA; l'Admin Organizzazione mantiene la consultazione in /organizzazione/moduli.
- Nuova pagina ModulesAdmin.jsx: tabella di tutte le organizzazioni (GET /api/platform/modules/orgs, solo SA) con ricerca e filtro per modulo/disattivati; "Gestisci" apre OrgModulesAdmin (stesso componente della scheda organizzazione, nessuna logica duplicata); tab "Configurazione globale" (ConfigCard). /piattaforma/event-planner-map → redirect a ?tab=config. Rimossi il vecchio dialog e la tabella di AddonAdmin.
- Verifica: curl (17 org, 401 senza login) + screenshot desktop/mobile (voci attive corrette).


## Menu: Marketing & Admin in fondo (2026-11-17)
- Layout.jsx: per il Super Admin il gruppo Marketing & Admin è ora l'ultimo, dopo Amministrazione piattaforma. Voci interne, URL e permessi invariati. Ordine verificato nella pagina su desktop e smartphone.


## Riorganizzazione menu · Moduli e Attivazioni (2026-11-17)
- Scelte utente: abbonamento/fatturazione restano in Account; moduli non attivi visibili con lucchetto (Event Planner, Event Map, Control Room); Marketing & Admin solo Super Admin.
- Menu: principale (Dashboard, Azioni rapide, Eventi, Staff/Volontari, Sponsor & Partner, Aziende, Ospitalità, Iscritti, Marketplace) → gruppo Event Planner & Event Map → gruppo Control Room → Organizzazione (Moduli e Attivazioni, Utenti e Permessi, Impostazioni; solo admin) → Account → [SA] Marketing & Admin (+ Fatturazione e integrazioni /marketing/admin) → [SA] Amministrazione piattaforma (voce "Moduli e Attivazioni" = config globale /piattaforma/event-planner-map).
- backend/modules_hub.py: GET /org/modules (admin org, sola lettura), GET /org/modules/access (lucchetti menu), GET /platform/orgs/{id}/modules (+storico audit), POST .../modules/{key}/state (disattiva/riattiva senza cancellare dati: organizations.modules_disabled), POST .../modules/controlroom/grant e /{pid}/revoke (concessione gratuita per evento, 0 €, nessuno Stripe). Enforcement: addons.is_covered/activate/checkout e controlroom.is_active/status/checkout rispettano modules_disabled.
- Frontend: OrgDetail tab "Moduli e Attivazioni" (OrgModulesAdmin), /organizzazione/moduli e /organizzazione/utenti (OrgHub), Profilo senza tab Utenti (redirect), Brevo + Fatture in Cloud spostati da /piattaforma a /marketing/admin (OAuth FIC ?fic= inoltrato), AddonHub avviso modulo disattivato.
- Test: iteration_173 (11/11 backend, UI SA/org admin/mobile) + fix dei 2 problemi minori (activate/checkout su modulo disattivato, avviso AddonHub) verificati via curl.


## Control Room — Importazione postazioni da Event Planner (2026-11-17) — NON pubblicato
- backend/controlroom_planner.py: GET /ops/planner (progetti non archiviati dell'evento, punti e strutture con centro; linee escluse; categoria suggerita da nome libreria; persone collegate; già importata) e POST /ops/planner/import (solo responsabile; collega planner_project_id/planner_feature_id → nessun doppione; km dal GPX solo entro 500 m; opzionale assegnazione persone dai turni Event Planner come risorse Staff; opzionale aggiornamento posizione delle già importate).
- Frontend: pulsante "Importa da Event Planner" nella scheda Postazioni + PlannerImport.jsx.
- Verifica: curl (import, re-import senza doppioni, km, persona+turno, isolamento org B, collaboratore 403) + screenshot dialogo. Testing agent non eseguito. Dati TEST_CR rimossi.

## In coda
- Duplica evento (richiesta utente, da avviare).

## Staff/Volontari: anagrafica unica, Da classificare, luogo di nascita, età, indirizzo Google (2026-11-17)
- Rimossa la scheda "Disponibilità ricevute" (AvailabilityDialog ora solo link pubblico + rimando a Staff/Volontari → Da classificare). Dati availabilities conservati.
- backend/anagrafica.py: ensure_link → link staff categoria "da_classificare" (origine link_disponibilita, preferenza, availability_id) per persona+evento, idempotente; migrazione una tantum all'avvio (schema_meta avail_to_staff_v1, 5 link creati in preview).
- Luogo di nascita: archivio codici catastali (backend/data/catastali.json da python-codicefiscale: comuni storici/soppressi + stati esteri), GET /api/anagrafica/cf-lookup (scelta storica in base alla data di nascita); compilato anche dal modulo pubblico.
- Età calcolata (calcAge) in maschera e dettaglio, mai salvata.
- Indirizzo: rimandata l'integrazione Google Maps per scelta dell'utente; campo di ricerca rimosso dalla maschera, indirizzo/CAP/località/provincia/regione/nazione solo manuali. Endpoint backend /api/anagrafica/places/* restano inattivi senza GOOGLE_MAPS_API_KEY. MapTiler (Event Planner/Event Map) invariato.
- PersonMask: niente LinkedIn/Foto (dati storici intatti), opzione Ruolo "Da classificare", disponibilità giorni/orari per evento; tab Da classificare con contatore.
- Test: iteration_179 (backend 8/8, frontend ok; corretto doppio confirm, CF check-char, aggiornamento preferenza su link da classificare).
- Nota: le email di conferma Brevo erano attivate dalla vecchia scheda; ora non c'è più un pulsante di conferma dedicato.


## Staff/Volontari Taglia+Note, menu a tendina centralizzati, menu profilo (2026-11-17)
- Maschera unica (PersonMask) da riga, matita, Aggiungi Staff/Volontario; niente Qualifica/LinkedIn/Foto; Taglia (lista "taglie", + Aggiungi) e Note interne; colonne Cognome…Taglia…Azioni (matita → cestino ultimo, conferma con nome; DELETE persona con storico = archiviazione `archiviato`, esclusa da /persons, persons-enriched, /staff, ospitalità); filtro taglia.
- backend/option_lists.py: GET /api/settings/lists, POST /{key}/items (membri con permesso sezione), PUT /{key} (ordine/disattivati, 409 se si rimuove voce usata), POST /{key}/rename (aggiorna anche i record, arrayFilters). Settings doc org = unica fonte; `disattivati` per lista; Super Admin ?scope=platform su doc `__platform_defaults__` (default per nuove org). Liste: tipologie_evento, taglie, ruoli_staff, aree_operative, settori, tipi_azienda, livelli_sponsorship, esigenze_alimentari, tipologie_struttura, tipi_postazione (Event Planner), tipi_risorsa_persona (Control Room).
- Frontend: SettingSelect usa POST items; InlineAddOption per select nativi (mansione, postazione planner, risorsa CR, esigenze); useSettings filtra disattivati e si ricarica su evento `option-lists:changed`; Impostazioni → Gestione menu a tendina (OptionListsManager).
- Utenti e Permessi + Impostazioni spostati dal menu laterale al menu profilo (Profilo personale / Gestione organizzazione).
- Modulo pubblico: Taglia facoltativa (solo attive, validata), nessuna Nota.
- Test: iteration_180, 181 (backend 15/15, frontend 100%; Event Planner/Control Room verificati solo da codice perché bloccati per org di prova).
- Aperto: tipi_postazione conta/rinomina solo i turni creati dalle postazioni, non la tipologia salvata nelle postazioni senza persone.


## Rimossa voce Organizzazioni dal menu laterale (2026-11-18)
- Layout.jsx PLATFORM_NAV: eliminata la voce "Organizzazioni" (/piattaforma?sezione=organizzazioni); accesso solo da Dashboard piattaforma → scheda Organizzazioni. Dashboard resta evidenziata anche su /piattaforma/org/*.

## Team Ristoro dal link disponibilità (2026-11-18)
- Pubblico: preferenza contenente "ristoro" → menu Team Ristoro (team dell evento con area o nome "Ristoro"), obbligatorio se presenti, messaggio se assenti; ristoro_team_id validato e salvato in availabilities.
- ensure_link: team_id + ruolo (Mansione) = nome team, mansione_auto=true; su link esistente aggiorna solo se mansione_auto o Mansione vuota.
- PersonMask: cambio Team aggiorna Mansione se automatica; modifica manuale → mansione_auto=false. Rinomina team (PUT org-scoped) aggiorna Mansione dei link automatici.
- Test: iteration_183 + verifiche curl delle 2 correzioni.

## Assistente AI nascosto a Staff/Volontari + email Staff/Volontari con logo evento (2026-11-18)
- AI: VolunteerLayout senza SupportChat; Layout nasconde pulsante/chat per role staff/volunteer; /api/support/chat e /feedback → 403 per staff/volunteer.
- Email: email_utils.staff_event_email (logo evento via /api/public/event-logo/{id} o iniziali, nome+data evento, CTA, footer piccolo CRMEvent), oggetto "<Evento> – ...", mittente "<Evento> | CRMEvent" (from_name su tutti i provider, caratteri speciali rimossi). Invito: account già attivo (password presente) → nessun nuovo token, email "Sei stato associato" con link login; nuovo → attivazione. Evento: evento_id dell invito o il più recente della persona. Anteprima: GET /api/events/{id}/staff-email-preview, pulsanti nel dialog Raccolta disponibilità.
- Nota: la conferma disponibilità resta sul flusso Brevo esistente (template già con logo evento); il nuovo template "disponibilita" è usato solo in anteprima.
- Test: iteration_184 (backend 15/15, frontend ok; corretti logo footer e nome mittente).

## Modulo annuale Gestione Associazione Sportiva nel piano (2026-11-18)
- Scelte utente: solo piani annuali; prova/gratuito/manuale bloccati; prezzo e pagamenti pronti ma acquisto spento (servizio coming_soon, purchasable=false); scheda rinominata "Gestione Associazione Sportiva" (key gestione-societa), 99 euro/anno, billing_method plan_addon.
- backend/plan_addons.py: quote (formula giorni + anteprima Stripe create_preview), purchase (Subscription.modify aggiunge item alla sottoscrizione del piano, proration always_invoice, error_if_incomplete, blocco doppi acquisti e importo cambiato), renewal on/off (rimuove/ri-aggiunge item senza prorata; modulo attivo fino a current_period_end, poi expired), sync_from_event su customer.subscription.* (scadenza, past_due, canceled). Seed una tantum schema_meta plan_addon_asd_v1.
- subscriptions.py: _item ignora gli item plan_addon; cambio verso semestrale bloccato con modulo attivo.
- Frontend PlanAddonPanel nel dettaglio Marketplace; marketplace._public espone billing_method.
- Test: tests/e2e_plan_addon.py (Stripe test clock, prorata 6 mesi 49,64 euro, fattura unica, rinnovo con 2 item, pagamento fallito senza addebito, annullamento piano) + iteration_185.
- Per accendere l acquisto: Super Admin imposta il servizio disponibile/acquistabile quando il modulo sarà sviluppato.

## Copertura oraria: grafico ripristinato con suddivisione per Team (2026-11-23)
- Il grafico originale è di nuovo popolato e diviso per Team. In Copertura contano Staff e Volontari di ogni stato tranne rinunciato e non disponibile; il filtro «Solo stato Confermato» è facoltativo. Dettagli in CHANGELOG. Solo sviluppo: Aruba non ancora aggiornata.


## Collaboratori per evento e riattivazione account da Super Admin (2026-11-23)
- I Collaboratori vengono invitati dalla scheda evento e accedono solo agli eventi e alle sezioni autorizzate, con livello Nessuno, Visualizzazione o Modifica, più 4 permessi delicati.
- Il Super Admin gestisce lo stato dell'account e gli accessi per organizzazione ed evento (Attivo / Disattivato / Revocato / Invito in attesa). Una revoca non viene mai ripristinata in automatico.
- Dettagli in CHANGELOG. Solo sviluppo: Aruba non ancora aggiornata.
- Backlog: avviso «modifica permessi su tutti gli eventi» prima del salvataggio; stato revocato visibile anche nell'elenco eventi del dialog permessi dell'Admin Org.


## Regola definitiva dei ruoli (2026-11-23)
- UTENTE: accesso tramite link personale con codice di verifica alla sola visualizzazione degli eventi assegnati; nessun back-end (ruolo tecnico event_user, separato da Staff/Volontari).
- COLLABORATORE, AMMINISTRATORE (ruolo tecnico user), ORGANIZZATORE (admin_org) e SUPER ADMIN: login con credenziali al back-end, ciascuno con i propri permessi. I ruoli già salvati non vengono mai convertiti.
- In attesa di autorizzazione per il salvataggio su GitHub e la pubblicazione su Aruba.


## Staff/Volontari: turni rimossi, riepilogo conferme, email di accesso (2026-11-24)
- Turni rimossi da tutta l'interfaccia e dalle API (/shifts, /me/shifts, briefing, dashboard, scheda persona, Team, area personale, permessi, tutorial, testi). Event Planner: la postazione salva solo nome/tipologia/ruolo/Team, senza persone né orari. Control Room: nessun turno. Dati storici in db.shifts conservati; sezione permessi "turni" nascosta (HIDDEN_SECTIONS), voci guida archiviate.
- Scheda "Tutti" + contatori cliccabili Totale / Confermati / Da confermare / Non confermati (anche in Staff e Volontari). Raggruppamento: confermato | da_contattare, disponibilita_richiesta, disponibile, da_riconfermare | non_disponibile, rinunciato. I 7 stati salvati non cambiano.
- Stato email di accesso (Email da inviare / Email inviata / Accesso effettuato) + ultimo invio. persons-enriched: access_status, last_login_at, disponibilita.
- POST /api/person-invites/access-preview e /access-send: singolo, selezione, tutti i confermati non ancora invitati, reinvio; solo confermati; anteprima e riepilogo destinatari; un invio fallito non segna più la persona come invitata.
- Colonne: Nome e cognome, Staff/Volontario, Qualifica, Associazione di appartenenza, Team, Ruolo assegnato, Disponibilità, Stato conferma, Stato email di accesso, Cellulare, Preferenza, Taglia, Evento, Azioni. Frontend: components/AccessEmails.jsx.
- Test: iteration_214 (backend 16/16, frontend desktop+mobile). Non verificati: consegna reale dell'email (in anteprima il provider rifiuta l'invio), Event Planner e Control Room dopo la rimozione dei turni.
- Solo sviluppo: nessun salvataggio su GitHub, Aruba non aggiornata.

## Accordo di riservatezza (NDA) e documenti contrattuali (2026-12-03, solo sviluppo)
- Backend: `contracts.py` (stati, API, accettazione, archivio), `contracts_pdf.py` (ReportLab A4, filigrana BOZZA lato server), `contract_texts.py` (modello NDA 1.0). Agganci: `subscriptions.py` (checkbox al checkout + hook on_sync), `server.py` (router, `billing.legale_rappresentante`, `_contract_sub_kind`), `permissions.py` (regola /contracts), `email_utils.py` (allegati).
- Frontend: `components/contracts/*` (ContractTab, ContractPreview, ContractOrgSection, pdf.js), `pages/PlatformContracts.jsx`; modifiche a Profile, MySubscription, Account, Dashboard, OrgDetail, App, Layout.
- DB (solo aggiunte): contract_templates, contract_agreements (unico org+doc+versione), contract_intents, contract_counters, platform_settings (id fornitore | contracts), security_incidents, campo billing.legale_rappresentante.
- Stati calcolati dal server: BOZZA (prova, interne/test/demo, cessate senza accettazione) · DA ACCETTARE · ACCETTATO · ARCHIVIATO. Accetta solo admin_org (mai Super Admin, mai in sessione di assistenza). PDF definitivo generato una volta, salvato in archivio privato, verificato con SHA-256 a ogni lettura.
- Stato lasciato: funzione DISATTIVATA, modello NDA 1.0 in BOZZA, DPA senza testo, Fornitore precompilato dalle pagine legali (codice fiscale e PEC da inserire, non verificato).
- Attivazione: Super Admin › Documenti contrattuali › completare e verificare Dati del Fornitore › pubblicare la 1.0 › Attiva.
- Test: `backend/tests/nda_seed.py` (68/68), iteration_215 (UI desktop+mobile). Non verificati: pagamento Stripe reale end-to-end (sessione TEST creata, conferma simulata), consegna reale dell'email con allegato.
- Aperti prima della produzione: testo DPA, verifica contratti fornitori AI, tempi di conservazione IP/user-agent, regola fatturazione P.IVA obbligatoria per «Azienda/Ente» (ASD con solo CF).

## Menu utente: Il mio profilo / Account & Sicurezza / Il mio abbonamento (2026-12-03, solo sviluppo)
- Causa duplicazione: entrambe le voci aprivano `/profilo` (stessa linguetta; ancora `#sicurezza` inesistente).
- `/profilo` (Profile.jsx): solo dati personali in sola lettura (nome, email, telefono) + Google Calendar. `/account-sicurezza` (AccountSecurity.jsx): Dati dell'organizzazione (sola lettura da billing, link a modifica), Sicurezza (password), NDA, DPA. `/abbonamento` (SubscriptionPage.jsx): sezione abbonamento invariata + Servizi aggiuntivi.
- Vecchi link (`/profilo?tab=abbonamento|crediti|servizi|nda|dpa`, `/account`) reindirizzati mantenendo i parametri. `public_user` ora espone `telefono`.
- NDA lasciato: modello 1.0 in bozza, funzione disattivata (la pubblica il titolare dal Super Admin).

## Ospitalità: camere, occupanti e date individuali (2026-12-06, solo sviluppo)
- Fonte unica: `lodgings` (un pernottamento per persona con le proprie date). Camera = struttura + numero camera (o `camera_ref` se senza numero). `occupanti` salvato contiene solo gli esterni; gli occupanti-persona sono ricavati dalla camera.
- `backend/hospitality_rooms.py`: after_save su POST/PUT /lodgings e bulk (crea/collega il pernottamento degli occupanti, senza date; attiva servizio ospitalità; mai pasti), `/api/hospitality/rooms/{dates,add,move,unlink}`, `/api/events/{id}/hospitality/sync-preview|sync-apply` (dati pregressi: riepilogo, conferma, discordanti mai modificati). Validazione partenza > arrivo. Capienza per notte (singola 1, doppia 2, tripla 3; multipla non verificata).
- Frontend: `components/hospitality/RoomsPanel.jsx` (linguetta «Camere» + avviso di sincronizzazione) in `Hospitality.jsx`; etichette Arrivo/Partenza, notti e «Date da completare» nella scheda persona.
- Test: `backend/tests/hosp_seed.py` (31/31) + verifica visiva desktop/mobile. Testing agent non eseguito. Aruba non toccata.

## Ospitalità: completamento (2026-12-06, solo sviluppo)
- Camere multiple: `lodgings.posti_letto` (stesso valore su tutta la camera), `PUT /api/hospitality/rooms/capacity`, campo anche nel modulo pernottamento; capienza per notte come le altre tipologie.
- Date svuotabili anche dalla scheda persona (PUT /lodgings accetta check_in/check_out vuoti).
- «Briefing individuale» = pagina evento dell'Area personale (`/evento/:id`, «La mia ospitalità»): struttura, indirizzo, camera, tipologia, nomi altri occupanti (senza date), arrivo, partenza, notti, sempre live. Nessun link pubblico (scelta utente). Versioni pubblicate del Briefing evento = fotografie statiche (scelta utente).
- Briefing evento: notti per ospite; gli esterni non ereditano più le date del titolare.
- Nuovo: `GET /api/events/{id}/hospitality/export?format=xlsx|pdf` (`backend/hospitality_export.py`), pulsanti nella linguetta «Camere». Riepiloghi: occupanti, camere, strutture, per notte.
- «1 notte / N notti» ovunque.
- Test: `tests/hosp_seed.py` 61/61, testing agent `test_reports/iteration_216.json` (nessun problema). Dati di prova rimossi. Nessun salvataggio GitHub, Aruba non toccata.

## Briefing percorsi, PWA e accesso da smartphone (2026-12-06, solo sviluppo)
- Percorsi (`event_maps`): nuovi campi `nel_briefing` (assente = inserito), `visibilita` (tutti|team) + `team_id`, `note` = note operative; modulo in `Events.jsx` (MapsDialog). GPX facoltativo, link Google Maps facoltativo.
- `components/routes/RouteCard.jsx`: scheda percorso con anteprima statica leggera (tile OpenStreetMap + tracciato SVG, P/A, waypoint), pulsanti Apri mappa (RouteMapDialog a schermo intero), Apri in Google Maps, Scarica GPX; in stampa QR + link (Google Maps se presente, altrimenti `/evento/:id?percorso=:mapId`, con login). Usata in Briefing.jsx e VolunteerEvent.jsx. Nessuna API Google (scelta utente).
- Backend: `_build_briefing` esclude `nel_briefing=false`; `/me/events/{id}` filtra per nel_briefing e Team.
- PWA: manifest (id/start_url `/app`, icone any 192/512 + `icon-maskable-512.png`), meta Apple; NESSUN service worker/cache offline (scelta utente); controllo nuova versione al rientro dopo 30 min in background (`index.js`, solo build di produzione).
- `components/InstallHint.jsx` («Aggiungi CRMEvent alla schermata Home») in Login, VolunteerLayout, MyEvents, Briefing.
- Login: autocomplete username/current-password, «Mantieni l'accesso» (`remember`: 30 giorni; altrimenti cookie di sessione). Google login invariato (7 giorni).
- Test: `tests/routes_seed.py` 21/21, `tests/hosp_seed.py` 61/61, testing agent `iteration_217.json` (nessun problema). Non provato su dispositivi reali. Ruoli Collaboratore/Amministratore e link personale event_user non provati in questa iterazione (codice non toccato).

## Accesso permanente Utenti, link generico, logo mail (2026-12-06, solo sviluppo)
- `/accesso` = Login.jsx variante `portal` (stessa pagina, senza Google/registrazione). «Primo accesso»: `POST /api/auth/first-access` (risposta sempre neutra; solo account già autorizzati senza password → link `/attiva?token` 24h; con password → mail di reset; throttle 2 min).
- Multi-organizzazione: `_portal_links(user)` = anagrafica collegata + stessa email in altre org con `last_invite_at` e non `accesso_disabilitato`. Usato da `/me/events*` e download file. `_do_person_invite` non sposta più l'account su un'altra org. `PUT /persons/{id}/access` revoca solo la propria org; account inattivo quando non resta alcun accesso.
- Area personale: gruppi In corso / Prossimi / Conclusi; titoli Partecipazione, Incarico, Data evento (con date), Ospitalità, Team. Date dei pasti nella pagina NON rimosse (in attesa di conferma utente).
- `components/access/CopyAccessLink.jsx` in Staff/Volontari e Briefing (nessun invio automatico).
- Logo mail: causa = `<img>` puntava a `crmevent.it/api/...` (il sito non serve le API → HTML). Ora `BACKEND_PUBLIC_URL/api/public/event-logo/{id}.png` sempre PNG; logo assente/non leggibile → nessuna immagine. Vale anche per le mail disponibilità. Testo + link generico (`ACCESS_URL = APP_URL/accesso`) in mail Staff/Volontari e mail link Utente.
- `send_email` non invia mai a @example.com/.org/.net.
- Test: `tests/access_seed.py` 30/30, hosp 61/61, routes 21/21, testing agent `iteration_218.json`. Invio reale di prova NON eseguito (manca indirizzo di test). SVG come logo non convertibile (iniziali).

## Briefing generale + PDF professionale (2026-12-06, solo sviluppo)
- La pagina `/eventi/:id/briefing` è ora il Briefing generale (editor + anteprima). Riepilogo interno, Storico versioni e Presentazione non più raggiungibili da UI (scelta utente; API `briefing-live`/`briefing-versions` ancora presenti nel backend, usate dai test).
- `backend/briefing_general.py`: `general()` legge live evento, team, percorsi (nel_briefing + visibilità tutti), strutture dei pernottamenti, luoghi pranzo/cena dai pasti (senza persone); `briefing_settings` (1 doc per evento: sezioni, testi, operative ordinabili, contatti). Endpoint `/api/events/{id}/general-briefing` (+ `/settings`, `/pdf`), `/api/me/events/{id}/general-briefing` (+ `/pdf`) solo assegnati.
- `backend/briefing_pdf.py`: reportlab A4, flusso senza interruzioni forzate, header compatto pag. 2+, footer «Pagina X di Y · Powered by CRMEvent», QR vettoriali, mappe OSM statiche (`map_png`), colore d'accento dal logo.
- Team: nuovi campi `vice_ids`, `mostra_telefono` (default spento), modificabili dall'editor del Briefing.
- Frontend: `pages/Briefing.jsx` (riscritta), `components/briefing/GeneralBriefingView.jsx`, `pages/VolunteerBriefing.jsx` (`/evento/:id/briefing`, login richiesto, redirect `/accesso?next=`).
- PDF di prova per il cliente in `frontend/public/briefing-prova/briefing_{A..D}.pdf` (DATI FINTI: rimuovere prima della pubblicazione).
- Test: `tests/briefing_seed.py` 20/20, testing agent `iteration_219.json` (132/132 complessivi, nessun problema). Utenti con solo link personale (event_user) non vedono il Briefing generale online (non richiesto).

## Doppio incarico Team/Mansione (2026-12-06, solo sviluppo)
- Dati: `staff` resta 1 doc per persona+evento = incarico principale (team_id, ruolo) + nuovi `orari` [{data,dalle,alle}] e `incarichi_extra` [{id,team_id,ruolo,note,orari}] (UI: max 1 extra; dati: fino a 5). Nessuna migrazione. `backend/incarichi.py` (clean, all_of, team_ids, team_q, overlaps, outside_availability).
- Turni: inseriti dentro ogni incarico nella scheda persona (scelta utente; nessuna sezione Turni separata).
- API: `/api/staff/{id}/incarichi-check`, `/api/team-leaders?evento_id=`, `/api/me/events/{id}` → `incarichi`; `persons-enriched.assegnazioni` include righe virtuali `secondario` (id `link#n`, `parent_id`).
- Copertura (`coverage._load`): Team con turni conta solo nei turni; principale senza turni = disponibilità meno turni altri incarichi; secondario senza turni non conta; totale persona = 1. Excel: foglio «Incarichi» + Numero persone/incarichi.
- Frontend: PersonMask (OrariEditor, «+ Aggiungi secondo incarico»), Persons (celle con «(2° incarico)», filtri), TeamMembersDialog (expandLinks, badge principale/secondario), VolunteerEvent («Incarichi», schede per giornata).
- Mail Staff/Volontari: riquadro Incarico/Incarichi (anteprima con `person_id`). Nessun invio automatico.
- Test: `tests/incarichi_seed.py` 23/23, regressioni 132/132, testing agent `iteration_220.json` (1 difetto elenco già corretto e riverificato).
- Non coperto: Utenti con solo link personale (event_user: incarico testo libero), link Google Maps del luogo di ritrovo, PDF elenco Staff/Team non verificati nel contenuto.

## Mail link generico, disponibilità, visibilità Briefing, Colazione, duplicati (2026-12-06, solo sviluppo)
- Mail Staff/Volontari: pulsante «Accedi alla tua area personale» + link testuale = `ACCESS_URL` = `PUBLIC_SITE_URL/accesso` (default https://crmevent.it/accesso), nessun token; attivazione via «Primo accesso» (link temporaneo separato). Riquadro Incarico/Incarichi con `label` (Team · Mansione, una volta se uguali), turni solo se assegnati, «Disponibilità» (`_disponibilita_view`: giorno, Mattina/Pomeriggio, orari fascia) solo se manca qualche turno. «Orario da definire» eliminato ovunque.
- Area personale: stesse regole; `/me/events/{id}` → `disponibilita`, `briefing_visibile`; sezione «Briefing generale» solo se autorizzati.
- Briefing: `briefing_settings.published` (default false) + `audience {staff, volontari, team_ids, person_ids}`; `PUT /api/events/{id}/general-briefing/visibility`; `/me/.../general-briefing(/pdf)` 404 se non autorizzati (controllo server, effetto immediato); audit `briefing_published|suspended|audience_changed`. UI: `components/briefing/BriefingVisibility.jsx`.
- Colazione: nuova sezione (toggle + nota) come Pranzo/Cena. Duplicati strutture uniti solo in visualizzazione (`_same_place`/`_merge_place`: id, oppure nome normalizzato + via e primo civico; CAP ignorato); DB invariato.
- Test: `tests/vis_seed.py` 23/23; totale 178/178; testing agent `iteration_221.json` (nessun difetto; nota: spazio bianco moderato a fine pag. 1 del PDF di prova).
- PDF di prova in `frontend/public/briefing-prova/` (anche `briefing_colazione.pdf`): DATI FINTI, rimuovere prima della pubblicazione.
- In sospeso: invio reale di prova mail (manca indirizzo); mail senza sezioni ospitalità/pasti (scelta utente precedente).

## Completamento prima del salvataggio (2026-12-06, solo sviluppo)
- Mail partecipazione: sezioni «Pernottamento» (struttura, indirizzo, camera, arrivo, partenza, notti) e «Pasti» (Colazione/Pranzo/Cena, senza date) solo se assegnati; stesse regole di `servizio_ospitalita` dell'Area personale (`server._mail_ospitalita`, `email_utils._ospitalita_html`).
- Briefing: regola permessi `/events/{event_id}/general-briefing` → sezione `briefing`; pubblicazione/autorizzazioni solo Super Admin (X-Org-Id), Organizzatore, Amministratore (`user`) con sezione Briefing e solo sui propri eventi; Collaboratori 403.
- Link personale (`event_user`): Briefing visibile se la stessa email corrisponde a un'anagrafica dell'organizzazione autorizzata sull'evento (`briefing_general._viewer`); `/my-event-access` → `briefing_visibile`, `event_id`; pagina `/miei-eventi/:id/briefing`. Utente link senza anagrafica: non autorizzabile.
- PDF: `FitOr` (pasti affiancati se entrano, altrimenti a flusso). Lo spazio residuo a fine pagina resta al massimo l'altezza di un blocco indivisibile (titolo+prima riga / scheda).
- Test: `tests/final_seed.py` 24/24; totale 7 suite 202/202; testing agent `iteration_222.json` senza difetti. PDF di prova rimossi da `frontend/public`; dati hosptest rimossi (`final_seed.py clean`).
- Mail di prova inviata a manara.michele.pro@gmail.com (Resend 401 in sviluppo → inviata dal provider di riserva).

## Conteggio camere per identificativo + intestazioni area personale (2026-12-07, solo sviluppo)
- Causa: `server._compute_rooms` (rimosso) contava una camera per ogni pernottamento senza numero (univa solo stessa struttura+stesse date+occupanti in comune) → camere ≈ persone.
- Ora fonte unica `hospitality_rooms.room_stats(build_rooms)`: camera = struttura+numero oppure `camera_ref`; `etichetta` «Doppia 01» per camere senza numero (progressivo per struttura+tipologia, ordine di creazione, calcolato). Risposta `/events/{id}/hospitality` → `rooms {totali, singole, doppie, triple, altre, occupanti, posti_letto, per_giorno, per_struttura, senza_camera}`.
- Pernottamenti senza numero né `camera_ref`: NON contati, elencati in Camere («senza camera identificata») con scelta esplicita `POST /api/hospitality/rooms/new` o sposta in camera esistente. Nuovo pernottamento singolo (POST /lodgings) con struttura+tipologia senza numero → camera propria automatica; bulk/import/modifica no.
- Per giorno: 8 riquadri; posti disponibili = posti letto di tutte le camere dell'evento − occupati quella notte. Export: fogli Riepilogo e Per giorno, colonne tipologia in Strutture.
- Area personale: «I pasti», «Il team».
- Test: `tests/rooms_seed.py` 22/22; 8 suite 224/224; testing agent `iteration_223.json` (solo plurale «1 doppia», corretto).
- Maratona di Pisa/Villa Madrè: dati solo su Aruba, non verificabili in sviluppo; dopo la pubblicazione i pernottamenti senza identificativo compariranno come «senza camera identificata».

## Sezione Disponibilità nell'area personale (2026-12-07, solo sviluppo)
- Causa: blocco disponibilità reso dentro il ciclo per-giorno del layout a due incarichi (mai visibile con un solo incarico) + regola backend che lo nascondeva se tutti gli incarichi avevano turni.
- Ora `GET /me/events/{id}` → `disponibilita[{data, giorno, fasce, righe[{fascia, dalle, alle}]}]` sempre (`_disponibilita_view(..., sempre=True)`); `VolunteerEvent.jsx` Block «Disponibilità» (`vol-disponibilita`) dopo Incarico/Incarichi. Mail invariata (disponibilità solo se manca qualche turno).
- Test: `tests/disp_seed.py` 9/9; testing agent `iteration_224.json`.

## Area personale: logo, Google Calendar, Google Maps (2026-12-07, solo sviluppo)
- Logo evento in riquadro bianco (`vol-event-logo`), intestazione scura invariata.
- Google Calendar: il vecchio pulsante chiamava `/me/events/{id}/calendar-sync` (richiede account Google collegato via OAuth, che Staff/Volontari non hanno). Ora link diretto `calendar.google.com/calendar/render?action=TEMPLATE` (`gcalUrl` in VolunteerEvent.jsx): un solo turno → evento con orario; altrimenti giornata intera sulle date evento, turni elencati nei dettagli.
- Rimossi «Apri in Google Maps» da intestazione, Ospitalità e Pasti dell'area personale. RESTANO nelle schede «Percorsi e mappe» (RouteCard condiviso) in attesa di decisione utente.
- Verifica: solo schermate/self-test, testing agent non eseguito.

## Gantt collaborativo (ex Pipeline evento) (2026-12-07, solo sviluppo)
- Stessi dati della Pipeline: `pipeline_tasks` (+ `data_inizio`, `assignee_id` account, `parent_id`, `dipendenze`, `assigned_by/at`, `stato_at`; `responsabile_id` = «Staff di riferimento») e `pipeline_categories` = Fasi (+ `descrizione`, `colore`, `referente_id` account, `data_inizio/fine`, `archived`). Nuove collezioni: `gantt_settings` (stati, promemoria, notify_all, standard_phases), `gantt_history`, `gantt_messages`, `gantt_notifications`, `gantt_templates`, `gantt_reminders`.
- Backend `gantt.py` (router `/api/gantt/*`), autorizzazione unica `_ctx/_sees/_can`: Super Admin (X-Org-Id), Organizzatore, Amministratore (`user`) = accesso completo; Collaboratore solo con `permissions.gantt` {access, scope own|areas|all, areas (nomi fase minuscoli), create, edit, assign, status, comms, deadlines, phases, export} + limite eventi esistente; 404 per non visibile, 403 per azione negata; riletto a ogni richiesta. `PUT /gantt/collab-perms/{uid}` (accesso completo) e blocco `gantt` in `PUT /org/permissions`.
- Stati: chiavi fisse `da_fare` (iniziale) e `completata` (conclusivo), rinominabili; default Assegnato/Iniziato/In corso/Finito; passaggi consentiti limitano solo i Collaboratori.
- Gantt incluso per ogni evento: `_pipeline_hidden` sempre False, attivazione automatica a costo 0 (il servizio a crediti `event_pipeline_pro` resta in catalogo ma non viene più addebitato).
- Notifiche in-app + email (`_notify`, salta chi non vede più l'attività); campanella in `Layout.jsx` (solo chi ha accesso Gantt). Promemoria: cron `gantt-reminders` 07:30 (`.emergent/crons.yml`, `/api/cron/gantt-reminders`).
- Export `gantt_export.py`: xlsx, pdf kind gantt|aree|collaboratori.
- Frontend: `/gantt` (GanttOverview), `/eventi/:id/gantt` (EventGantt; alias `/eventi/:id/pipeline`), vecchia pagina in `/eventi/:id/gantt/strumenti`; `components/gantt/*`; `MyTasks` in Dashboard; `GanttPerms` in Permissions.jsx.
- Test: `tests/gantt_seed.py` 43/43; 10 suite 296/296; testing agent `iteration_225.json` senza difetti.
- Limiti noti: dipendenze mostrate come icona (niente frecce); eliminazione attività solo da «Strumenti»; chiavi stato iniziale/conclusivo non spostabili; promemoria dipendono dal cron della piattaforma (da verificare su Aruba); attività di fasi archiviate nel gruppo «Senza fase o fase archiviata».


## 2026-12-08 — Restyling Dashboard + Cronoprogramma (solo sviluppo)
- Dashboard `/app` con 6 widget (Riepilogo, Stato preparazione eventi, Stato attività, Cronoprogramma, Staff e volontari, Scadenze e follow-up), griglia 12 colonne, filtro multi-evento, personalizzazione salvata in DB per utente+organizzazione (`backend/dashboard.py`: GET `/api/home-dashboard`, PUT `/api/home-dashboard/prefs`).
- "Gantt" rinominato "Cronoprogramma" (restano le viste Gantt/Elenco/Kanban); voce laterale rimossa; link legacy `/gantt`, `/eventi/:id/gantt?attivita=`, `/eventi/:id/pipeline` reindirizzano alla Dashboard; pulsante Cronoprogramma negli eventi -> `/app?evento=<id>`.
- Cronoprogramma: trascinamento barre (centro/bordo sx/bordo dx) con storico e avvisi dipendenze, zoom annuale, marker evento/allestimento, tutto schermo (portal), "Dipende da" ricercabile con controllo anti-ciclo, referente ricercabile (Amministratori+Collaboratori), campo "Staff di riferimento" rimosso da UI/export (dati storici conservati), email attività con logo evento.
- Rimossi dalla Dashboard: Note e appunti, Da fare, Le mie attività (dati conservati).
- Organizzazione "Demo" (id b7f40862230441b9a0bedabefe8dab49) popolata con `backend/scripts/demo_dashboard_seed.py` (ripetibile, non distruttivo).
- Test: gantt_seed 56/56, regressioni hosp 61, access 30, incarichi 23, final 24, disp 9; testing agent iteration_226 senza bug.

### Da fare
- P1: creare/invitare i 10 Collaboratori Demo (demo.crevent+10..+19@gmail.com) uno a uno dopo conferma utente.
- P2: warning console (span dentro option in dev, Recharts width -1 al mount); stato "annullata" non previsto in questa fase.
- Nessun push GitHub / deploy Aruba senza autorizzazione esplicita.

## 2026-12-09 — Doppia modalità mobile: Area gestionale / Area personale (solo sviluppo)
- Account gestionali (Organizzatore, Amministratore, Collaboratore) assegnati come Staff/Volontario accedono all'area personale esistente con lo stesso account, senza logout.
- Collegamento account↔anagrafica: stessa email, solo nelle organizzazioni con membership attiva, mai per nome, escluse anagrafiche con accesso disabilitato (`_portal_links` in server.py). Nuovo GET `/api/me/area`.
- Selettore nel menu profilo solo su smartphone/PWA (`area-switch`), visibile solo con almeno un'assegnazione; «Torna al gestionale» in intestazione e barra in basso; modalità predefinita gestionale (sessionStorage `crm_area`, `frontend/src/lib/area.js`).
- Test: `tests/area_seed.py` 17/17, testing agent iteration_227 senza bug. Nota: l'account di test Amministratore (hosptest.limitato) è stato verificato solo via API perché l'interfaccia lo ferma su /completa-profilo (telefono mancante, comportamento preesistente).

## 2026-12-09 — Intestazione mobile: una sola campana + selettore sotto l'intestazione (solo sviluppo)
- Campana unica (`notifications-button`): contatore = notifiche attività + Novità non lette; nel menu la riga «Novità CRMEvent» apre /novita.
- Selettore «Gestionale / Area personale» (`components/AreaSwitch.jsx`) direttamente sotto l'intestazione su smartphone/PWA/tablet, visibile in entrambe le modalità; rimosso dal menu profilo.
- Esteso al Super Admin: solo per l'organizzazione attiva (header X-Org-Id → `area_org` in get_current_user, validato in `_portal_links`).
- Causa della mancata visualizzazione precedente: selettore dentro il menu profilo, Super Admin escluso, e nessuna anagrafica con l'email del Super Admin assegnata a un evento nel DB di sviluppo (creata solo nell'org di test dal seed `area_seed.py`).
- Test: area_seed 20/20, testing agent iteration_228 senza bug.

## 2026-12-09 — Gestione collettiva dei gruppi di volontari (solo sviluppo)
- Estensione dei Gruppi di appartenenza esistenti: scheda collettiva per evento in `volunteer_groups` (org_id, evento_id, nome) — capogruppo dall'anagrafica, compreso/aggiuntivo, disponibili, confermati, disponibilità per giorno/fascia, assegnazioni a quantità (Team e/o postazione), note interne, istruzioni. Nessuna anagrafica fittizia.
- Backend `backend/vol_groups.py`: GET/PUT `/api/staff/vol-groups`, `/summary`, `/export` (xlsx), `/{gid}/email-preview`, `/{gid}/send`. Regole: i nominativi (persone del gruppo assegnate come Volontari + capogruppo se assegnato) scalano dalla quantità; Team = massimo tra le fasce; avviso se assegnazioni > disponibilità della fascia.
- Integrazioni: Copertura oraria (grafico, matrice, fasce per Team, PDF, Excel), Dashboard (widget Staff e volontari + card Volontari), riepilogo Volontari/Team, PDF gruppi, area personale del capogruppo (`gruppi` in `/api/me/events/{id}`, scheda con «Condividi»), Briefing autorizzabile al capogruppo, mail al capogruppo con logo evento.
- Frontend: `components/groups/GroupCollective.jsx`, `MyGroupCard.jsx`, modifiche a GroupsTab, VolunteerSummary, widgets StaffW, CoverageTab, VolunteerEvent.
- Test: `tests/groups_seed.py` 29/29; regressioni hosp 61, access 30, incarichi 23, final 24, disp 9, gantt 56, area 20; testing agent iteration_229 senza bug.
- Limiti noti: le quantità dei gruppi compaiono nel grafico orario solo per fasce con orari configurati (altrimenti indicate come «senza orario»); le assegnazioni a quantità non distinguono i nominativi già assegnati singolarmente a un Team; non è prevista l'eliminazione della scheda collettiva (si azzera).

## 2026-12-09 — Correzione conteggio volontari collettivi nei Team (solo sviluppo)
- Causa: elenco/scheda Team contavano solo i link nominativi (`teamCounts` frontend, `_team_coverage` backend); i riepiloghi sommavano la quantità collettiva senza scalare i nominativi del Team.
- Logica condivisa in `vol_groups.py`: `team_asg` (quantità per Team = massimo tra le fasce), `team_qty` (senza nominativo = quantità − nominativi del gruppo assegnati a QUEL Team), `team_detail` (staff, volontari nominativi, senza nominativo, gruppi, richiesti/mancanti/esubero/percent non limitata). Esposta in `/api/staff/vol-groups/summary` (`team`, `team_detail`).
- Usata da: elenco Team e scheda Team (`components/groups/TeamAssigned.jsx`: useTeamDetail, CoverageBadge, TeamAssignedDialog), riepilogo Volontari, Dashboard, `_team_coverage`/I miei Team, Copertura oraria e per fasce, Excel (foglio «Team»), PDF Elenco Team.
- «Tutto l'evento» compare nella copertura oraria solo nelle fasce dichiarate disponibili dal gruppo. Evento `crm-groups` per l'aggiornamento immediato dopo il salvataggio.
- Test: `tests/teamcount_seed.py` 22/22 (caso Lucca Marathon: 15 richiesti · 20 assegnati · 5 in esubero), regressioni tutte passate, testing agent iteration_230 senza bug. Nota: `groups_seed.py test` va eseguito senza i dati di teamcount (asserzioni sui totali isolate).

## 2026-12-11 — Filtri operativi, stato email di accesso, scorrimento orizzontale (solo sviluppo)
- Team: riquadro «Mancanti» cliccabile (`vol-sum-missing`) → filtro Team sotto fabbisogno (nominativi + collettivi), banner `team-missing-filter-active` con «Rimuovi filtro»; `EntityManager` ha la nuova prop `rowFilter`.
- Persone: menu «Email di accesso» (`people-mail-filter`: tutti / inviata / da inviare / indirizzo mancante, che include anche gli indirizzi non validi). Etichette: verde Inviata (e Accesso effettuato), grigio Da inviare, rosso Email mancante / Email non valida (`mailState` in AccessEmails.jsx); etichetta rossa cliccabile → anagrafica; invio bloccato senza indirizzo valido (toast + motivo «Indirizzo email non valido» in access-preview).
- Tabelle: classe comune `.table-scroll` (index.css) su ~60 tabelle: altezza limitata allo schermo e intestazione fissa da 768px; `components/TableScrollProxy.jsx` (montato in App.js) mostra una barra orizzontale fissa in fondo allo schermo quando il fondo della tabella è fuori vista.
- Test: testing agent iteration_231 senza bug (prima dell'aggiunta della barra fissa, verificata poi solo con controllo automatico a schermo); teamcount 22/22.

## 2026-12-12 — CRMEvent Race, Blocco 1 senza Stripe Connect (solo sviluppo)
- Backend `backend/race.py` (build(db, deps), montato in server.py): abilitazione Race per organizzazione dal Super Admin (`PUT /api/platform/race/orgs/{org_id}` active/race_only), `GET /api/race/status`, eventi Race (creazione guidata, percorsi, quote dinamiche, contatori, modulo personalizzabile, pubblicazione), API pubbliche di iscrizione (singola, multipla, famiglia, gruppo). Iscrizioni gratuite reali; quelle a pagamento sono SIMULATE (esito ok/fallito), struttura pronta per Stripe Connect. Abbonamenti Stripe CRMEvent non toccati.
- Accessi: solo CRMEvent, CRMEvent + Race (voce «CRMEvent Race» nel menu e «Vai a CRMEvent»), Solo Race (le rotte CRMEvent reindirizzano a /race, «Scopri CRMEvent» → /race/scopri). Stato Race ricontrollato a ogni cambio pagina (cache 20s) e su 403 `crmevent_not_active` (`lib/api.js`, `lib/race.js`).
- Frontend: `lib/race.js`, `components/race/*` (RaceLayout, Editors, FormBuilder, Panels, ui), `pages/race/*` (RaceHome, RaceEvent, RaceMisc, PublicRace). Pagina pubblica `/iscrizioni/{slug}`.
- Christmas Run DEMO nell'organizzazione Demo: `/iscrizioni/christmas-run-demo`, seed idempotente `backend/scripts/race_demo_seed.py`.
- Test: `tests/race_seed.py` 55/55; regressioni teamcount 22/22, area 20/20; testing agent iteration_232: backend 100%, 2 bug UI Solo Race (reindirizzamento e «Scopri CRMEvent») corretti e riverificati con controllo automatico a schermo, non ancora ripassati dal testing agent.
- In attesa: Stripe Connect (da attivare in modalità test sul conto piattaforma) → onboarding ospitato, Direct Charges, application fee, sezione «Pagamenti e conto corrente».
- Prossimi: Blocco 2 (codici sconto, prodotti, commissioni/simulatore, incassi, rimborsi); Blocco 3 (dashboard, statistiche, comunicazioni, pettorali/check-in, area partecipante, Race Super Admin).

## 2026-12-12 — CRMEvent Race, Blocco 1: retest completo (solo sviluppo)
- Aggiunti: duplicazione evento (`POST /api/race/events/{id}/duplicate`, pulsante `race-duplicate`); prevenzione iscrizioni duplicate con blocchi atomici (`race_locks`: stessa persona = nome+cognome+data di nascita → 409; due volte nello stesso ordine → 422; reinvio dello stesso ordine in attesa → stesso token `ripreso`); storico email accurato per indirizzi di prova; banner cookie nascosto sulle pagine pubbliche `/iscrizioni/*`; messaggio di errore consensi completo.
- Test: `tests/race_seed.py` 55/55, `tests/race_block1_retest.py` 35/35, testing agent iteration_233 senza bug (backend 90/90, frontend 100%). Verifiche a schermo smartphone/tablet e pulsante «Prova CRMEvent gratis per 14 giorni» eseguite dal main agent.
- Blocco 2 NON iniziato: in attesa di approvazione dell'utente. Stripe Connect in attesa di attivazione in modalità test.

## 2026-12-12 — CRMEvent Race: validazione finale Blocco 1 e preparazione Beta (solo sviluppo)
- Pagamenti: `RACE_PAYMENTS_MODE` (`off` predefinito = solo iscrizioni gratuite, pubblicazione di quote a pagamento bloccata, ordini a pagamento e simulazione rifiutati dal backend; `simulazione` solo in sviluppo).
- Quote dinamiche: prezzo definitivo calcolato sulla prenotazione atomica (corretto con iscrizioni contemporanee).
- Sottodomini: campo «Indirizzo web dedicato», `GET /api/race/subdomain/check`, `GET /api/public/race/host/{sub}`, `lib/raceHost.js`; `RACE_SUBDOMAIN_DOMAIN`, `RACE_SUBDOMAINS_ACTIVE=false` finché DNS/SSL wildcard non sono configurati su Aruba.
- Super Admin: Event Race dentro «Moduli e Attivazioni» (sotto-scheda «Event Race · Beta» con monitoraggio `GET /api/platform/race/monitor`, colonna nella tabella organizzazioni); `/piattaforma/race` reindirizza lì. Registro errori `race_errors` senza dati personali.
- Privacy: nessun tracciamento sulle pagine pubbliche di iscrizione (`public/consent.js`, flag RACE), piè di pagina con Privacy/Cookie, banner non mostrato lì.
- UI: etichette Beta, numero ordine nella tabella iscritti, contatti facoltativi compressi per i partecipanti aggiuntivi, testi upload copertina.
- Test: `tests/race_beta.py` 52/52 (+ `off` 9/9), race_seed 55/55, race_block1_retest 35/35, teamcount 22/22, area 20/20; testing agent iteration_234 senza bug; verifica a schermo di 32 pagine CRMEvent senza errori.
- Piano di pubblicazione, backup, rollback, checklist: `/app/memory/RACE_BETA_PLAN.md`. In attesa di autorizzazione: nessun deploy, nessun salvataggio su GitHub. Blocco 2 non iniziato.
- Aperti: formato del selettore data dipendente dal browser (bassa priorità); Stripe Connect non attivo; sottodomini non operativi finché non configurato il server.

## 2026-12-12 — CRMEvent Race: gestione pettorali (solo sviluppo)
- Il pettorale (`race_registrations.pettorale`, vuoto all'iscrizione) è distinto dal codice di iscrizione (`numero`, mostrato come «Codice»). Indice unico parziale (race_id, pettorale).
- Backend `race.py` sezione «pettorali»: `GET /api/race/events/{rid}/bibs` (riepilogo, serie, storico), `PUT …/bibs/config` (numerazione unica o per percorso: da, a, riservati, esclusi; info ritiro), `POST …/bibs/generate` (`genera` | `mancanti` | `rigenera` con conferma e «mantieni manuali»; assegnazione casuale, blocco contro generazioni contemporanee), `PUT /api/race/registrations/{id}/bib` (modifica, rimozione, scambio con 409 {message, holder, can_swap}), `POST …/bibs/publish`, `POST …/bibs/notify` (email facoltativa in background, per ordine), `GET …/bibs/export?formato=xlsx|csv`. Filtri elenco iscritti: `pettorale`, `bib_da`, `bib_a`, `sort`. Storico in `race_bib_log`. Annullare un'iscrizione libera il pettorale.
- Frontend: scheda «Pettorali» nell'evento (`components/race/Bibs.jsx`), colonna e modifica in linea nella tabella iscritti (`Panels.jsx` BibCell), pagina ordine del partecipante mostra il pettorale solo dopo la pubblicazione.
- Test: `tests/race_bibs.py` 83/83 (500 e 6.000 iscritti, concorrenza, permessi, separazione organizzazioni); regressioni 184/184; testing agent iteration_235 senza bug funzionali. Nota: `tests/race_seed.py` cancella tutti gli eventi Race di org_hosptest a ogni esecuzione (anche «Gara Pettorali TEST»).
- Non incluso: QR Code nell'email dei pettorali (c'è il link all'iscrizione); inserimento manuale di partecipanti da parte dell'organizzatore (funzione non esistente).

## 2026-12-12 — CRMEvent Race, Blocco 2 (parte 1): prodotti e servizi aggiuntivi (solo sviluppo)
- Backend `backend/race_shop.py` (montato da `race.build`): catalogo `race_products` (eliminazione logica `deleted_at`), varianti con prezzo/disponibilità propri, disponibilità atomiche in `race_counters` (`<race>|prod|<pid>`, `<race>|var|<pid>|<vid>`) prenotate nell'ordine e liberate a scadenza; righe prodotto in `race_orders.prodotti`, totali in `race_orders.totali`; prodotti inclusi nella quota (`quote[].inclusi`); consegne (`POST /api/race/shop/orders/{oid}/delivery`, confronto con valore precedente contro doppie consegne); annullamenti/rimborsi parziali o totali con ripristino (`…/refund`, registrati, esecuzione reale rimandata a Stripe Connect); riepilogo ed esportazioni (`…/shop/summary`, `…/shop/export`); commissioni Super Admin separate per iscrizioni e prodotti (`GET/PUT /api/platform/race/fees`, solo calcolate e registrate in `pagamento.commissioni_previste`). Con `RACE_PAYMENTS_MODE=off` i prodotti a pagamento sono nascosti e rifiutati.
- Frontend: scheda «Prodotti e servizi» (`components/race/Shop.jsx`: Catalogo, Ordini, Consegna, Riepilogo), prodotti inclusi nella quota in `Editors.jsx`, passaggio pubblico «Personalizza la tua partecipazione» e riepilogo separato in `PublicRace.jsx`, QR Code dell'iscrizione nella pagina ordine, duplicazione evento con copia facoltativa del catalogo, card commissioni in `PlatformRace.jsx`.
- Dati di prova: `backend/scripts/race_shop_demo.py` (catalogo nella Christmas Run DEMO + evento «Christmas Run Shop TEST» in org_hosptest; va rieseguito dopo `tests/race_seed.py`, che cancella gli eventi Race di org_hosptest).
- Test: `tests/race_shop.py` 74/74 (+4/4 con pagamenti disattivati); regressioni race_seed 55, block1 35, beta 52, bibs 83, teamcount 22, area 20; testing agent iteration_236 senza bug.
- Blocco 2 ancora da fare: codici sconto, simulatore commissioni per l'organizzatore, pagina incassi, rimborsi delle quote di iscrizione. In attesa: Stripe Connect.

## 2026-12-12 — CRMEvent Race: siti web, identità digitale, Brevo e comunicazioni — Fasi A–E (solo sviluppo)
- **Fase A (siti)**: `backend/race_site.py`, `components/race/Site.jsx`, `pages/race/PublicSite.jsx`. URL `/{org}`, `/{org}/eventi`, `/{org}/iscrizioni`, `/{org}/{evento}`, `/{org}/{evento}/iscrizioni`, `/{org}/{evento}/{sezione}`. Slug org unico in piattaforma, slug evento unico nell'org, parole riservate, storico slug con redirect, redirect da `/iscrizioni/:slug`. Stati bozza/pubblicato/sospeso/archiviato + sospensione Super Admin, anteprima con token. Sponsor, sezioni ordinabili, SEO (canonical, OG, JSON-LD), sitemap `/api/public/race-sitemap.xml`, `/api/public/site-meta/...`. Demo: `/demo`, `/demo/christmasrun2027`.
- **Fase B**: JSON-LD SportsEvent con offerte dal backend, avviso pettorali pubblicati nel sito (nessun dato personale), robots.txt con sitemap Race, duplicazione edizione copia il sito in bozza. Canonical usa `FRONTEND_URL` (l'`APP_URL` ereditato da supervisor in preview è obsoleto).
- **Fase C (archivio + Brevo)**: `backend/race_comms.py`. `race_contacts` (uno per org+email), consenso promozioni solo da chi lo dà in prima persona, revoca da organizzatore/link/webhook. Brevo: una cartella per org, una lista per evento, una lista consenso; mappa in `race_brevo_map`; sync idempotente con hash; mai cancellazioni, mai `emailBlacklisted`. Classe `Real` (API vera) e `Sim` (Mongo `race_brevo_sim`).
- **Fase D (comunicazioni)**: tab «Comunicazioni» nell'evento, pagina `/race/partecipanti`, pannello Super Admin in `PlatformRace.jsx`. Servizio/promozionale, anteprima, prova, invio immediato/programmato, automazioni promemoria/ringraziamento, statistiche da webhook Brevo, limite giornaliero, sospensione org. Cron `race-comms-tick` (15 min).
- **Fase E**: test `tests/race_site.py` 41/41, `tests/race_comms.py` 60/60, regressioni seed 55, block1 35, beta 52, bibs 83, shop 74. Testing agent: iteration_237 (A), iteration_238 (B/C/D) senza bug funzionali.
- **Stato Brevo**: in preview `BREVO_API_KEY` NON è presente (solo slot live) → tutto in **SIMULAZIONE**. Il collegamento reale richiede chiave + interruttore Super Admin («Attiva collegamento reale»), spento di default. Client reale verificato solo con trasporto finto: piano, permessi e limiti dell'account reale NON verificati.
- **Note operative**: i test di regressione Race cancellano l'evento hosptest «Christmas Run Shop TEST»: dopo averli eseguiti lanciare `python3 scripts/race_hosptest_site.py` e `python3 scripts/race_site_demo.py`.
- **Da fare / limiti**: anteprime social (OG) per bot senza JS richiedono una regola di instradamento in produzione verso `/api/public/site-meta/...`; domini personalizzati solo come campo; email di conferma iscrizione e pettorali usano ancora `email_utils.send_email` (Brevo primario, fallback Resend); Google Fonts caricati dal CDN anche sui siti pubblici; anonimizzazione contatto non ancora presente; Stripe Connect sempre bloccato.

## 2026-12-12 — Menu laterale, Event Race su /{slug} e visibilità Control Room (solo sviluppo)
- **Menu**: sezione «Event Race» (dopo Event Planner & Event Map, prima di Control Room) con voce «Event Race»; rimossa la voce dopo Marketplace. Dicitura «Beta» eliminata ovunque; nel gestionale «Event Race», nome commerciale «CRMEvent Race».
- **Spazio gestionale su /{slug}** (scelta utente): `/{slug}` = dashboard per chi amministra quell'org, sito pubblico per tutti gli altri o con `?vista=pubblica`; sottopagine `/{slug}/gestione/{eventi|eventi/:id|eventi/:id/guida|iscritti|partecipanti|impostazioni|scopri}`. `/race/...` reindirizza; senza slug `/race` mostra la procedura guidata `IdentitySetup`. `gestione` è slug evento riservato. Helper `rp()` in `lib/race.js`; `/api/race/status` restituisce `slug` e `home_attiva`. Componente `RaceArea` in `App.js`.
- **Control Room per organizzazione**: campo `organizations.controlroom_menu {visible, updated_at, updated_by}`; solo Super Admin (`POST /api/platform/orgs/{id}/modules/controlroom/visibility`). Nascosto ⇒ niente menu, `/api/controlroom/*` 403, `/control-room` → `/app`, assente da Marketplace e Moduli dell'org. Nascondere disattiva anche il modulo (dati conservati); riattivare o concedere lo rende visibile. Migrazione all'avvio: visibile solo dove c'è un acquisto/concessione attiva; nuove org nascoste. UI in `OrgModulesAdmin.jsx` (`CrVisibility`).
- **Test**: `tests/cr_visibility.py` 19/19; testing agent iteration_239 senza difetti; verifica manuale di org solo-Race senza slug, cambio Org attiva Super Admin e tre stati Control Room.
- **Nota**: `tests/test_modules_hub.py` e i vecchi test Control Room usano organizzazioni non più presenti o presuppongono Control Room visibile: vanno aggiornati (rendere visibile l'org prima dei test).

## 2026-12-12 — Event Race: gestione indirizzi ed eliminazione/archivio eventi (solo sviluppo)
- **Causa «indirizzo già utilizzato»**: quando un'organizzazione cambia indirizzo, il precedente resta trattenuto come reindirizzamento (`race_slug_history`, `annullato != true`) e risulta occupato per le altre. Nessun problema di cache o indici. Ora il messaggio lo dice e il Super Admin può liberarlo. In preview `atleticamanara` è **Disponibile** (nessuna org né reindirizzamento): il caso reale va verificato nell'ambiente in cui è stato visto, da «Gestione indirizzi».
- **Cambio indirizzo** (`set_org_slug` in `race_site.py`): `vecchio = reindirizza` (predefinito) | `libera` (per l'organizzatore = richiesta, resta reindirizzamento finché il Super Admin non autorizza). Date in `sito.slug_at` / `sito.slug_creato_at` (assenti per gli indirizzi assegnati prima di oggi).
- **Super Admin → Event Race → Gestione indirizzi** (`SlugAdmin` in `components/race/EventAdmin.jsx`): `GET /api/platform/race/slugs`, `GET .../slugs/check`, `PUT .../slugs/orgs/{org}`, `POST .../slugs/release` (409 se l'indirizzo è attivo).
- **Eventi**: `archiviato` (flag) e stato `annullato`; `POST /api/race/events/{id}/archive`; `GET .../delete-info`; `DELETE /api/race/events/{id}?modo=race|tutto`. Eliminazione solo senza iscrizioni né ordini (anche annullati/scaduti bloccano); `tutto` solo per eventi creati da Race senza dati CRMEvent (qualsiasi collezione con `event_id`); evento demo protetto. Rimuove configurazione, sito, slug e reindirizzamenti evento, prodotti, comunicazioni, contatori; i file usati solo dall'evento vengono marcati `is_deleted` (non cancellati dallo storage); la lista Brevo dell'evento NON viene cancellata su Brevo (mappa marcata `evento_eliminato_at`).
- **UI**: filtri e menu tre puntini in `RaceHome.jsx`, `DeleteEventDialog` (scrivere ELIMINA), `DangerZone` nella tab Configurazione, scelta sul vecchio indirizzo in `IdentityCard`.
- **Test**: `tests/race_admin.py` 26/26; regressioni site 41, comms 60, cr_visibility 19, seed 55, block1 35, beta 52, bibs 83, shop 74; testing agent iteration_240 senza difetti.

## 2026-12-12 — Event Race: reset completo dell'organizzazione, liberazione reindirizzamenti, eliminazione dati demo (solo sviluppo)
- **Caso «atleticamanara»**: in preview non esiste né l'organizzazione «Atletica Manara ASD» né alcun reindirizzamento su quello slug (risulta Disponibile). Il blocco riguarda la produzione, dove non è stato toccato nulla: dopo la pubblicazione si risolve da Gestione indirizzi (Verifica → Libera) oppure con Reset Event Race.
- **Reindirizzamenti**: `slug_owner` gestisce anche i reindirizzamenti rimasti senza organizzazione (prima davano errore e non comparivano in tabella); `POST /api/platform/race/slugs/release` accetta `org_id` facoltativo; al Super Admin il controllo disponibilità dice quale organizzazione trattiene lo slug.
- **Reset Event Race** (solo Super Admin): `GET /api/platform/race/orgs/{org}/reset-info`, `POST .../reset` con `{nome, confermo}` (doppia conferma lato server, 422). Bloccato (409) se esistono iscrizioni/ordini su eventi non dimostrativi. Elimina eventi Race (quelli creati solo in Race anche da `events`; gli altri restano in CRMEvent), `organizations.sito`, `race_slug_history`, prodotti, comunicazioni, contatti, log pettorali, dati demo. Conserva `org_services` (modulo attivo), `race_comms_orgs` (limiti/sospensione), utenti, eventi CRMEvent. Le liste Brevo NON vengono cancellate su Brevo (mappa evento marcata). Audit `race_reset`.
- **Evento dimostrativo**: eliminabile solo dal Super Admin (con iscrizioni e ordini demo); per gli altri 403.
- Refactor: `_purge` e `_drop_files` in `race.py` condivisi tra eliminazione evento e reset. UI: `ResetRaceDialog` in `components/race/EventAdmin.jsx`, pulsante `platform-race-reset-{org}` in `PlatformRace.jsx`.
- **Test**: `tests/race_admin.py` 36/36; regressioni verdi; `race_beta.py` 50/52 solo se eseguito dopo le 23:00 UTC (il test usa la data UTC, il backend quella di Roma); testing agent iteration_241 senza difetti.

## Separazione Event Web / Event Race + Sponsor & Partner condivisi (dic 2026, solo sviluppo/preview)
**Architettura**
- Due moduli indipendenti per organizzazione in `org_services` (`service: "web"` / `"race"`), stati: Nascosto / Visibile ma non attivo / Visibile e attivo. Solo Super Admin: `PUT /api/platform/services/{org_id}/{web|race}`.
- Migrazione senza scrittura dati (`web_svc` in race.py): senza scelta esplicita, Event Web è attivo solo per chi ha Race attivo e un sito già pubblicato (home organizzatore o sito evento); nascosto per gli altri.
- Stesso slug organizzazione, stessi eventi (`events` + `race_events`), nessun duplicato. `/{slug}` = sempre sito pubblico (+ barra «Gestisci sito / Gestisci iscrizioni» per gli autorizzati). Gestione: `/{slug}/gestione/web`, `/{slug}/gestione/race`; `/race/*` e `/{slug}/gestione/eventi…` reindirizzano.
- Solo Event Race: pagina essenziale dell'evento e elenco eventi con iscrizioni su `/{slug}`; editor sito non accessibile (403).
- Sponsor: anagrafica unica `companies`; associazioni `sponsor_links` (scope org|evento, categoria, ordine, periodo, pubblicato, canali web/race, verificato). Categorie per organizzazione (`organizations.sponsor_categorie`, 15 predefinite + personalizzate). Vecchi sponsor del sito migrati in modo ripetibile e non distruttivo (`sponsor_migrati`). Dati commerciali mai pubblici.
- Reset separati: `POST /api/platform/web/orgs/{id}/reset` (solo siti, sito organizzatore, sponsor istituzionali; indirizzo conservato se Race in uso) e reset Event Race (indirizzo/identità restano a Event Web se attivo).
**File**: backend `race.py`, `race_site.py`, `sponsor_hub.py`; frontend `pages/web/EventWeb.jsx`, `components/race/Sponsors.jsx`, `pages/PlatformWeb.jsx`, `App.js`, `Layout.jsx`, `RaceLayout.jsx`, `Site.jsx`, `PublicSite.jsx`, `RaceEvent.jsx`, `PlatformRace.jsx`, `OrgModulesAdmin.jsx`.
**Test**: `tests/event_web.py` 45/45, race_site 41/41, race_admin 36/36, race_comms 60/60, race_seed 55/55, race_block1_retest 35/35, race_bibs 83/83, race_shop 74/74, race_beta 52/52, cr_visibility 19/19; testing agent iteration_242 senza rilievi. Demo: `tests/web_demo_seed.py` (Atletica Manara ASD DEMO).
**Non fatto / backlog**
- P1: generatore locandine e materiale promozionale (escluso su richiesta); canali «locandine/social» già previsti nelle associazioni.
- P1: Stripe Connect reale (bloccato: account non abilitato a Connect) — pagamenti in simulazione solo in sviluppo.
- P2: gallerie/news in Event Web; sponsor nei documenti e nell'area partecipante (canali già configurabili, resa non ancora presente); Brevo reale in preview.
- Nessun deploy in produzione, nessun push GitHub: da fare solo su autorizzazione.

## Ottimizzazione Event Web / Event Race / interfaccia pubblica (dic 2026, solo sviluppo/preview)
**Indirizzi** — funzione unica `race_routes.links()` (backend): `/{org}`, `/{org}/{evento}`, `/{org}/{evento}/iscrizioni`, `/{org}/{evento}/iscrizioni/ordine/{codice}`. Usata da link, QR, iframe, email (conferma, pettorali, Brevo), dashboard, canonical/JSON-LD. Slug evento unico per organizzazione (indice `(org_id, slug)`, rimosso l'indice globale `slug_1`). Vecchi `/iscrizioni/{slug}` e `/iscrizioni/ordine/{codice}` reindirizzano (a parità di slug vince l'evento più vecchio). API pubbliche per identificativo evento: `GET /api/public/race/id/{rid}`, `POST /api/public/race/id/{rid}/orders`.
**Dati condivisi** — causa dei duplicati: il sito copiava logo/copertina/colori/titolo da Event Race al primo salvataggio. Ora nel sito quei valori sono vuoti = ereditati (`shared/own/eff` in race_site.py); valorizzati solo se personalizzati per il sito (segnalati, con «ripristina»). Nessuna scrittura di migrazione: i valori uguali a quelli di Event Race o ai vecchi predefiniti sono letti come condivisi. Nuovi campi evento: `colore2`, `colore_sfondo`, `colore_testo`, `sottotitolo`.
**Anteprime** — sito organizzatore, sito evento, pagina iscrizioni; anche in bozza, con codice (`sito.preview_token` su evento e organizzazione), stesse componenti pubbliche, desktop/tablet/smartphone (`components/race/Preview.jsx`); invio iscrizioni disattivato e rifiutato dal backend per le bozze.
**Grafica** — `lib/theme.js`: variabili CSS dal colore dell'evento (hover, soft, contrasto automatico); font unici Plus Jakarta Sans + Inter (rimossi Bricolage/Figtree dai siti pubblici).
**Percorsi** — campi facoltativi (tipologia, descrizione, luoghi, tempo massimo, dislivelli, altitudini, terreno, immagine, profilo, collegamenti esterni https); GPX: `POST/DELETE /api/race/events/{rid}/percorsi/{pid}/gpx`, `PUT .../track`, `GET /api/race/events/{rid}/tracks`, pubblici `GET /api/public/race/track/{tid}` e `/gpx`. I tracciati stanno in `eventmap_tracks` (stessa raccolta e archivio di Event Map: nessun duplicato, funziona anche senza Event Map). Mappa OpenStreetMap + profilo altimetrico (`components/race/Courses.jsx`, `CourseDetails.jsx`).
**Gestione evento** — navigazione raggruppata (menu a tendina su smartphone), scheda «Informazioni evento», «Ordini e pagamenti», «Pubblicazione», indicatore di completamento. News e galleria del sito organizzatore (`organizations.sito.news/galleria`).
**Test** — `tests/race_urls.py` 37/37, event_web 45/45, race_site 41/41, race_admin 36/36, race_seed 55/55, race_block1_retest 35/35, race_bibs 83/83, race_shop 74/74, race_beta 52/52, race_comms 60/60, cr_visibility 19/19; testing agent iteration_243 senza rilievi. Demo: `tests/manarace_demo_seed.py` → /atleticamanara-demo/manarace.
**Aperti / backlog** — P1: locandine/materiale promozionale (escluso su richiesta; gli indirizzi sono già centralizzati). P1: Stripe Connect reale. P2: collegamento percorso ↔ scheda gara di Event Map dall'interfaccia Event Map (oggi il collegamento si fa da Event Race); incorporamento mappe solo per Google My Maps; ordini come elenco dedicato (oggi tabella iscrizioni nella scheda «Ordini e pagamenti»).
**Rollback** — usare la funzione Rollback della piattaforma al checkpoint precedente; l'unica modifica strutturale è l'indice slug (ricreabile con `create_index("slug", unique=True)` se non esistono slug uguali tra organizzazioni).

## Event Race – navigazione semplificata (dic 2026, solo sviluppo/preview)
- Configurazione guidata eliminata (`RaceWizard` rimosso): creazione evento e scheda evento aprono la gestione completa; `/…/eventi/{id}/guida` reindirizza alla gestione (`NoWizard` in App.js). Tutte le impostazioni della guida erano già nelle schede ordinarie.
- Menu Event Race: Dashboard, Eventi, Impostazioni (solo pagamenti/conto + identità essenziale se Event Web non è attivo; con Event Web attivo l'identità si modifica solo in Event Web → Sito organizzatore, stessa API `/race/identity`).
- Partecipanti: scheda dell'evento mostra in pagina i partecipanti dell'evento (`RaceContacts raceId`); anagrafica generale dalla Dashboard («Anagrafica partecipanti»), con ritorno alla Dashboard. Le schede dell'evento ora entrano nella cronologia del browser (Indietro funziona).
- «Aggiungi collegamento»: causa = il salvataggio automatico scartava la riga con indirizzo vuoto e la risposta la toglieva dallo schermo. Ora righe in stato locale (`Links` in CourseDetails.jsx): tipologia, titolo, URL, elimina; si salvano solo gli indirizzi https validi.
- Test: testing agent iteration_244 senza rilievi; scenario Event Web disattivato verificato a parte; regressione backend invariata (tutte le suite PASS).

## Organizzazione Demo – aggiornamento (dic 2026, IN CORSO, solo sviluppo)
Org Demo ufficiale dev: id b7f40862230441b9a0bedabefe8dab49 («Demo», type test, is_demo_official). La Demo di produzione ha contenuti diversi (non leggibile da qui).
Decisioni utente: eventi Bologna City Run (principale, ~+5 settimane), Riviera Half Marathon (ex Maratona Demo, ~+4 mesi), Lago Triathlon Challenge (ex Sunset Triathlon, ~+8 mesi), Appennino Trail Experience (ex Green Trail, concluso ~-2 mesi), Christmas Run 20 dicembre (Event Race), Pisa TEST → annullata. Account demo su base demo.crmevent@gmail.com (+10, +11…; mai inviare inviti). Approvate: ripristino Demo da «fotografia», riallineamento date, Marketplace non toccato, blocchi lato server su org Demo.
FATTO (blocco 1): `backend/demo_refresh.py` + `GET/POST /api/platform/organizations/{org_id}/demo-realign` (solo Super Admin, solo Demo ufficiale, conferma col nome, audit `demo_realigned`): rinomina eventi, date relative a oggi, allestimento, logo/copertina generati, sposta date collegate (attività, staff, turni, alloggi, pasti, attività/follow-up, copertura), 12 aree e 45 attività su Bologna, stato attività derivato dalle date. Idempotente.
DA FARE: interfaccia Super Admin per riallineamento/ripristino; distribuzione attività ~55/25/15/5 su Bologna; assegnatari/messaggi cronoprogramma; ≥40 aziende con logo; sponsor/espositori; 40+80+120 staff/volontari, gruppi, team, copertura; ospitalità/pasti; GPX, Event Map, Event Planner, Briefing; file Excel iscritti; Gestione Società (50 soci); Event Web/Race; Control Room visibile; notifiche; segnalazioni; account (10 collaboratori + «CRMEvent Video Demo») e blocchi invii; ripristino da fotografia; inventario URL; piano 40-50 video; procedura produzione.


## Dic 2026 – Siti dimostrativi Demo (Event Web + Event Race)
- Org Demo (b7f40862…): sito «Bologna Running Events» su `/bolognarunningevents` (vecchio `/demo` reindirizza); evento «Bologna City Run 2027» su `/bolognarunningevents/bolognacityrun` (+ `/iscrizioni`).
- Popolamento idempotente via API reali: `backend/scripts/demo_sites_seed.py <email SA> <password>`.
- Codice: nuovi campi identità `titolo_hero`, `claim`, `chi_siamo` (race_site.py IDENTITY/org_public, Site.jsx IDF); menu fisso + hero + ancore in OrgHome (PublicSite.jsx); `noindex` e dicitura «Sito dimostrativo» per org con `is_demo_official`.
- Test: iteration_245 (nessun problema bloccante), race_site 38/38, race_urls 37/37, event_web 44/45.
- Aperto: immagini = illustrazioni vettoriali generate dallo script (non fotografie); editor Event Web con i 3 nuovi campi non verificato a schermo; event_web.py «isolamento» fallisce perché `/web/events/{id}` di altra org risponde 403 anziché 404 (accesso comunque negato).

## Dic 2026 – Demo: foto, blocco email/pagamenti, script unico per Aruba
- 30 fotografie AI (fal-ai/flux-2, Universal Key) + 17 loghi in `backend/scripts/demo_assets/` (47 file, ~4 MB); generatore una tantum `scripts/demo_photos_gen.py`.
- Blocco lato server per la Demo ufficiale (is_demo_official + type=test): `race.py` `_demo_org/_pay` (pagamenti sempre di prova, nessuna email di conferma/pettorale), `race_shop.py` `pay_of`, `race_comms.py` `is_demo/transport(org_id)` (mai Brevo). Altre organizzazioni invariate.
- `scripts/demo_sites_seed.py`: anteprima predefinita, `--apply` con backup automatico (`demo_backup_*.json.gz`), `--restore`, `--senza-partecipanti`; verifica codice aggiornato e dominio delle immagini.
- Verificato in sviluppo: creazione da zero su org temporanea con RACE_PAYMENTS_MODE=off (poi rimossa), ripristino, riesecuzione senza duplicati. Test: iteration_246 (nessun problema), race_site 38/38, race_urls 37/37, race_beta 52/52, race_comms 60/60, race_shop 74/74, event_web 44/45 (caso 403/404 noto).
- NON eseguito in produzione: in attesa di autorizzazione.
- 13/12: causa "siti non visibili con l'account Demo" in sviluppo = account demo.crmevent@gmail.com collegato a un'altra organizzazione vuota; ora collegato alla Demo ufficiale (membership admin_org + org predefinita). `demo_sites_seed.py` mostra in anteprima l'organizzazione dell'account (`--account`) e lo collega con `--apply`. Verificato a schermo con l'account Demo: Eventi, Event Web, Event Race, Partecipanti.
- 13/12 (seguito): account demo.crmevent@gmail.com ora vede una sola organizzazione (accesso alla vecchia org vuota sospeso, non eliminato; `--unica-organizzazione`). Seed esteso: attivazione Event Planner/Event Map su Bologna City Run, planimetria «Piazza Maggiore · Expo, partenza e arrivo» (26 oggetti), 3 gare Event Map dalle tracce GPX, email distinte per le 12 aziende sponsor. UI: Ospitalità apre sull'evento attivo; chiavi uniche nei marcatori del Gantt. Test solo con account Demo: iteration_247 (lacune) -> iteration_248 (12 sezioni ok). Aperto: mappa di base del Planner non verificabile in anteprima (chiave MapTiler limitata al dominio di produzione); nessun video Event Map generato; produzione non aggiornata, in attesa di autorizzazione.
- 13/12 (Aruba): in produzione la Demo è `036cc51a7e24444bb56e54b6cbb69d40`, type=interna, senza is_demo_official. Script: nuovo `--org-id` (nome «Demo», tipo test/interna, nessun'altra Demo contrassegnata, conferma digitata), contrassegno `demo_protetta` (type invariato). Protezioni (race.py, race_comms.py, race_site.py) valgono per is_demo_official+test OPPURE demo_protetta. Provato in sviluppo su org temporanea «Demo» interna con pagamenti off (poi rimossa). Produzione non toccata.

## Dic 2026 – URL pubblici sempre con slug organizzazione
- `race_site.ensure_org_slug`: organizzazione senza indirizzo → slug assegnato dal nome alla prima generazione di un collegamento evento (`sito.slug_auto`); `race.py _links` e `race_site._view` lo usano: mai più `/iscrizioni/{slug}` generati.
- `race.py _pub_race`: vecchio `/iscrizioni/{slug}` risolto solo se lo slug appartiene a una sola organizzazione (altrimenti 404).
- `GET /race/events` espone `links`; `EventAdmin.jsx` usa i link del backend. Nuovo test `tests/race_org_urls.py` 28/28 (due org, stesso slug evento). iteration_249 ok. race_admin.py aggiornato (slug Demo ora bolognarunningevents).
- Aperto (facoltativo): canonical/og:url della pagina iscrizioni puntano ancora alla home.

## Event Web → Website Builder (CMS) — dicembre 2026 (solo sviluppo, non pubblicato su Aruba/GitHub)
- Backend `/app/backend/web_cms.py` (montato da `race_site.py`): siti CMS per organizzazione e per evento (`web_sites`), pagine con bozza/pubblicato (`web_pages`), storico 30 versioni + ripristino, menu con sottomenu, 3 template (sport_modern, premium_editorial, minimal_race), tema, blocchi riutilizzabili, libreria multimediale (WebP, MP4 ≤60 MB, link YouTube/Vimeo, avviso file in uso), moduli → «Richieste dal sito» (sponsor/expo → azienda + trattativa se abilitato, senza duplicati; nessuna email per la Demo protetta), reindirizzamenti al cambio indirizzo, collisioni pagina/evento, sitemap `/api/public/cms-sitemap.xml` (Demo esclusa), noindex Demo.
- API pubblica: `/api/public/cms/{org}[/{a}[/{b}]]`; `{cms: null}` = resta il sito precedente (migrazione non distruttiva, `disattiva` ripristina).
- Frontend: `components/cms/Site.jsx` (resa pubblica, SEO, 404), `components/cms/blocks.jsx` (34 blocchi), `pages/web/Cms.jsx` (gestione), `pages/web/CmsBuilder.jsx` (editor a 3 colonne).
- Demo sviluppo: `scripts/demo_cms_seed.py` → Bologna City Run 2027, 17 pagine, Sport Modern, attivo.
- Test: `tests/web_cms.py` 65/65 (due org con slug evento «cityrun»), event_web 45/45, race_site 38/38, race_org_urls 28/28, race_urls 37/37; testing agent iterazione 250 (5 rilievi UI corretti e riverificati).
- Da fare: verifica Lighthouse; nuovo giro del testing agent su cambio template/menu/libreria dall'interfaccia e drag&drop; struttura multilingua solo predisposta (`impostazioni.lingua`); esecuzione su Aruba solo con autorizzazione.

## Event Web — menu unificato «Website builder» (dicembre 2026, solo sviluppo)
- Menu laterale: Dashboard, Website builder, Libreria multimediale, Richieste ricevute, Sponsor & Partner, Impostazioni (in basso: Vai a Event Race, Visualizza sito pubblico, Vai a CRMEvent).
- `pages/web/Builder.jsx`: `WebBuilder` (scheda organizzazione + schede eventi, dialogo di migrazione non distruttiva), `WebMedia`, `WebRequests`. Fonte unica `GET /api/web/builder` (race_site.py): stato del sito pubblico (`sito_stato`/`pubblicato`) distinto dallo stato CMS (`cms`: null = editor precedente, attivo true/false).
- «Modifica sito web» apre l'editor a tre colonne sulla homepage; siti non migrati → dialogo «Passa al nuovo editor» / «Continua con l'editor precedente».
- `/gestione/web/eventi` → `/web/cms`; `/gestione/web/sito` → `/web/impostazioni` (IdentityCard ora in Impostazioni). Editor precedente ancora raggiungibile su `/gestione/web/eventi/:id`.
- Test: iterazione 251 (backend 3/3, frontend 13/13 scenari). In Demo sviluppo «Christmas Run 2026» è stato migrato al CMS (in preparazione, non pubblicato).

## Website builder — parità dei contenuti, logo e header (dicembre 2026, solo sviluppo)
- Migrazione (`web_cms.legacy_blocks`): ogni blocco ricorda la sezione di origine (`origine`); `info` → blocco `info_evento` (dati Event Race + voci manuali), `contatti` → blocco `contatti` (dati organizzazione), presentazione vuota → descrizione dell'evento. `GET /web/cms/sites/{id}` restituisce `legacy` (contenuti del sito precedente, calcolati al volo, non duplicati). `POST …/pages` accetta `blocchi`.
- `blocks.jsx`: `PRESETS` (23 contenuti pronti: presentazione, programma, info utili, pacco gara, ritiro, quote, distanze, percorsi, regolamento, servizi, ristori, deposito borse, parcheggi, come arrivare, dove dormire, expo, premiazioni, FAQ, news, gallery, sponsor, contatti), `presetBlock` (recupera i contenuti precedenti), `sourceOf` (provenienza dei blocchi dinamici + collegamento alla configurazione di origine).
- Editor: gruppo «Informazioni dell'evento» nella colonna sinistra; riquadro «Dati automatici da…» nell'ispettore. Pagine: dialogo «Nuova pagina» con modelli.
- Sito pubblico: rimossa la barra di gestione (`ManageBar`) da tutti i siti; logo 76/60/48 px (computer/tablet/smartphone) configurabile in Grafica (altezze, posizione sinistra/centro, spazio dal menu, altezza header, logo alternativo sopra la copertina); firma «Powered by CRMEvent» disattivabile; anteprima grafica con selettore Computer/Tablet/Smartphone.
- Demo sviluppo (`demo_cms_seed.py`, passo `demo_seed: 2`): 21 pagine, nuove «Informazioni utili», «Pacco gara», «Expo Village», «Premiazioni», blocco informazioni principali in home, contatti dell'organizzazione.
- Test: `tests/web_cms.py` 70/70; testing agent iterazione 252 (9/9 scenari). Non ancora nel CMS: copertina specifica per smartphone e interruttore «mostra posti» del vecchio editor. Lighthouse ancora da eseguire.

## Menu → sezioni di pagina (dicembre 2026, solo sviluppo)
- `web_cms.anchors()`: ogni blocco ha `stile.ancora` univoco nella pagina, generato dal titolo e stabile (salvataggio pagina + `fix_anchors` una tantum per le pagine esistenti). `GET /web/cms/sites/{id}/sections` → sezioni per pagina. Voce di menu `sezione` salva `block_id` (compatibile con il vecchio `ancora` scritto a mano); l'API pubblica restituisce `url` con `#ancora` e `ancora` se la sezione è nella pagina corrente.
- `Site.jsx`: scorrimento fluido con compensazione header (`scroll-margin-top: var(--hh)`), arrivo da altra pagina, voce attiva durante lo scorrimento, chiusura menu mobile. `Cms.jsx`: menu a tendina delle sezioni (`cms-menu-section`).
- Test: `tests/web_cms.py` 74/74; verifica a schermo su /bolognarunningevents (desktop, mobile, link diretto). Testing agent non rilanciato.

## Pulsante «Torna in alto» (dicembre 2026, solo sviluppo)
- `Site.jsx`: `cms-back-top`, visibile da 300 px di scorrimento, colori dei pulsanti del tema, si alza sopra `cookie-banner` se presente; disattivabile in Grafica (`tema.torna_su = "no"`, attivo di default). Verificato a schermo sui 3 template (390 px) e su Sport Modern a 820/1440 px; spostamento sopra il banner cookie non verificato (banner non comparso in anteprima).

## Collegamenti alle sezioni: sistema unico (dicembre 2026, solo sviluppo)
- `blocks.jsx`: `CmsLink` (unico componente per menu, sottomenu, footer e pulsanti dei blocchi; mantiene `?anteprima`) e `anchorOf(blocks, block_id, nome)`; stessa regola nel backend (`web_cms.anchor_of`) per il menu. Destinazione per `btn_blocco`/`block_id` (resiste a riordino e cambio titolo); i vecchi nomi scritti a mano (`btn_ancora`, `ancora`) vengono riconosciuti per identificativo, titolo o tipo di blocco (es. «calendario-eventi» → blocco Calendario eventi).
- Editor: campo «Sezione» a tendina (`cms-field-section`), «Indirizzo» nascosto se la destinazione è Iscrizioni o Sezione (campi condizionali: 5º elemento della definizione).
- Verificato a schermo su /bolognarunningevents: pubblicato 1440/820/390, anteprima con nome vecchio e blocchi riordinati, editor. `tests/web_cms.py` 74/74. Testing agent non rilanciato.

## Libreria unica, colore del menu, News condivise (dicembre 2026, solo sviluppo)
- **Libreria multimediale unica** (`web_media`, API `/api/web/cms/media`, permesso `any_editor` = Event Web o Event Race): `components/media/Media.jsx` (`Media`, `ImagePicker` con Seleziona dalla libreria / Carica nuova / Rimuovi). `ImagePicker` sostituisce `ImageUpload` in Event Race (logo, copertina, percorsi, prodotti, sponsor, sito) e nei campi immagine del CMS. Caricamento dal campo: `conserva=1` (PNG/JPG restano nel formato originale, per le email). `media_sync`: una tantum per organizzazione le immagini già presenti in `files` entrano in libreria (cartella «Caricati in precedenza»), senza copiare i file. Voce «Libreria multimediale» anche nel menu Event Race (`/gestione/race/libreria`).
- **Colore del menu** (`Site.jsx`): voci, sottomenu, frecce, hamburger e menu mobile usano `--mc` = `tema.menu_colore` o colore primario; se il contrasto con lo sfondo è < 3:1 si usa bianco/scuro. Attiva: sottolineata e più marcata; hover: attenuata. Campo «Colore del menu» in Grafica.
- **News condivise** (`backend/site_news.py`, collezione `site_news`; API `/api/site-news`, pubblica `/api/public/race-news/{race_id}?dove=`): gestione unica `pages/web/News.jsx` aperta da `/gestione/web/news` e `/gestione/race/news`. Stati bozza/programmata/pubblicata/archiviata (programmata = data futura, diventa visibile da sola), destinazioni `web_dove` (home_org, home_evento, pagina_news, blocchi) e `race_dove` (evento, iscrizioni, area). Nessuna email. Contenuto con sintassi semplice resa in modo sicuro (`components/cms/rich.jsx`). Sito: blocco News (fonte «sito») + articolo `?news=slug`; Event Race: `components/race/NewsStrip.jsx` in iscrizioni, pagina ordine e sito evento precedente. Recupero una tantum (`sync`, v2) delle news di `organizations.sito.news`, `web_sites.news` e dei blocchi News manuali (che passano a fonte «sito»), senza duplicati; gli originali restano.
- Test: `tests/site_news.py` 34/34, `tests/web_cms.py` 74/74, testing agent iterazione 253 (9/9, nessun rilievo).
- Limiti: niente campi immagine in Comunicazioni/locandine (non esistono campi dedicati); le immagini caricate dal resto di CRMEvent (fuori da Event Web/Race) non entrano in libreria dopo il recupero iniziale; articolo news senza URL proprio (`?news=`), quindi non in sitemap.

## News sul sito pubblico: correzione e blocco configurabile (dicembre 2026, solo sviluppo)
- Causa: i siti evento mostravano solo le news associate all'evento, escludendo quelle generali dell'organizzazione (Event Race invece le includeva). Ora `site_news.web_list` per un sito evento = news dell'evento + news generali, sempre filtrate dalle destinazioni; limiti alzati (500 web, 30 race).
- Blocco News (`blocks.jsx` `NewsBlock`): numero (2/3/4/6/9/tutte con paginazione a 9), colonne 1-4 responsive, griglia/carosello/elenco, ordinamento, solo in evidenza, categoria, data, lunghezza anteprima, pulsanti «Leggi di più» e «Tutte le news». Blocchi esistenti senza impostazioni: tutte le notizie, 3 colonne.
- Pagina News automatica `{sito}/news` se il sito non ne ha una; dettaglio `{sito}/news/{slug}` (API `/public/cms/{org}/news/{slug}` e `/public/cms/{org}/{evento}/news/{slug}`, route `/:org/:evento/:pagina/:extra`), SEO dell'articolo, sitemap; i vecchi `?news=` reindirizzano.
- Demo sviluppo: le 4 news abilitate anche per homepage evento ed Event Race. Verificato a schermo su BCR (home, pagina news, dettaglio, mobile, iscrizioni). Non verificati a schermo: carosello, elenco, paginazione, altri due template.

## Supporto: accesso alle conversazioni (dicembre 2026, solo sviluppo)
- `GET /support/conversations/{id}`: proprietario o Super Admin (prima: proprietario o qualunque admin di organizzazione, Super Admin escluso). Accesso del Super Admin a conversazioni altrui registrato in audit (`support_conversation_viewed`). Stessa regola su `/support/feedback` e `/support/ticket`. Verificato via API con Super Admin (anche con X-Org-Id), due admin di organizzazione, anonimo.
- Event AI Assistant: solo analisi consegnata; sviluppo non iniziato. Richiesto: nessuna nuova voce di menu, ampliare Supporto con 11 linguette (Dashboard AI, Conversazioni CRMEvent, Conversazioni Event AI, Knowledge Base, FAQ, Richieste funzionalità, Insights, Configurazione AI, Organizzazioni, Consumi e costi, Registro errori). In attesa di decisioni: chi paga i consumi pubblici, conservazione conversazioni pubbliche, Demo.

## Event AI Assistant — prima versione (dicembre 2026, solo sviluppo)
- `backend/event_ai.py` (montato da `race_site.py`): motore unico `ask(canale, system, prompt, org_id, race_id)` usato anche da `support_service` (canale `interno`); registro `ai_usage` (canale, org, modello, token STIMATI, costo stimato con prezzi configurabili, ms, esito/errore); `ai_config` (modello per canale, tetti, prezzi, interruttore globale); `ai_orgs` (attivazione per organizzazione, tetto, benvenuto, risposte aggiuntive).
- Pubblico: `GET /api/public/ai/status`, `POST /api/public/ai/chat` — contesto solo da payload pubblico del sito + pagine CMS pubblicate + news pubblicate; limite 20 domande/ora per IP o sessione, 500 caratteri, tetto mensile (300, Demo 50); conversazioni in `ai_public_conversations` con TTL 90 giorni. Widget `components/ai/AiChat.jsx` nei siti CMS e nella pagina iscrizioni.
- Super Admin: `/api/support/ai/{overview,config,orgs,usage,errors,public-conversations}`; `pages/SupportAi.jsx`; Supporto con 11 linguette. Accessi alle conversazioni registrati in audit.
- Demo sviluppo: Event AI attivo. Test: `tests/event_ai.py` 24/24; test_iter4_support 13/13.
- Mancano: pannello dell'organizzatore (benvenuto/risposte/domande senza risposta), widget sui siti con editor precedente, inoltro a «Richieste dal sito», token reali, testing agent.

## Editor visuale dei testi (dicembre 2026, solo sviluppo)
- `components/cms/rich.jsx`: `RichEditor` (contentEditable + barra: grassetto, corsivo, sottolineato, titolo, sottotitolo, elenchi, allineamento, collegamento, rimuovi formattazione; scorciatoie Ctrl/Cmd+B/I/U; incolla come testo), `sanitize` (solo p, br, strong, em, u, ul, ol, li, h2, h3, a con href verificato, text-align), `Rich` (resa: HTML filtrato; testi precedenti semplici invariati; news vecchie con sintassi ** - ## convertite al volo), `plain`.
- Usato in: campi di testo lungo dei blocchi del Website builder, editor del sito precedente, descrizione evento e percorsi di Event Race, contenuto delle News. Stile `.rt` in `index.css`.
- Backend: `site_news.plain` per anteprime, SEO articolo e contesto Event AI. Il filtro è applicato in resa (frontend); il backend non filtra l'HTML salvato.
- Verificato a schermo: news creata con grassetto/elenco/titolo centrato, resa pubblica, tentativo di script/onerror/javascript: neutralizzato, news vecchie invariate, editor presente nel builder e in Event Race. Non verificati: salvataggio dal builder e da Event Race, mobile, testing agent.

## Social network nel footer (dicembre 2026, solo sviluppo)
- `footer.social = [{rete, url, attivo}]` (facebook, instagram, linkedin, youtube, tiktok, x, strava, whatsapp) e `footer.social_org` (sito evento: usa i social del sito dell'organizzatore). Backend `web_cms.footer_social`: solo reti note, attive, URL https; restituito in `cms.footer.social` e in `site_get.footer_social` (bozza). Frontend `components/cms/social.jsx` (`SocialEditor` con trascinamento/frecce, `SocialIcons` con icone react-icons fa6), scheda «Menu di navigazione» › Footer con anteprima; `Site.jsx` footer.
- Verificato a schermo su Demo (bozza, non pubblicata): attiva/disattiva, aggiungi, trascina, elimina, anteprima evento a 1440 e 390 px con social dell'organizzatore. web_cms 74/74. Nelle bozze Demo restano social di esempio (WhatsApp, Instagram, Strava).
