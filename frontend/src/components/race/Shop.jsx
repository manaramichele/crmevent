import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Plus, Pencil, Copy, Trash2, Search, Download, Check, Undo2, ShoppingBag, PackageCheck, X } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { fileUrl } from "@/components/crm";
import { ImageUpload } from "@/components/media/Media";
import { eur, rid } from "@/lib/race";
import { Card, Btn, Field, Toggle, inputCls, selCls } from "@/components/race/ui";

const fail = (e) => toast.error(formatApiError(e.response?.data?.detail), { duration: 8000 });
const numOrNull = (v) => (v === "" || v == null ? null : Number(v));
const CONSEGNA = { da_consegnare: ["Da consegnare", "bg-amber-100 text-amber-800"], parziale: ["Consegnato parzialmente", "bg-sky-100 text-sky-800"], consegnato: ["Consegnato", "bg-emerald-100 text-emerald-800"], annullato: ["Annullato", "bg-slate-100 text-slate-500"] };
const PAGAMENTO = { pagato: "Pagato", non_dovuto: "Gratuito", in_attesa: "In attesa di pagamento", fallito: "Pagamento non riuscito", rimborsato: "Rimborsato", rimborsato_parziale: "Rimborsato in parte" };
const Tag = ({ map, value, testid }) => { const [l, c] = map[value] || [value, "bg-slate-100 text-slate-600"]; return <span className={`inline-block whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-bold ${c}`} data-testid={testid}>{l}</span>; };
const EMPTY = { tipo: "prodotto", nome: "", categoria: "", descrizione: "", immagine_url: "", prezzo: 0, iva: null, disponibilita: null, max_per_ordine: null, varianti: [], vendita_dal: "", vendita_al: "", percorsi: [], ordine: 0, attivo: true, ritiro: "", per: "ordine" };
const stockLabel = (r) => (r == null ? "Senza limite" : r === 0 ? "Esaurito" : `${r} disponibili`);

