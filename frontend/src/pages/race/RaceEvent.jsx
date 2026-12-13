import { CommsPanel } from "@/components/race/Comms";
import { DangerZone } from "@/components/race/EventAdmin";
import { useEffect, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Copy, ArrowLeft, ArrowRight, Check, CalendarDays, MapPin, ExternalLink, AlertTriangle, SlidersHorizontal } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { useRaceEvent, longDate, eur, rp, wp, useStatus } from "@/lib/race";
import { Btn, Card, Pill, Meter, SaveState, DemoTag, Toggle } from "@/components/race/ui";
import { EventInfo, EnrollSettings, CoursesEditor, PricesEditor } from "@/components/race/Editors";
import { FormBuilder } from "@/components/race/FormBuilder";
import { PaymentsInfo, PublishPanel, RegistrationsTable } from "@/components/race/Panels";
import { BibsPanel } from "@/components/race/Bibs";
import { ShopPanel } from "@/components/race/Shop";
import { SponsorPanel } from "@/components/race/Sponsors";
import { PreviewButtons } from "@/components/race/Preview";
import { Globe } from "lucide-react";

const STEPS = ["Evento", "Iscrizioni", "Modulo", "Pagamenti", "Pubblica"];

function ModeSwitch({ race, patch }) {
  const adv = race.mode === "avanzata";
  return (
    <Card title="Modalità di configurazione" testid="race-mode">
      <Toggle checked={adv} onChange={(v) => patch("mode", v ? "avanzata" : "semplice")} testid="race-mode-toggle" label={adv ? "Modalità avanzata attiva" : "Modalità semplice attiva"}
        hint={adv ? "Per gare con più percorsi e categorie: età, dislivello, categorie, quote riservate e domande condizionali." : "Mostra solo l'essenziale. Passa alla modalità avanzata per gare competitive con più percorsi e categorie."} />
      {!adv && race.advanced_active?.length > 0 && (
        <div className="mt-4 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900" data-testid="race-mode-warning"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>Restano attive alcune impostazioni avanzate, ora nascoste ma non eliminate: <b>{race.advanced_active.join(", ")}</b>.</span></div>
      )}
    </Card>
  );
}

