import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { toast } from "sonner";
import { Globe, Search, Trash2, X } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { resetRaceStatus } from "@/lib/race";
import { SlugAdmin } from "@/components/race/EventAdmin";

const err = (e) => toast.error(formatApiError(e.response?.data?.detail), { duration: 8000 });
export const STATES = [["nascosto", "Nascosto"], ["visibile", "Visibile ma non attivo"], ["attivo", "Visibile e attivo"]];
const dt = (s) => (s ? new Date(s).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", year: "2-digit", hour: "2-digit", minute: "2-digit" }) : "—");
const Stat = ({ label, value, testid }) => <div className="rounded-xl border border-slate-200 bg-white p-4" data-testid={testid}><div className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</div><div className="mt-1 font-display text-2xl font-bold text-slate-900">{value}</div></div>;

// Stato di Event Web / Event Race per un'organizzazione: lo decide solo il Super Admin. Nessun dato viene cancellato.
export function ServiceSelect({ orgId, nome, service, value, onDone, testid }) {
  const label = service === "web" ? "Event Web" : "Event Race";
  const set = async (stato) => {
    if (stato !== "attivo" && value === "attivo" && !window.confirm(`${stato === "nascosto" ? "Nascondere" : "Disattivare"} ${label} per «${nome}»?\n\n${service === "web" ? "L'area gestionale dei siti non sarà più accessibile; siti, immagini e contenuti restano salvati. Le pagine degli eventi tornano alla versione essenziale se Event Race è attivo." : "Le pagine di iscrizione non saranno più raggiungibili. Eventi, iscritti, ordini e pagamenti restano salvati."}`)) return;
    try { await api.put(`/platform/services/${orgId}/${service}`, { stato }); resetRaceStatus(); toast.success(`${label}: ${STATES.find(([k]) => k === stato)[1].toLowerCase()}`); onDone(); } catch (e) { err(e); }
  };
  return <select value={value} onChange={(e) => set(e.target.value)} aria-label={`${label} per ${nome}`} data-testid={testid || `service-${service}-${orgId}`} className={`h-9 rounded-lg border px-2 text-sm font-semibold ${value === "attivo" ? "border-emerald-300 bg-emerald-50 text-slate-900" : value === "visibile" ? "border-amber-300 bg-amber-50 text-slate-900" : "border-slate-200 bg-white text-slate-600"}`}>{STATES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>;
}

function ResetWebDialog({ org, onClose, onDone }) {
  const [info, setInfo] = useState(null); const [ok, setOk] = useState(false); const [nome, setNome] = useState(""); const [busy, setBusy] = useState(false);
  useEffect(() => { api.get(`/platform/web/orgs/${org.org_id}/reset-info`).then(({ data }) => setInfo(data)).catch((e) => { err(e); onClose(); }); }, [org.org_id]); // eslint-disable-line react-hooks/exhaustive-deps
  const match = info && nome.trim().toLowerCase() === (info.org || "").trim().toLowerCase();
  const run = async () => { setBusy(true); try { await api.post(`/platform/web/orgs/${org.org_id}/reset`, { nome, confermo: ok }); toast.success(`Event Web azzerato per ${info.org}`); onDone(); } catch (e) { err(e); setBusy(false); } };
  return createPortal(
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/50 sm:items-center sm:p-4" role="dialog" aria-modal="true" aria-label="Reset Event Web" data-testid="web-reset-dialog">
      <div className="max-h-[92vh] w-full max-w-xl overflow-y-auto rounded-t-2xl bg-white p-6 sm:rounded-2xl">
        <div className="flex items-start justify-between gap-3"><h2 className="font-display text-xl font-bold text-slate-900">Reset Event Web · {org.nome}</h2><button type="button" onClick={onClose} aria-label="Chiudi" className="rounded p-1 text-slate-500 hover:bg-slate-100"><X className="h-5 w-5" /></button></div>
        {!info ? <p className="mt-4 text-sm text-slate-500">Verifica delle dipendenze in corso…</p> : <>
          <p className="mt-2 text-sm text-slate-500">Azzera solo la parte web di questa organizzazione. L'operazione non si può annullare.</p>
          <div className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
            <div data-testid="web-reset-removed"><p className="font-semibold text-red-700">Verrà eliminato</p><ul className="mt-1.5 list-disc space-y-1 pl-5 text-slate-600"><li>{info.siti} siti evento (contenuti, grafica, pubblicazione)</li><li>Sito dell'organizzatore: presentazione, copertina, social, SEO{info.home_attiva ? " (oggi pubblicato)" : ""}</li><li>{info.sponsor_istituzionali} associazioni di sponsor istituzionali</li>{!info.race_in_uso && <li>Indirizzo {info.indirizzo ? <b className="font-mono">/{info.indirizzo}</b> : "—"} e {info.reindirizzamenti} reindirizzamenti</li>}</ul></div>
            <div data-testid="web-reset-kept"><p className="font-semibold text-emerald-700">Resta conservato</p><ul className="mt-1.5 list-disc space-y-1 pl-5 text-slate-600">{info.conservati.map((r) => <li key={r}>{r}</li>)}</ul></div>
          </div>
          {info.dipendenze.length > 0 && <ul className="mt-3 list-disc space-y-1 rounded-xl border border-amber-200 bg-amber-50 p-3 pl-7 text-sm text-amber-900" data-testid="web-reset-deps">{info.dipendenze.map((r) => <li key={r}>{r}</li>)}</ul>}
          <label className="mt-4 flex cursor-pointer items-start gap-2 text-sm text-slate-700"><input type="checkbox" checked={ok} onChange={(e) => setOk(e.target.checked)} className="mt-1" data-testid="web-reset-check" /><span>Ho letto il riepilogo e voglio azzerare Event Web per questa organizzazione.</span></label>
          <label className="mt-3 block text-sm font-semibold text-slate-700">Scrivi il nome dell'organizzazione per confermare: <span className="font-normal text-slate-500">{info.org}</span><input className="mt-1.5 h-11 w-full rounded-lg border border-slate-300 px-3" value={nome} onChange={(e) => setNome(e.target.value)} autoComplete="off" data-testid="web-reset-name" /></label>
          <div className="mt-5 flex justify-end gap-2"><button type="button" onClick={onClose} className="h-11 rounded-xl px-4 text-sm font-semibold text-slate-600 hover:bg-slate-100">Annulla</button><button type="button" disabled={!ok || !match || busy} onClick={run} className="inline-flex h-11 items-center gap-2 rounded-xl bg-red-600 px-4 text-sm font-semibold text-white disabled:opacity-40" data-testid="web-reset-submit"><Trash2 className="h-4 w-4" />Reset Event Web</button></div></>}
      </div>
    </div>, document.body);
}

export default function PlatformWeb() {
  const [m, setM] = useState(null); const [q, setQ] = useState(""); const [reset, setReset] = useState(null); const [tick, setTick] = useState(0);
  const load = () => api.get("/platform/web/monitor").then(({ data }) => setM(data)).catch(err);
  useEffect(() => { load(); }, []);
  if (!m) return <p className="text-sm text-slate-400">Caricamento…</p>;
  const rows = m.organizzazioni.filter((o) => !q || (o.nome || "").toLowerCase().includes(q.toLowerCase()));
  return (
    <div className="space-y-5" data-testid="platform-web">
      <div><h2 className="flex items-center gap-2 font-display text-xl font-bold text-slate-900"><Globe className="h-5 w-5 text-[#0e7490]" />Event Web</h2><p className="mt-1 text-sm text-slate-500">Siti web dell'organizzazione e degli eventi. Nascosto e non attivo per le nuove organizzazioni; indipendente da Event Race e dall'abbonamento CRMEvent.</p></div>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat testid="web-mon-orgs" label="Organizzazioni abilitate" value={m.abilitate} /><Stat testid="web-mon-public" label="Con sito pubblico" value={m.con_sito} /><Stat testid="web-mon-home" label="Siti organizzatore pubblicati" value={m.home_pubblicate} /><Stat testid="web-mon-sites" label="Siti evento pubblicati" value={m.siti_pubblicati} />
        <Stat testid="web-mon-draft" label="Siti evento in bozza" value={m.siti_bozza} /><Stat testid="web-mon-slugs" label="Indirizzi assegnati" value={m.indirizzi} /><Stat testid="web-mon-redirects" label="Reindirizzamenti attivi" value={m.reindirizzamenti} /><Stat testid="web-mon-errors" label="Errori di pubblicazione recenti" value={m.errori.length} />
      </div>
      <div className="relative w-full sm:w-72"><Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" /><input className="h-10 w-full rounded-lg border border-slate-200 bg-white pl-9 pr-3 text-sm" placeholder="Cerca organizzazione…" value={q} onChange={(e) => setQ(e.target.value)} data-testid="platform-web-search" /></div>
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm"><div className="overflow-x-auto"><table className="w-full text-sm">
        <thead><tr className="border-b border-slate-200 bg-slate-50/70 text-left text-xs font-semibold uppercase tracking-wide text-slate-500"><th className="px-4 py-3">Organizzazione</th><th className="px-4 py-3">Event Web</th><th className="px-4 py-3">Indirizzo</th><th className="px-4 py-3">Siti evento</th><th className="px-4 py-3">Ultima modifica</th><th className="px-4 py-3"><span className="sr-only">Azioni</span></th></tr></thead>
        <tbody>{rows.map((o) => (
          <tr key={o.org_id} className="border-b border-slate-100 last:border-0" data-testid={`platform-web-row-${o.org_id}`}>
            <td className="px-4 py-3 font-medium text-slate-900">{o.nome}{o.migrato && <span className="ml-2 rounded bg-sky-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-sky-700" title="Aveva già un sito pubblicato con Event Race: resta attivo finché non scegli uno stato">Sito esistente</span>}</td>
            <td className="px-4 py-3"><ServiceSelect orgId={o.org_id} nome={o.nome} service="web" value={o.stato} onDone={load} testid={`platform-web-select-${o.org_id}`} /></td>
            <td className="px-4 py-3 font-mono text-xs text-slate-600">{o.slug ? `/${o.slug}` : "—"}{o.home_attiva ? " · home pubblicata" : ""}</td>
            <td className="px-4 py-3 text-slate-700">{o.siti_pubblicati} pubblicati · {o.siti_bozza} in bozza</td>
            <td className="px-4 py-3 text-xs text-slate-500">{dt(o.updated_at)}{o.updated_by ? ` · ${o.updated_by}` : ""}</td>
            <td className="px-4 py-3 text-right"><button type="button" onClick={() => setReset(o)} className="whitespace-nowrap text-xs font-semibold text-red-600 underline" data-testid={`platform-web-reset-${o.org_id}`}>Reset Event Web</button></td>
          </tr>))}</tbody></table></div></div>
      {reset && <ResetWebDialog org={reset} onClose={() => setReset(null)} onDone={() => { setReset(null); resetRaceStatus(); setTick((t) => t + 1); load(); }} />}
      <SlugAdmin key={tick} />
    </div>);
}
