import { useEffect, useState } from "react";
import api from "@/lib/api";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import { ArrowUp, ArrowDown, Archive, ArchiveRestore, Plus, Trash2 } from "lucide-react";
import { err, inp, lbl, itDate } from "./util";
import { SearchSelect } from "./SearchSelect";
import { GanttPerms } from "./GanttPerms";

function Phases({ eventId, phases, cfg, reload }) {
  const [n, setN] = useState("");
  const [noPerm, setNoPerm] = useState(null);
  const upd = async (p, patch) => { try { await api.put(`/gantt/phases/${p.id}`, patch); reload(); } catch (e) { const x = e.response?.data?.detail; if (x?.code === "no_perm") setNoPerm({ ...x, p, patch, gantt: x.gantt?.access ? x.gantt : { access: true, scope: "areas", areas: [p.name.toLowerCase()], status: true, comms: true } }); else err(e); } };
  const grant = async () => { try { await api.put(`/gantt/collab-perms/${noPerm.user_id}`, noPerm.gantt); const n = noPerm; setNoPerm(null); await upd(n.p, n.patch); } catch (e) { err(e); } };
  const move = async (i, dir) => { const ids = phases.map((p) => p.id); [ids[i], ids[i + dir]] = [ids[i + dir], ids[i]]; try { await api.post(`/gantt/events/${eventId}/phases/reorder`, { ids }); reload(); } catch (e) { err(e); } };
  const add = async () => { try { await api.post(`/gantt/events/${eventId}/phases`, { name: n }); setN(""); reload(); } catch (e) { err(e); } };
  const std = async (action) => { try { await api.post(`/gantt/events/${eventId}/phases/standard`, { action }); toast.success(action === "save" ? "Configurazione standard salvata" : "Fasi standard aggiunte"); reload(); } catch (e) { err(e); } };
  return (
    <div className="space-y-2" data-testid="gantt-phases">
      {noPerm && <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 space-y-2" data-testid="phase-noperm"><div className="text-sm text-amber-900">{noPerm.message} Configura i permessi e conferma: non vengono concessi in automatico.</div>
        <GanttPerms value={noPerm.gantt} onChange={(gantt) => setNoPerm({ ...noPerm, gantt })} areas={phases.map((x) => x.name)} />
        <div className="flex justify-end gap-2"><Button variant="outline" size="sm" onClick={() => setNoPerm(null)}>Annulla</Button><Button size="sm" onClick={grant} className="bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" data-testid="phase-noperm-confirm">Salva permessi e assegna referente</Button></div></div>}
      {phases.map((p, i) => (
        <div key={p.id} className={`rounded-lg border border-slate-200 p-2 space-y-1.5 ${p.archived ? "opacity-60" : ""}`} data-testid={`gantt-phase-row-${p.id}`}>
          <div className="flex flex-wrap items-center gap-1.5">
            <input type="color" className="h-9 w-9 rounded border border-slate-200" defaultValue={p.colore || "#94a3b8"} onBlur={(e) => e.target.value !== p.colore && upd(p, { colore: e.target.value })} aria-label="Colore" data-testid={`phase-color-${p.id}`} />
            <input className={`${inp} h-9 !w-auto flex-1 min-w-[9rem]`} defaultValue={p.name} onBlur={(e) => e.target.value !== p.name && upd(p, { name: e.target.value })} data-testid={`phase-name-${p.id}`} />
<div className="w-56"><SearchSelect testid={`phase-ref-${p.id}`} none="Nessun referente" value={p.referente_id || ""} onChange={(v) => upd(p, { referente_id: v || null })} options={cfg.members.map((m) => ({ value: m.user_id, label: m.name, sub: m.role_label }))} /></div>
            <button type="button" disabled={i === 0} onClick={() => move(i, -1)} className="p-1.5 disabled:opacity-30" aria-label="Sposta su" data-testid={`phase-up-${p.id}`}><ArrowUp className="w-4 h-4" /></button>
            <button type="button" disabled={i === phases.length - 1} onClick={() => move(i, 1)} className="p-1.5 disabled:opacity-30" aria-label="Sposta giù" data-testid={`phase-down-${p.id}`}><ArrowDown className="w-4 h-4" /></button>
            <button type="button" onClick={() => upd(p, { archived: !p.archived })} className="p-1.5" title={p.archived ? "Ripristina" : "Archivia (le attività restano)"} data-testid={`phase-archive-${p.id}`}>{p.archived ? <ArchiveRestore className="w-4 h-4" /> : <Archive className="w-4 h-4" />}</button>
          </div>
          <div className="flex flex-wrap gap-1.5">
            <input className={`${inp} h-8 flex-1 min-w-[10rem] text-xs`} placeholder="Descrizione" defaultValue={p.descrizione || ""} onBlur={(e) => e.target.value !== (p.descrizione || "") && upd(p, { descrizione: e.target.value })} data-testid={`phase-desc-${p.id}`} />
            <input type="date" className={`${inp} h-8 !w-auto text-xs`} defaultValue={p.data_inizio || ""} onBlur={(e) => upd(p, { data_inizio: e.target.value || null })} title="Inizio" data-testid={`phase-start-${p.id}`} />
            <input type="date" className={`${inp} h-8 !w-auto text-xs`} defaultValue={p.data_fine || ""} onBlur={(e) => upd(p, { data_fine: e.target.value || null })} title="Fine" data-testid={`phase-end-${p.id}`} />
          </div>
        </div>))}
      <div className="flex gap-2"><input className={`${inp} h-9`} placeholder="Nuova fase" value={n} onChange={(e) => setN(e.target.value)} data-testid="phase-new-name" /><Button size="sm" onClick={add} disabled={!n.trim()} data-testid="phase-add"><Plus className="w-4 h-4 mr-1" />Aggiungi</Button></div>
      {cfg.caps.full && <div className="flex flex-wrap gap-2 pt-1"><Button variant="outline" size="sm" onClick={() => std("save")} data-testid="phase-std-save">Salva come standard dell'organizzazione</Button>
        {cfg.has_standard && <Button variant="outline" size="sm" onClick={() => std("apply")} data-testid="phase-std-apply">Aggiungi le fasi standard</Button>}</div>}
    </div>
  );
}

