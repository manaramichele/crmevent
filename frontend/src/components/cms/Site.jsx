// Event Web — resa del sito CMS: template, tema, header con sottomenu, footer; ingresso pubblico che sceglie tra CMS e sito precedente.
import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams, useNavigate } from "react-router-dom";
import { ChevronDown, Menu, X } from "lucide-react";
import api from "@/lib/api";
import PublicSite, { textOn } from "@/pages/race/PublicSite";
import { Block, img } from "@/components/cms/blocks";

export const FONTS = ["Barlow Condensed", "Barlow", "Oswald", "Anton", "Bebas Neue", "Montserrat", "Outfit", "Manrope", "Playfair Display", "Fraunces", "DM Serif Display", "Source Sans 3", "Work Sans"];
export const TEMPLATES = {
  sport_modern: { nome: "Sport Modern", desc: "Dinamico, immagini grandi, titoli sportivi di forte impatto.", t: { font_titoli: "Barlow Condensed", font_testi: "Barlow", peso: 800, maiuscolo: true, raggio: 4, pulsanti: "squadrati", header: "trasparente", larghezza: 1280, scala: 1, animazioni: "leggere", primario: "#B5E600", secondario: "#10243A", sfondo: "#ffffff" } },
  premium_editorial: { nome: "Premium Editorial", desc: "Elegante e narrativo, grandi fotografie e tipografia ricercata.", t: { font_titoli: "Playfair Display", font_testi: "Source Sans 3", peso: 600, maiuscolo: false, raggio: 0, pulsanti: "linea", header: "trasparente", larghezza: 1120, scala: 0.9, animazioni: "leggere", primario: "#B08D57", secondario: "#1C1917", sfondo: "#FAF8F5" } },
  minimal_race: { nome: "Minimal Race", desc: "Essenziale e veloce, ideale per camminate ed eventi piccoli.", t: { font_titoli: "Outfit", font_testi: "Outfit", peso: 700, maiuscolo: false, raggio: 18, pulsanti: "pillola", header: "pieno", larghezza: 1040, scala: 0.75, animazioni: "nessuna", primario: "#0EA5A4", secondario: "#0F172A", sfondo: "#ffffff" } },
};
export const themeOf = (cms) => ({ ...(TEMPLATES[cms.template] || TEMPLATES.sport_modern).t, ...Object.fromEntries(Object.entries(cms.tema || {}).filter(([, v]) => v !== "" && v != null)) });

function MenuItem({ m, mobile, close }) {
  const [open, setOpen] = useState(false), ext = /^https?:/.test(m.url || ""), cls = m.evidenza ? "btn px-5 py-2.5 text-xs font-bold uppercase tracking-wide" : `px-3 py-2 text-sm font-semibold uppercase tracking-wide hover:text-[var(--p)] ${m.attiva ? "text-[var(--p)]" : ""}`;
  const A = ({ i, className }) => (ext || (i.url || "").includes("#") ? <a href={i.url} target={i.nuova_scheda ? "_blank" : undefined} rel="noreferrer" className={className} onClick={close}>{i.etichetta}</a> : <Link to={i.url} className={className} onClick={close}>{i.etichetta}</Link>);
  if (!m.figli?.length) return <A i={m} className={cls} />;
  return <div className="relative" onMouseEnter={() => !mobile && setOpen(true)} onMouseLeave={() => !mobile && setOpen(false)}>
    <button type="button" className={`${cls} inline-flex items-center gap-1`} aria-expanded={open} aria-haspopup="true" onClick={() => setOpen(!open)} data-testid={`cms-menu-${m.etichetta}`}>{m.etichetta}<ChevronDown className={`h-4 w-4 transition-transform ${open ? "rotate-180" : ""}`} /></button>
    {open && <div className={mobile ? "ml-4 flex flex-col border-l border-white/20 pl-2" : "absolute left-0 top-full z-50 min-w-[14rem] bg-white py-2 text-slate-900 shadow-xl"}>{m.figli.map((k) => <A key={k.etichetta} i={k} className={mobile ? "px-3 py-2 text-sm" : "block px-4 py-2.5 text-sm font-semibold hover:bg-slate-100"} />)}</div>}</div>;
}

