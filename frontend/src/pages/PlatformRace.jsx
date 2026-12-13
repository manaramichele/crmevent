import { CommsAdmin } from "@/components/race/Comms";
import { ResetRaceDialog } from "@/components/race/EventAdmin";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Flag, Search, ExternalLink } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { resetRaceStatus } from "@/lib/race";

const OPTS = [["nascosto", "Nascosto"], ["visibile", "Visibile ma non attivo"], ["both", "Attivo · CRMEvent + Race"], ["race", "Attivo · solo Race"]];
const val = (o) => (!o.active ? (o.stato === "visibile" ? "visibile" : "nascosto") : o.race_only ? "race" : "both");
const dt = (s) => (s ? new Date(s).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "—");
const KIND = { iscrizione: "Iscrizione", api: "Errore API", pubblicazione: "Pubblicazione" };
const OPS = { race_service_activated: "Modulo attivato", race_service_deactivated: "Modulo disattivato", race_event_created: "Evento creato", race_event_duplicated: "Evento duplicato", race_event_pubblicato: "Iscrizioni pubblicate", race_event_chiuso: "Iscrizioni chiuse", race_event_bozza: "Evento riportato in bozza", race_registration_cancelled: "Iscrizione annullata", race_discover_trial: "Prova CRMEvent attivata", race_bibs_genera: "Pettorali generati", race_bibs_mancanti: "Pettorali mancanti assegnati", race_bibs_rigenera: "Pettorali rigenerati", race_bibs_pubblicati: "Pettorali pubblicati", race_bibs_nascosti: "Pubblicazione pettorali ritirata" };

const Stat = ({ label, value, sub, testid, warn }) => (
  <div className="rounded-xl border border-slate-200 bg-white p-4" data-testid={testid}>
    <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</div>
    <div className={`mt-1 font-display text-2xl font-bold ${warn ? "text-red-600" : "text-slate-900"}`}>{value}</div>
    {sub && <div className="text-xs text-slate-500">{sub}</div>}
  </div>
);
const Box = ({ title, children, testid }) => (
  <div className="rounded-xl border border-slate-200 bg-white" data-testid={testid}><h3 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold text-slate-900">{title}</h3><div className="p-4">{children}</div></div>
);

function Monitor({ m }) {
  const e7 = m.errori.ultimi_7_giorni;
  const it = m.integrazioni;
  return (
    <div className="space-y-4" data-testid="race-monitor">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat testid="race-mon-orgs" label="Organizzazioni abilitate" value={m.organizzazioni.abilitate} sub={`${m.organizzazioni.solo_race} solo Race`} />
        <Stat testid="race-mon-events" label="Eventi creati" value={m.eventi.creati} sub={`${m.eventi.pubblicati} pubblicati`} />
        <Stat testid="race-mon-regs" label="Iscrizioni ricevute" value={m.iscrizioni.ricevute} sub={`${m.iscrizioni.confermate} confermate · ${m.iscrizioni.ultimi_7_giorni} negli ultimi 7 giorni`} />
        <Stat testid="race-mon-contacts" label="Partecipanti in archivio" value={m.partecipanti} />
        <Stat testid="race-mon-orders" label="Ordini" value={m.ordini.totale} sub={`${m.ordini.confermati} confermati`} />
        <Stat testid="race-mon-income" label={m.ordini.simulati ? "Incassi (simulati)" : "Incassi"} value={`${m.ordini.incassi.toFixed(2)} €`} sub={m.ordini.simulati ? "Nessun pagamento reale" : undefined} />
        <Stat testid="race-mon-fees" label="Commissioni CRMEvent" value="—" sub="Attive con Stripe Connect" />
        <Stat testid="race-mon-errors" label="Errori negli ultimi 7 giorni" value={e7.iscrizione + e7.api + e7.pubblicazione} warn={e7.api > 0} sub={`${e7.iscrizione} iscrizione · ${e7.api} API · ${e7.pubblicazione} pubblicazione`} />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Box title="Stato delle integrazioni" testid="race-mon-integrations">
          <ul className="space-y-2 text-sm text-slate-700">
            <li className="flex justify-between gap-3"><span>Pagamenti online</span><b data-testid="race-mon-pay">{it.pagamenti_online === "off" ? "Disattivati: solo iscrizioni gratuite" : "Simulazione (solo sviluppo)"}</b></li>
            <li className="flex justify-between gap-3"><span>Brevo (comunicazioni)</span><b data-testid="race-mon-brevo">{it.brevo === "simulazione" ? "Simulazione: nessuna email reale" : "Chiave configurata"}</b></li>
            <li className="flex justify-between gap-3"><span>Stripe Connect</span><b data-testid="race-mon-stripe">Non attivo</b></li>
            <li className="flex justify-between gap-3"><span>Indirizzi dedicati (.{it.sottodomini.dominio || "—"})</span><b data-testid="race-mon-sub">{it.sottodomini.attivi ? "Attivi" : "Non attivi: link sul dominio principale"}</b></li>
            <li className="flex justify-between gap-3"><span>Email di conferma</span><b>{it.email}</b></li>
          </ul>
        </Box>
        <Box title="Pagine pubblicate" testid="race-mon-pages">
          {m.pagine.length === 0 ? <p className="text-sm text-slate-400">Nessuna pagina pubblicata.</p> : <ul className="divide-y divide-slate-100 text-sm">{m.pagine.map((p) => (
            <li key={p.url} className="flex items-center justify-between gap-3 py-2"><div className="min-w-0"><div className="truncate font-medium text-slate-900">{p.evento}</div><div className="truncate text-xs text-slate-500">{p.org} · {p.confermate} confermate{p.paid ? " · quote a pagamento" : ""}</div></div>
              <a href={p.url} target="_blank" rel="noreferrer" className="shrink-0 text-slate-500 hover:text-slate-900" aria-label={`Apri la pagina di ${p.evento}`}><ExternalLink className="h-4 w-4" /></a></li>))}</ul>}
        </Box>
        <Box title="Errori recenti" testid="race-mon-errors-list">
          {m.errori.recenti.length === 0 ? <p className="text-sm text-slate-400">Nessun errore registrato.</p> : <ul className="max-h-72 divide-y divide-slate-100 overflow-y-auto text-sm">{m.errori.recenti.map((e, i) => (
            <li key={i} className="py-2"><div className="flex justify-between gap-3"><span className={`font-medium ${e.kind === "api" ? "text-red-700" : "text-slate-900"}`}>{KIND[e.kind] || e.kind} · {e.status}</span><span className="shrink-0 text-xs text-slate-400">{dt(e.at)}</span></div><div className="text-xs text-slate-500">{e.motivo}{e.evento ? ` · ${e.evento}` : ""}{e.org ? ` · ${e.org}` : ""}</div></li>))}</ul>}
        </Box>
        <Box title="Ultime operazioni" testid="race-mon-ops">
          {m.operazioni.length === 0 ? <p className="text-sm text-slate-400">Nessuna operazione.</p> : <ul className="max-h-72 divide-y divide-slate-100 overflow-y-auto text-sm">{m.operazioni.map((o, i) => (
            <li key={i} className="flex justify-between gap-3 py-2"><div className="min-w-0"><div className="font-medium text-slate-900">{OPS[o.action] || o.action}</div><div className="truncate text-xs text-slate-500">{[o.org_name, o.detail, o.actor_role === "superadmin" ? "Super Admin" : "Organizzatore"].filter(Boolean).join(" · ")}</div></div><span className="shrink-0 text-xs text-slate-400">{dt(o.created_at)}</span></li>))}</ul>}
        </Box>
      </div>
    </div>
  );
}

