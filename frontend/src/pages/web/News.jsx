// News condivise tra Event Web ed Event Race: un'unica gestione, aperta dal menu di entrambi i moduli.
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Plus, Star, Pencil, Trash2, Archive, Send, X, Globe, Flag } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { Card, Btn, inputCls } from "@/components/race/ui";
import { ImagePicker } from "@/components/media/Media";
import { RichEditor } from "@/components/cms/rich";

const fail = (e) => toast.error(formatApiError(e.response?.data?.detail) || "Operazione non riuscita", { duration: 8000 });
const STATI = { bozza: ["Bozza", "bg-slate-100 text-slate-700"], programmata: ["Programmata", "bg-amber-100 text-amber-800"], pubblicata: ["Pubblicata", "bg-emerald-100 text-emerald-800"], archiviata: ["Archiviata", "bg-slate-200 text-slate-500"] };
const WEB = [["home_org", "Homepage dell'organizzazione"], ["home_evento", "Homepage dell'evento"], ["pagina_news", "Pagina News"], ["blocchi", "Blocchi News del Website builder"]];
const RACE = [["evento", "Pagina pubblica dell'evento"], ["iscrizioni", "Pagina delle iscrizioni"], ["area", "Area riservata del partecipante"]];
const now = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 16); };
const EMPTY = () => ({ titolo: "", sottotitolo: "", cover_url: "", contenuto: "", immagini: [], data: now(), stato: "bozza", race_id: "", categoria: "", evidenza: false, seo: { titolo: "", descrizione: "" }, web: true, race: false, web_dove: WEB.map((x) => x[0]), race_dove: RACE.map((x) => x[0]) });
const when = (s) => { try { return new Date(s).toLocaleString("it-IT", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }); } catch { return s; } };
const F = ({ l, hint, children, className = "" }) => <label className={`block text-sm font-semibold text-slate-700 ${className}`}>{l}<div className="mt-1.5 font-normal">{children}</div>{hint && <p className="mt-1 text-xs font-normal text-slate-500">{hint}</p>}</label>;
const sel = `${inputCls} !h-10 !w-auto`;

function Dest({ on, setOn, label, icon: Ic, opts, val, setVal, k }) {
  return <div className={`rounded-xl border p-4 ${on ? "border-slate-900" : "border-slate-200"}`}>
    <label className="flex cursor-pointer items-center gap-2 font-bold text-slate-900"><input type="checkbox" className="h-4 w-4" checked={on} onChange={(e) => setOn(e.target.checked)} data-testid={`news-f-${k}`} /><Ic className="h-4 w-4" />{label}</label>
    {on && <div className="mt-3 space-y-2 pl-6">{opts.map(([o, l]) => <label key={o} className="flex cursor-pointer items-center gap-2 text-sm text-slate-700"><input type="checkbox" className="h-4 w-4" checked={val.includes(o)} onChange={(e) => setVal(e.target.checked ? [...val, o] : val.filter((x) => x !== o))} data-testid={`news-f-${k}-${o}`} />{l}</label>)}</div>}</div>;
}

