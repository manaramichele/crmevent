import { useState } from "react";
import { ArrowUpDown } from "lucide-react";
import { StateChip, PRIO, itDate, inp } from "./util";

const COLS = [["titolo", "Attività"], ["fase", "Fase"], ["assignee", "Collaboratore"], ["referente", "Referente"], ["data_inizio", "Inizio"], ["scadenza", "Scadenza"], ["priorita", "Priorità"], ["stato", "Stato"]];

export function TaskList({ tasks, states, onOpen, showEvent, eventName }) {
  const [sort, setSort] = useState(["scadenza", 1]);
  const rows = [...tasks].sort((a, b) => String(a[sort[0]] || "~").localeCompare(String(b[sort[0]] || "~")) * sort[1]);
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white table-scroll" data-testid="gantt-list">
      <table className="w-full text-sm">
        <thead><tr className="bg-slate-50 text-xs uppercase text-slate-500">
          {showEvent && <th className="px-3 py-2 text-left">Evento</th>}
          {COLS.map(([k, l]) => <th key={k} className="px-3 py-2 text-left"><button type="button" className="inline-flex items-center gap-1" onClick={() => setSort([k, sort[0] === k ? -sort[1] : 1])} data-testid={`gantt-sort-${k}`}>{l}<ArrowUpDown className="w-3 h-3" /></button></th>)}
        </tr></thead>
        <tbody>
          {rows.map((t) => (
            <tr key={t.id} onClick={() => onOpen(t)} className="cursor-pointer border-t border-slate-100 hover:bg-slate-50" data-testid={`gantt-list-row-${t.id}`}>
              {showEvent && <td className="px-3 py-2 text-slate-600">{eventName(t.event_id)}</td>}
              <td className={`px-3 py-2 font-medium text-slate-800 ${t.parent_id ? "pl-7" : ""}`}>{t.titolo}</td>
              <td className="px-3 py-2 text-slate-600">{t.fase || "—"}</td><td className="px-3 py-2 text-slate-600">{t.assignee || "—"}</td><td className="px-3 py-2 text-slate-600">{t.referente || "—"}</td>
              <td className="px-3 py-2 text-slate-600 whitespace-nowrap">{itDate(t.data_inizio) || "—"}</td>
              <td className={`px-3 py-2 whitespace-nowrap ${t.late ? "font-semibold text-red-600" : "text-slate-600"}`}>{itDate(t.scadenza) || "—"}</td>
              <td className="px-3 py-2 text-slate-600">{PRIO[t.priorita] || "—"}</td>
              <td className="px-3 py-2"><StateChip states={states} value={t.stato} late={t.late} /></td>
            </tr>))}
          {rows.length === 0 && <tr><td colSpan={9} className="p-8 text-center text-slate-400">Nessuna attività da mostrare.</td></tr>}
        </tbody>
      </table>
    </div>
  );
}

export function Kanban({ tasks, states, canMove, onStatus, onOpen }) {
  const [over, setOver] = useState(null);
  return (
    <div className="flex gap-3 overflow-x-auto pb-2" data-testid="gantt-kanban">
      {states.map((s) => {
        const ts = tasks.filter((t) => t.stato === s.key);
        return (
          <div key={s.key} onDragOver={(e) => { e.preventDefault(); setOver(s.key); }} onDragLeave={() => setOver(null)}
            onDrop={(e) => { setOver(null); const t = tasks.find((x) => x.id === e.dataTransfer.getData("id")); if (t && t.stato !== s.key) onStatus(t, s.key); }}
            className={`w-72 shrink-0 rounded-xl border p-2 ${over === s.key ? "border-tiffany bg-tiffany/5" : "border-slate-200 bg-slate-50"}`} data-testid={`kanban-col-${s.key}`}>
            <div className="mb-2 flex items-center gap-2 px-1 text-sm font-semibold text-slate-800"><span className="w-2.5 h-2.5 rounded-full" style={{ background: s.color }} />{s.label}<span className="text-xs font-normal text-slate-500">{ts.length}</span></div>
            <div className="space-y-2">
              {ts.map((t) => (
                <div key={t.id} draggable={canMove(t)} onDragStart={(e) => e.dataTransfer.setData("id", t.id)} className={`rounded-lg border bg-white p-2.5 shadow-sm ${t.late ? "border-red-300" : "border-slate-200"}`} data-testid={`kanban-card-${t.id}`}>
                  <button type="button" onClick={() => onOpen(t)} className="block w-full text-left">
                    <div className="text-sm font-medium text-slate-800">{t.titolo}</div>
                    <div className="mt-0.5 text-xs text-slate-500">{[t.fase, t.assignee || "Non assegnata"].filter(Boolean).join(" · ")}</div>
                    {t.scadenza && <div className={`mt-0.5 text-xs ${t.late ? "font-semibold text-red-600" : "text-slate-500"}`}>Scadenza {itDate(t.scadenza)}</div>}
                  </button>
                  {canMove(t) && <select className={`${inp} mt-2 h-8 text-xs`} value={t.stato} onChange={(e) => onStatus(t, e.target.value)} aria-label="Cambia stato" data-testid={`kanban-move-${t.id}`}>
                    {states.map((x) => <option key={x.key} value={x.key}>{x.label}</option>)}</select>}
                </div>))}
            </div>
          </div>);
      })}
    </div>
  );
}