function ProductForm({ race, initial, onClose, onSaved }) {
  const [p, setP] = useState({ ...EMPTY, ...initial });
  const [more, setMore] = useState(false);
  const [busy, setBusy] = useState(false);
  const set = (k, v) => setP((o) => ({ ...o, [k]: v }));
  const setV = (i, k, v) => set("varianti", p.varianti.map((x, j) => (j === i ? { ...x, [k]: v } : x)));
  const save = async () => {
    if (!p.nome.trim()) { toast.error("Scrivi il nome del prodotto"); return; }
    setBusy(true);
    const body = { ...p, prezzo: Number(p.prezzo) || 0, iva: numOrNull(p.iva), disponibilita: numOrNull(p.disponibilita), max_per_ordine: numOrNull(p.max_per_ordine), ordine: Number(p.ordine) || 0, immagine_url: p.immagine_url || null, vendita_dal: p.vendita_dal || null, vendita_al: p.vendita_al || null,
      varianti: p.varianti.filter((v) => v.nome.trim()).map((v) => ({ id: v.id, nome: v.nome, prezzo: numOrNull(v.prezzo), disponibilita: numOrNull(v.disponibilita) })) };
    try { if (p.id) await api.put(`/race/products/${p.id}`, body); else await api.post(`/race/events/${race.id}/products`, body); toast.success("Prodotto salvato"); onSaved(); } catch (e) { fail(e); }
    setBusy(false);
  };
  return (
    <Card title={p.id ? "Modifica prodotto" : "Nuovo prodotto o servizio"} testid="shop-form" action={<button type="button" onClick={onClose} aria-label="Chiudi" className="rounded p-2 text-slate-400 hover:bg-slate-100" data-testid="shop-form-close"><X className="h-4 w-4" /></button>}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Nome"><input className={inputCls} value={p.nome} onChange={(e) => set("nome", e.target.value)} placeholder="Es. Cappello Babbo Natale" data-testid="shop-f-nome" /></Field>
        <Field label="Prezzo (€)" hint="Scrivi 0 per un prodotto gratuito"><input type="number" min="0" step="0.5" className={inputCls} value={p.prezzo} onChange={(e) => set("prezzo", e.target.value)} data-testid="shop-f-prezzo" /></Field>
        <Field label="Tipo"><select className={inputCls} value={p.tipo} onChange={(e) => set("tipo", e.target.value)} data-testid="shop-f-tipo"><option value="prodotto">Prodotto (merchandising)</option><option value="servizio">Servizio aggiuntivo</option></select></Field>
        <Field label="Quantità disponibile" hint="Lascia vuoto se non c'è un limite"><input type="number" min="0" className={inputCls} value={p.disponibilita ?? ""} onChange={(e) => set("disponibilita", e.target.value)} placeholder="Senza limite" data-testid="shop-f-disponibilita" /></Field>
        <Field label="Descrizione breve" className="sm:col-span-2"><input className={inputCls} maxLength={300} value={p.descrizione} onChange={(e) => set("descrizione", e.target.value)} data-testid="shop-f-descrizione" /></Field>
        <Field label="Immagine" className="sm:col-span-2"><ImageUpload value={p.immagine_url || ""} onChange={(u) => set("immagine_url", u)} testid="shop-f-immagine" noun="immagine" /></Field>
      </div>
      <div className="mt-5">
        <p className="text-sm font-semibold text-slate-700">Varianti <span className="font-normal text-slate-500">(facoltative: taglie, colori…)</span></p>
        <div className="mt-2 space-y-2">{p.varianti.map((v, i) => (
          <div key={v.id || i} className="grid grid-cols-[1fr_5.5rem_6.5rem_2.5rem] items-center gap-2" data-testid={`shop-f-var-${i}`}>
            <input className={inputCls} value={v.nome} onChange={(e) => setV(i, "nome", e.target.value)} placeholder="Es. Adulto M" aria-label="Nome variante" data-testid={`shop-f-var-${i}-nome`} />
            <input type="number" min="0" step="0.5" className={inputCls} value={v.prezzo ?? ""} onChange={(e) => setV(i, "prezzo", e.target.value)} placeholder="Prezzo" aria-label="Prezzo variante" title="Vuoto = prezzo del prodotto" data-testid={`shop-f-var-${i}-prezzo`} />
            <input type="number" min="0" className={inputCls} value={v.disponibilita ?? ""} onChange={(e) => setV(i, "disponibilita", e.target.value)} placeholder="Quantità" aria-label="Disponibilità variante" title="Vuoto = senza limite" data-testid={`shop-f-var-${i}-disp`} />
            <button type="button" onClick={() => set("varianti", p.varianti.filter((_, j) => j !== i))} aria-label="Elimina variante" className="rounded p-2 text-slate-400 hover:bg-red-50 hover:text-red-600"><Trash2 className="h-4 w-4" /></button>
          </div>))}</div>
        <button type="button" onClick={() => set("varianti", [...p.varianti, { id: rid(), nome: "", prezzo: null, disponibilita: null }])} className="mt-2 inline-flex items-center gap-1 text-sm font-semibold text-[#e94a2d]" data-testid="shop-f-var-add"><Plus className="h-4 w-4" />Aggiungi variante</button>
        {p.varianti.length > 0 && <p className="mt-1 text-xs text-slate-500">Prezzo vuoto = prezzo del prodotto. Quantità vuota = senza limite.</p>}
      </div>
      <button type="button" onClick={() => setMore(!more)} className="mt-5 text-sm font-semibold text-slate-600 underline-offset-2 hover:underline" aria-expanded={more} data-testid="shop-f-more">{more ? "Nascondi altre impostazioni" : "Altre impostazioni (IVA, date di vendita, percorsi, ritiro…)"}</button>
      {more && <div className="mt-4 grid gap-4 sm:grid-cols-2" data-testid="shop-f-advanced">
        <Field label="Categoria"><input className={inputCls} value={p.categoria} onChange={(e) => set("categoria", e.target.value)} placeholder="Es. Abbigliamento" data-testid="shop-f-categoria" /></Field>
        <Field label="Aliquota IVA (%)" hint="Solo se applicabile"><input type="number" min="0" max="100" className={inputCls} value={p.iva ?? ""} onChange={(e) => set("iva", e.target.value)} data-testid="shop-f-iva" /></Field>
        <Field label="Quantità massima per ordine"><input type="number" min="1" className={inputCls} value={p.max_per_ordine ?? ""} onChange={(e) => set("max_per_ordine", e.target.value)} placeholder="Senza limite" data-testid="shop-f-max" /></Field>
        <Field label="Posizione nella pagina" hint="I numeri più bassi compaiono prima"><input type="number" min="0" className={inputCls} value={p.ordine} onChange={(e) => set("ordine", e.target.value)} data-testid="shop-f-ordine" /></Field>
        <Field label="In vendita dal"><input type="date" className={inputCls} value={p.vendita_dal || ""} onChange={(e) => set("vendita_dal", e.target.value)} data-testid="shop-f-dal" /></Field>
        <Field label="In vendita fino al"><input type="date" className={inputCls} value={p.vendita_al || ""} onChange={(e) => set("vendita_al", e.target.value)} data-testid="shop-f-al" /></Field>
        <Field label="Si acquista"><select className={inputCls} value={p.per} onChange={(e) => set("per", e.target.value)} data-testid="shop-f-per"><option value="ordine">Per l'intero ordine</option><option value="partecipante">Per un partecipante specifico</option></select></Field>
        {(race.percorsi || []).length > 1 && <Field label="Disponibile per i percorsi" hint="Nessuna selezione = tutti"><div className="flex flex-wrap gap-2">{race.percorsi.map((c) => { const on = p.percorsi.includes(c.id); return <button key={c.id} type="button" aria-pressed={on} onClick={() => set("percorsi", on ? p.percorsi.filter((x) => x !== c.id) : [...p.percorsi, c.id])} className={`rounded-full border px-3 py-1 text-sm font-semibold ${on ? "border-[#ff5a3c] bg-[#ff5a3c]/10 text-slate-900" : "border-slate-300 text-slate-600"}`}>{c.nome}</button>; })}</div></Field>}
        <Field label="Modalità e informazioni per il ritiro" className="sm:col-span-2"><input className={inputCls} value={p.ritiro} onChange={(e) => set("ritiro", e.target.value)} placeholder="Es. Al ritiro del pettorale" data-testid="shop-f-ritiro" /></Field>
      </div>}
      <div className="mt-5 flex flex-wrap items-center gap-4"><Btn onClick={save} disabled={busy} data-testid="shop-f-save">Salva</Btn><Toggle checked={p.attivo} onChange={(v) => set("attivo", v)} label="In vendita" testid="shop-f-attivo" /></div>
    </Card>);
}

