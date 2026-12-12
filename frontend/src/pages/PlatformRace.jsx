import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Flag, Search } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { resetRaceStatus } from "@/lib/race";

const OPTS = [["off", "Solo CRMEvent"], ["both", "CRMEvent + Race"], ["race", "Solo Race"]];
const val = (o) => (!o.active ? "off" : o.race_only ? "race" : "both");

export default function PlatformRace() {
  const [orgs, setOrgs] = useState(null);
  const [q, setQ] = useState("");
  const load = () => api.get("/platform/race/orgs").then(({ data }) => setOrgs(data)).catch((e) => { toast.error(formatApiError(e.response?.data?.detail)); setOrgs([]); });
  useEffect(() => { load(); }, []);
  const set = async (o, v) => {
    if (v === "race" && !window.confirm(`Impostare «${o.nome}» come cliente solo Race? Gli utenti dell'organizzazione vedranno soltanto CRMEvent Race.`)) return;
    try { await api.put(`/platform/race/orgs/${o.org_id}`, { active: v !== "off", race_only: v === "race" }); resetRaceStatus(); toast.success("Servizi aggiornati"); load(); }
    catch (e) { toast.error(formatApiError(e.response?.data?.detail)); }
  };
  const rows = (orgs || []).filter((o) => !q || o.nome.toLowerCase().includes(q.toLowerCase()));
  return (
    <div className="animate-fade-up space-y-5" data-testid="platform-race">
      <div><h1 className="font-display text-3xl font-bold text-slate-900 flex items-center gap-2"><Flag className="w-7 h-7 text-[#ff5a3c]" />CRMEvent Race</h1>
        <p className="text-slate-500 mt-1">Abilita le iscrizioni online per organizzazione. L'abilitazione è indipendente dall'abbonamento CRMEvent.</p></div>
      <div className="relative w-full sm:w-72"><Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" /><input className="h-10 w-full rounded-lg border border-slate-200 bg-white pl-9 pr-3 text-sm" placeholder="Cerca organizzazione…" value={q} onChange={(e) => setQ(e.target.value)} data-testid="platform-race-search" /></div>
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
        <div className="overflow-x-auto table-scroll">
          <table className="w-full text-sm">
            <thead><tr className="border-b border-slate-200 bg-slate-50/70 text-left text-xs font-semibold uppercase tracking-wide text-slate-500"><th className="px-4 py-3">Organizzazione</th><th className="px-4 py-3">Servizi attivi</th><th className="px-4 py-3">Eventi Race</th><th className="px-4 py-3">Iscrizioni confermate</th></tr></thead>
            <tbody>
              {orgs === null && <tr><td colSpan={4} className="px-4 py-8 text-center text-slate-400">Caricamento…</td></tr>}
              {rows.map((o) => (
                <tr key={o.org_id} className="border-b border-slate-100 last:border-0" data-testid={`platform-race-row-${o.org_id}`}>
                  <td className="px-4 py-3 font-medium text-slate-900">{o.nome}{o.tipo === "test" && <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-slate-500">Test</span>}</td>
                  <td className="px-4 py-3"><select value={val(o)} onChange={(e) => set(o, e.target.value)} aria-label={`Servizi di ${o.nome}`} data-testid={`platform-race-select-${o.org_id}`}
                    className={`h-9 rounded-lg border px-2 text-sm font-semibold ${o.active ? "border-[#ff5a3c]/40 bg-[#ff5a3c]/5 text-slate-900" : "border-slate-200 bg-white text-slate-600"}`}>{OPTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></td>
                  <td className="px-4 py-3 text-slate-700">{o.eventi}</td><td className="px-4 py-3 text-slate-700">{o.iscritti}</td>
                </tr>))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
