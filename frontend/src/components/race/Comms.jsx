import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { useNavigate } from "react-router-dom";
import { Send, Eye, FlaskConical, Clock, Download, RefreshCcw, ChevronDown, Search, ShieldCheck, Ban, ArrowLeft } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { rp } from "@/lib/race";
import { Card, Btn, Field, Toggle, inputCls } from "@/components/race/ui";

const err = (e) => toast.error(formatApiError(e.response?.data?.detail));
const dt = (s) => (s ? new Date(s).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "");
const STATO = { bozza: ["Bozza", "bg-slate-100 text-slate-700"], programmato: ["Programmato", "bg-sky-100 text-sky-800"], in_invio: ["In invio", "bg-amber-100 text-amber-800"], inviato: ["Inviato", "bg-emerald-100 text-emerald-800"], annullato: ["Annullato", "bg-slate-100 text-slate-500"], bloccato: ["Bloccato", "bg-red-100 text-red-700"] };
const ESITO = { inviato: "Inviata", simulato: "Simulata", errore: "Non inviata", non_spedito_test: "Indirizzo di prova", in_corso: "In corso" };
const EMPTY = { tipo: "servizio", oggetto: "", testo: "", pulsante: "iscrizione", filtri: { stato: "confermata", percorso_id: "", solo_evento: false } };
const Badge = ({ s }) => <span className={`rounded-full px-2 py-0.5 text-xs font-bold ${(STATO[s] || STATO.bozza)[1]}`}>{(STATO[s] || [s])[0]}</span>;
const SimNote = ({ mode }) => mode === "simulazione" && <p className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900" data-testid="comms-sim-note"><b>Modalità di prova:</b> le email vengono preparate e registrate ma non spedite. L'invio reale si attiva quando la piattaforma collega Brevo.</p>;