function States({ cfg, reload }) {
  const [st, setSt] = useState(cfg.states.map((s) => ({ ...s })));
  const set = (i, patch) => setSt(st.map((s, j) => (j === i ? { ...s, ...patch } : s)));
  const move = (i, dir) => { const a = [...st]; [a[i], a[i + dir]] = [a[i + dir], a[i]]; setSt(a); };
  const save = async () => { try { await api.put("/gantt/settings", { states: st }); toast.success("Stati aggiornati"); reload(); } catch (e) { err(e); } };
  return (
    <div className="space-y-2" data-testid="gantt-states">
      {st.map((s, i) => (
        <div key={s.key || i} className="rounded-lg border border-slate-200 p-2 space-y-1.5">
          <div className="flex flex-wrap items-center gap-1.5">
            <input type="color" className="h-9 w-9 rounded border border-slate-200" value={s.color} onChange={(e) => set(i, { color: e.target.value })} aria-label="Colore" data-testid={`state-color-${i}`} />
            <input className={`${inp} h-9 !w-auto flex-1 min-w-[8rem]`} value={s.label} onChange={(e) => set(i, { label: e.target.value })} data-testid={`state-label-${i}`} />
            {s.initial && <span className="rounded bg-slate-100 px-2 py-0.5 text-xs">Iniziale</span>}{s.final && <span className="rounded bg-emerald-100 px-2 py-0.5 text-xs">Conclusivo</span>}
            <button type="button" disabled={i === 0} onClick={() => move(i, -1)} className="p-1.5 disabled:opacity-30" aria-label="Sposta su"><ArrowUp className="w-4 h-4" /></button>
            <button type="button" disabled={i === st.length - 1} onClick={() => move(i, 1)} className="p-1.5 disabled:opacity-30" aria-label="Sposta giù"><ArrowDown className="w-4 h-4" /></button>
            {!s.initial && !s.final && <button type="button" onClick={() => setSt(st.filter((_, j) => j !== i))} className="p-1.5 text-red-600" aria-label="Elimina stato" data-testid={`state-del-${i}`}><Trash2 className="w-4 h-4" /></button>}
          </div>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-600"><span>Passaggi consentiti:</span>
            <label className="flex items-center gap-1"><input type="checkbox" checked={!Array.isArray(s.next)} onChange={(e) => set(i, { next: e.target.checked ? null : [] })} data-testid={`state-any-${i}`} />tutti</label>
            {Array.isArray(s.next) && st.filter((x) => x.key && x.key !== s.key).map((x) => <label key={x.key} className="flex items-center gap-1"><input type="checkbox" checked={s.next.includes(x.key)} onChange={() => set(i, { next: s.next.includes(x.key) ? s.next.filter((k) => k !== x.key) : [...s.next, x.key] })} />{x.label}</label>)}</div>
        </div>))}
      <div className="flex justify-between"><Button variant="outline" size="sm" onClick={() => setSt([...st.slice(0, -1), { label: "Nuovo stato", color: "#a855f7", next: null }, st[st.length - 1]])} data-testid="state-add"><Plus className="w-4 h-4 mr-1" />Aggiungi stato</Button>
        <Button size="sm" onClick={save} className="bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" data-testid="state-save">Salva stati</Button></div>
      <p className="text-xs text-slate-400">Valgono per tutti gli eventi dell'organizzazione. I passaggi limitano i Collaboratori; gli Amministratori possono sempre riaprire un'attività. Gli stati nuovi si salvano prima di poterli usare nei passaggi.</p>
    </div>
  );
}

