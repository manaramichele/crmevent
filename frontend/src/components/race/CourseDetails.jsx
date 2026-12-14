import { RichEditor } from "@/components/cms/rich";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { ChevronDown, Upload, Trash2, Download, Plus, AlertTriangle, Map as MapIcon } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { ImageUpload } from "@/components/media/Media";
import { Field, Btn, inputCls } from "@/components/race/ui";
import { RouteMap, LINK_LABEL } from "@/components/race/Courses";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const num = (v) => (v === "" || v === null || v === undefined ? null : Number(v));
const TIPI = ["Corsa su strada", "Trail", "Camminata", "Family run", "Nordic walking", "Ciclismo", "Nuoto", "Altro"];

// Tracciato GPX del percorso: un solo file per evento, condiviso con Event Map (nessun duplicato).
function Gpx({ race, p, idx, ctx }) {
  const file = useRef(null); const [busy, setBusy] = useState(false); const [tracks, setTracks] = useState([]); const g = p.gpx;
  useEffect(() => { if (!g) api.get(`/race/events/${race.id}/tracks`).then(({ data }) => setTracks(data)).catch(() => {}); }, [race.id, g]);
  const run = async (fn, ok) => { setBusy(true); try { if (!(await ctx.flush())) return; const { data } = await fn(); ctx.setRace(data); toast.success(ok); } catch (e) { toast.error(formatApiError(e.response?.data?.detail) || "Operazione non riuscita", { duration: 8000 }); } finally { setBusy(false); } };
  const up = (f) => { if (!f) return; const fd = new FormData(); fd.append("file", f); run(() => api.post(`/race/events/${race.id}/percorsi/${p.id}/gpx`, fd), "Tracciato caricato"); };
  const diff = g && p.distanza_km ? Math.abs(g.distanza_km - p.distanza_km) : 0;
  return (
    <div className="sm:col-span-2" data-testid={`race-course-gpx-${idx}`}>
      <span className="mb-1.5 block text-sm font-semibold text-slate-700">Tracciato GPX</span>
      <input ref={file} type="file" accept=".gpx" className="hidden" onChange={(e) => { up(e.target.files?.[0]); e.target.value = ""; }} data-testid={`race-course-gpx-file-${idx}`} />
      {!g ? <div className="flex flex-wrap items-center gap-2"><Btn variant="ghost" disabled={busy} onClick={() => file.current?.click()} data-testid={`race-course-gpx-upload-${idx}`}><Upload className="h-4 w-4" />Carica file GPX</Btn>
        {tracks.length > 0 && <select className={`${inputCls} !w-72`} value="" disabled={busy} onChange={(e) => e.target.value && run(() => api.put(`/race/events/${race.id}/percorsi/${p.id}/track`, { track_id: e.target.value }), "Tracciato collegato")} aria-label="Usa un tracciato già caricato" data-testid={`race-course-gpx-pick-${idx}`}><option value="">Usa un tracciato già caricato (anche da Event Map)…</option>{tracks.map((t) => <option key={t.id} value={t.id}>{t.nome_file} · {t.distanza_km} km</option>)}</select>}</div>
        : <div className="rounded-xl border border-slate-200 bg-white p-3">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm"><span className="inline-flex items-center gap-1.5 font-semibold text-slate-900"><MapIcon className="h-4 w-4" />{g.nome_file}</span><span className="text-slate-600" data-testid={`race-course-gpx-stats-${idx}`}>{g.distanza_km} km{g.ha_altimetria ? ` · +${g.dislivello_pos} m${g.dislivello_neg != null ? ` / −${g.dislivello_neg} m` : ""} · ${g.alt_min}–${g.alt_max} m` : " · senza dati altimetrici"}</span>
            <span className="ml-auto flex flex-wrap gap-2"><a href={`${API}/public/race/track/${g.id}/gpx`} className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 px-3 font-semibold text-slate-700 hover:bg-slate-50" data-testid={`race-course-gpx-download-${idx}`}><Download className="h-4 w-4" />Scarica</a>
              <button type="button" disabled={busy} onClick={() => file.current?.click()} className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 px-3 font-semibold text-slate-700 hover:bg-slate-50" data-testid={`race-course-gpx-replace-${idx}`}><Upload className="h-4 w-4" />Sostituisci</button>
              <button type="button" disabled={busy} onClick={() => window.confirm("Togliere il tracciato da questo percorso?\n\nIl file resta nell'archivio dell'evento ed è ancora disponibile in Event Map.") && run(() => api.delete(`/race/events/${race.id}/percorsi/${p.id}/gpx`), "Tracciato rimosso dal percorso")} className="inline-flex h-9 items-center gap-1.5 rounded-lg px-3 font-semibold text-red-600 hover:bg-red-50" data-testid={`race-course-gpx-remove-${idx}`}><Trash2 className="h-4 w-4" />Rimuovi</button></span></div>
          <p className="mt-1 text-xs text-slate-500">È il tracciato ufficiale del percorso: lo stesso file è disponibile in Event Map, senza copie.</p>
          {diff > 0.3 && <p className="mt-2 flex items-center gap-2 rounded-lg bg-amber-50 p-2.5 text-xs font-semibold text-amber-900" data-testid={`race-course-gpx-diff-${idx}`}><AlertTriangle className="h-4 w-4 shrink-0" />Il tracciato misura {g.distanza_km} km, la distanza ufficiale indicata è {p.distanza_km} km. La distanza ufficiale non viene modificata.</p>}
          <div className="mt-3"><RouteMap tid={g.id} color={race.colore || "#0ea5a4"} height="h-56" /></div>
        </div>}
    </div>);
}

