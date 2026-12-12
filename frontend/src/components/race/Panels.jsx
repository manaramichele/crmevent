import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Copy, ExternalLink, QrCode, Code2, Rocket, Lock, Unlock, CreditCard, Info, Download, Search, Ban, Pencil, Check, X } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { eur, itDate } from "@/lib/race";
import { Card, Btn, Pill, inputCls, selCls } from "@/components/race/ui";

const copy = (t, msg) => navigator.clipboard.writeText(t).then(() => toast.success(msg)).catch(() => toast.error("Copia non riuscita: seleziona il testo e copialo a mano"));

export function PaymentsInfo({ race, patch }) {
  return (
    <Card title="Pagamenti" subtitle="Come vengono incassate le quote di iscrizione." testid="race-payments">
      {race.paid && race.pagamenti_online === "off" ? (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900" role="alert" data-testid="race-payments-off">
          <p className="flex items-center gap-2 font-bold"><Info className="h-4 w-4" />Pagamenti online non ancora disponibili</p>
          <p className="mt-1">Per ora puoi pubblicare solo <b>iscrizioni gratuite</b>. Hai impostato quote a pagamento: porta i prezzi a 0 per pubblicare. Ti avviseremo appena potrai collegare il conto corrente e incassare online.</p>
        </div>
      ) : race.paid ? (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900" data-testid="race-payments-prova">
          <p className="flex items-center gap-2 font-bold"><Info className="h-4 w-4" />Modalità prova</p>
          <p className="mt-1">Hai impostato quote a pagamento. Il collegamento del tuo conto corrente per incassare online sarà disponibile a breve: per ora chi si iscrive vede un <b>pagamento di prova</b>, senza alcun addebito reale. Le iscrizioni gratuite sono già effettive.</p>
        </div>
      ) : (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900" data-testid="race-payments-free"><p className="font-bold">Iscrizioni gratuite</p><p className="mt-1">Non serve configurare nulla: le iscrizioni vengono confermate subito.</p></div>
      )}
      <div className="mt-5">
        <span className="mb-2 block text-sm font-semibold text-slate-700">Chi sostiene le commissioni del servizio?</span>
        <div className="grid gap-2 sm:grid-cols-2" role="radiogroup">
          {[["partecipante", "Il partecipante", "Le commissioni si aggiungono al totale, mostrate in chiaro prima del pagamento"], ["organizzatore", "L'organizzatore", "Il partecipante paga solo la quota; le commissioni sono detratte dall'incasso"]].map(([v, l, d]) => {
            const on = (race.pagamenti?.commissioni_a_carico || "partecipante") === v;
            return <button key={v} type="button" role="radio" aria-checked={on} onClick={() => { patch("commissioni_a_carico", v); patch("pagamenti", { ...race.pagamenti, commissioni_a_carico: v }); }} data-testid={`race-fee-${v}`}
              className={`rounded-xl border p-3 text-left transition-colors ${on ? "border-[#ff5a3c] bg-[#ff5a3c]/5 ring-1 ring-[#ff5a3c]" : "border-slate-200 hover:bg-slate-50"}`}><span className="block text-sm font-bold text-slate-900">{l}</span><span className="block text-xs text-slate-500">{d}</span></button>;
          })}
        </div>
        <p className="mt-2 text-xs text-slate-500">Le commissioni di CRMEvent Race non sono ancora attive: questa scelta verrà applicata quando collegherai il conto corrente.</p>
      </div>
    </Card>
  );
}

