// Event Web — gestione CMS: siti, pagine, menu, grafica, libreria, news, richieste e editor visuale a tre colonne.
import { RichEditor } from "@/components/cms/rich";
import { createElement, useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { ArrowDown, ArrowLeft, ArrowUp, Copy, Eye, EyeOff, GripVertical, Plus, Redo2, Save, Search, Star, Trash2, Undo2, Upload, X } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { wp } from "@/lib/race";
import { Card, Btn, inputCls } from "@/components/race/ui";
import { PreviewModal } from "@/components/race/Preview";
import { CATS, DEFS, newBlock, Block, img, anchorOf } from "@/components/cms/blocks";
import { Media, ImagePicker } from "@/components/media/Media";
export { Media };
import { CmsSite, FONTS, TEMPLATES, themeOf } from "@/components/cms/Site";

export const err = (e) => toast.error(formatApiError(e.response?.data?.detail) || "Operazione non riuscita");
export const Lab = ({ l, children }) => <label className="block text-xs font-semibold text-slate-600">{l}<div className="mt-1">{children}</div></label>;
export const sel = `${inputCls} !h-10`;

// ---------------- campi generati dalla definizione del blocco ----------------
export function Fields({ defs, v, set, sections }) {
  const [pk, setPk] = useState(null);
  const one = ([k, l, t, o]) => { const val = v[k];
    if (t === "a") return <RichEditor value={val || ""} onChange={(h) => set(k, h)} rows={4} compact testid={`cms-rich-${k}`} />;
    if (t === "sez") { const list = sections || [], cur = val || list.find((b) => b.id === anchorOf(list.map((b) => ({ id: b.id, tipo: b.tipo, dati: { titolo: b.titolo }, stile: { ancora: b.id } })), "", v.btn_ancora))?.id || "";
      return <select className={sel} value={cur} onChange={(e) => set(k, e.target.value)} data-testid="cms-field-section"><option value="">Scegli la sezione…</option>{list.map((b) => <option key={b.id} value={b.id}>{b.nome}</option>)}</select>; }
    if (t === "bool") return <input type="checkbox" className="h-4 w-4" checked={!!val} onChange={(e) => set(k, e.target.checked)} />;
    if (t === "sel") return <select className={sel} value={val ?? ""} onChange={(e) => set(k, e.target.value)}>{o.map(([a, b]) => <option key={a} value={a}>{b}</option>)}</select>;
    if (t === "img") return <ImagePicker value={val || ""} onChange={(u) => set(k, u)} testid={`cms-img-${k}`} />;
    if (t === "file" || t === "video") return <div className="flex items-center gap-2">{t === "img" && val && <img src={img(val)} alt="" className="h-10 w-14 rounded object-cover" />}<input className={sel} value={val || ""} placeholder={t === "video" ? "https://youtube.com/…" : ""} onChange={(e) => set(k, e.target.value)} /><Btn variant="ghost" onClick={() => setPk({ k, tipo: t === "img" ? "immagine" : "" })}>Libreria</Btn></div>;
    if (t === "imgs") return <div><div className="flex flex-wrap gap-2">{(val || []).map((u, i) => <span key={u + i} className="relative"><img src={img(u)} alt="" className="h-14 w-20 rounded object-cover" /><button type="button" aria-label="Rimuovi" className="absolute -right-1 -top-1 rounded-full bg-white shadow" onClick={() => set(k, val.filter((_, j) => j !== i))}><X className="h-4 w-4" /></button></span>)}</div><Btn variant="ghost" onClick={() => setPk({ k, tipo: "immagine", multi: true })}><Plus className="h-4 w-4" />Aggiungi</Btn></div>;
    if (t === "list") return <div className="space-y-2">{(val || []).map((it, i) => <div key={i} className="rounded-lg border border-slate-200 p-2"><div className="mb-1 flex justify-end gap-1">{i > 0 && <button type="button" aria-label="Su" onClick={() => { const n = [...val]; [n[i - 1], n[i]] = [n[i], n[i - 1]]; set(k, n); }}><ArrowUp className="h-4 w-4" /></button>}<button type="button" aria-label="Elimina voce" onClick={() => set(k, val.filter((_, j) => j !== i))}><Trash2 className="h-4 w-4 text-red-600" /></button></div>{createElement(Fields, { defs: o, v: it, sections, set: (kk, vv) => set(k, val.map((x, j) => (j === i ? { ...x, [kk]: vv } : x))) })}</div>)}<Btn variant="ghost" onClick={() => set(k, [...(val || []), {}])}><Plus className="h-4 w-4" />Aggiungi</Btn></div>;
    return <input type={t === "date" ? "date" : t === "dt" ? "datetime-local" : t === "color" ? "color" : t === "num" ? "number" : "text"} className={t === "color" ? "h-10 w-16" : sel} value={val ?? ""} onChange={(e) => set(k, e.target.value)} />; };
  return <div className="space-y-3">{defs.filter((f) => !f[4] || f[4](v)).map((f) => <Lab key={f[0]} l={f[1]}>{one(f)}</Lab>)}{pk && <Media tipo={pk.tipo} onClose={() => setPk(null)} pick={(m) => { set(pk.k, pk.multi ? [...(v[pk.k] || []), m.url] : m.url); if (!pk.multi) setPk(null); else toast.success("Aggiunta"); }} />}</div>;
}
export const STILE = [["sfondo", "Sfondo", "sel", [["", "Automatico (alternato)"], ["chiaro", "Bianco"], ["grigio", "Grigio chiaro"], ["scuro", "Colore secondario"], ["primario", "Colore primario"], ["nero", "Nero"], ["personalizzato", "Personalizzato"]]], ["sfondo_colore", "Colore di sfondo personalizzato", "color"], ["testo_colore", "Colore del testo personalizzato", "color"], ["sfondo_url", "Immagine di sfondo", "img"],
  ["padding", "Spaziatura", "sel", [["", "Media"], ["nessuno", "Nessuna"], ["s", "Piccola"], ["l", "Grande"]]], ["allinea", "Allineamento", "sel", [["", "Sinistra"], ["centro", "Centro"], ["destra", "Destra"]]], ["testo_scala", "Dimensione dei testi", "sel", [["", "Normale"], ["0.9", "Piccola"], ["1.15", "Grande"]]], ["ancora", "Nome della sezione (per i link del menu)", "t"],
  ["nascosto", "Nascondi il blocco", "bool"], ["no_mobile", "Nascondi su smartphone", "bool"], ["no_tablet", "Nascondi su tablet", "bool"], ["no_desktop", "Nascondi su computer", "bool"]];

