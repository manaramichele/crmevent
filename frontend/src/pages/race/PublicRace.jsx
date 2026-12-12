import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams, Link } from "react-router-dom";
import { CalendarDays, MapPin, Minus, Plus, ArrowLeft, ArrowRight, Check, Users, TrendingUp, Loader2, CircleCheck, CircleAlert, Clock, Printer, Flag, Mail, Phone } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { fileUrl } from "@/components/crm";
import { eur, itDate, longDate } from "@/lib/race";
import { RaceField, fieldVisible } from "@/components/race/FormBuilder";
import { inputCls } from "@/components/race/ui";
import { raceHost } from "@/lib/raceHost";

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/;
const ageAt = (dn, ref) => { if (!dn) return null; const b = new Date(dn), r = new Date(ref || Date.now()); if (isNaN(b)) return null; let a = r.getFullYear() - b.getFullYear(); if (r.getMonth() < b.getMonth() || (r.getMonth() === b.getMonth() && r.getDate() < b.getDate())) a -= 1; return a; };
const ageHint = (q) => (q.eta_min != null && q.eta_max != null ? `Da ${q.eta_min} a ${q.eta_max} anni` : q.eta_min != null ? `Da ${q.eta_min} anni` : q.eta_max != null ? `Fino a ${q.eta_max} anni` : null);

function Frame({ accent, children, page }) {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900" style={{ "--acc": accent || "#0ea5a4" }} data-testid={page}>
      {children}
      <footer className="px-4 pb-28 pt-8 text-center text-xs text-slate-400 sm:pb-10"><span className="inline-flex items-center gap-1.5"><Flag className="h-3 w-3" />Iscrizioni gestite con CRMEvent Race</span><p className="mt-2" data-testid="public-privacy-footer">Questa pagina usa solo cookie tecnici, senza strumenti di tracciamento. <a href="/privacy-policy" target="_blank" rel="noreferrer" className="underline">Privacy</a> · <a href="/cookie-policy" target="_blank" rel="noreferrer" className="underline">Cookie</a></p></footer>
    </div>
  );
}
const PBtn = ({ className = "", children, ...p }) => <button type="button" {...p} className={`inline-flex h-12 items-center justify-center gap-2 rounded-xl px-6 text-base font-bold text-white shadow-sm transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50 focus:outline-none focus-visible:ring-4 focus-visible:ring-black/10 ${className}`} style={{ background: "var(--acc)" }}>{children}</button>;
const Banner = ({ children, testid }) => <div className="bg-amber-400 px-4 py-2 text-center text-xs font-bold text-amber-950" data-testid={testid}>{children}</div>;

