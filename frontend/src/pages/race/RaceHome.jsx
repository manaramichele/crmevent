import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Plus, CalendarDays, MapPin, Users, CheckCircle2, Clock, Rocket, ChevronRight, Link2, X } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { longDate, rp } from "@/lib/race";
import { Btn, Card, Pill, Meter, DemoTag, Field, inputCls } from "@/components/race/ui";
import { EventActions } from "@/components/race/EventAdmin";

const today = () => new Date().toISOString().slice(0, 10);
const isOpen = (e) => e.stato === "pubblicato" && !(e.iscrizioni?.apertura && today() < e.iscrizioni.apertura) && !(e.iscrizioni?.chiusura && today() > e.iscrizioni.chiusura);
const FILTERS = [["tutti", "Tutti", (e) => !e.archiviato], ["preparazione", "In preparazione", (e) => !e.archiviato && e.stato === "bozza"], ["pubblicati", "Pubblicati", (e) => !e.archiviato && e.stato === "pubblicato"],
  ["aperte", "Con iscrizioni aperte", (e) => !e.archiviato && isOpen(e)], ["chiuse", "Con iscrizioni chiuse", (e) => !e.archiviato && (e.stato === "chiuso" || (e.stato === "pubblicato" && !isOpen(e)))],
  ["annullati", "Annullati", (e) => !e.archiviato && e.stato === "annullato"], ["archiviati", "Archiviati", (e) => e.archiviato]];

export function NewEventDialog({ onClose }) {
  const navigate = useNavigate();
  const [nome, setNome] = useState("");
  const [linkable, setLinkable] = useState([]);
  const [eventId, setEventId] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get("/race/linkable-events").then(({ data }) => setLinkable(data)).catch(() => {}); }, []);
  const create = async () => {
    setBusy(true);
    try { const { data } = await api.post("/race/events", eventId ? { event_id: eventId } : { nome }); navigate(rp(`eventi/${data.id}?tab=informazioni`)); }
    catch (e) { toast.error(formatApiError(e.response?.data?.detail)); setBusy(false); }
  };
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/50 p-0 sm:items-center sm:p-4" role="dialog" aria-modal="true" aria-label="Nuovo evento" data-testid="race-new-dialog">
      <div className="w-full max-w-lg rounded-t-2xl bg-white p-6 sm:rounded-2xl">
        <div className="mb-4 flex items-start justify-between"><div><h2 className="font-display text-xl font-bold text-slate-900">Nuovo evento</h2><p className="text-sm text-slate-500">Basta il nome: poi completi tutto dalla gestione dell'evento. La bozza si salva da sola.</p></div>
          <button onClick={onClose} aria-label="Chiudi" className="rounded-lg p-2 text-slate-400 hover:bg-slate-100"><X className="h-5 w-5" /></button></div>
        <Field label="Come si chiama l'evento?"><input autoFocus className={inputCls} value={nome} disabled={!!eventId} onChange={(e) => setNome(e.target.value)} onKeyDown={(e) => e.key === "Enter" && nome.trim().length > 1 && create()} placeholder="Ad esempio: Christmas Run 2027" data-testid="race-new-nome" /></Field>
        {linkable.length > 0 && (
          <Field label="Oppure attiva le iscrizioni per un evento già presente in CRMEvent" className="mt-4">
            <select className={inputCls} value={eventId} onChange={(e) => setEventId(e.target.value)} data-testid="race-new-link"><option value="">Nessuno: creo un nuovo evento</option>{linkable.map((e) => <option key={e.id} value={e.id}>{e.nome}</option>)}</select>
          </Field>
        )}
        <div className="mt-6 flex justify-end gap-2"><Btn variant="ghost" onClick={onClose}>Annulla</Btn><Btn onClick={create} disabled={busy || (!eventId && nome.trim().length < 2)} data-testid="race-new-create">Crea evento<ChevronRight className="h-4 w-4" /></Btn></div>
      </div>
    </div>
  );
}

function EventCard({ e, onChanged }) {
  const navigate = useNavigate();
  const d = e.disponibilita || {};
  const slug = rp().startsWith("/race") ? null : rp().slice(1);
  return (
    <div className="relative" data-testid={`race-event-${e.slug}`}>
    <div className="absolute right-3 top-3 z-10"><EventActions e={e} slug={slug} onChanged={onChanged} /></div>
    <button type="button" onClick={() => navigate(rp(`eventi/${e.id}`))} data-testid={`race-event-card-${e.slug}`}
      className="group w-full rounded-2xl border border-slate-200 bg-white p-5 text-left transition-shadow hover:shadow-md focus:outline-none focus-visible:ring-2 focus-visible:ring-[#ff5a3c]/50">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0"><div className="flex items-center gap-2"><h3 className="truncate font-display text-lg font-bold text-slate-900">{e.evento?.nome}</h3>{e.demo && <DemoTag />}</div>
          <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-slate-500">{e.evento?.data_inizio && <span className="inline-flex items-center gap-1"><CalendarDays className="h-3.5 w-3.5" />{longDate(e.evento.data_inizio)}</span>}{(e.evento?.citta || e.evento?.localita) && <span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5" />{e.evento.citta || e.evento.localita}</span>}</p></div>
        <span className="mr-10"><Pill value={e.archiviato ? "archiviato" : e.stato} /></span>
      </div>
      <div className="mt-4">{e.stato === "bozza" ? <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#e94a2d]">Gestisci evento<ChevronRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" /></span> : <Meter used={d.occupati || 0} max={d.max} />}</div>
    </button>
    </div>
  );
}

