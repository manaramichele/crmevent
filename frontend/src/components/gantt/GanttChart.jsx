import { useMemo, useRef, useState, useEffect, forwardRef, useImperativeHandle } from "react";
import { ChevronDown, ChevronRight, Link2 } from "lucide-react";
import { stateOf, itDate } from "./util";

const DAY = 86400000;
const PX = { giorno: 34, settimana: 14, mese: 5, anno: 1.7 };
const d0 = (s) => new Date(`${s.slice(0, 10)}T00:00:00Z`).getTime();
const iso = (ms) => new Date(ms).toISOString().slice(0, 10);

function Bar({ t, min, px, states, editable, onDates, onOpen }) {
  const [drag, setDrag] = useState(null);
  const start = d0(t.data_inizio || t.scadenza), end = d0(t.scadenza || t.data_inizio);
  const n = drag ? drag.days : 0;
  // centro: sposta tutto; bordo sinistro: solo inizio; bordo destro: solo scadenza
  const ns = drag?.mode === "end" ? start : drag?.mode === "start" ? Math.min(start + n * DAY, end) : start + n * DAY;
  const ne = drag?.mode === "start" ? end : drag?.mode === "end" ? Math.max(end + n * DAY, start) : end + n * DAY;
  const s = stateOf(states, t.stato);
  const down = (mode) => (e) => { if (!editable) return; e.stopPropagation(); e.currentTarget.setPointerCapture(e.pointerId); setDrag({ mode, x: e.clientX, days: 0, moved: false }); };
  const move = (e) => drag && setDrag({ ...drag, days: Math.round((e.clientX - drag.x) / px), moved: drag.moved || Math.abs(e.clientX - drag.x) > 4 });
  const up = (e) => {
    if (!drag) return;
    e.stopPropagation();
    const dr = drag; setDrag(null);
    if (!dr.moved || (ns === start && ne === end)) { if (!dr.moved) onOpen(t); return; }
    onDates(t, { ...(dr.mode !== "end" ? { data_inizio: iso(ns) } : {}), ...(dr.mode !== "start" ? { scadenza: iso(ne) } : {}) });
  };
  const width = Math.max(((ne - ns) / DAY + 1) * px, 18);
  const h = { onPointerMove: move, onPointerUp: up };
  return (
    <div className={`absolute top-1.5 h-6 rounded-md text-[11px] font-semibold text-slate-900 flex items-center px-2.5 select-none whitespace-nowrap ${t.late ? "ring-2 ring-red-500" : ""} ${editable ? "cursor-grab" : "cursor-pointer"} ${drag ? "z-20 shadow-lg" : ""}`}
      style={{ left: ((ns - min) / DAY) * px, width, background: s.color, touchAction: "none" }} onPointerDown={down("move")} {...h} onClick={() => !editable && onOpen(t)}
      title={`${t.titolo} · ${itDate(t.data_inizio) || "—"} → ${itDate(t.scadenza) || "—"}${editable ? " · trascina il centro per spostare, i bordi per cambiare inizio o scadenza" : ""}`} data-testid={`gantt-bar-${t.id}`}>
      <span className="overflow-hidden">{width >= 44 && t.titolo}</span>
      {drag?.moved && <span className="absolute -top-6 left-0 rounded bg-slate-900 px-1.5 py-0.5 text-[10px] text-white" data-testid="gantt-drag-preview">{itDate(iso(ns))} → {itDate(iso(ne))}</span>}
      {editable && <>
        <span className="absolute left-0 top-0 h-full w-2 cursor-ew-resize rounded-l-md bg-black/25 hover:bg-black/50" onPointerDown={down("start")} {...h} data-testid={`gantt-bar-start-${t.id}`} />
        <span className="absolute right-0 top-0 h-full w-2 cursor-ew-resize rounded-r-md bg-black/25 hover:bg-black/50" onPointerDown={down("end")} {...h} data-testid={`gantt-bar-end-${t.id}`} /></>}
    </div>
  );
}

