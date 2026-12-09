import { useEffect, useMemo, useState } from "react";
import api, { formatApiError } from "@/lib/api";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { SearchSelect } from "@/components/gantt/SearchSelect";
import { AlertTriangle, Mail, Plus, Trash2, Eye } from "lucide-react";

const inp = "h-10 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm";
const lab = "mb-1 block text-xs font-semibold text-slate-600";
const num = (v) => Math.max(0, parseInt(v, 10) || 0);
const dayFmt = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString("it-IT", { weekday: "short", day: "2-digit", month: "2-digit" });

// Totali persone: registrati con nominativo distinti dai volontari gestiti a quantità.
export function GroupTotals({ t, className = "" }) {
  if (!t) return null;
  const box = (k, l, v, strong) => (
    <div key={k} className={`rounded-lg px-3 py-2 ${strong ? "bg-tiffany/15" : "bg-slate-50"}`} data-testid={`gt-${k}`}>
      <div className="text-lg font-bold text-slate-900">{v}</div><div className="text-[11px] leading-tight text-slate-500">{l}</div></div>);
  return (
    <div className={`grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6 ${className}`} data-testid="group-totals">
      {box("staff", "Staff", t.staff)}{box("vol-ind", "Volontari individuali", t.volontari_individuali)}{box("vol-gruppi", "Volontari dei gruppi", t.volontari_gruppi)}
      {box("vol-tot", "Totale volontari", t.totale_volontari, true)}{box("persone", "Totale persone", t.totale_persone, true)}{box("attesa", "Disponibili non confermati", t.in_attesa)}
    </div>
  );
}

