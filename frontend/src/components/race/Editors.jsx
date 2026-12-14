import { useState } from "react";
import { Plus, Trash2, ChevronDown, ChevronUp, TrendingUp, Users as UsersIcon } from "lucide-react";
import { ImageUpload } from "@/components/media/Media";
import { rid, eur, itDate } from "@/lib/race";
import { Field, Card, Btn, Toggle, inputCls } from "@/components/race/ui";
import { CourseDetails } from "@/components/race/CourseDetails";

const TIPI = ["Corsa non competitiva", "Camminata", "Family Run", "Christmas Run", "Color Run", "Evento promozionale", "Gara competitiva", "Trail running", "Triathlon", "Ciclismo", "Altro"];
const num = (v) => (v === "" || v === null || v === undefined ? null : Number(v));

export function EventInfo({ race, patch }) {
  const ev = race.evento || {};
  const set = (k) => (e) => patch("evento", { [k]: e.target.value });
  return (
    <Card title="Informazioni sull'evento" subtitle="Sono le informazioni che vedranno i partecipanti." testid="race-info">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Nome dell'evento" className="sm:col-span-2"><input className={inputCls} value={ev.nome || ""} onChange={set("nome")} data-testid="race-info-nome" /></Field>
        <Field label="Data"><input type="date" className={inputCls} value={ev.data_inizio || ""} onChange={set("data_inizio")} data-testid="race-info-data" /></Field>
        <Field label="Ora di partenza"><input type="time" className={inputCls} value={ev.ora_inizio || ""} onChange={set("ora_inizio")} data-testid="race-info-ora" /></Field>
        <Field label="Luogo" hint="Ad esempio: Piazza dei Miracoli"><input className={inputCls} value={ev.localita || ""} onChange={set("localita")} data-testid="race-info-luogo" /></Field>
        <Field label="Città"><input className={inputCls} value={ev.citta || ""} onChange={set("citta")} data-testid="race-info-citta" /></Field>
        <Field label="Tipo di evento">
          <select className={inputCls} value={ev.tipologia || ""} onChange={set("tipologia")} data-testid="race-info-tipo"><option value="">Scegli…</option>{[...new Set([...TIPI, ev.tipologia].filter(Boolean))].map((t) => <option key={t}>{t}</option>)}</select>
        </Field>
        <Field label="Breve presentazione" hint="Una frase sotto il titolo, nel sito e nella pagina iscrizioni" className="sm:col-span-2"><input className={inputCls} maxLength={300} value={race.sottotitolo || ""} onChange={(e) => patch("sottotitolo", e.target.value)} data-testid="race-info-sottotitolo" /></Field>
        <Field label="Colori dell'evento" hint="Valgono per il sito dell'evento, la pagina iscrizioni, il carrello e la conferma. Le varianti per pulsanti e selezioni sono calcolate in automatico." className="sm:col-span-2"><div className="flex flex-wrap gap-4">{[["colore", "Primario", "#0ea5a4"], ["colore2", "Secondario", "#0b1220"], ["colore_sfondo", "Sfondo", "#ffffff"], ["colore_testo", "Testo", "#0f172a"]].map(([k, l, def]) => <label key={k} className="text-sm font-semibold text-slate-700">{l}<input type="color" value={race[k] || def} onChange={(e) => patch(k, e.target.value)} className="mt-1.5 block h-11 w-16 cursor-pointer rounded-lg border border-slate-300 bg-white p-1" data-testid={`race-info-${k}`} /></label>)}</div></Field>
        <Field label="Logo"><ImageUpload value={ev.logo_url || ""} onChange={(u) => patch("evento", { logo_url: u })} testid="race-logo-upload" /></Field>
        <Field label="Immagine di copertina" hint="Una foto orizzontale dell'evento"><ImageUpload value={race.cover_url || ""} onChange={(u) => patch("cover_url", u)} testid="race-cover-upload" noun="immagine" /></Field>
        <Field label="Descrizione" className="sm:col-span-2"><textarea rows={4} className={`${inputCls} h-auto py-2.5`} value={race.descrizione || ""} onChange={(e) => patch("descrizione", e.target.value)} placeholder="Racconta in poche righe l'evento: percorso, cosa è compreso, a chi è rivolto." data-testid="race-info-descrizione" /></Field>
      </div>
      <h3 className="mb-3 mt-6 text-sm font-bold uppercase tracking-wide text-slate-500">Contatti dell'organizzatore</h3>
      <div className="grid gap-4 sm:grid-cols-3">
        {[["nome", "Nome organizzatore", "text"], ["email", "Email", "email"], ["telefono", "Telefono", "tel"]].map(([k, l, t]) => (
          <Field key={k} label={l}><input type={t} className={inputCls} value={race.contatti?.[k] || ""} onChange={(e) => patch("contatti", { ...race.contatti, [k]: e.target.value })} data-testid={`race-info-contatto-${k}`} /></Field>
        ))}
      </div>
    </Card>
  );
}

