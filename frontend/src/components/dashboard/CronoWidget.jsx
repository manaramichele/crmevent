import { createPortal } from "react-dom";
import { useEffect, useState, useCallback, useRef, useMemo } from "react";
import api from "@/lib/api";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import { Plus, Settings2, Download, Maximize2, Minimize2, ChevronLeft, ChevronRight, ArrowLeft, Wrench } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { GanttChart } from "@/components/gantt/GanttChart";
import { TaskList, Kanban } from "@/components/gantt/TaskViews";
import { TaskDialog } from "@/components/gantt/TaskDialog";
import { GanttSettings } from "@/components/gantt/GanttSettings";
import { err, inp, download } from "@/components/gantt/util";

const VIEWS = [["gantt", "Gantt"], ["elenco", "Elenco"], ["kanban", "Kanban"]];
const F0 = { fase: "", stato: "", assignee: "", referente: "", priorita: "", q: "" };
const CLS = { da_iniziare: (t) => t.stato === "da_fare" && !t.late, in_corso: (t) => !["da_fare", "completata"].includes(t.stato) && !t.late, completate: (t) => t.stato === "completata", in_ritardo: (t) => t.late };

// Widget Cronoprogramma: stessi dati e stessi componenti di Gantt / Elenco / Kanban. `quick` = filtro rapido scelto da un riquadro.
export default function CronoWidget({ eventIds, events, prefs, savePrefs, quick, setQuick, openTask, onChanged, refreshKey }) {
  const nav = useNavigate();
  const saved = useMemo(() => JSON.parse(sessionStorage.getItem("crono_ui") || "null") || {}, []);
  const [d, setD] = useState(null);
  const [cfg, setCfg] = useState(null);
  const [ui, setUi] = useState({ view: window.innerWidth < 640 ? "elenco" : prefs.crono.view, zoom: prefs.crono.zoom, group: prefs.crono.group, f: F0, ...saved });
  const [prev, setPrev] = useState(null);
  const [full, setFull] = useState(false);
  const [dlg, setDlg] = useState(openTask || null);
  const [evData, setEvData] = useState(null);
  const [target, setTarget] = useState("");
  const [settings, setSettings] = useState(false);
  const [exp, setExp] = useState(false);
  const [unread, setUnread] = useState([]);
  const chart = useRef(null);
  const scroll = useRef(saved.scroll);
  const set = (patch) => setUi((u) => ({ ...u, ...patch }));
  const key = eventIds.join(",");
  const load = useCallback(async () => {
    try {
      const [a, b, n] = await Promise.all([api.get("/gantt/overview", { params: { events: key || "-" } }), api.get("/gantt/config"), api.get("/gantt/notifications")]);
      setD(a.data); setCfg(b.data); setUnread(n.data.items.filter((x) => !x.read).map((x) => x.task_id));
    } catch (e) { setD({ error: true }); }
  }, [key]);
  useEffect(() => { load(); }, [load, refreshKey]);
  useEffect(() => { sessionStorage.setItem("crono_ui", JSON.stringify({ ...ui, scroll: scroll.current })); }, [ui]);
  useEffect(() => { if (quick && !prev) { setPrev({ view: ui.view }); set({ view: "elenco" }); } if (!quick && prev) { set({ view: prev.view }); setPrev(null); } }, [quick]); // eslint-disable-line react-hooks/exhaustive-deps
  const evId = eventIds.length === 1 ? eventIds[0] : target;
  useEffect(() => { setEvData(null); if (evId && (dlg || settings)) api.get(`/gantt/events/${evId}`).then(({ data }) => setEvData(data)).catch(err); }, [evId, dlg, settings]);
  if (!d || !cfg) return <div className="h-64 animate-pulse rounded-xl bg-slate-100" data-testid="crono-skeleton" />;
  if (d.error) return <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700" data-testid="crono-error">Non è stato possibile caricare il Cronoprogramma. <button className="underline" onClick={load}>Riprova</button></div>;
  const caps = d.caps, f = ui.f;
  const evName = (id) => events.find((e) => e.id === id)?.nome || "";
  const base = d.tasks.filter((t) => (!f.fase || (t.fase || "") === f.fase) && (!f.assignee || t.assignee_id === f.assignee) && (!f.referente || t.referente_id === f.referente) && (!f.priorita || t.priorita === f.priorita) && (!f.q || t.titolo.toLowerCase().includes(f.q.toLowerCase())));
  const qf = !quick ? null : quick.key === "late" ? (t) => t.late : quick.key === "unread" ? (t) => unread.includes(t.id) : quick.key.startsWith("stato:") ? (t) => t.stato === quick.key.slice(6) : CLS[quick.key.slice(4)] || null;
  const tasks = base.filter((t) => (!f.stato || t.stato === f.stato) && (!qf || qf(t)));
  if (quick?.key === "collab") tasks.sort((a, b) => (a.assignee || "~").localeCompare(b.assignee || "~"));
  if (quick?.key === "percent") tasks.sort((a, b) => (a.stato === "completata") - (b.stato === "completata"));
  const done = base.filter((t) => t.stato === "completata").length;
  const tiles = [["all", "Attività", base.length], ...cfg.states.map((s) => [`stato:${s.key}`, s.label, base.filter((t) => t.stato === s.key).length, s.color]), ["late", "In ritardo", base.filter((t) => t.late).length, "#ef4444"],
    ["percent", "Completamento", `${base.length ? Math.round((done / base.length) * 100) : 0}%`], ["collab", "Collaboratori coinvolti", new Set(base.map((t) => t.assignee_id).filter(Boolean)).size], ["unread", "Comunicazioni non lette", new Set(unread).size]];
  const multi = eventIds.length !== 1;
  const groups = ui.group === "evento" && multi
    ? events.filter((e) => tasks.some((t) => t.event_id === e.id)).map((e) => ({ key: e.id, label: e.nome, color: "#0abab5", tasks: tasks.filter((t) => t.event_id === e.id) }))
    : [...new Set(tasks.map((t) => t.fase || "Senza area"))].map((n) => ({ key: n, label: n, color: d.phases.find((p) => p.name === n)?.colore, tasks: tasks.filter((t) => (t.fase || "Senza area") === n) }));
  const markers = events.filter((e) => eventIds.includes(e.id)).flatMap((e) => [e.data_inizio && { date: e.data_inizio, label: multi ? e.nome : "Evento", color: "#0f172a" }, e.data_inizio_allestimento && { date: e.data_inizio_allestimento, label: "Allestimento", color: "#8b5cf6" }].filter(Boolean));
  const after = () => { load(); onChanged(); };
  const dates = async (t, patch) => {
    setD((x) => ({ ...x, tasks: x.tasks.map((y) => (y.id === t.id ? { ...y, ...patch } : y)) }));
    try { const { data } = await api.put(`/gantt/tasks/${t.id}`, patch); toast.success("Date salvate"); (data.warnings || []).forEach((w) => toast.warning(w)); after(); }
    catch (e) { err(e); load(); }
  };
  const status = async (t, stato) => { try { await api.post(`/gantt/tasks/${t.id}/status`, { stato }); toast.success("Stato aggiornato: referente avvisato"); after(); } catch (e) { err(e); } };
  const canMove = (t) => caps.full || (caps.status && (t.assignee_id === cfg.me || caps.edit));
  const need = (fn) => () => (evId ? fn() : toast.info("Scegli l'evento nel menu «Evento di lavoro» qui accanto"));
  const view = (k) => { set({ view: k }); if (!quick) savePrefs({ crono: { view: k, zoom: ui.zoom, group: ui.group } }); };
  const sel = (k, all, opts) => <select className={`${inp} h-9 !w-auto max-w-[11rem]`} value={f[k]} onChange={(e) => set({ f: { ...f, [k]: e.target.value } })} aria-label={all} data-testid={`crono-filter-${k}`}><option value="">{all}</option>{opts.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>;
  const members = cfg.members.map((m) => [m.user_id, m.name]);
  const widgetUi = (
    <div className={full ? "fixed inset-0 z-[45] overflow-auto bg-slate-50 p-4 space-y-3" : "space-y-3"} data-testid="crono-widget">
      <div className="grid grid-cols-3 sm:grid-cols-5 xl:grid-cols-10 gap-2" data-testid="crono-tiles">
        {tiles.map(([k, l, v, color]) => { const on = quick ? quick.key === k : k === "all"; return (
          <button key={k} type="button" onClick={() => (k === "all" ? setQuick(null) : setQuick({ key: k, label: l }))} className={`rounded-xl border bg-white px-2.5 py-2 text-left transition-colors ${on ? "border-tiffany ring-1 ring-tiffany" : "border-slate-200 hover:border-slate-300"}`} data-testid={`crono-tile-${k}`}>
            <div className="flex items-center gap-1.5 text-lg font-bold text-slate-900">{color && <span className="w-2 h-2 rounded-full" style={{ background: color }} />}{v}</div><div className="truncate text-[11px] text-slate-500">{l}</div></button>); })}
      </div>
      {quick && <div className="flex flex-wrap items-center gap-2 rounded-lg bg-tiffany/10 px-3 py-2 text-sm" data-testid="crono-quick"><b>{quick.label}</b><span className="text-slate-600">{tasks.length} attività · restano attivi evento, area, referente e Collaboratore scelti</span>
        <Button size="sm" variant="outline" className="ml-auto" onClick={() => setQuick(null)} data-testid="crono-back"><ArrowLeft className="w-4 h-4 mr-1" />Torna al Cronoprogramma</Button></div>}
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex rounded-lg border border-slate-200 bg-white p-0.5">{VIEWS.map(([k, l]) => <button key={k} type="button" onClick={() => view(k)} className={`rounded-md px-3 py-1.5 text-sm font-semibold ${ui.view === k ? "bg-slate-900 text-white" : "text-slate-600"}`} data-testid={`gantt-view-${k}`}>{l}</button>)}</div>
        {ui.view === "gantt" && <>
          <select className={`${inp} h-9 !w-auto`} value={ui.zoom} onChange={(e) => { scroll.current = undefined; set({ zoom: e.target.value }); savePrefs({ crono: { view: ui.view, zoom: e.target.value, group: ui.group } }); }} aria-label="Scala temporale" data-testid="gantt-zoom"><option value="giorno">Giornaliera</option><option value="settimana">Settimanale</option><option value="mese">Mensile</option><option value="anno">Annuale</option></select>
          <div className="flex items-center rounded-lg border border-slate-200 bg-white"><button type="button" className="p-2" onClick={() => chart.current?.shift(-1)} aria-label="Periodo precedente" data-testid="crono-prev"><ChevronLeft className="w-4 h-4" /></button><button type="button" className="px-2 text-sm font-semibold" onClick={() => chart.current?.goToday()} data-testid="crono-today">Oggi</button><button type="button" className="p-2" onClick={() => chart.current?.shift(1)} aria-label="Periodo successivo" data-testid="crono-next"><ChevronRight className="w-4 h-4" /></button></div>
          {multi && <select className={`${inp} h-9 !w-auto`} value={ui.group} onChange={(e) => set({ group: e.target.value })} aria-label="Raggruppa" data-testid="crono-group"><option value="area">Per area</option><option value="evento">Per evento</option></select>}</>}
        {sel("fase", "Tutte le aree", d.fasi.map((x) => [x, x]))}{sel("referente", "Tutti i referenti", members)}{sel("assignee", "Tutti i Collaboratori", members)}{sel("stato", "Tutti gli stati", cfg.states.map((x) => [x.key, x.label]))}{sel("priorita", "Tutte le priorità", [["normale", "Normale"], ["importante", "Importante"], ["critica", "Critica"]])}
        <input className={`${inp} h-9 !w-32`} placeholder="Cerca…" value={f.q} onChange={(e) => set({ f: { ...f, q: e.target.value } })} data-testid="gantt-filter-q" />
        <div className="ml-auto flex flex-wrap items-center gap-2">
          {multi && (caps.create || caps.phases || caps.export) && <select className={`${inp} h-9 !w-auto max-w-[12rem]`} value={target} onChange={(e) => setTarget(e.target.value)} aria-label="Evento di lavoro" data-testid="crono-target"><option value="">Evento di lavoro…</option>{events.filter((e) => eventIds.includes(e.id)).map((e) => <option key={e.id} value={e.id}>{e.nome}</option>)}</select>}
          {caps.create && <Button size="sm" onClick={need(() => setDlg("new"))} className="bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" data-testid="gantt-new-task"><Plus className="w-4 h-4 mr-1" />Nuova attività</Button>}
          {caps.phases && <Button size="sm" variant="outline" onClick={need(() => setSettings(true))} data-testid="gantt-open-settings"><Settings2 className="w-4 h-4 mr-1" />Configura</Button>}
          {caps.export && <div className="relative"><Button size="sm" variant="outline" onClick={need(() => setExp(!exp))} data-testid="gantt-export"><Download className="w-4 h-4 mr-1" />Esporta</Button>
            {exp && <div className="absolute right-0 z-30 mt-1 w-64 rounded-lg border border-slate-200 bg-white p-1 shadow-lg text-sm">{[["xlsx", "gantt", "Excel delle attività"], ["pdf", "gantt", "PDF del diagramma Gantt"], ["pdf", "aree", "PDF per area organizzativa"], ["pdf", "collaboratori", "PDF per Collaboratore"]].map(([fm, k, l]) => (
              <button key={l} type="button" onClick={() => { setExp(false); download(`/gantt/events/${evId}/export`, { format: fm, kind: k, stato: f.stato, assignee: f.assignee }, `cronoprogramma_${k}.${fm}`); }} className="block w-full rounded px-3 py-2 text-left hover:bg-slate-50" data-testid={`gantt-export-${fm}-${k}`}>{l}</button>))}</div>}</div>}
          {caps.full && <Button size="sm" variant="ghost" onClick={need(() => nav(`/eventi/${evId}/gantt/strumenti`))} title="Modelli CRMEvent, copia da un'edizione precedente, eliminazione attività" data-testid="gantt-tools"><Wrench className="w-4 h-4" /></Button>}
          <Button size="sm" variant="ghost" onClick={() => setFull(!full)} title={full ? "Esci da tutto schermo" : "Tutto schermo"} data-testid="crono-fullscreen">{full ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}</Button>
        </div>
      </div>
      {ui.view === "gantt" && <GanttChart ref={chart} groups={groups} states={cfg.states} zoom={ui.zoom} canDates={caps.deadlines} onDates={dates} onOpen={(t) => setDlg(t.id)} markers={markers} rowSub={multi && ui.group === "area" ? (t) => evName(t.event_id) : null} initialScroll={scroll.current} onScroll={(x) => { scroll.current = x; }} />}
      {ui.view === "elenco" && <TaskList tasks={tasks} states={cfg.states} showEvent={multi} eventName={evName} onOpen={(t) => setDlg(t.id)} />}
      {ui.view === "kanban" && <Kanban tasks={tasks} states={cfg.states} canMove={canMove} onStatus={status} onOpen={(t) => setDlg(t.id)} />}
      {dlg && (dlg !== "new" || evData) && <TaskDialog key={dlg} taskId={dlg === "new" ? null : dlg} eventId={evId} cfg={cfg} phases={evData?.phases} tasks={evData?.tasks} onClose={() => setDlg(null)} onChanged={(id) => { after(); if (id) setDlg(id); }} />}
      {settings && evData && <GanttSettings eventId={evId} phases={evData.phases} cfg={cfg} reload={() => { api.get(`/gantt/events/${evId}`).then(({ data }) => setEvData(data)); after(); }} onClose={() => setSettings(false)} />}
    </div>
  );
  return full ? createPortal(widgetUi, document.body) : widgetUi;
}