function Catalog({ race, onChange }) {
  const [rows, setRows] = useState(null);
  const [edit, setEdit] = useState(null);
  const load = useCallback(() => api.get(`/race/events/${race.id}/products`).then(({ data }) => setRows(data)).catch(fail), [race.id]);
  useEffect(() => { load(); }, [load]);
  const done = () => { setEdit(null); load(); onChange?.(); };
  const act = async (fn, msg) => { try { await fn(); if (msg) toast.success(msg); done(); } catch (e) { fail(e); } };
  if (edit) return <ProductForm race={race} initial={edit} onClose={() => setEdit(null)} onSaved={done} />;
  return (
    <div className="space-y-4" data-testid="shop-catalog">
      <div className="flex flex-wrap items-center justify-between gap-3"><p className="text-sm text-slate-500">Prodotti e servizi che i partecipanti possono aggiungere durante l'iscrizione. Puoi anche includerli in una quota da «Prezzi e promozioni».</p><Btn onClick={() => setEdit({})} data-testid="shop-new"><Plus className="h-4 w-4" />Nuovo prodotto</Btn></div>
      {race.pagamenti_online === "off" && <p className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900" data-testid="shop-free-only"><b>Pagamenti online non ancora attivi:</b> per ora i partecipanti vedono solo i prodotti gratuiti. Quelli a pagamento saranno acquistabili con l'attivazione dei pagamenti online.</p>}
      {rows === null ? <div className="h-32 animate-pulse rounded-2xl bg-slate-100" /> : rows.length === 0 ? <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500" data-testid="shop-empty">Non hai ancora creato prodotti o servizi. Senza prodotti, i partecipanti non vedono il passaggio «Personalizza la tua partecipazione».</div> : (
        <ul className="space-y-2">{rows.map((p) => (
          <li key={p.id} className={`flex flex-wrap items-center gap-3 rounded-2xl border bg-white p-3 ${p.attivo ? "border-slate-200" : "border-slate-200 opacity-60"}`} data-testid={`shop-row-${p.nome}`}>
            {p.immagine_url ? <img src={fileUrl(p.immagine_url)} alt="" className="h-14 w-14 rounded-xl object-cover" /> : <div className="grid h-14 w-14 place-items-center rounded-xl bg-slate-100 text-slate-400"><ShoppingBag className="h-5 w-5" /></div>}
            <div className="min-w-0 flex-1"><p className="font-semibold text-slate-900">{p.nome} <span className="ml-1 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-slate-500">{p.tipo === "servizio" ? "Servizio" : "Prodotto"}</span></p>
              <p className="text-xs text-slate-500">{p.varianti.length ? p.varianti.map((v) => `${v.nome}: ${stockLabel(v.residuo).toLowerCase()}`).join(" · ") : stockLabel(p.residuo)}{p.impegnati ? ` · ${p.impegnati} venduti o riservati` : ""}</p></div>
            <span className="font-display font-bold text-slate-900">{eur(p.prezzo)}</span>
            <Toggle checked={p.attivo} onChange={(v) => act(() => api.put(`/race/products/${p.id}`, { ...p, attivo: v }))} label="" testid={`shop-toggle-${p.nome}`} />
            <span className="flex gap-1">
              <button type="button" onClick={() => setEdit(p)} title="Modifica" aria-label={`Modifica ${p.nome}`} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" data-testid={`shop-edit-${p.nome}`}><Pencil className="h-4 w-4" /></button>
              <button type="button" onClick={() => act(() => api.post(`/race/products/${p.id}/duplicate`), "Prodotto duplicato: attivalo quando è pronto")} title="Duplica" aria-label={`Duplica ${p.nome}`} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" data-testid={`shop-dup-${p.nome}`}><Copy className="h-4 w-4" /></button>
              <button type="button" onClick={() => window.confirm(`Eliminare «${p.nome}»?`) && act(() => api.delete(`/race/products/${p.id}`), "Prodotto eliminato")} title="Elimina" aria-label={`Elimina ${p.nome}`} className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600" data-testid={`shop-del-${p.nome}`}><Trash2 className="h-4 w-4" /></button>
            </span>
          </li>))}</ul>)}
    </div>);
}