export function EnrollSettings({ race, patch }) {
  const i = race.iscrizioni || {};
  const set = (k, v) => patch("iscrizioni", { ...i, [k]: v });
  return (
    <Card title="Apertura e posti" subtitle="Lascia vuoto ciò che non ti serve: senza date le iscrizioni restano aperte, senza numero massimo non c'è limite." testid="race-enroll">
      <div className="grid gap-4 sm:grid-cols-3">
        <Field label="Apertura iscrizioni"><input type="date" className={inputCls} value={i.apertura || ""} onChange={(e) => set("apertura", e.target.value || null)} data-testid="race-enroll-apertura" /></Field>
        <Field label="Chiusura iscrizioni"><input type="date" className={inputCls} value={i.chiusura || ""} onChange={(e) => set("chiusura", e.target.value || null)} data-testid="race-enroll-chiusura" /></Field>
        <Field label="Numero massimo di partecipanti" hint="Totale dell'evento"><input type="number" min="1" className={inputCls} value={i.max_totale ?? ""} onChange={(e) => set("max_totale", num(e.target.value))} placeholder="Senza limite" data-testid="race-enroll-max" /></Field>
      </div>
      <div className="mt-5 grid gap-4 sm:grid-cols-2">
        <Toggle checked={i.multipla !== false} onChange={(v) => set("multipla", v)} label="Iscrizioni multiple" hint="Una persona può iscrivere più partecipanti con un solo pagamento" testid="race-enroll-multipla" />
        <Toggle checked={!!i.gruppi} onChange={(v) => set("gruppi", v)} label="Gruppi, società e aziende" hint="Chi si iscrive può indicare il nome del gruppo" testid="race-enroll-gruppi" />
        {i.multipla !== false && <Field label="Massimo partecipanti per iscrizione"><input type="number" min="1" max="100" className={`${inputCls} max-w-[140px]`} value={i.max_per_ordine ?? 10} onChange={(e) => set("max_per_ordine", Math.max(1, Number(e.target.value) || 1))} data-testid="race-enroll-maxordine" /></Field>}
      </div>
    </Card>
  );
}

