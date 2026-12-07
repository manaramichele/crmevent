import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "@/lib/api";
import { TaskList } from "@/components/gantt/TaskViews";
import { inp, itDateTime, err } from "@/components/gantt/util";

const Stat = ({ k, l, v, red }) => <div className="bg-white border border-slate-200 rounded-xl p-3 shadow-sm" data-testid={`gantt-ov-${k}`}><div className={`text-2xl font-bold ${red && v ? "text-red-600" : "text-slate-900"}`}>{v}</div><div className="text-xs text-slate-500">{l}</div></div>;

export default function GanttOverview() {
  const nav = useNavigate();
  const [f, setF] = useState({ event_id: "", fase: "", referente: "", assignee: "", stato: "" });
  const [d, setD] = useState(null);
  const [cfg, setCfg] = useState(null);
  useEffect(() => { api.get("/gantt/config").then(({ data }) => setCfg(data)).catch(err); }, []);
  useEffect(() => { api.get("/gantt/overview", { params: f }).then(({ data }) => setD(data)).catch(err); }, [f]);
  if (!d || !cfg) return <div className="p-8 text-sm text-slate-400">Caricamento…</div>;
  const s = d.stats;
  const sel = (k, all, opts) => <select className={`${inp} h-9 !w-auto`} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} aria-label={all} data-testid={`gantt-ov-filter-${k}`}><option value="">{all}</option>{opts.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>;
  const members = cfg.members.map((m) => [m.user_id, m.name]);
  const evName = (id) => d.events.find((e) => e.id === id)?.nome || "";
  return (
    <div className="space-y-5 animate-fade-up" data-testid="gantt-overview">
      <div><h1 className="text-2xl md:text-3xl font-bold tracking-tight text-slate-900 font-display">Gantt</h1>
        <p className="text-sm text-slate-500 mt-1">{d.caps.full ? "Tutte le attività organizzative della tua organizzazione" : "Le attività che puoi consultare"}</p></div>
      <div className="flex flex-wrap gap-2" data-testid="gantt-ov-events">
        {d.events.slice(0, 12).map((e) => <button key={e.id} type="button" onClick={() => nav(`/eventi/${e.id}/gantt`)} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-800 hover:border-tiffany" data-testid={`gantt-ov-open-${e.id}`}>{e.nome}<span className="ml-2 text-xs font-normal text-slate-400">Apri Gantt</span></button>)}
      </div>
      <div className="flex flex-wrap gap-2">
        {sel("event_id", "Tutti gli eventi", d.events.map((e) => [e.id, e.nome]))}{sel("fase", "Tutte le aree", d.fasi.map((x) => [x, x]))}{sel("referente", "Tutti i referenti", members)}{sel("assignee", "Tutti i Collaboratori", members)}{sel("stato", "Tutti gli stati", cfg.states.map((x) => [x.key, x.label]))}
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2">
        <Stat k="total" l="Attività" v={s.total} />{cfg.states.map((x) => <Stat key={x.key} k={x.key} l={x.label} v={s.per_stato[x.key] || 0} />)}
        <Stat k="late" l="In ritardo" v={s.in_ritardo} red /><Stat k="percent" l="Completamento" v={`${s.percent}%`} /><Stat k="collab" l="Collaboratori coinvolti" v={s.collaboratori} /><Stat k="unread" l="Comunicazioni non lette" v={d.unread} />
      </div>
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <div className="xl:col-span-2"><TaskList tasks={d.tasks} states={cfg.states} showEvent eventName={evName} onOpen={(t) => nav(`/eventi/${t.event_id}/gantt?attivita=${t.id}`)} /></div>
        <div className="rounded-xl border border-slate-200 bg-white p-4" data-testid="gantt-ov-updates"><div className="mb-2 text-sm font-semibold text-slate-800">Ultimi aggiornamenti</div>
          {d.updates.length === 0 && <div className="text-sm text-slate-400">Nessun aggiornamento.</div>}
          {d.updates.map((h) => <button key={h.id} type="button" onClick={() => nav(`/eventi/${h.event_id}/gantt?attivita=${h.task_id}`)} className="block w-full border-t border-slate-100 py-2 text-left text-sm first:border-t-0"><div className="text-slate-800">{h.titolo}</div><div className="text-xs text-slate-500">{h.user_name} · {h.action.replace("_", " ")}{h.data?.a ? ` → ${h.data.a}` : ""} · {itDateTime(h.created_at)}</div></button>)}
        </div>
      </div>
    </div>
  );
}