function OrderCard({ o, onChange, pickup }) {
  const [busy, setBusy] = useState(false);
  const post = async (path, body, msg) => { setBusy(true); try { const { data } = await api.post(`/race/shop/orders/${o.id}/${path}`, body); toast.success(msg); onChange(data); } catch (e) { fail(e); onChange(null); } setBusy(false); };
  const left = (l) => l.quantita - (l.annullati || 0);
  const open = o.prodotti.filter((l) => left(l) > (l.consegnati || 0));
  const deliver = (lines, all) => post("delivery", { righe: lines.map((l) => ({ id: l.id, consegnati: all ? left(l) : 0, prima: l.consegnati || 0 })) }, all ? "Consegna registrata" : "Consegna annullata");
  const refund = (l) => {
    const max = left(l) - (l.consegnati || 0);
    const q = max === 1 ? 1 : Number(window.prompt(`Quanti «${l.nome}» vuoi annullare? (massimo ${max})`, String(max)));
    if (!q || q < 1 || q > max) return;
    if (!window.confirm(`Annullare ${q} × ${l.nome}${l.variante ? ` · ${l.variante}` : ""}?\n\n${l.prezzo > 0 ? `Importo da rimborsare: ${eur(l.prezzo * q)}. ${o.simulato ? "Ordine di prova: nessun rimborso reale." : "Il rimborso viene registrato: l'accredito automatico sarà disponibile con i pagamenti online."}\n` : ""}La quantità torna disponibile per altri acquisti.`)) return;
    post("refund", { righe: [{ id: l.id, quantita: q }], ripristina: true }, "Prodotto annullato");
  };
  return (
    <article className="rounded-2xl border border-slate-200 bg-white p-4" data-testid={`shop-order-${o.numero}`}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div><p className="font-display text-base font-bold text-slate-900">{o.buyer.nome} {o.buyer.cognome} <span className="ml-1 font-mono text-xs font-normal text-slate-500">Ordine {o.numero}</span></p>
          <p className="text-xs text-slate-500">{o.partecipanti.map((g) => `${g.nome} ${g.cognome}${g.pettorale != null ? ` (pettorale ${g.pettorale})` : ""}`).join(" · ")}</p></div>
        <div className="flex flex-wrap items-center gap-2"><span className="text-xs font-semibold text-slate-500" data-testid={`shop-order-pay-${o.numero}`}>{PAGAMENTO[o.pagamento] || o.pagamento}{o.simulato ? " (prova)" : ""}</span>{o.consegna && <Tag map={CONSEGNA} value={o.consegna} testid={`shop-order-state-${o.numero}`} />}</div>
      </div>
      {o.prodotti.length === 0 ? <p className="mt-3 text-sm text-slate-500" data-testid="shop-order-noproducts">Nessun prodotto da consegnare per questa iscrizione.</p> : (
        <ul className="mt-3 divide-y divide-slate-100">{o.prodotti.map((l) => { const n = left(l); const done = n > 0 && (l.consegnati || 0) >= n; return (
          <li key={l.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm" data-testid={`shop-line-${l.id}`}>
            <div className={n === 0 ? "text-slate-400 line-through" : ""}><p className="font-semibold">{l.quantita} × {l.nome}{l.variante ? ` · ${l.variante}` : ""}{l.incluso && <span className="ml-1.5 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-slate-500 no-underline">Incluso</span>}</p>
              <p className="text-xs text-slate-500">{[l.partecipante && `per ${l.partecipante}`, !l.incluso && eur(l.prezzo * n), l.annullati ? `${l.annullati} annullati` : null].filter(Boolean).join(" · ")}</p></div>
            {o.stato === "confermato" && n > 0 && <span className="flex items-center gap-1">
              {done ? <><span className="inline-flex items-center gap-1 text-xs font-bold text-emerald-700"><Check className="h-4 w-4" />Consegnato</span><button type="button" disabled={busy} onClick={() => window.confirm(`Annullare la consegna di ${l.nome}?`) && deliver([l], false)} title="Annulla consegna" aria-label={`Annulla consegna di ${l.nome}`} className="rounded p-2 text-slate-400 hover:bg-slate-100" data-testid={`shop-undeliver-${l.id}`}><Undo2 className="h-4 w-4" /></button></>
                : <><Btn variant="ghost" className="!h-9" disabled={busy} onClick={() => deliver([l], true)} data-testid={`shop-deliver-${l.id}`}><PackageCheck className="h-4 w-4" />Consegna</Btn>
                  {!pickup && <button type="button" disabled={busy} onClick={() => refund(l)} title="Annulla e rimborsa" aria-label={`Annulla ${l.nome}`} className="rounded p-2 text-slate-400 hover:bg-red-50 hover:text-red-600" data-testid={`shop-refund-${l.id}`}><Trash2 className="h-4 w-4" /></button>}</>}
            </span>}
          </li>); })}</ul>)}
      {o.stato === "confermato" && open.length > 1 && <Btn className="mt-3 w-full sm:w-auto" disabled={busy} onClick={() => deliver(open, true)} data-testid={`shop-deliver-all-${o.numero}`}><PackageCheck className="h-4 w-4" />Consegna tutto ({open.reduce((a, l) => a + left(l) - (l.consegnati || 0), 0)} pezzi)</Btn>}
    </article>);
}

function Orders({ race, pickup }) {
  const [q, setQ] = useState("");
  const [stato, setStato] = useState("");
  const [rows, setRows] = useState(pickup ? [] : null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (pickup && !q.trim()) { setRows([]); return undefined; }
    const t = setTimeout(() => api.get(`/race/events/${race.id}/shop/orders`, { params: { q: q || undefined, consegna: stato || undefined, ritiro: pickup || undefined } }).then(({ data }) => setRows(data)).catch(fail), 300);
    return () => clearTimeout(t);
  }, [race.id, q, stato, pickup, tick]);
  const upd = (d) => (d ? setRows((old) => old.map((o) => (o.id === d.id ? d : o))) : setTick((t) => t + 1));
  return (
    <div className="space-y-3" data-testid={pickup ? "shop-pickup" : "shop-orders"}>
      {pickup && <p className="text-sm text-slate-500">Cerca il partecipante al banco del ritiro: vedi subito cosa ha acquistato e confermi la consegna.</p>}
      <div className="flex flex-wrap gap-2">
        <div className="relative w-full sm:flex-1"><Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" /><input autoFocus={pickup} className={`${inputCls} pl-9 ${pickup ? "!h-14 !text-lg" : ""}`} placeholder={pickup ? "Nome, pettorale, codice, numero ordine o QR Code…" : "Cerca per nome, ordine, codice o pettorale…"} value={q} onChange={(e) => setQ(e.target.value)} data-testid={pickup ? "shop-pickup-search" : "shop-orders-search"} /></div>
        {!pickup && <select className={selCls} value={stato} onChange={(e) => setStato(e.target.value)} aria-label="Stato consegna" data-testid="shop-orders-state"><option value="">Tutte le consegne</option>{Object.entries(CONSEGNA).map(([k, [l]]) => <option key={k} value={k}>{l}</option>)}</select>}
      </div>
      {rows === null ? <div className="h-32 animate-pulse rounded-2xl bg-slate-100" /> : rows.length === 0 ? <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500" data-testid="shop-orders-empty">{pickup ? (q.trim() ? "Nessuna iscrizione confermata trovata." : "Scrivi un nome o un numero, oppure leggi il QR Code dell'iscrizione con un lettore.") : "Nessun ordine con prodotti."}</div>
        : rows.map((o) => <OrderCard key={o.id} o={o} onChange={upd} pickup={pickup} />)}
    </div>);
}