export function CoursesEditor({ race, patch, ctx }) {
  const adv = race.mode === "avanzata";
  const ps = race.percorsi || [];
  const set = (idx, k, v) => patch("percorsi", ps.map((p, j) => (j === idx ? { ...p, [k]: v } : p)));
  const add = () => patch("percorsi", [...ps, { id: rid(), nome: "Nuovo percorso", distanza_km: null, max: null, aperto: true, competitivo: false, categorie: [] }]);
  return (
    <Card title="Percorsi" subtitle={adv ? "Ogni percorso può avere categorie diverse: non serve duplicarlo." : "Per la maggior parte degli eventi basta un solo percorso."} testid="race-courses"
      action={<Btn variant="ghost" onClick={add} data-testid="race-course-add"><Plus className="h-4 w-4" />Aggiungi percorso</Btn>}>
      <div className="space-y-4">
        {ps.map((p, idx) => (
          <div key={p.id} className="rounded-xl border border-slate-200 bg-slate-50/60 p-4" data-testid={`race-course-${idx}`}>
            <div className="grid gap-3 sm:grid-cols-12">
              <Field label="Nome del percorso" className="sm:col-span-5"><input className={inputCls} value={p.nome} onChange={(e) => set(idx, "nome", e.target.value)} data-testid={`race-course-nome-${idx}`} /></Field>
              <Field label="Distanza (km)" className="sm:col-span-3"><input type="number" min="0" step="0.1" className={inputCls} value={p.distanza_km ?? ""} onChange={(e) => set(idx, "distanza_km", num(e.target.value))} data-testid={`race-course-km-${idx}`} /></Field>
              <Field label="Posti disponibili" className="sm:col-span-3"><input type="number" min="1" className={inputCls} value={p.max ?? ""} placeholder="Senza limite" onChange={(e) => set(idx, "max", num(e.target.value))} data-testid={`race-course-max-${idx}`} /></Field>
              <div className="flex items-end sm:col-span-1">{ps.length > 1 && <button type="button" onClick={() => patch("percorsi", ps.filter((_, j) => j !== idx))} title="Elimina percorso" aria-label={`Elimina ${p.nome}`} className="grid h-11 w-11 place-items-center rounded-lg text-slate-400 hover:bg-red-50 hover:text-red-600" data-testid={`race-course-del-${idx}`}><Trash2 className="h-4 w-4" /></button>}</div>
            </div>
            <div className="mt-3"><Toggle checked={p.aperto !== false} onChange={(v) => set(idx, "aperto", v)} label="Aperto alle iscrizioni" testid={`race-course-aperto-${idx}`} /></div>
            <CourseDetails race={race} p={p} idx={idx} set={set} ctx={ctx} />
            {adv && (
              <div className="mt-4 grid gap-3 border-t border-slate-200 pt-4 sm:grid-cols-4" data-testid={`race-course-adv-${idx}`}>
                <Field label="Età minima"><input type="number" min="0" className={inputCls} value={p.eta_min ?? ""} onChange={(e) => set(idx, "eta_min", num(e.target.value))} /></Field>
                <Field label="Età massima"><input type="number" min="0" className={inputCls} value={p.eta_max ?? ""} onChange={(e) => set(idx, "eta_max", num(e.target.value))} /></Field>
                <div className="sm:col-span-4"><Toggle checked={!!p.competitivo} onChange={(v) => set(idx, "competitivo", v)} label="Percorso competitivo" /></div>
                <div className="sm:col-span-4">
                  <span className="mb-1.5 block text-sm font-semibold text-slate-700">Categorie</span>
                  <div className="flex flex-wrap gap-2">
                    {(p.categorie || []).map((c, ci) => (
                      <span key={c.id} className="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-white py-1 pl-3 pr-1 text-sm">
                        <input value={c.nome} onChange={(e) => set(idx, "categorie", p.categorie.map((x, j) => (j === ci ? { ...x, nome: e.target.value } : x)))} className="w-40 bg-transparent focus:outline-none" aria-label="Nome categoria" />
                        <button type="button" onClick={() => set(idx, "categorie", p.categorie.filter((_, j) => j !== ci))} aria-label="Elimina categoria" className="rounded-full p-1 text-slate-400 hover:bg-red-50 hover:text-red-600"><Trash2 className="h-3.5 w-3.5" /></button>
                      </span>
                    ))}
                    <button type="button" onClick={() => set(idx, "categorie", [...(p.categorie || []), { id: rid(), nome: "Nuova categoria" }])} className="inline-flex items-center gap-1 rounded-full border border-dashed border-slate-300 px-3 py-1 text-sm font-semibold text-slate-600 hover:bg-white" data-testid={`race-course-cat-add-${idx}`}><Plus className="h-3.5 w-3.5" />Categoria</button>
                  </div>
                </div>
              </div>
            )}
          </div>
        ))}
      </div>
    </Card>
  );
}

