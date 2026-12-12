import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Eye, Rocket, Copy, ExternalLink, PauseCircle, Save, GripVertical, ArrowUp, ArrowDown, Plus, Trash2, AlertTriangle } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { ImageUpload } from "@/components/crm";
import { rid, rp, patchRaceStatus } from "@/lib/race";
import { useNavigate } from "react-router-dom";
import { Card, Btn, Field, Toggle, inputCls, selCls } from "@/components/race/ui";
import { textOn } from "@/pages/race/PublicSite";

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
  sponsor: { auto: "Mostra gli sponsor visibili della scheda «Sponsor»." },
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

const POS = [["home", "Homepage evento"], ["iscrizioni", "Pagina iscrizioni"], ["footer", "Footer"], ["conferma", "Conferma iscrizione"], ["email", "Email dell'evento"]];
function Sponsors({ c, set, crm }) {
  const sp = c.sponsor; const upd = (i, k, v) => set("sponsor", sp.map((x, j) => (j === i ? { ...x, [k]: v } : x)));
  const add = (extra = {}) => set("sponsor", [...sp, { id: rid(), nome: "", logo_url: "", categoria: c.sponsor_categorie[1] || c.sponsor_categorie[0], descrizione: "", url: "", visibile: false, hero: false, posizioni: ["home"], dal: null, al: null, ...extra }]);
  const avail = crm.filter((x) => !sp.some((p) => p.company_id === x.company_id));
  return (
    <Card title="Sponsor e partner" subtitle="Ogni sponsor compare sul sito solo quando attivi «Visibile»: decidi tu cosa pubblicare." testid="site-sponsors">
      {avail.length > 0 && <div className="mb-4 rounded-xl bg-slate-50 p-3" data-testid="site-sponsor-crm"><p className="text-sm font-semibold text-slate-700">Sponsor confermati in CRMEvent per questo evento</p><div className="mt-2 flex flex-wrap gap-2">{avail.map((x) => <button key={x.company_id} type="button" onClick={() => add({ ...x, categoria: c.sponsor_categorie.includes(x.categoria) ? x.categoria : c.sponsor_categorie[1] })} className="rounded-full border border-slate-300 bg-white px-3 py-1 text-sm font-semibold hover:border-slate-500" data-testid={`site-sponsor-crm-${x.nome}`}>+ {x.nome}</button>)}</div></div>}
      <div className="space-y-3">{sp.map((p, i) => (
        <div key={p.id} className="rounded-xl border border-slate-200 p-3" data-testid={`site-sponsor-${i}`}>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><Field label="Nome"><input className={inputCls} value={p.nome} onChange={(e) => upd(i, "nome", e.target.value)} data-testid={`site-sponsor-${i}-nome`} /></Field>
            <Field label="Categoria"><select className={inputCls} value={p.categoria} onChange={(e) => upd(i, "categoria", e.target.value)} data-testid={`site-sponsor-${i}-cat`}>{c.sponsor_categorie.map((k) => <option key={k}>{k}</option>)}</select></Field>
            <Field label="Sito web"><input className={inputCls} value={p.url} placeholder="https://" onChange={(e) => upd(i, "url", e.target.value)} /></Field><Field label="Logo"><ImageUpload value={p.logo_url} onChange={(u) => upd(i, "logo_url", u)} testid={`site-sponsor-${i}-logo`} /></Field></div>
          <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm"><Toggle checked={p.visibile} onChange={(v) => upd(i, "visibile", v)} label="Visibile sul sito" testid={`site-sponsor-${i}-visibile`} /><Toggle checked={p.hero} onChange={(v) => upd(i, "hero", v)} label="Mostra in apertura (Title Sponsor)" testid={`site-sponsor-${i}-hero`} />
            {POS.slice(1).map(([k, l]) => <label key={k} className="inline-flex items-center gap-1.5 text-slate-600"><input type="checkbox" checked={p.posizioni.includes(k)} onChange={(e) => upd(i, "posizioni", e.target.checked ? [...p.posizioni, k] : p.posizioni.filter((x) => x !== k))} />{l}</label>)}
            <span className="inline-flex items-center gap-1 text-slate-500">Visibile dal<input type="date" className={`${inputCls} !h-8 !w-36`} value={p.dal || ""} onChange={(e) => upd(i, "dal", e.target.value || null)} />al<input type="date" className={`${inputCls} !h-8 !w-36`} value={p.al || ""} onChange={(e) => upd(i, "al", e.target.value || null)} /></span>
            <button type="button" onClick={() => set("sponsor", sp.filter((_, j) => j !== i))} className="ml-auto text-xs font-semibold text-red-600">Elimina</button></div>
        </div>))}</div>
      <Btn variant="ghost" className="mt-3" onClick={() => add()} data-testid="site-sponsor-add"><Plus className="h-4 w-4" />Aggiungi sponsor</Btn>
      <Field label="Categorie (una per riga, dalla più importante)" className="mt-5 max-w-md"><textarea rows={5} className={`${inputCls} h-auto py-2 text-sm`} value={c.sponsor_categorie.join("\n")} onChange={(e) => set("sponsor_categorie", e.target.value.split("\n"))} data-testid="site-sponsor-cats" /></Field>
    </Card>);
}