export default function GroupCollective({ eventoId, nome, data, persons, canEdit, onClose, onSaved }) {
  const cur = data.groups.find((g) => g.nome === nome);
  const [f, setF] = useState(() => ({ capogruppo_id: cur?.capogruppo_id || "", capogruppo_incluso: cur?.capogruppo_incluso ?? true, disponibili: cur?.disponibili || 0, confermati: cur?.confermati || 0,
    disponibilita: Object.fromEntries((cur?.disponibilita || []).map((s) => [`${s.date}|${s.fascia}`, s.n])), assegnazioni: (cur?.assegnazioni || []).map((a) => ({ ...a })), note: cur?.note || "", istruzioni: cur?.istruzioni || "" }));
  const [busy, setBusy] = useState(false);
  const [mail, setMail] = useState(null);
  const [msg, setMsg] = useState("");
  const [saved, setSaved] = useState(cur || null);
  useEffect(() => { setSaved(cur || null); }, [cur]);
  const set = (k, v) => setF((p) => ({ ...p, [k]: v }));
  const capo = persons.find((p) => p.id === f.capogruppo_id);
  const slots = useMemo(() => data.days.flatMap((d) => d.fasce.map((x) => ({ key: `${d.date}|${x.id}`, date: d.date, fascia: x.id, label: `${dayFmt(d.date)} · ${x.label}${x.start && x.end ? ` ${x.start}–${x.end}` : ""}` }))), [data.days]);
  const toggle = (k) => setF((p) => { const d = { ...p.disponibilita }; if (k in d) delete d[k]; else d[k] = p.disponibili; return { ...p, disponibilita: d }; });
  const setAsg = (i, k, v) => setF((p) => ({ ...p, assegnazioni: p.assegnazioni.map((a, j) => (j === i ? { ...a, [k]: v } : a)) }));
  const warnings = useMemo(() => {
    const gen = f.assegnazioni.filter((a) => !a.date).reduce((s, a) => s + num(a.n), 0);
    const spec = {};
    f.assegnazioni.filter((a) => a.date).forEach((a) => { const k = `${a.date}|${a.fascia}`; spec[k] = (spec[k] || 0) + num(a.n); });
    const keys = [...new Set([...Object.keys(f.disponibilita), ...Object.keys(spec)])].sort();
    const hasAv = Object.keys(f.disponibilita).length > 0;
    const out = keys.map((k) => ({ k, used: (spec[k] || 0) + gen, cap: hasAv ? num(f.disponibilita[k]) : num(f.disponibili) })).filter((x) => x.used > x.cap)
      .map((x) => `${slots.find((s) => s.key === x.k)?.label || x.k}: assegnati ${x.used}, disponibili ${x.cap}`);
    if (!keys.length && gen > num(f.disponibili)) out.push(`Assegnati ${gen}, disponibili ${num(f.disponibili)}`);
    return out;
  }, [f, slots]);
  const body = () => ({ evento_id: eventoId, nome, capogruppo_id: f.capogruppo_id || null, capogruppo_incluso: f.capogruppo_incluso, disponibili: num(f.disponibili), confermati: num(f.confermati), note: f.note, istruzioni: f.istruzioni,
    disponibilita: Object.entries(f.disponibilita).map(([k, n]) => ({ date: k.split("|")[0], fascia: k.split("|")[1], n: num(n) })),
    assegnazioni: f.assegnazioni.map((a) => ({ id: a.id, team_id: a.team_id || null, ruolo: a.ruolo || null, date: a.date || null, fascia: a.fascia || null, n: Math.max(1, num(a.n)), note: a.note || null })) });
  const save = async () => {
    setBusy(true);
    try { const { data: g } = await api.put("/staff/vol-groups", body()); setSaved(g); toast.success("Gruppo salvato"); window.dispatchEvent(new Event("crm-groups")); onSaved(); return g; }
    catch (e) { toast.error(formatApiError(e.response?.data?.detail) || "Salvataggio non riuscito"); return null; }
    finally { setBusy(false); }
  };
  const preview = async () => {
    const g = canEdit ? await save() : saved;
    if (!g) return;
    try { const { data: m } = await api.get(`/staff/vol-groups/${g.id}/email-preview`); setMail({ ...m, id: g.id }); } catch (e) { toast.error(formatApiError(e.response?.data?.detail)); }
  };
  const send = async () => {
    setBusy(true);
    try { const { data: r } = await api.post(`/staff/vol-groups/${mail.id}/send`, { messaggio: msg || null }); r.email_sent ? toast.success(`Comunicazione inviata a ${r.to}`) : toast.error("Email non inviata: verifica l'indirizzo"); setMail(null); onSaved(); }
    catch (e) { toast.error(formatApiError(e.response?.data?.detail) || "Invio non riuscito"); }
    finally { setBusy(false); }
  };
  const senza = saved ? saved.senza_nominativo : null;
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[92dvh] max-w-3xl overflow-y-auto" data-testid="group-dialog">
        <DialogHeader><DialogTitle>{nome}</DialogTitle>
          <DialogDescription>{data.evento.nome} · gestione collettiva: indica le quantità, senza inserire i nominativi dei volontari.</DialogDescription></DialogHeader>
        {mail ? (
          <div className="space-y-3" data-testid="group-mail">
            <div className="text-sm text-slate-600">Destinatario: <b>{mail.to || "capogruppo senza email"}</b> · Oggetto: <b>{mail.subject}</b></div>
            <iframe title="Anteprima" srcDoc={mail.html} className="h-80 w-full rounded-lg border border-slate-200" data-testid="group-mail-preview" />
            <div><label className={lab}>Messaggio aggiuntivo (facoltativo)</label><textarea className={`${inp} h-20 py-2`} value={msg} onChange={(e) => setMsg(e.target.value)} data-testid="group-mail-msg" /></div>
            <div className="flex justify-end gap-2"><Button variant="outline" onClick={() => setMail(null)} data-testid="group-mail-back">Indietro</Button>
              <Button disabled={busy || !mail.to || !canEdit} onClick={send} className="bg-tiffany font-semibold text-slate-900 hover:bg-tiffany-hover" data-testid="group-mail-send"><Mail className="mr-1.5 h-4 w-4" />Invia al capogruppo</Button></div>
          </div>
        ) : (
          <fieldset disabled={!canEdit} className="space-y-5">
            <section className="grid gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2"><label className={lab}>Capogruppo / referente</label>
                <SearchSelect testid="group-capo" value={f.capogruppo_id} onChange={(v) => set("capogruppo_id", v)} none="Nessuno" disabled={!canEdit}
                  options={persons.map((p) => ({ value: p.id, label: `${p.cognome || ""} ${p.nome || ""}`.trim(), sub: p.gruppo_appartenenza || "" }))} /></div>
              <div><label className={lab}>Cellulare del referente</label><div className={`${inp} flex items-center bg-slate-50 text-slate-600`} data-testid="group-capo-cell">{capo?.cellulare || capo?.telefono || "—"}</div></div>
              <div><label className={lab}>Email del referente</label><div className={`${inp} flex items-center truncate bg-slate-50 text-slate-600`} data-testid="group-capo-email">{capo?.email || "—"}</div></div>
              <div><label className={lab}>Volontari disponibili</label><input type="number" min={0} className={inp} value={f.disponibili} onChange={(e) => set("disponibili", e.target.value)} data-testid="group-disponibili" /></div>
              <div><label className={lab}>Volontari confermati</label><input type="number" min={0} className={inp} value={f.confermati} onChange={(e) => set("confermati", e.target.value)} data-testid="group-confermati" /></div>
              <label className="flex items-start gap-2 text-sm text-slate-700 sm:col-span-2"><input type="checkbox" className="mt-0.5 h-4 w-4" checked={f.capogruppo_incluso} onChange={(e) => set("capogruppo_incluso", e.target.checked)} data-testid="group-capo-incluso" />
                <span>Il capogruppo è compreso nel numero dei volontari dichiarati<span className="block text-xs text-slate-500">Se disattivato, il capogruppo è una persona in più rispetto ai confermati.</span></span></label>
              {saved && <p className="rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600 sm:col-span-2" data-testid="group-count-note">Totale del gruppo: <b>{saved.totale}</b> · con nominativo già registrato: <b>{saved.nominativi}</b> · senza nominativo: <b>{senza}</b>. I nominativi inseriti in seguito scalano da questo numero, senza doppi conteggi.
                {saved.nominativi_eccedenza > 0 && <span className="mt-1 block font-semibold text-amber-700" data-testid="group-named-excess">I nominativi registrati superano di {saved.nominativi_eccedenza} i volontari confermati: tutte le persone restano conteggiate.</span>}
                {(saved.team_eccedenze || []).map((x) => <span key={x.team_id} className="mt-1 block font-semibold text-amber-700" data-testid={`group-team-excess-${x.team_id}`}>{data.teams.find((t) => t.id === x.team_id)?.nome || "Team"}: {x.nominativi} nominativi su {x.assegnati} assegnati a quantità (+{x.eccedenza}).</span>)}</p>}
            </section>

            <section><div className="mb-2 flex flex-wrap items-center justify-between gap-2"><h3 className="text-sm font-bold text-slate-900">Disponibilità per giorno e fascia oraria</h3>
              {canEdit && <button type="button" className="text-xs font-semibold text-tiffany-active" onClick={() => set("disponibilita", Object.fromEntries(slots.map((s) => [s.key, num(f.disponibili)])))} data-testid="group-fill-all">Compila tutte con {num(f.disponibili)}</button>}</div>
              {slots.length === 0 ? <p className="text-sm text-slate-500">L'evento non ha giorni o fasce configurati.</p> : (
                <div className="grid gap-1.5 sm:grid-cols-2">{slots.map((s) => (
                  <label key={s.key} className="flex items-center gap-2 rounded-lg border border-slate-200 px-2.5 py-1.5 text-sm" data-testid={`group-slot-${s.key}`}>
                    <input type="checkbox" className="h-4 w-4" checked={s.key in f.disponibilita} onChange={() => toggle(s.key)} data-testid={`group-slot-on-${s.key}`} />
                    <span className="min-w-0 flex-1 truncate">{s.label}</span>
                    {s.key in f.disponibilita && <input type="number" min={0} className="h-8 w-20 rounded-md border border-slate-200 px-2 text-sm" value={f.disponibilita[s.key]} onChange={(e) => set("disponibilita", { ...f.disponibilita, [s.key]: e.target.value })} data-testid={`group-slot-n-${s.key}`} />}
                  </label>))}</div>)}
            </section>

            <section><div className="mb-2 flex items-center justify-between"><h3 className="text-sm font-bold text-slate-900">Assegnazioni a quantità</h3>
              {canEdit && <Button type="button" variant="outline" size="sm" onClick={() => set("assegnazioni", [...f.assegnazioni, { team_id: "", ruolo: "", date: "", fascia: "", n: 1, note: "" }])} data-testid="group-asg-add"><Plus className="mr-1 h-4 w-4" />Aggiungi</Button>}</div>
              {f.assegnazioni.length === 0 && <p className="text-sm text-slate-500">Nessuna assegnazione: indica quante persone destinare a Team, qualifiche o postazioni.</p>}
              <div className="space-y-2">{f.assegnazioni.map((a, i) => (
                <div key={a.id || i} className="grid grid-cols-2 gap-2 rounded-lg border border-slate-200 p-2 sm:grid-cols-[1fr_1fr_1.2fr_5rem_2.25rem]" data-testid={`group-asg-${i}`}>
                  <select className={inp} value={a.team_id || ""} onChange={(e) => setAsg(i, "team_id", e.target.value)} data-testid={`group-asg-team-${i}`}><option value="">Team…</option>{data.teams.map((t) => <option key={t.id} value={t.id}>{t.nome}</option>)}</select>
                  <input className={inp} placeholder="Qualifica / postazione" value={a.ruolo || ""} onChange={(e) => setAsg(i, "ruolo", e.target.value)} data-testid={`group-asg-ruolo-${i}`} />
                  <select className={inp} value={a.date ? `${a.date}|${a.fascia}` : ""} onChange={(e) => { const [d, x] = e.target.value.split("|"); setF((p) => ({ ...p, assegnazioni: p.assegnazioni.map((y, j) => (j === i ? { ...y, date: d || "", fascia: x || "" } : y)) })); }} data-testid={`group-asg-slot-${i}`}>
                    <option value="">Tutto l'evento</option>{slots.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}</select>
                  <input type="number" min={1} className={inp} value={a.n} onChange={(e) => setAsg(i, "n", e.target.value)} aria-label="Numero di persone" data-testid={`group-asg-n-${i}`} />
                  <button type="button" className="flex h-10 items-center justify-center rounded-lg text-slate-400 hover:bg-red-50 hover:text-red-600" onClick={() => set("assegnazioni", f.assegnazioni.filter((_, j) => j !== i))} aria-label="Rimuovi" data-testid={`group-asg-del-${i}`}><Trash2 className="h-4 w-4" /></button>
                  <input className={`${inp} col-span-2 sm:col-span-5`} placeholder="Note per questa assegnazione (facoltative)" value={a.note || ""} onChange={(e) => setAsg(i, "note", e.target.value)} data-testid={`group-asg-note-${i}`} />
                </div>))}</div>
              {warnings.length > 0 && <div className="mt-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900" data-testid="group-warnings">
                <div className="flex items-center gap-1.5 font-semibold"><AlertTriangle className="h-4 w-4" />Assegnazioni superiori ai volontari disponibili</div>
                <ul className="mt-1 list-disc pl-5 text-xs">{warnings.map((w) => <li key={w}>{w}</li>)}</ul></div>}
            </section>

            <section className="grid gap-3 sm:grid-cols-2">
              <div><label className={lab}>Note interne</label><textarea className={`${inp} h-24 py-2`} value={f.note} onChange={(e) => set("note", e.target.value)} data-testid="group-note" /></div>
              <div><label className={lab}>Istruzioni per il capogruppo (visibili nell'area personale e nella mail)</label><textarea className={`${inp} h-24 py-2`} value={f.istruzioni} onChange={(e) => set("istruzioni", e.target.value)} data-testid="group-istruzioni" /></div>
            </section>
            {saved?.last_comm_at && <p className="text-xs text-slate-500" data-testid="group-last-comm">Ultima comunicazione al capogruppo: {new Date(saved.last_comm_at).toLocaleString("it-IT")}{saved.last_comm_by ? ` · ${saved.last_comm_by}` : ""}</p>}
          </fieldset>)}
        {!mail && <div className="flex flex-wrap justify-end gap-2 border-t border-slate-100 pt-3">
          <Button variant="outline" onClick={onClose} data-testid="group-close">Chiudi</Button>
          <Button variant="outline" disabled={busy || !f.capogruppo_id} onClick={preview} data-testid="group-comm"><Eye className="mr-1.5 h-4 w-4" />Comunicazione al capogruppo</Button>
          {canEdit && <Button disabled={busy} onClick={save} className="bg-tiffany font-semibold text-slate-900 hover:bg-tiffany-hover" data-testid="group-save">Salva</Button>}
        </div>}
      </DialogContent>
    </Dialog>
  );
}
