import { useMemo, useRef, useState } from "react";
import { ChevronDown, ChevronRight, Link2 } from "lucide-react";
import { stateOf, itDate } from "./util";

const DAY = 86400000;
const PX = { giorno: 34, settimana: 14, mese: 5 };
const d0 = (s) => new Date(`${s.slice(0, 10)}T00:00:00Z`).getTime();
const iso = (ms) => new Date(ms).toISOString().slice(0, 10);

function Bar({ t, min, px, states, editable, onDates, onOpen }) {
  const [drag, setDrag] = useState(null);
  const start = d0(t.data_inizio || t.scadenza), end = d0(t.scadenza || t.data_inizio);
  const ds = drag?.mode === "move" ? drag.days : 0, de = drag ? drag.days : 0;
  const s = stateOf(states, t.stato);
  const down = (mode) => (e) => { if (!editable) return; e.stopPropagation(); e.currentTarget.setPointerCapture(e.pointerId); setDrag({ mode, x: e.clientX, days: 0 }); };
  const move = (e) => drag && setDrag({ ...drag, days: Math.round((e.clientX - drag.x) / px) });
  const up = () => {
    if (!drag) return;
    const n = drag.days; setDrag(null);
    if (!n) return onOpen(t);
    const ns = start + (drag.mode === "move" ? n : 0) * DAY, ne = Math.max(end + n * DAY, ns);
    onDates(t, { ...(t.data_inizio ? { data_inizio: iso(ns) } : {}), scadenza: iso(ne) });
  };
  const width = Math.max(((end + de * DAY - start - ds * DAY) / DAY + 1) * px, 18);
  return (
    <div className={`absolute top-1.5 h-6 rounded-md text-[11px] font-semibold text-slate-900 flex items-center px-2 select-none overflow-hidden whitespace-nowrap ${t.late ? "ring-2 ring-red-500" : ""} ${editable ? "cursor-grab" : "cursor-pointer"}`}
      style={{ left: ((start + ds * DAY - min) / DAY) * px, width, background: s.color, touchAction: "none" }}
      onPointerDown={down("move")} onPointerMove={move} onPointerUp={up} onClick={() => !editable && onOpen(t)}
      title={`${t.titolo} · ${itDate(t.data_inizio) || "—"} → ${itDate(t.scadenza) || "—"}${editable ? " · trascina per spostare, bordo destro per la scadenza" : ""}`} data-testid={`gantt-bar-${t.id}`}>
      {width >= 44 && t.titolo}
      {editable && <span className="absolute right-0 top-0 h-full w-2 cursor-ew-resize bg-black/20" onPointerDown={down("end")} onPointerMove={move} onPointerUp={up} data-testid={`gantt-bar-end-${t.id}`} />}
    </div>
  );
}

