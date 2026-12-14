import { Rich } from "@/components/cms/rich";
import { AiChat } from "@/components/ai/AiChat";
import { NewsStrip } from "@/components/race/NewsStrip";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams, Link } from "react-router-dom";
import { CalendarDays, MapPin, Minus, Plus, ArrowLeft, ArrowRight, Check, Users, TrendingUp, Loader2, CircleCheck, CircleAlert, Clock, Printer, Flag, Mail, Phone, ShoppingBag, Trash2 } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { fileUrl } from "@/components/crm";
import { eur, itDate, longDate } from "@/lib/race";
import { RaceField, fieldVisible } from "@/components/race/FormBuilder";
import { inputCls } from "@/components/race/ui";
import { raceHost } from "@/lib/raceHost";
import QRCode from "qrcode";
import { FONT, theme } from "@/lib/theme";
import { orderPath } from "@/lib/race";

const selP = "h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-[15px]";
function ProductCard({ p, slots, people, onAdd }) {
  const [vid, setVid] = useState("");
  const [q, setQ] = useState(1);
  const [who, setWho] = useState("");
  const v = p.varianti.find((x) => x.id === vid);
  const price = v ? v.prezzo : p.prezzo;
  const from = p.varianti.length ? Math.min(...p.varianti.map((x) => x.prezzo)) : p.prezzo;
  const max = (v ? v.max : p.max) ?? 20;
  const pick = slots.length > 1 && p.per === "partecipante";
  const cands = slots.filter((s) => !p.percorsi?.length || p.percorsi.includes(s.q.percorso_id));
  const ready = !p.esaurito && (!p.varianti.length || (v && !v.esaurito)) && (!pick || who);
  return (
    <article className="flex gap-3 rounded-2xl border border-slate-200 bg-white p-3 sm:p-4" data-testid={`shop-card-${p.nome}`}>
      {p.immagine_url ? <img src={fileUrl(p.immagine_url)} alt={p.nome} className="h-20 w-20 shrink-0 rounded-xl object-cover sm:h-24 sm:w-24" /> : <div className="grid h-20 w-20 shrink-0 place-items-center rounded-xl bg-slate-100 text-slate-400 sm:h-24 sm:w-24"><ShoppingBag className="h-7 w-7" /></div>}
      <div className="min-w-0 flex-1">
        <div className="flex items-start justify-between gap-2"><h3 className="font-display text-base font-bold leading-tight">{p.nome}</h3><span className="shrink-0 font-display text-base font-extrabold" data-testid={`shop-price-${p.nome}`}>{p.varianti.length && !v && p.varianti.some((x) => x.prezzo !== from) ? `da ${eur(from)}` : eur(price)}</span></div>
        {p.descrizione && <p className="mt-0.5 text-sm text-slate-500">{p.descrizione}</p>}
        {p.esaurito ? <p className="mt-2 text-sm font-semibold text-slate-400">Esaurito</p> : (
          <div className="mt-2 flex flex-wrap items-center gap-2">
            {p.varianti.length > 0 && <select value={vid} onChange={(e) => { setVid(e.target.value); setQ(1); }} aria-label={`Variante di ${p.nome}`} className={`${selP} sm:w-auto`} data-testid={`shop-variant-${p.nome}`}><option value="">Scegli…</option>{p.varianti.map((x) => <option key={x.id} value={x.id} disabled={x.esaurito}>{x.nome}{x.prezzo !== from || p.varianti.some((y) => y.prezzo !== from) ? ` · ${eur(x.prezzo)}` : ""}{x.esaurito ? " (esaurito)" : ""}</option>)}</select>}
            {pick && <select value={who} onChange={(e) => setWho(e.target.value)} aria-label="Per chi" className={`${selP} sm:w-auto`} data-testid={`shop-who-${p.nome}`}><option value="">Per chi?</option>{cands.map((s) => <option key={s.id} value={s.id}>{`${people[s.id]?.nome || ""} ${people[s.id]?.cognome || ""}`.trim() || "Partecipante"}</option>)}</select>}
            <div className="inline-flex items-center rounded-lg border border-slate-300"><button type="button" onClick={() => setQ(Math.max(1, q - 1))} aria-label="Diminuisci quantità" className="grid h-11 w-10 place-items-center text-slate-600"><Minus className="h-4 w-4" /></button><span className="w-7 text-center font-bold" data-testid={`shop-qty-${p.nome}`}>{q}</span><button type="button" onClick={() => setQ(Math.min(max, q + 1))} disabled={q >= max} aria-label="Aumenta quantità" className="grid h-11 w-10 place-items-center text-slate-600 disabled:opacity-30" data-testid={`shop-plus-${p.nome}`}><Plus className="h-4 w-4" /></button></div>
            <button type="button" disabled={!ready} onClick={() => { onAdd({ product_id: p.id, variante_id: vid || null, quantita: q, slot: pick ? who : null }); setQ(1); setWho(""); }} className="h-11 rounded-lg px-4 text-sm font-bold text-[var(--acc-ink)] disabled:opacity-40" style={{ background: "var(--acc)" }} data-testid={`shop-add-${p.nome}`}>Aggiungi al carrello</button>
          </div>)}
      </div>
    </article>);
}

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/;
const ageAt = (dn, ref) => { if (!dn) return null; const b = new Date(dn), r = new Date(ref || Date.now()); if (isNaN(b)) return null; let a = r.getFullYear() - b.getFullYear(); if (r.getMonth() < b.getMonth() || (r.getMonth() === b.getMonth() && r.getDate() < b.getDate())) a -= 1; return a; };
const ageHint = (q) => (q.eta_min != null && q.eta_max != null ? `Da ${q.eta_min} a ${q.eta_max} anni` : q.eta_min != null ? `Da ${q.eta_min} anni` : q.eta_max != null ? `Fino a ${q.eta_max} anni` : null);