function Tiers({ q, onChange, state, testid }) {
  const fasce = q.fasce || [{ prezzo: 0 }];
  const set = (i, k, v) => onChange(fasce.map((f, j) => (j === i ? { ...f, [k]: v } : f)));
  return (
    <div className="mt-3 rounded-lg border border-slate-200 bg-white p-3" data-testid={`${testid}-tiers`}>
      <p className="mb-2 text-xs text-slate-500">Il prezzo passa alla fascia successiva quando si raggiunge la data <b>oppure</b> il numero di iscritti. L'ultima fascia resta valida fino alla chiusura.</p>
      <div className="space-y-2">
        {fasce.map((f, i) => {
          const last = i === fasce.length - 1;
          return (
            <div key={i} className={`grid grid-cols-2 items-end gap-2 rounded-lg p-2 sm:grid-cols-12 ${state?.index === i ? "bg-emerald-50 ring-1 ring-emerald-200" : "bg-slate-50"}`} data-testid={`${testid}-tier-${i}`}>
              <div className="col-span-2 text-xs font-bold uppercase tracking-wide text-slate-500 sm:col-span-2">Fascia {i + 1}{state?.index === i && <span className="ml-1 text-emerald-700">· attiva</span>}</div>
              <Field label="Prezzo €" className="sm:col-span-3"><input type="number" min="0" step="0.5" className={inputCls} value={f.prezzo} onChange={(e) => set(i, "prezzo", Number(e.target.value) || 0)} data-testid={`${testid}-tier-prezzo-${i}`} /></Field>
              {!last ? <>
                <Field label="Fino al" className="sm:col-span-3"><input type="date" className={inputCls} value={f.fino_al || ""} onChange={(e) => set(i, "fino_al", e.target.value || null)} data-testid={`${testid}-tier-data-${i}`} /></Field>
                <Field label="Per i primi (iscritti)" className="sm:col-span-3"><input type="number" min="1" className={inputCls} value={f.posti ?? ""} onChange={(e) => set(i, "posti", num(e.target.value))} data-testid={`${testid}-tier-posti-${i}`} /></Field>
              </> : <div className="col-span-1 self-center text-sm text-slate-500 sm:col-span-6">Fino alla chiusura delle iscrizioni</div>}
              <div className="flex justify-end sm:col-span-1">{fasce.length > 1 && <button type="button" onClick={() => onChange(fasce.filter((_, j) => j !== i))} aria-label="Elimina fascia" className="grid h-11 w-11 place-items-center rounded-lg text-slate-400 hover:bg-red-50 hover:text-red-600"><Trash2 className="h-4 w-4" /></button>}</div>
            </div>
          );
        })}
      </div>
      <button type="button" onClick={() => onChange([...fasce.slice(0, -1), { ...fasce[fasce.length - 1], posti: null, fino_al: null }, { prezzo: fasce[fasce.length - 1].prezzo + 5 }])} className="mt-2 inline-flex items-center gap-1 text-sm font-semibold text-[#e94a2d] hover:underline" data-testid={`${testid}-tier-add`}><Plus className="h-4 w-4" />Aggiungi fascia di prezzo</button>
    </div>
  );
}

