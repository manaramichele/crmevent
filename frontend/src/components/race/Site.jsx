import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Eye, Rocket, Copy, ExternalLink, PauseCircle, Save, GripVertical, ArrowUp, ArrowDown, Plus, Trash2, AlertTriangle } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { ImageUpload } from "@/components/crm";
import { rid, rp, wp, patchRaceStatus, useStatus } from "@/lib/race";
import { useNavigate } from "react-router-dom";
import { Card, Btn, Field, Toggle, inputCls, selCls } from "@/components/race/ui";
import { textOn } from "@/lib/theme";
import { PreviewModal, PreviewButtons } from "@/components/race/Preview";

const fail = (e) => toast.error(formatApiError(e.response?.data?.detail), { duration: 8000 });
const T = "text", A = "area", I = "img", M = "imgs", D = "date";
// Campi di ogni sezione: [chiave, etichetta, tipo]. Le sezioni «auto» usano i dati già presenti nell'evento.
const DEFS = {
  info: { auto: "Data, orario, luogo e distanze arrivano dall'evento.", f: [["partenza", "Luogo di partenza", T], ["arrivo", "Luogo di arrivo", T], ["tipologia", "Tipologia evento", T], ["testo", "Descrizione", A]] },
  presentazione: { f: [["testo", "Testo", A], ["immagini", "Immagini", M], ["video_url", "Link al video", T]] },
  percorsi: { auto: "Percorsi, distanze e quote arrivano da «Percorsi» e «Prezzi»." },
  iscrizioni: { auto: "Quote, date e disponibilità arrivano dalle impostazioni delle iscrizioni." },
  programma: { v: [["data", "Data", D], ["ora", "Ora", T], ["titolo", "Titolo", T], ["testo", "Descrizione", A]] },
  pacco_gara: { f: [["testo", "Descrizione e prodotti inclusi", A], ["immagini", "Immagini", M], ["ritiro", "Informazioni sul ritiro", T]] },
  merchandising: { auto: "Mostra i prodotti di «Prodotti e servizi»." },
  ritiro_pettorali: { f: [["luogo", "Luogo", T], ["date", "Date", T], ["orari", "Orari", T], ["documenti", "Documenti necessari", A], ["modalita", "Modalità di ritiro", A], ["mappa_url", "Link alla mappa", T]] },
  regolamento: { f: [["testo", "Testo del regolamento", A], ["pdf_url", "Oppure link al PDF", T]] },
  info_utili: { v: [["titolo", "Titolo (es. Parcheggi)", T], ["testo", "Testo", A]] },
  faq: { v: [["titolo", "Domanda", T], ["testo", "Risposta", A]] },
  news: { v: [["data", "Data", D], ["titolo", "Titolo", T], ["testo", "Testo", A]] },
  galleria: { v: [["titolo", "Edizione", T], ["immagini", "Immagini", M], ["url", "Link a galleria esterna", T]] },
  risultati: { v: [["titolo", "Titolo (es. Classifica 2026)", T], ["url", "Link", T]] },
  sponsor: { auto: "Mostra gli sponsor pubblicati della scheda «Sponsor & Partner»." },
  contatti: { auto: "I contatti arrivano dall'identità digitale dell'organizzazione.", f: [["testo", "Testo aggiuntivo", A]] },
  custom: { f: [["testo", "Testo", A], ["immagini", "Immagini", M], ["btn_label", "Testo del pulsante", T], ["btn_url", "Link del pulsante", T]] },
};

function Input({ type, value, onChange, testid }) {
  if (type === A) return <textarea rows={3} className={`${inputCls} h-auto py-2`} value={value || ""} onChange={(e) => onChange(e.target.value)} data-testid={testid} />;
  if (type === I) return <ImageUpload value={value || ""} onChange={onChange} testid={testid} noun="immagine" />;
  if (type === M) return <div className="space-y-2">{(value || []).map((u, i) => <div key={u} className="flex items-center gap-2"><ImageUpload value={u} onChange={(n) => onChange(n ? value.map((x, j) => (j === i ? n : x)) : value.filter((_, j) => j !== i))} testid={`${testid}-${i}`} noun="immagine" /></div>)}<ImageUpload key={(value || []).length} value="" onChange={(u) => u && onChange([...(value || []), u])} testid={`${testid}-add`} noun="immagine" /></div>;
  return <input type={type === D ? "date" : "text"} className={inputCls} value={value || ""} onChange={(e) => onChange(e.target.value)} data-testid={testid} />;
}