function Composer({ race, variabili, onDone }) {
  const [m, setM] = useState(EMPTY); const [pv, setPv] = useState(null); const [id, setId] = useState(null); const [ok, setOk] = useState(false); const [when, setWhen] = useState(""); const [busy, setBusy] = useState(false);
  const set = (k, v) => { setM((p) => ({ ...p, [k]: v })); setPv(null); };
  const setF = (k, v) => { setM((p) => ({ ...p, filtri: { ...p.filtri, [k]: v } })); setPv(null); };
  const body = { ...m, pulsante: m.tipo === "promozionale" && m.pulsante === "iscrizione" ? "nessuno" : m.pulsante, filtri: { ...m.filtri, percorso_id: m.filtri.percorso_id || null } };
  const save = async () => { const { data } = id ? await api.put(`/race/comms/${id}`, body) : await api.post(`/race/events/${race.id}/comms`, body); setId(data.id); return data.id; };
  const run = async (fn) => { setBusy(true); try { await fn(); } catch (e) { err(e); } finally { setBusy(false); } };
  const preview = () => run(async () => { const { data } = await api.post(`/race/events/${race.id}/comms/preview`, body); setPv(data); await save(); });
  const test = () => run(async () => { const mid = await save(); const { data } = await api.post(`/race/comms/${mid}/test`); toast.success(data.esito === "simulato" ? `Prova simulata per ${data.a}` : `Prova inviata a ${data.a}`); });
  const send = () => run(async () => { const mid = await save(); await api.post(`/race/comms/${mid}/send`, { dichiarazione_servizio: ok, quando: when ? new Date(when).toISOString() : null }); toast.success(when ? "Invio programmato" : "Invio avviato"); setM(EMPTY); setPv(null); setId(null); setOk(false); setWhen(""); onDone(); });
  return (
    <Card title="Nuova comunicazione" subtitle="Scrivi, guarda l'anteprima, prova sulla tua casella e invia." testid="comms-composer">
      <div className="grid gap-2 sm:grid-cols-2" role="radiogroup" aria-label="Tipo di comunicazione">
        {[["servizio", "Informazione di servizio", "Agli iscritti all'evento: orari, ritiro pettorali, variazioni."], ["promozionale", "Promozione", "Solo a chi ha dato il consenso. Include sempre il link per disiscriversi."]].map(([k, l, d]) => (
          <button key={k} type="button" role="radio" aria-checked={m.tipo === k} onClick={() => set("tipo", k)} data-testid={`comms-tipo-${k}`} className={`rounded-xl border p-4 text-left transition-colors ${m.tipo === k ? "border-[#ff5a3c] bg-[#ff5a3c]/5" : "border-slate-200 hover:border-slate-300"}`}><div className="font-semibold text-slate-900">{l}</div><div className="mt-0.5 text-sm text-slate-500">{d}</div></button>))}
      </div>
      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        {m.tipo === "servizio" ? <>
          <Field label="A chi"><select className={inputCls} value={m.filtri.stato} onChange={(e) => setF("stato", e.target.value)} data-testid="comms-f-stato"><option value="confermata">Iscritti confermati</option><option value="in_attesa">In attesa di pagamento</option></select></Field>
          <Field label="Percorso"><select className={inputCls} value={m.filtri.percorso_id || ""} onChange={(e) => setF("percorso_id", e.target.value)} data-testid="comms-f-percorso"><option value="">Tutti i percorsi</option>{(race.percorsi || []).map((p) => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></Field></>
          : <Field label="A chi" className="sm:col-span-2"><select className={inputCls} value={m.filtri.solo_evento ? "1" : ""} onChange={(e) => setF("solo_evento", !!e.target.value)} data-testid="comms-f-solo"><option value="">Tutti i contatti con consenso</option><option value="1">Solo chi ha partecipato a questo evento</option></select></Field>}
        <Field label="Oggetto" className="sm:col-span-2"><input className={inputCls} value={m.oggetto} maxLength={150} onChange={(e) => set("oggetto", e.target.value)} placeholder="Es. Ritiro pettorali: orari e luogo" data-testid="comms-oggetto" /></Field>
        <Field label="Testo" hint="Scrivi come in una normale email. Le parole tra parentesi graffe vengono sostituite per ogni persona." className="sm:col-span-2">
          <textarea className={`${inputCls} h-44 py-2`} value={m.testo} maxLength={8000} onChange={(e) => set("testo", e.target.value)} placeholder={"Ciao {nome},\n…"} data-testid="comms-testo" />
          <div className="mt-2 flex flex-wrap gap-1.5">{variabili.map((v) => <button key={v.chiave} type="button" title={v.descrizione} onClick={() => set("testo", `${m.testo}${v.chiave}`)} className="rounded-full border border-slate-200 px-2 py-0.5 text-xs font-semibold text-slate-600 hover:bg-slate-50" data-testid={`comms-var-${v.chiave.slice(1, -1)}`}>{v.chiave}</button>)}</div></Field>
        <Field label="Pulsante"><select className={inputCls} value={body.pulsante} onChange={(e) => set("pulsante", e.target.value)} data-testid="comms-pulsante"><option value="nessuno">Nessuno</option>{m.tipo === "servizio" && <option value="iscrizione">Vedi la tua iscrizione</option>}<option value="sito">Vai al sito dell'evento</option></select></Field>
        <Field label="Quando" hint="Lascia vuoto per inviare subito."><input type="datetime-local" className={inputCls} value={when} onChange={(e) => setWhen(e.target.value)} data-testid="comms-quando" /></Field>
      </div>
      {pv && <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4" data-testid="comms-preview"><p className="text-sm font-semibold text-slate-900" data-testid="comms-preview-count">{pv.destinatari} destinatari{Object.entries(pv.esclusi).filter(([, n]) => n > 0).map(([k, n]) => ` · ${n} ${{ senza_email: "senza email", email_non_raggiungibile: "con email non raggiungibile", senza_consenso: "senza consenso" }[k]}`).join("")}</p>
        <iframe title="Anteprima" sandbox="" srcDoc={pv.html} className="mt-3 h-96 w-full rounded-lg border border-slate-200 bg-white" data-testid="comms-preview-frame" /></div>}
      {m.tipo === "servizio" && <label className="mt-4 flex cursor-pointer items-start gap-3 text-sm text-slate-700"><input type="checkbox" checked={ok} onChange={(e) => setOk(e.target.checked)} className="mt-0.5 h-5 w-5 shrink-0 accent-[#ff5a3c]" data-testid="comms-dichiarazione" />Confermo che è un'informazione di servizio legata all'evento e non contiene promozioni.</label>}
      <div className="mt-4 flex flex-wrap gap-2">
        <Btn variant="ghost" disabled={busy || m.oggetto.length < 3 || m.testo.length < 3} onClick={preview} data-testid="comms-preview-btn"><Eye className="h-4 w-4" />Anteprima</Btn>
        <Btn variant="ghost" disabled={busy || m.oggetto.length < 3 || m.testo.length < 3} onClick={test} data-testid="comms-test-btn"><FlaskConical className="h-4 w-4" />Invia una prova a me</Btn>
        <Btn disabled={busy || !pv || pv.destinatari === 0 || (m.tipo === "servizio" && !ok)} onClick={send} data-testid="comms-send-btn">{when ? <Clock className="h-4 w-4" /> : <Send className="h-4 w-4" />}{when ? "Programma invio" : `Invia${pv ? ` a ${pv.destinatari}` : ""}`}</Btn>
        {!pv && <span className="self-center text-xs text-slate-500">Guarda l'anteprima prima di inviare.</span>}
      </div>
    </Card>);
}

function Sent({ list, reload }) {
  const [open, setOpen] = useState(null); const [det, setDet] = useState(null);
  const toggle = async (m) => { if (open === m.id) return setOpen(null); setOpen(m.id); setDet(null); try { setDet((await api.get(`/race/comms/${m.id}`)).data); } catch (e) { err(e); } };
  const cancel = async (m) => { try { await api.post(`/race/comms/${m.id}/cancel`); toast.success("Comunicazione annullata"); reload(); } catch (e) { err(e); } };
  const n = (v) => v ?? 0;
  return (
    <Card title="Comunicazioni" subtitle="Bozze, invii programmati e risultati." testid="comms-list">
      {list.length === 0 ? <p className="text-sm text-slate-500" data-testid="comms-empty">Non hai ancora inviato comunicazioni per questo evento.</p> : <ul className="divide-y divide-slate-100">{list.map((m) => { const s = m.stats || {}; return (
        <li key={m.id} className="py-3" data-testid={`comms-row-${m.id}`}>
          <button type="button" onClick={() => toggle(m)} className="flex w-full items-center justify-between gap-3 text-left" aria-expanded={open === m.id} data-testid={`comms-row-${m.id}-toggle`}>
            <span className="min-w-0"><span className="block truncate font-semibold text-slate-900">{m.oggetto}</span><span className="text-xs text-slate-500">{m.tipo === "servizio" ? "Servizio" : "Promozione"}{m.automazione ? " · automatica" : ""} · {m.stato === "programmato" ? `prevista ${dt(m.programmato_per)}` : dt(m.inviato_at || m.created_at)}</span></span>
            <span className="flex shrink-0 items-center gap-2"><Badge s={m.stato} /><ChevronDown className={`h-4 w-4 text-slate-400 transition-transform ${open === m.id ? "rotate-180" : ""}`} /></span></button>
          {open === m.id && <div className="mt-3 rounded-xl bg-slate-50 p-4 text-sm" data-testid={`comms-detail-${m.id}`}>
            {m.stato === "inviato" && <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">{[["Destinatari", n(s.destinatari)], [m.mode === "simulazione" ? "Simulate" : "Inviate", n(s.inviati) + n(s.simulati)], ["Consegnate", n(s.delivered)], ["Aperte", n(s.opened)], ["Clic", n(s.clicked)]].map(([l, v]) => <div key={l}><div className="text-xs font-semibold uppercase tracking-wide text-slate-500">{l}</div><div className="font-display text-xl font-extrabold text-slate-900">{v}</div></div>)}</div>}
            {n(s.errori) > 0 && <p className="mt-2 font-semibold text-red-600">{s.errori} non inviate</p>}
            {["bozza", "programmato"].includes(m.stato) && <Btn variant="danger" className="h-9" onClick={() => cancel(m)} data-testid={`comms-cancel-${m.id}`}><Ban className="h-4 w-4" />Annulla</Btn>}
            {det?.destinatari?.length > 0 && <div className="mt-3 max-h-64 overflow-auto rounded-lg border border-slate-200 bg-white"><table className="w-full text-left text-xs"><tbody>{det.destinatari.map((r) => <tr key={r.email} className="border-b border-slate-100 last:border-0"><td className="px-3 py-1.5">{r.email}</td><td className="px-3 py-1.5 font-semibold">{ESITO[r.stato] || r.stato}{r.motivo ? ` · ${r.motivo}` : ""}</td><td className="px-3 py-1.5 text-slate-500">{[r.eventi?.delivered && "consegnata", r.eventi?.opened && "aperta", r.eventi?.clicked && "clic", r.eventi?.hard_bounce && "non recapitata"].filter(Boolean).join(" · ")}</td></tr>)}</tbody></table></div>}
          </div>}
        </li>); })}</ul>}
    </Card>);
}

function Automations({ race, data, onSaved }) {
  const [a, setA] = useState(data);
  useEffect(() => setA(data), [data]);
  const set = (k, f, v) => setA((p) => ({ ...p, [k]: { ...p[k], [f]: v } }));
  const save = async () => { try { const { data: d } = await api.put(`/race/events/${race.id}/comms/automations`, { automazioni: a }); onSaved(d); toast.success("Automazioni salvate"); } catch (e) { err(e); } };
  return (
    <Card title="Email automatiche" subtitle="Partono da sole agli iscritti confermati. Puoi lasciarle spente." testid="comms-auto" action={<Btn variant="dark" className="h-9" onClick={save} data-testid="comms-auto-save">Salva</Btn>}>
      <div className="space-y-4">{Object.entries(a).map(([k, v]) => (
        <div key={k} className="rounded-xl border border-slate-200 p-4">
          <Toggle checked={!!v.attiva} onChange={(c) => set(k, "attiva", c)} label={v.titolo} hint={`${v.giorni} ${v.giorni === 1 ? "giorno" : "giorni"} ${v.quando} dell'evento`} testid={`comms-auto-${k}`} />
          {v.attiva && <div className="mt-3 grid gap-3 sm:grid-cols-4"><Field label={`Giorni ${v.quando}`}><input type="number" min="0" max="60" className={inputCls} value={v.giorni} onChange={(e) => set(k, "giorni", e.target.value)} data-testid={`comms-auto-${k}-giorni`} /></Field>
            <Field label="Oggetto" className="sm:col-span-3"><input className={inputCls} value={v.oggetto} onChange={(e) => set(k, "oggetto", e.target.value)} data-testid={`comms-auto-${k}-oggetto`} /></Field>
            <Field label="Testo" className="sm:col-span-4"><textarea className={`${inputCls} h-28 py-2`} value={v.testo} onChange={(e) => set(k, "testo", e.target.value)} data-testid={`comms-auto-${k}-testo`} /></Field></div>}
        </div>))}</div>
    </Card>);
}

export function CommsPanel({ race }) {
  const [d, setD] = useState(null);
  const load = useCallback(() => api.get(`/race/events/${race.id}/comms`).then(({ data }) => setD(data)).catch(err), [race.id]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { if (!d?.messaggi.some((m) => ["in_invio", "programmato"].includes(m.stato) && !(m.programmato_per > new Date(Date.now() + 6e4).toISOString()))) return undefined; const t = setTimeout(load, 2500); return () => clearTimeout(t); }, [d, load]);
  if (!d) return <p className="text-sm text-slate-500">Caricamento…</p>;
  return (
    <div className="space-y-5" data-testid="comms-panel">
      <SimNote mode={d.mode} />
      {d.sospeso && <p className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-semibold text-red-700" data-testid="comms-suspended">Le comunicazioni sono sospese per la tua organizzazione: contatta l'assistenza.</p>}
      <p className="text-sm text-slate-500" data-testid="comms-quota">Oggi: {d.inviati_oggi} email su {d.limite_giornaliero} disponibili.</p>
      {!d.sospeso && <Composer race={race} variabili={d.variabili} onDone={load} />}
      <Sent list={d.messaggi} reload={load} />
      <Automations race={race} data={d.automazioni} onSaved={setD} />
    </div>);
}

export function RaceContacts({ raceId = "" }) {
  const navigate = useNavigate();
  const [f, setF] = useState({ q: "", race_id: raceId, consenso: "", page: 1 }); const [d, setD] = useState(null); const [busy, setBusy] = useState(false);
  const load = useCallback(() => api.get("/race/contacts", { params: f }).then(({ data }) => setD(data)).catch(err), [f]);
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [load]);
  const set = (k, v) => setF((p) => ({ ...p, [k]: v, page: k === "page" ? v : 1 }));
  const rebuild = async () => { setBusy(true); try { await api.post("/race/contacts/rebuild"); toast.success("Archivio aggiornato"); load(); } catch (e) { err(e); } finally { setBusy(false); } };
  const revoke = async (c) => { if (!window.confirm(`Registrare che ${c.email} non vuole più ricevere promozioni?`)) return; try { await api.put(`/race/contacts/${c.id}/marketing`, { consenso: false }); toast.success("Consenso ritirato"); load(); } catch (e) { err(e); } };
  const exp = async () => { try { const r = await api.get("/race/contacts/export", { params: f, responseType: "blob" }); const a = document.createElement("a"); a.href = URL.createObjectURL(r.data); a.download = "partecipanti.csv"; a.click(); URL.revokeObjectURL(a.href); } catch (e) { err(e); } };
  const pages = d ? Math.max(1, Math.ceil(d.totale / d.per_page)) : 1;
  return (
    <div data-testid="race-contacts-page">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">{raceId ? <p className="text-sm text-slate-500">Le persone iscritte a questo evento. <button type="button" onClick={() => navigate(rp("partecipanti"))} className="font-semibold text-slate-700 underline" data-testid="contacts-all-link">Apri l'anagrafica di tutti gli eventi</button></p>
        : <div><button type="button" onClick={() => navigate(rp(""))} className="mb-3 inline-flex items-center gap-1.5 text-sm font-semibold text-slate-500 hover:text-slate-900" data-testid="contacts-back"><ArrowLeft className="h-4 w-4" />Dashboard</button><h1 className="font-display text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">Partecipanti</h1><p className="mt-1 text-sm text-slate-500">Tutte le persone che si sono iscritte ai tuoi eventi, una sola volta ciascuna.</p></div>}
        <div className="flex gap-2"><Btn variant="ghost" disabled={busy} onClick={rebuild} data-testid="contacts-rebuild"><RefreshCcw className="h-4 w-4" />Aggiorna</Btn><Btn variant="ghost" onClick={exp} data-testid="contacts-export"><Download className="h-4 w-4" />Esporta</Btn></div></div>
      {d && <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-3">{[["Persone", d.riepilogo.tutti, "contacts-kpi-tutti"], ["Con consenso alle promozioni", d.riepilogo.con_consenso, "contacts-kpi-consenso"], ["Da allineare", d.riepilogo.da_sincronizzare, "contacts-kpi-sync"]].map(([l, v, t]) => <div key={t} className="rounded-xl border border-slate-200 bg-white p-4" data-testid={t}><div className="text-xs font-semibold uppercase tracking-wide text-slate-500">{l}</div><div className="mt-1 font-display text-2xl font-extrabold text-slate-900">{v}</div></div>)}</div>}
      <div className="mb-3 flex flex-wrap gap-2">
        <div className="relative w-full sm:w-72"><Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" /><input className={`${inputCls} pl-9`} placeholder="Cerca per nome o email" value={f.q} onChange={(e) => set("q", e.target.value)} data-testid="contacts-search" /></div>
        {!raceId && <select className={`${inputCls} w-full sm:w-60`} value={f.race_id} onChange={(e) => set("race_id", e.target.value)} aria-label="Evento" data-testid="contacts-event"><option value="">Tutti gli eventi</option>{(d?.eventi || []).map((e) => <option key={e.id} value={e.id}>{e.nome}</option>)}</select>}
        <select className={`${inputCls} w-full sm:w-56`} value={f.consenso} onChange={(e) => set("consenso", e.target.value)} aria-label="Consenso" data-testid="contacts-consent"><option value="">Con e senza consenso</option><option value="si">Con consenso</option><option value="no">Senza consenso</option></select>
      </div>
      <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white"><table className="w-full min-w-[640px] text-left text-sm" data-testid="contacts-table">
        <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-4 py-3">Persona</th><th className="px-4 py-3">Eventi</th><th className="px-4 py-3">Promozioni</th><th className="px-4 py-3" /></tr></thead>
        <tbody>{(d?.contatti || []).map((c) => <tr key={c.id} className="border-b border-slate-100 last:border-0" data-testid={`contact-row-${c.id}`}>
          <td className="px-4 py-3"><div className="font-semibold text-slate-900">{c.cognome} {c.nome}</div><div className="text-slate-500">{c.email}{c.cellulare ? ` · ${c.cellulare}` : ""}</div>{c.bounce && <div className="text-xs font-semibold text-red-600">Email non raggiungibile</div>}</td>
          <td className="px-4 py-3 text-slate-700">{[...new Set(c.eventi.map((e) => e.evento))].join(", ")}</td>
          <td className="px-4 py-3">{c.marketing ? <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-bold text-emerald-800" title={`${c.marketing_fonte || ""} ${dt(c.marketing_at)}`}>Consenso dato</span> : <span className="text-xs text-slate-500">{c.disiscritto ? "Disiscritto" : "Nessun consenso"}</span>}</td>
          <td className="px-4 py-3 text-right">{c.marketing && <button type="button" onClick={() => revoke(c)} className="text-xs font-semibold text-slate-500 underline hover:text-red-600" data-testid={`contact-revoke-${c.id}`}>Ritira consenso</button>}</td></tr>)}
          {d && d.contatti.length === 0 && <tr><td colSpan={4} className="px-4 py-10 text-center text-slate-500" data-testid="contacts-empty">Nessun partecipante trovato.</td></tr>}</tbody></table></div>
      {pages > 1 && <div className="mt-3 flex items-center justify-end gap-2 text-sm"><Btn variant="ghost" className="h-9" disabled={f.page <= 1} onClick={() => set("page", f.page - 1)} data-testid="contacts-prev">Indietro</Btn><span data-testid="contacts-page">{f.page} / {pages}</span><Btn variant="ghost" className="h-9" disabled={f.page >= pages} onClick={() => set("page", f.page + 1)} data-testid="contacts-next">Avanti</Btn></div>}
      {d?.mode === "simulazione" && <p className="mt-3 text-xs text-slate-500">Allineamento con Brevo in modalità di prova: nessun dato lascia la piattaforma.</p>}
    </div>);
}

export function CommsAdmin() {
  const [d, setD] = useState(null); const [chk, setChk] = useState(null); const [sites, setSites] = useState(null);
  const load = useCallback(() => { api.get("/platform/race/comms").then(({ data }) => setD(data)).catch(err); api.get("/platform/race/sites").then(({ data }) => setSites(data)).catch(() => {}); }, []);
  useEffect(() => { load(); }, [load]);
  const put = async (url, body, msg) => { try { await api.put(url, body); toast.success(msg); load(); } catch (e) { err(e); } };
  const toggle = () => { if (!d.impostazioni.enabled && !window.confirm("Attivare il collegamento reale con Brevo? Da questo momento contatti ed email passano da Brevo.")) return; put("/platform/race/comms/settings", { enabled: !d.impostazioni.enabled }, "Impostazione salvata"); };
  const check = async () => { try { setChk((await api.post("/platform/race/comms/check")).data); } catch (e) { err(e); } };
  const retry = async () => { try { const { data } = await api.post("/platform/race/comms/retry"); toast.success(`Allineati ${data.aggiornato}, errori ${data.errore}`); load(); } catch (e) { err(e); } };
  if (!d) return null;
  return (
    <div className="space-y-4" data-testid="race-comms-admin">
      <div className="rounded-xl border border-slate-200 bg-white p-4">
        <div className="flex flex-wrap items-center justify-between gap-3"><div><h3 className="text-sm font-semibold text-slate-900">Brevo e comunicazioni Race</h3><p className="text-sm text-slate-500" data-testid="race-comms-mode">{d.mode === "attivo" ? "Collegamento reale attivo" : d.chiave_presente ? "Simulazione: collegamento non attivato" : "Simulazione: chiave Brevo non presente in questo ambiente"} · {d.cartelle_create} cartelle e {d.liste_create} liste create da Race</p></div>
          <div className="flex flex-wrap gap-2"><button type="button" onClick={check} className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 px-3 text-sm font-semibold" data-testid="race-comms-check"><ShieldCheck className="h-4 w-4" />Verifica Brevo</button><button type="button" onClick={retry} className="h-9 rounded-lg border border-slate-300 px-3 text-sm font-semibold" data-testid="race-comms-retry">Riallinea contatti</button>
            <button type="button" onClick={toggle} className={`h-9 rounded-lg px-3 text-sm font-semibold text-white ${d.impostazioni.enabled ? "bg-emerald-600" : "bg-slate-900"}`} data-testid="race-comms-toggle">{d.impostazioni.enabled ? "Collegamento attivato" : "Attiva collegamento reale"}</button></div></div>
        {chk && <p className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700" data-testid="race-comms-check-result">{chk.esito}{chk.piano ? ` · Piano: ${chk.piano.map((p) => `${p.tipo}${p.crediti != null ? ` (${p.crediti} crediti)` : ""}`).join(", ")} · Mittente ${chk.mittente_verificato ? "verificato" : "non verificato"}` : ""}</p>}
        <label className="mt-3 flex items-center gap-2 text-sm text-slate-600">Limite giornaliero predefinito per organizzazione<input type="number" min="0" defaultValue={d.impostazioni.limite_giornaliero} onBlur={(e) => Number(e.target.value) !== d.impostazioni.limite_giornaliero && put("/platform/race/comms/settings", { limite_giornaliero: Number(e.target.value) }, "Limite salvato")} className="h-9 w-28 rounded-lg border border-slate-200 px-2" data-testid="race-comms-limit" /></label>
      </div>
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white"><table className="w-full min-w-[720px] text-left text-sm" data-testid="race-comms-orgs"><thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500"><tr>{["Organizzazione", "Contatti", "Consenso", "Email 30 gg", "Oggi / limite", "Errori", ""].map((h) => <th key={h} className="px-4 py-3">{h}</th>)}</tr></thead>
        <tbody>{d.organizzazioni.map((o) => <tr key={o.org_id} className="border-b border-slate-100 last:border-0" data-testid={`race-comms-org-${o.org_id}`}><td className="px-4 py-3 font-medium text-slate-900">{o.org || o.org_id}</td><td className="px-4 py-3">{o.contatti}</td><td className="px-4 py-3">{o.con_consenso}</td><td className="px-4 py-3">{o.inviati_30g}</td><td className="px-4 py-3">{o.inviati_oggi} / {o.limite_giornaliero}</td><td className={`px-4 py-3 ${o.errori_30g + o.errori_sync > 0 ? "font-semibold text-red-600" : ""}`}>{o.errori_30g + o.errori_sync}</td>
          <td className="px-4 py-3 text-right"><button type="button" onClick={() => put(`/platform/race/comms/orgs/${o.org_id}`, { sospeso: !o.sospeso }, o.sospeso ? "Comunicazioni riattivate" : "Comunicazioni sospese")} className={`h-8 rounded-lg border px-3 text-xs font-semibold ${o.sospeso ? "border-red-200 bg-red-50 text-red-700" : "border-slate-300"}`} data-testid={`race-comms-suspend-${o.org_id}`}>{o.sospeso ? "Sospese · riattiva" : "Sospendi"}</button></td></tr>)}
          {d.organizzazioni.length === 0 && <tr><td colSpan={7} className="px-4 py-6 text-center text-slate-500">Nessuna attività.</td></tr>}</tbody></table></div>
      {sites && <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white" data-testid="race-sites-admin"><h3 className="border-b border-slate-100 px-4 py-3 text-sm font-semibold text-slate-900">Siti evento · {sites.pubblicati} pubblicati su {sites.creati} · {sites.organizzazioni_con_home} homepage organizzatore</h3><table className="w-full min-w-[640px] text-left text-sm"><tbody>{sites.siti.map((s) => <tr key={s.id} className="border-b border-slate-100 last:border-0" data-testid={`race-site-row-${s.id}`}><td className="px-4 py-2.5 font-medium text-slate-900">{s.evento}<div className="text-xs font-normal text-slate-500">{s.org}</div></td><td className="px-4 py-2.5">{s.url ? <a href={s.url} target="_blank" rel="noreferrer" className="text-xs underline">{s.url.replace(/^https?:\/\/[^/]+/, "")}</a> : "—"}</td><td className="px-4 py-2.5 text-xs font-semibold capitalize">{s.sospeso_admin ? "Sospeso dalla piattaforma" : s.stato}</td>
          <td className="px-4 py-2.5 text-right"><button type="button" onClick={() => put(`/platform/race/sites/${s.id}`, { sospeso: !s.sospeso_admin }, s.sospeso_admin ? "Sito riattivato" : "Sito sospeso")} className="h-8 rounded-lg border border-slate-300 px-3 text-xs font-semibold" data-testid={`race-site-suspend-${s.id}`}>{s.sospeso_admin ? "Riattiva" : "Sospendi"}</button></td></tr>)}</tbody></table></div>}
    </div>);
}
