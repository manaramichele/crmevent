// Event Web — gestione CMS: siti, pagine, menu, grafica, libreria, news, richieste e editor visuale a tre colonne.
import { createElement, useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { ArrowDown, ArrowLeft, ArrowUp, Copy, Eye, EyeOff, GripVertical, Plus, Redo2, Save, Search, Star, Trash2, Undo2, Upload, X } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { wp } from "@/lib/race";
import { Card, Btn, inputCls } from "@/components/race/ui";
import { PreviewModal } from "@/components/race/Preview";
import { CATS, DEFS, newBlock, Block, img, anchorOf } from "@/components/cms/blocks";
import { CmsSite, FONTS, TEMPLATES, themeOf } from "@/components/cms/Site";

export const err = (e) => toast.error(formatApiError(e.response?.data?.detail) || "Operazione non riuscita");
export const Lab = ({ l, children }) => <label className="block text-xs font-semibold text-slate-600">{l}<div className="mt-1">{children}</div></label>;
export const sel = `${inputCls} !h-10`;

// ---------------- libreria multimediale (pagina e finestra di scelta) ----------------
export function Media({ pick, tipo, onClose }) {
  const [d, setD] = useState(null), [q, setQ] = useState(""), [cart, setCart] = useState(null), [busy, setBusy] = useState(false), inp = useRef();
  const load = useCallback(() => api.get("/web/cms/media", { params: { q, cartella: cart ?? undefined, tipo: tipo || undefined } }).then(({ data }) => setD(data)).catch(err), [q, cart, tipo]);
  useEffect(() => { load(); }, [load]);
  const up = async (files) => { setBusy(true); for (const f of files) { const fd = new FormData(); fd.append("file", f); fd.append("cartella", cart || ""); try { await api.post("/web/cms/media", fd); } catch (e) { err(e); } } setBusy(false); load(); };
  const edit = async (m, k, label) => { const v = window.prompt(label, m[k] || ""); if (v !== null) { await api.put(`/web/cms/media/${m.id}`, { [k]: v }).catch(err); load(); } };
  const del = async (m, forza) => { try { await api.delete(`/web/cms/media/${m.id}`, { params: { forza } }); load(); } catch (e) { if (e.response?.status === 409 && window.confirm(`${e.response.data.detail}\n\nEliminare comunque?`)) del(m, true); else if (e.response?.status !== 409) err(e); } };
  const link = async () => { const url = window.prompt("Collegamento YouTube o Vimeo"); if (url) { await api.post("/web/cms/media/link", { url, nome: "Video", cartella: cart || "" }).catch(err); load(); } };
  const body = <div data-testid="cms-media" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); up([...e.dataTransfer.files]); }}>
    <div className="mb-4 flex flex-wrap items-center gap-2"><div className="relative"><Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" /><input className={`${sel} !pl-9`} placeholder="Cerca per nome" value={q} onChange={(e) => setQ(e.target.value)} data-testid="cms-media-search" /></div>
      <select className={`${sel} !w-auto`} value={cart ?? "__all"} onChange={(e) => setCart(e.target.value === "__all" ? null : e.target.value)} aria-label="Cartella"><option value="__all">Tutte le cartelle</option><option value="">Senza cartella</option>{d?.cartelle.map((c) => <option key={c}>{c}</option>)}</select>
      <Btn variant="ghost" onClick={() => { const n = window.prompt("Nome della nuova cartella (anche con sottocartelle: Evento/Foto)"); if (n) setCart(n.trim()); }}>Nuova cartella</Btn><Btn variant="ghost" onClick={link}>Video YouTube/Vimeo</Btn>
      <input ref={inp} type="file" multiple hidden onChange={(e) => up([...e.target.files])} data-testid="cms-media-input" /><Btn onClick={() => inp.current.click()} disabled={busy} data-testid="cms-media-upload"><Upload className="h-4 w-4" />{busy ? "Caricamento…" : "Carica file"}</Btn>
      {d && <span className="ml-auto text-xs text-slate-500" data-testid="cms-media-space">{d.spazio.n} file · {(d.spazio.size / 1048576).toFixed(1)} MB</span>}</div>
    <p className="mb-3 text-xs text-slate-500">Trascina qui i file per caricarli. Le immagini vengono compresse e convertite in WebP.</p>
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">{d?.items.map((m) => <div key={m.id} className="group overflow-hidden rounded-xl border border-slate-200 bg-white" data-testid={`cms-media-item-${m.id}`}>
      <button type="button" className="block aspect-square w-full bg-slate-100" onClick={() => pick?.(m)} aria-label={pick ? `Usa ${m.nome}` : m.nome}>{m.tipo === "immagine" ? <img src={m.url} alt={m.alt} loading="lazy" className="h-full w-full object-cover" /> : <span className="grid h-full place-items-center text-xs font-bold uppercase text-slate-500">{m.ext || m.tipo}</span>}</button>
      <div className="p-2"><div className="truncate text-xs font-semibold">{m.nome}</div><div className="mt-1 flex gap-2 text-[11px] text-slate-500"><button type="button" className="underline" onClick={() => edit(m, "nome", "Nome del file")}>Rinomina</button><button type="button" className="underline" onClick={() => edit(m, "alt", "Testo alternativo")}>Alt</button><button type="button" className="underline" onClick={() => edit(m, "cartella", "Cartella")}>Sposta</button><button type="button" className="text-red-600 underline" onClick={() => del(m)}>Elimina</button></div></div></div>)}</div>
    {d && !d.items.length && <p className="py-10 text-center text-sm text-slate-500">Nessun file in questa cartella.</p>}</div>;
  return pick ? <div className="fixed inset-0 z-[70] grid place-items-center bg-black/50 p-4" role="dialog" aria-label="Libreria multimediale"><div className="max-h-[88vh] w-full max-w-5xl overflow-y-auto rounded-2xl bg-white p-5"><div className="mb-3 flex items-center justify-between"><h3 className="text-lg font-bold">Scegli dalla libreria</h3><button type="button" onClick={onClose} aria-label="Chiudi"><X className="h-5 w-5" /></button></div>{body}</div></div> : body;
}