function SectionEditor({ z, onChange }) {
  const def = DEFS[z.tipo] || {}; const d = z.dati || {}; const set = (k, v) => onChange({ ...z, dati: { ...d, [k]: v } }); const voci = d.voci || [];
  return (
    <div className="space-y-4 border-t border-slate-100 p-4">
      <div className="grid gap-4 sm:grid-cols-2"><Field label="Titolo della sezione"><input className={inputCls} value={z.titolo} onChange={(e) => onChange({ ...z, titolo: e.target.value })} data-testid={`site-sec-${z.id}-titolo`} /></Field><div className="flex items-end"><Toggle checked={z.menu} onChange={(v) => onChange({ ...z, menu: v })} label="Mostra nel menu" testid={`site-sec-${z.id}-menu`} /></div></div>
      {def.auto && <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-600">{def.auto}</p>}
      {(def.f || []).map(([k, l, t]) => <Field key={k} label={l}><Input type={t} value={d[k]} onChange={(v) => set(k, v)} testid={`site-sec-${z.id}-${k}`} /></Field>)}
      {def.v && <div className="space-y-3">{voci.map((v, i) => <div key={i} className="rounded-xl border border-slate-200 p-3" data-testid={`site-sec-${z.id}-voce-${i}`}><div className="grid gap-3 sm:grid-cols-2">{def.v.map(([k, l, t]) => <Field key={k} label={l} className={t === A || t === M ? "sm:col-span-2" : ""}><Input type={t} value={v[k]} onChange={(val) => set("voci", voci.map((x, j) => (j === i ? { ...x, [k]: val } : x)))} testid={`site-sec-${z.id}-voce-${i}-${k}`} /></Field>)}</div><button type="button" onClick={() => set("voci", voci.filter((_, j) => j !== i))} className="mt-2 text-xs font-semibold text-red-600">Elimina</button></div>)}
        <button type="button" onClick={() => set("voci", [...voci, {}])} className="inline-flex items-center gap-1 text-sm font-semibold text-[#e94a2d]" data-testid={`site-sec-${z.id}-add`}><Plus className="h-4 w-4" />Aggiungi</button></div>}
    </div>);
}

function Sections({ c, set }) {
  const [open, setOpen] = useState(null); const [drag, setDrag] = useState(null); const sez = c.sezioni;
  const move = (from, to) => { if (to < 0 || to >= sez.length || from === to) return; const n = [...sez]; const [m] = n.splice(from, 1); n.splice(to, 0, m); set("sezioni", n); };
  const upd = (i, z) => set("sezioni", sez.map((x, j) => (j === i ? z : x)));
  return (
    <Card title="Contenuti" subtitle="Attiva, ordina (trascina o usa le frecce) e compila le sezioni. Le sezioni senza contenuti non vengono mostrate." testid="site-sections">
      <ul className="space-y-2">{sez.map((z, i) => (
        <li key={z.id} draggable onDragStart={() => setDrag(i)} onDragOver={(e) => e.preventDefault()} onDrop={() => { move(drag, i); setDrag(null); }} className={`rounded-xl border bg-white ${z.attiva ? "border-slate-200" : "border-slate-200 opacity-60"}`} data-testid={`site-sec-${z.id}`}>
          <div className="flex items-center gap-2 p-3"><GripVertical className="h-4 w-4 shrink-0 cursor-grab text-slate-300" /><button type="button" onClick={() => setOpen(open === z.id ? null : z.id)} className="min-w-0 flex-1 truncate text-left font-semibold text-slate-900" aria-expanded={open === z.id} data-testid={`site-sec-${z.id}-open`}>{z.titolo || "Sezione"}{z.tipo === "custom" && <span className="ml-2 text-xs font-normal text-slate-400">personalizzata</span>}</button>
            <button type="button" onClick={() => move(i, i - 1)} disabled={i === 0} aria-label="Sposta su" className="rounded p-1.5 text-slate-400 hover:bg-slate-100 disabled:opacity-30" data-testid={`site-sec-${z.id}-up`}><ArrowUp className="h-4 w-4" /></button><button type="button" onClick={() => move(i, i + 1)} disabled={i === sez.length - 1} aria-label="Sposta giù" className="rounded p-1.5 text-slate-400 hover:bg-slate-100 disabled:opacity-30" data-testid={`site-sec-${z.id}-down`}><ArrowDown className="h-4 w-4" /></button>
            {z.tipo === "custom" && <button type="button" onClick={() => window.confirm("Eliminare questa sezione?") && set("sezioni", sez.filter((_, j) => j !== i))} aria-label="Elimina sezione" className="rounded p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"><Trash2 className="h-4 w-4" /></button>}
            <Toggle checked={z.attiva} onChange={(v) => upd(i, { ...z, attiva: v })} label="" testid={`site-sec-${z.id}-attiva`} /></div>
          {open === z.id && <SectionEditor z={z} onChange={(n) => upd(i, n)} />}
        </li>))}</ul>
      <Btn variant="ghost" className="mt-3" onClick={() => { const id = `c_${rid()}`; set("sezioni", [...sez, { id, tipo: "custom", titolo: "Nuova sezione", attiva: true, menu: false, dati: {} }]); setOpen(id); }} data-testid="site-sec-add"><Plus className="h-4 w-4" />Aggiungi sezione personalizzata</Btn>
    </Card>);
}

const SHARED = { logo_url: "Logo", hero_url: "Immagine principale", colore: "Colore principale", colore2: "Colore secondario", sfondo: "Sfondo", testo: "Colore del testo", titolo: "Titolo", sottotitolo: "Sottotitolo" };
function Graphics({ c, set, sh = {} }) {
  const own = c.grafica; const up = (k, v) => set("grafica", { ...own, [k]: v === sh[k] ? "" : v }); const g = { ...own, ...Object.fromEntries(Object.keys(SHARED).map((k) => [k, own[k] || sh[k] || ""])) }; const acc = g.colore_btn || g.colore;
  const diff = Object.keys(SHARED).filter((k) => own[k] && own[k] !== sh[k]);
  const lum = (h) => (textOn(h) === "#ffffff" ? 0 : 1); const low = lum(g.colore2) === 1;
  return (
    <Card title="Grafica" subtitle="Logo, immagini e colori del sito. L'anteprima qui sotto si aggiorna mentre modifichi." testid="site-graphics">
      <div className="relative mb-5 overflow-hidden rounded-2xl p-6 text-white" style={{ background: g.colore2 }} data-testid="site-live-preview">{g.hero_url && <img src={g.hero_url.startsWith("http") ? g.hero_url : `${process.env.REACT_APP_BACKEND_URL}${g.hero_url}`} alt="" className="absolute inset-0 h-full w-full object-cover opacity-40" />}<div className="relative"><p className="text-2xl font-extrabold">{g.titolo || "Titolo dell'evento"}</p><p className="text-sm opacity-90">{g.sottotitolo}</p><span className="mt-3 inline-block rounded-full px-5 py-2 text-sm font-bold" style={{ background: acc, color: textOn(acc) }}>{g.cta || "Iscriviti"}</span></div></div>
      <div className="mb-4 rounded-xl border border-sky-200 bg-sky-50 p-3 text-sm text-sky-950" data-testid="site-shared-note"><p><b>Logo, copertina, colori, titolo e sottotitolo arrivano da Event Race</b> («Informazioni evento») e si aggiornano da soli. Se qui li cambi, valgono solo per il sito web.</p>
        {diff.length > 0 && <div className="mt-2 flex flex-wrap items-center gap-2" data-testid="site-shared-diff"><span className="font-semibold">Diversi da Event Race:</span>{diff.map((k) => <button key={k} type="button" onClick={() => set("grafica", { ...own, [k]: "" })} className="rounded-full border border-sky-300 bg-white px-3 py-1 text-xs font-bold hover:bg-sky-100" data-testid={`site-shared-reset-${k}`}>{SHARED[k]} · ripristina</button>)}</div>}</div>
      {low && <p className="mb-4 flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900" role="alert" data-testid="site-contrast-warning"><AlertTriangle className="h-4 w-4" />Il colore secondario è troppo chiaro: il titolo bianco potrebbe non leggersi. Scegli un colore più scuro.</p>}
      <div className="grid gap-4 sm:grid-cols-2"><Field label="Titolo principale"><input className={inputCls} value={g.titolo} onChange={(e) => up("titolo", e.target.value)} data-testid="site-g-titolo" /></Field><Field label="Sottotitolo / slogan"><input className={inputCls} value={g.sottotitolo} onChange={(e) => up("sottotitolo", e.target.value)} data-testid="site-g-sottotitolo" /></Field>
        <Field label="Immagine principale"><ImageUpload value={g.hero_url} onChange={(u) => up("hero_url", u)} testid="site-g-hero" noun="immagine" /></Field><Field label="Immagine per smartphone" hint="Facoltativa"><ImageUpload value={g.hero_mobile_url} onChange={(u) => up("hero_mobile_url", u)} testid="site-g-hero-mobile" noun="immagine" /></Field>
        <Field label="Logo dell'evento" hint="Se manca, usiamo quello dell'evento o dell'organizzazione"><ImageUpload value={g.logo_url} onChange={(u) => up("logo_url", u)} testid="site-g-logo" /></Field><Field label="Favicon" hint="Facoltativa"><ImageUpload value={g.favicon_url} onChange={(u) => up("favicon_url", u)} testid="site-g-favicon" noun="immagine" /></Field>
        <Field label="Testo del pulsante principale"><input className={inputCls} value={g.cta} onChange={(e) => up("cta", e.target.value)} data-testid="site-g-cta" /></Field>
        <div className="flex flex-wrap gap-4">{[["colore", "Principale"], ["colore2", "Secondario"], ["colore_btn", "Pulsanti"], ["sfondo", "Sfondo"], ["testo", "Testo"]].map(([k, l]) => <label key={k} className="text-sm font-semibold text-slate-700">{l}<input type="color" value={g[k] || g.colore} onChange={(e) => up(k, e.target.value)} className="mt-1.5 block h-11 w-16 cursor-pointer rounded-lg border border-slate-300" data-testid={`site-g-${k}`} /></label>)}</div></div>
      <div className="mt-4 flex flex-wrap gap-x-6 gap-y-2"><Toggle checked={g.countdown} onChange={(v) => up("countdown", v)} label="Mostra il conto alla rovescia" testid="site-g-countdown" /><Toggle checked={g.mostra_posti} onChange={(v) => up("mostra_posti", v)} label="Mostra i posti disponibili" testid="site-g-posti" /></div>
    </Card>);
}

const TABS = [["grafica", "1. Grafica"], ["contenuti", "2. Contenuti"], ["impostazioni", "3. Indirizzo e SEO"]];
const STATI = { bozza: ["Bozza", "bg-slate-100 text-slate-700"], pubblicato: ["Pubblicato", "bg-emerald-100 text-emerald-800"], sospeso: ["Sospeso", "bg-amber-100 text-amber-800"], archiviato: ["Archiviato", "bg-slate-200 text-slate-700"] };
export function SitePanel({ race }) {
  const [v, setV] = useState(null); const [c, setC] = useState(null); const [slug, setSlug] = useState(""); const [tab, setTab] = useState("grafica"); const [dirty, setDirty] = useState(false); const [busy, setBusy] = useState(false);
  const apply = (d) => { setV(d); setC(d.contenuto); setSlug(d.slug); setDirty(false); };
  const load = useCallback(() => api.get(`/race/events/${race.id}/site`).then(({ data }) => apply(data)).catch(fail), [race.id]);
  useEffect(() => { load(); }, [load]);
  if (!v || !c) return <div className="h-64 animate-pulse rounded-2xl bg-slate-100" data-testid="site-loading" />;
  const set = (k, val) => { setC((o) => ({ ...o, [k]: val })); setDirty(true); };
  const save = async (quiet) => { setBusy(true); try { const { data } = await api.put(`/race/events/${race.id}/site`, { slug, contenuto: c }); apply(data); if (!quiet) toast.success("Bozza salvata"); setBusy(false); return data; } catch (e) { fail(e); setBusy(false); return null; } };
  const state = async (azione, msg) => { const d = dirty || !v.slug ? await save(true) : v; if (!d) return; setBusy(true); try { const { data } = await api.post(`/race/events/${race.id}/site/stato`, { azione }); apply(data); toast.success(msg); } catch (e) { fail(e); } setBusy(false); };
  const preview = async () => { const d = dirty || !v.slug ? await save(true) : v; if (!d) return; if (!d.org_slug || !d.slug) { toast.error("Per l'anteprima scegli l'indirizzo dell'organizzazione (in Impostazioni → Identità digitale) e quello del sito"); setTab("impostazioni"); return; } window.open(`/${d.org_slug}/${d.slug}?anteprima=${d.preview_token}`, "_blank"); };
  const [lab, cls] = STATI[v.stato] || STATI.bozza; const live = v.stato === "pubblicato";
  const publicUrl = v.org_slug && slug ? `${v.base_url}/${v.org_slug}/${slug}` : null;
  return (
    <div className="space-y-4" data-testid="site-panel">
      <div className="sticky top-0 z-10 flex flex-wrap items-center gap-2 rounded-2xl border border-slate-200 bg-white/95 p-3 backdrop-blur" data-testid="site-bar">
        <span className={`rounded-full px-2.5 py-1 text-xs font-bold ${cls}`} data-testid="site-stato">{lab}{v.sospeso_admin ? " · sospeso dalla piattaforma" : ""}</span>
        {(dirty || v.modificato) && <span className="text-xs font-semibold text-amber-700" data-testid="site-dirty">{dirty ? "Modifiche non salvate" : "Bozza diversa dal sito pubblicato"}</span>}
        <span className="ml-auto flex flex-wrap gap-2">
          <Btn variant="ghost" onClick={() => save()} disabled={busy || !dirty} data-testid="site-save"><Save className="h-4 w-4" />Salva bozza</Btn>
          <PreviewButtons links={v.links} token={v.preview_token} beforeOpen={async () => (dirty ? !!(await save(true)) : true)} />
          <Btn onClick={() => state("pubblica", live ? "Sito aggiornato" : "Sito pubblicato")} disabled={busy || (live && !dirty && !v.modificato)} data-testid="site-publish"><Rocket className="h-4 w-4" />{v.ha_pubblicato ? "Aggiorna sito" : "Pubblica"}</Btn>
          {live && v.url && <><Btn variant="ghost" onClick={() => { navigator.clipboard?.writeText(v.url); toast.success("Link copiato"); }} data-testid="site-copy"><Copy className="h-4 w-4" />Copia link</Btn><a href={v.url.replace(v.base_url, "")} target="_blank" rel="noreferrer" className="inline-flex h-11 items-center gap-2 rounded-xl border border-slate-300 px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50" data-testid="site-open"><ExternalLink className="h-4 w-4" />Apri sito</a>
            <Btn variant="ghost" onClick={() => window.confirm("Sospendere la pubblicazione? Il sito non sarà più raggiungibile finché non lo riattivi. I contenuti restano salvati.") && state("sospendi", "Pubblicazione sospesa")} disabled={busy} data-testid="site-suspend"><PauseCircle className="h-4 w-4" />Sospendi</Btn></>}
          {["sospeso", "archiviato"].includes(v.stato) && <Btn variant="ghost" onClick={() => state("riattiva", "Sito di nuovo online")} disabled={busy} data-testid="site-resume">Riattiva</Btn>}
        </span>
      </div>
      <div className="inline-flex flex-wrap gap-1 rounded-xl bg-slate-100 p-1" role="tablist">{TABS.map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={`rounded-lg px-3 py-1.5 text-sm font-semibold ${tab === k ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-800"}`} data-testid={`site-tab-${k}`}>{l}</button>)}</div>
      {tab === "grafica" && <Graphics c={c} set={set} sh={v.condiviso} />}
      {tab === "contenuti" && <Sections c={c} set={set} />}
      {tab === "impostazioni" && <>
        <Card title="Indirizzo del sito" testid="site-address">
          {!v.org_slug && <p className="mb-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900" data-testid="site-need-org-slug">Prima scegli l'indirizzo della tua organizzazione in <a href={wp("impostazioni")} className="font-bold underline">Impostazioni</a>.</p>}
          <div className="flex items-center rounded-xl border border-slate-300 bg-white"><span className="shrink-0 pl-3 font-mono text-sm text-slate-500">{v.base_url.replace(/^https?:\/\//, "")}/{v.org_slug || "organizzazione"}/</span><input value={slug} onChange={(e) => { setSlug(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, "")); setDirty(true); }} placeholder="christmasrun2027" aria-label="Indirizzo del sito" className="h-11 min-w-0 flex-1 rounded-r-xl bg-transparent px-1 font-mono text-sm outline-none" data-testid="site-slug" /></div>
          <p className="mt-1 text-xs text-slate-500">Se lo cambi dopo la pubblicazione, il vecchio indirizzo continuerà a funzionare e porterà al nuovo.</p>
          <div className="mt-4 flex flex-wrap gap-2"><Btn variant="ghost" onClick={() => window.confirm("Archiviare il sito? Resta visibile come edizione conclusa, con le iscrizioni chiuse.") && state("archivia", "Sito archiviato")} disabled={busy || !v.ha_pubblicato} data-testid="site-archive">Archivia (edizione conclusa)</Btn></div>
        </Card>
        {race.race_attivo === false && <Card title="Iscrizioni su un altro sistema" subtitle="Event Race non è attivo: puoi far puntare il pulsante «Iscriviti» a un sistema di iscrizione esterno." testid="site-external-enroll">
          <Field label="Link alle iscrizioni" className="max-w-md"><input className={inputCls} placeholder="https://" value={c.grafica.iscrizioni_url || ""} onChange={(e) => set("grafica", { ...c.grafica, iscrizioni_url: e.target.value })} data-testid="site-external-enroll-url" /></Field></Card>}
        <Card title="Motori di ricerca e condivisione" subtitle="Facoltativo: se lasci vuoto usiamo titolo, sottotitolo e immagine principale." testid="site-seo">
          <div className="grid gap-4 sm:grid-cols-2"><Field label="Titolo per Google"><input className={inputCls} maxLength={70} value={c.seo.titolo} onChange={(e) => set("seo", { ...c.seo, titolo: e.target.value })} data-testid="site-seo-titolo" /></Field><Field label="Immagine di condivisione"><ImageUpload value={c.seo.immagine_url} onChange={(u) => set("seo", { ...c.seo, immagine_url: u })} testid="site-seo-img" noun="immagine" /></Field>
            <Field label="Descrizione" className="sm:col-span-2"><textarea rows={2} maxLength={170} className={`${inputCls} h-auto py-2`} value={c.seo.descrizione} onChange={(e) => set("seo", { ...c.seo, descrizione: e.target.value })} data-testid="site-seo-descrizione" /></Field></div>
        </Card>
        <Card title="Hai già un dominio?" subtitle="Puoi far arrivare i visitatori del tuo dominio su questo sito con un reindirizzamento." testid="site-domain">
          <Field label="Il tuo dominio" className="max-w-md"><input className={inputCls} value={c.dominio} placeholder="www.christmasrun.it" onChange={(e) => set("dominio", e.target.value)} data-testid="site-domain-input" /></Field>
          <ol className="mt-3 list-decimal space-y-1 pl-5 text-sm text-slate-600" data-testid="site-domain-help"><li>Entra nel pannello del fornitore del tuo dominio (dove lo hai registrato).</li><li>Cerca «Reindirizzamento» o «Inoltro web» (redirect 301).</li><li>Imposta come destinazione: <b className="break-all font-mono">{publicUrl || "l'indirizzo del sito, dopo averlo scelto"}</b></li><li>Salva: entro qualche ora chi digita {c.dominio || "il tuo dominio"} arriverà sul sito.</li></ol>
        </Card></>}
    </div>);
}

const IDF = [["nome_pubblico", "Nome pubblico", T], ["titolo_hero", "Titolo di apertura della homepage", T], ["claim", "Claim", T], ["descrizione", "Presentazione", A], ["chi_siamo", "Chi siamo (organizzazione e staff)", A], ["logo_url", "Logo", I], ["cover_url", "Immagine di copertina", I], ["favicon_url", "Favicon", I], ["email", "Email pubblica", T], ["telefono", "Telefono", T], ["indirizzo", "Indirizzo", T], ["sito_web", "Sito web esterno", T], ["facebook", "Facebook (link)", T], ["instagram", "Instagram (link)", T], ["youtube", "YouTube (link)", T], ["tiktok", "TikTok (link)", T], ["privacy_url", "Link all'informativa privacy", T], ["dati_legali", "Dati legali (ragione sociale, P. IVA…)", A], ["dominio", "Dominio istituzionale (facoltativo)", T]];
// News e galleria fotografica del sito dell'organizzatore.
function OrgExtras({ d, set }) {
  const news = d.news || []; const upN = (i, p) => set("news", news.map((n, j) => (j === i ? { ...n, ...p } : n)));
  return (
    <div className="mt-6 space-y-5 border-t border-slate-200 pt-5" data-testid="identity-extras">
      <div><h3 className="text-sm font-bold uppercase tracking-wide text-slate-500">News</h3><div className="mt-2 space-y-3">{news.map((n, i) => <div key={i} className="grid gap-2 rounded-xl border border-slate-200 p-3 sm:grid-cols-[10rem_1fr_auto]" data-testid={`identity-news-${i}`}><input type="date" className={inputCls} value={n.data || ""} onChange={(e) => upN(i, { data: e.target.value })} aria-label="Data" /><input className={inputCls} placeholder="Titolo" value={n.titolo || ""} onChange={(e) => upN(i, { titolo: e.target.value })} data-testid={`identity-news-titolo-${i}`} /><button type="button" onClick={() => set("news", news.filter((_, j) => j !== i))} className="h-11 rounded-lg px-3 text-sm font-semibold text-red-600 hover:bg-red-50">Elimina</button><textarea rows={2} className={`${inputCls} h-auto py-2 sm:col-span-3`} placeholder="Testo" value={n.testo || ""} onChange={(e) => upN(i, { testo: e.target.value })} /><div className="sm:col-span-3"><ImageUpload value={n.immagine_url || ""} onChange={(u) => upN(i, { immagine_url: u })} testid={`identity-news-img-${i}`} noun="immagine" /></div></div>)}</div>
        <button type="button" onClick={() => set("news", [{ data: new Date().toISOString().slice(0, 10), titolo: "", testo: "" }, ...news])} className="mt-2 text-sm font-semibold text-slate-600 underline" data-testid="identity-news-add">+ Aggiungi una news</button></div>
      <div><h3 className="text-sm font-bold uppercase tracking-wide text-slate-500">Galleria fotografica</h3><div className="mt-2"><Input type={M} value={d.galleria || []} onChange={(v) => set("galleria", v)} testid="identity-galleria" /></div></div>
    </div>);
}
const ESSENTIAL = ["nome_pubblico", "logo_url", "email", "telefono", "privacy_url", "dati_legali"];
export function IdentityCard() {
  const navigate = useNavigate(); const full = !!useStatus()?.web?.can_manage;
  const [d, setD] = useState(null); const [busy, setBusy] = useState(false); const [orig, setOrig] = useState(null); const [vecchio, setVecchio] = useState("reindirizza"); const [pv, setPv] = useState(false);
  useEffect(() => { api.get("/race/identity").then(({ data }) => { setD(data); setOrig(data.slug || null); }).catch(fail); }, []);
  if (!d) return null;
  const set = (k, v) => setD((o) => ({ ...o, [k]: v }));
  const save = async () => { setBusy(true); try { const { data } = await api.put("/race/identity", { slug: d.slug || "", home_attiva: d.home_attiva, dati: d, vecchio }); setD(data); setOrig(data.slug || null); setVecchio("reindirizza"); toast.success("Identità digitale salvata"); const moved = data.slug && !window.location.pathname.startsWith(`/${data.slug}`); patchRaceStatus({ slug: data.slug || null, home_attiva: data.home_attiva }); if (moved) navigate(window.location.pathname.includes("/gestione/web") ? wp("impostazioni") : rp("impostazioni"), { replace: true }); } catch (e) { fail(e); } setBusy(false); };
  const url = d.slug ? `${d.base_url}/${d.slug}` : null;
  return (
    <Card title="Identità digitale" subtitle={full ? "Il tuo spazio web: indirizzo, logo, colori e contatti usati dalla homepage e dai siti dei tuoi eventi." : "Indirizzo, logo e colori usati dalle pagine di iscrizione. Il sito completo dell'organizzazione si gestisce con Event Web."} testid="identity-card">
      <Field label="Indirizzo della tua organizzazione" hint="Lettere minuscole, numeri e trattini. Se lo cambi, il vecchio indirizzo porterà al nuovo."><div className="flex max-w-xl items-center rounded-xl border border-slate-300 bg-white"><span className="shrink-0 pl-3 font-mono text-sm text-slate-500">{d.base_url.replace(/^https?:\/\//, "")}/</span><input value={d.slug || ""} onChange={(e) => set("slug", e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, ""))} placeholder="nome-organizzazione" className="h-11 min-w-0 flex-1 rounded-r-xl bg-transparent px-1 font-mono text-sm outline-none" data-testid="identity-slug" /></div></Field>
      {orig && d.slug && d.slug !== orig && <fieldset className="mt-3 max-w-xl rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900" data-testid="identity-old-choice"><legend className="px-1 font-semibold">Cosa fare del vecchio indirizzo «{orig}»?</legend>
        {[["reindirizza", "Mantienilo come reindirizzamento (consigliato)", "I collegamenti già distribuiti continuano a funzionare e portano al nuovo indirizzo."], ["libera", "Chiedi di liberarlo", "La liberazione deve essere autorizzata dall'assistenza CRMEvent. Fino ad allora resta un reindirizzamento; dopo, i vecchi collegamenti potrebbero non funzionare più o portare a un'altra organizzazione."]].map(([k, l, h]) => (
          <label key={k} className="mt-2 flex cursor-pointer items-start gap-2"><input type="radio" name="vecchio-indirizzo" checked={vecchio === k} onChange={() => setVecchio(k)} className="mt-1 accent-[#ff5a3c]" data-testid={`identity-old-${k}`} /><span><b>{l}</b><span className="block text-xs">{h}</span></span></label>))}</fieldset>}
      {d.precedenti?.length > 0 && <p className="mt-2 text-xs text-slate-500" data-testid="identity-previous">Indirizzi precedenti che portano qui: {d.precedenti.map((p) => `/${p.old}${p.richiesta_liberazione ? " (liberazione richiesta)" : ""}`).join(", ")}</p>}
      {full && <div className="mt-4 flex flex-wrap items-center gap-4"><Toggle checked={d.home_attiva} onChange={(v) => set("home_attiva", v)} label="Homepage pubblica dell'organizzazione attiva" testid="identity-home" />{url && d.home_attiva && <a href={`/${d.slug}`} target="_blank" rel="noreferrer" className="text-sm font-semibold underline" data-testid="identity-open">Apri {url.replace(/^https?:\/\//, "")}</a>}</div>}
      <div className="mt-5 grid gap-4 sm:grid-cols-2">{IDF.filter(([k]) => full || ESSENTIAL.includes(k)).map(([k, l, t]) => <Field key={k} label={l} className={t === A ? "sm:col-span-2" : ""}><Input type={t} value={d[k]} onChange={(v) => set(k, v)} testid={`identity-${k}`} /></Field>)}
        <div className="flex gap-4">{[["colore", "Colore principale"], ["colore2", "Colore secondario"]].map(([k, l]) => <label key={k} className="text-sm font-semibold text-slate-700">{l}<input type="color" value={d[k]} onChange={(e) => set(k, e.target.value)} className="mt-1.5 block h-11 w-16 cursor-pointer rounded-lg border border-slate-300" data-testid={`identity-${k}`} /></label>)}</div></div>
      {d.dominio && url && <p className="mt-4 rounded-lg bg-slate-50 p-3 text-sm text-slate-600">Per collegare <b>{d.dominio}</b>: nel pannello del tuo dominio imposta un reindirizzamento (redirect 301) verso <b className="font-mono">{url}</b>.</p>}
      {full && <OrgExtras d={d} set={set} />}
      <div className="mt-5 flex flex-wrap items-center gap-2"><Btn onClick={save} disabled={busy} data-testid="identity-save">Salva identità digitale</Btn>{full && d.slug && d.preview_token && <button type="button" onClick={() => setPv(true)} className="inline-flex h-11 items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50" data-testid="identity-preview">Anteprima sito organizzatore</button>}</div>
      {pv && <PreviewModal url={`/${d.slug}?anteprima=${d.preview_token}`} title="Anteprima sito organizzatore (ultimo salvataggio)" onClose={() => setPv(false)} />}
    </Card>);
}

// Procedura guidata: l'organizzazione sceglie il proprio indirizzo prima di entrare nello spazio Event Race.
export function IdentitySetup({ module = "race" }) {
  const navigate = useNavigate();
  const [d, setD] = useState(null); const [chk, setChk] = useState(null); const [busy, setBusy] = useState(false);
  const slugify = (v) => v.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9-]/g, "").slice(0, 50);
  useEffect(() => { api.get("/race/identity").then(({ data }) => setD({ nome: data.nome_pubblico, slug: data.slug || slugify(data.nome_pubblico.replace(/\b(asd|ssd|aps)\b/gi, "")), host: data.base_url.replace(/^https?:\/\//, "") })).catch(fail); }, []);
  const slug = d?.slug || "";
  useEffect(() => {
    if (slug.length < 3) { setChk(null); return undefined; }
    const t = setTimeout(() => api.get("/race/slug/check", { params: { kind: "org", name: slug } }).then(({ data }) => setChk(data)).catch(() => setChk(null)), 300);
    return () => clearTimeout(t);
  }, [slug]);
  if (!d) return null;
  const ok = chk?.name === slug && chk.available;
  const save = async () => { setBusy(true); try { const { data } = await api.put("/race/identity", { slug, dati: { nome_pubblico: d.nome } }); patchRaceStatus({ slug: data.slug, home_attiva: data.home_attiva }); toast.success("Indirizzo creato"); navigate(module === "web" ? wp() : rp(), { replace: true }); } catch (e) { fail(e); setBusy(false); } };
  return (
    <div className="mx-auto max-w-xl" data-testid="identity-setup">
      <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#ff5a3c]">Primo passo</p>
      <h1 className="mt-2 font-display text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">Scegli l'indirizzo della tua organizzazione</h1>
      <p className="mt-2 text-sm text-slate-600">È l'indirizzo unico della tua organizzazione, usato da Event Web e da Event Race per le pagine pubbliche. Potrai cambiarlo in seguito dalle Impostazioni: il vecchio indirizzo porterà al nuovo.</p>
      <div className="mt-6 space-y-4 rounded-2xl border border-slate-200 bg-white p-5">
        <Field label="Nome pubblico"><Input value={d.nome} onChange={(v) => setD((o) => ({ ...o, nome: v }))} testid="identity-setup-nome" /></Field>
        <Field label="Indirizzo" hint="Lettere minuscole, numeri e trattini, almeno 3 caratteri.">
          <div className="flex items-center rounded-xl border border-slate-300 bg-white"><span className="shrink-0 pl-3 font-mono text-sm text-slate-500">{d.host}/</span><input value={slug} onChange={(e) => setD((o) => ({ ...o, slug: slugify(e.target.value) }))} placeholder="nome-organizzazione" aria-label="Indirizzo" className="h-11 min-w-0 flex-1 rounded-r-xl bg-transparent px-1 font-mono text-sm outline-none" data-testid="identity-setup-slug" /></div>
          {slug.length >= 3 && chk?.name === slug && <p className={`mt-1.5 text-sm font-semibold ${ok ? "text-emerald-700" : "text-red-600"}`} data-testid="identity-setup-check">{ok ? "Indirizzo disponibile" : chk.reason}</p>}
        </Field>
        <Btn disabled={busy || !ok || !d.nome.trim()} onClick={save} data-testid="identity-setup-save">Crea il mio spazio</Btn>
      </div>
    </div>);
}