function Frame({ accent, children, page, look }) {
  return (
    <div className="min-h-screen text-slate-900" style={{ ...FONT, ...theme({ colore: accent, colore2: look?.colore2 }), background: "color-mix(in srgb, var(--acc) 4%, #f8fafc)" }} data-testid={page}>
      {children}
      <footer className="px-4 pb-28 pt-8 text-center text-xs text-slate-400 sm:pb-10"><span className="inline-flex items-center gap-1.5"><Flag className="h-3 w-3" />Iscrizioni gestite con CRMEvent</span><p className="mt-2" data-testid="public-privacy-footer">Questa pagina usa solo cookie tecnici, senza strumenti di tracciamento. <a href="/privacy-policy" target="_blank" rel="noreferrer" className="underline">Privacy</a> · <a href="/cookie-policy" target="_blank" rel="noreferrer" className="underline">Cookie</a></p></footer>
    </div>
  );
}
const PBtn = ({ className = "", children, ...p }) => <button type="button" {...p} className={`inline-flex h-12 items-center justify-center gap-2 rounded-xl px-6 text-base font-bold shadow-sm transition-colors hover:!bg-[var(--acc-hover)] disabled:cursor-not-allowed disabled:opacity-50 focus:outline-none focus-visible:ring-4 focus-visible:ring-black/10 ${className}`} style={{ background: "var(--acc)", color: "var(--acc-ink)" }}>{children}</button>;
const Banner = ({ children, testid }) => <div className="bg-amber-400 px-4 py-2 text-center text-xs font-bold text-amber-950" data-testid={testid}>{children}</div>;

