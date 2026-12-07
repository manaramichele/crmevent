import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { ListChecks } from "lucide-react";
import { StateChip, itDate, err } from "./util";

// Dashboard: «Le mie attività» per i Collaboratori con permesso Gantt (nessuna chiamata per gli altri).
export default function MyTasks() {
  const { user } = useAuth();
  const nav = useNavigate();
  const [d, setD] = useState(null);
  const [states, setStates] = useState([]);
  const show = user?.org_role === "collaboratore" && !!user?.permissions?.gantt?.access;
  const load = () => Promise.all([api.get("/gantt/overview"), api.get("/gantt/config")]).then(([a, b]) => { setD(a.data); setStates(b.data.states); }).catch(() => setD(null));
  useEffect(() => { if (show) load(); }, [show]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!show || !d) return null;
  const m = d.mine;
  const next = (t) => { const i = states.findIndex((s) => s.key === t.stato); return states[i + 1]; };
  const advance = async (t, s) => { try { await api.post(`/gantt/tasks/${t.id}/status`, { stato: s.key }); load(); } catch (e) { err(e); } };
  return (
    <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm" data-testid="my-tasks">
      <div className="flex items-center gap-2 mb-3"><ListChecks className="w-5 h-5 text-tiffany-active" /><h2 className="font-semibold text-slate-900">Le mie attività</h2></div>
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2 mb-3">
        {[["assegnate", "Assegnate"], ["da_iniziare", "Da iniziare"], ["in_corso", "In corso"], ["in_scadenza", "In scadenza"], ["scadute", "Scadute"], ["completate", "Completate"]].map(([k, l]) => (
          <div key={k} className="rounded-lg bg-slate-50 p-2" data-testid={`my-tasks-${k}`}><div className={`text-xl font-bold ${k === "scadute" && m[k] ? "text-red-600" : "text-slate-900"}`}>{m[k]}</div><div className="text-[11px] text-slate-500">{l}</div></div>))}
        <div className="rounded-lg bg-slate-50 p-2" data-testid="my-tasks-unread"><div className="text-xl font-bold text-slate-900">{d.unread}</div><div className="text-[11px] text-slate-500">Comunicazioni non lette</div></div>
      </div>
      <div className="divide-y divide-slate-100">
        {m.tasks.filter((t) => t.stato !== "completata").slice(0, 8).map((t) => (
          <div key={t.id} className="flex flex-wrap items-center gap-2 py-2" data-testid={`my-task-${t.id}`}>
            <button type="button" onClick={() => nav(`/eventi/${t.event_id}/gantt?attivita=${t.id}`)} className="flex-1 min-w-[10rem] text-left"><div className="text-sm font-medium text-slate-800">{t.titolo}</div><div className={`text-xs ${t.late ? "font-semibold text-red-600" : "text-slate-500"}`}>{[t.fase, t.scadenza && `scadenza ${itDate(t.scadenza)}`].filter(Boolean).join(" · ")}</div></button>
            <StateChip states={states} value={t.stato} />
            {d.caps.status && next(t) && <button type="button" onClick={() => advance(t, next(t))} className="rounded-full border border-slate-300 px-3 py-1 text-xs font-semibold hover:bg-slate-50" data-testid={`my-task-advance-${t.id}`}>Segna «{next(t).label}»</button>}
          </div>))}
        {m.assegnate === 0 && <div className="py-4 text-center text-sm text-slate-400">Nessuna attività assegnata.</div>}
      </div>
    </div>
  );
}
