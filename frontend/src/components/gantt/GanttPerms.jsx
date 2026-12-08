import { GANTT_FLAGS, lbl } from "./util";

// Permessi Gantt del Collaboratore: usato nella scheda permessi e nell'avviso durante l'assegnazione.
export function GanttPerms({ value, onChange, areas = [] }) {
  const g = value || { access: false, scope: "own", areas: [] };
  const set = (patch) => onChange({ ...g, ...patch });
  const sel = new Set(g.areas || []);
  const flip = (a) => { const n = new Set(sel); n.has(a) ? n.delete(a) : n.add(a); set({ areas: [...n] }); };
  return (
    <div className="space-y-2" data-testid="perm-gantt">
      <div className={lbl}>Cronoprogramma</div>
      <div className="rounded-lg border border-slate-200 p-3 space-y-3 text-sm">
        <label className="flex items-center gap-2 font-medium text-slate-800"><input type="checkbox" className="accent-tiffany w-4 h-4" checked={!!g.access} onChange={(e) => set({ access: e.target.checked })} data-testid="perm-gantt-access" />Accesso al Cronoprogramma</label>
        {g.access && <>
          <div className="flex flex-wrap gap-4">
            {[["own", "Solo le proprie attività"], ["areas", "Attività delle aree autorizzate"], ["all", "Tutte le attività dell'evento"]].map(([k, l]) => (
              <label key={k} className="flex items-center gap-2"><input type="radio" checked={g.scope === k} onChange={() => set({ scope: k })} data-testid={`perm-gantt-scope-${k}`} />{l}</label>))}
          </div>
          {g.scope === "areas" && <div className="max-h-36 overflow-y-auto rounded-lg border border-slate-200 p-2 grid grid-cols-1 sm:grid-cols-2 gap-1" data-testid="perm-gantt-areas">
            {areas.length === 0 && <div className="text-xs text-slate-400">Nessuna area configurata negli eventi.</div>}
            {areas.map((a) => <label key={a} className="flex items-center gap-2"><input type="checkbox" className="accent-tiffany" checked={sel.has(a.toLowerCase())} onChange={() => flip(a.toLowerCase())} data-testid={`perm-gantt-area-${a}`} />{a}</label>)}
          </div>}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
            {GANTT_FLAGS.map(([k, l]) => <label key={k} className="flex items-center gap-2"><input type="checkbox" className="accent-tiffany" checked={!!g[k]} onChange={(e) => set({ [k]: e.target.checked })} data-testid={`perm-gantt-${k}`} />{l}</label>)}
          </div>
        </>}
        <p className="text-xs text-slate-400">Spento di default. Vale solo negli eventi consentiti qui sopra; essere referente di un'area non aggiunge permessi. Senza accesso il Cronoprogramma non compare nella Dashboard né nella scheda evento.</p>
      </div>
    </div>
  );
}
