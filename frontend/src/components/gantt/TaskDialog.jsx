import { useEffect, useState } from "react";
import api from "@/lib/api";
import { fileUrl } from "@/components/crm";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import { Paperclip, Send, BellRing, AlertTriangle, X } from "lucide-react";
import { StateChip, PRIO, itDate, itDateTime, err, inp, lbl, uploadFiles } from "./util";
import { GanttPerms } from "./GanttPerms";

const HIST = { creazione: "Attività creata", assegnazione: "Assegnata", cambio_collaboratore: "Cambio Collaboratore", referente: "Cambio referente", date: "Date modificate", stato: "Cambio di stato",
  completamento: "Completata", riapertura: "Riaperta", comunicazione: "Nuova comunicazione", richiesta_aggiornamento: "Richiesta di aggiornamento", allegati: "Allegati aggiornati", modifica: "Dettagli modificati" };
const histText = (h) => {
  const d = h.data || {};
  if (d.da !== undefined || d.a !== undefined) return `${d.da || "—"} → ${d.a || "—"}${d.messaggio ? ` · «${d.messaggio}»` : ""}`;
  if (h.action === "date") return Object.entries(d).map(([k, v]) => `${k === "scadenza" ? "Scadenza" : "Inizio"}: ${itDate(v.da) || "—"} → ${itDate(v.a) || "—"}`).join(" · ");
  return d.modello ? `Dal modello «${d.modello}»` : "";
};