function Reminders({ cfg, reload }) {
  const [r, setR] = useState(cfg.reminders);
  const [all, setAll] = useState(cfg.notify_all);
  const num = (k, l) => <label className="flex items-center justify-between gap-3 text-sm">{l}<input type="number" min="0" max="60" className={`${inp} h-9 !w-20`} value={r[k]} onChange={(e) => setR({ ...r, [k]: e.target.value })} data-testid={`rem-${k}`} /></label>;
  const chk = (k, l) => <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="accent-tiffany" checked={!!r[k]} onChange={(e) => setR({ ...r, [k]: e.target.checked })} data-testid={`rem-${k}`} />{l}</label>;
  const save = async () => { try { await api.put("/gantt/settings", { reminders: r, notify_all: all }); toast.success("Promemoria aggiornati"); reload(); } catch (e) { err(e); } };
  return (
    <div className="space-y-3" data-testid="gantt-reminders">
      <div className="space-y-2">{num("due_days", "Attività in scadenza: giorni di anticipo (0 = spento)")}{chk("overdue", "Attività scadute (una volta alla settimana)")}
        {num("not_started_days", "Non ancora iniziate dopo giorni (0 = spento)")}{num("stale_days", "Senza aggiornamenti da giorni (0 = spento)")}</div>
      <div className="space-y-1.5"><div className={lbl}>Destinatari</div>{chk("to_assignee", "Collaboratore assegnato")}{chk("to_referente", "Referente dell'area")}{chk("to_admins", "Organizzatore e Amministratori")}</div>
      <div className="space-y-1.5"><div className={lbl}>Le mie notifiche</div><label className="flex items-center gap-2 text-sm"><input type="checkbox" className="accent-tiffany" checked={all} onChange={(e) => setAll(e.target.checked)} data-testid="rem-notify-all" />Ricevi le notifiche di tutte le aree (facoltativo)</label></div>
      <div className="flex justify-end"><Button size="sm" onClick={save} className="bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" data-testid="rem-save">Salva</Button></div>
      <p className="text-xs text-slate-400">Controllo una volta al giorno alle 07:30. Ogni promemoria parte una sola volta per attività e scadenza.</p>
    </div>
  );
}