export function PublishPanel({ race, setRace, flush }) {
  const [qr, setQr] = useState(null);
  const [busy, setBusy] = useState(false);
  const sd = race.sottodominio_info || {};
  const url = race.sottodominio && sd.attivo ? race.public_url : `${window.location.origin}/iscrizioni/${race.slug}`;
  const [sub, setSub] = useState(race.sottodominio || "");
  const [subMsg, setSubMsg] = useState(null);
  const saveSub = async () => {
    const name = sub.trim().toLowerCase();
    try {
      if (name) { const { data } = await api.get("/race/subdomain/check", { params: { name, rid: race.id } }); if (!data.available) { setSubMsg({ ok: false, t: data.reason }); return; } }
      const { data } = await api.put(`/race/events/${race.id}`, { sottodominio: name || null }); setRace(data); setSub(data.sottodominio || "");
      setSubMsg({ ok: true, t: name ? (sd.attivo ? "Indirizzo salvato e attivo" : "Indirizzo riservato per il tuo evento") : "Indirizzo rimosso" });
    } catch (e) { setSubMsg({ ok: false, t: formatApiError(e.response?.data?.detail) }); }
  };
  const embed = `<iframe src="${url}?embed=1" style="width:100%;min-height:900px;border:0" title="Iscrizioni ${race.evento?.nome || ""}"></iframe>`;
  useEffect(() => { let u; api.get(`/race/events/${race.id}/qr.png`, { responseType: "blob", params: { origin: window.location.origin } }).then(({ data }) => { u = URL.createObjectURL(data); setQr(u); }).catch(() => {}); return () => u && URL.revokeObjectURL(u); }, [race.id]);
  const setStato = async (stato) => {
    setBusy(true);
    try { if (!(await flush())) return; const { data } = await api.post(`/race/events/${race.id}/stato`, { stato }); setRace(data); toast.success(stato === "pubblicato" ? "Iscrizioni pubblicate" : stato === "chiuso" ? "Iscrizioni chiuse" : "Evento riportato in bozza"); }
    catch (e) { toast.error(formatApiError(e.response?.data?.detail)); } finally { setBusy(false); }
  };
  return (
    <Card title="Pubblicazione" testid="race-publish" action={<Pill value={race.stato} testid="race-stato" />}>
      {race.stato === "bozza" && <p className="mb-4 rounded-lg bg-slate-50 p-3 text-sm text-slate-600">La pagina di iscrizione non è ancora visibile al pubblico. Puoi vederne l'anteprima dopo la pubblicazione; potrai sempre chiudere le iscrizioni.</p>}
      <div className="grid gap-5 md:grid-cols-[1fr_auto]">
        <div className="space-y-4">
          <div>
            <span className="mb-1.5 block text-sm font-semibold text-slate-700">Link della pagina di iscrizione</span>
            <div className="flex gap-2"><input readOnly value={url} className={`${inputCls} font-mono text-sm`} onFocus={(e) => e.target.select()} data-testid="race-public-url" />
              <Btn variant="ghost" onClick={() => copy(url, "Link copiato")} data-testid="race-copy-link"><Copy className="h-4 w-4" /><span className="hidden sm:inline">Copia</span></Btn></div>
          </div>
          {sd.dominio && <div>
            <span className="mb-1.5 block text-sm font-semibold text-slate-700">Indirizzo web dedicato <span className="font-normal text-slate-400">(facoltativo)</span></span>
            <div className="flex gap-2"><div className="flex min-w-0 flex-1 items-center rounded-xl border border-slate-300 bg-white focus-within:ring-2 focus-within:ring-[#ff5a3c]/30"><input value={sub} onChange={(e) => { setSub(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, "")); setSubMsg(null); }} placeholder="nomeevento" aria-label="Indirizzo web dedicato" className="h-11 min-w-0 flex-1 rounded-l-xl bg-transparent px-3 font-mono text-sm outline-none" data-testid="race-subdomain" /><span className="shrink-0 pr-3 font-mono text-sm text-slate-500">.{sd.dominio}</span></div>
              <Btn variant="ghost" onClick={saveSub} disabled={(sub || "") === (race.sottodominio || "")} data-testid="race-subdomain-save">Salva</Btn></div>
            {subMsg && <p className={`mt-1 text-xs font-medium ${subMsg.ok ? "text-emerald-700" : "text-red-600"}`} role={subMsg.ok ? "status" : "alert"} data-testid="race-subdomain-msg">{subMsg.t}</p>}
            {!sd.attivo && <p className="mt-1 text-xs text-slate-500" data-testid="race-subdomain-note">Gli indirizzi dedicati saranno attivati a breve: intanto usa il link qui sopra, che funziona già.</p>}
          </div>}
          <div>
            <span className="mb-1.5 flex items-center gap-1.5 text-sm font-semibold text-slate-700"><Code2 className="h-4 w-4" />Codice per il sito dell'evento</span>
            <div className="flex gap-2"><input readOnly value={embed} className={`${inputCls} font-mono text-xs`} onFocus={(e) => e.target.select()} data-testid="race-embed" />
              <Btn variant="ghost" onClick={() => copy(embed, "Codice copiato")} data-testid="race-copy-embed"><Copy className="h-4 w-4" /></Btn></div>
          </div>
          <div className="flex flex-wrap gap-2 pt-1">
            {race.stato !== "pubblicato" && <Btn onClick={() => setStato("pubblicato")} disabled={busy} data-testid="race-publish-btn"><Rocket className="h-4 w-4" />{race.stato === "chiuso" ? "Riapri le iscrizioni" : "Pubblica iscrizioni"}</Btn>}
            {race.stato === "pubblicato" && <Btn variant="dark" onClick={() => window.open(url, "_blank", "noopener")} data-testid="race-open-public"><ExternalLink className="h-4 w-4" />Apri la pagina pubblica</Btn>}
            {race.stato === "pubblicato" && <Btn variant="ghost" onClick={() => setStato("chiuso")} disabled={busy} data-testid="race-close-btn"><Lock className="h-4 w-4" />Chiudi le iscrizioni</Btn>}
            {race.stato === "chiuso" && <Btn variant="ghost" onClick={() => window.open(url, "_blank", "noopener")}><ExternalLink className="h-4 w-4" />Vedi la pagina</Btn>}
          </div>
          {race.paid && (race.pagamenti_online === "off"
            ? <p className="flex items-start gap-2 text-xs font-semibold text-red-700" data-testid="race-publish-paid-off"><CreditCard className="mt-0.5 h-3.5 w-3.5 shrink-0" />I pagamenti online non sono ancora disponibili: per pubblicare imposta solo quote gratuite.</p>
            : <p className="flex items-start gap-2 text-xs text-amber-800"><CreditCard className="mt-0.5 h-3.5 w-3.5 shrink-0" />Le quote a pagamento vengono pubblicate in modalità prova: nessun addebito reale finché non colleghi il conto corrente.</p>)}
        </div>
        <div className="flex flex-col items-center gap-2">
          <div className="grid h-40 w-40 place-items-center rounded-xl border border-slate-200 bg-white p-2">{qr ? <img src={qr} alt="QR code della pagina di iscrizione" className="h-full w-full" data-testid="race-qr" /> : <QrCode className="h-10 w-10 text-slate-300" />}</div>
          {qr && <a href={qr} download={`qr-${race.slug}.png`} className="inline-flex items-center gap-1 text-xs font-semibold text-slate-600 hover:underline" data-testid="race-qr-download"><Download className="h-3.5 w-3.5" />Scarica QR code</a>}
        </div>
      </div>
    </Card>
  );
}