function Files({ list = [], onRemove }) {
  if (!list.length) return null;
  return <div className="flex flex-wrap gap-1.5">{list.map((f, i) => <span key={i} className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 text-xs"><a href={fileUrl(f.url)} target="_blank" rel="noreferrer" className="text-tiffany-active hover:underline">{f.filename}</a>{onRemove && <button type="button" onClick={() => onRemove(i)} aria-label="Rimuovi allegato"><X className="w-3 h-3" /></button>}</span>)}</div>;
}
function Attach({ onFiles, testid }) {
  return <label className="inline-flex h-9 cursor-pointer items-center gap-1 rounded-lg border border-slate-200 px-2.5 text-xs font-semibold text-slate-600 hover:bg-slate-50"><Paperclip className="w-3.5 h-3.5" />Allega
    <input type="file" multiple className="hidden" onChange={async (e) => { try { onFiles(await uploadFiles([...e.target.files])); } catch (x) { err(x); } e.target.value = ""; }} data-testid={testid} /></label>;
}

export function TaskDialog({ taskId, eventId, cfg, phases, tasks, staff = [], onClose, onChanged }) {
  const isNew = !taskId;
  const [d, setD] = useState(null);
  const [f, setF] = useState({ titolo: "", descrizione: "", categoria_id: phases.find((p) => !p.archived)?.id || "", priorita: "normale", data_inizio: "", scadenza: "", note: "", allegati: [], parent_id: "", dipendenze: [], responsabile_id: "" });
  const [tab, setTab] = useState("dettagli");
  const [as, setAs] = useState({ assignee_id: "", message: "", scadenza: "", allegati: [] });
  const [msg, setMsg] = useState({ text: "", allegati: [] });
  const [stMsg, setStMsg] = useState("");
  const [noPerm, setNoPerm] = useState(null);
  const load = async () => {
    if (isNew) return;
    try { const { data } = await api.get(`/gantt/tasks/${taskId}`); setD(data); const t = data.task; setF({ ...f, ...Object.fromEntries(Object.keys(f).map((k) => [k, t[k] ?? f[k]])) }); setAs((a) => ({ ...a, assignee_id: t.assignee_id || "", scadenza: "" })); }
    catch (e) { err(e); onClose(); }
  };
  useEffect(() => { load(); }, [taskId]); // eslint-disable-line react-hooks/exhaustive-deps
  const can = isNew ? { edit: true, deadlines: true, assign: cfg.caps.assign } : d?.can || {};
  const ro = !can.edit;
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const phase = phases.find((p) => p.id === f.categoria_id);
  const refName = cfg.members.find((m) => m.user_id === phase?.referente_id)?.name;
  const save = async () => {
    const body = { ...f, parent_id: f.parent_id || null, responsabile_id: f.responsabile_id || null, data_inizio: f.data_inizio || null, scadenza: f.scadenza || null };
    if (!can.deadlines) { delete body.data_inizio; delete body.scadenza; }
    try {
      if (isNew) { const { data } = await api.post(`/gantt/events/${eventId}/tasks`, body); toast.success("Attività creata"); onChanged(data.id); }
      else { await api.put(`/gantt/tasks/${taskId}`, body); toast.success("Attività aggiornata"); onChanged(); load(); }
    } catch (e) { err(e); }
  };
  const assign = async () => {
    try { await api.post(`/gantt/tasks/${taskId}/assign`, { ...as, scadenza: as.scadenza || null }); toast.success("Attività assegnata: Collaboratore e referente avvisati"); setAs({ ...as, message: "", allegati: [] }); onChanged(); load(); }
    catch (e) { const x = e.response?.data?.detail; if (x?.code === "no_perm") setNoPerm({ ...x, gantt: x.gantt || { access: true, scope: "own", status: true, comms: true } }); else err(e); }
  };
  const grant = async () => { try { await api.put(`/gantt/collab-perms/${noPerm.user_id}`, noPerm.gantt); setNoPerm(null); await assign(); } catch (e) { err(e); } };
  const status = async (stato) => { try { await api.post(`/gantt/tasks/${taskId}/status`, { stato, message: stMsg || null }); setStMsg(""); toast.success("Stato aggiornato"); onChanged(); load(); } catch (e) { err(e); } };
  const send = async (kind = "message") => { try { await api.post(`/gantt/tasks/${taskId}/messages`, { ...msg, kind }); setMsg({ text: "", allegati: [] }); load(); onChanged(); } catch (e) { err(e); } };
  if (!isNew && !d) return null;
  const t = d?.task;
  const others = tasks.filter((x) => x.id !== taskId);
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-3xl max-h-[92vh] overflow-y-auto" data-testid="gantt-task-dialog">
        <DialogHeader>
          <DialogTitle>{isNew ? "Nuova attività" : t.titolo}</DialogTitle>
          <DialogDescription>{isNew ? "Il referente viene ripreso dalla fase organizzativa." : [t.fase, t.assignee ? `Collaboratore: ${t.assignee}` : "Non assegnata", t.referente && `Referente: ${t.referente}`].filter(Boolean).join(" · ")}</DialogDescription>
        </DialogHeader>
        {!isNew && <>
          <div className="rounded-lg border border-slate-200 p-3 space-y-2" data-testid="gantt-status-box">
            <div className="flex flex-wrap items-center gap-2"><span className={lbl}>Stato</span><StateChip states={cfg.states} value={t.stato} late={t.late} /></div>
            {can.status && <><div className="flex flex-wrap gap-1.5">{cfg.states.filter((s) => s.key !== t.stato).map((s) => (
              <button key={s.key} type="button" onClick={() => status(s.key)} className="rounded-full border px-3 py-1 text-xs font-semibold text-slate-800 hover:opacity-80" style={{ borderColor: s.color, background: `${s.color}22` }} data-testid={`gantt-set-state-${s.key}`}>{s.label}</button>))}</div>
              <input className={`${inp} h-9`} placeholder="Messaggio di aggiornamento (facoltativo)" value={stMsg} onChange={(e) => setStMsg(e.target.value)} data-testid="gantt-status-message" /></>}
          </div>
          <div className="flex gap-1 border-b border-slate-200">{[["dettagli", "Dettagli"], ["comunicazioni", `Comunicazioni (${d.messages.length})`], ["storico", "Storico"]].map(([k, l]) => (
            <button key={k} type="button" onClick={() => setTab(k)} className={`px-3 py-2 text-sm font-semibold ${tab === k ? "border-b-2 border-tiffany text-slate-900" : "text-slate-500"}`} data-testid={`gantt-tab-${k}`}>{l}</button>))}</div>
        </>}
        {tab === "dettagli" && <div className="space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <label className="sm:col-span-2 space-y-1"><span className={lbl}>Titolo</span><input className={inp} value={f.titolo} onChange={set("titolo")} disabled={ro} data-testid="gantt-task-titolo" /></label>
            <label className="sm:col-span-2 space-y-1"><span className={lbl}>Descrizione</span><textarea className={`${inp} h-20 py-2`} value={f.descrizione || ""} onChange={set("descrizione")} disabled={ro} data-testid="gantt-task-descrizione" /></label>
            <label className="space-y-1"><span className={lbl}>Fase organizzativa</span><select className={inp} value={f.categoria_id || ""} onChange={set("categoria_id")} disabled={ro} data-testid="gantt-task-fase"><option value="">Senza fase</option>{phases.filter((p) => !p.archived || p.id === f.categoria_id).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
            <div className="space-y-1"><span className={lbl}>Referente dell'area</span><div className={`${inp} flex items-center bg-slate-50 text-slate-600`} data-testid="gantt-task-referente">{refName || "Nessun referente per la fase"}</div></div>
            <label className="space-y-1"><span className={lbl}>Data di inizio prevista</span><input type="date" className={inp} value={f.data_inizio || ""} onChange={set("data_inizio")} disabled={!can.deadlines} data-testid="gantt-task-inizio" /></label>
            <label className="space-y-1"><span className={lbl}>Data di scadenza</span><input type="date" className={inp} value={f.scadenza || ""} onChange={set("scadenza")} disabled={!can.deadlines} data-testid="gantt-task-scadenza" /></label>
            <label className="space-y-1"><span className={lbl}>Priorità</span><select className={inp} value={f.priorita || "normale"} onChange={set("priorita")} disabled={ro} data-testid="gantt-task-priorita">{Object.entries(PRIO).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
            <label className="space-y-1"><span className={lbl}>Sottoattività di</span><select className={inp} value={f.parent_id || ""} onChange={set("parent_id")} disabled={ro} data-testid="gantt-task-parent"><option value="">Nessuna (attività principale)</option>{others.filter((x) => !x.parent_id).map((x) => <option key={x.id} value={x.id}>{x.titolo}</option>)}</select></label>
            {(staff.length > 0 || f.responsabile_id) && <label className="sm:col-span-2 space-y-1"><span className={lbl}>Staff di riferimento (facoltativo)</span><select className={inp} value={f.responsabile_id || ""} onChange={set("responsabile_id")} disabled={ro} data-testid="gantt-task-staff"><option value="">Nessuno</option>{staff.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></label>}
            <label className="sm:col-span-2 space-y-1"><span className={lbl}>Dipende da</span><select multiple className={`${inp} h-20 py-1`} value={f.dipendenze || []} onChange={(e) => setF({ ...f, dipendenze: [...e.target.selectedOptions].map((o) => o.value) })} disabled={ro} data-testid="gantt-task-deps">{others.map((x) => <option key={x.id} value={x.id}>{x.titolo}</option>)}</select></label>
            <label className="sm:col-span-2 space-y-1"><span className={lbl}>Note</span><textarea className={`${inp} h-16 py-2`} value={f.note || ""} onChange={set("note")} disabled={ro} data-testid="gantt-task-note" /></label>
            <div className="sm:col-span-2 space-y-1"><span className={lbl}>Allegati</span><div className="flex flex-wrap items-center gap-2"><Files list={f.allegati || []} onRemove={ro ? null : (i) => setF({ ...f, allegati: f.allegati.filter((_, j) => j !== i) })} />{!ro && <Attach onFiles={(x) => setF({ ...f, allegati: [...(f.allegati || []), ...x] })} testid="gantt-task-files" />}</div></div>
          </div>
          {!ro && <div className="flex justify-end"><Button onClick={save} className="bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" data-testid="gantt-task-save">{isNew ? "Crea attività" : "Salva modifiche"}</Button></div>}
          {!isNew && can.assign && <div className="rounded-lg border border-slate-200 p-3 space-y-2" data-testid="gantt-assign-box">
            <div className={lbl}>Assegnazione al Collaboratore</div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              <select className={inp} value={as.assignee_id} onChange={(e) => setAs({ ...as, assignee_id: e.target.value })} data-testid="gantt-assign-user"><option value="">Seleziona un account…</option>{cfg.members.map((m) => <option key={m.user_id} value={m.user_id}>{m.name} · {m.role_label}{m.has_access === false ? " (senza accesso Gantt)" : ""}</option>)}</select>
              <input type="date" className={inp} value={as.scadenza} onChange={(e) => setAs({ ...as, scadenza: e.target.value })} title="Nuova scadenza (facoltativa)" data-testid="gantt-assign-scadenza" />
            </div>
            <textarea className={`${inp} h-20 py-2`} placeholder="Messaggio di accompagnamento: istruzioni, richieste, informazioni operative" value={as.message} onChange={(e) => setAs({ ...as, message: e.target.value })} data-testid="gantt-assign-message" />
            <div className="flex flex-wrap items-center gap-2"><Attach onFiles={(x) => setAs({ ...as, allegati: [...as.allegati, ...x] })} testid="gantt-assign-files" /><Files list={as.allegati} onRemove={(i) => setAs({ ...as, allegati: as.allegati.filter((_, j) => j !== i) })} />
              <Button onClick={assign} disabled={!as.assignee_id} className="ml-auto bg-slate-900 hover:bg-slate-800 text-white" data-testid="gantt-assign-submit">Assegna attività</Button></div>
            {noPerm && <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 space-y-2" data-testid="gantt-noperm">
              <div className="flex items-start gap-2 text-sm text-amber-900"><AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" />{noPerm.message} Configura i permessi e conferma: non vengono concessi in automatico.</div>
              <GanttPerms value={noPerm.gantt} onChange={(gantt) => setNoPerm({ ...noPerm, gantt })} areas={[...new Set(phases.map((p) => p.name))]} />
              <div className="flex justify-end gap-2"><Button variant="outline" size="sm" onClick={() => setNoPerm(null)} data-testid="gantt-noperm-cancel">Annulla</Button><Button size="sm" onClick={grant} className="bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" data-testid="gantt-noperm-confirm">Salva permessi e assegna</Button></div>
            </div>}
          </div>}
        </div>}
        {tab === "comunicazioni" && <div className="space-y-3" data-testid="gantt-messages">
          <div className="max-h-72 space-y-2 overflow-y-auto">
            {d.messages.length === 0 && <div className="py-6 text-center text-sm text-slate-400">Nessuna comunicazione.</div>}
            {d.messages.map((m) => (
              <div key={m.id} className={`rounded-lg border p-2.5 text-sm ${m.user_id === cfg.me ? "ml-8 border-tiffany/40 bg-tiffany/5" : "mr-8 border-slate-200"}`} data-testid={`gantt-message-${m.id}`}>
                <div className="text-xs text-slate-500"><b className="text-slate-700">{m.author}</b> · {itDateTime(m.created_at)}{m.kind === "assign" && " · assegnazione"}{m.kind === "request_update" && " · richiesta di aggiornamento"}</div>
                <div className="mt-0.5 whitespace-pre-wrap text-slate-800">{m.text}</div><div className="mt-1"><Files list={m.allegati} /></div>
              </div>))}
          </div>
          {d.can.comms && <div className="space-y-2">
            <textarea className={`${inp} h-20 py-2`} placeholder="Scrivi un messaggio…" value={msg.text} onChange={(e) => setMsg({ ...msg, text: e.target.value })} data-testid="gantt-message-text" />
            <div className="flex flex-wrap items-center gap-2"><Attach onFiles={(x) => setMsg({ ...msg, allegati: [...msg.allegati, ...x] })} testid="gantt-message-files" /><Files list={msg.allegati} onRemove={(i) => setMsg({ ...msg, allegati: msg.allegati.filter((_, j) => j !== i) })} />
              {d.can_request && t.assignee_id && <Button variant="outline" size="sm" className="ml-auto" onClick={() => send("request_update")} data-testid="gantt-request-update"><BellRing className="w-4 h-4 mr-1" />Richiedi aggiornamento</Button>}
              <Button size="sm" onClick={() => send()} className={`${d.can_request && t.assignee_id ? "" : "ml-auto"} bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold`} data-testid="gantt-message-send"><Send className="w-4 h-4 mr-1" />Invia</Button></div>
          </div>}
        </div>}
        {tab === "storico" && <div className="max-h-96 space-y-1.5 overflow-y-auto" data-testid="gantt-history">
          {d.history.map((h) => <div key={h.id} className="rounded-lg border border-slate-200 px-3 py-2 text-sm"><span className="font-medium text-slate-800">{HIST[h.action] || h.action}</span><span className="text-slate-500"> · {h.user_name} · {itDateTime(h.created_at)}</span>{histText(h) && <div className="text-xs text-slate-600">{histText(h)}</div>}</div>)}
        </div>}
      </DialogContent>
    </Dialog>
  );
}
