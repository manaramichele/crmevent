import { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { toast } from "sonner";
import { Plus, Trash2, ArrowUp, ArrowDown, Building2, Pencil, AlertTriangle } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { fileUrl } from "@/components/crm";
import { ImageUpload } from "@/components/media/Media";
import { Card, Btn, Field, Toggle, inputCls } from "@/components/race/ui";

const fail = (e) => toast.error(formatApiError(e.response?.data?.detail), { duration: 8000 });
const EMPTY = { nome: "", nome_commerciale: "", logo_url: "", sito_web: "", descrizione: "", email: "", telefono: "", partita_iva: "", note: "" };

// Scheda azienda: anagrafica unica, condivisa con Sponsor & Partner di CRMEvent.
function CompanyDialog({ company, onClose, onSaved }) {
  const [d, setD] = useState({ ...EMPTY, ...(company || {}) }); const [busy, setBusy] = useState(false);
  const set = (k, v) => setD((o) => ({ ...o, [k]: v }));
  const save = async () => { setBusy(true); try { const { data } = company?.id ? await api.put(`/sponsor-hub/companies/${company.id}`, d) : await api.post("/sponsor-hub/companies", d); onSaved(data); } catch (e) { fail(e); setBusy(false); } };
  return createPortal(
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/50 sm:items-center sm:p-4" role="dialog" aria-modal="true" aria-label="Azienda" data-testid="sponsor-company-dialog">
      <div className="max-h-[92vh] w-full max-w-xl overflow-y-auto rounded-t-2xl bg-white p-6 sm:rounded-2xl">
        <h2 className="font-display text-xl font-bold text-slate-900">{company?.id ? "Modifica azienda" : "Nuova azienda"}</h2>
        <p className="mt-1 text-sm text-slate-500">L'azienda viene salvata una sola volta nell'anagrafica dell'organizzazione e può essere associata a più eventi.</p>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <Field label="Ragione sociale"><input className={inputCls} value={d.nome} onChange={(e) => set("nome", e.target.value)} data-testid="sponsor-company-nome" /></Field>
          <Field label="Nome commerciale (mostrato al pubblico)"><input className={inputCls} value={d.nome_commerciale} onChange={(e) => set("nome_commerciale", e.target.value)} data-testid="sponsor-company-commerciale" /></Field>
          <Field label="Logo"><ImageUpload value={d.logo_url} onChange={(u) => set("logo_url", u)} testid="sponsor-company-logo" /></Field>
          <Field label="Sito web"><input className={inputCls} placeholder="https://" value={d.sito_web} onChange={(e) => set("sito_web", e.target.value)} data-testid="sponsor-company-sito" /></Field>
          <Field label="Descrizione" className="sm:col-span-2"><textarea rows={2} className={`${inputCls} h-auto py-2`} value={d.descrizione} onChange={(e) => set("descrizione", e.target.value)} /></Field>
          <Field label="Email (riservata)"><input className={inputCls} value={d.email} onChange={(e) => set("email", e.target.value)} /></Field>
          <Field label="Telefono (riservato)"><input className={inputCls} value={d.telefono} onChange={(e) => set("telefono", e.target.value)} /></Field>
          <Field label="Partita IVA (riservata)"><input className={inputCls} value={d.partita_iva} onChange={(e) => set("partita_iva", e.target.value)} /></Field>
          <Field label="Note interne (riservate)"><input className={inputCls} value={d.note} onChange={(e) => set("note", e.target.value)} /></Field>
        </div>
        <div className="mt-5 flex justify-end gap-2"><Btn variant="ghost" onClick={onClose}>Annulla</Btn><Btn onClick={save} disabled={busy || !d.nome.trim()} data-testid="sponsor-company-save">Salva azienda</Btn></div>
      </div>
    </div>, document.body);
}

function Row({ k, meta, channels, i, n, upd, move, remove, editCompany }) {
  const a = k.azienda; const toggle = (c, on) => upd(k, { canali: on ? [...k.canali, c] : k.canali.filter((x) => x !== c) });
  return (
    <div className="rounded-xl border border-slate-200 p-4" data-testid={`sponsor-row-${a.nome}`}>
      <div className="flex flex-wrap items-center gap-3">
        <div className="grid h-14 w-24 shrink-0 place-items-center rounded-lg border border-slate-100 bg-white p-1">{a.logo_url ? <img src={fileUrl(a.logo_url)} alt={a.nome} className="max-h-full max-w-full object-contain" /> : <Building2 className="h-6 w-6 text-slate-300" />}</div>
        <div className="min-w-0 flex-1"><p className="truncate font-semibold text-slate-900">{a.nome_commerciale || a.nome}</p>
          <button type="button" onClick={() => editCompany(a)} className="inline-flex items-center gap-1 text-xs font-semibold text-slate-500 underline" data-testid={`sponsor-edit-company-${a.nome}`}><Pencil className="h-3 w-3" />Modifica azienda e logo</button></div>
        <select className={`${inputCls} !h-10 !w-48`} value={k.categoria} onChange={(e) => upd(k, { categoria: e.target.value })} aria-label="Categoria" data-testid={`sponsor-cat-${a.nome}`}>{meta.categorie.filter((c) => c.attiva || c.id === k.categoria).map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}</select>
        <Toggle checked={k.pubblicato} onChange={(v) => upd(k, { pubblicato: v })} label="Pubblicato" testid={`sponsor-pub-${a.nome}`} />
        <span className="flex gap-1"><button type="button" disabled={i === 0} onClick={() => move(i, -1)} aria-label="Sposta su" className="rounded p-1.5 text-slate-500 hover:bg-slate-100 disabled:opacity-30"><ArrowUp className="h-4 w-4" /></button><button type="button" disabled={i === n - 1} onClick={() => move(i, 1)} aria-label="Sposta giù" className="rounded p-1.5 text-slate-500 hover:bg-slate-100 disabled:opacity-30"><ArrowDown className="h-4 w-4" /></button>
          <button type="button" onClick={() => remove(k)} aria-label="Rimuovi associazione" className="rounded p-1.5 text-red-600 hover:bg-red-50" data-testid={`sponsor-remove-${a.nome}`}><Trash2 className="h-4 w-4" /></button></span>
      </div>
      {k.verificato === false && <p className="mt-3 flex items-center gap-2 rounded-lg bg-amber-50 p-2.5 text-xs font-semibold text-amber-900" data-testid={`sponsor-verify-${a.nome}`}><AlertTriangle className="h-4 w-4" />Copiato dall'edizione precedente: controlla categoria e visibilità, poi attiva «Pubblicato».</p>}
      <div className="mt-3 grid gap-x-6 gap-y-3 lg:grid-cols-2">
        {channels.map(([title, list]) => <fieldset key={title}><legend className="text-xs font-bold uppercase tracking-wide text-slate-400">{title}</legend><div className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1.5 text-sm text-slate-600">{list.map((c) => <label key={c.id} className="inline-flex items-center gap-1.5"><input type="checkbox" className="accent-[#ff5a3c]" checked={k.canali.includes(c.id)} onChange={(e) => toggle(c.id, e.target.checked)} data-testid={`sponsor-ch-${a.nome}-${c.id}`} />{c.nome}</label>)}</div></fieldset>)}
      </div>
      <div className="mt-3 flex flex-wrap items-end gap-3 text-sm text-slate-600">
        <label className="min-w-[14rem] flex-1">Link (se diverso dal sito dell'azienda)<input className={`${inputCls} !h-9 mt-1`} placeholder="https://" defaultValue={k.url} onBlur={(e) => e.target.value !== k.url && upd(k, { url: e.target.value })} /></label>
        <label className="min-w-[14rem] flex-1">Descrizione<input className={`${inputCls} !h-9 mt-1`} defaultValue={k.descrizione} onBlur={(e) => e.target.value !== k.descrizione && upd(k, { descrizione: e.target.value })} /></label>
        <label>Visibile dal<input type="date" className={`${inputCls} !h-9 !w-40 mt-1`} value={k.dal || ""} onChange={(e) => upd(k, { dal: e.target.value })} /></label>
        <label>al<input type="date" className={`${inputCls} !h-9 !w-40 mt-1`} value={k.al || ""} onChange={(e) => upd(k, { al: e.target.value })} /></label>
      </div>
    </div>);
}

// Sponsor & Partner di un evento (eventId) oppure sponsor istituzionali dell'organizzazione: stessa gestione in Event Web e in Event Race.
export function SponsorPanel({ eventId = null, show = "tutti" }) {
  const [meta, setMeta] = useState(null); const [d, setD] = useState(null); const [all, setAll] = useState([]); const [pick, setPick] = useState(""); const [dlg, setDlg] = useState(null);
  const load = useCallback(() => api.get("/sponsor-hub/links", { params: { event_id: eventId || undefined } }).then(({ data }) => setD(data)).catch(fail), [eventId]);
  const loadAll = () => api.get("/sponsor-hub/companies").then(({ data }) => setAll(data)).catch(() => {});
  useEffect(() => { api.get("/sponsor-hub/meta").then(({ data }) => setMeta(data)).catch(fail); load(); loadAll(); }, [load]);
  if (!meta || !d) return <div className="h-40 animate-pulse rounded-2xl bg-slate-100" data-testid="sponsor-loading" />;
  const channels = eventId ? [...(show !== "race" ? [["Sito web (Event Web)", meta.canali_web.filter((c) => c.id !== "home_org")]] : []), ...(show !== "web" ? [["Iscrizioni ed email (Event Race)", meta.canali_race]] : [])] : [["Sito dell'organizzazione", meta.canali_web.filter((c) => ["home_org", "footer", "banner"].includes(c.id))]];
  const add = async (company_id, extra = {}) => { try { await api.post("/sponsor-hub/links", { company_id, event_id: eventId, ...extra }); setPick(""); load(); toast.success("Sponsor aggiunto: scegli categoria e visibilità, poi pubblicalo"); } catch (e) { fail(e); } };
  const upd = async (k, patch) => { setD((o) => ({ ...o, links: o.links.map((x) => (x.id === k.id ? { ...x, ...patch } : x)) })); try { const { data } = await api.put(`/sponsor-hub/links/${k.id}`, patch); setD((o) => ({ ...o, links: o.links.map((x) => (x.id === k.id ? data : x)) })); } catch (e) { fail(e); load(); } };
  const move = async (i, dir) => { const a = [...d.links]; [a[i], a[i + dir]] = [a[i + dir], a[i]]; setD((o) => ({ ...o, links: a })); await Promise.all(a.map((k, j) => (k.ordine !== j ? api.put(`/sponsor-hub/links/${k.id}`, { ordine: j }) : null))).catch(fail); load(); };
  const remove = async (k) => { if (!window.confirm(`Rimuovere «${k.azienda.nome}» da ${eventId ? "questo evento" : "gli sponsor istituzionali"}?\n\nL'azienda resta nell'anagrafica e negli altri eventi.`)) return; try { await api.delete(`/sponsor-hub/links/${k.id}`); load(); } catch (e) { fail(e); } };
  const have = new Set(d.links.map((k) => k.company_id)); const free = all.filter((c) => !have.has(c.id));
  const cat = (name) => meta.categorie.find((c) => c.nome.toLowerCase() === (name || "").toLowerCase())?.id;
  return (
    <Card title={eventId ? "Sponsor & Partner dell'evento" : "Sponsor istituzionali"} subtitle={eventId ? "Ogni sponsor compare solo dove lo autorizzi. Le stesse associazioni valgono in Event Web e in Event Race." : "Sostengono l'organizzazione e compaiono sul sito dell'organizzatore. Non vengono aggiunti in automatico agli eventi."} testid="sponsor-panel">
      <div className="flex flex-wrap items-center gap-2">
        <select className={`${inputCls} !w-72`} value={pick} onChange={(e) => setPick(e.target.value)} aria-label="Azienda dall'anagrafica" data-testid="sponsor-pick"><option value="">Scegli un'azienda dall'anagrafica…</option>{free.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}</select>
        <Btn variant="ghost" disabled={!pick} onClick={() => add(pick)} data-testid="sponsor-add-existing"><Plus className="h-4 w-4" />Aggiungi</Btn>
        <Btn onClick={() => setDlg({})} data-testid="sponsor-new-company"><Plus className="h-4 w-4" />Nuova azienda</Btn>
      </div>
      {d.istituzionali.length > 0 && <div className="mt-4 rounded-xl bg-slate-50 p-3" data-testid="sponsor-institutional"><p className="text-sm font-semibold text-slate-700">Aggiungi sponsor istituzionali</p><div className="mt-2 flex flex-wrap gap-2">{d.istituzionali.map((s) => <button key={s.azienda.id} type="button" onClick={() => add(s.azienda.id, { categoria: s.categoria })} className="rounded-full border border-slate-300 bg-white px-3 py-1 text-sm font-semibold hover:bg-slate-100" data-testid={`sponsor-inst-${s.azienda.nome}`}>+ {s.azienda.nome}</button>)}</div></div>}
      {d.suggeriti.length > 0 && <div className="mt-4 rounded-xl bg-slate-50 p-3" data-testid="sponsor-crm"><p className="text-sm font-semibold text-slate-700">Accordi confermati in CRMEvent per questo evento</p><p className="text-xs text-slate-500">Le trattative non concluse non compaiono e nulla viene pubblicato in automatico.</p><div className="mt-2 flex flex-wrap gap-2">{d.suggeriti.map((s) => <button key={s.azienda.id} type="button" onClick={() => add(s.azienda.id, cat(s.livello) ? { categoria: cat(s.livello) } : {})} className="rounded-full border border-slate-300 bg-white px-3 py-1 text-sm font-semibold hover:bg-slate-100" data-testid={`sponsor-crm-${s.azienda.nome}`}>+ {s.azienda.nome}{s.livello ? ` · ${s.livello}` : ""}</button>)}</div></div>}
      <div className="mt-4 space-y-3" data-testid="sponsor-list">{d.links.length === 0 ? <p className="text-sm text-slate-500" data-testid="sponsor-empty">Nessuno sponsor associato.</p> : d.links.map((k, i) => <Row key={k.id} k={k} meta={meta} channels={channels} i={i} n={d.links.length} upd={upd} move={move} remove={remove} editCompany={setDlg} />)}</div>
      {dlg && <CompanyDialog company={dlg.id ? dlg : null} onClose={() => setDlg(null)} onSaved={async (c) => { const isNew = !dlg.id; setDlg(null); await loadAll(); if (isNew && !have.has(c.id)) await add(c.id); else load(); }} />}
    </Card>);
}

// Categorie di sponsorizzazione dell'organizzazione: nome, ordine (gerarchia), dimensione dei loghi, attiva/non attiva.
export function SponsorCategories() {
  const [cats, setCats] = useState(null); const [dirty, setDirty] = useState(false);
  useEffect(() => { api.get("/sponsor-hub/meta").then(({ data }) => setCats(data.categorie)).catch(fail); }, []);
  if (!cats) return null;
  const upd = (i, p) => { setCats((a) => a.map((c, j) => (j === i ? { ...c, ...p } : c))); setDirty(true); };
  const move = (i, dir) => { const a = [...cats]; [a[i], a[i + dir]] = [a[i + dir], a[i]]; setCats(a); setDirty(true); };
  const save = async () => { try { const { data } = await api.put("/sponsor-hub/categories", { categorie: cats }); setCats(data.categorie); setDirty(false); toast.success("Categorie salvate"); } catch (e) { fail(e); } };
  return (
    <Card title="Categorie di sponsorizzazione" subtitle="L'ordine stabilisce la gerarchia: la prima categoria ha la posizione più importante. Le categorie valgono per tutti gli eventi dell'organizzazione." testid="sponsor-categories">
      <div className="space-y-2">{cats.map((c, i) => (
        <div key={c.id} className="flex flex-wrap items-center gap-2" data-testid={`sponsor-category-${c.id}`}>
          <span className="flex gap-0.5"><button type="button" disabled={i === 0} onClick={() => move(i, -1)} aria-label="Sposta su" className="rounded p-1 text-slate-500 hover:bg-slate-100 disabled:opacity-30"><ArrowUp className="h-4 w-4" /></button><button type="button" disabled={i === cats.length - 1} onClick={() => move(i, 1)} aria-label="Sposta giù" className="rounded p-1 text-slate-500 hover:bg-slate-100 disabled:opacity-30"><ArrowDown className="h-4 w-4" /></button></span>
          <input className={`${inputCls} !h-9 !w-56`} value={c.nome} onChange={(e) => upd(i, { nome: e.target.value })} aria-label="Nome categoria" />
          <select className={`${inputCls} !h-9 !w-40`} value={c.dimensione} onChange={(e) => upd(i, { dimensione: Number(e.target.value) })} aria-label="Dimensione loghi"><option value={3}>Loghi grandi</option><option value={2}>Loghi medi</option><option value={1}>Loghi piccoli</option></select>
          <Toggle checked={c.attiva} onChange={(v) => upd(i, { attiva: v })} label="Attiva" />
          <button type="button" onClick={() => { setCats((a) => a.filter((_, j) => j !== i)); setDirty(true); }} aria-label="Elimina categoria" className="rounded p-1.5 text-red-600 hover:bg-red-50"><Trash2 className="h-4 w-4" /></button>
        </div>))}</div>
      <div className="mt-4 flex flex-wrap gap-2"><Btn variant="ghost" onClick={() => { setCats((a) => [...a, { id: "", nome: "Nuova categoria", dimensione: 1, attiva: true }]); setDirty(true); }} data-testid="sponsor-category-add"><Plus className="h-4 w-4" />Aggiungi categoria</Btn><Btn onClick={save} disabled={!dirty} data-testid="sponsor-categories-save">Salva categorie</Btn></div>
    </Card>);
}
