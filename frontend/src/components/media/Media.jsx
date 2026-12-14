// Libreria multimediale unica dell'organizzazione (Event Web + Event Race): pagina, finestra di scelta e campo immagine condiviso.
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Images, Search, Trash2, Upload, X } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { Btn, inputCls } from "@/components/race/ui";

const err = (e) => toast.error(formatApiError(e.response?.data?.detail) || "Operazione non riuscita");
const sel = `${inputCls} !h-10`;
const BK = process.env.REACT_APP_BACKEND_URL;
const src = (u) => (u && u.startsWith("/api") ? BK + u : u || "");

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

// Campo immagine usato in tutte le schermate: scegli dalla libreria, carica (finisce in libreria), rimuovi.
export function ImagePicker({ value, onChange, testid = "image", noun = "immagine", cartella = "" }) {
  const [open, setOpen] = useState(false), [busy, setBusy] = useState(false), inp = useRef();
  const up = async (f) => { if (!f) return; if (!/\.(png|jpe?g|webp|gif|svg)$/i.test(f.name)) return toast.error("Formato non supportato: usa PNG, JPG, WebP, GIF o SVG");
    setBusy(true); try { const fd = new FormData(); fd.append("file", f); fd.append("cartella", cartella); fd.append("conserva", "1"); const { data } = await api.post("/web/cms/media", fd); onChange(data.url); toast.success(noun === "logo" ? "Logo caricato e salvato in libreria" : "Immagine caricata e salvata in libreria"); } catch (e) { err(e); } finally { setBusy(false); } };
  return <div className="flex items-center gap-3" data-testid={testid}>
    <div className={`grid h-16 w-28 shrink-0 place-items-center overflow-hidden rounded-lg border bg-white ${value ? "border-slate-200" : "border-dashed border-slate-300 bg-slate-50 text-[11px] text-slate-400"}`}>{value ? <img src={src(value)} alt="" className="max-h-full max-w-full object-contain" data-testid={`${testid}-preview`} /> : noun === "logo" ? "Nessun logo" : "Nessuna immagine"}</div>
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-xs font-semibold">
      <button type="button" className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-slate-700 hover:bg-slate-50" onClick={() => setOpen(true)} data-testid={`${testid}-library`}><Images className="h-3.5 w-3.5" />Seleziona dalla libreria</button>
      <button type="button" disabled={busy} className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-slate-700 hover:bg-slate-50 disabled:opacity-60" onClick={() => inp.current.click()} data-testid={`${testid}-upload`}><Upload className="h-3.5 w-3.5" />{busy ? "Caricamento…" : "Carica nuova"}</button>
      {value && <button type="button" className="inline-flex items-center gap-1 text-red-600 hover:underline" onClick={() => onChange("")} data-testid={`${testid}-remove`}><Trash2 className="h-3.5 w-3.5" />Rimuovi</button>}
      <input ref={inp} type="file" accept="image/png,image/jpeg,image/webp,image/gif,image/svg+xml" hidden onChange={(e) => { up(e.target.files?.[0]); e.target.value = ""; }} data-testid={`${testid}-input`} /></div>
    {open && <Media tipo="immagine" onClose={() => setOpen(false)} pick={(m) => { onChange(m.url); setOpen(false); }} />}</div>;
}
export const ImageUpload = ImagePicker;
