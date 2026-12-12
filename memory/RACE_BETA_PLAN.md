# CRMEvent Race (Event Race) — Piano di pubblicazione Beta

Stato: PREPARATO, NON ESEGUITO. Nessun deploy, nessun salvataggio su GitHub, nessuna modifica ad Aruba/DNS/SSL/Stripe senza autorizzazione.

## 1. Modifiche al database (solo aggiunte, nessuna migrazione dei dati esistenti)
Nuove collezioni, create automaticamente al primo utilizzo:
- `org_services` — abilitazione del modulo per organizzazione (assente = disattivato)
- `race_events` — configurazione iscrizioni, collegata a `events` tramite `event_id`
- `race_orders`, `race_registrations` — ordini e partecipanti
- `race_counters` — contatori atomici dei posti e delle fasce di prezzo
- `race_locks` — prevenzione iscrizioni duplicate
- `race_errors` — registro errori per il monitoraggio (senza dati personali)
- `race_payment_accounts` — predisposta per Stripe Connect (vuota)

Indici creati all'avvio del backend (`RACE["ensure_indexes"]`): `race_events.slug` (unico), `race_events.(org_id,event_id)` (unico), `race_events.sottodominio` (unico parziale), `race_orders.token` (unico), `race_orders.(race_id,stato,hold_expires_at)`, `race_registrations.(org_id,race_id,created_at)`, `race_errors.at`.

Collezioni esistenti: nessun campo modificato. Gli eventi creati da Race vengono salvati in `events` con `origine: "race"`. La prova CRMEvent da «Scopri CRMEvent» scrive `organizations.saas` solo se assente.

Non trasferire il database di sviluppo. Non eseguire `scripts/race_demo_seed.py` né i file `tests/*` in produzione.

## 2. Variabili di ambiente (backend di produzione)
| Variabile | Valore Beta | Note |
|---|---|---|
| `RACE_PAYMENTS_MODE` | `off` (o assente) | Solo iscrizioni gratuite. `simulazione` è ammesso solo in sviluppo. |
| `RACE_SUBDOMAIN_DOMAIN` | `crmevent.it` | Mostra il campo «Indirizzo web dedicato». |
| `RACE_SUBDOMAINS_ACTIVE` | `false` | Portare a `true` solo dopo DNS wildcard + SSL wildcard + nginx. |

Nessuna nuova variabile per il frontend. Nessuna variabile Stripe modificata. Dipendenza Python `qrcode` già presente in `requirements.txt` (verificare che la riga `litellm @ https://...` NON sia presente, vedi `deploy_requirements_notes.md`).

## 3. Sottodomini (es. https://demorace.crmevent.it)
Lato applicazione: pronto e testato (scelta, unicità, nomi riservati, risoluzione evento/organizzazione, 404 per bozze/modulo disattivato). Il frontend riconosce `<nome>.crmevent.it` e mostra la pagina dell'evento; le API restano su `api.crmevent.it` (CORS già previsto per `*.crmevent.it`). I cookie di sessione sono legati all'host API, non condivisi con i sottodomini.