function Shell({ ctx, children, right }) {
  const navigate = useNavigate();
  const { race } = ctx;
  const [dup, setDup] = useState(false); const webOn = !!useStatus()?.web?.can_manage;
  const duplicate = async () => {
    setDup(true);
    const prodotti = (race.prodotti_catalogo || []).length > 0 && window.confirm("Vuoi copiare anche il catalogo di prodotti e servizi?\n\nOK = copia anche i prodotti · Annulla = duplica senza prodotti.\nOrdini, vendite e consegne non vengono mai copiati.");
    try { const { data } = await api.post(`/race/events/${race.id}/duplicate`, null, { params: { prodotti, sponsor: window.confirm("Nuova edizione: vuoi copiare anche gli sponsor dell'evento?\n\nOK = copia (resteranno nascosti finché non li verifichi) · Annulla = non copiare.\nIscritti, ordini, pettorali e vendite non vengono mai copiati.") } }); toast.success("Evento duplicato: controlla date e quote prima di pubblicare"); navigate(`/race/eventi/${data.id}/guida`); }
    catch (e) { toast.error(formatApiError(e.response?.data?.detail)); }
    setDup(false);
  };
  return (
    <div>
      <button onClick={() => navigate(rp("eventi"))} className="mb-3 inline-flex items-center gap-1.5 text-sm font-semibold text-slate-500 hover:text-slate-900" data-testid="race-back"><ArrowLeft className="h-4 w-4" />Tutti gli eventi</button>
      <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2"><h1 className="font-display text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl" data-testid="race-event-title">{race.evento?.nome || "Nuovo evento"}</h1><Pill value={race.stato} />{race.demo && <DemoTag />}</div>
          <p className="mt-1 flex flex-wrap items-center gap-x-3 text-sm text-slate-500">{race.evento?.data_inizio && <span className="inline-flex items-center gap-1"><CalendarDays className="h-3.5 w-3.5" />{longDate(race.evento.data_inizio)}</span>}{race.evento?.citta && <span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5" />{race.evento.citta}</span>}</p>
        </div>
        <div className="flex items-center gap-3"><SaveState saving={ctx.saving} error={ctx.error} savedAt={ctx.savedAt} />{webOn && race.id && <Btn variant="ghost" onClick={() => navigate(wp(`eventi/${race.id}`))} data-testid="race-to-web"><Globe className="h-4 w-4" />Gestisci sito web</Btn>}<Btn variant="ghost" onClick={duplicate} disabled={dup} data-testid="race-duplicate"><Copy className="h-4 w-4" />Duplica</Btn>{right}</div>
      </div>
      {children}
    </div>
  );
}

export function RaceWizard() {
  const { id } = useParams();
  const navigate = useNavigate();
  const ctx = useRaceEvent(id);
  const [step, setStep] = useState(0);
  const { race, patch } = ctx;
  if (!race) return <div className="h-64 animate-pulse rounded-2xl bg-slate-100" data-testid="race-loading" />;
  const go = async (n) => { if (await ctx.flush()) { setStep(n); window.scrollTo(0, 0); } };
  return (
    <Shell ctx={ctx} right={<button onClick={() => navigate(rp(`eventi/${id}`))} className="text-sm font-semibold text-slate-500 hover:text-slate-900" data-testid="race-wizard-exit">Esci dalla guida</button>}>
      <ol className="mb-6 flex items-center gap-1 sm:gap-2" aria-label="Passaggi" data-testid="race-steps">
        {STEPS.map((s, i) => (
          <li key={s} className="flex flex-1 items-center gap-1 sm:gap-2">
            <button type="button" onClick={() => go(i)} aria-current={i === step ? "step" : undefined} data-testid={`race-step-${i}`}
              className={`flex w-full items-center gap-2 rounded-xl border px-2 py-2 text-left text-xs font-semibold transition-colors sm:px-3 sm:text-sm ${i === step ? "border-[#ff5a3c] bg-[#ff5a3c]/5 text-slate-900" : i < step ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-slate-200 bg-white text-slate-500"}`}>
              <span className={`grid h-6 w-6 shrink-0 place-items-center rounded-full text-xs font-bold ${i === step ? "bg-[#ff5a3c] text-white" : i < step ? "bg-emerald-500 text-white" : "bg-slate-200 text-slate-600"}`}>{i < step ? <Check className="h-3.5 w-3.5" /> : i + 1}</span>
              <span className="hidden truncate sm:inline">{s}</span>
            </button>
          </li>
        ))}
      </ol>
      <p className="mb-3 text-sm font-semibold text-slate-500 sm:hidden">Passaggio {step + 1} di 5 · {STEPS[step]}</p>
      <div className="space-y-5">
        {step === 0 && <EventInfo race={race} patch={patch} />}
        {step === 1 && <><CoursesEditor race={race} patch={patch} /><PricesEditor race={race} patch={patch} /><EnrollSettings race={race} patch={patch} /></>}
        {step === 2 && <FormBuilder race={race} patch={patch} />}
        {step === 3 && <PaymentsInfo race={race} patch={patch} />}
        {step === 4 && <PublishPanel race={race} setRace={ctx.setRace} flush={ctx.flush} />}
      </div>
      <div className="mt-6 flex items-center justify-between">
        <Btn variant="ghost" onClick={() => go(step - 1)} disabled={step === 0} data-testid="race-wizard-prev"><ArrowLeft className="h-4 w-4" />Indietro</Btn>
        {step < 4 ? <Btn onClick={() => go(step + 1)} data-testid="race-wizard-next">Avanti<ArrowRight className="h-4 w-4" /></Btn>
          : <Btn variant="dark" onClick={() => navigate(rp(`eventi/${id}`))} data-testid="race-wizard-done">Vai all'evento<ArrowRight className="h-4 w-4" /></Btn>}
      </div>
    </Shell>
  );
}

// Sezioni dell'evento raggruppate: su schermi grandi vanno a capo (nessuno scorrimento orizzontale), su smartphone diventano un menu.
const NAV = [["Evento", [["panoramica", "Panoramica"], ["informazioni", "Informazioni evento"], ["percorsi", "Percorsi e categorie"], ["prezzi", "Prezzi e promozioni"], ["modulo", "Modulo di iscrizione"]]],
  ["Iscritti", [["iscrizioni", "Iscrizioni"], ["partecipanti", "Partecipanti"], ["pettorali", "Pettorali"], ["pagamenti", "Ordini e pagamenti"]]],
  ["Extra", [["sponsor", "Sponsor & Partner"], ["prodotti", "Prodotti e servizi"], ["comunicazioni", "Comunicazioni"]]],
  ["Online", [["pubblicazione", "Pubblicazione"]]]];
const ALIAS = { configurazione: "informazioni" };

export default function RaceEvent() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [sp, setSp] = useSearchParams();
  const raw = sp.get("tab") || "panoramica"; const tab = ALIAS[raw] || raw; const webOn = !!useStatus()?.web?.can_manage;
  const ctx = useRaceEvent(id);
  const [events, setEvents] = useState([]);
  useEffect(() => { api.get("/race/events").then(({ data }) => setEvents(data)).catch(() => {}); }, []);
  const { race, patch } = ctx;
  if (!race) return <div className="h-64 animate-pulse rounded-2xl bg-slate-100" data-testid="race-loading" />;
  const setTab = async (t) => { if (t === "partecipanti") { if (await ctx.flush()) navigate(rp("partecipanti")); return; } if (await ctx.flush()) { if (t === "panoramica" || t === "iscrizioni") ctx.reload(); setSp(t === "panoramica" ? {} : { tab: t }, { replace: true }); } };
  const d = race.disponibilita || {};
  return (
    <Shell ctx={ctx} right={events.length > 1 && (
      <select aria-label="Cambia evento" value={id} onChange={(e) => navigate(rp(`eventi/${e.target.value}`))} className="h-10 max-w-[200px] rounded-lg border border-slate-300 bg-white px-2 text-sm font-semibold text-slate-700" data-testid="race-event-switch">
        {events.map((e) => <option key={e.id} value={e.id}>{e.evento?.nome}</option>)}</select>)}>
      <label className="mb-5 block md:hidden"><span className="sr-only">Sezione dell'evento</span><select value={tab} onChange={(e) => setTab(e.target.value)} className="h-12 w-full rounded-xl border border-slate-300 bg-white px-3 text-base font-semibold text-slate-900" data-testid="race-tab-select">{NAV.map(([g, items]) => <optgroup key={g} label={g}>{items.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</optgroup>)}</select></label>
      <div className="mb-5 hidden flex-wrap gap-x-6 gap-y-3 rounded-2xl border border-slate-200 bg-white p-3 md:flex" role="tablist" aria-label="Sezioni dell'evento" data-testid="race-tabs">
        {NAV.map(([g, items]) => <div key={g} className="min-w-0"><p className="mb-1 px-2 text-[10px] font-bold uppercase tracking-widest text-slate-400">{g}</p><div className="flex flex-wrap gap-1">
          {items.map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)} data-testid={`race-tab-${k}`}
            className={`whitespace-nowrap rounded-lg px-3 py-2 text-sm font-semibold transition-colors ${tab === k ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"}`}>{l}</button>)}</div></div>)}
      </div>
      <div className="space-y-5">
        {tab === "panoramica" && <>
          {race.stato === "bozza" && <Card testid="race-draft-banner"><div className="flex flex-wrap items-center justify-between gap-3"><div><p className="font-display text-lg font-bold text-slate-900">Le iscrizioni non sono ancora pubblicate</p><p className="text-sm text-slate-500">Puoi completare i dati dalle sezioni qui sopra oppure, se preferisci, riprendere la configurazione guidata: i dati sono gli stessi.</p></div><span className="flex flex-wrap gap-2"><Btn variant="ghost" onClick={() => navigate(rp(`eventi/${id}/guida`))} data-testid="race-resume-wizard">Riprendi la configurazione guidata<ArrowRight className="h-4 w-4" /></Btn><Btn onClick={() => setTab("pubblicazione")} data-testid="race-go-publish">Vai alla pubblicazione</Btn></span></div></Card>}
          <div className="grid gap-5 lg:grid-cols-3">
            <Card title="Iscritti" className="lg:col-span-2" testid="race-overview-counts">
              <Meter used={d.occupati || 0} max={d.max} testid="race-overview-meter" />
              <div className="mt-5 grid grid-cols-2 gap-3">
                <button type="button" onClick={() => setSp({ tab: "iscrizioni", stato: "confermata" })} className="rounded-xl bg-emerald-50 p-4 text-left hover:bg-emerald-100" data-testid="race-count-confermate"><span className="block text-xs font-semibold uppercase tracking-wide text-emerald-800">Confermate</span><span className="font-display text-3xl font-extrabold text-emerald-900">{race.conteggi?.confermate ?? 0}</span></button>
                <button type="button" onClick={() => setSp({ tab: "iscrizioni", stato: "in_attesa" })} className="rounded-xl bg-amber-50 p-4 text-left hover:bg-amber-100" data-testid="race-count-attesa"><span className="block text-xs font-semibold uppercase tracking-wide text-amber-800">In attesa di pagamento</span><span className="font-display text-3xl font-extrabold text-amber-900">{race.conteggi?.in_attesa ?? 0}</span><span className="block text-xs text-amber-800">Posti riservati temporaneamente</span></button>
              </div>
              {(race.percorsi || []).length > 1 && <div className="mt-5 space-y-3">{race.percorsi.map((p) => <div key={p.id}><p className="mb-1 text-sm font-semibold text-slate-700">{p.nome}</p><Meter used={d.percorsi?.[p.id]?.occupati || 0} max={p.max} /></div>)}</div>}
            </Card>
            <Card title="Quote in vendita" testid="race-overview-prices">
              <ul className="space-y-3">{(race.quote || []).filter((q) => q.attiva !== false).map((q) => { const st = race.quote_stato?.[q.id] || {}; return (
                <li key={q.id} className="flex items-start justify-between gap-3 text-sm"><div><span className="font-semibold text-slate-900">{q.nome}</span><span className="block text-xs text-slate-500">{st.vendute || 0} vendute{st.prossima ? ` · poi ${eur(st.prossima.prezzo)}` : ""}</span></div><span className="font-display font-bold text-slate-900">{eur(st.prezzo)}</span></li>); })}</ul>
            </Card>
          </div>
          {race.completamento && <Card title="Completamento della configurazione" testid="race-completeness"><div className="flex items-center gap-4"><div className="h-2.5 flex-1 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-emerald-500 transition-[width]" style={{ width: `${race.completamento.percento}%` }} /></div><span className="font-display text-lg font-bold text-slate-900" data-testid="race-completeness-pct">{race.completamento.percento}%</span></div>
            {race.completamento.mancanti.length > 0 ? <><p className="mt-3 text-sm text-slate-600">Informazioni ancora da inserire (puoi pubblicare anche senza quelle facoltative):</p><ul className="mt-2 flex flex-wrap gap-2" data-testid="race-missing">{race.completamento.mancanti.map((m) => <li key={m}><button type="button" onClick={() => setTab(/percorsi/i.test(m) ? "percorsi" : /quota/i.test(m) ? "prezzi" : /iscrizioni/i.test(m) ? "percorsi" : "informazioni")} className="rounded-full bg-amber-50 px-3 py-1 text-sm font-semibold text-amber-900 hover:bg-amber-100">{m}</button></li>)}</ul></> : <p className="mt-3 text-sm font-semibold text-emerald-700">Tutte le informazioni principali sono state inserite.</p>}</Card>}
          <Card title="Anteprime" subtitle="Guarda il risultato prima di pubblicare: l'anteprima usa i dati salvati e non permette iscrizioni." testid="race-previews"><PreviewButtons links={race.links} token={race.preview_token} beforeOpen={ctx.flush} /></Card>
        </>}
        {tab === "iscrizioni" && <RegistrationsTable key={sp.get("stato") || "all"} raceId={id} percorsi={race.percorsi} initialStato={sp.get("stato") || ""} />}
        {tab === "sponsor" && <SponsorPanel eventId={race.event_id} show={webOn ? "tutti" : "race"} />}
        {tab === "pettorali" && <BibsPanel race={race} />}
        {tab === "comunicazioni" && <CommsPanel race={race} />}
        {tab === "prodotti" && <ShopPanel race={race} onCatalogChange={ctx.reload} />}
        {tab === "percorsi" && <><CoursesEditor race={race} patch={patch} ctx={ctx} /><EnrollSettings race={race} patch={patch} /></>}
        {tab === "prezzi" && <><PricesEditor race={race} patch={patch} /><Card testid="race-promo-soon"><p className="flex items-center gap-2 text-sm text-slate-500"><SlidersHorizontal className="h-4 w-4" />I codici sconto e le promozioni saranno disponibili con il prossimo aggiornamento.</p></Card></>}
        {tab === "modulo" && <FormBuilder race={race} patch={patch} />}
        {tab === "informazioni" && <><EventInfo race={race} patch={patch} /><ModeSwitch race={race} patch={patch} /></>}
        {tab === "pagamenti" && <><PaymentsInfo race={race} patch={patch} /><RegistrationsTable raceId={id} percorsi={race.percorsi} initialStato="" /></>}
        {tab === "pubblicazione" && <><Card title="Anteprime" testid="race-previews-pub"><PreviewButtons links={race.links} token={race.preview_token} beforeOpen={ctx.flush} /></Card><PublishPanel race={race} setRace={ctx.setRace} flush={ctx.flush} />
          {race.stato !== "bozza" && <a href={race.links?.path_iscrizioni} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#e94a2d] hover:underline" data-testid="race-open-public"><ExternalLink className="h-4 w-4" />Apri la pagina pubblica delle iscrizioni</a>}<DangerZone race={race} reload={ctx.reload} /></>}
      </div>
    </Shell>
  );
}