function BibCell({ g, onDone }) {
  const [edit, setEdit] = useState(false);
  const [v, setV] = useState("");
  const [busy, setBusy] = useState(false);
  const who = `${g.nome} ${g.cognome}`;
  const send = async (pettorale, scambia = false) => {
    setBusy(true);
    try {
      const { data } = await api.put(`/race/registrations/${g.id}/bib`, { pettorale, scambia });
      toast.success(pettorale == null ? "Pettorale rimosso" : data.scambiato_con ? `Pettorali scambiati con ${data.scambiato_con}` : `Pettorale ${pettorale} assegnato a ${who}`);
      if (data.avviso) toast.warning(data.avviso, { duration: 8000 });
      setEdit(false); onDone();
    } catch (e) {
      const d = e.response?.data?.detail;
      if (d?.holder && d.can_swap) { if (window.confirm(`${d.message}\n\nVuoi scambiare i due numeri? ${who} avrà il ${pettorale} e ${d.holder.nome} ${d.holder.cognome} il ${g.pettorale}.`)) { setBusy(false); return send(pettorale, true); } }
      else toast.error(formatApiError(d), { duration: 8000 });
    }
    setBusy(false);
    return null;
  };
  if (g.stato !== "confermata") return <span className="text-slate-300">—</span>;
  if (!edit) return (
    <span className="inline-flex items-center gap-1.5">
      {g.pettorale != null ? <span className="rounded-lg bg-slate-900 px-2 py-0.5 font-mono text-sm font-bold text-white" data-testid={`bib-value-${g.numero}`}>{g.pettorale}</span> : <span className="text-xs text-slate-400" data-testid={`bib-value-${g.numero}`}>Da assegnare</span>}
      {g.pettorale_manuale && g.pettorale != null && <span className="rounded bg-slate-100 px-1 text-[10px] font-bold uppercase text-slate-500" title="Assegnato o modificato a mano">M</span>}
      <button type="button" onClick={() => { setV(g.pettorale ?? ""); setEdit(true); }} title="Modifica pettorale" aria-label={`Modifica pettorale di ${who}`} className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700" data-testid={`bib-edit-${g.numero}`}><Pencil className="h-3.5 w-3.5" /></button>
    </span>);
  return (
    <form className="inline-flex items-center gap-1" onSubmit={(e) => { e.preventDefault(); if (String(v).trim() === "") send(null); else send(Number(v)); }}>
      <input autoFocus type="number" min="1" value={v} onChange={(e) => setV(e.target.value)} aria-label={`Numero di pettorale di ${who}`} className="h-8 w-20 rounded-lg border border-slate-300 px-2 font-mono text-sm" data-testid={`bib-input-${g.numero}`} />
      <button type="submit" disabled={busy} title="Salva" className="rounded p-1.5 text-emerald-600 hover:bg-emerald-50" data-testid={`bib-save-${g.numero}`}><Check className="h-4 w-4" /></button>
      {g.pettorale != null && <button type="button" disabled={busy} onClick={() => window.confirm(`Rimuovere il pettorale ${g.pettorale} da ${who}?`) && send(null)} title="Rimuovi pettorale" className="rounded p-1.5 text-red-500 hover:bg-red-50" data-testid={`bib-remove-${g.numero}`}><Ban className="h-4 w-4" /></button>}
      <button type="button" onClick={() => setEdit(false)} title="Annulla" className="rounded p-1.5 text-slate-400 hover:bg-slate-100" data-testid={`bib-cancel-${g.numero}`}><X className="h-4 w-4" /></button>
    </form>);
}