// groups: [{ key, label, color, tasks }] · markers: [{ date, label, color }]
export const GanttChart = forwardRef(function GanttChart({ groups, states, zoom, canDates, onDates, onOpen, markers = [], rowSub, initialScroll, onScroll }, ref) {
  const [closed, setClosed] = useState({});
  const box = useRef(null);
  const px = PX[zoom];
  const tasks = useMemo(() => groups.flatMap((g) => g.tasks), [groups]);
  const { min, days, months } = useMemo(() => {
    const all = tasks.flatMap((t) => [t.data_inizio, t.scadenza]).concat(markers.map((m) => m.date)).filter(Boolean).map(d0).concat(Date.now());
    const pad = zoom === "anno" ? 60 : 14;
    const a = d0(iso(Math.min(...all) - pad * DAY)), n = Math.round((Math.max(...all) + pad * DAY - a) / DAY);
    const ms = [];
    for (let i = 0; i < n; i++) { const d = new Date(a + i * DAY); if (i === 0 || d.getUTCDate() === 1) ms.push({ i, label: d.toLocaleDateString("it-IT", { month: "short", year: "2-digit", timeZone: "UTC" }) }); }
    return { min: a, days: n, months: ms };
  }, [tasks, markers, zoom]);
  const today = (d0(iso(Date.now())) - min) / DAY;
  const goToday = () => box.current && box.current.scrollTo({ left: Math.max(today * px - box.current.clientWidth / 2 + 240, 0), behavior: "smooth" });
  const shift = (dir) => box.current && box.current.scrollBy({ left: dir * box.current.clientWidth * 0.6, behavior: "smooth" });
  useImperativeHandle(ref, () => ({ goToday, shift }));
  useEffect(() => { if (box.current) box.current.scrollLeft = initialScroll ?? Math.max(today * px - 300, 0); }, [zoom]); // eslint-disable-line react-hooks/exhaustive-deps
  const titles = Object.fromEntries(tasks.map((t) => [t.id, t.titolo]));
  const ticks = [];
  for (let i = 0; i < days; i++) { const d = new Date(min + i * DAY); if (zoom === "giorno" || (zoom === "settimana" && d.getUTCDay() === 1)) ticks.push({ i, label: d.getUTCDate() }); }
  const W = days * px;
  const line = (left, color, label, testid, i = 0) => <div key={`${label}${left}${i}`} className="absolute top-0 bottom-0 w-px" style={{ left, background: color }} title={label} data-testid={testid} />;
  return (
    <div ref={box} onScroll={(e) => onScroll?.(e.currentTarget.scrollLeft)} className="overflow-x-auto rounded-xl border border-slate-200 bg-white" data-testid="gantt-chart">
      <div style={{ minWidth: 240 + W }}>
        <div className="flex sticky top-0 bg-slate-50 border-b border-slate-200 text-[11px] text-slate-500 z-30">
          <div className="w-60 shrink-0 px-3 py-2 font-semibold sticky left-0 bg-slate-50 z-20">Attività</div>
          <div className="relative h-9" style={{ width: W }}>
            {months.map((m) => <div key={m.i} className="absolute top-0 border-l border-slate-200 pl-1 font-semibold capitalize" style={{ left: m.i * px }}>{m.label}</div>)}
            {ticks.map((t) => <div key={t.i} className="absolute bottom-0 text-[10px] text-slate-400" style={{ left: t.i * px + 2 }}>{t.label}</div>)}
            {markers.map((m, i) => <div key={`${m.label}${m.date}${i}`} className="absolute bottom-0 -translate-x-1/2 whitespace-nowrap rounded px-1 text-[9px] font-semibold text-white" style={{ left: ((d0(m.date) - min) / DAY) * px + px / 2, background: m.color }} data-testid="gantt-marker">{m.label}</div>)}
          </div>
        </div>
        {groups.map((g) => {
          const done = g.tasks.filter((t) => t.stato === "completata").length;
          return (
            <div key={g.key} data-testid={`gantt-phase-${g.key}`}>
              <button type="button" onClick={() => setClosed((c) => ({ ...c, [g.key]: !c[g.key] }))} className="flex w-full items-center gap-2 border-b border-slate-100 bg-slate-50/60 px-3 py-1.5 text-left text-sm font-semibold text-slate-800" data-testid={`gantt-phase-toggle-${g.key}`}>
                <span className="sticky left-3 inline-flex items-center gap-2">{closed[g.key] ? <ChevronRight className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}<span className="w-2.5 h-2.5 rounded-full" style={{ background: g.color || "#94a3b8" }} />{g.label}
                <span className="text-xs font-normal text-slate-500">{g.tasks.length} attività · {g.tasks.length ? Math.round((done / g.tasks.length) * 100) : 0}% completato</span></span>
              </button>
              {!closed[g.key] && g.tasks.map((t) => (
                <div key={t.id} className="flex border-b border-slate-100 hover:bg-slate-50/50" data-testid={`gantt-row-${t.id}`}>
                  <button type="button" onClick={() => onOpen(t)} className={`w-60 shrink-0 px-3 py-1.5 text-left sticky left-0 bg-white z-10 border-r border-slate-100 ${t.parent_id ? "pl-7" : ""}`}>
                    <div className="truncate text-sm text-slate-800">{t.titolo}</div>
                    <div className="truncate text-[11px] text-slate-500">{[rowSub?.(t), t.assignee || "Non assegnata"].filter(Boolean).join(" · ")}{t.dipendenze?.length > 0 && <span title={`Dipende da: ${t.dipendenze.map((x) => titles[x] || "attività non visibile").join(", ")}`} className="ml-1 inline-flex items-center text-slate-400" data-testid={`gantt-dep-${t.id}`}><Link2 className="w-3 h-3" />{t.dipendenze.length}</span>}</div>
                  </button>
                  <div className="relative h-9" style={{ width: W }}>
                    {markers.map((m, i) => line(((d0(m.date) - min) / DAY) * px + px / 2, `${m.color}99`, m.label, undefined, i))}
                    {line(today * px + px / 2, "#f87171", "Oggi", "gantt-today")}
                    {(t.data_inizio || t.scadenza) ? <Bar t={t} min={min} px={px} states={states} editable={canDates} onDates={onDates} onOpen={onOpen} /> : <span className="absolute left-2 top-2 text-[11px] text-slate-400">Senza date</span>}
                  </div>
                </div>))}
            </div>);
        })}
        {tasks.length === 0 && <div className="p-8 text-center text-sm text-slate-400">Nessuna attività da mostrare.</div>}
      </div>
    </div>
  );
});