export default function PublicRace({ host, rid, preview, sitePath }) {
  const { slug: pslug } = useParams();
  const slug = rid || pslug || host;
  const navigate = useNavigate();
  const key = `race_draft_${slug}`;
  const saved = useMemo(() => { try { return JSON.parse(sessionStorage.getItem(key)) || {}; } catch { return {}; } }, [key]);
  const [data, setData] = useState(null);
  const [err, setErr] = useState(null);
  const [step, setStep] = useState(saved.step || 0);
  const [qty, setQty] = useState(saved.qty || {});
  const [cats, setCats] = useState(saved.cats || {});
  const [people, setPeople] = useState(saved.people || {});
  const [buyer, setBuyer] = useState(saved.buyer || {});
  const [self, setSelf] = useState(saved.self ?? true);
  const [gruppo, setGruppo] = useState(saved.gruppo || "");
  const [cons, setCons] = useState({});
  const [cart, setCart] = useState(saved.cart || []);
  const [incl, setIncl] = useState(saved.incl || {});
  const [more, setMore] = useState({});
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const [submitErr, setSubmitErr] = useState(null);

  useEffect(() => { api.get(host ? `/public/race/host/${host}` : rid ? `/public/race/id/${rid}` : `/public/race/${slug}`, { params: { anteprima: preview || undefined } }).then(({ data: d }) => { if (d.links?.path_evento && !rid && !host) { navigate(d.links.path_iscrizioni + window.location.search, { replace: true }); return; } setData({ ...d, colore: d.sito?.colore || d.colore }); document.title = `Iscrizioni – ${d.evento?.nome || ""}`; }).catch((e) => setErr(e.response?.status === 404 ? "Questa pagina di iscrizione non esiste o non è più disponibile." : "Non riusciamo a caricare la pagina. Controlla la connessione e riprova.")); }, [slug]);
  useEffect(() => { sessionStorage.setItem(key, JSON.stringify({ step, qty, cats, people, buyer, self, gruppo, cart, incl })); }, [key, step, qty, cats, people, buyer, self, gruppo, cart, incl]);

  const quote = data?.quote || [];
  const isc = data?.iscrizioni || {};
  // righe scelte -> elenco partecipanti (una voce per persona)
  const slots = useMemo(() => quote.flatMap((q) => Array.from({ length: (qty[q.id] || 0) * q.persone }, (_, i) => ({ id: `${q.id}_${i}`, q, unit: Math.floor(i / q.persone) }))), [quote, qty]);
  const quoteTotal = quote.reduce((a, q) => a + (qty[q.id] || 0) * q.prezzo, 0);
  const shopItems = (data?.prodotti || []).filter((p) => !p.percorsi?.length || slots.some((s) => p.percorsi.includes(s.q.percorso_id)));
  const hasShop = shopItems.length > 0;
  const LAST = hasShop ? 3 : 2;
  const cartLines = cart.map((c, i) => { const p = shopItems.find((x) => x.id === c.product_id); const v = p?.varianti.find((x) => x.id === c.variante_id); const s = c.slot ? slots.find((x) => x.id === c.slot) : null;
    return p && (!c.slot || s) ? { ...c, i, p, v, prezzo: v ? v.prezzo : p.prezzo, chi: s ? `${people[s.id]?.nome || ""} ${people[s.id]?.cognome || ""}`.trim() : "" } : null; }).filter(Boolean);
  const inclLines = slots.flatMap((s) => (s.q.inclusi || []).map((p) => ({ nome: p.nome, variante: p.varianti.find((v) => v.id === incl[s.id]?.[p.id])?.nome, chi: `${people[s.id]?.nome || ""} ${people[s.id]?.cognome || ""}`.trim() })));
  const cartTotal = cartLines.reduce((a, c) => a + c.prezzo * c.quantita, 0);
  const total = quoteTotal + cartTotal;
  const addToCart = (c) => setCart((old) => { const k = old.findIndex((x) => x.product_id === c.product_id && x.variante_id === c.variante_id && x.slot === c.slot); return k >= 0 ? old.map((x, j) => (j === k ? { ...x, quantita: x.quantita + c.quantita } : x)) : [...old, c]; });
  const n = slots.length;
  const campi = data?.modulo || [];
  const hasEmail = campi.some((c) => c.key === "email");
  const derived = self && hasEmail && n > 0;
  const first = people[slots[0]?.id] || {};
  const theBuyer = derived ? { nome: first.nome, cognome: first.cognome, email: first.email, cellulare: first.cellulare } : buyer;
  const minors = slots.some((s) => { const a = ageAt(people[s.id]?.data_nascita, data?.evento?.data_inizio); return a != null && a < 18; });
  const maxOrder = isc.multipla === false ? 1 : isc.max_per_ordine || 10;

  if (err) return <Frame page="public-race-error"><div className="mx-auto max-w-md px-4 pt-24 text-center"><CircleAlert className="mx-auto h-10 w-10 text-slate-400" /><p className="mt-4 text-slate-700">{err}</p></div></Frame>;
  if (!data) return <Frame page="public-race-loading"><div className="grid min-h-[60vh] place-items-center"><Loader2 className="h-8 w-8 animate-spin text-slate-400" /></div></Frame>;

  const ev = data.evento;
  const canAdd = (q) => { if (isc.multipla === false) return n === 0; if (n + q.persone > Math.max(maxOrder, q.persone)) return false; const p = data.percorsi.find((x) => x.id === q.percorso_id); const usedP = slots.filter((s) => s.q.percorso_id === q.percorso_id).length; if (p?.disponibili != null && usedP + q.persone > p.disponibili) return false; return data.disponibilita.disponibili == null || n + q.persone <= data.disponibilita.disponibili; };
  const setP = (id, k, v) => { setPeople((p) => ({ ...p, [id]: { ...p[id], [k]: v } })); setErrors((e) => ({ ...e, [`${id}.${k}`]: null })); };

  const validate = () => {
    const e = {};
    if (step === 0) {
      if (!n) e._ = "Scegli almeno un'iscrizione per continuare";
      data.percorsi.forEach((p) => { if (p.categorie?.length && slots.some((s) => s.q.percorso_id === p.id && !s.q.categoria_id) && !cats[p.id]) e[`cat.${p.id}`] = "Scegli la categoria"; });
    }
    if (step === 1) {
      slots.forEach((s, i) => {
        const v = people[s.id] || {};
        const limited = s.q.tipo === "singola" && (s.q.eta_min != null || s.q.eta_max != null);
        campi.filter((c) => fieldVisible(c, v)).forEach((c) => {
          const req = (c.required || (c.key === "data_nascita" && limited)) && !(["email", "cellulare"].includes(c.key) && i > 0);
          const val = v[c.key];
          if (req && (c.type === "scelta_multipla" ? !(val || []).length : !val)) e[`${s.id}.${c.key}`] = "Campo obbligatorio";
          else if (c.key === "email" && val && !EMAIL.test(val)) e[`${s.id}.${c.key}`] = "Controlla l'indirizzo email";
        });
        const a = ageAt(v.data_nascita, ev.data_inizio);
        if (limited && a != null && ((s.q.eta_min != null && a < s.q.eta_min) || (s.q.eta_max != null && a > s.q.eta_max))) e[`${s.id}.data_nascita`] = `La quota «${s.q.nome}» è riservata: ${ageHint(s.q).toLowerCase()}`;
      });
      slots.forEach((s) => (s.q.inclusi || []).forEach((p) => { if (p.varianti.length && !incl[s.id]?.[p.id]) e[`${s.id}.inc.${p.id}`] = "Scegli un'opzione"; }));
      if (!derived) { if (!buyer.nome) e["b.nome"] = "Campo obbligatorio"; if (!buyer.cognome) e["b.cognome"] = "Campo obbligatorio"; if (!EMAIL.test(buyer.email || "")) e["b.email"] = "Inserisci un'email valida"; }
      else if (!EMAIL.test(first.email || "")) e[`${slots[0].id}.email`] = "Serve un'email valida per inviarti la conferma";
    }
    if (step === LAST) { if (!cons.ok) e.ok = "Per iscriverti devi accettare l'informativa privacy e il regolamento"; if (minors && !cons.minori) e.minori = "Dichiarazione necessaria per i minorenni"; }
    setErrors(e);
    if (Object.keys(e).length) setTimeout(() => document.querySelector("[role=alert]")?.scrollIntoView({ behavior: "smooth", block: "center" }), 50);
    return !Object.keys(e).length;
  };
  const next = () => { if (validate()) { setStep(step + 1); window.scrollTo(0, 0); } };
  const submit = async () => {
    if (!validate()) return;
    setBusy(true); setSubmitErr(null);
    const items = quote.filter((q) => qty[q.id]).map((q) => ({ quota_id: q.id, categoria_id: q.categoria_id || cats[q.percorso_id] || null, partecipanti: slots.filter((s) => s.q.id === q.id).map((s) => people[s.id] || {}), inclusi: slots.filter((s) => s.q.id === q.id).map((s) => incl[s.id] || {}) }));
    const prodotti = cartLines.map((c) => ({ product_id: c.product_id, variante_id: c.variante_id, quantita: c.quantita, partecipante: c.slot ? slots.findIndex((s) => s.id === c.slot) : null }));
    try {
      const { data: o } = await api.post(`/public/race/id/${data.race_id}/orders`, { buyer: theBuyer, items, prodotti, gruppo: gruppo || null, consents: { privacy: true, regolamento: true, marketing: !!cons.marketing, minori: !!cons.minori } });
      sessionStorage.removeItem(key);
      navigate(orderPath(data.links, o.token, host));
    } catch (e) { setSubmitErr(formatApiError(e.response?.data?.detail) || "Iscrizione non riuscita. Riprova tra poco."); setBusy(false); }
  };
  const STEPS = hasShop ? ["Scegli", "I tuoi dati", "Personalizza", "Conferma"] : ["Scegli", "I tuoi dati", "Conferma"];
  const cta = step >= LAST
    ? <PBtn onClick={submit} disabled={busy || data.anteprima} className="w-full sm:w-auto" data-testid="public-submit">{busy ? <Loader2 className="h-5 w-5 animate-spin" /> : null}{total > 0 ? `Vai al pagamento · ${eur(total)}` : data.anteprima ? "Anteprima: invio disattivato" : "Conferma iscrizione"}</PBtn>
    : <PBtn onClick={next} disabled={step === 0 && !n} className="w-full sm:w-auto" data-testid="public-next">Continua<ArrowRight className="h-5 w-5" /></PBtn>;

  return (
    <Frame accent={data.colore} look={data.sito} page="public-race">
      {data.anteprima && <Banner testid="public-preview-banner">ANTEPRIMA · pagina non pubblica: da qui non si possono inviare iscrizioni né pagamenti</Banner>}
      {data.demo && <Banner testid="public-demo-banner">EVENTO DIMOSTRATIVO · dati e iscrizioni non reali</Banner>}
      {!data.demo && data.prova && <Banner testid="public-prova-banner">MODALITÀ PROVA · i pagamenti non sono reali, nessun addebito</Banner>}
      {sitePath && (data.sito?.ha_sito || preview) && <Link to={sitePath} className="block bg-white px-4 py-2.5 text-sm font-semibold hover:underline" style={{ color: "var(--acc-text)" }} data-testid="public-back-site">← Torna al sito ufficiale di {data.sito?.titolo || data.evento?.nome}</Link>}
      {(data.sito?.sponsor || []).some((p) => p.canali?.includes("iscrizioni")) && <div className="flex flex-wrap items-center justify-center gap-x-6 gap-y-2 bg-white px-4 py-3 text-xs text-slate-400" data-testid="public-sponsors"><span>Con il sostegno di</span>{data.sito.sponsor.filter((p) => p.canali?.includes("iscrizioni")).map((p) => (p.logo_url ? <img key={p.id} src={fileUrl(p.logo_url)} alt={p.nome} title={p.nome} className="h-8 w-auto max-w-[8rem] object-contain" /> : <b key={p.id} className="text-slate-600">{p.nome}</b>))}</div>}
      <header className="relative isolate overflow-hidden text-white" style={{ background: "var(--acc2)" }}>
        {(data.sito?.cover_url || data.cover_url) && <img src={fileUrl(data.sito?.cover_url || data.cover_url)} alt="" className="absolute inset-0 -z-10 h-full w-full object-cover" data-testid="public-cover" />}
        <div className="absolute inset-0 -z-10" style={{ background: "linear-gradient(0deg, color-mix(in srgb, var(--acc2) 92%, transparent) 0%, color-mix(in srgb, var(--acc2) 45%, transparent) 100%)" }} />
        <div className="relative mx-auto flex max-w-3xl items-end gap-4 px-4 pb-8 pt-16 sm:pt-28">
          {(data.sito?.logo_url || ev.logo_url) && <div className="grid h-20 w-20 shrink-0 place-items-center overflow-hidden rounded-2xl bg-white p-1.5 shadow-lg"><img src={fileUrl(data.sito?.logo_url || ev.logo_url)} alt={`Logo ${ev.nome}`} className="max-h-full max-w-full object-contain" data-testid="public-logo" /></div>}
          <div className="min-w-0"><h1 className="font-display text-2xl font-extrabold leading-tight tracking-tight sm:text-4xl" data-testid="public-title">{ev.nome}</h1>
            <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-100">{ev.data_inizio && <span className="inline-flex items-center gap-1.5"><CalendarDays className="h-4 w-4" />{longDate(ev.data_inizio)}{ev.ora_inizio ? ` · ore ${ev.ora_inizio}` : ""}</span>}{(ev.localita || ev.citta) && <span className="inline-flex items-center gap-1.5"><MapPin className="h-4 w-4" />{[ev.localita, ev.citta].filter(Boolean).join(", ")}</span>}</p></div>
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-4 py-6">
        {!data.aperte ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center" data-testid="public-closed"><Clock className="mx-auto h-8 w-8 text-slate-400" /><p className="mt-3 font-display text-xl font-bold">{data.motivo}</p>{data.descrizione && <Rich as="p" text={data.descrizione} className="mt-3 text-sm text-slate-600" />}</div>
        ) : (<>
          <ol className="mb-6 flex items-center gap-2" aria-label="Avanzamento" data-testid="public-steps">{STEPS.map((s, i) => (
            <li key={s} className="flex flex-1 items-center gap-2"><span className={`grid h-7 w-7 shrink-0 place-items-center rounded-full text-xs font-bold ${i <= step ? "text-[var(--acc-ink)]" : "bg-slate-200 text-slate-500"}`} style={i <= step ? { background: "var(--acc)" } : undefined} aria-current={i === step ? "step" : undefined}>{i < step ? <Check className="h-4 w-4" /> : i + 1}</span>
              <span className={`text-sm font-semibold ${i === step ? "text-slate-900" : "text-slate-400"} ${i !== step ? "hidden sm:inline" : ""}`}>{s}</span>{i < LAST && <span className="h-px flex-1 bg-slate-200" />}</li>))}</ol>

          {step === 0 && <div className="space-y-6" data-testid="public-step-scegli">
            {data.descrizione && <Rich as="p" text={data.descrizione} className="text-[15px] leading-relaxed text-slate-600" data-testid="public-descrizione" />}
            {data.disponibilita.percento != null && data.disponibilita.percento >= 80 && <p className="rounded-xl bg-amber-50 px-4 py-3 text-sm font-semibold text-amber-900" data-testid="public-low">Ultimi {data.disponibilita.disponibili} posti disponibili</p>}
            {data.percorsi.map((p) => (
              <section key={p.id} data-testid={`public-course-${p.id}`}>
                {(data.percorsi.length > 1 || p.distanza_km) && <h2 className="mb-3 font-display text-lg font-bold">{p.nome}{p.distanza_km ? <span className="ml-2 text-sm font-semibold text-slate-500">{p.distanza_km} km</span> : null}{p.competitivo && <span className="ml-2 rounded-full bg-slate-900 px-2 py-0.5 text-[11px] font-bold uppercase text-white">Competitiva</span>}</h2>}
                {p.disponibili === 0 ? <p className="rounded-xl border border-slate-200 bg-white p-4 text-sm font-semibold text-slate-500">Posti esauriti</p> : <div className="space-y-3">
                  {quote.filter((q) => q.percorso_id === p.id).map((q) => { const c = qty[q.id] || 0; return (
                    <div key={q.id} className={`rounded-2xl border bg-white p-4 transition-shadow ${c ? "shadow-md" : "border-slate-200"}`} style={c ? { borderColor: "var(--acc)" } : undefined} data-testid={`public-quota-${q.nome}`}>
                      <div className="flex items-center gap-3">
                        <div className="min-w-0 flex-1">
                          <p className="font-display text-base font-bold">{q.nome}{q.tipo === "pacchetto" && <span className="ml-2 inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-600"><Users className="h-3 w-3" />{q.persone} persone</span>}</p>
                          {(q.descrizione || ageHint(q)) && <p className="text-sm text-slate-500">{[ageHint(q), q.descrizione].filter(Boolean).join(" · ")}</p>}
                          <p className="mt-1 font-display text-xl font-extrabold" data-testid={`public-prezzo-${q.nome}`}>{eur(q.prezzo)}</p>
                        </div>
                        <div className="flex items-center gap-2" role="group" aria-label={`Quantità ${q.nome}`}>
                          <button type="button" onClick={() => setQty((s) => ({ ...s, [q.id]: Math.max(0, c - 1) }))} disabled={!c} aria-label={`Togli ${q.nome}`} className="grid h-11 w-11 place-items-center rounded-full border border-slate-300 text-slate-700 disabled:opacity-30" data-testid={`public-minus-${q.nome}`}><Minus className="h-5 w-5" /></button>
                          <span className="w-6 text-center font-display text-lg font-bold" aria-live="polite" data-testid={`public-qty-${q.nome}`}>{c}</span>
                          <button type="button" onClick={() => setQty((s) => ({ ...s, [q.id]: c + 1 }))} disabled={!canAdd(q)} aria-label={`Aggiungi ${q.nome}`} className="grid h-11 w-11 place-items-center rounded-full text-[var(--acc-ink)] disabled:opacity-30" style={{ background: "var(--acc)" }} data-testid={`public-plus-${q.nome}`}><Plus className="h-5 w-5" /></button>
                        </div>
                      </div>
                      {q.prossima && <p className="mt-2 flex items-center gap-1.5 text-xs font-semibold text-amber-700" data-testid={`public-next-price-${q.nome}`}><TrendingUp className="h-3.5 w-3.5" />Prezzo valido{q.fino_al ? ` fino al ${itDate(q.fino_al)}` : ""}{q.posti_rimasti != null ? `${q.fino_al ? " o" : ""} per le prossime ${q.posti_rimasti} iscrizioni` : ""}, poi {eur(q.prossima.prezzo)}</p>}
                    </div>); })}
                  {p.categorie?.length > 0 && slots.some((s) => s.q.percorso_id === p.id && !s.q.categoria_id) && (
                    <div><label className="mb-1.5 block text-sm font-semibold text-slate-700" htmlFor={`cat-${p.id}`}>Categoria</label><select id={`cat-${p.id}`} className={inputCls} value={cats[p.id] || ""} onChange={(e) => setCats((c) => ({ ...c, [p.id]: e.target.value }))} data-testid={`public-cat-${p.id}`}><option value="">Scegli la categoria…</option>{p.categorie.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}</select>{errors[`cat.${p.id}`] && <p className="mt-1 text-xs font-medium text-red-600" role="alert">{errors[`cat.${p.id}`]}</p>}</div>)}
                </div>}
              </section>))}
            {isc.multipla !== false && <p className="text-xs text-slate-500">Puoi iscrivere più persone insieme, fino a {maxOrder} per volta.</p>}
            {errors._ && <p className="text-sm font-semibold text-red-600" role="alert">{errors._}</p>}
          </div>}

          {step === 1 && <div className="space-y-5" data-testid="public-step-dati">
            {slots.map((s, i) => (
              <section key={s.id} className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5" data-testid={`public-person-${i}`}>
                <h2 className="mb-3 font-display text-base font-bold">{n > 1 ? `Partecipante ${i + 1}` : "I tuoi dati"}<span className="ml-2 text-sm font-semibold text-slate-500">{s.q.nome}</span></h2>
                {i === 0 && hasEmail && n > 0 && <label className="mb-4 flex cursor-pointer items-center gap-2 text-sm text-slate-700"><input type="checkbox" checked={self} onChange={(e) => setSelf(e.target.checked)} className="h-5 w-5" style={{ accentColor: "var(--acc)" }} data-testid="public-self" />Sto iscrivendo me stesso (riceverò la conferma a questa email)</label>}
                <div className="grid gap-4 sm:grid-cols-2">{campi.filter((c) => fieldVisible(c, people[s.id]) && (i === 0 || more[s.id] || !["email", "cellulare"].includes(c.key) || people[s.id]?.[c.key])).map((c) => { const limited = s.q.tipo === "singola" && (s.q.eta_min != null || s.q.eta_max != null); const req = (c.required || (c.key === "data_nascita" && limited) || (c.key === "email" && i === 0 && derived)) && !(["email", "cellulare"].includes(c.key) && i > 0);
                  return <div key={c.key} className={["checkbox", "scelta_multipla", "scelta_singola"].includes(c.type) ? "sm:col-span-2" : ""}><RaceField c={c} idp={`p${i}`} value={people[s.id]?.[c.key]} required={req} error={errors[`${s.id}.${c.key}`]} onChange={(v) => setP(s.id, c.key, v)} accent={data.colore} /></div>; })}</div>
                {(s.q.inclusi || []).length > 0 && <div className="mt-4 grid gap-4 rounded-xl bg-slate-50 p-3 sm:grid-cols-2" data-testid={`public-incl-${i}`}>{s.q.inclusi.map((p) => (
                  <div key={p.id}><span className="mb-1.5 block text-sm font-semibold text-slate-700">{p.nome} <span className="font-normal text-slate-500">· incluso nella quota</span></span>
                    {p.varianti.length > 0 && <><select value={incl[s.id]?.[p.id] || ""} onChange={(e) => { setIncl((o) => ({ ...o, [s.id]: { ...o[s.id], [p.id]: e.target.value } })); setErrors((er) => ({ ...er, [`${s.id}.inc.${p.id}`]: null })); }} aria-label={`Scegli ${p.nome}`} className={selP} data-testid={`public-incl-${i}-${p.nome}`}><option value="">Scegli…</option>{p.varianti.map((v) => <option key={v.id} value={v.id} disabled={v.esaurito}>{v.nome}{v.esaurito ? " (esaurito)" : ""}</option>)}</select>
                      {errors[`${s.id}.inc.${p.id}`] && <p className="mt-1 text-xs font-medium text-red-600" role="alert">{errors[`${s.id}.inc.${p.id}`]}</p>}</>}</div>))}</div>}
                {i > 0 && !more[s.id] && campi.some((c) => ["email", "cellulare"].includes(c.key) && !people[s.id]?.[c.key]) && <button type="button" onClick={() => setMore((m) => ({ ...m, [s.id]: true }))} className="mt-3 text-sm font-semibold text-slate-500 underline-offset-2 hover:underline" data-testid={`public-more-${i}`}>+ Aggiungi email e cellulare (facoltativi)</button>}
              </section>))}
            {!derived && (
              <section className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5" data-testid="public-buyer">
                <h2 className="mb-1 font-display text-base font-bold">Chi effettua l'iscrizione</h2><p className="mb-3 text-sm text-slate-500">A questa email inviamo la conferma.</p>
                <div className="grid gap-4 sm:grid-cols-2">{[["nome", "Nome", true], ["cognome", "Cognome", true], ["email", "Email", true], ["cellulare", "Cellulare", false]].map(([k, l, req]) => (
                  <RaceField key={k} c={{ key: k, label: l, type: "testo" }} idp="b" value={buyer[k]} required={req} error={errors[`b.${k}`]} onChange={(v) => { setBuyer((b) => ({ ...b, [k]: v })); setErrors((e) => ({ ...e, [`b.${k}`]: null })); }} />))}</div>
              </section>)}
            {isc.gruppi && n > 1 && <section className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5"><label className="mb-1.5 block text-sm font-semibold text-slate-700" htmlFor="gruppo">Nome del gruppo, della società o dell'azienda <span className="font-normal text-slate-400">(facoltativo)</span></label><input id="gruppo" className={inputCls} value={gruppo} onChange={(e) => setGruppo(e.target.value)} data-testid="public-gruppo" /></section>}
          </div>}

          {hasShop && step === 2 && <div className="space-y-4" data-testid="public-step-shop">
            <div><h2 className="font-display text-xl font-extrabold">Personalizza la tua partecipazione</h2><p className="text-sm text-slate-500">Facoltativo: puoi continuare senza aggiungere nulla.</p></div>
            {shopItems.map((p) => <ProductCard key={p.id} p={p} slots={slots} people={people} onAdd={addToCart} />)}
            {cartLines.length > 0 && <section className="rounded-2xl border border-slate-200 bg-white p-4" data-testid="shop-cart"><h3 className="mb-2 flex items-center gap-2 font-display text-base font-bold"><ShoppingBag className="h-4 w-4" />Nel tuo carrello</h3>
              <ul className="divide-y divide-slate-100">{cartLines.map((c) => <li key={c.i} className="flex items-center justify-between gap-3 py-2 text-sm" data-testid={`shop-cart-line-${c.i}`}><div><p className="font-semibold">{c.quantita} × {c.p.nome}{c.v ? ` · ${c.v.nome}` : ""}</p>{c.chi && <p className="text-slate-500">per {c.chi}</p>}</div><span className="flex items-center gap-2"><span className="font-semibold">{eur(c.prezzo * c.quantita)}</span><button type="button" onClick={() => setCart((old) => old.filter((_, j) => j !== c.i))} aria-label={`Rimuovi ${c.p.nome}`} className="rounded p-2 text-slate-400 hover:bg-red-50 hover:text-red-600" data-testid={`shop-remove-${c.i}`}><Trash2 className="h-4 w-4" /></button></span></li>)}</ul></section>}
          </div>}

          {step >= LAST && <div className="space-y-5" data-testid="public-step-conferma">
            <section className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
              <h2 className="mb-1 font-display text-base font-bold">Riepilogo</h2><h3 className="text-xs font-bold uppercase tracking-wide text-slate-500">Quote di iscrizione</h3>
              <ul className="divide-y divide-slate-100">{quote.filter((q) => qty[q.id]).map((q) => (
                <li key={q.id} className="flex items-start justify-between gap-3 py-2.5 text-sm"><div><p className="font-semibold">{qty[q.id]} × {q.nome}</p><p className="text-slate-500">{slots.filter((s) => s.q.id === q.id).map((s) => `${people[s.id]?.nome || ""} ${people[s.id]?.cognome || ""}`.trim()).join(", ")}</p></div><span className="whitespace-nowrap font-semibold">{eur(qty[q.id] * q.prezzo)}</span></li>))}</ul>
              {[["Prodotti", "prodotto"], ["Servizi aggiuntivi", "servizio"]].map(([lab, tipo]) => { const ls = cartLines.filter((c) => c.p.tipo === tipo); const inc = tipo === "prodotto" ? inclLines : []; return (ls.length + inc.length) > 0 && (
                <div key={tipo} className="mt-3 border-t border-slate-200 pt-3" data-testid={`public-summary-${tipo}`}><h3 className="text-xs font-bold uppercase tracking-wide text-slate-500">{lab}</h3>
                  <ul className="divide-y divide-slate-100">{inc.map((c, j) => <li key={`i${j}`} className="flex justify-between gap-3 py-2 text-sm"><div><p className="font-semibold">1 × {c.nome}{c.variante ? ` · ${c.variante}` : ""}</p>{c.chi && <p className="text-slate-500">per {c.chi}</p>}</div><span className="text-slate-500">incluso</span></li>)}
                    {ls.map((c) => <li key={c.i} className="flex justify-between gap-3 py-2 text-sm"><div><p className="font-semibold">{c.quantita} × {c.p.nome}{c.v ? ` · ${c.v.nome}` : ""}</p>{c.chi && <p className="text-slate-500">per {c.chi}</p>}</div><span className="whitespace-nowrap font-semibold">{eur(c.prezzo * c.quantita)}</span></li>)}</ul></div>); })}
              {cartTotal > 0 && <div className="mt-3 space-y-1 border-t border-slate-200 pt-3 text-sm text-slate-600"><div className="flex justify-between"><span>Quote di iscrizione</span><span data-testid="public-subtotal-quote">{eur(quoteTotal)}</span></div><div className="flex justify-between"><span>Prodotti e servizi</span><span data-testid="public-subtotal-shop">{eur(cartTotal)}</span></div></div>}
              <div className="mt-3 flex items-baseline justify-between border-t border-slate-200 pt-3"><span className="text-sm font-semibold text-slate-600">Totale da pagare</span><span className="font-display text-2xl font-extrabold" data-testid="public-total">{eur(total)}</span></div>
              {total > 0 && <p className="mt-1 text-right text-xs text-slate-500">Nessun costo aggiuntivo. Pagamento di prova: non verrà addebitato nulla.</p>}
              {n > 1 && <p className="mt-1 text-xs text-slate-500" data-testid="public-others-note">Iscrivi {n} persone con un unico ordine: confermi di avere il loro consenso a comunicare i dati.</p>}
              <p className="mt-3 text-sm text-slate-500">Conferma inviata a <b className="text-slate-700">{theBuyer.email}</b></p>
            </section>
            <section className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
              <label className="flex cursor-pointer items-start gap-3"><input type="checkbox" checked={!!cons.ok} onChange={(e) => { setCons((c) => ({ ...c, ok: e.target.checked })); setErrors({}); }} className="mt-0.5 h-5 w-5 shrink-0" style={{ accentColor: "var(--acc)" }} data-testid="public-consent-ok" /><span className="text-sm text-slate-700">Ho letto l'<a href="/privacy-policy" target="_blank" rel="noreferrer" className="font-semibold underline">informativa sulla privacy</a> e accetto il {data.regolamento_url ? <a href={data.regolamento_url} target="_blank" rel="noreferrer" className="font-semibold underline">regolamento dell'evento</a> : "regolamento dell'evento"}. <span className="text-red-500">*</span></span></label>
              {errors.ok && <p className="text-xs font-medium text-red-600" role="alert">{errors.ok}</p>}
              {minors && <><label className="flex cursor-pointer items-start gap-3"><input type="checkbox" checked={!!cons.minori} onChange={(e) => { setCons((c) => ({ ...c, minori: e.target.checked })); setErrors({}); }} className="mt-0.5 h-5 w-5 shrink-0" style={{ accentColor: "var(--acc)" }} data-testid="public-consent-minori" /><span className="text-sm text-slate-700">Dichiaro di essere il genitore o il tutore dei partecipanti minorenni e ne autorizzo l'iscrizione. <span className="text-red-500">*</span></span></label>{errors.minori && <p className="text-xs font-medium text-red-600" role="alert">{errors.minori}</p>}</>}
              <label className="flex cursor-pointer items-start gap-3"><input type="checkbox" checked={!!cons.marketing} onChange={(e) => setCons((c) => ({ ...c, marketing: e.target.checked }))} className="mt-0.5 h-5 w-5 shrink-0" style={{ accentColor: "var(--acc)" }} data-testid="public-consent-marketing" /><span className="text-sm text-slate-700">Desidero ricevere informazioni sui prossimi eventi dell'organizzatore. <span className="text-slate-400">(facoltativo)</span></span></label>
            </section>
            {submitErr && <p className="rounded-xl bg-red-50 p-4 text-sm font-semibold text-red-700" role="alert" data-testid="public-submit-error">{submitErr}</p>}
          </div>}

          <div className="fixed inset-x-0 bottom-0 z-20 border-t border-slate-200 bg-white/95 px-4 py-3 pb-[calc(env(safe-area-inset-bottom)+12px)] backdrop-blur sm:static sm:mt-6 sm:border-0 sm:bg-transparent sm:p-0">
            <div className="mx-auto flex max-w-3xl items-center gap-3">
              {step > 0 && <button type="button" onClick={() => { setStep(step - 1); window.scrollTo(0, 0); }} className="grid h-12 w-12 shrink-0 place-items-center rounded-xl border border-slate-300 bg-white text-slate-700 sm:w-auto sm:px-4" aria-label="Indietro" data-testid="public-back"><ArrowLeft className="h-5 w-5" /><span className="ml-1.5 hidden text-sm font-semibold sm:inline">Indietro</span></button>}
              {step < LAST && n > 0 && <div className="min-w-0 flex-1 sm:flex-none"><p className="text-xs text-slate-500">{n} {n === 1 ? "partecipante" : "partecipanti"}</p><p className="font-display text-lg font-extrabold leading-tight" data-testid="public-running-total">{eur(total)}</p></div>}
              <div className="ml-auto flex-1 sm:flex-none">{cta}</div>
            </div>
          </div>
        </>)}
        <NewsStrip race={data.race_id} dove="iscrizioni" className="mt-8" />
        {!preview && data.links?.path_evento && <AiChat org={data.links.path_evento.split("/")[1]} evento={data.links.path_evento.split("/")[2]} bottom={96} color={data.colore || "#0f172a"} />}
        {(data.organizzatore?.nome || data.organizzatore?.email) && <div className="mt-8 rounded-2xl border border-slate-200 bg-white p-4 text-sm text-slate-600" data-testid="public-organizer"><p className="font-semibold text-slate-900">Organizzato da {data.organizzatore.nome}</p><p className="mt-1 flex flex-wrap gap-x-4 gap-y-1">{data.organizzatore.email && <a href={`mailto:${data.organizzatore.email}`} className="inline-flex items-center gap-1.5 hover:underline"><Mail className="h-3.5 w-3.5" />{data.organizzatore.email}</a>}{data.organizzatore.telefono && <a href={`tel:${data.organizzatore.telefono}`} className="inline-flex items-center gap-1.5 hover:underline"><Phone className="h-3.5 w-3.5" />{data.organizzatore.telefono}</a>}</p></div>}
      </main>
    </Frame>
  );
}