function Graphics({ c, set }) {
  const g = c.grafica; const up = (k, v) => set("grafica", { ...g, [k]: v }); const acc = g.colore_btn || g.colore;
  const lum = (h) => (textOn(h) === "#ffffff" ? 0 : 1); const low = lum(g.colore2) === 1;
  return (
    <Card title="Grafica" subtitle="Logo, immagini e colori del sito. L'anteprima qui sotto si aggiorna mentre modifichi." testid="site-graphics">
      <div className="relative mb-5 overflow-hidden rounded-2xl p-6 text-white" style={{ background: g.colore2 }} data-testid="site-live-preview">{g.hero_url && <img src={g.hero_url.startsWith("http") ? g.hero_url : `${process.env.REACT_APP_BACKEND_URL}${g.hero_url}`} alt="" className="absolute inset-0 h-full w-full object-cover opacity-40" />}<div className="relative"><p className="text-2xl font-extrabold">{g.titolo || "Titolo dell'evento"}</p><p className="text-sm opacity-90">{g.sottotitolo}</p><span className="mt-3 inline-block rounded-full px-5 py-2 text-sm font-bold" style={{ background: acc, color: textOn(acc) }}>{g.cta || "Iscriviti"}</span></div></div>
      {low && <p className="mb-4 flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900" role="alert" data-testid="site-contrast-warning"><AlertTriangle className="h-4 w-4" />Il colore secondario è troppo chiaro: il titolo bianco potrebbe non leggersi. Scegli un colore più scuro.</p>}
      <div className="grid gap-4 sm:grid-cols-2"><Field label="Titolo principale"><input className={inputCls} value={g.titolo} onChange={(e) => up("titolo", e.target.value)} data-testid="site-g-titolo" /></Field><Field label="Sottotitolo / slogan"><input className={inputCls} value={g.sottotitolo} onChange={(e) => up("sottotitolo", e.target.value)} data-testid="site-g-sottotitolo" /></Field>
        <Field label="Immagine principale"><ImageUpload value={g.hero_url} onChange={(u) => up("hero_url", u)} testid="site-g-hero" noun="immagine" /></Field><Field label="Immagine per smartphone" hint="Facoltativa"><ImageUpload value={g.hero_mobile_url} onChange={(u) => up("hero_mobile_url", u)} testid="site-g-hero-mobile" noun="immagine" /></Field>
        <Field label="Logo dell'evento" hint="Se manca, usiamo quello dell'evento o dell'organizzazione"><ImageUpload value={g.logo_url} onChange={(u) => up("logo_url", u)} testid="site-g-logo" /></Field><Field label="Favicon" hint="Facoltativa"><ImageUpload value={g.favicon_url} onChange={(u) => up("favicon_url", u)} testid="site-g-favicon" noun="immagine" /></Field>
        <Field label="Testo del pulsante principale"><input className={inputCls} value={g.cta} onChange={(e) => up("cta", e.target.value)} data-testid="site-g-cta" /></Field>
        <div className="flex flex-wrap gap-4">{[["colore", "Principale"], ["colore2", "Secondario"], ["colore_btn", "Pulsanti"], ["sfondo", "Sfondo"]].map(([k, l]) => <label key={k} className="text-sm font-semibold text-slate-700">{l}<input type="color" value={g[k] || g.colore} onChange={(e) => up(k, e.target.value)} className="mt-1.5 block h-11 w-16 cursor-pointer rounded-lg border border-slate-300" data-testid={`site-g-${k}`} /></label>)}</div></div>
      <div className="mt-4 flex flex-wrap gap-x-6 gap-y-2"><Toggle checked={g.countdown} onChange={(v) => up("countdown", v)} label="Mostra il conto alla rovescia" testid="site-g-countdown" /><Toggle checked={g.mostra_posti} onChange={(v) => up("mostra_posti", v)} label="Mostra i posti disponibili" testid="site-g-posti" /></div>
    </Card>);
}