export default function PublicRace({ host }) {
  const { slug: pslug } = useParams();
  const slug = pslug || host;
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
  const [more, setMore] = useState({});
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const [submitErr, setSubmitErr] = useState(null);

  useEffect(() => { api.get(host ? `/public/race/host/${host}` : `/public/race/${slug}`).then(({ data: d }) => { setData(d); document.title = `Iscrizioni – ${d.evento?.nome || ""}`; }).catch((e) => setErr(e.response?.status === 404 ? "Questa pagina di iscrizione non esiste o non è più disponibile." : "Non riusciamo a caricare la pagina. Controlla la connessione e riprova.")); }, [slug]);
  useEffect(() => { sessionStorage.setItem(key, JSON.stringify({ step, qty, cats, people, buyer, self, gruppo })); }, [key, step, qty, cats, people, buyer, self, gruppo]);

  const quote = data?.quote || [];
  const isc = data?.iscrizioni || {};
  // righe scelte -> elenco partecipanti (una voce per persona)
  const slots = useMemo(() => quote.flatMap((q) => Array.from({ length: (qty[q.id] || 0) * q.persone }, (_, i) => ({ id: `${q.id}_${i}`, q, unit: Math.floor(i / q.persone) }))), [quote, qty]);
  const total = quote.reduce((a, q) => a + (qty[q.id] || 0) * q.prezzo, 0);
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
      if (!derived) { if (!buyer.nome) e["b.nome"] = "Campo obbligatorio"; if (!buyer.cognome) e["b.cognome"] = "Campo obbligatorio"; if (!EMAIL.test(buyer.email || "")) e["b.email"] = "Inserisci un'email valida"; }
      else if (!EMAIL.test(first.email || "")) e[`${slots[0].id}.email`] = "Serve un'email valida per inviarti la conferma";
    }
    if (step === 2) { if (!cons.ok) e.ok = "Per iscriverti devi accettare l'informativa privacy e il regolamento"; if (minors && !cons.minori) e.minori = "Dichiarazione necessaria per i minorenni"; }
    setErrors(e);
    if (Object.keys(e).length) setTimeout(() => document.querySelector("[role=alert]")?.scrollIntoView({ behavior: "smooth", block: "center" }), 50);
    return !Object.keys(e).length;
  };
  const next = () => { if (validate()) { setStep(step + 1); window.scrollTo(0, 0); } };
  const submit = async () => {
    if (!validate()) return;
    setBusy(true); setSubmitErr(null);
    const items = quote.filter((q) => qty[q.id]).map((q) => ({ quota_id: q.id, categoria_id: q.categoria_id || cats[q.percorso_id] || null, partecipanti: slots.filter((s) => s.q.id === q.id).map((s) => people[s.id] || {}) }));
    try {
      const { data: o } = await api.post(`/public/race/${data.slug}/orders`, { buyer: theBuyer, items, gruppo: gruppo || null, consents: { privacy: true, regolamento: true, marketing: !!cons.marketing, minori: !!cons.minori } });
      sessionStorage.removeItem(key);
      navigate(`/iscrizioni/ordine/${o.token}`);
    } catch (e) { setSubmitErr(formatApiError(e.response?.data?.detail) || "Iscrizione non riuscita. Riprova tra poco."); setBusy(false); }
  };
  const STEPS = ["Scegli", "I tuoi dati", "Conferma"];
  const cta = step === 2
    ? <PBtn onClick={submit} disabled={busy} className="w-full sm:w-auto" data-testid="public-submit">{busy ? <Loader2 className="h-5 w-5 animate-spin" /> : null}{total > 0 ? `Vai al pagamento · ${eur(total)}` : "Conferma iscrizione"}</PBtn>
    : <PBtn onClick={next} disabled={step === 0 && !n} className="w-full sm:w-auto" data-testid="public-next">Continua<ArrowRight className="h-5 w-5" /></PBtn>;

  return (
    <Frame accent={data.colore} page="public-race">
      {data.demo && <Banner testid="public-demo-banner">EVENTO DIMOSTRATIVO · dati e iscrizioni non reali</Banner>}
      {!data.demo && data.prova && <Banner testid="public-prova-banner">MODALITÀ PROVA · i pagamenti non sono reali, nessun addebito</Banner>}
      <header className="relative bg-slate-900 text-white">
        {data.cover_url && <img src={fileUrl(data.cover_url)} alt="" className="absolute inset-0 h-full w-full object-cover opacity-50" />}
        <div className="relative mx-auto flex max-w-3xl items-end gap-4 px-4 pb-6 pt-10 sm:pt-16">
          {ev.logo_url && <div className="grid h-20 w-20 shrink-0 place-items-center overflow-hidden rounded-2xl bg-white p-1.5 shadow-lg"><img src={fileUrl(ev.logo_url)} alt={`Logo ${ev.nome}`} className="max-h-full max-w-full object-contain" /></div>}
          <div className="min-w-0"><h1 className="font-display text-2xl font-extrabold leading-tight tracking-tight sm:text-4xl" data-testid="public-title">{ev.nome}</h1>
            <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-100">{ev.data_inizio && <span className="inline-flex items-center gap-1.5"><CalendarDays className="h-4 w-4" />{longDate(ev.data_inizio)}{ev.ora_inizio ? ` · ore ${ev.ora_inizio}` : ""}</span>}{(ev.localita || ev.citta) && <span className="inline-flex items-center gap-1.5"><MapPin className="h-4 w-4" />{[ev.localita, ev.citta].filter(Boolean).join(", ")}</span>}</p></div>
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-4 py-6">
        {!data.aperte ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center" data-testid="public-closed"><Clock className="mx-auto h-8 w-8 text-slate-400" /><p className="mt-3 font-display text-xl font-bold">{data.motivo}</p>{data.descrizione && <p className="mt-3 whitespace-pre-line text-sm text-slate-600">{data.descrizione}</p>}</div>
        ) : (<>
          <ol className="mb-6 flex items-center gap-2" aria-label="Avanzamento" data-testid="public-steps">{STEPS.map((s, i) => (
            <li key={s} className="flex flex-1 items-center gap-2"><span className={`grid h-7 w-7 shrink-0 place-items-center rounded-full text-xs font-bold ${i <= step ? "text-white" : "bg-slate-200 text-slate-500"}`} style={i <= step ? { background: "var(--acc)" } : undefined} aria-current={i === step ? "step" : undefined}>{i < step ? <Check className="h-4 w-4" /> : i + 1}</span>
              <span className={`text-sm font-semibold ${i === step ? "text-slate-900" : "text-slate-400"} ${i !== step ? "hidden sm:inline" : ""}`}>{s}</span>{i < 2 && <span className="h-px flex-1 bg-slate-200" />}</li>))}</ol>

          {step === 0 && <div className="space-y-6" data-testid="public-step-scegli">
            {data.descrizione && <p className="whitespace-pre-line text-[15px] leading-relaxed text-slate-600" data-testid="public-descrizione">{data.descrizione}</p>}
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
                          <button type="button" onClick={() => setQty((s) => ({ ...s, [q.id]: c + 1 }))} disabled={!canAdd(q)} aria-label={`Aggiungi ${q.nome}`} className="grid h-11 w-11 place-items-center rounded-full text-white disabled:opacity-30" style={{ background: "var(--acc)" }} data-testid={`public-plus-${q.nome}`}><Plus className="h-5 w-5" /></button>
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

          {step === 2 && <div className="space-y-5" data-testid="public-step-conferma">
            <section className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
              <h2 className="mb-3 font-display text-base font-bold">Riepilogo</h2>
              <ul className="divide-y divide-slate-100">{quote.filter((q) => qty[q.id]).map((q) => (
                <li key={q.id} className="flex items-start justify-between gap-3 py-2.5 text-sm"><div><p className="font-semibold">{qty[q.id]} × {q.nome}</p><p className="text-slate-500">{slots.filter((s) => s.q.id === q.id).map((s) => `${people[s.id]?.nome || ""} ${people[s.id]?.cognome || ""}`.trim()).join(", ")}</p></div><span className="whitespace-nowrap font-semibold">{eur(qty[q.id] * q.prezzo)}</span></li>))}</ul>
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
              {step < 2 && n > 0 && <div className="min-w-0 flex-1 sm:flex-none"><p className="text-xs text-slate-500">{n} {n === 1 ? "partecipante" : "partecipanti"}</p><p className="font-display text-lg font-extrabold leading-tight" data-testid="public-running-total">{eur(total)}</p></div>}
              <div className="ml-auto flex-1 sm:flex-none">{cta}</div>
            </div>
          </div>
        </>)}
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
  useEffect(() => { api.get(`/public/race/orders/${token}`).then(({ data }) => setO(data)).catch(() => setErr("Iscrizione non trovata.")); }, [token]);
  const sim = async (esito) => { setBusy(true); try { const { data } = await api.post(`/public/race/orders/${token}/simulate`, { esito }); setO(data); } catch (e) { setErr(formatApiError(e.response?.data?.detail)); api.get(`/public/race/orders/${token}`).then(({ data }) => { setO(data); setErr(null); }).catch(() => {}); } finally { setBusy(false); } };
  if (err && !o) return <Frame page="public-order-error"><div className="mx-auto max-w-md px-4 pt-24 text-center"><CircleAlert className="mx-auto h-10 w-10 text-slate-400" /><p className="mt-4 text-slate-700">{err}</p></div></Frame>;
  if (!o) return <Frame page="public-order-loading"><div className="grid min-h-[60vh] place-items-center"><Loader2 className="h-8 w-8 animate-spin text-slate-400" /></div></Frame>;
  const ok = o.stato === "confermato";
  return (
    <Frame accent={o.colore} page="public-order">
      {o.simulato && <Banner testid="order-prova-banner">MODALITÀ PROVA · nessun pagamento reale</Banner>}
      <main className="mx-auto max-w-xl px-4 py-8">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 text-center">
          {ok ? <CircleCheck className="mx-auto h-14 w-14 text-emerald-500" /> : o.stato === "in_attesa" ? <Clock className="mx-auto h-14 w-14 text-amber-500" /> : <CircleAlert className="mx-auto h-14 w-14 text-slate-400" />}
          <h1 className="mt-3 font-display text-2xl font-extrabold tracking-tight" data-testid="order-title">{ok ? "Iscrizione confermata!" : o.stato === "in_attesa" ? "Completa il pagamento" : "Iscrizione non completata"}</h1>
          <p className="mt-1 text-slate-600">{o.evento.nome}{o.evento.data_inizio ? ` · ${longDate(o.evento.data_inizio)}` : ""}</p>
          {ok && <p className="mt-2 text-sm text-slate-500" data-testid="order-mail-note">{o.demo ? "Evento dimostrativo: non viene inviata alcuna email." : <>Abbiamo inviato la conferma a <b>{o.buyer.email}</b>.</>} Conserva questa pagina: è la tua ricevuta di iscrizione.</p>}
          {o.stato === "scaduto" && <p className="mt-2 text-sm text-slate-500">Il tempo per completare il pagamento è scaduto e i posti sono stati liberati.</p>}
          {!ok && o.stato !== "in_attesa" && <Link to={raceHost() ? "/" : `/iscrizioni/${o.slug}`} className="mt-4 inline-block font-semibold underline" data-testid="order-retry">Torna alla pagina di iscrizione</Link>}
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
        <div className="mt-4 rounded-2xl border border-slate-200 bg-white p-5">
          <div className="flex items-baseline justify-between"><h2 className="font-display text-base font-bold">Ordine {o.numero}</h2><span className="font-display text-lg font-extrabold" data-testid="order-total">{eur(o.totale)}</span></div>
          {o.gruppo && <p className="text-sm text-slate-500">Gruppo: {o.gruppo}</p>}
          <ul className="mt-3 divide-y divide-slate-100">{o.partecipanti.map((p) => (
            <li key={p.numero} className="flex items-center justify-between gap-3 py-2.5 text-sm" data-testid={`order-person-${p.numero}`}><div><p className="font-semibold">{p.nome} {p.cognome}</p><p className="text-slate-500">{p.percorso}{p.categoria ? ` · ${p.categoria}` : ""} · {p.quota}</p></div><span className="flex shrink-0 flex-col items-end gap-1">{p.pettorale != null && <span className="rounded-lg bg-slate-900 px-2.5 py-1 font-mono text-sm font-bold text-white" data-testid={`order-bib-${p.numero}`}>Pettorale {p.pettorale}</span>}<span className="rounded-lg bg-slate-100 px-2.5 py-1 font-mono text-xs font-bold text-slate-700">Codice {p.numero}</span></span></li>))}</ul>
          {o.pettorali?.pubblicati && o.pettorali.ritiro && <div className="mt-3 rounded-xl bg-slate-50 p-3 text-sm text-slate-700" data-testid="order-bib-pickup"><p className="font-bold">Ritiro del pettorale</p><p className="whitespace-pre-line">{o.pettorali.ritiro}</p></div>}
          {ok && <button type="button" onClick={() => window.print()} className="mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-slate-600 hover:underline print:hidden" data-testid="order-print"><Printer className="h-4 w-4" />Stampa o salva la conferma</button>}
        </div>
      </main>
    </Frame>
  );
}