function Templates({ eventId, reload }) {
  const [list, setList] = useState([]);
  const [name, setName] = useState("");
  const load = () => api.get("/gantt/templates").then(({ data }) => setList(data)).catch(() => {});
  useEffect(() => { load(); }, []);
  const save = async () => { try { await api.post(`/gantt/events/${eventId}/templates`, { name }); setName(""); toast.success("Modello salvato"); load(); } catch (e) { err(e); } };
  const apply = async (t) => { if (!window.confirm(`Aggiungere a questo evento le ${t.attivita} attività del modello «${t.name}»? Le date vengono ricalcolate sulla data dell'evento.`)) return; try { await api.post(`/gantt/events/${eventId}/templates/${t.id}/apply`); toast.success("Modello applicato"); reload(); } catch (e) { err(e); } };
  return (
    <div className="space-y-3" data-testid="gantt-templates">
      <div className="flex gap-2"><input className={`${inp} h-9`} placeholder="Nome del modello" value={name} onChange={(e) => setName(e.target.value)} data-testid="tpl-name" /><Button size="sm" onClick={save} disabled={!name.trim()} data-testid="tpl-save">Salva questo Cronoprogramma come modello</Button></div>
      {list.length === 0 && <div className="text-sm text-slate-400">Nessun modello dell'organizzazione.</div>}
      {list.map((t) => <div key={t.id} className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm" data-testid={`tpl-row-${t.id}`}><div className="flex-1"><b>{t.name}</b><div className="text-xs text-slate-500">{t.fasi} fasi · {t.attivita} attività · {itDate(t.created_at)}</div></div><Button variant="outline" size="sm" onClick={() => apply(t)} data-testid={`tpl-apply-${t.id}`}>Usa per questo evento</Button></div>)}
      <p className="text-xs text-slate-400">Il modello contiene fasi, attività, sottoattività, dipendenze, durate, priorità e stati. Non copia comunicazioni, allegati, avanzamento, assegnazioni o permessi. I modelli CRMEvent e la copia da un'edizione precedente restano in «Strumenti».</p>
    </div>
  );
}

export function GanttSettings({ eventId, phases, cfg, reload, onClose }) {
  const tabs = [["fasi", "Fasi"], ...(cfg.caps.full ? [["stati", "Stati"], ["promemoria", "Promemoria"], ["modelli", "Modelli"]] : [])];
  const [tab, setTab] = useState("fasi");
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl max-h-[92vh] overflow-y-auto" data-testid="gantt-settings">
        <DialogHeader><DialogTitle>Configurazione del Cronoprogramma</DialogTitle><DialogDescription>Fasi di questo evento; stati, promemoria e modelli dell'organizzazione.</DialogDescription></DialogHeader>
        <div className="flex gap-1 border-b border-slate-200">{tabs.map(([k, l]) => <button key={k} type="button" onClick={() => setTab(k)} className={`px-3 py-2 text-sm font-semibold ${tab === k ? "border-b-2 border-tiffany text-slate-900" : "text-slate-500"}`} data-testid={`gantt-settings-tab-${k}`}>{l}</button>)}</div>
        {tab === "fasi" && <Phases eventId={eventId} phases={phases} cfg={cfg} reload={reload} />}
        {tab === "stati" && <States cfg={cfg} reload={reload} />}
        {tab === "promemoria" && <Reminders cfg={cfg} reload={reload} />}
        {tab === "modelli" && <Templates eventId={eventId} reload={reload} />}
      </DialogContent>
    </Dialog>
  );
}