const URL_OK = (u) => /^https:\/\/[^\s<>"']+\.[^\s<>"']+$/.test((u || "").trim());
// Collegamenti esterni: le righe in compilazione restano sullo schermo; si salvano solo quelle con un indirizzo valido.
function Links({ p, idx, set }) {
  const [rows, setRows] = useState(() => (p.link || []).map((l) => ({ ...l })));
  const up = (next) => { setRows(next); set(idx, "link", next.filter((l) => URL_OK(l.url)).map((l) => ({ tipo: l.tipo, titolo: (l.titolo || "").trim(), url: l.url.trim() }))); };
  const edit = (i, k, v) => up(rows.map((x, j) => (j === i ? { ...x, [k]: v } : x)));
  return (
    <div className="sm:col-span-2" data-testid={`race-course-links-${idx}`}>
      <span className="mb-1.5 block text-sm font-semibold text-slate-700">Mappe e collegamenti esterni</span>
      <div className="space-y-3">{rows.map((l, i) => { const bad = !!l.url && !URL_OK(l.url); return (
        <div key={i} className="rounded-xl border border-slate-200 bg-white p-3" data-testid={`race-course-link-${idx}-${i}`}>
          <div className="grid gap-2 sm:grid-cols-[11rem_1fr_1.4fr_auto]">
            <select className={inputCls} value={l.tipo} onChange={(e) => edit(i, "tipo", e.target.value)} aria-label="Tipologia del collegamento" data-testid={`race-course-link-tipo-${idx}-${i}`}>{Object.entries(LINK_LABEL).map(([k, v]) => <option key={k} value={k}>{k === "altro" ? "Altro" : v}</option>)}</select>
            <input className={inputCls} maxLength={60} placeholder="Titolo da mostrare (facoltativo)" value={l.titolo || ""} onChange={(e) => edit(i, "titolo", e.target.value)} aria-label="Titolo da visualizzare" data-testid={`race-course-link-titolo-${idx}-${i}`} />
            <input type="url" inputMode="url" className={`${inputCls} ${bad ? "!border-red-400" : ""}`} placeholder="https://" value={l.url} onChange={(e) => edit(i, "url", e.target.value)} aria-label="Indirizzo URL" aria-invalid={bad} data-testid={`race-course-link-url-${idx}-${i}`} />
            <button type="button" onClick={() => up(rows.filter((_, j) => j !== i))} aria-label="Elimina collegamento" className="inline-flex h-11 items-center justify-center gap-1.5 rounded-lg px-3 text-sm font-semibold text-red-600 hover:bg-red-50" data-testid={`race-course-link-del-${idx}-${i}`}><Trash2 className="h-4 w-4" />Elimina</button>
          </div>
          {bad ? <p className="mt-1.5 text-xs font-semibold text-red-600" data-testid={`race-course-link-error-${idx}-${i}`}>Indirizzo non valido: deve iniziare con https:// (ad esempio https://maps.app.goo.gl/…). Non viene salvato finché non lo correggi.</p>
            : !l.url && <p className="mt-1.5 text-xs text-slate-500">Incolla l'indirizzo: il collegamento si salva da solo appena è completo.</p>}
        </div>); })}</div>
      <button type="button" onClick={() => setRows([...rows, { tipo: "google_maps", titolo: "", url: "" }])} className="mt-2 inline-flex h-10 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-sm font-semibold text-slate-700 hover:bg-slate-50" data-testid={`race-course-link-add-${idx}`}><Plus className="h-4 w-4" />Aggiungi collegamento</button>
      <p className="mt-1.5 text-xs text-slate-500">Le mappe Google My Maps compaiono direttamente nel sito; gli altri servizi si aprono con un pulsante.</p>
    </div>);
}

// Dettagli facoltativi di un percorso: inseriti una sola volta qui, usati dal sito dell'evento e dalla pagina iscrizioni.
export function CourseDetails({ race, p, idx, set, ctx }) {
  const [open, setOpen] = useState(false); const links = p.link || [];
  const filled = ["descrizione", "tipologia", "luogo_partenza", "luogo_arrivo", "tempo_max", "dislivello_m", "terreno", "immagine_url", "profilo_url", "partenza"].filter((k) => p[k]).length + (p.gpx ? 1 : 0) + links.length;
  const F = (k, label, props = {}) => <Field label={label}><input className={inputCls} value={p[k] ?? ""} onChange={(e) => set(idx, k, props.type === "number" ? num(e.target.value) : e.target.value || null)} data-testid={`race-course-${k}-${idx}`} {...props} /></Field>;
  return (
    <div className="mt-3 border-t border-slate-200 pt-3">
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open} className="flex w-full items-center justify-between gap-3 text-left text-sm font-semibold text-slate-700" data-testid={`race-course-details-${idx}`}><span>Dettagli, mappa e tracciato <span className="font-normal text-slate-500">· facoltativi{filled ? ` · ${filled} compilati` : ""}</span></span><ChevronDown className={`h-4 w-4 transition-transform ${open ? "rotate-180" : ""}`} /></button>
      {open && <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <Field label="Tipologia"><select className={inputCls} value={p.tipologia || ""} onChange={(e) => set(idx, "tipologia", e.target.value || null)} data-testid={`race-course-tipologia-${idx}`}><option value="">—</option>{[...new Set([...TIPI, p.tipologia].filter(Boolean))].map((t) => <option key={t}>{t}</option>)}</select></Field>
        <Field label="Partenza (data e ora)"><input type="datetime-local" className={inputCls} value={p.partenza || ""} onChange={(e) => set(idx, "partenza", e.target.value || null)} data-testid={`race-course-partenza-${idx}`} /></Field>
        <Field label="Descrizione" className="sm:col-span-2"><RichEditor value={p.descrizione || ""} onChange={(h) => set(idx, "descrizione", h || null)} rows={3} compact testid={`race-course-descrizione-${idx}`} /></Field>
        {F("luogo_partenza", "Luogo di partenza")}{F("luogo_arrivo", "Luogo di arrivo")}{F("tempo_max", "Tempo massimo", { placeholder: "Ad esempio: 3 ore" })}{F("terreno", "Tipo di terreno", { placeholder: "Asfalto, sterrato…" })}
        {F("dislivello_m", "Dislivello positivo (m)", { type: "number", min: 0 })}{F("dislivello_neg_m", "Dislivello negativo (m)", { type: "number", min: 0 })}{F("alt_min_m", "Altitudine minima (m)", { type: "number" })}{F("alt_max_m", "Altitudine massima (m)", { type: "number" })}
        <Field label="Immagine del percorso"><ImageUpload value={p.immagine_url || ""} onChange={(u) => set(idx, "immagine_url", u || null)} testid={`race-course-image-${idx}`} noun="immagine" /></Field>
        <Field label="Immagine del profilo altimetrico" hint="Serve solo se non carichi un GPX con le quote"><ImageUpload value={p.profilo_url || ""} onChange={(u) => set(idx, "profilo_url", u || null)} testid={`race-course-profile-${idx}`} noun="immagine" /></Field>
        {ctx?.setRace ? <Gpx race={race} p={p} idx={idx} ctx={ctx} /> : <p className="text-sm text-slate-500 sm:col-span-2">Potrai caricare il tracciato GPX dalla gestione dell'evento, in «Percorsi e categorie».</p>}
        <Links p={p} idx={idx} set={set} />
      </div>}
    </div>);
}