export function CmsSite({ data, edit, preview, setField, children }) {
  const { cms, dati: d } = data, t = themeOf(cms), [scrolled, setScrolled] = useState(false), [open, setOpen] = useState(false);
  const logo = t.logo_url || d.grafica?.logo_url || d.race?.evento?.logo_url || d.org?.logo_url, solid = scrolled || t.header !== "trasparente" || !cms.pagina.home || edit;
  useEffect(() => { const f = () => setScrolled(window.scrollY > 40); window.addEventListener("scroll", f, { passive: true }); return () => window.removeEventListener("scroll", f); }, []);
  useEffect(() => { const id = "cms-fonts", fams = [...new Set([t.font_titoli, t.font_testi])].map((f) => `family=${f.replace(/ /g, "+")}:wght@400;600;700;800`).join("&"); let l = document.getElementById(id); if (!l) { l = document.createElement("link"); l.id = id; l.rel = "stylesheet"; document.head.appendChild(l); } l.href = `https://fonts.googleapis.com/css2?${fams}&display=swap`; }, [t.font_titoli, t.font_testi]);
  useEffect(() => { if (edit) return undefined; const s = cms.seo, prev = document.title; document.title = s.titolo; document.documentElement.lang = s.lingua || "it";
    const meta = (sel, attr, val) => { let m = document.head.querySelector(sel); if (!m) { m = document.createElement(sel.startsWith("link") ? "link" : "meta"); const [, k, v] = sel.match(/\[(\w+)="([^"]+)"\]/); m.setAttribute(k, v); document.head.appendChild(m); } m.setAttribute(attr, val || ""); };
    meta('meta[name="description"]', "content", s.descrizione); meta('meta[property="og:title"]', "content", s.titolo); meta('meta[property="og:description"]', "content", s.descrizione); meta('meta[property="og:image"]', "content", img(s.immagine_url)); meta('meta[property="og:url"]', "content", s.canonical); meta('link[rel="canonical"]', "href", s.canonical); meta('meta[name="robots"]', "content", s.noindex ? "noindex,nofollow" : "index,follow");
    const ld = document.createElement("script"); ld.type = "application/ld+json"; ld.text = JSON.stringify([d.json_ld, { "@context": "https://schema.org", "@type": "BreadcrumbList", itemListElement: s.breadcrumb.map((b, i) => ({ "@type": "ListItem", position: i + 1, name: b.nome, item: window.location.origin + b.url })) }].filter(Boolean)); document.head.appendChild(ld);
    return () => { document.title = prev; ld.remove(); }; }, [cms.seo, edit, d.json_ld]);
  const btn = { squadrati: "0px", pillola: "999px", linea: "0px" }[t.pulsanti] ?? `${t.raggio}px`, vars = { "--p": t.primario, "--ptx": textOn(t.primario), "--s": t.secondario, "--bg": t.sfondo, "--r": `${t.raggio}px`, "--hs": t.scala, "--fh": `"${t.font_titoli}", sans-serif`, "--fb": `"${t.font_testi}", sans-serif`, "--maxw": `${t.larghezza}px`, "--btn": t.pulsanti_colore || t.primario, "--btx": textOn(t.pulsanti_colore || t.primario) };
  return <div className="cms min-h-screen" style={vars} data-testid="cms-site" data-template={cms.template}>
    <style>{`.cms{font-family:var(--fb);background:var(--bg);color:#0f172a}.cms .h{font-family:var(--fh);font-weight:${t.peso};line-height:1.02;${t.maiuscolo ? "text-transform:uppercase;letter-spacing:-0.01em" : "letter-spacing:-0.02em"}}.cms .wrap{max-width:var(--maxw);margin:0 auto;padding-left:1.25rem;padding-right:1.25rem}.cms .card{border-radius:var(--r)}.cms .btn{background:${t.pulsanti === "linea" ? "transparent" : "var(--btn)"};color:${t.pulsanti === "linea" ? "inherit" : "var(--btx)"};border:2px solid var(--btn);border-radius:${btn}}.cms-marquee{animation:cmsm 40s linear infinite}@keyframes cmsm{to{transform:translateX(-50%)}}@media (prefers-reduced-motion:reduce){.cms-marquee{animation:none}}`}</style>
    <a href="#contenuto" className="sr-only focus:not-sr-only focus:absolute focus:z-[90] focus:bg-white focus:p-3">Vai al contenuto</a>
    <nav className={`${edit ? "relative" : "fixed inset-x-0 top-0"} z-40 transition-colors duration-300 ${solid ? "bg-[var(--s)] text-white shadow-lg" : "bg-gradient-to-b from-black/60 to-transparent text-white"}`} aria-label="Menu principale" data-testid="cms-nav">
      <div className="wrap flex h-16 items-center gap-4 sm:h-20"><Link to={edit ? "#" : cms.base} className="flex min-w-0 items-center gap-3" data-testid="cms-logo">{logo ? <img src={img(logo)} alt={cms.nome} className="h-10 w-auto sm:h-12" /> : <span className="h truncate text-xl">{cms.nome}</span>}</Link>
        <div className="ml-auto hidden items-center gap-1 lg:flex">{cms.menu.map((m) => <MenuItem key={m.etichetta} m={m} />)}</div>
        <button type="button" className="ml-auto grid h-11 w-11 place-items-center lg:hidden" aria-label={open ? "Chiudi il menu" : "Apri il menu"} aria-expanded={open} onClick={() => setOpen(!open)} data-testid="cms-hamburger">{open ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}</button></div>
      {open && <div className="flex max-h-[80vh] flex-col gap-1 overflow-y-auto bg-[var(--s)] px-5 pb-6 lg:hidden" data-testid="cms-mobile-menu">{cms.menu.map((m) => <MenuItem key={m.etichetta} m={m} mobile close={() => setOpen(false)} />)}</div>}</nav>
    {(d.demo || preview) && !edit && <div className="fixed bottom-3 left-3 z-40 rounded-full bg-amber-400 px-3 py-1 text-xs font-bold text-slate-900 shadow" data-testid="site-demo-note">{preview ? "Anteprima · non pubblicata" : "Sito dimostrativo · contenuti di esempio"}</div>}
    <main id="contenuto" className={cms.pagina.home || edit ? "" : "pt-16 sm:pt-20"}>{children || cms.pagina.blocchi.map((b, i) => <Block key={b.id} b={b} index={i} ctx={{ cms: { ...cms, tema: t }, d, edit, preview, setField }} />)}</main>
    <footer className="bg-[var(--s)] text-white" data-testid="cms-footer"><div className="wrap grid gap-8 py-14 md:grid-cols-3"><div><div className="h text-2xl">{cms.nome}</div><p className="mt-3 whitespace-pre-line text-sm opacity-75">{cms.footer.testo || d.org?.descrizione}</p></div>
      <div className="flex flex-col gap-2 text-sm">{(cms.footer.menu?.length ? cms.footer.menu : cms.menu).filter((m) => m.url).map((m) => (/^https?:/.test(m.url) ? <a key={m.etichetta} href={m.url} target="_blank" rel="noreferrer" className="opacity-85 hover:opacity-100">{m.etichetta}</a> : <Link key={m.etichetta} to={m.url} className="opacity-85 hover:opacity-100">{m.etichetta}</Link>))}</div>
      <div className="text-sm opacity-85">{[d.org?.nome_pubblico, d.org?.indirizzo, d.org?.email, d.org?.telefono].filter(Boolean).map((v) => <div key={v}>{v}</div>)}{cms.scope === "evento" && <Link to={`/${d.org.slug}`} className="mt-3 inline-block font-bold underline" data-testid="site-footer-org">Tutti gli eventi di {d.org.nome_pubblico}</Link>}</div></div>
      <div className="wrap border-t border-white/15 py-5 text-xs opacity-60">{cms.footer.note || d.org?.dati_legali} · Powered by CRMEvent</div></footer></div>;
}

export default function PublicEntry() {
  const { org, evento, pagina } = useParams(), [sp] = useSearchParams(), navigate = useNavigate(), tok = sp.get("anteprima"), [s, setS] = useState({ k: null }), key = [org, evento, pagina, tok].join("/");
  useEffect(() => { let on = true; api.get(`/public/cms/${[org, evento, pagina].filter(Boolean).join("/")}`, { params: { anteprima: tok || undefined } }).then(({ data }) => { if (!on) return; if (data.redirect) navigate(data.redirect, { replace: true }); else setS({ k: key, data }); }).catch(() => on && setS({ k: key, data: { cms: null } })); window.scrollTo(0, 0); return () => { on = false; }; }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  if (s.k !== key) return <div className="min-h-screen bg-white" />;
  return s.data.cms ? <CmsSite data={s.data} preview={!!s.data.dati?.anteprima} /> : <PublicSite />;
}
