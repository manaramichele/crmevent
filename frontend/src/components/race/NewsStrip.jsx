// News condivise mostrate nelle pagine pubbliche di Event Race (evento, iscrizioni, area del partecipante).
import { useEffect, useState } from "react";
import api from "@/lib/api";
import { RichText } from "@/components/cms/rich";

export function NewsStrip({ race, dove, className = "" }) {
  const [list, setList] = useState([]), [open, setOpen] = useState(null);
  useEffect(() => { if (race) api.get(`/public/race-news/${race}`, { params: { dove } }).then(({ data }) => setList(data.news || [])).catch(() => {}); }, [race, dove]);
  if (!list.length) return null;
  return <section className={className} aria-label="News" data-testid={`race-news-${dove}`}>
    <h2 className="mb-3 font-display text-base font-bold text-slate-900">News</h2>
    <div className="space-y-3">{list.map((n) => <article key={n.id} className="overflow-hidden rounded-2xl border border-slate-200 bg-white text-left" data-testid={`race-news-item-${n.slug}`}>
      <button type="button" className="flex w-full items-center gap-4 p-3 text-left" aria-expanded={open === n.id} onClick={() => setOpen(open === n.id ? null : n.id)}>
        {n.cover_url && <img src={n.cover_url} alt="" loading="lazy" className="h-16 w-20 shrink-0 rounded-xl object-cover" />}
        <span className="min-w-0"><span className="block text-xs font-semibold uppercase tracking-wide text-slate-400">{new Date(n.data).toLocaleDateString("it-IT", { day: "numeric", month: "long", year: "numeric" })}{n.categoria ? ` · ${n.categoria}` : ""}</span><span className="block font-bold text-slate-900">{n.titolo}</span>{n.sottotitolo && <span className="block text-sm text-slate-600">{n.sottotitolo}</span>}</span></button>
      {open === n.id && <div className="border-t border-slate-100 p-4 text-sm text-slate-700"><RichText text={n.contenuto} />{(n.immagini || []).filter(Boolean).map((u) => <img key={u} src={u} alt="" loading="lazy" className="mt-3 w-full rounded-xl" />)}</div>}</article>)}</div></section>;
}