function Summary({ race }) {
  const [d, setD] = useState(null);
  useEffect(() => { api.get(`/race/events/${race.id}/shop/summary`).then(({ data }) => setD(data)).catch(fail); }, [race.id]);
  const exp = async (tipo, formato) => { try { const res = await api.get(`/race/events/${race.id}/shop/export`, { params: { tipo, formato }, responseType: "blob" }); const a = document.createElement("a"); a.href = URL.createObjectURL(res.data); a.download = `${tipo}-prodotti-${race.slug}.${formato}`; a.click(); URL.revokeObjectURL(a.href); } catch { toast.error("Esportazione non riuscita. Riprova."); } };
  if (!d) return <div className="h-40 animate-pulse rounded-2xl bg-slate-100" />;
  const t = d.totali;
  const S = ({ l, v, id }) => <div className="rounded-xl border border-slate-200 bg-white p-4" data-testid={id}><div className="text-xs font-semibold uppercase tracking-wide text-slate-500">{l}</div><div className="mt-1 font-display text-2xl font-extrabold text-slate-900">{v}</div></div>;
  return (
    <div className="space-y-4" data-testid="shop-summary">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5"><S id="shop-sum-venduti" l="Prodotti venduti" v={t.venduti} /><S id="shop-sum-merch" l="Incasso merchandising" v={eur(t.incasso_prodotti)} /><S id="shop-sum-servizi" l="Incasso servizi" v={eur(t.incasso_servizi)} /><S id="shop-sum-da" l="Da consegnare" v={t.da_consegnare} /><S id="shop-sum-ok" l="Consegnati" v={t.consegnati} /></div>
      {d.esauriti.length > 0 && <p className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900" data-testid="shop-sum-esauriti"><b>Esauriti:</b> {d.esauriti.join(", ")}</p>}
      <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white table-scroll"><table className="w-full text-sm"><thead><tr className="border-b border-slate-200 bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">{["Prodotto", "Variante", "Venduti", "Consegnati", "Da consegnare", "Residuo", "Incasso"].map((h) => <th key={h} className="whitespace-nowrap px-4 py-3">{h}</th>)}</tr></thead>
        <tbody>{d.vendite.length === 0 ? <tr><td colSpan={7} className="px-4 py-8 text-center text-slate-400">Nessuna vendita confermata.</td></tr> : d.vendite.map((v, i) => <tr key={i} className="border-b border-slate-100 last:border-0"><td className="px-4 py-3 font-semibold text-slate-900">{v.nome}</td><td className="px-4 py-3">{v.variante || "—"}</td><td className="px-4 py-3">{v.venduti}{v.inclusi ? <span className="text-xs text-slate-500"> ({v.inclusi} inclusi)</span> : null}</td><td className="px-4 py-3">{v.consegnati}</td><td className="px-4 py-3">{v.da_consegnare}</td><td className="px-4 py-3">{v.residuo ?? "Senza limite"}</td><td className="px-4 py-3">{eur(v.incasso)}</td></tr>)}</tbody></table></div>
      <div className="flex flex-wrap items-center gap-2 text-sm"><Btn variant="ghost" onClick={() => exp("ordini", "xlsx")} data-testid="shop-export-ordini"><Download className="h-4 w-4" />Esporta ordini</Btn><button type="button" className="font-semibold text-slate-500 hover:underline" onClick={() => exp("ordini", "csv")} data-testid="shop-export-ordini-csv">CSV</button>
        <Btn variant="ghost" onClick={() => exp("quantita", "xlsx")} data-testid="shop-export-quantita"><Download className="h-4 w-4" />Esporta quantità</Btn><button type="button" className="font-semibold text-slate-500 hover:underline" onClick={() => exp("quantita", "csv")} data-testid="shop-export-quantita-csv">CSV</button></div>
    </div>);
}

const VIEWS = [["catalogo", "Catalogo"], ["ordini", "Ordini"], ["consegna", "Consegna"], ["riepilogo", "Riepilogo"]];
export function ShopPanel({ race, onCatalogChange }) {
  const [view, setView] = useState("catalogo");
  return (
    <div className="space-y-4" data-testid="shop-panel">
      <div className="inline-flex flex-wrap gap-1 rounded-xl bg-slate-100 p-1" role="tablist" aria-label="Prodotti e servizi">{VIEWS.map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={view === k} onClick={() => setView(k)} className={`rounded-lg px-3 py-1.5 text-sm font-semibold ${view === k ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-800"}`} data-testid={`shop-view-${k}`}>{l}</button>)}</div>
      {view === "catalogo" && <Catalog race={race} onChange={onCatalogChange} />}
      {view === "ordini" && <Orders race={race} />}
      {view === "consegna" && <Orders race={race} pickup />}
      {view === "riepilogo" && <Summary race={race} />}
    </div>);
}