Da fare sul server Aruba (NON eseguito):
1. DNS: record `*.crmevent.it` verso l'IP del server (i record espliciti esistenti — `www`, `api`, posta — restano prioritari).
2. Certificato SSL wildcard `*.crmevent.it` (Let's Encrypt con verifica DNS-01, oppure certificato wildcard acquistato).
3. nginx: nuovo blocco `server_name *.crmevent.it;` che serve la stessa build del frontend di `crmevent.it` con `try_files $uri $uri/index.html /index.html;` e il certificato wildcard. I blocchi con nome esplicito (`crmevent.it`, `www`, `api`) hanno precedenza.
4. `nginx -t && systemctl reload nginx`, poi `RACE_SUBDOMAINS_ACTIVE=true` e riavvio backend.
5. Verifica: `https://demorace.crmevent.it` da computer e smartphone; nome inesistente → pagina «non disponibile».

Fino ad allora resta attiva la route pubblica `https://crmevent.it/iscrizioni/<evento>`.

## 4. Piano di backup (prima del deploy)
1. Database: `mongodump --uri "$MONGO_URL" --db "$DB_NAME" --gzip --archive=/opt/crmevent/backups/pre-race-beta-$(date +%F-%H%M).gz` e verifica dimensione/integrità (`mongorestore --dryRun`).
2. Codice: annotare il commit attualmente in produzione (`git rev-parse HEAD` in `/opt/crmevent`) e creare un tag `pre-race-beta`.
3. Configurazioni: copia di `backend/.env`, del file di servizio systemd e della configurazione nginx.
4. Build frontend attuale: copia della cartella servita da nginx.

## 5. Pubblicazione su Aruba (dopo autorizzazione)
1. Salvare la versione stabile su GitHub («Save to Github»).
2. Aggiungere le 3 variabili in `backend/.env` di produzione (§2).
3. Avviare il deploy con la procedura esistente (GitHub Actions → `/opt/crmevent/backend/deploy-backend.sh`, con controllo di readiness e rollback automatico).
4. Build e pubblicazione del frontend con la procedura esistente.
5. Nessuna migrazione manuale: gli indici si creano all'avvio.
6. Event Race resta disattivato per tutte le organizzazioni.
7. Super Admin → Moduli e Attivazioni → Event Race · Beta → attivare solo l'organizzazione interna.
8. Eseguire la checklist del §7.

## 6. Rollback
- Immediato, senza deploy: disattivare Event Race dal Super Admin (le pagine pubbliche diventano irraggiungibili, i dati restano).
- Codice: ridistribuire il tag `pre-race-beta` (backend e frontend) con la procedura esistente.
- Database: non necessario per il rollback del codice (le nuove collezioni vengono ignorate dalla versione precedente). Solo in caso di danno ai dati: `mongorestore --gzip --archive=<backup> --drop` in finestra di manutenzione.
- Variabili: rimuovere le 3 variabili `RACE_*` (facoltativo).

## 7. Checklist dopo il deploy
- [ ] Accesso al gestionale CRMEvent (organizzatore esistente)
- [ ] Accesso Super Admin
- [ ] Organizzazioni esistenti: dashboard, eventi, staff
- [ ] Abbonamenti: pagina abbonamento e stato piani invariati
- [ ] Event Race disattivato per tutte le organizzazioni
- [ ] Attivazione per l'organizzazione interna; voce «CRMEvent Race · Beta» visibile senza nuovo login
- [ ] Eventi esistenti proposti in «Nuovo evento» (collegamento a evento CRMEvent)
- [ ] Creazione di un nuovo evento e configurazione della pagina pubblica (logo, copertina, colore)
- [ ] Pubblicazione di un evento gratuito di prova
- [ ] Iscrizione gratuita da computer e da smartphone
- [ ] Iscritto visibile nel backend; contatori aggiornati
- [ ] Email di conferma ricevuta su un indirizzo di test autorizzato
- [ ] «Scopri CRMEvent» (solo per organizzazione impostata «Solo Race»)
- [ ] Quote a pagamento: pubblicazione bloccata con messaggio chiaro; nessun pagamento di prova disponibile
- [ ] Disattivazione e riattivazione del modulo: dati conservati
- [ ] Event Planner, Event Map, Control Room funzionanti
- [ ] Monitoraggio Event Race: nessun errore API; log backend senza errori (`journalctl -u crmevent-backend`)

## 8. Stripe Connect (non attivo)
Struttura predisposta: `race_orders.pagamento` (provider, provider_ref, commissione, commissioni_a_carico), `race_payment_accounts`, `GET /api/race/payments/account`. Da sviluppare dopo l'attivazione di Connect in modalità test: onboarding ospitato, Direct Charges sul conto collegato, `application_fee_amount` per la piattaforma, commissioni configurabili dal Super Admin per organizzazione ed evento, sezione «Pagamenti e conto corrente». Nessun codice degli abbonamenti CRMEvent è stato modificato.