export function PricesEditor({ race, patch }) {
  const adv = race.mode === "avanzata";
  const [open, setOpen] = useState({});
  const qs = race.quote || [];
  const ps = race.percorsi || [];
  const set = (id, k, v) => patch("quote", qs.map((q) => (q.id === id ? { ...q, [k]: v } : q)));
  const add = (pid, extra) => patch("quote", [...qs, { id: rid(), nome: "Nuova quota", percorso_id: pid, tipo: "singola", persone: 1, attiva: true, eta_min: null, eta_max: null, fasce: [{ prezzo: race.pagamenti_online === "off" ? 0 : 10 }], ...extra }]);
  return (
    <Card title="Quote di iscrizione" subtitle="Una quota è ciò che il partecipante sceglie: ad esempio Adulto, Bambino o Pacchetto famiglia. Scrivi 0 per le iscrizioni gratuite." testid="race-prices">
      {race.pagamenti_online === "off" && <p className="mb-4 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900" data-testid="race-prices-free-only"><b>Pagamenti online non ancora attivi:</b> per ora puoi pubblicare solo iscrizioni gratuite (prezzo 0). I pagamenti online arriveranno con il collegamento del conto corrente.</p>}
      <div className="space-y-6">
        {ps.map((p) => (
          <div key={p.id}>
            {ps.length > 1 && <h3 className="mb-2 font-display text-base font-bold text-slate-900">{p.nome}</h3>}
            <div className="space-y-3">
              {qs.filter((q) => q.percorso_id === p.id).map((q) => {
                const st = race.quote_stato?.[q.id];
                const multi = (q.fasce || []).length > 1;
                const tid = `race-price-${qs.indexOf(q)}`;
                return (
                  <div key={q.id} className={`rounded-xl border p-4 ${q.attiva === false ? "border-slate-200 bg-slate-50 opacity-70" : "border-slate-200 bg-white"}`} data-testid={tid}>
                    <div className="grid gap-3 sm:grid-cols-12">
                      <Field label="Nome della quota" className="sm:col-span-4"><input className={inputCls} value={q.nome} onChange={(e) => set(q.id, "nome", e.target.value)} data-testid={`${tid}-nome`} /></Field>
                      {!multi && <Field label="Prezzo €" className="sm:col-span-2"><input type="number" min="0" step="0.5" className={inputCls} value={q.fasce?.[0]?.prezzo ?? 0} onChange={(e) => set(q.id, "fasce", [{ prezzo: Number(e.target.value) || 0 }])} data-testid={`${tid}-prezzo`} /></Field>}
                      {multi && <div className="sm:col-span-2"><span className="mb-1.5 block text-sm font-semibold text-slate-700">Prezzo attuale</span><div className="flex h-11 items-center font-display text-lg font-bold text-slate-900" data-testid={`${tid}-attuale`}>{eur(st?.prezzo ?? q.fasce[0].prezzo)}</div></div>}
                      <Field label="Vale per" className="sm:col-span-3">
                        <select className={inputCls} value={q.tipo === "pacchetto" ? "pacchetto" : "singola"} onChange={(e) => patch("quote", qs.map((x) => (x.id === q.id ? { ...x, tipo: e.target.value, persone: e.target.value === "pacchetto" ? Math.max(2, x.persone || 4) : 1 } : x)))} data-testid={`${tid}-tipo`}>
                          <option value="singola">Una persona</option><option value="pacchetto">Pacchetto (famiglia o gruppo)</option>
                        </select>
                      </Field>
                      {q.tipo === "pacchetto" && <Field label="Persone comprese" className="sm:col-span-2"><input type="number" min="2" max="100" className={inputCls} value={q.persone} onChange={(e) => set(q.id, "persone", Math.max(2, Number(e.target.value) || 2))} data-testid={`${tid}-persone`} /></Field>}
                      <div className="flex items-end justify-end gap-1 sm:col-span-1 sm:col-start-12">
                        <button type="button" onClick={() => patch("quote", qs.filter((x) => x.id !== q.id))} title="Elimina quota" aria-label={`Elimina ${q.nome}`} className="grid h-11 w-11 place-items-center rounded-lg text-slate-400 hover:bg-red-50 hover:text-red-600" data-testid={`${tid}-del`}><Trash2 className="h-4 w-4" /></button>
                      </div>
                    </div>
                    {q.tipo !== "pacchetto" && (
                      <div className="mt-3 flex flex-wrap items-end gap-3">
                        <Field label="Età minima"><input type="number" min="0" className={`${inputCls} w-28`} value={q.eta_min ?? ""} placeholder="—" onChange={(e) => set(q.id, "eta_min", num(e.target.value))} data-testid={`${tid}-etamin`} /></Field>
                        <Field label="Età massima"><input type="number" min="0" className={`${inputCls} w-28`} value={q.eta_max ?? ""} placeholder="—" onChange={(e) => set(q.id, "eta_max", num(e.target.value))} data-testid={`${tid}-etamax`} /></Field>
                        <span className="pb-3 text-xs text-slate-500">Esempio: quota Bambino fino a 13 anni. L'età è calcolata alla data dell'evento.</span>
                      </div>
                    )}
                    {adv && (p.categorie || []).length > 0 && (
                      <Field label="Riservata alla categoria" className="mt-3 max-w-xs"><select className={inputCls} value={q.categoria_id || ""} onChange={(e) => set(q.id, "categoria_id", e.target.value || null)}><option value="">Tutte le categorie</option>{p.categorie.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}</select></Field>
                    )}
                    <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2">
                      <button type="button" onClick={() => setOpen((o) => ({ ...o, [q.id]: !(o[q.id] ?? multi) }))} className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-700 hover:text-slate-900" aria-expanded={open[q.id] ?? multi} data-testid={`${tid}-tiers-toggle`}>
                        <TrendingUp className="h-4 w-4 text-[#ff5a3c]" />Aumento automatico del prezzo{(open[q.id] ?? multi) ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                      </button>
                      <Toggle checked={q.attiva !== false} onChange={(v) => set(q.id, "attiva", v)} label="In vendita" testid={`${tid}-attiva`} />
                      {st && <span className="inline-flex items-center gap-1 text-xs text-slate-500" data-testid={`${tid}-vendute`}><UsersIcon className="h-3.5 w-3.5" />{st.vendute} vendute{st.prossima && <> · poi {eur(st.prossima.prezzo)}{st.fino_al ? ` dal ${itDate(st.fino_al)}` : ""}{st.posti_rimasti != null ? `${st.fino_al ? " o" : ""} tra ${st.posti_rimasti} iscrizioni` : ""}</>}</span>}
                    </div>
                    {(race.prodotti_catalogo || []).length > 0 && <div className="mt-3 flex flex-wrap items-center gap-2" data-testid={`${tid}-inclusi`}><span className="text-sm font-semibold text-slate-700">Prodotti inclusi nella quota:</span>
                      {race.prodotti_catalogo.map((pr) => { const on = (q.inclusi || []).includes(pr.id); return <button key={pr.id} type="button" aria-pressed={on} onClick={() => set(q.id, "inclusi", on ? q.inclusi.filter((x) => x !== pr.id) : [...(q.inclusi || []), pr.id])} className={`rounded-full border px-3 py-1 text-xs font-semibold ${on ? "border-[#ff5a3c] bg-[#ff5a3c]/10 text-slate-900" : "border-slate-300 bg-white text-slate-500"}`} data-testid={`${tid}-incl-${pr.nome}`}>{on ? "✓ " : ""}{pr.nome}</button>; })}</div>}
                    {(open[q.id] ?? multi) && <Tiers q={q} state={st} onChange={(f) => set(q.id, "fasce", f)} testid={tid} />}
                  </div>
                );
              })}
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              <Btn variant="ghost" onClick={() => add(p.id)} data-testid={`race-price-add-${p.id}`}><Plus className="h-4 w-4" />Aggiungi quota</Btn>
              <Btn variant="ghost" onClick={() => add(p.id, { nome: "Pacchetto famiglia", tipo: "pacchetto", persone: 4, fasce: [{ prezzo: 25 }] })} data-testid={`race-price-addpack-${p.id}`}><UsersIcon className="h-4 w-4" />Aggiungi pacchetto famiglia</Btn>
            </div>
          </div>
        ))}
      </div>
    </Card>
  );
}