const Kpi = ({ icon: Icon, label, value, onClick, testid }) => (
  <button type="button" onClick={onClick} data-testid={testid} className="rounded-2xl border border-slate-200 bg-white p-4 text-left transition-shadow hover:shadow-md focus:outline-none focus-visible:ring-2 focus-visible:ring-[#ff5a3c]/50">
    <span className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500"><Icon className="h-3.5 w-3.5" />{label}</span>
    <span className="mt-1 block font-display text-3xl font-extrabold text-slate-900">{value}</span>
  </button>
);

export default function RaceHome({ onlyEvents = false }) {
  const navigate = useNavigate();
  const [dialog, setDialog] = useState(false);
  const [filter, setFilter] = useState("tutti");
  const [all, setEvents] = useState(null);
  const load = () => api.get("/race/events").then(({ data }) => setEvents(data)).catch((e) => { toast.error(formatApiError(e.response?.data?.detail)); setEvents([]); });
  useEffect(() => { load(); }, []);
  const events = all && all.filter((e) => !e.archiviato);
  const shown = (all || []).filter(FILTERS.find((f) => f[0] === filter)[2]);
  const sum = (k) => (events || []).reduce((a, e) => a + (e.conteggi?.[k] || 0), 0);
  return (
    <div data-testid={onlyEvents ? "race-events-page" : "race-home"}>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div><h1 className="font-display text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">{onlyEvents ? "Eventi" : "Dashboard"}</h1>
          <p className="mt-1 text-sm text-slate-500">{onlyEvents ? "Tutti gli eventi con iscrizioni online." : "Le tue iscrizioni online, a colpo d'occhio."}</p></div>
        <Btn onClick={() => setDialog(true)} data-testid="race-new-event"><Plus className="h-4 w-4" />Nuovo evento</Btn>
      </div>
      {!onlyEvents && events?.length > 0 && (
        <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Kpi icon={CheckCircle2} label="Iscrizioni confermate" value={sum("confermate")} onClick={() => navigate(rp("iscritti?stato=confermata"))} testid="race-kpi-confermate" />
          <Kpi icon={Clock} label="In attesa di pagamento" value={sum("in_attesa")} onClick={() => navigate(rp("iscritti?stato=in_attesa"))} testid="race-kpi-attesa" />
          <Kpi icon={Rocket} label="Eventi con iscrizioni aperte" value={events.filter((e) => e.stato === "pubblicato").length} onClick={() => navigate(rp("eventi"))} testid="race-kpi-aperti" />
          <Kpi icon={Users} label="Eventi" value={events.length} onClick={() => navigate(rp("eventi"))} testid="race-kpi-eventi" />
        </div>
      )}
      {!onlyEvents && events?.length > 0 && <button type="button" onClick={() => navigate(rp("partecipanti"))} className="mb-6 flex w-full items-center gap-3 rounded-2xl border border-slate-200 bg-white p-4 text-left transition-shadow hover:shadow-md" data-testid="race-home-contacts"><span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-slate-100 text-slate-600"><Users className="h-5 w-5" /></span><span className="min-w-0 flex-1"><span className="block font-semibold text-slate-900">Anagrafica partecipanti</span><span className="block text-sm text-slate-500">Tutte le persone iscritte ai tuoi eventi: storico, consensi ed esportazione.</span></span><ChevronRight className="h-5 w-5 text-slate-400" /></button>}
      {all?.length > 0 && <div className="mb-4 flex flex-wrap gap-2" role="tablist" aria-label="Filtra eventi" data-testid="race-filters">{FILTERS.map(([k, l, fn]) => { const n = all.filter(fn).length; return (
        <button key={k} type="button" role="tab" aria-selected={filter === k} onClick={() => setFilter(k)} data-testid={`race-filter-${k}`} className={`rounded-full border px-3 py-1.5 text-sm font-semibold transition-colors ${filter === k ? "border-slate-900 bg-slate-900 text-white" : "border-slate-200 bg-white text-slate-600 hover:border-slate-300"}`}>{l}<span className={`ml-1.5 text-xs ${filter === k ? "text-slate-300" : "text-slate-400"}`}>{n}</span></button>); })}</div>}
      {events === null ? <div className="grid gap-4 md:grid-cols-2">{[0, 1].map((i) => <div key={i} className="h-36 animate-pulse rounded-2xl bg-slate-100" />)}</div>
        : all.length === 0 ? (
          <Card className="text-center" testid="race-empty">
            <div className="mx-auto max-w-md py-6"><div className="mx-auto mb-4 grid h-14 w-14 place-items-center rounded-2xl bg-[#ff5a3c]/10 text-[#ff5a3c]"><Link2 className="h-7 w-7" /></div>
              <h2 className="font-display text-xl font-bold text-slate-900">Apri le iscrizioni al tuo primo evento</h2>
              <p className="mt-2 text-sm text-slate-500">Bastano il nome, la data e una quota. In pochi minuti hai una pagina di iscrizione da condividere.</p>
              <Btn className="mt-5" onClick={() => setDialog(true)} data-testid="race-empty-new"><Plus className="h-4 w-4" />Crea il primo evento</Btn></div>
          </Card>
        ) : shown.length === 0 ? <p className="rounded-2xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500" data-testid="race-filter-empty">Nessun evento in questo elenco.</p>
          : <div className="grid gap-4 md:grid-cols-2">{shown.map((e) => <EventCard key={e.id} e={e} onChanged={load} />)}</div>}
      {dialog && <NewEventDialog onClose={() => setDialog(false)} />}
    </div>
  );
}
