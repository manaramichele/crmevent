import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Settings2, Shuffle, UserPlus, Eye, EyeOff, Download, ChevronDown, Mail, RefreshCcw, AlertTriangle, History } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { Card, Btn, Field, Toggle, inputCls } from "@/components/race/ui";
import { RegistrationsTable } from "@/components/race/Panels";

const STATO = { da_assegnare: ["Da assegnare", "bg-slate-100 text-slate-700"], assegnati: ["Assegnati · non visibili ai partecipanti", "bg-amber-100 text-amber-800"], pubblicati: ["Pubblicati", "bg-emerald-100 text-emerald-800"] };
const dt = (s) => (s ? new Date(s).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "");
const num = (v) => (v === "" || v == null ? null : Number(v));

const Stat = ({ label, value, testid, warn }) => (
  <div className={`rounded-xl border p-4 ${warn ? "border-amber-200 bg-amber-50" : "border-slate-200 bg-white"}`} data-testid={testid}>
    <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</div>
    <div className="mt-1 font-display text-2xl font-extrabold text-slate-900">{value ?? "—"}</div>
  </div>
);

function Fold({ title, icon: Icon, open, onToggle, children, testid }) {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white" data-testid={testid}>
      <button type="button" onClick={onToggle} aria-expanded={open} className="flex w-full items-center justify-between gap-3 px-5 py-4 text-left" data-testid={`${testid}-toggle`}>
        <span className="flex items-center gap-2 font-display text-base font-bold text-slate-900"><Icon className="h-4 w-4 text-slate-500" />{title}</span>
        <ChevronDown className={`h-4 w-4 text-slate-400 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>
      {open && <div className="border-t border-slate-100 p-5">{children}</div>}
    </section>
  );
}

function ConfigForm({ race, data, onSaved }) {
  const [modo, setModo] = useState(data.config.modo);
  const [serie, setSerie] = useState(data.config.serie);
  const [ritiro, setRitiro] = useState(data.config.ritiro);
  const [busy, setBusy] = useState(false);
  const keys = modo === "percorso" ? (race.percorsi || []).map((p) => [p.id, p.nome]) : [["evento", "Tutto l'evento"]];
  const get = (k) => ({ da: 1, a: null, riservati: "", esclusi: "", ...(serie[k] || {}) });
  const set = (k, f, v) => setSerie((s) => ({ ...s, [k]: { ...get(k), [f]: v } }));
  const count = (k) => data.serie.find((s) => s.key === k)?.iscritti;
  const save = async () => {
    setBusy(true);
    try {
      const body = { modo, ritiro, serie: Object.fromEntries(keys.map(([k]) => { const s = get(k); return [k, { da: num(s.da) || 1, a: num(s.a), riservati: s.riservati || "", esclusi: s.esclusi || "" }]; })) };
      const { data: d } = await api.put(`/race/events/${race.id}/bibs/config`, body); toast.success("Numerazione salvata"); onSaved(d);
    } catch (e) { toast.error(formatApiError(e.response?.data?.detail)); }
    setBusy(false);
  };
  return (
    <div className="space-y-5">
      <div className="grid gap-2 sm:grid-cols-2" role="radiogroup" aria-label="Tipo di numerazione">
        {[["unica", "Numerazione unica", "Un'unica serie di numeri per tutto l'evento."], ["percorso", "Numerazione per percorso", "Ogni percorso o gara ha il proprio intervallo di numeri."]].map(([v, l, h]) => (
          <button key={v} type="button" role="radio" aria-checked={modo === v} onClick={() => setModo(v)} data-testid={`bib-mode-${v}`}
            className={`rounded-xl border p-3 text-left transition-colors ${modo === v ? "border-[#ff5a3c] bg-[#ff5a3c]/5" : "border-slate-200 bg-white hover:bg-slate-50"}`}>
            <span className="block text-sm font-bold text-slate-900">{l}</span><span className="block text-xs text-slate-500">{h}</span></button>))}
      </div>
      {modo === "percorso" && keys.length < 2 && <p className="text-sm text-amber-800">Questo evento ha un solo percorso: la numerazione unica è sufficiente.</p>}
      <div className="space-y-3">
        {keys.map(([k, nome], i) => { const s = get(k); return (
          <div key={k} className="rounded-xl border border-slate-200 p-4" data-testid={`bib-serie-${i}`}>
            <p className="mb-3 text-sm font-bold text-slate-900">{nome}{count(k) != null && <span className="ml-2 font-normal text-slate-500">{count(k)} iscritti confermati</span>}</p>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Field label="Numero iniziale"><input type="number" min="1" className={inputCls} value={s.da ?? ""} onChange={(e) => set(k, "da", e.target.value)} data-testid={`bib-serie-${i}-da`} /></Field>
              <Field label="Numero finale" hint="Facoltativo"><input type="number" min="1" className={inputCls} value={s.a ?? ""} placeholder="Senza limite" onChange={(e) => set(k, "a", e.target.value)} data-testid={`bib-serie-${i}-a`} /></Field>
              <Field label="Numeri riservati" hint="Solo assegnazione a mano. Es. 1-10, 50"><input className={inputCls} value={s.riservati || ""} placeholder="Nessuno" onChange={(e) => set(k, "riservati", e.target.value)} data-testid={`bib-serie-${i}-riservati`} /></Field>
              <Field label="Numeri da escludere" hint="Mai utilizzati. Es. 13, 17"><input className={inputCls} value={s.esclusi || ""} placeholder="Nessuno" onChange={(e) => set(k, "esclusi", e.target.value)} data-testid={`bib-serie-${i}-esclusi`} /></Field>
            </div>
          </div>); })}
      </div>
      <Field label="Informazioni sul ritiro del pettorale" hint="Mostrate ai partecipanti dopo la pubblicazione e nella comunicazione via email.">
        <textarea rows={3} className={`${inputCls} h-auto py-2`} value={ritiro} placeholder="Es. Sabato dalle 15 alle 19 presso il villaggio gara, con documento d'identità." onChange={(e) => setRitiro(e.target.value)} data-testid="bib-ritiro" /></Field>
      <div className="flex flex-wrap items-center gap-3"><Btn onClick={save} disabled={busy} data-testid="bib-config-save">Salva numerazione</Btn>
        <span className="text-xs text-slate-500">Salvare la numerazione non modifica i pettorali già assegnati.</span></div>
    </div>
  );
}

export function BibsPanel({ race }) {
  const [data, setData] = useState(null);
  const [open, setOpen] = useState({});
  const [busy, setBusy] = useState("");
  const [keepManual, setKeepManual] = useState(true);
  const [tick, setTick] = useState(0);
  const load = useCallback(() => api.get(`/race/events/${race.id}/bibs`).then(({ data: d }) => setData(d)).catch((e) => toast.error(formatApiError(e.response?.data?.detail))), [race.id]);
  useEffect(() => { load(); }, [load]);
  const invio = data?.config?.invio;
  useEffect(() => { if (invio?.stato !== "in_corso") return undefined; const t = setInterval(load, 3000); return () => clearInterval(t); }, [invio?.stato, load]);
  if (!data) return <div className="h-64 animate-pulse rounded-2xl bg-slate-100" data-testid="bibs-loading" />;
  const fresh = (d) => { setData(d); setTick((t) => t + 1); };
  const toggle = (k) => setOpen((o) => ({ ...o, [k]: !o[k] }));
  const recap = (rows) => rows.map((s) => `• ${s.nome}: ${s.n} partecipanti, numeri da ${s.da}${s.a ? ` a ${s.a}` : " in poi"}`).join("\n");
  const run = async (modo, extra = {}) => {
    setBusy(modo);
    try { const { data: d } = await api.post(`/race/events/${race.id}/bibs/generate`, { modo, ...extra }); toast.success(`${d.assegnati_ora} pettorali assegnati in modo casuale`); fresh(d); }
    catch (e) { toast.error(formatApiError(e.response?.data?.detail), { duration: 9000 }); load(); }
    setBusy("");
  };
  const generate = (modo) => {
    const rows = data.serie.filter((s) => s.mancanti > 0).map((s) => ({ ...s, n: s.mancanti }));
    if (!window.confirm(`${modo === "genera" ? "Generare i pettorali" : "Assegnare i pettorali mancanti"}?\n\n${data.da_assegnare} iscritti confermati riceveranno un numero casuale:\n${recap(rows)}\n\n${modo === "mancanti" ? "I pettorali già assegnati non cambiano. " : ""}I numeri non saranno visibili ai partecipanti finché non li pubblichi.`)) return;
    run(modo);
  };
  const regenerate = () => {
    const n = keepManual ? data.confermati - data.manuali : data.confermati;
    if (!window.confirm(`Rigenerare tutti i pettorali?\n\n${n} partecipanti riceveranno un nuovo numero casuale: i numeri assegnati finora potrebbero cambiare.${keepManual && data.manuali ? `\n${data.manuali} pettorali assegnati a mano resteranno invariati.` : ""}${data.config.pubblicati ? "\n\nATTENZIONE: i pettorali sono già pubblicati e potrebbero essere stati comunicati ai partecipanti." : ""}`)) return;
    if (!window.confirm(`Conferma definitiva: i numeri di ${n} partecipanti verranno sostituiti. L'operazione non si può annullare.\n\nProcedere?`)) return;
    run("rigenera", { conferma: true, mantieni_manuali: keepManual });
  };
  const publish = async (pubblica) => {
    if (!window.confirm(pubblica ? `Pubblicare i pettorali?\n\n${data.assegnati} partecipanti potranno vedere il proprio numero nella pagina della loro iscrizione. Non viene inviata alcuna email: potrai inviarla dopo, se vuoi.${data.da_assegnare ? `\n\n${data.da_assegnare} iscritti non hanno ancora un pettorale.` : ""}` : "Ritirare la pubblicazione? I partecipanti non vedranno più il proprio numero.")) return;
    setBusy("publish");
    try { const { data: d } = await api.post(`/race/events/${race.id}/bibs/publish`, { pubblica }); toast.success(pubblica ? "Pettorali pubblicati" : "Pubblicazione ritirata"); fresh(d); } catch (e) { toast.error(formatApiError(e.response?.data?.detail)); }
    setBusy("");
  };
  const notify = async () => {
    if (!window.confirm(`Inviare la comunicazione con il numero di pettorale?\n\nRiceveranno un'email i referenti di ${data.da_comunicare} partecipanti che non l'hanno ancora ricevuta (o il cui numero è cambiato).`)) return;
    setBusy("notify");
    try { const { data: d } = await api.post(`/race/events/${race.id}/bibs/notify`); toast.success(`Invio avviato: ${d.ordini} email`); load(); } catch (e) { toast.error(formatApiError(e.response?.data?.detail)); }
    setBusy("");
  };
  const exportFile = async (formato) => {
    try {
      const res = await api.get(`/race/events/${race.id}/bibs/export`, { params: { formato }, responseType: "blob" });
      const a = document.createElement("a"); a.href = URL.createObjectURL(res.data); a.download = `pettorali-${race.slug}.${formato}`; a.click(); URL.revokeObjectURL(a.href);
    } catch { toast.error("Esportazione non riuscita. Riprova."); }
  };
  const [lab, cls] = STATO[data.stato];
  const short = data.serie.filter((s) => s.insufficienti);
  return (
    <div className="space-y-5" data-testid="bibs-panel">
      <Card testid="bibs-main" title="Pettorali" subtitle="I numeri vengono assegnati solo quando lo decidi tu, in modo casuale. Il codice di iscrizione resta separato dal pettorale."
        action={<span className={`rounded-full px-2.5 py-1 text-xs font-bold ${cls}`} data-testid="bibs-stato">{lab}</span>}>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-6">
          <Stat testid="bibs-confermati" label="Iscritti confermati" value={data.confermati} />
          <Stat testid="bibs-assegnati" label="Pettorali assegnati" value={data.assegnati} />
          <Stat testid="bibs-da-assegnare" label="Da assegnare" value={data.da_assegnare} warn={data.da_assegnare > 0 && data.assegnati > 0} />
          <Stat testid="bibs-disponibili" label="Numeri disponibili" value={data.disponibili ?? "Senza limite"} />
          <Stat testid="bibs-primo" label="Primo numero" value={data.primo} />
          <Stat testid="bibs-ultimo" label="Ultimo numero" value={data.ultimo} />
        </div>
        {short.length > 0 && <p className="mt-4 flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900" role="alert" data-testid="bibs-short"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>Numeri insufficienti per {short.map((s) => `«${s.nome}» (servono ${s.mancanti}, disponibili ${s.disponibili})`).join(", ")}. <button type="button" className="font-bold underline" onClick={() => setOpen((o) => ({ ...o, config: true }))}>Amplia l'intervallo</button>.</span></p>}
        {data.config.pubblicati && <p className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900" data-testid="bibs-published-note">I pettorali sono visibili ai partecipanti dal {dt(data.config.pubblicati_at)}. Puoi ancora modificarli: se hai già inviato la comunicazione, avvisa chi cambia numero.</p>}
        <div className="mt-5 flex flex-wrap gap-2">
          <Btn variant="ghost" onClick={() => toggle("config")} data-testid="bibs-btn-config"><Settings2 className="h-4 w-4" />Configura numerazione</Btn>
          {data.assegnati === 0
            ? <Btn onClick={() => generate("genera")} disabled={!!busy || data.confermati === 0} data-testid="bibs-btn-generate"><Shuffle className="h-4 w-4" />{busy === "genera" ? "Generazione…" : "Genera pettorali"}</Btn>
            : <Btn onClick={() => generate("mancanti")} disabled={!!busy || data.da_assegnare === 0} data-testid="bibs-btn-missing"><UserPlus className="h-4 w-4" />{busy === "mancanti" ? "Assegnazione…" : `Assegna pettorali mancanti${data.da_assegnare ? ` (${data.da_assegnare})` : ""}`}</Btn>}
          {data.config.pubblicati
            ? <Btn variant="ghost" onClick={() => publish(false)} disabled={!!busy} data-testid="bibs-btn-unpublish"><EyeOff className="h-4 w-4" />Ritira pubblicazione</Btn>
            : <Btn variant="dark" onClick={() => publish(true)} disabled={!!busy || data.assegnati === 0} data-testid="bibs-btn-publish"><Eye className="h-4 w-4" />Pubblica pettorali</Btn>}
          <Btn variant="ghost" onClick={() => exportFile("xlsx")} data-testid="bibs-btn-export"><Download className="h-4 w-4" />Esporta elenco</Btn>
          <button type="button" onClick={() => exportFile("csv")} className="self-center text-sm font-semibold text-slate-500 underline-offset-2 hover:underline" data-testid="bibs-btn-export-csv">CSV</button>
        </div>
        {data.confermati === 0 && <p className="mt-3 text-sm text-slate-500">Non ci sono ancora iscritti confermati.</p>}
      </Card>

      <Fold title="Configura numerazione" icon={Settings2} open={!!open.config} onToggle={() => toggle("config")} testid="bibs-config">
        <ConfigForm key={tick} race={race} data={data} onSaved={fresh} />
      </Fold>

      {data.config.modo === "percorso" && data.serie.length > 1 && (
        <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white table-scroll" data-testid="bibs-series-table">
          <table className="w-full text-sm"><thead><tr className="border-b border-slate-200 bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">{["Percorso", "Iscritti", "Numero iniziale", "Numero finale", "Assegnati", "Primo", "Ultimo"].map((h) => <th key={h} className="whitespace-nowrap px-4 py-3">{h}</th>)}</tr></thead>
            <tbody>{data.serie.map((s) => <tr key={s.key} className="border-b border-slate-100 last:border-0"><td className="px-4 py-3 font-semibold text-slate-900">{s.nome}</td><td className="px-4 py-3">{s.iscritti}</td><td className="px-4 py-3">{s.da}</td><td className="px-4 py-3">{s.a ?? "—"}</td><td className="px-4 py-3">{s.assegnati}</td><td className="px-4 py-3">{s.primo ?? "—"}</td><td className="px-4 py-3">{s.ultimo ?? "—"}</td></tr>)}</tbody></table>
        </div>)}

      <RegistrationsTable key={`bibs-${tick}`} raceId={race.id} percorsi={race.percorsi} initialStato="confermata" bibs onBibChange={load} />

      <Fold title="Impostazioni avanzate" icon={RefreshCcw} open={!!open.adv} onToggle={() => toggle("adv")} testid="bibs-advanced">
        <div className="space-y-6">
          <div>
            <h3 className="text-sm font-bold text-slate-900">Comunicazione ai partecipanti</h3>
            <p className="mt-1 text-sm text-slate-500">Email facoltativa con nome, evento, percorso, numero di pettorale e informazioni sul ritiro. Viene inviata solo quando premi il pulsante.</p>
            <div className="mt-3 flex flex-wrap items-center gap-3"><Btn variant="ghost" onClick={notify} disabled={!!busy || !data.config.pubblicati || data.da_comunicare === 0 || invio?.stato === "in_corso"} data-testid="bibs-btn-notify"><Mail className="h-4 w-4" />Invia comunicazione{data.config.pubblicati && data.da_comunicare ? ` (${data.da_comunicare})` : ""}</Btn>
              {!data.config.pubblicati && <span className="text-xs text-slate-500">Disponibile dopo la pubblicazione dei pettorali.</span>}
              {invio && <span className="text-xs text-slate-500" data-testid="bibs-invio">{invio.stato === "in_corso" ? `Invio in corso: ${(invio.inviate || 0) + (invio.non_spedite || 0)} di ${invio.totale}` : `Ultimo invio: ${invio.inviate || 0} email inviate${invio.non_spedite ? `, ${invio.non_spedite} non spedite` : ""}`}</span>}</div>
          </div>
          <div className="rounded-xl border border-red-200 bg-red-50/50 p-4">
            <h3 className="text-sm font-bold text-slate-900">Rigenera tutti i pettorali</h3>
            <p className="mt-1 text-sm text-slate-600">Sostituisce i numeri già assegnati con una nuova assegnazione casuale. Non avviene mai in automatico.</p>
            <div className="mt-3"><Toggle checked={keepManual} onChange={setKeepManual} testid="bibs-keep-manual" label="Mantieni i pettorali assegnati a mano" hint={`${data.manuali} pettorali assegnati o modificati a mano`} /></div>
            <Btn variant="danger" className="mt-3" onClick={regenerate} disabled={!!busy || data.assegnati === 0} data-testid="bibs-btn-regenerate"><RefreshCcw className="h-4 w-4" />{busy === "rigenera" ? "Rigenerazione…" : "Rigenera pettorali"}</Btn>
          </div>
          <div>
            <h3 className="flex items-center gap-2 text-sm font-bold text-slate-900"><History className="h-4 w-4 text-slate-500" />Storico delle operazioni</h3>
            {data.storico.length === 0 ? <p className="mt-2 text-sm text-slate-400">Nessuna operazione.</p> : <ul className="mt-2 max-h-72 divide-y divide-slate-100 overflow-y-auto text-sm" data-testid="bibs-log">{data.storico.map((h, i) => (
              <li key={i} className="flex justify-between gap-3 py-2"><div className="min-w-0"><div className="font-medium text-slate-900">{h.azione}</div><div className="text-xs text-slate-500">{[h.dettaglio, h.da].filter(Boolean).join(" · ")}</div></div><span className="shrink-0 text-xs text-slate-400">{dt(h.at)}</span></li>))}</ul>}
          </div>
        </div>
      </Fold>
    </div>
  );
}