export function PublicOrder() {
  const { token } = useParams();
  const [o, setO] = useState(null);
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const [qr, setQr] = useState(null);
  useEffect(() => { QRCode.toDataURL(window.location.href, { margin: 1, width: 240 }).then(setQr).catch(() => {}); }, [token]);
  const navigate = useNavigate();
  useEffect(() => { api.get(`/public/race/orders/${token}`).then(({ data }) => { setO(data); const to = orderPath(data.links, token, raceHost()); if (window.location.pathname !== to) navigate(to, { replace: true }); }).catch(() => setErr("Iscrizione non trovata.")); }, [token]); // eslint-disable-line react-hooks/exhaustive-deps
  const sim = async (esito) => { setBusy(true); try { const { data } = await api.post(`/public/race/orders/${token}/simulate`, { esito }); setO(data); } catch (e) { setErr(formatApiError(e.response?.data?.detail)); api.get(`/public/race/orders/${token}`).then(({ data }) => { setO(data); setErr(null); }).catch(() => {}); } finally { setBusy(false); } };
  if (err && !o) return <Frame page="public-order-error"><div className="mx-auto max-w-md px-4 pt-24 text-center"><CircleAlert className="mx-auto h-10 w-10 text-slate-400" /><p className="mt-4 text-slate-700">{err}</p></div></Frame>;
  if (!o) return <Frame page="public-order-loading"><div className="grid min-h-[60vh] place-items-center"><Loader2 className="h-8 w-8 animate-spin text-slate-400" /></div></Frame>;
  const ok = o.stato === "confermato";
  return (
    <Frame accent={o.sito?.colore || o.colore} look={o.sito} page="public-order">
      {o.simulato && <Banner testid="order-prova-banner">MODALITÀ PROVA · nessun pagamento reale</Banner>}
      <main className="mx-auto max-w-xl px-4 py-8">
        <div className="rounded-3xl bg-white p-8 text-center shadow-[0_10px_40px_-18px_rgba(15,23,42,0.25)]">
          {o.sito?.logo_url && <img src={fileUrl(o.sito.logo_url)} alt="" className="mx-auto mb-4 h-16 w-16 rounded-xl object-contain" />}
          {ok ? <CircleCheck className="mx-auto h-14 w-14 text-emerald-500" /> : o.stato === "in_attesa" ? <Clock className="mx-auto h-14 w-14 text-amber-500" /> : <CircleAlert className="mx-auto h-14 w-14 text-slate-400" />}
          <h1 className="mt-3 font-display text-2xl font-extrabold tracking-tight" data-testid="order-title">{ok ? "Iscrizione confermata!" : o.stato === "in_attesa" ? "Completa il pagamento" : "Iscrizione non completata"}</h1>
          <p className="mt-1 text-slate-600">{o.evento.nome}{o.evento.data_inizio ? ` · ${longDate(o.evento.data_inizio)}` : ""}</p>
          {ok && <p className="mt-2 text-sm text-slate-500" data-testid="order-mail-note">{o.demo ? "Evento dimostrativo: non viene inviata alcuna email." : <>Abbiamo inviato la conferma a <b>{o.buyer.email}</b>.</>} Conserva questa pagina: è la tua ricevuta di iscrizione.</p>}
          {o.stato === "scaduto" && <p className="mt-2 text-sm text-slate-500">Il tempo per completare il pagamento è scaduto e i posti sono stati liberati.</p>}
          {!ok && o.stato !== "in_attesa" && <Link to={raceHost() ? "/" : o.links?.path_iscrizioni || "/"} className="mt-4 inline-block font-semibold underline" data-testid="order-retry">Torna alla pagina di iscrizione</Link>}
        </div>
        {o.stato === "in_attesa" && o.simulato && (
          <div className="mt-4 rounded-2xl border-2 border-dashed border-amber-300 bg-amber-50 p-5" data-testid="order-sim">
            <p className="font-display text-lg font-bold text-amber-950">Pagamento di prova · {eur(o.totale)}</p>
            <p className="mt-1 text-sm text-amber-900">I pagamenti online non sono ancora attivi per questo evento. Scegli l'esito da simulare: non verrà addebitato nulla.</p>
            {o.pagamento === "fallito" && <p className="mt-3 rounded-lg bg-red-100 p-3 text-sm font-semibold text-red-800" role="alert" data-testid="order-failed">Pagamento non riuscito. I tuoi posti restano riservati: puoi riprovare.</p>}
            {err && <p className="mt-3 text-sm font-semibold text-red-700" role="alert">{err}</p>}
            <div className="mt-4 grid gap-2 sm:grid-cols-2"><PBtn onClick={() => sim("riuscito")} disabled={busy} data-testid="order-sim-ok">Simula pagamento riuscito</PBtn>
              <button type="button" onClick={() => sim("fallito")} disabled={busy} className="h-12 rounded-xl border border-amber-400 bg-white px-4 text-sm font-bold text-amber-900 disabled:opacity-50" data-testid="order-sim-fail">Simula pagamento non riuscito</button></div>
            {o.hold_expires_at && <p className="mt-3 text-xs text-amber-800">Posti riservati fino alle {new Date(o.hold_expires_at).toLocaleTimeString("it-IT", { hour: "2-digit", minute: "2-digit" })}.</p>}
          </div>)}
        <NewsStrip race={o.race_id} dove="area" className="mt-4" />
        <div className="mt-4 rounded-2xl border border-slate-200 bg-white p-5">
          <div className="flex items-baseline justify-between"><h2 className="font-display text-base font-bold">Ordine {o.numero}</h2><span className="font-display text-lg font-extrabold" data-testid="order-total">{eur(o.totale)}</span></div>
          {o.gruppo && <p className="text-sm text-slate-500">Gruppo: {o.gruppo}</p>}
          <ul className="mt-3 divide-y divide-slate-100">{o.partecipanti.map((p) => (
            <li key={p.numero} className="flex items-center justify-between gap-3 py-2.5 text-sm" data-testid={`order-person-${p.numero}`}><div><p className="font-semibold">{p.nome} {p.cognome}</p><p className="text-slate-500">{p.percorso}{p.categoria ? ` · ${p.categoria}` : ""} · {p.quota}</p></div><span className="flex shrink-0 flex-col items-end gap-1">{p.pettorale != null && <span className="rounded-lg bg-slate-900 px-2.5 py-1 font-mono text-sm font-bold text-white" data-testid={`order-bib-${p.numero}`}>Pettorale {p.pettorale}</span>}<span className="rounded-lg bg-slate-100 px-2.5 py-1 font-mono text-xs font-bold text-slate-700">Codice {p.numero}</span></span></li>))}</ul>
          {o.pettorali?.pubblicati && o.pettorali.ritiro && <div className="mt-3 rounded-xl bg-slate-50 p-3 text-sm text-slate-700" data-testid="order-bib-pickup"><p className="font-bold">Ritiro del pettorale</p><p className="whitespace-pre-line">{o.pettorali.ritiro}</p></div>}
          {(o.prodotti || []).length > 0 && <div className="mt-4 border-t border-slate-200 pt-3" data-testid="order-products"><h3 className="text-xs font-bold uppercase tracking-wide text-slate-500">Prodotti e servizi</h3>
            <ul className="divide-y divide-slate-100">{o.prodotti.map((l, i) => { const act = l.quantita - (l.annullati || 0); return (
              <li key={i} className={`flex items-start justify-between gap-3 py-2.5 text-sm ${act === 0 ? "text-slate-400 line-through" : ""}`} data-testid={`order-product-${i}`}><div><p className="font-semibold">{l.quantita} × {l.nome}{l.variante ? ` · ${l.variante}` : ""}</p><p className="text-slate-500">{[l.partecipante && `per ${l.partecipante}`, act > 0 && l.consegnati >= act ? "consegnato" : null, l.ritiro].filter(Boolean).join(" · ")}</p></div><span className="whitespace-nowrap font-semibold">{l.incluso ? "incluso" : eur(l.totale)}</span></li>); })}</ul>
            {(o.totali.prodotti + o.totali.servizi) > 0 && <div className="mt-2 space-y-1 border-t border-slate-100 pt-2 text-sm text-slate-600" data-testid="order-totals"><div className="flex justify-between"><span>Quote di iscrizione</span><span>{eur(o.totali.iscrizioni)}</span></div>{o.totali.prodotti > 0 && <div className="flex justify-between"><span>Prodotti</span><span>{eur(o.totali.prodotti)}</span></div>}{o.totali.servizi > 0 && <div className="flex justify-between"><span>Servizi aggiuntivi</span><span>{eur(o.totali.servizi)}</span></div>}</div>}</div>}
          {ok && qr && <div className="mt-4 flex items-center gap-3 rounded-xl bg-slate-50 p-3" data-testid="order-qr"><img src={qr} alt="QR Code dell'iscrizione" className="h-24 w-24 rounded-lg bg-white p-1" /><p className="text-sm text-slate-600"><b className="block text-slate-900">QR Code dell'iscrizione</b>Mostralo al ritiro del pettorale e dei prodotti.</p></div>}
          {ok && <button type="button" onClick={() => window.print()} className="mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-slate-600 hover:underline print:hidden" data-testid="order-print"><Printer className="h-4 w-4" />Stampa o salva la conferma</button>}
        </div>
      </main>
    </Frame>
  );
}