// ---------------- campi generati dalla definizione del blocco ----------------
export function Fields({ defs, v, set, sections }) {
  const [pk, setPk] = useState(null);
  const one = ([k, l, t, o]) => { const val = v[k];
    if (t === "a") return <textarea rows={4} className={`${inputCls} !h-auto py-2`} value={val || ""} onChange={(e) => set(k, e.target.value)} />;
    if (t === "sez") { const list = sections || [], cur = val || list.find((b) => b.id === anchorOf(list.map((b) => ({ id: b.id, tipo: b.tipo, dati: { titolo: b.titolo }, stile: { ancora: b.id } })), "", v.btn_ancora))?.id || "";
      return <select className={sel} value={cur} onChange={(e) => set(k, e.target.value)} data-testid="cms-field-section"><option value="">Scegli la sezione…</option>{list.map((b) => <option key={b.id} value={b.id}>{b.nome}</option>)}</select>; }
    if (t === "bool") return <input type="checkbox" className="h-4 w-4" checked={!!val} onChange={(e) => set(k, e.target.checked)} />;
    if (t === "sel") return <select className={sel} value={val ?? ""} onChange={(e) => set(k, e.target.value)}>{o.map(([a, b]) => <option key={a} value={a}>{b}</option>)}</select>;
    if (t === "img" || t === "file" || t === "video") return <div className="flex items-center gap-2">{t === "img" && val && <img src={img(val)} alt="" className="h-10 w-14 rounded object-cover" />}<input className={sel} value={val || ""} placeholder={t === "video" ? "https://youtube.com/…" : ""} onChange={(e) => set(k, e.target.value)} /><Btn variant="ghost" onClick={() => setPk({ k, tipo: t === "img" ? "immagine" : "" })}>Libreria</Btn></div>;
    if (t === "imgs") return <div><div className="flex flex-wrap gap-2">{(val || []).map((u, i) => <span key={u + i} className="relative"><img src={img(u)} alt="" className="h-14 w-20 rounded object-cover" /><button type="button" aria-label="Rimuovi" className="absolute -right-1 -top-1 rounded-full bg-white shadow" onClick={() => set(k, val.filter((_, j) => j !== i))}><X className="h-4 w-4" /></button></span>)}</div><Btn variant="ghost" onClick={() => setPk({ k, tipo: "immagine", multi: true })}><Plus className="h-4 w-4" />Aggiungi</Btn></div>;
    if (t === "list") return <div className="space-y-2">{(val || []).map((it, i) => <div key={i} className="rounded-lg border border-slate-200 p-2"><div className="mb-1 flex justify-end gap-1">{i > 0 && <button type="button" aria-label="Su" onClick={() => { const n = [...val]; [n[i - 1], n[i]] = [n[i], n[i - 1]]; set(k, n); }}><ArrowUp className="h-4 w-4" /></button>}<button type="button" aria-label="Elimina voce" onClick={() => set(k, val.filter((_, j) => j !== i))}><Trash2 className="h-4 w-4 text-red-600" /></button></div>{createElement(Fields, { defs: o, v: it, sections, set: (kk, vv) => set(k, val.map((x, j) => (j === i ? { ...x, [kk]: vv } : x))) })}</div>)}<Btn variant="ghost" onClick={() => set(k, [...(val || []), {}])}><Plus className="h-4 w-4" />Aggiungi</Btn></div>;
    return <input type={t === "date" ? "date" : t === "dt" ? "datetime-local" : t === "color" ? "color" : t === "num" ? "number" : "text"} className={t === "color" ? "h-10 w-16" : sel} value={val ?? ""} onChange={(e) => set(k, e.target.value)} />; };
  return <div className="space-y-3">{defs.filter((f) => !f[4] || f[4](v)).map((f) => <Lab key={f[0]} l={f[1]}>{one(f)}</Lab>)}{pk && <Media tipo={pk.tipo} onClose={() => setPk(null)} pick={(m) => { set(pk.k, pk.multi ? [...(v[pk.k] || []), m.url] : m.url); if (!pk.multi) setPk(null); else toast.success("Aggiunta"); }} />}</div>;
}
export const STILE = [["sfondo", "Sfondo", "sel", [["", "Automatico (alternato)"], ["chiaro", "Bianco"], ["grigio", "Grigio chiaro"], ["scuro", "Colore secondario"], ["primario", "Colore primario"], ["nero", "Nero"], ["personalizzato", "Personalizzato"]]], ["sfondo_colore", "Colore di sfondo personalizzato", "color"], ["testo_colore", "Colore del testo personalizzato", "color"], ["sfondo_url", "Immagine di sfondo", "img"],
  ["padding", "Spaziatura", "sel", [["", "Media"], ["nessuno", "Nessuna"], ["s", "Piccola"], ["l", "Grande"]]], ["allinea", "Allineamento", "sel", [["", "Sinistra"], ["centro", "Centro"], ["destra", "Destra"]]], ["testo_scala", "Dimensione dei testi", "sel", [["", "Normale"], ["0.9", "Piccola"], ["1.15", "Grande"]]], ["ancora", "Nome della sezione (per i link del menu)", "t"],
  ["nascosto", "Nascondi il blocco", "bool"], ["no_mobile", "Nascondi su smartphone", "bool"], ["no_tablet", "Nascondi su tablet", "bool"], ["no_desktop", "Nascondi su computer", "bool"]];