function Editor({ news, eventi, onClose, onSaved }) {
  const [v, setV] = useState({ ...EMPTY(), ...news, race_id: news.race_id || "", seo: { titolo: "", descrizione: "", ...(news.seo || {}) } }), [busy, setBusy] = useState(false), set = (k, x) => setV((p) => ({ ...p, [k]: x }));
  const future = v.data > now();
  const save = async (stato) => { if (!v.titolo.trim()) return toast.error("Inserisci il titolo della notizia"); if (!v.web && !v.race && stato !== "bozza") return toast.error("Scegli almeno una destinazione: Event Web o Event Race");
    setBusy(true); try { const body = { ...v, stato: stato || v.stato, race_id: v.race_id || null }; const { data } = v.id ? await api.put(`/site-news/${v.id}`, body) : await api.post("/site-news", body); toast.success(data.stato === "programmata" ? `News programmata per ${when(data.data)}` : data.stato === "pubblicata" ? "News pubblicata" : "News salvata"); onSaved(); } catch (e) { fail(e); } finally { setBusy(false); } };
  return <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/50 p-0 sm:p-6" role="dialog" aria-modal="true" aria-label={v.id ? "Modifica news" : "Nuova news"} data-testid="news-editor">
    <div className="mx-auto max-w-4xl bg-white shadow-2xl sm:rounded-2xl">
      <div className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-slate-200 bg-white px-5 py-3 sm:rounded-t-2xl"><h2 className="font-display text-lg font-extrabold text-slate-900">{v.id ? "Modifica news" : "Nuova news"}</h2>
        <div className="flex items-center gap-2"><Btn variant="ghost" disabled={busy} onClick={() => save("bozza")} data-testid="news-save-draft">Salva bozza</Btn><Btn disabled={busy} onClick={() => save("pubblicata")} data-testid="news-publish"><Send className="h-4 w-4" />{future ? "Programma" : "Pubblica"}</Btn><button type="button" onClick={onClose} aria-label="Chiudi" className="grid h-9 w-9 place-items-center rounded-lg hover:bg-slate-100" data-testid="news-close"><X className="h-5 w-5" /></button></div></div>
      <div className="grid gap-5 p-5 sm:grid-cols-2">
        <F l="Titolo" className="sm:col-span-2"><input className={inputCls} maxLength={200} value={v.titolo} onChange={(e) => set("titolo", e.target.value)} data-testid="news-f-titolo" /></F>
        <F l="Sottotitolo" className="sm:col-span-2"><input className={inputCls} maxLength={300} value={v.sottotitolo} onChange={(e) => set("sottotitolo", e.target.value)} data-testid="news-f-sottotitolo" /></F>
        <F l="Immagine di copertina" className="sm:col-span-2"><ImagePicker value={v.cover_url} onChange={(u) => set("cover_url", u)} testid="news-f-cover" cartella="News" /></F>
        <div className="sm:col-span-2"><div className="mb-1.5 text-sm font-semibold text-slate-700">Contenuto</div><RichEditor value={v.contenuto} onChange={(x) => set("contenuto", x)} testid="news-f-contenuto" md rows={10} /></div>
        <div className="sm:col-span-2"><div className="mb-1.5 text-sm font-semibold text-slate-700">Immagini aggiuntive</div><div className="space-y-2">{v.immagini.map((u, i) => <ImagePicker key={i} value={u} onChange={(n) => set("immagini", n ? v.immagini.map((x, j) => (j === i ? n : x)) : v.immagini.filter((_, j) => j !== i))} testid={`news-f-img-${i}`} cartella="News" />)}</div>
          <button type="button" className="mt-2 text-sm font-semibold text-slate-600 underline" onClick={() => set("immagini", [...v.immagini, ""])} data-testid="news-f-img-add">+ Aggiungi un'immagine</button></div>
        <F l="Data di pubblicazione" hint={future ? "Data futura: la notizia verrà pubblicata automaticamente a quell'ora." : "Con una data futura la pubblicazione viene programmata."}><input type="datetime-local" className={inputCls} value={v.data} onChange={(e) => set("data", e.target.value)} data-testid="news-f-data" /></F>
        <F l="Stato"><select className={inputCls} value={v.stato} onChange={(e) => set("stato", e.target.value)} data-testid="news-f-stato">{Object.entries(STATI).map(([k, [l]]) => <option key={k} value={k}>{l}</option>)}</select></F>
        <F l="Organizzazione o evento associato"><select className={inputCls} value={v.race_id} onChange={(e) => set("race_id", e.target.value)} data-testid="news-f-evento"><option value="">Organizzazione (notizia generale)</option>{eventi.map((e) => <option key={e.id} value={e.id}>{e.nome}</option>)}</select></F>
        <F l="Categoria"><input className={inputCls} maxLength={60} placeholder="Es. Iscrizioni, Percorsi, Volontari" value={v.categoria} onChange={(e) => set("categoria", e.target.value)} data-testid="news-f-categoria" /></F>
        <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-slate-700 sm:col-span-2"><input type="checkbox" className="h-4 w-4" checked={v.evidenza} onChange={(e) => set("evidenza", e.target.checked)} data-testid="news-f-evidenza" /><Star className="h-4 w-4 text-amber-500" />Notizia in evidenza (mostrata per prima)</label>
        <div className="sm:col-span-2"><div className="mb-2 text-sm font-semibold text-slate-700">Dove pubblicare</div><div className="grid gap-3 sm:grid-cols-2">
          <Dest k="web" on={v.web} setOn={(x) => set("web", x)} label="Event Web" icon={Globe} opts={WEB} val={v.web_dove} setVal={(x) => set("web_dove", x)} />
          <Dest k="race" on={v.race} setOn={(x) => set("race", x)} label="Event Race" icon={Flag} opts={RACE} val={v.race_dove} setVal={(x) => set("race_dove", x)} /></div>
          <p className="mt-2 text-xs text-slate-500">Pubblicare una notizia non invia email. Ogni modifica si aggiorna da sola in tutte le destinazioni scelte.</p></div>
        <F l="Titolo per Google (facoltativo)"><input className={inputCls} maxLength={70} value={v.seo.titolo} onChange={(e) => set("seo", { ...v.seo, titolo: e.target.value })} data-testid="news-f-seo-titolo" /></F>
        <F l="Descrizione per Google (facoltativa)"><input className={inputCls} maxLength={170} value={v.seo.descrizione} onChange={(e) => set("seo", { ...v.seo, descrizione: e.target.value })} data-testid="news-f-seo-descrizione" /></F>
      </div></div></div>;
}