function Fees() {
  const [f, setF] = useState(null);
  useEffect(() => { api.get("/platform/race/fees").then(({ data }) => setF(data)).catch(() => {}); }, []);
  if (!f) return null;
  const n = (v) => (v === "" || v == null ? null : Number(v));
  const set = (k, x, v) => setF((o) => ({ ...o, [k]: { ...o[k], [x]: v } }));
  const save = async () => { try { const { data } = await api.put("/platform/race/fees", { iscrizioni: { percentuale: n(f.iscrizioni.percentuale), fisso: n(f.iscrizioni.fisso) }, prodotti: { percentuale: n(f.prodotti.percentuale), fisso: n(f.prodotti.fisso) } }); setF(data); toast.success("Commissioni salvate"); } catch (e) { toast.error(formatApiError(e.response?.data?.detail)); } };
  return (
    <Box title="Commissioni CRMEvent Race" testid="race-fees">
      <p className="mb-3 text-sm text-slate-500">Configurazione separata per iscrizioni e per prodotti e servizi. Per ora le commissioni vengono solo calcolate e registrate sugli ordini: saranno applicate con l'attivazione dei pagamenti online.</p>
      <div className="grid gap-3 sm:grid-cols-2">{[["iscrizioni", "Iscrizioni"], ["prodotti", "Prodotti e servizi"]].map(([k, l]) => (
        <div key={k} className="rounded-lg border border-slate-200 p-3"><p className="mb-2 text-sm font-semibold text-slate-900">{l}</p><div className="flex gap-2">
          <label className="flex-1 text-xs text-slate-500">Percentuale (%)<input type="number" min="0" max="100" step="0.1" value={f[k].percentuale ?? ""} onChange={(e) => set(k, "percentuale", e.target.value)} className="mt-1 h-9 w-full rounded-lg border border-slate-200 px-2 text-sm text-slate-900" data-testid={`race-fee-${k}-pct`} /></label>
          <label className="flex-1 text-xs text-slate-500">Fisso per ordine (€)<input type="number" min="0" step="0.05" value={f[k].fisso ?? ""} onChange={(e) => set(k, "fisso", e.target.value)} className="mt-1 h-9 w-full rounded-lg border border-slate-200 px-2 text-sm text-slate-900" data-testid={`race-fee-${k}-fix`} /></label></div></div>))}</div>
      <button type="button" onClick={save} className="mt-3 h-9 rounded-lg bg-slate-900 px-4 text-sm font-semibold text-white" data-testid="race-fees-save">Salva commissioni</button>
    </Box>);
}