const TABS = [["grafica", "1. Grafica"], ["contenuti", "2. Contenuti"], ["sponsor", "3. Sponsor"], ["impostazioni", "4. Indirizzo e SEO"]];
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
          <Btn variant="ghost" onClick={preview} disabled={busy} data-testid="site-preview"><Eye className="h-4 w-4" />Anteprima</Btn>
          <Btn onClick={() => state("pubblica", live ? "Sito aggiornato" : "Sito pubblicato")} disabled={busy || (live && !dirty && !v.modificato)} data-testid="site-publish"><Rocket className="h-4 w-4" />{v.ha_pubblicato ? "Aggiorna sito" : "Pubblica"}</Btn>
          {live && v.url && <><Btn variant="ghost" onClick={() => { navigator.clipboard?.writeText(v.url); toast.success("Link copiato"); }} data-testid="site-copy"><Copy className="h-4 w-4" />Copia link</Btn><a href={v.url.replace(v.base_url, "")} target="_blank" rel="noreferrer" className="inline-flex h-11 items-center gap-2 rounded-xl border border-slate-300 px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50" data-testid="site-open"><ExternalLink className="h-4 w-4" />Apri sito</a>
            <Btn variant="ghost" onClick={() => window.confirm("Sospendere la pubblicazione? Il sito non sarà più raggiungibile finché non lo riattivi. I contenuti restano salvati.") && state("sospendi", "Pubblicazione sospesa")} disabled={busy} data-testid="site-suspend"><PauseCircle className="h-4 w-4" />Sospendi</Btn></>}
          {["sospeso", "archiviato"].includes(v.stato) && <Btn variant="ghost" onClick={() => state("riattiva", "Sito di nuovo online")} disabled={busy} data-testid="site-resume">Riattiva</Btn>}
        </span>
      </div>
      <div className="inline-flex flex-wrap gap-1 rounded-xl bg-slate-100 p-1" role="tablist">{TABS.map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={`rounded-lg px-3 py-1.5 text-sm font-semibold ${tab === k ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-800"}`} data-testid={`site-tab-${k}`}>{l}</button>)}</div>
      {tab === "grafica" && <Graphics c={c} set={set} />}
      {tab === "contenuti" && <Sections c={c} set={set} />}
      {tab === "sponsor" && <Sponsors c={c} set={set} crm={v.crm_sponsor || []} />}
      {tab === "impostazioni" && <>
        <Card title="Indirizzo del sito" testid="site-address">
          {!v.org_slug && <p className="mb-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900" data-testid="site-need-org-slug">Prima scegli l'indirizzo della tua organizzazione in <a href="/race/impostazioni" className="font-bold underline">Impostazioni → Identità digitale</a>.</p>}
          <div className="flex items-center rounded-xl border border-slate-300 bg-white"><span className="shrink-0 pl-3 font-mono text-sm text-slate-500">{v.base_url.replace(/^https?:\/\//, "")}/{v.org_slug || "organizzazione"}/</span><input value={slug} onChange={(e) => { setSlug(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, "")); setDirty(true); }} placeholder="christmasrun2027" aria-label="Indirizzo del sito" className="h-11 min-w-0 flex-1 rounded-r-xl bg-transparent px-1 font-mono text-sm outline-none" data-testid="site-slug" /></div>
          <p className="mt-1 text-xs text-slate-500">Se lo cambi dopo la pubblicazione, il vecchio indirizzo continuerà a funzionare e porterà al nuovo.</p>
          <div className="mt-4 flex flex-wrap gap-2"><Btn variant="ghost" onClick={() => window.confirm("Archiviare il sito? Resta visibile come edizione conclusa, con le iscrizioni chiuse.") && state("archivia", "Sito archiviato")} disabled={busy || !v.ha_pubblicato} data-testid="site-archive">Archivia (edizione conclusa)</Btn></div>
        </Card>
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

const IDF = [["nome_pubblico", "Nome pubblico", T], ["descrizione", "Presentazione", A], ["logo_url", "Logo", I], ["cover_url", "Immagine di copertina", I], ["favicon_url", "Favicon", I], ["email", "Email pubblica", T], ["telefono", "Telefono", T], ["indirizzo", "Indirizzo", T], ["sito_web", "Sito web esterno", T], ["facebook", "Facebook (link)", T], ["instagram", "Instagram (link)", T], ["youtube", "YouTube (link)", T], ["tiktok", "TikTok (link)", T], ["privacy_url", "Link all'informativa privacy", T], ["dati_legali", "Dati legali (ragione sociale, P. IVA…)", A], ["dominio", "Dominio istituzionale (facoltativo)", T]];
export function IdentityCard() {
  const navigate = useNavigate();
  const [d, setD] = useState(null); const [busy, setBusy] = useState(false); const [orig, setOrig] = useState(null); const [vecchio, setVecchio] = useState("reindirizza");
  useEffect(() => { api.get("/race/identity").then(({ data }) => { setD(data); setOrig(data.slug || null); }).catch(fail); }, []);
  if (!d) return null;
  const set = (k, v) => setD((o) => ({ ...o, [k]: v }));
  const save = async () => { setBusy(true); try { const { data } = await api.put("/race/identity", { slug: d.slug || "", home_attiva: d.home_attiva, dati: d, vecchio }); setD(data); setOrig(data.slug || null); setVecchio("reindirizza"); toast.success("Identità digitale salvata"); const moved = data.slug && !window.location.pathname.startsWith(`/${data.slug}`); patchRaceStatus({ slug: data.slug || null, home_attiva: data.home_attiva }); if (moved) navigate(rp("impostazioni"), { replace: true }); } catch (e) { fail(e); } setBusy(false); };
  const url = d.slug ? `${d.base_url}/${d.slug}` : null;
  return (
    <Card title="Identità digitale" subtitle="Il tuo spazio web: indirizzo, logo, colori e contatti usati dalla homepage e dai siti dei tuoi eventi." testid="identity-card">
      <Field label="Indirizzo della tua organizzazione" hint="Lettere minuscole, numeri e trattini. Se lo cambi, il vecchio indirizzo porterà al nuovo."><div className="flex max-w-xl items-center rounded-xl border border-slate-300 bg-white"><span className="shrink-0 pl-3 font-mono text-sm text-slate-500">{d.base_url.replace(/^https?:\/\//, "")}/</span><input value={d.slug || ""} onChange={(e) => set("slug", e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, ""))} placeholder="nome-organizzazione" className="h-11 min-w-0 flex-1 rounded-r-xl bg-transparent px-1 font-mono text-sm outline-none" data-testid="identity-slug" /></div></Field>
      {orig && d.slug && d.slug !== orig && <fieldset className="mt-3 max-w-xl rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900" data-testid="identity-old-choice"><legend className="px-1 font-semibold">Cosa fare del vecchio indirizzo «{orig}»?</legend>
        {[["reindirizza", "Mantienilo come reindirizzamento (consigliato)", "I collegamenti già distribuiti continuano a funzionare e portano al nuovo indirizzo."], ["libera", "Chiedi di liberarlo", "La liberazione deve essere autorizzata dall'assistenza CRMEvent. Fino ad allora resta un reindirizzamento; dopo, i vecchi collegamenti potrebbero non funzionare più o portare a un'altra organizzazione."]].map(([k, l, h]) => (
          <label key={k} className="mt-2 flex cursor-pointer items-start gap-2"><input type="radio" name="vecchio-indirizzo" checked={vecchio === k} onChange={() => setVecchio(k)} className="mt-1 accent-[#ff5a3c]" data-testid={`identity-old-${k}`} /><span><b>{l}</b><span className="block text-xs">{h}</span></span></label>))}</fieldset>}
      {d.precedenti?.length > 0 && <p className="mt-2 text-xs text-slate-500" data-testid="identity-previous">Indirizzi precedenti che portano qui: {d.precedenti.map((p) => `/${p.old}${p.richiesta_liberazione ? " (liberazione richiesta)" : ""}`).join(", ")}</p>}
      <div className="mt-4 flex flex-wrap items-center gap-4"><Toggle checked={d.home_attiva} onChange={(v) => set("home_attiva", v)} label="Homepage pubblica dell'organizzazione attiva" testid="identity-home" />{url && d.home_attiva && <a href={`/${d.slug}?vista=pubblica`} target="_blank" rel="noreferrer" className="text-sm font-semibold underline" data-testid="identity-open">Apri {url.replace(/^https?:\/\//, "")}</a>}</div>
      <div className="mt-5 grid gap-4 sm:grid-cols-2">{IDF.map(([k, l, t]) => <Field key={k} label={l} className={t === A ? "sm:col-span-2" : ""}><Input type={t} value={d[k]} onChange={(v) => set(k, v)} testid={`identity-${k}`} /></Field>)}
        <div className="flex gap-4">{[["colore", "Colore principale"], ["colore2", "Colore secondario"]].map(([k, l]) => <label key={k} className="text-sm font-semibold text-slate-700">{l}<input type="color" value={d[k]} onChange={(e) => set(k, e.target.value)} className="mt-1.5 block h-11 w-16 cursor-pointer rounded-lg border border-slate-300" data-testid={`identity-${k}`} /></label>)}</div></div>
      {d.dominio && url && <p className="mt-4 rounded-lg bg-slate-50 p-3 text-sm text-slate-600">Per collegare <b>{d.dominio}</b>: nel pannello del tuo dominio imposta un reindirizzamento (redirect 301) verso <b className="font-mono">{url}</b>.</p>}
      <Btn className="mt-5" onClick={save} disabled={busy} data-testid="identity-save">Salva identità digitale</Btn>
    </Card>);
}

// Procedura guidata: l'organizzazione sceglie il proprio indirizzo prima di entrare nello spazio Event Race.
export function IdentitySetup() {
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
  const save = async () => { setBusy(true); try { const { data } = await api.put("/race/identity", { slug, dati: { nome_pubblico: d.nome } }); patchRaceStatus({ slug: data.slug, home_attiva: data.home_attiva }); toast.success("Indirizzo creato"); navigate(rp(), { replace: true }); } catch (e) { fail(e); setBusy(false); } };
  return (
    <div className="mx-auto max-w-xl" data-testid="identity-setup">
      <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#ff5a3c]">Primo passo</p>
      <h1 className="mt-2 font-display text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">Scegli l'indirizzo della tua organizzazione</h1>
      <p className="mt-2 text-sm text-slate-600">È l'indirizzo del tuo spazio Event Race e della tua pagina pubblica. Potrai cambiarlo in seguito dalle Impostazioni: il vecchio indirizzo porterà al nuovo.</p>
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