export default function NewsAdmin() {
  const [d, setD] = useState(null), [f, setF] = useState({ race_id: "", stato: "", destinazione: "" }), [ed, setEd] = useState(null);
  const load = useCallback(() => api.get("/site-news", { params: Object.fromEntries(Object.entries(f).filter(([, v]) => v)) }).then(({ data }) => setD(data)).catch(fail), [f]);
  useEffect(() => { load(); }, [load]);
  const ev = Object.fromEntries((d?.eventi || []).map((e) => [e.id, e.nome]));
  const put = async (n, stato, msg) => { try { await api.put(`/site-news/${n.id}`, { ...n, stato, ...(stato === "pubblicata" && n.stato === "archiviata" ? {} : {}) }); toast.success(msg); load(); } catch (e) { fail(e); } };
  const del = async (n) => { if (!window.confirm(`Eliminare la notizia «${n.titolo}»? Sparirà da tutte le destinazioni.`)) return; try { await api.delete(`/site-news/${n.id}`); toast.success("News eliminata"); load(); } catch (e) { fail(e); } };
  const flt = (k, label, opts) => <select className={sel} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} aria-label={label} data-testid={`news-filter-${k}`}>{opts.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>;
  return <div data-testid="news-admin">
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3"><div><h1 className="font-display text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">News</h1><p className="mt-1 text-sm text-slate-500">Un'unica raccolta di notizie per Event Web ed Event Race: scegli per ognuna dove pubblicarla.</p></div><Btn onClick={() => setEd(EMPTY())} data-testid="news-new"><Plus className="h-4 w-4" />Nuova news</Btn></div>
    <div className="mb-4 flex flex-wrap gap-2">{flt("race_id", "Evento", [["", "Tutti gli eventi"], ["org", "Solo organizzazione"], ...(d?.eventi || []).map((e) => [e.id, e.nome])])}{flt("stato", "Stato", [["", "Tutti gli stati"], ...Object.entries(STATI).map(([k, [l]]) => [k, l])])}{flt("destinazione", "Destinazione", [["", "Tutte le destinazioni"], ["web", "Event Web"], ["race", "Event Race"]])}</div>
    <Card>{!d ? <div className="h-24 animate-pulse rounded-xl bg-slate-100" /> : d.news.length === 0 ? <p className="py-6 text-center text-sm text-slate-500" data-testid="news-empty">Nessuna notizia con questi filtri.</p> : <ul className="divide-y divide-slate-100" data-testid="news-list">{d.news.map((n) => <li key={n.id} className="flex flex-col gap-3 py-4 sm:flex-row sm:items-center" data-testid={`news-row-${n.id}`}>
      <div className="h-20 w-full shrink-0 overflow-hidden rounded-xl bg-slate-100 sm:w-32">{n.cover_url && <img src={n.cover_url} alt="" loading="lazy" className="h-full w-full object-cover" />}</div>
      <div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><span className={`rounded-full px-2 py-0.5 text-xs font-bold ${STATI[n.stato][1]}`} data-testid={`news-state-${n.id}`}>{STATI[n.stato][0]}</span>{n.evidenza && <Star className="h-4 w-4 fill-amber-400 text-amber-500" aria-label="In evidenza" />}{n.categoria && <span className="text-xs font-semibold uppercase tracking-wide text-slate-400">{n.categoria}</span>}</div>
        <h3 className="mt-1 truncate font-bold text-slate-900">{n.titolo}</h3><p className="text-xs text-slate-500">{when(n.data)} · {n.race_id ? ev[n.race_id] || "Evento" : "Organizzazione"}</p>
        <div className="mt-1.5 flex flex-wrap gap-1.5 text-[11px] font-bold">{n.web && <span className="inline-flex items-center gap-1 rounded-full bg-cyan-50 px-2 py-0.5 text-cyan-800"><Globe className="h-3 w-3" />Event Web</span>}{n.race && <span className="inline-flex items-center gap-1 rounded-full bg-orange-50 px-2 py-0.5 text-orange-800"><Flag className="h-3 w-3" />Event Race</span>}{!n.web && !n.race && <span className="text-slate-400">Nessuna destinazione</span>}</div></div>
      <div className="flex shrink-0 flex-wrap gap-1.5"><Btn variant="ghost" onClick={() => setEd(n)} data-testid={`news-edit-${n.id}`}><Pencil className="h-4 w-4" />Modifica</Btn>
        {n.stato === "bozza" || n.stato === "archiviata" ? <Btn variant="ghost" onClick={() => put(n, "pubblicata", "News pubblicata")} data-testid={`news-pub-${n.id}`}><Send className="h-4 w-4" />Pubblica</Btn> : <Btn variant="ghost" onClick={() => put(n, "archiviata", "News archiviata")} data-testid={`news-archive-${n.id}`}><Archive className="h-4 w-4" />Archivia</Btn>}
        <button type="button" onClick={() => del(n)} aria-label={`Elimina ${n.titolo}`} className="grid h-10 w-10 place-items-center rounded-lg text-red-600 hover:bg-red-50" data-testid={`news-delete-${n.id}`}><Trash2 className="h-4 w-4" /></button></div></li>)}</ul>}</Card>
    {ed && <Editor news={ed} eventi={d?.eventi || []} onClose={() => setEd(null)} onSaved={() => { setEd(null); load(); }} />}</div>;
}
