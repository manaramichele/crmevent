import { IdentityCard } from "@/components/race/Site";
import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Landmark, ShieldCheck, Sparkles, Check, ArrowRight, ArrowLeft, Flag, Globe } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { resetRaceStatus, rp, wp, useStatus } from "@/lib/race";
import { Btn, Card, inputCls } from "@/components/race/ui";
import { RegistrationsTable } from "@/components/race/Panels";

const H1 = ({ title, sub }) => <div className="mb-6"><h1 className="font-display text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">{title}</h1>{sub && <p className="mt-1 text-sm text-slate-500">{sub}</p>}</div>;

const Back = () => { const navigate = useNavigate(); return <button type="button" onClick={() => navigate(rp(""))} className="mb-3 inline-flex items-center gap-1.5 text-sm font-semibold text-slate-500 hover:text-slate-900" data-testid="race-back-dashboard"><ArrowLeft className="h-4 w-4" />Dashboard</button>; };

export function RaceRegistrations() {
  const [sp] = useSearchParams();
  const [events, setEvents] = useState([]);
  const [ev, setEv] = useState("");
  useEffect(() => { api.get("/race/events").then(({ data }) => setEvents(data)).catch(() => {}); }, []);
  return (
    <div data-testid="race-registrations-page">
      <Back /><H1 title="Iscrizioni" sub="Tutte le iscrizioni ricevute dai tuoi eventi." />
      {events.length > 1 && <select className={`${inputCls} mb-3 w-full sm:w-72`} value={ev} onChange={(e) => setEv(e.target.value)} aria-label="Evento" data-testid="race-reg-event"><option value="">Tutti gli eventi</option>{events.map((e) => <option key={e.id} value={e.id}>{e.evento?.nome}</option>)}</select>}
      <RegistrationsTable key={`${ev}|${sp.get("stato") || ""}`} raceId={ev || null} showEvent={!ev} events={events} initialStato={sp.get("stato") || ""} />
    </div>
  );
}

export function RaceSettings() {
  const [acc, setAcc] = useState(null); const navigate = useNavigate(); const webOn = !!useStatus()?.web?.can_manage;
  useEffect(() => { api.get("/race/payments/account").then(({ data }) => setAcc(data)).catch(() => setAcc({})); }, []);
  return (
    <div data-testid="race-settings-page">
      <H1 title="Impostazioni" sub="Pagamenti delle iscrizioni e dati pubblici dell'organizzazione." />
      {/* Un'unica configurazione: con Event Web attivo si modifica lì; con il solo Event Race restano qui i dati essenziali (stessi dati, nessuna copia). */}
      <div className="mb-6">{webOn ? <Card title="Identità pubblica dell'organizzazione" subtitle="Nome pubblico, indirizzo, logo, colori, contatti e social si gestiscono in un solo posto: Event Web." testid="race-identity-web"><Btn variant="ghost" onClick={() => navigate(wp("impostazioni"))} data-testid="race-identity-open-web"><Globe className="h-4 w-4" />Apri in Event Web<ArrowRight className="h-4 w-4" /></Btn></Card> : <IdentityCard />}</div>
      <Card title="Pagamenti e conto corrente" subtitle="Collega il conto su cui ricevere gli incassi delle iscrizioni." testid="race-bank">
        <div className="flex flex-wrap items-center gap-4">
          <div className="grid h-14 w-14 shrink-0 place-items-center rounded-2xl bg-slate-100 text-slate-500"><Landmark className="h-7 w-7" /></div>
          <div className="min-w-0 flex-1">
            <p className="font-semibold text-slate-900" data-testid="race-bank-status">Conto corrente non ancora collegato</p>
            <p className="text-sm text-slate-500">{acc?.message}</p>
          </div>
          <Btn disabled title="Disponibile a breve" data-testid="race-bank-connect">Collega il tuo conto corrente</Btn>
        </div>
        <p className="mt-4 flex items-start gap-2 rounded-lg bg-slate-50 p-3 text-xs text-slate-600"><ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />La verifica dell'identità e dei dati bancari sarà gestita da Stripe. CRMEvent Race non conserva le coordinate bancarie complete.</p>
      </Card>
    </div>
  );
}

const PLUS = ["Staff e volontari con turni e area personale", "Cronoprogramma e attività del team", "Sponsor, partner e aziende", "Ospitalità, pasti e logistica", "Control Room e Briefing per il giorno dell'evento"];

export function RaceDiscover() {
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const start = async () => {
    setBusy(true);
    try { await api.post("/race/discover/trial"); resetRaceStatus(); toast.success("Prova di CRMEvent attivata"); window.location.assign("/app"); }
    catch (e) { toast.error(formatApiError(e.response?.data?.detail)); setBusy(false); }
  };
  return (
    <div className="mx-auto max-w-2xl" data-testid="race-discover-page">
      <Card>
        <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-50 px-3 py-1 text-xs font-bold uppercase tracking-wide text-teal-700"><Sparkles className="h-3.5 w-3.5" />CRMEvent</span>
        <h1 className="mt-3 font-display text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">Organizza tutto l'evento, non solo le iscrizioni</h1>
        <p className="mt-2 text-slate-600">Con CRMEvent gestisci anche le persone, i tempi e la logistica. I tuoi eventi e i tuoi iscritti restano dove sono.</p>
        <ul className="mt-5 space-y-2.5">{PLUS.map((p) => <li key={p} className="flex items-start gap-2.5 text-sm text-slate-700"><span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-teal-100 text-teal-700"><Check className="h-3 w-3" /></span>{p}</li>)}</ul>
        <div className="mt-6 flex flex-wrap gap-2">
          <Btn variant="dark" onClick={start} disabled={busy} data-testid="race-discover-trial">Prova CRMEvent gratis per 14 giorni<ArrowRight className="h-4 w-4" /></Btn>
          <Btn variant="ghost" onClick={() => navigate(rp())} data-testid="race-discover-back"><Flag className="h-4 w-4" />Torna a Event Race</Btn>
        </div>
        <p className="mt-3 text-xs text-slate-500">Nessun pagamento richiesto per la prova. CRMEvent Race resta attivo in ogni caso.</p>
      </Card>
    </div>
  );
}