export function RegistrationsTable({ raceId, percorsi = [], showEvent, events = [], initialStato = "", bibs = false, onBibChange }) {
  const [bib, setBib] = useState("");
  const [range, setRange] = useState({ da: "", a: "" });
  const [sort, setSort] = useState("");
  const [rows, setRows] = useState(null);
  const [total, setTotal] = useState(0);
  const [q, setQ] = useState("");
  const [stato, setStato] = useState(initialStato);
  const [percorso, setPercorso] = useState("");
  const [tick, setTick] = useState(0);
  useEffect(() => {
    const t = setTimeout(() => api.get("/race/registrations", { params: { race_id: raceId || undefined, q: q || undefined, stato: stato || undefined, percorso_id: percorso || undefined, pettorale: bib || undefined, bib_da: range.da || undefined, bib_a: range.a || undefined, sort: sort || undefined } })
      .then(({ data }) => { setRows(data.items); setTotal(data.total); }).catch(() => setRows([])), q ? 300 : 0);
    return () => clearTimeout(t);
  }, [raceId, q, stato, percorso, tick, bib, range.da, range.a, sort]);
  const bibDone = () => { setTick((t) => t + 1); onBibChange?.(); };
  const cancel = async (g) => {
    if (!window.confirm(`Annullare l'iscrizione di ${g.nome} ${g.cognome}? Il posto tornerà disponibile.`)) return;
    try { await api.post(`/race/registrations/${g.id}/cancel`); toast.success("Iscrizione annullata"); setTick((t) => t + 1); } catch (e) { toast.error(formatApiError(e.response?.data?.detail)); }
  };
  const evName = (id) => events.find((e) => e.id === id)?.evento?.nome || "";
  return (
    <div data-testid="race-registrations">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <div className="relative w-full sm:w-72"><Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" /><input className={`${inputCls} pl-9`} placeholder="Cerca per nome, email, codice o pettorale…" value={q} onChange={(e) => setQ(e.target.value)} data-testid="race-reg-search" /></div>
        <select className={selCls} value={stato} onChange={(e) => setStato(e.target.value)} aria-label="Stato" data-testid="race-reg-stato"><option value="">Tutti gli stati</option><option value="confermata">Confermate</option><option value="in_attesa">In attesa di pagamento</option><option value="annullata">Annullate</option></select>
        {percorsi.length > 1 && <select className={selCls} value={percorso} onChange={(e) => setPercorso(e.target.value)} aria-label="Percorso" data-testid="race-reg-percorso"><option value="">Tutti i percorsi</option>{percorsi.map((p) => <option key={p.id} value={p.id}>{p.nome}</option>)}</select>}
        <select className={selCls} value={bib} onChange={(e) => setBib(e.target.value)} aria-label="Pettorale" data-testid="race-reg-bib"><option value="">Tutti i pettorali</option><option value="assegnato">Pettorale assegnato</option><option value="mancante">Pettorale mancante</option><option value="pubblicato">Pettorale pubblicato</option></select>
        <span className="inline-flex items-center gap-1 text-sm text-slate-500">Dal n.<input type="number" min="1" value={range.da} onChange={(e) => setRange((r) => ({ ...r, da: e.target.value }))} aria-label="Pettorale da" className={`${inputCls} !w-20`} data-testid="race-reg-bib-da" />al<input type="number" min="1" value={range.a} onChange={(e) => setRange((r) => ({ ...r, a: e.target.value }))} aria-label="Pettorale a" className={`${inputCls} !w-20`} data-testid="race-reg-bib-a" /></span>
        <select className={selCls} value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Ordinamento" data-testid="race-reg-sort"><option value="">Più recenti</option><option value="pettorale_asc">Pettorale crescente</option><option value="pettorale_desc">Pettorale decrescente</option></select>
        <span className="ml-auto text-sm text-slate-500" data-testid="race-reg-total">{total} {total === 1 ? "iscrizione" : "iscrizioni"}</span>
      </div>
      {rows === null ? <div className="h-40 animate-pulse rounded-2xl bg-slate-100" /> : rows.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500" data-testid="race-reg-empty">{q || stato || percorso || bib || range.da || range.a || sort ? "Nessuna iscrizione corrisponde alla ricerca." : "Non ci sono ancora iscrizioni. Condividi il link della pagina di iscrizione per iniziare."}</div>
      ) : (<>
        <div className="hidden overflow-x-auto rounded-2xl border border-slate-200 bg-white md:block table-scroll">
          <table className="w-full text-sm">
            <thead><tr className="border-b border-slate-200 bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
              {["Pettorale", "Codice", "Partecipante", showEvent ? "Evento" : null, "Percorso", "Quota", "Importo", "Stato", "Iscritto il", ""].filter((h) => h != null).map((h) => <th key={h} className="whitespace-nowrap px-4 py-3">{h}</th>)}</tr></thead>
            <tbody>{rows.map((g) => (
              <tr key={g.id} className="border-b border-slate-100 last:border-0 hover:bg-slate-50/60" data-testid={`race-reg-row-${g.numero}`}>
                <td className="whitespace-nowrap px-4 py-3"><BibCell g={g} onDone={bibDone} /></td>
                <td className="px-4 py-3 font-mono text-xs text-slate-500">{g.numero}</td>
                <td className="px-4 py-3"><div className="font-semibold text-slate-900">{g.cognome} {g.nome}{g.minore && <span className="ml-1.5 rounded bg-sky-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-sky-700">Minore</span>}</div><div className="text-xs text-slate-500">{g.email || `Iscritto da ${g.acquirente}`}{g.gruppo ? ` · ${g.gruppo}` : ""}</div><button type="button" onClick={() => setQ(g.ordine)} title="Mostra tutti i partecipanti di questo ordine" className="font-mono text-[11px] text-slate-400 hover:text-slate-700 hover:underline" data-testid={`race-reg-order-${g.numero}`}>Ordine {g.ordine}</button></td>
                {showEvent && <td className="px-4 py-3 text-slate-700">{evName(g.race_id)}</td>}
                <td className="px-4 py-3 text-slate-700">{g.percorso}{g.categoria ? ` · ${g.categoria}` : ""}</td>
                <td className="px-4 py-3 text-slate-700">{g.quota}</td>
                <td className="whitespace-nowrap px-4 py-3 text-slate-700">{eur(g.importo)}{g.simulato && g.importo > 0 && <span className="ml-1 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-amber-800">Prova</span>}</td>
                <td className="px-4 py-3"><Pill value={g.stato} /></td>
                <td className="whitespace-nowrap px-4 py-3 text-slate-500">{itDate(g.created_at)}</td>
                <td className="px-2 py-3 text-right">{g.stato !== "annullata" && <button type="button" onClick={() => cancel(g)} title="Annulla iscrizione" aria-label={`Annulla iscrizione di ${g.nome} ${g.cognome}`} className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600" data-testid={`race-reg-cancel-${g.numero}`}><Ban className="h-4 w-4" /></button>}</td>
              </tr>))}</tbody>
          </table>
        </div>
        <ul className="space-y-2 md:hidden">{rows.map((g) => (
          <li key={g.id} className="rounded-xl border border-slate-200 bg-white p-3" data-testid={`race-reg-card-${g.numero}`}>
            <div className="flex items-start justify-between gap-2"><div><div className="font-semibold text-slate-900">{g.cognome} {g.nome}</div><div className="text-xs text-slate-500">Codice {g.numero} · {g.percorso} · {g.quota}</div><div className="mt-1"><BibCell g={g} onDone={bibDone} /></div><div className="font-mono text-[11px] text-slate-400">Ordine {g.ordine}{g.gruppo ? ` · ${g.gruppo}` : ""}</div></div><Pill value={g.stato} /></div>
            <div className="mt-2 flex items-center justify-between text-sm text-slate-600"><span>{eur(g.importo)}{showEvent ? ` · ${evName(g.race_id)}` : ""}</span>{g.stato !== "annullata" && <button type="button" onClick={() => cancel(g)} className="text-xs font-semibold text-red-600">Annulla</button>}</div>
          </li>))}</ul>
      </>)}
    </div>
  );
}

export const UnlockIcon = Unlock;