export default function PlatformRace() {
  const [orgs, setOrgs] = useState(null);
  const [mon, setMon] = useState(null);
  const [q, setQ] = useState("");
  const [reset, setReset] = useState(null); const [tick, setTick] = useState(0);
  const load = () => {
    api.get("/platform/race/orgs").then(({ data }) => setOrgs(data)).catch((e) => { toast.error(formatApiError(e.response?.data?.detail)); setOrgs([]); });
    api.get("/platform/race/monitor").then(({ data }) => setMon(data)).catch(() => {});
  };
  useEffect(() => { load(); }, []);
  const set = async (o, v) => {
    if (v === "race" && !window.confirm(`Impostare «${o.nome}» come cliente solo Race? Gli utenti dell'organizzazione vedranno soltanto Event Race.`)) return;
    if (["nascosto", "visibile"].includes(v) && o.active && !window.confirm(`Disattivare Event Race per «${o.nome}»? Le pagine di iscrizione non saranno più raggiungibili. Eventi, iscritti, ordini e pagamenti restano salvati e tornano disponibili riattivando il modulo.`)) return;
    try { await api.put(`/platform/services/${o.org_id}/race`, { stato: ["both", "race"].includes(v) ? "attivo" : v, race_only: v === "race" }); resetRaceStatus(); toast.success("Servizi aggiornati"); load(); }
    catch (e) { toast.error(formatApiError(e.response?.data?.detail)); }
  };
  const rows = (orgs || []).filter((o) => !q || o.nome.toLowerCase().includes(q.toLowerCase()));
  return (
    <div className="space-y-5" data-testid="platform-race">
      <div><h2 className="font-display text-xl font-bold text-slate-900 flex items-center gap-2"><Flag className="w-5 h-5 text-[#ff5a3c]" />Event Race</h2>
        <p className="text-sm text-slate-500 mt-1">Iscrizioni online. Il modulo è disattivato per tutte le organizzazioni finché non lo attivi qui; l'attivazione è indipendente dall'abbonamento CRMEvent.</p></div>
      {mon && <Monitor m={mon} />}
      <Fees />
      <div className="relative w-full sm:w-72"><Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" /><input className="h-10 w-full rounded-lg border border-slate-200 bg-white pl-9 pr-3 text-sm" placeholder="Cerca organizzazione…" value={q} onChange={(e) => setQ(e.target.value)} data-testid="platform-race-search" /></div>
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
        <div className="overflow-x-auto table-scroll">
          <table className="w-full text-sm">
            <thead><tr className="border-b border-slate-200 bg-slate-50/70 text-left text-xs font-semibold uppercase tracking-wide text-slate-500"><th className="px-4 py-3">Organizzazione</th><th className="px-4 py-3">Event Race</th><th className="px-4 py-3">Eventi Race</th><th className="px-4 py-3">Iscrizioni confermate</th><th className="px-4 py-3"><span className="sr-only">Azioni</span></th></tr></thead>
            <tbody>
              {orgs === null && <tr><td colSpan={5} className="px-4 py-8 text-center text-slate-400">Caricamento…</td></tr>}
              {rows.map((o) => (
                <tr key={o.org_id} className="border-b border-slate-100 last:border-0" data-testid={`platform-race-row-${o.org_id}`}>
                  <td className="px-4 py-3 font-medium text-slate-900">{o.nome}{o.tipo === "test" && <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-slate-500">Test</span>}</td>
                  <td className="px-4 py-3"><select value={val(o)} onChange={(e) => set(o, e.target.value)} aria-label={`Event Race per ${o.nome}`} data-testid={`platform-race-select-${o.org_id}`}
                    className={`h-9 rounded-lg border px-2 text-sm font-semibold ${o.active ? "border-[#ff5a3c]/40 bg-[#ff5a3c]/5 text-slate-900" : "border-slate-200 bg-white text-slate-600"}`}>{OPTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></td>
                  <td className="px-4 py-3 text-slate-700">{o.eventi}</td><td className="px-4 py-3 text-slate-700">{o.iscritti}</td>
                  <td className="px-4 py-3 text-right"><button type="button" onClick={() => setReset(o)} className="whitespace-nowrap text-xs font-semibold text-red-600 underline" data-testid={`platform-race-reset-${o.org_id}`}>Reset Event Race</button></td>
                </tr>))}
            </tbody>
          </table>
        </div>
      </div>
      {reset && <ResetRaceDialog org={reset} onClose={() => setReset(null)} onDone={() => { setReset(null); resetRaceStatus(); setTick((t) => t + 1); load(); }} />}
      <p className="text-xs text-slate-500" data-testid="platform-race-slug-moved">La gestione degli indirizzi pubblici si trova nella scheda «Event Web».{tick ? "" : ""}</p>
      <CommsAdmin />
    </div>
  );
}
