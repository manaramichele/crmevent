import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { CalendarDays, MapPin, Clock, ChevronDown, Mail, Phone, Globe, FileText, ExternalLink, Menu, X, ShoppingBag } from "lucide-react";
import api from "@/lib/api";
import { fileUrl } from "@/components/crm";
import { eur, itDate, useRaceStatus } from "@/lib/race";
import { useAuth } from "@/context/AuthContext";
import PublicRace from "@/pages/race/PublicRace";
import DemoPage from "@/pages/DemoPage";

export const textOn = (hex) => { const n = parseInt((hex || "#000000").slice(1), 16); const [r, g, b] = [n >> 16, (n >> 8) & 255, n & 255].map((v) => { const c = v / 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.45 ? "#0b1220" : "#ffffff"; };
const STATO = { non_aperte: "Iscrizioni non ancora aperte", aperte: "Iscrizioni aperte", ultimi_posti: "Ultimi posti disponibili", sold_out: "Sold out", chiuse: "Iscrizioni chiuse" };
const PAGES = { percorso: "percorsi", regolamento: "regolamento", programma: "programma", informazioni: "info_utili", risultati: "risultati", contatti: "contatti" };
const img = (u) => fileUrl(u);

function useHead({ title, description, canonical, image, noindex, favicon, jsonLd }) {
  useEffect(() => {
    if (!title) return undefined;
    const prev = document.title; document.title = title;
    const made = [];
    const tag = (sel, mk, attrs) => { let el = document.head.querySelector(sel); if (!el) { el = document.createElement(mk); made.push(el); document.head.appendChild(el); } Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, v)); el.dataset.site = "1"; };
    tag('meta[name="description"]', "meta", { name: "description", content: description || "" });
    tag('link[rel="canonical"]', "link", { rel: "canonical", href: canonical || window.location.href });
    tag('meta[name="robots"]', "meta", { name: "robots", content: noindex ? "noindex,nofollow" : "index,follow" });
    [["og:title", title], ["og:description", description || ""], ["og:url", canonical || ""], ["og:type", "website"], ...(image ? [["og:image", image]] : [])].forEach(([p, c]) => tag(`meta[property="${p}"]`, "meta", { property: p, content: c }));
    if (favicon) tag('link[rel="icon"]', "link", { rel: "icon", href: favicon });
    let ld; if (jsonLd) { ld = document.createElement("script"); ld.type = "application/ld+json"; ld.text = JSON.stringify(jsonLd); document.head.appendChild(ld); }
    if (!document.getElementById("site-fonts")) { const l = document.createElement("link"); l.id = "site-fonts"; l.rel = "stylesheet"; l.href = "https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@500;700;800&family=Figtree:wght@400;500;600;700&display=swap"; document.head.appendChild(l); }
    return () => { document.title = prev; made.forEach((e) => e.remove()); ld?.remove(); };
  }, [title, description, canonical, image, noindex, favicon, jsonLd]);
}
const FONT = { fontFamily: "'Figtree', system-ui, sans-serif" };
const DISPLAY = { fontFamily: "'Bricolage Grotesque', 'Figtree', sans-serif" };
const NotFound = () => (<div className="grid min-h-screen place-items-center bg-slate-50 px-6 text-center" data-testid="site-not-found"><div><p className="text-6xl font-extrabold text-slate-300">404</p><h1 className="mt-3 text-xl font-bold text-slate-900">Pagina non disponibile</h1><p className="mt-1 text-sm text-slate-500">Il sito potrebbe non essere ancora pubblicato o l'indirizzo non è corretto.</p><Link to="/" className="mt-5 inline-block text-sm font-semibold text-slate-700 underline">Vai a CRMEvent</Link></div></div>);
const Powered = () => <p className="mt-6 text-xs opacity-60">Powered by CRMEvent · <a href="/privacy-policy" className="underline">Privacy</a> · <a href="/cookie-policy" className="underline">Cookie</a> · Questo sito usa solo cookie tecnici</p>;

function Countdown({ date: d, time }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, []);
  const ms = new Date(`${d}T${time || "09:00"}:00`).getTime() - now;
  if (!(ms > 0)) return null;
  const parts = [[Math.floor(ms / 864e5), "giorni"], [Math.floor(ms / 36e5) % 24, "ore"], [Math.floor(ms / 6e4) % 60, "min"], [Math.floor(ms / 1e3) % 60, "sec"]];
  return <div className="mt-8 flex gap-3" data-testid="site-countdown">{parts.map(([v, l]) => <div key={l} className="min-w-[4.2rem] rounded-2xl bg-white/10 px-3 py-2.5 text-center backdrop-blur-md"><div className="text-2xl font-extrabold tabular-nums sm:text-3xl" style={DISPLAY}>{String(v).padStart(2, "0")}</div><div className="text-[10px] uppercase tracking-widest opacity-80">{l}</div></div>)}</div>;
}
const Txt = ({ children, className = "" }) => (children ? <p className={`whitespace-pre-line leading-relaxed ${className}`}>{children}</p> : null);
const Imgs = ({ list = [] }) => (list.length ? <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-3">{list.map((u) => <img key={u} src={img(u)} alt="" loading="lazy" className="aspect-[4/3] w-full rounded-2xl object-cover" />)}</div> : null);
const has = (z, d) => { const x = z.dati || {}; const any = Object.values(x).some((v) => (Array.isArray(v) ? v.length : v));
  return { info: true, percorsi: d.race.percorsi?.length > 0, iscrizioni: d.race.quote?.length > 0, merchandising: d.race.prodotti?.length > 0, ritiro_pettorali: any || !!d.pettorali?.pubblicati, sponsor: d.sponsor.length > 0, contatti: true, regolamento: any || !!d.race.regolamento_url }[z.tipo] ?? any; };

function Section({ z, d, enroll, acc }) {
  const x = z.dati || {}; const r = d.race; const ev = r.evento; const voci = x.voci || [];
  const btn = <Link to={enroll} className="inline-flex h-11 items-center rounded-full px-6 text-sm font-bold" style={{ background: acc, color: textOn(acc) }}>{d.grafica.cta || "Iscriviti"}</Link>;
  const body = {
    info: () => <><div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{[[CalendarDays, "Data", ev.data_inizio && itDate(ev.data_inizio)], [Clock, "Orario", ev.ora_inizio], [MapPin, "Partenza", x.partenza || ev.localita || ev.citta], [MapPin, "Arrivo", x.arrivo], [FileText, "Distanze", (r.percorsi || []).map((p) => p.distanza_km && `${p.distanza_km} km`).filter(Boolean).join(" · ")], [FileText, "Tipologia", x.tipologia || ev.tipo]].filter((i) => i[2]).map(([I, l, v]) => <div key={l} className="rounded-3xl border border-black/5 bg-white p-5"><I className="h-5 w-5" style={{ color: acc }} /><div className="mt-3 text-xs font-semibold uppercase tracking-widest text-slate-400">{l}</div><div className="mt-1 text-lg font-bold" style={DISPLAY}>{v}</div></div>)}</div><Txt className="mt-6 max-w-3xl text-slate-600">{x.testo}</Txt></>,
    presentazione: () => <><Txt className="max-w-3xl text-lg text-slate-600">{x.testo}</Txt><Imgs list={x.immagini} />{x.video_url && <a href={x.video_url} target="_blank" rel="noreferrer" className="mt-5 inline-flex items-center gap-2 font-semibold underline">Guarda il video<ExternalLink className="h-4 w-4" /></a>}</>,
    percorsi: () => <div className="grid gap-5 md:grid-cols-2">{r.percorsi.map((p) => { const qs = r.quote.filter((q) => q.percorso_id === p.id); const min = qs.length ? Math.min(...qs.map((q) => q.prezzo)) : null; const e = (x.percorsi || {})[p.id] || {}; return (
      <article key={p.id} className="flex flex-col rounded-3xl border border-black/5 bg-white p-6" data-testid={`site-course-${p.nome}`}><div className="flex items-start justify-between gap-3"><h3 className="text-2xl font-extrabold" style={DISPLAY}>{p.nome}</h3>{p.distanza_km && <span className="rounded-full px-3 py-1 text-sm font-bold" style={{ background: `${acc}1a`, color: acc }}>{p.distanza_km} km</span>}</div>
        <Txt className="mt-2 text-slate-600">{e.descrizione || p.descrizione}</Txt><div className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm text-slate-500">{(e.orario || p.partenza) && <span>Partenza ore {e.orario || p.partenza}</span>}{(e.dislivello || p.dislivello_m) && <span>Dislivello {e.dislivello || `${p.dislivello_m} m`}</span>}{e.mappa_url && <a className="font-semibold underline" href={img(e.mappa_url)} target="_blank" rel="noreferrer">Mappa</a>}{e.gpx_url && <a className="font-semibold underline" href={img(e.gpx_url)} target="_blank" rel="noreferrer">File GPX</a>}</div>
        <div className="mt-5 flex items-center justify-between gap-3 border-t border-slate-100 pt-4">{min != null && <span className="text-sm text-slate-500">da <b className="text-xl text-slate-900">{eur(min)}</b></span>}{btn}</div></article>); })}</div>,
    iscrizioni: () => <><p className="mb-4 inline-block rounded-full px-3 py-1 text-sm font-bold" style={{ background: `${acc}1a`, color: acc }} data-testid="site-enroll-state">{STATO[d.iscrizioni_stato]}{d.iscrizioni_stato === "non_aperte" && d.apertura ? ` · dal ${itDate(d.apertura)}` : ""}</p>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{r.quote.map((q) => <div key={q.id} className="rounded-3xl border border-black/5 bg-white p-5"><div className="font-bold">{q.nome}</div><div className="mt-1 text-3xl font-extrabold" style={DISPLAY}>{eur(q.prezzo)}</div>{q.prossima && <div className="mt-1 text-xs text-slate-500">poi {eur(q.prossima.prezzo)}{q.fino_al ? ` dal ${itDate(q.fino_al)}` : ""}</div>}</div>)}</div>
      <p className="mt-4 text-sm text-slate-500">Iscrizioni singole, multiple, familiari e di gruppo con un unico ordine.{d.grafica.mostra_posti && r.disponibilita?.disponibili != null ? ` Posti disponibili: ${r.disponibilita.disponibili}.` : ""}</p><div className="mt-5">{btn}</div></>,
    programma: () => <ol className="max-w-3xl space-y-3">{voci.map((v, i) => <li key={i} className="flex gap-4 rounded-2xl border border-black/5 bg-white p-4"><div className="w-24 shrink-0 text-sm font-bold" style={{ color: acc }}>{v.data && itDate(v.data)}<div className="text-lg text-slate-900" style={DISPLAY}>{v.ora}</div></div><div><div className="font-bold">{v.titolo}</div><Txt className="text-sm text-slate-600">{v.testo}</Txt></div></li>)}</ol>,
    pacco_gara: () => <><Txt className="max-w-3xl text-slate-600">{x.testo}</Txt><Imgs list={x.immagini} />{x.ritiro && <Txt className="mt-4 rounded-2xl bg-white p-4 text-sm text-slate-600">{`Ritiro: ${x.ritiro}`}</Txt>}</>,
    merchandising: () => <><div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{r.prodotti.map((p) => <article key={p.id} className="overflow-hidden rounded-3xl border border-black/5 bg-white">{p.immagine_url ? <img src={img(p.immagine_url)} alt={p.nome} loading="lazy" className="aspect-[4/3] w-full object-cover" /> : <div className="grid aspect-[4/3] place-items-center bg-slate-100 text-slate-300"><ShoppingBag className="h-10 w-10" /></div>}<div className="p-5"><div className="flex items-start justify-between gap-2"><h3 className="font-bold">{p.nome}</h3><span className="font-extrabold">{p.varianti.length ? `da ${eur(Math.min(...p.varianti.map((v) => v.prezzo)))}` : eur(p.prezzo)}</span></div><p className="mt-1 text-sm text-slate-500">{p.descrizione}</p>{p.varianti.length > 0 && <p className="mt-2 text-xs text-slate-500">{p.varianti.map((v) => `${v.nome}${v.esaurito ? " (esaurito)" : ""}`).join(" · ")}</p>}{p.esaurito && <p className="mt-2 text-xs font-bold text-slate-400">Esaurito</p>}</div></article>)}</div><p className="mt-4 text-sm text-slate-500">Puoi aggiungere i prodotti durante l'iscrizione.</p></>,
    ritiro_pettorali: () => <>{d.pettorali?.pubblicati && <p className="mb-4 max-w-3xl rounded-2xl p-4 text-sm font-semibold" style={{ background: `${acc}1a`, color: acc }} data-testid="site-bibs-published">I pettorali sono stati assegnati: trovi il tuo numero nella pagina della tua iscrizione (link nell'email di conferma).{d.pettorali.ritiro ? ` ${d.pettorali.ritiro}` : ""}</p>}<dl className="grid max-w-3xl gap-3 sm:grid-cols-2">{[["Luogo", x.luogo], ["Date", x.date], ["Orari", x.orari], ["Documenti necessari", x.documenti], ["Modalità", x.modalita]].filter((i) => i[1]).map(([l, v]) => <div key={l} className="rounded-2xl border border-black/5 bg-white p-4"><dt className="text-xs font-semibold uppercase tracking-widest text-slate-400">{l}</dt><dd className="mt-1 whitespace-pre-line font-medium">{v}</dd></div>)}{x.mappa_url && <a href={x.mappa_url} target="_blank" rel="noreferrer" className="font-semibold underline">Apri la mappa</a>}</dl></>,
    regolamento: () => <><Txt className="max-w-3xl text-slate-600">{x.testo}</Txt>{(x.pdf_url || r.regolamento_url) && <a href={img(x.pdf_url || r.regolamento_url)} target="_blank" rel="noreferrer" className="mt-4 inline-flex items-center gap-2 rounded-full border border-slate-300 bg-white px-5 py-2.5 text-sm font-bold"><FileText className="h-4 w-4" />Scarica il regolamento</a>}</>,
    info_utili: () => <div className="grid gap-4 sm:grid-cols-2">{voci.map((v, i) => <div key={i} className="rounded-3xl border border-black/5 bg-white p-5"><h3 className="font-bold">{v.titolo}</h3><Txt className="mt-1 text-sm text-slate-600">{v.testo}</Txt></div>)}</div>,
    faq: () => <div className="max-w-3xl divide-y divide-slate-200 rounded-3xl border border-black/5 bg-white">{voci.map((v, i) => <details key={i} className="group p-5"><summary className="flex cursor-pointer list-none items-center justify-between gap-3 font-bold">{v.titolo}<ChevronDown className="h-4 w-4 shrink-0 transition-transform group-open:rotate-180" /></summary><Txt className="mt-2 text-sm text-slate-600">{v.testo}</Txt></details>)}</div>,
    news: () => <div className="grid gap-4 md:grid-cols-2">{voci.map((v, i) => <article key={i} className="rounded-3xl border border-black/5 bg-white p-5"><div className="text-xs font-semibold text-slate-400">{v.data && itDate(v.data)}</div><h3 className="mt-1 text-lg font-bold" style={DISPLAY}>{v.titolo}</h3><Txt className="mt-1 text-sm text-slate-600">{v.testo}</Txt></article>)}</div>,
    galleria: () => <div className="space-y-8">{voci.map((v, i) => <div key={i}><h3 className="text-lg font-bold" style={DISPLAY}>{v.titolo}</h3><Imgs list={v.immagini} />{v.url && <a href={v.url} target="_blank" rel="noreferrer" className="mt-3 inline-flex items-center gap-1.5 text-sm font-semibold underline">Vedi tutte le foto<ExternalLink className="h-3.5 w-3.5" /></a>}</div>)}</div>,
    risultati: () => <ul className="max-w-2xl space-y-2">{voci.map((v, i) => <li key={i}><a href={v.url} target="_blank" rel="noreferrer" className="flex items-center justify-between rounded-2xl border border-black/5 bg-white p-4 font-bold hover:border-slate-300">{v.titolo}<ExternalLink className="h-4 w-4" /></a></li>)}</ul>,
    sponsor: () => <div className="space-y-10">{d.sponsor_categorie.map((c, ci) => { const ps = d.sponsor.filter((p) => p.categoria === c && (d.essenziale || !p.posizioni || p.posizioni.some((q) => ["sezione", "home_evento"].includes(q)))); const dim = ps[0]?.dimensione ?? (ci === 0 ? 3 : ci < 3 ? 2 : 1); const h = dim >= 3 ? "h-24 sm:h-28" : dim === 2 ? "h-16 sm:h-20" : "h-12 sm:h-14"; return ps.length > 0 && <div key={c} data-testid={`site-sponsor-cat-${c}`}><h3 className="mb-4 text-xs font-bold uppercase tracking-[0.2em] text-slate-400">{c}</h3><div className="flex flex-wrap items-center gap-x-10 gap-y-6">{ps.map((p) => { const inner = p.logo_url ? <img src={img(p.logo_url)} alt={p.nome} title={p.descrizione || p.nome} loading="lazy" className={`${h} w-auto max-w-[14rem] object-contain`} /> : <span className={`grid ${h} place-items-center rounded-2xl border border-black/5 bg-white px-6 font-bold`} style={DISPLAY}>{p.nome}</span>; return p.url ? <a key={p.id} href={p.url} target="_blank" rel="noreferrer sponsored">{inner}</a> : <span key={p.id}>{inner}</span>; })}</div></div>; })}</div>,
    contatti: () => <div className="grid gap-6 md:grid-cols-2"><div><h3 className="text-xl font-extrabold" style={DISPLAY}>{d.org.nome_pubblico}</h3><Txt className="mt-2 text-sm text-slate-600">{x.testo || d.org.descrizione}</Txt><Txt className="mt-3 text-xs text-slate-400">{d.org.dati_legali}</Txt></div><ul className="space-y-2 text-sm font-medium">{[[Mail, d.org.email || r.contatti?.email, (v) => `mailto:${v}`], [Phone, d.org.telefono || r.contatti?.telefono, (v) => `tel:${v}`], [Globe, d.org.sito_web, (v) => v], [MapPin, d.org.indirizzo, null]].filter((i) => i[1]).map(([I, v, f]) => <li key={v} className="flex items-center gap-2"><I className="h-4 w-4" style={{ color: acc }} />{f ? <a className="underline-offset-2 hover:underline" href={f(v)}>{v}</a> : v}</li>)}<li className="flex gap-3 pt-2">{["facebook", "instagram", "youtube", "tiktok"].filter((k) => d.org[k]).map((k) => <a key={k} href={d.org[k]} target="_blank" rel="noreferrer" className="rounded-full border border-slate-300 bg-white px-3 py-1 text-xs font-bold capitalize">{k}</a>)}</li></ul></div>,
    custom: () => <><Txt className="max-w-3xl text-slate-600">{x.testo}</Txt><Imgs list={x.immagini} />{x.btn_url && <a href={x.btn_url} target="_blank" rel="noreferrer" className="mt-5 inline-flex h-11 items-center rounded-full px-6 text-sm font-bold" style={{ background: acc, color: textOn(acc) }}>{x.btn_label || "Scopri di più"}</a>}</>,
  }[z.tipo];
  return <section id={z.id} className="scroll-mt-20 px-5 py-16 sm:px-8 sm:py-24" data-testid={`site-section-${z.tipo}`}><div className="mx-auto max-w-6xl"><h2 className="mb-8 text-3xl font-extrabold tracking-tight sm:text-4xl" style={DISPLAY}>{z.titolo}</h2>{body?.()}</div></section>;
}

function EventSite({ d, base, pagina }) {
  const [open, setOpen] = useState(false);
  const g = d.grafica; const ev = d.race.evento; const acc = g.colore_btn || g.colore; const enroll = `${base}/iscrizioni`;
  const sez = d.sezioni.filter((z) => has(z, d)); const menu = sez.filter((z) => z.menu); const title = g.titolo || ev.nome;
  const hero = d.sponsor.find((p) => p.hero); const canEnroll = ["aperte", "ultimi_posti"].includes(d.iscrizioni_stato);
  const logo = g.logo_url || ev.logo_url || d.org.logo_url;
  useHead({ title: d.seo.titolo || `${title} – ${d.org.nome_pubblico}`, description: d.seo.descrizione || g.sottotitolo || `${title} · ${ev.citta || ""}`, canonical: d.canonical, image: img(d.seo.immagine_url || g.hero_url), noindex: d.noindex, favicon: img(g.favicon_url || d.org.favicon_url),
    jsonLd: d.json_ld });
  useEffect(() => { const id = PAGES[pagina]; if (id) setTimeout(() => document.getElementById(id)?.scrollIntoView(), 150); }, [pagina]);
  const ext = !d.race_attivo && g.iscrizioni_url;
  const cta = (cls = "") => ext ? <a href={g.iscrizioni_url} target="_blank" rel="noreferrer" className={`inline-flex items-center justify-center rounded-full font-bold shadow-lg ${cls}`} style={{ background: acc, color: textOn(acc) }} data-testid="site-cta-external">{g.cta || "Iscriviti"}</a> : <Link to={enroll} className={`inline-flex items-center justify-center rounded-full font-bold shadow-lg transition-transform hover:scale-[1.03] ${cls}`} style={{ background: acc, color: textOn(acc) }} data-testid="site-cta">{canEnroll ? g.cta || "Iscriviti" : STATO[d.iscrizioni_stato]}</Link>;
  return (
    <div className="min-h-screen pb-20 text-slate-900 sm:pb-0" style={{ ...FONT, background: g.sfondo || "#fff" }} data-testid="event-site">
      {d.stato === "anteprima" && <div className="bg-amber-400 px-4 py-2 text-center text-xs font-bold text-amber-950" data-testid="site-preview-banner">ANTEPRIMA · questa versione non è ancora pubblica</div>}
      <header className="sticky top-0 z-30 border-b border-black/5 bg-white/85 backdrop-blur-xl"><div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-5 sm:px-8">
        <Link to={base} className="flex min-w-0 items-center gap-3">{logo && <img src={img(logo)} alt="" className="h-9 w-9 rounded-lg object-contain" />}<span className="truncate text-base font-extrabold" style={DISPLAY}>{title}</span></Link>
        <nav className="hidden items-center gap-6 text-sm font-semibold text-slate-600 lg:flex" data-testid="site-menu">{menu.map((z) => <a key={z.id} href={`#${z.id}`} className="hover:text-slate-900">{z.titolo}</a>)}</nav>
        <div className="flex items-center gap-2">{cta("hidden h-10 px-5 text-sm sm:inline-flex")}<button type="button" onClick={() => setOpen(!open)} aria-label="Menu" className="rounded-lg p-2 lg:hidden" data-testid="site-menu-toggle">{open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}</button></div></div>
        {open && <nav className="border-t border-black/5 bg-white px-5 py-3 lg:hidden">{menu.map((z) => <a key={z.id} href={`#${z.id}`} onClick={() => setOpen(false)} className="block py-2.5 text-base font-semibold">{z.titolo}</a>)}</nav>}</header>
      <section className="relative isolate overflow-hidden text-white" style={{ background: g.colore2 || "#0b1220" }} data-testid="site-hero">
        {g.hero_url && <picture>{g.hero_mobile_url && <source media="(max-width: 640px)" srcSet={img(g.hero_mobile_url)} />}<img src={img(g.hero_url)} alt="" className="absolute inset-0 -z-10 h-full w-full object-cover" /></picture>}
        <div className="absolute inset-0 -z-10" style={{ background: `linear-gradient(100deg, ${g.colore2 || "#0b1220"}f2 0%, ${g.colore2 || "#0b1220"}b3 45%, ${g.colore2 || "#0b1220"}33 100%)` }} />
        <div className="mx-auto max-w-6xl px-5 pb-20 pt-20 sm:px-8 sm:pb-32 sm:pt-28">
          {hero && <p className="mb-5 inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1.5 text-xs font-semibold backdrop-blur-md" data-testid="site-title-sponsor">Title Sponsor {hero.logo_url ? <img src={img(hero.logo_url)} alt={hero.nome} className="h-5 w-auto" /> : <b>{hero.nome}</b>}</p>}
          <p className="flex flex-wrap items-center gap-x-5 gap-y-1 text-sm font-semibold uppercase tracking-widest opacity-90">{ev.data_inizio && <span className="inline-flex items-center gap-1.5"><CalendarDays className="h-4 w-4" />{itDate(ev.data_inizio)}</span>}{(ev.citta || ev.localita) && <span className="inline-flex items-center gap-1.5"><MapPin className="h-4 w-4" />{ev.citta || ev.localita}</span>}</p>
          <h1 className="mt-4 max-w-3xl text-4xl font-extrabold leading-[1.05] tracking-tight sm:text-5xl lg:text-6xl" style={DISPLAY} data-testid="site-title">{title}</h1>
          {g.sottotitolo && <p className="mt-4 max-w-xl text-base opacity-90 md:text-lg">{g.sottotitolo}</p>}
          <div className="mt-8 flex flex-wrap items-center gap-4">{cta("h-14 px-8 text-base")}<span className="text-sm font-semibold opacity-90" data-testid="site-hero-state">{STATO[d.iscrizioni_stato]}{d.iscrizioni_stato === "non_aperte" && d.apertura ? ` · dal ${itDate(d.apertura)}` : ""}</span></div>
          {g.countdown && ev.data_inizio && <Countdown date={ev.data_inizio} time={ev.ora_inizio} />}
        </div></section>
      {sez.map((z, i) => <div key={z.id} className={i % 2 ? "bg-black/[0.025]" : ""}><Section z={z} d={d} enroll={enroll} acc={acc} /></div>)}
      <footer className="px-5 py-12 text-sm sm:px-8" style={{ background: g.colore2 || "#0b1220", color: "#fff" }}><div className="mx-auto max-w-6xl"><div className="flex flex-wrap items-center justify-between gap-4"><div><p className="text-lg font-extrabold" style={DISPLAY}>{title}</p><p className="opacity-70">Organizzato da <Link to={`/${d.org.slug}`} className="underline">{d.org.nome_pubblico}</Link></p></div>
        <div className="flex flex-wrap items-center gap-5">{d.sponsor.filter((p) => p.posizioni?.includes("footer")).map((p) => (p.logo_url ? <img key={p.id} src={img(p.logo_url)} alt={p.nome} className="h-8 w-auto rounded bg-white/90 p-1" /> : <span key={p.id} className="font-bold opacity-80">{p.nome}</span>))}</div></div>{d.org.privacy_url && <a href={d.org.privacy_url} target="_blank" rel="noreferrer" className="mt-4 inline-block text-xs underline opacity-70">Informativa privacy dell'organizzatore</a>}<Powered /></div></footer>
      <div className="fixed inset-x-0 bottom-0 z-30 border-t border-black/5 bg-white/95 p-3 backdrop-blur sm:hidden" data-testid="site-mobile-cta">{cta("h-12 w-full text-base")}</div>
    </div>);
}

// Barra visibile solo a chi amministra questa organizzazione: collega il sito pubblico alle aree gestionali.
function ManageBar({ org }) {
  const { user, actingOrgId } = useAuth(); const st = useRaceStatus(user || null, actingOrgId, org);
  if (!user || !st || st.slug !== org || !(st.can_manage || st.web?.can_manage)) return null;
  return <div className="sticky top-0 z-40 flex flex-wrap items-center justify-center gap-x-5 gap-y-1 bg-slate-900 px-4 py-2 text-xs font-semibold text-white" data-testid="site-manage-bar"><span className="opacity-70">Stai vedendo il sito come un visitatore</span>{st.web?.can_manage && <Link to={`/${org}/gestione/web`} className="underline" data-testid="site-manage-web">Gestisci sito</Link>}{st.can_manage && <Link to={`/${org}/gestione/race`} className="underline" data-testid="site-manage-race">Gestisci iscrizioni</Link>}</div>;
}

function OrgHome({ d, view }) {
  const o = d.org; const acc = o.colore; const top = (l) => [...l].sort((a, b) => Number(!!b.evidenza) - Number(!!a.evidenza));
  useHead({ title: `${o.nome_pubblico}${view === "iscrizioni" ? " – Iscrizioni aperte" : view === "eventi" ? " – Eventi" : ""}`, description: o.descrizione, canonical: d.canonical, image: img(o.cover_url), favicon: img(o.favicon_url) });
  const open = top(d.eventi.filter((e) => ["aperte", "ultimi_posti"].includes(e.iscrizioni))); const next = top(d.eventi.filter((e) => !e.passato)); const past = d.eventi.filter((e) => e.passato);
  const Grid = ({ title, list, id }) => list.length > 0 && <section className="mx-auto max-w-6xl px-5 py-12 sm:px-8" data-testid={id}><h2 className="mb-6 text-2xl font-extrabold sm:text-3xl" style={DISPLAY}>{title}</h2><div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{list.map((e) => (
    <Link key={e.slug} to={`/${o.slug}/${e.slug}`} className="group overflow-hidden rounded-3xl border border-black/5 bg-white transition-shadow hover:shadow-xl" data-testid={`org-event-${e.slug}`}><div className="aspect-[16/10] overflow-hidden" style={{ background: e.colore || acc }}>{e.cover_url && <img src={img(e.cover_url)} alt="" loading="lazy" className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105" />}</div>
      <div className="p-5"><p className="text-xs font-semibold uppercase tracking-widest text-slate-400">{e.data && itDate(e.data)}{e.citta ? ` · ${e.citta}` : ""}</p><h3 className="mt-1 text-xl font-extrabold" style={DISPLAY}>{e.nome}</h3><p className="mt-2 inline-block rounded-full px-2.5 py-0.5 text-xs font-bold" style={{ background: `${acc}1a`, color: acc }}>{e.passato ? "Edizione conclusa" : STATO[e.iscrizioni]}</p></div></Link>))}</div></section>;
  return (
    <div className="min-h-screen bg-white text-slate-900" style={FONT} data-testid="org-home">
      <header className="relative isolate overflow-hidden text-white" style={{ background: o.colore2 }}>{o.cover_url && <img src={img(o.cover_url)} alt="" className="absolute inset-0 -z-10 h-full w-full object-cover opacity-40" />}
        <div className="mx-auto max-w-6xl px-5 py-16 sm:px-8 sm:py-24"><Link to={`/${o.slug}`} className="flex items-center gap-4">{o.logo_url && <img src={img(o.logo_url)} alt="" className="h-16 w-16 rounded-2xl bg-white object-contain p-1" />}<h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl" style={DISPLAY} data-testid="org-title">{o.nome_pubblico}</h1></Link>
          {view === "home" && o.descrizione && <p className="mt-5 max-w-2xl whitespace-pre-line text-base opacity-90 md:text-lg">{o.descrizione}</p>}
          <nav className="mt-8 flex flex-wrap gap-2 text-sm font-bold">{[["", "Home", d.home_attiva], ["/eventi", "Eventi", true], ["/iscrizioni", "Iscrizioni aperte", true]].filter((i) => i[2]).map(([p, l]) => <Link key={l} to={`/${o.slug}${p}`} className="rounded-full bg-white/15 px-4 py-2 backdrop-blur hover:bg-white/25">{l}</Link>)}</nav></div></header>
      {view === "iscrizioni" ? (open.length ? <Grid id="org-open" title="Iscrizioni aperte" list={open} /> : <p className="mx-auto max-w-6xl px-5 py-16 text-slate-500 sm:px-8" data-testid="org-open-empty">Al momento non ci sono eventi con iscrizioni aperte.</p>)
        : <>{view === "home" && <Grid id="org-open" title="Iscrizioni aperte" list={open} />}<Grid id="org-next" title="Prossimi eventi" list={next} /><Grid id="org-past" title="Eventi passati" list={past} />{d.eventi.length === 0 && <p className="mx-auto max-w-6xl px-5 py-16 text-slate-500 sm:px-8">Nessun evento pubblicato.</p>}</>}
      {view === "home" && d.sponsor?.length > 0 && <section className="mx-auto max-w-6xl px-5 py-12 sm:px-8" data-testid="org-sponsors"><h2 className="mb-6 text-xs font-bold uppercase tracking-[0.2em] text-slate-400">Con il sostegno di</h2><div className="flex flex-wrap items-center gap-x-10 gap-y-6">{d.sponsor.map((p) => { const h = p.dimensione >= 3 ? "h-20" : p.dimensione === 2 ? "h-14" : "h-10"; const inner = p.logo_url ? <img src={img(p.logo_url)} alt={p.nome} title={`${p.nome} · ${p.categoria}`} loading="lazy" className={`${h} w-auto max-w-[14rem] object-contain`} /> : <span className="font-bold text-slate-600">{p.nome}</span>; return p.url ? <a key={p.id} href={p.url} target="_blank" rel="noreferrer sponsored" data-testid={`org-sponsor-${p.nome}`}>{inner}</a> : <span key={p.id} data-testid={`org-sponsor-${p.nome}`}>{inner}</span>; })}</div></section>}
      <footer className="px-5 py-12 text-sm text-white sm:px-8" style={{ background: o.colore2 }}><div className="mx-auto max-w-6xl"><p className="text-lg font-extrabold" style={DISPLAY}>{o.nome_pubblico}</p><p className="mt-2 flex flex-wrap gap-x-5 gap-y-1 opacity-80">{o.email && <a href={`mailto:${o.email}`}>{o.email}</a>}{o.telefono && <span>{o.telefono}</span>}{o.indirizzo && <span>{o.indirizzo}</span>}{o.sito_web && <a href={o.sito_web} className="underline">{o.sito_web.replace(/^https?:\/\//, "")}</a>}{["facebook", "instagram", "youtube", "tiktok"].filter((k) => o[k]).map((k) => <a key={k} href={o[k]} className="capitalize underline">{k}</a>)}</p><p className="mt-3 whitespace-pre-line text-xs opacity-60">{o.dati_legali}</p><Powered /></div></footer>
    </div>);
}

export default function PublicSite() {
  const { org, evento, pagina } = useParams(); const [sp] = useSearchParams(); const nav = useNavigate();
  const [st, setSt] = useState({ loading: true });
  const orgView = !evento ? "home" : ["eventi", "iscrizioni"].includes(evento) && !pagina ? evento : null;
  const path = orgView ? org : `${org}/${evento}`;
  useEffect(() => {
    let on = true; setSt({ loading: true });
    api.get(`/public/site/${path}`, { params: { anteprima: sp.get("anteprima") || undefined } }).then(({ data }) => { if (!on) return; if (data.redirect) nav(`${data.redirect}${pagina ? `/${pagina}` : orgView && orgView !== "home" ? `/${orgView}` : ""}`, { replace: true }); else setSt({ data }); }).catch(() => on && setSt({ error: true }));
    return () => { on = false; };
  }, [path]); // eslint-disable-line react-hooks/exhaustive-deps
  if (st.loading) return <div className="grid min-h-screen place-items-center bg-white"><div className="h-8 w-8 animate-spin rounded-full border-2 border-slate-200 border-t-slate-700" /></div>;
  if (st.error) return org === "demo" && orgView === "home" ? <DemoPage /> : <NotFound />;
  // Senza sito dell'organizzatore pubblicato, /{org} mostra l'elenco essenziale degli eventi con iscrizioni aperte.
  if (orgView) return <><ManageBar org={org} /><OrgHome d={st.data} view={orgView === "home" && st.data.essenziale ? "iscrizioni" : orgView} /></>;
  if (pagina === "iscrizioni") return <PublicRace slugProp={st.data.race_slug} sitePath={`/${org}/${evento}`} />;
  return <><ManageBar org={org} /><EventSite d={st.data} base={`/${org}/${evento}`} pagina={pagina} /></>;
}
