// Social network del footer: icone pubbliche e gestione (attiva/disattiva, elimina, riordina con trascinamento).
import { useRef } from "react";
import { FaFacebookF, FaInstagram, FaLinkedinIn, FaYoutube, FaTiktok, FaXTwitter, FaStrava, FaWhatsapp } from "react-icons/fa6";
import { GripVertical, Trash2, ArrowUp, ArrowDown, Plus } from "lucide-react";
import { inputCls } from "@/components/race/ui";

export const NETS = { facebook: ["Facebook", FaFacebookF, "https://www.facebook.com/…"], instagram: ["Instagram", FaInstagram, "https://www.instagram.com/…"], linkedin: ["LinkedIn", FaLinkedinIn, "https://www.linkedin.com/company/…"], youtube: ["YouTube", FaYoutube, "https://www.youtube.com/@…"],
  tiktok: ["TikTok", FaTiktok, "https://www.tiktok.com/@…"], x: ["X", FaXTwitter, "https://x.com/…"], strava: ["Strava", FaStrava, "https://www.strava.com/clubs/…"], whatsapp: ["WhatsApp", FaWhatsapp, "https://wa.me/39…"] };
const okUrl = (u) => /^https:\/\/[^\s"'<>]+$/i.test(u || "");

export function SocialIcons({ list, className = "" }) {
  const items = (list || []).filter((s) => NETS[s.rete] && s.attivo !== false && okUrl(s.url));
  if (!items.length) return null;
  return <ul className={`flex flex-wrap gap-2.5 ${className}`} aria-label="Social network" data-testid="cms-social">{items.map((s) => { const [label, Ic] = NETS[s.rete];
    return <li key={s.rete}><a href={s.url} target="_blank" rel="noopener noreferrer" aria-label={label} title={label} className="grid h-11 w-11 place-items-center rounded-full border border-current/30 opacity-85 transition-[opacity,transform,background-color,color] duration-200 hover:-translate-y-0.5 hover:bg-[var(--p)] hover:text-[var(--ptx)] hover:opacity-100" data-testid={`cms-social-${s.rete}`}><Ic className="h-[18px] w-[18px]" /></a></li>; })}</ul>;
}

export function SocialEditor({ value, onChange }) {
  const list = value || [], drag = useRef(null), free = Object.keys(NETS).filter((k) => !list.some((s) => s.rete === k));
  const upd = (i, p) => onChange(list.map((s, j) => (j === i ? { ...s, ...p } : s))), move = (f, t) => { if (f == null || f === t || t < 0 || t >= list.length) return; const n = [...list]; const [x] = n.splice(f, 1); n.splice(t, 0, x); onChange(n); };
  return <div data-testid="cms-social-editor">
    <ul className="space-y-2">{list.map((s, i) => { const [label, Ic, ph] = NETS[s.rete] || [s.rete, null, ""], bad = s.url && !okUrl(s.url);
      return <li key={s.rete} draggable onDragStart={() => { drag.current = i; }} onDragOver={(e) => e.preventDefault()} onDrop={() => { move(drag.current, i); drag.current = null; }} className="rounded-lg border border-slate-200 bg-white p-2" data-testid={`cms-social-row-${s.rete}`}>
        <div className="flex items-center gap-2"><GripVertical className="h-4 w-4 shrink-0 cursor-grab text-slate-400" aria-hidden="true" />{Ic && <Ic className="h-4 w-4 shrink-0 text-slate-700" />}<span className="w-20 shrink-0 text-sm font-semibold text-slate-800">{label}</span>
          <label className="ml-auto flex cursor-pointer items-center gap-1.5 text-xs font-semibold text-slate-600"><input type="checkbox" className="h-4 w-4" checked={s.attivo !== false} onChange={(e) => upd(i, { attivo: e.target.checked })} data-testid={`cms-social-on-${s.rete}`} />Attivo</label>
          <button type="button" aria-label={`Sposta ${label} su`} disabled={i === 0} onClick={() => move(i, i - 1)} className="grid h-8 w-8 place-items-center rounded text-slate-500 hover:bg-slate-100 disabled:opacity-30"><ArrowUp className="h-4 w-4" /></button>
          <button type="button" aria-label={`Sposta ${label} giù`} disabled={i === list.length - 1} onClick={() => move(i, i + 1)} className="grid h-8 w-8 place-items-center rounded text-slate-500 hover:bg-slate-100 disabled:opacity-30"><ArrowDown className="h-4 w-4" /></button>
          <button type="button" aria-label={`Elimina ${label}`} onClick={() => onChange(list.filter((_, j) => j !== i))} className="grid h-8 w-8 place-items-center rounded text-red-600 hover:bg-red-50" data-testid={`cms-social-del-${s.rete}`}><Trash2 className="h-4 w-4" /></button></div>
        <input type="url" className={`${inputCls} mt-2 !h-10`} placeholder={ph} defaultValue={s.url || ""} onBlur={(e) => e.target.value.trim() !== (s.url || "") && upd(i, { url: e.target.value.trim() })} aria-label={`Indirizzo ${label}`} data-testid={`cms-social-url-${s.rete}`} />
        {bad && <p className="mt-1 text-xs font-semibold text-red-600">L'indirizzo deve iniziare con https://</p>}</li>; })}</ul>
    {free.length > 0 && <div className="mt-3 flex flex-wrap gap-1.5">{free.map((k) => { const [label, Ic] = NETS[k]; return <button key={k} type="button" onClick={() => onChange([...list, { rete: k, url: "", attivo: true }])} className="inline-flex items-center gap-1.5 rounded-full border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50" data-testid={`cms-social-add-${k}`}><Plus className="h-3.5 w-3.5" /><Ic className="h-3.5 w-3.5" />{label}</button>; })}</div>}</div>;
}