export function GanttChart({ phases, tasks, states, zoom, canDates, onDates, onOpen }) {
  const [closed, setClosed] = useState({});
  const box = useRef(null);
  const px = PX[zoom];
  const { min, days, months } = useMemo(() => {
    const all = tasks.flatMap((t) => [t.data_inizio, t.scadenza]).filter(Boolean).map(d0).concat(Date.now());
    const lo = Math.min(...all) - 7 * DAY, hi = Math.max(...all) + 14 * DAY;
    const a = d0(iso(lo)), n = Math.round((hi - a) / DAY);
    const ms = [];
    for (let i = 0; i < n; i++) { const d = new Date(a + i * DAY); if (i === 0 || d.getUTCDate() === 1) ms.push({ i, label: d.toLocaleDateString("it-IT", { month: "short", year: "2-digit", timeZone: "UTC" }) }); }
    return { min: a, days: n, months: ms };
  }, [tasks]);
  const today = (d0(iso(Date.now())) - min) / DAY;
  const titles = Object.fromEntries(tasks.map((t) => [t.id, t.titolo]));
  const groups = [...phases.filter((p) => !p.archived), { id: null, name: "Senza fase o fase archiviata", colore: "#94a3b8" }].map((p) => ({ p, ts: tasks.filter((t) => (t.categoria_id || null) === p.id || (p.id === null && !phases.some((x) => x.id === t.categoria_id && !x.archived))) })).filter((g) => g.ts.length || g.p.id);
  const ticks = [];
  for (let i = 0; i < days; i++) { const d = new Date(min + i * DAY); if (zoom === "giorno" || (zoom === "settimana" && d.getUTCDay() === 1)) ticks.push({ i, label: d.getUTCDate() }); }
  const W = days * px;
  return (
    <div ref={box} className="overflow-x-auto rounded-xl border border-slate-200 bg-white" data-testid="gantt-chart">
      <div style={{ minWidth: 240 + W }}>
        <div className="flex sticky top-0 bg-slate-50 border-b border-slate-200 text-[11px] text-slate-500">
          <div className="w-60 shrink-0 px-3 py-2 font-semibold sticky left-0 bg-slate-50 z-20">Attività</div>
          <div className="relative h-9" style={{ width: W }}>
            {months.map((m) => <div key={m.i} className="absolute top-0 border-l border-slate-200 pl-1 font-semibold capitalize" style={{ left: m.i * px }}>{m.label}</div>)}
            {ticks.map((t) => <div key={t.i} className="absolute bottom-0 text-[10px] text-slate-400" style={{ left: t.i * px + 2 }}>{t.label}</div>)}
          </div>
        </div>
        {groups.map(({ p, ts }) => {
          const done = ts.filter((t) => t.stato === "completata").length;
          return (
            <div key={p.id || "none"} data-testid={`gantt-phase-${p.id || "none"}`}>
              <button type="button" onClick={() => setClosed((c) => ({ ...c, [p.id]: !c[p.id] }))} className="flex w-full items-center gap-2 border-b border-slate-100 bg-slate-50/60 px-3 py-1.5 text-left text-sm font-semibold text-slate-800 sticky left-0" data-testid={`gantt-phase-toggle-${p.id || "none"}`}>
                {closed[p.id] ? <ChevronRight className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}<span className="w-2.5 h-2.5 rounded-full" style={{ background: p.colore || "#94a3b8" }} />{p.name}
                <span className="text-xs font-normal text-slate-500">{ts.length} attività · {ts.length ? Math.round((done / ts.length) * 100) : 0}% completato</span>
              </button>
              {!closed[p.id] && ts.map((t) => (
                <div key={t.id} className="flex border-b border-slate-100 hover:bg-slate-50/50" data-testid={`gantt-row-${t.id}`}>
                  <button type="button" onClick={() => onOpen(t)} className={`w-60 shrink-0 px-3 py-1.5 text-left sticky left-0 bg-white z-10 border-r border-slate-100 ${t.parent_id ? "pl-7" : ""}`}>
                    <div className="truncate text-sm text-slate-800">{t.titolo}</div>
                    <div className="truncate text-[11px] text-slate-500">{t.assignee || "Non assegnata"}{t.dipendenze?.length > 0 && <span title={`Dipende da: ${t.dipendenze.map((x) => titles[x] || "attività non visibile").join(", ")}`} className="ml-1 inline-flex items-center text-slate-400"><Link2 className="w-3 h-3" />{t.dipendenze.length}</span>}</div>
                  </button>
                  <div className="relative h-9" style={{ width: W }}>
                    <div className="absolute top-0 bottom-0 w-px bg-red-400/70" style={{ left: today * px + px / 2 }} data-testid="gantt-today" />
                    {(t.data_inizio || t.scadenza) ? <Bar t={t} min={min} px={px} states={states} editable={canDates} onDates={onDates} onOpen={onOpen} /> : <span className="absolute left-2 top-2 text-[11px] text-slate-400">Senza date</span>}
                  </div>
                </div>))}
            </div>);
        })}
        {tasks.length === 0 && <div className="p-8 text-center text-sm text-slate-400">Nessuna attività da mostrare.</div>}
      </div>
    </div>
  );
}
