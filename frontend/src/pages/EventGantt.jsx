import { useEffect, useState, useCallback } from "react";
import { useParams, useNavigate, useSearchParams } from "react-router-dom";
import api from "@/lib/api";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import { ArrowLeft, Plus, Settings2, Download, Wrench } from "lucide-react";
import { GanttChart } from "@/components/gantt/GanttChart";
import { TaskList, Kanban } from "@/components/gantt/TaskViews";
import { TaskDialog } from "@/components/gantt/TaskDialog";
import { GanttSettings } from "@/components/gantt/GanttSettings";
import { err, inp, download } from "@/components/gantt/util";

const VIEWS = [["gantt", "Gantt"], ["elenco", "Elenco"], ["kanban", "Kanban"]];

export default function EventGantt() {
  const { id } = useParams();
  const nav = useNavigate();
  const [sp, setSp] = useSearchParams();
  const [d, setD] = useState(null);
  const [cfg, setCfg] = useState(null);
  const [view, setView] = useState(window.innerWidth < 640 ? "elenco" : "gantt");
  const [zoom, setZoom] = useState("settimana");
  const [f, setF] = useState({ fase: "", stato: "", assignee: "", q: "", late: false });
  const [dlg, setDlg] = useState(sp.get("attivita") || null);
  const [settings, setSettings] = useState(false);
  const [exp, setExp] = useState(false);
  const load = useCallback(async () => {
    try { const [a, b] = await Promise.all([api.get(`/gantt/events/${id}`), api.get("/gantt/config")]); setD(a.data); setCfg(b.data); }
    catch (e) { err(e); nav("/gantt"); }
  }, [id, nav]);
  useEffect(() => { load(); }, [load]);
  if (!d || !cfg) return <div className="p-8 text-sm text-slate-400">Caricamento…</div>;
  const caps = d.caps;
  const tasks = d.tasks.filter((t) => (!f.fase || t.categoria_id === f.fase) && (!f.stato || t.stato === f.stato) && (!f.assignee || t.assignee_id === f.assignee) && (!f.late || t.late) && (!f.q || t.titolo.toLowerCase().includes(f.q.toLowerCase())));
  const close = () => { setDlg(null); if (sp.get("attivita")) setSp({}, { replace: true }); };
  const dates = async (t, patch) => { try { await api.put(`/gantt/tasks/${t.id}`, patch); toast.success("Date aggiornate"); load(); } catch (e) { err(e); } };
  const status = async (t, stato) => { try { await api.post(`/gantt/tasks/${t.id}/status`, { stato }); toast.success("Stato aggiornato: referente avvisato"); load(); } catch (e) { err(e); } };
  const canMove = (t) => caps.full || (caps.status && (t.assignee_id === cfg.me || caps.edit));
  const doExport = (format, kind) => { setExp(false); download(`/gantt/events/${id}/export`, { format, kind, fase: f.fase, stato: f.stato, assignee: f.assignee }, `gantt_${kind}.${format}`); };
  const s = d.stats;
  return (
    <div className="space-y-4 animate-fade-up" data-testid="event-gantt">
      <button onClick={() => nav("/gantt")} className="flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800" data-testid="gantt-back"><ArrowLeft className="w-4 h-4" />Gantt</button>
      <div className="flex flex-wrap items-end gap-3">
        <div className="flex-1 min-w-[14rem]"><h1 className="text-2xl md:text-3xl font-bold tracking-tight text-slate-900 font-display">Gantt · {d.event.nome}</h1>
          <p className="text-sm text-slate-500 mt-1" data-testid="gantt-stats">{s.total} attività · {s.completate} concluse ({s.percent}%) · <span className={s.in_ritardo ? "font-semibold text-red-600" : ""}>{s.in_ritardo} in ritardo</span></p></div>
        {caps.create && <Button onClick={() => setDlg("new")} className="bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" data-testid="gantt-new-task"><Plus className="w-4 h-4 mr-1" />Nuova attività</Button>}
        {caps.phases && <Button variant="outline" onClick={() => setSettings(true)} data-testid="gantt-open-settings"><Settings2 className="w-4 h-4 mr-1" />Configura</Button>}
        {caps.export && <div className="relative"><Button variant="outline" onClick={() => setExp(!exp)} data-testid="gantt-export"><Download className="w-4 h-4 mr-1" />Esporta</Button>
          {exp && <div className="absolute right-0 z-30 mt-1 w-64 rounded-lg border border-slate-200 bg-white p-1 shadow-lg text-sm">
            {[["xlsx", "gantt", "Excel delle attività"], ["pdf", "gantt", "PDF del diagramma Gantt"], ["pdf", "aree", "PDF per area organizzativa"], ["pdf", "collaboratori", "PDF per Collaboratore"]].map(([fm, k, l]) => (
              <button key={l} type="button" onClick={() => doExport(fm, k)} className="block w-full rounded px-3 py-2 text-left hover:bg-slate-50" data-testid={`gantt-export-${fm}-${k}`}>{l}</button>))}</div>}</div>}
        {caps.full && <Button variant="ghost" onClick={() => nav(`/eventi/${id}/gantt/strumenti`)} title="Modelli CRMEvent, copia da un'edizione precedente, costi" data-testid="gantt-tools"><Wrench className="w-4 h-4 mr-1" />Strumenti</Button>}
      </div>
      <div className="h-2 rounded-full bg-slate-100 overflow-hidden"><div className="h-full bg-emerald-500" style={{ width: `${s.percent}%` }} data-testid="gantt-progress" /></div>
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex rounded-lg border border-slate-200 bg-white p-0.5">{VIEWS.map(([k, l]) => <button key={k} type="button" onClick={() => setView(k)} className={`rounded-md px-3 py-1.5 text-sm font-semibold ${view === k ? "bg-slate-900 text-white" : "text-slate-600"}`} data-testid={`gantt-view-${k}`}>{l}</button>)}</div>
        {view === "gantt" && <select className={`${inp} h-9 !w-auto`} value={zoom} onChange={(e) => setZoom(e.target.value)} aria-label="Scala temporale" data-testid="gantt-zoom"><option value="giorno">Giornaliera</option><option value="settimana">Settimanale</option><option value="mese">Mensile</option></select>}
        <select className={`${inp} h-9 !w-auto`} value={f.fase} onChange={(e) => setF({ ...f, fase: e.target.value })} aria-label="Fase" data-testid="gantt-filter-fase"><option value="">Tutte le fasi</option>{d.phases.map((p) => <option key={p.id} value={p.id}>{p.name}{p.archived ? " (archiviata)" : ""}</option>)}</select>
        <select className={`${inp} h-9 !w-auto`} value={f.stato} onChange={(e) => setF({ ...f, stato: e.target.value })} aria-label="Stato" data-testid="gantt-filter-stato"><option value="">Tutti gli stati</option>{cfg.states.map((x) => <option key={x.key} value={x.key}>{x.label}</option>)}</select>
        <select className={`${inp} h-9 !w-auto`} value={f.assignee} onChange={(e) => setF({ ...f, assignee: e.target.value })} aria-label="Collaboratore" data-testid="gantt-filter-assignee"><option value="">Tutti i Collaboratori</option>{cfg.members.map((m) => <option key={m.user_id} value={m.user_id}>{m.name}</option>)}</select>
        <input className={`${inp} h-9 !w-40`} placeholder="Cerca…" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} data-testid="gantt-filter-q" />
        <label className="flex items-center gap-1.5 text-sm text-slate-600"><input type="checkbox" className="accent-tiffany" checked={f.late} onChange={(e) => setF({ ...f, late: e.target.checked })} data-testid="gantt-filter-late" />Solo in ritardo</label>
      </div>
      {view === "gantt" && <GanttChart phases={d.phases} tasks={tasks} states={cfg.states} zoom={zoom} canDates={caps.deadlines} onDates={dates} onOpen={(t) => setDlg(t.id)} />}
      {view === "elenco" && <TaskList tasks={tasks} states={cfg.states} onOpen={(t) => setDlg(t.id)} />}
      {view === "kanban" && <Kanban tasks={tasks} states={cfg.states} canMove={canMove} onStatus={status} onOpen={(t) => setDlg(t.id)} />}
      {dlg && <TaskDialog key={dlg} taskId={dlg === "new" ? null : dlg} eventId={id} cfg={cfg} phases={d.phases} tasks={d.tasks} staff={d.staff} onClose={close} onChanged={(newId) => { load(); if (newId) setDlg(newId); }} />}
      {settings && <GanttSettings eventId={id} phases={d.phases} cfg={cfg} reload={load} onClose={() => setSettings(false)} />}
    </div>
  );
}
