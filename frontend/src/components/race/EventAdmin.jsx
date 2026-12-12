import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { MoreVertical, Pencil, Settings2, ExternalLink, Link2, Copy, Archive, ArchiveRestore, Trash2, X, Search, Unlock, Ban } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { rp } from "@/lib/race";
import { Btn, Card, inputCls } from "@/components/race/ui";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";

const err = (e) => toast.error(formatApiError(e.response?.data?.detail));
const dt = (s) => (s ? new Date(s).toLocaleDateString("it-IT") : "—");
const copy = async (text, msg) => { try { await navigator.clipboard.writeText(text); toast.success(msg); } catch { window.prompt("Copia il collegamento:", text); } };
const siteOf = (e, slug) => (slug && e.site_slug && e.sito_stato === "pubblicato" ? `${window.location.origin}/${slug}/${e.site_slug}` : null);

export const archive = async (id, on, done) => {
  if (on && !window.confirm("Archiviare l'evento? Le iscrizioni vengono chiuse e il sito non è più visibile. Iscritti, ordini e comunicazioni restano conservati e potrai ripristinarlo.")) return;
  try { await api.post(`/race/events/${id}/archive`, { archiviato: on }); toast.success(on ? "Evento archiviato" : "Evento ripristinato"); done(); } catch (e) { err(e); }
};

// Conferma di eliminazione: mostra cosa viene rimosso e cosa resta; distingue «Rimuovi da Event Race» da «Elimina definitivamente».
export function DeleteEventDialog({ id, onClose, onDone }) {
  const [info, setInfo] = useState(null); const [text, setText] = useState(""); const [busy, setBusy] = useState(false);
  useEffect(() => { api.get(`/race/events/${id}/delete-info`).then(({ data }) => setInfo(data)).catch((e) => { err(e); onClose(); }); }, [id]); // eslint-disable-line react-hooks/exhaustive-deps
  const run = async (modo) => { setBusy(true); try { await api.delete(`/race/events/${id}`, { params: { modo } }); toast.success(modo === "tutto" ? "Evento eliminato" : "Evento rimosso da Event Race"); onDone(); } catch (e) { err(e); setBusy(false); } };
  const ok = text.trim().toUpperCase() === "ELIMINA";
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/50 sm:items-center sm:p-4" role="dialog" aria-modal="true" aria-label="Elimina evento" data-testid="race-delete-dialog">
      <div className="max-h-[92vh] w-full max-w-lg overflow-y-auto rounded-t-2xl bg-white p-6 sm:rounded-2xl">
        <div className="flex items-start justify-between gap-3"><h2 className="font-display text-xl font-bold text-slate-900">Elimina «{info?.nome || "…"}»</h2><button type="button" onClick={onClose} aria-label="Chiudi" className="rounded p-1 text-slate-500 hover:bg-slate-100" data-testid="race-delete-close"><X className="h-5 w-5" /></button></div>
        {!info ? <p className="mt-4 text-sm text-slate-500">Verifica in corso…</p> : !info.eliminabile ? <>
          <p className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900" data-testid="race-delete-blocked">{info.motivo}</p>
          <div className="mt-5 flex justify-end"><Btn variant="ghost" onClick={onClose}>Ho capito</Btn></div></> : <>
          <div className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
            <div data-testid="race-delete-removed"><p className="font-semibold text-red-700">Verrà rimosso</p><ul className="mt-1.5 list-disc space-y-1 pl-5 text-slate-600">{info.rimossi.map((r) => <li key={r}>{r}</li>)}</ul></div>
            <div data-testid="race-delete-kept"><p className="font-semibold text-emerald-700">Resta conservato</p><ul className="mt-1.5 list-disc space-y-1 pl-5 text-slate-600">{info.conservati.map((r) => <li key={r}>{r}</li>)}</ul></div>
          </div>
          {info.condiviso && <p className="mt-4 rounded-xl bg-slate-50 p-3 text-sm text-slate-600" data-testid="race-delete-shared">Questo evento è usato anche in CRMEvent: viene tolto solo da Event Race. Per eliminarlo del tutto usa la sezione Eventi di CRMEvent.</p>}
          <label className="mt-4 block text-sm font-semibold text-slate-700">Scrivi ELIMINA per confermare<input className={`${inputCls} mt-1.5`} value={text} onChange={(e) => setText(e.target.value)} autoComplete="off" data-testid="race-delete-confirm-text" /></label>
          <div className="mt-5 flex flex-wrap justify-end gap-2">
            <Btn variant="ghost" onClick={onClose}>Annulla</Btn>
            {!info.condiviso && <Btn variant="ghost" disabled={!ok || busy} onClick={() => run("race")} data-testid="race-delete-race-only" title="L'evento resta nell'elenco Eventi di CRMEvent">Rimuovi da Event Race</Btn>}
            <Btn variant="danger" disabled={!ok || busy} onClick={() => run(info.condiviso ? "race" : "tutto")} data-testid="race-delete-submit"><Trash2 className="h-4 w-4" />{info.condiviso ? "Rimuovi da Event Race" : "Elimina definitivamente"}</Btn>
          </div></>}
      </div>
    </div>);
}

// Menu «tre puntini» della lista eventi.
export function EventActions({ e, slug, onChanged }) {
  const navigate = useNavigate();
  const [del, setDel] = useState(false);
  const site = siteOf(e, slug);
  const duplicate = async () => { try { const { data } = await api.post(`/race/events/${e.id}/duplicate`); toast.success("Evento duplicato"); navigate(rp(`eventi/${data.id}/guida`)); } catch (x) { err(x); } };
  const Item = ({ icon: Icon, children, testid, ...p }) => <DropdownMenuItem className="cursor-pointer gap-2" data-testid={`race-action-${testid}-${e.slug}`} {...p}><Icon className="h-4 w-4" />{children}</DropdownMenuItem>;
  return (<>
    <DropdownMenu>
      <DropdownMenuTrigger asChild><button type="button" aria-label={`Azioni per ${e.evento?.nome || "evento"}`} className="grid h-9 w-9 place-items-center rounded-lg text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#ff5a3c]/50" data-testid={`race-actions-${e.slug}`}><MoreVertical className="h-5 w-5" /></button></DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-56">
        <Item icon={Pencil} testid="edit" onSelect={() => navigate(rp(`eventi/${e.id}/guida`))}>Modifica</Item>
        <Item icon={Settings2} testid="manage" onSelect={() => navigate(rp(`eventi/${e.id}`))}>Gestisci evento</Item>
        <Item icon={ExternalLink} testid="site" disabled={!site} onSelect={() => window.open(site, "_blank", "noopener")}>{site ? "Visualizza sito" : "Sito non pubblicato"}</Item>
        <Item icon={Link2} testid="copy" onSelect={() => copy(site || e.public_url, "Collegamento copiato")}>Copia link</Item>
        <Item icon={Copy} testid="duplicate" onSelect={duplicate}>Duplica</Item>
        <DropdownMenuSeparator />
        <Item icon={e.archiviato ? ArchiveRestore : Archive} testid="archive" onSelect={() => archive(e.id, !e.archiviato, onChanged)}>{e.archiviato ? "Ripristina" : "Archivia"}</Item>
        <Item icon={Trash2} testid="delete" onSelect={() => setDel(true)}><span className="text-red-600">Elimina evento</span></Item>
      </DropdownMenuContent>
    </DropdownMenu>
    {del && <DeleteEventDialog id={e.id} onClose={() => setDel(false)} onDone={() => { setDel(false); onChanged(); }} />}
  </>);
}

// Impostazioni del singolo evento: annulla, archivia, elimina.
export function DangerZone({ race, reload }) {
  const navigate = useNavigate();
  const [del, setDel] = useState(false);
  const cancel = async () => {
    if (!window.confirm("Annullare l'evento? Le iscrizioni vengono chiuse. Gli iscritti restano in elenco: avvisali dalla scheda Comunicazioni.")) return;
    try { await api.post(`/race/events/${race.id}/stato`, { stato: "annullato" }); toast.success("Evento annullato"); reload(); } catch (e) { err(e); }
  };
  return (
    <Card title="Annulla, archivia o elimina" subtitle="Un evento con iscritti non si elimina: si annulla o si archivia, così lo storico resta." testid="race-danger-zone">
      <div className="flex flex-wrap gap-2">
        {race.stato !== "annullato" && race.stato !== "bozza" && <Btn variant="ghost" onClick={cancel} data-testid="race-cancel-event"><Ban className="h-4 w-4" />Annulla evento</Btn>}
        <Btn variant="ghost" onClick={() => archive(race.id, !race.archiviato, reload)} data-testid="race-archive-event">{race.archiviato ? <ArchiveRestore className="h-4 w-4" /> : <Archive className="h-4 w-4" />}{race.archiviato ? "Ripristina dall'archivio" : "Archivia"}</Btn>
        <Btn variant="danger" onClick={() => setDel(true)} data-testid="race-delete-event"><Trash2 className="h-4 w-4" />Elimina evento</Btn>
      </div>
      {del && <DeleteEventDialog id={race.id} onClose={() => setDel(false)} onDone={() => navigate(rp("eventi"), { replace: true })} />}
    </Card>);
}

// Super Admin: reset completo di Event Race per un'organizzazione, con riepilogo e doppia conferma.
export function ResetRaceDialog({ org, onClose, onDone }) {
  const [info, setInfo] = useState(null); const [ok, setOk] = useState(false); const [nome, setNome] = useState(""); const [busy, setBusy] = useState(false);
  useEffect(() => { api.get(`/platform/race/orgs/${org.org_id}/reset-info`).then(({ data }) => setInfo(data)).catch((e) => { err(e); onClose(); }); }, [org.org_id]); // eslint-disable-line react-hooks/exhaustive-deps
  const match = info && nome.trim().toLowerCase() === (info.org || "").trim().toLowerCase();
  const run = async () => { setBusy(true); try { const { data } = await api.post(`/platform/race/orgs/${org.org_id}/reset`, { nome, confermo: ok }); toast.success(`Event Race azzerato per ${info.org}${data.indirizzo_liberato ? ` · «${data.indirizzo_liberato}» è di nuovo disponibile` : ""}`); onDone(); } catch (e) { err(e); setBusy(false); } };
  const n = (v, s, p) => `${v} ${v === 1 ? s : p}`;
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/50 sm:items-center sm:p-4" role="dialog" aria-modal="true" aria-label="Reset Event Race" data-testid="race-reset-dialog">
      <div className="max-h-[92vh] w-full max-w-xl overflow-y-auto rounded-t-2xl bg-white p-6 sm:rounded-2xl">
        <div className="flex items-start justify-between gap-3"><h2 className="font-display text-xl font-bold text-slate-900">Reset Event Race · {org.nome}</h2><button type="button" onClick={onClose} aria-label="Chiudi" className="rounded p-1 text-slate-500 hover:bg-slate-100" data-testid="race-reset-close"><X className="h-5 w-5" /></button></div>
        {!info ? <p className="mt-4 text-sm text-slate-500">Verifica delle dipendenze in corso…</p> : !info.possibile ? <>
          <p className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900" data-testid="race-reset-blocked">{info.motivo}</p>
          <div className="mt-5 flex justify-end"><Btn variant="ghost" onClick={onClose}>Ho capito</Btn></div></> : <>
          <p className="mt-2 text-sm text-slate-500">Azzera la configurazione Event Race di questa organizzazione: al prossimo accesso ripartirà da «Scegli l'indirizzo della tua organizzazione». L'operazione non si può annullare.</p>
          <div className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
            <div data-testid="race-reset-removed"><p className="font-semibold text-red-700">Verrà eliminato</p><ul className="mt-1.5 list-disc space-y-1 pl-5 text-slate-600">
              <li>Indirizzo: {info.indirizzo ? <b className="font-mono">/{info.indirizzo}</b> : "nessuno"} e {n(info.reindirizzamenti, "reindirizzamento", "reindirizzamenti")}</li>
              <li>Identità digitale e homepage dell'organizzatore</li>
              <li>{n(info.eventi.length, "evento Event Race", "eventi Event Race")} con siti, percorsi, quote e moduli</li>
              <li>{n(info.prodotti, "prodotto", "prodotti")}, {n(info.comunicazioni, "comunicazione", "comunicazioni")}, {n(info.contatti, "contatto dimostrativo", "contatti dimostrativi")}</li></ul>
              {info.eventi.length > 0 && <ul className="mt-2 space-y-1 text-xs text-slate-500" data-testid="race-reset-events">{info.eventi.map((e) => <li key={e.id}><b className="text-slate-700">{e.nome}</b>{e.demo ? " (dimostrativo)" : ""}: {e.esito}</li>)}</ul>}</div>
            <div data-testid="race-reset-kept"><p className="font-semibold text-emerald-700">Resta conservato</p><ul className="mt-1.5 list-disc space-y-1 pl-5 text-slate-600">{info.conservati.map((r) => <li key={r}>{r}</li>)}</ul></div>
          </div>
          <label className="mt-4 flex cursor-pointer items-start gap-2 text-sm text-slate-700"><input type="checkbox" checked={ok} onChange={(e) => setOk(e.target.checked)} className="mt-1 accent-[#ff5a3c]" data-testid="race-reset-check" /><span>Ho letto il riepilogo e voglio azzerare Event Race per questa organizzazione.</span></label>
          <label className="mt-3 block text-sm font-semibold text-slate-700">Scrivi il nome dell'organizzazione per confermare: <span className="font-normal text-slate-500">{info.org}</span><input className={`${inputCls} mt-1.5`} value={nome} onChange={(e) => setNome(e.target.value)} autoComplete="off" data-testid="race-reset-name" /></label>
          <div className="mt-5 flex flex-wrap justify-end gap-2"><Btn variant="ghost" onClick={onClose}>Annulla</Btn><Btn variant="danger" disabled={!ok || !match || busy} onClick={run} data-testid="race-reset-submit"><Trash2 className="h-4 w-4" />Reset Event Race</Btn></div></>}
      </div>
    </div>);
}

const STATO = { attivo: ["Attivo", "bg-emerald-50 text-emerald-700"], reindirizzamento: ["Reindirizzamento", "bg-sky-50 text-sky-700"], riservato: ["Riservato", "bg-amber-50 text-amber-800"], disponibile: ["Disponibile", "bg-slate-100 text-slate-600"], non_valido: ["Non valido", "bg-red-50 text-red-700"], "senza indirizzo": ["Senza indirizzo", "bg-slate-100 text-slate-500"] };
const Tag = ({ s }) => <span className={`inline-block rounded-full px-2 py-0.5 text-[11px] font-semibold ${(STATO[s] || STATO.disponibile)[1]}`}>{(STATO[s] || [s])[0]}</span>;

// Super Admin → Moduli e Attivazioni → Event Race → Gestione indirizzi.
export function SlugAdmin() {
  const [d, setD] = useState(null); const [q, setQ] = useState(""); const [res, setRes] = useState(null);
  const load = useCallback(() => api.get("/platform/race/slugs").then(({ data }) => setD(data)).catch(err), []);
  useEffect(() => { load(); }, [load]);
  const check = async (ev) => { ev?.preventDefault(); if (!q.trim()) return; try { setRes((await api.get("/platform/race/slugs/check", { params: { name: q } })).data); } catch (e) { err(e); } };
  const release = async (org, old) => {
    if (!window.confirm(`Liberare definitivamente «${old}»?\n\nI vecchi collegamenti a /${old} non funzioneranno più e, se l'indirizzo verrà assegnato a un'altra organizzazione, porteranno al suo spazio.`)) return;
    try { await api.post("/platform/race/slugs/release", { org_id: org, old }); toast.success(`«${old}» è di nuovo disponibile`); load(); if (res?.name === old) check(); } catch (e) { err(e); }
  };
  const edit = async (r) => {
    const slug = window.prompt(`Nuovo indirizzo per ${r.org}`, r.slug || ""); if (!slug || slug === r.slug) return;
    const libera = r.slug ? !window.confirm(`Mantenere «${r.slug}» come reindirizzamento verso il nuovo indirizzo?\n\nOK = mantieni il reindirizzamento (consigliato)\nAnnulla = libera subito il vecchio indirizzo: i collegamenti già distribuiti non funzioneranno più`) : false;
    try { await api.put(`/platform/race/slugs/orgs/${r.org_id}`, { slug, vecchio: libera ? "libera" : "reindirizza" }); toast.success("Indirizzo aggiornato"); load(); } catch (e) { err(e); }
  };
  if (!d) return null;
  return (
    <div className="rounded-xl border border-slate-200 bg-white" data-testid="race-slug-admin">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-4 py-3">
        <div><h3 className="text-sm font-semibold text-slate-900">Gestione indirizzi</h3><p className="text-xs text-slate-500">Indirizzi pubblici delle organizzazioni, reindirizzamenti e richieste di liberazione{d.richieste ? ` · ${d.richieste} richieste in attesa` : ""}.</p></div>
        <form onSubmit={check} className="flex gap-2"><div className="relative"><Search className="absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Verifica un indirizzo" aria-label="Verifica un indirizzo" className="h-9 w-56 rounded-lg border border-slate-200 pl-8 pr-2 text-sm" data-testid="race-slug-check-input" /></div><button className="h-9 rounded-lg bg-slate-900 px-3 text-sm font-semibold text-white" data-testid="race-slug-check-btn">Verifica</button></form>
      </div>
      {res && <p className="border-b border-slate-100 bg-slate-50 px-4 py-2.5 text-sm text-slate-700" data-testid="race-slug-check-result"><b className="font-mono">{res.name}</b> <Tag s={res.stato} /> {res.stato === "attivo" ? `· usato da ${res.org}` : res.stato === "reindirizzamento" ? `· vecchio indirizzo di ${res.org}, porta a ${res.destinazione}` : res.stato === "riservato" ? "· parola riservata alla piattaforma" : res.stato === "disponibile" ? "· nessuna organizzazione lo usa" : ""}
        {res.stato === "reindirizzamento" && <button type="button" onClick={() => release(res.org_id, res.name)} className="ml-2 font-semibold text-red-600 underline" data-testid="race-slug-check-release">Libera</button>}</p>}
      <div className="overflow-x-auto"><table className="w-full min-w-[820px] text-left text-sm"><thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500"><tr>{["Organizzazione", "Indirizzo attuale", "Stato", "Indirizzi precedenti → destinazione", "Assegnato", "Ultima modifica", ""].map((h) => <th key={h} className="px-4 py-2.5">{h}</th>)}</tr></thead>
        <tbody>{d.indirizzi.map((r) => <tr key={r.org_id} className="border-b border-slate-100 align-top last:border-0" data-testid={`race-slug-row-${r.org_id}`}>
          <td className="px-4 py-2.5 font-medium text-slate-900">{r.org}</td><td className="px-4 py-2.5 font-mono text-xs">{r.slug ? `/${r.slug}` : "—"}</td><td className="px-4 py-2.5"><Tag s={r.stato} /></td>
          <td className="px-4 py-2.5">{r.precedenti.length ? <ul className="space-y-1">{r.precedenti.map((p) => <li key={p.old} className="flex flex-wrap items-center gap-1.5 text-xs" data-testid={`race-slug-old-${p.old}`}><span className="font-mono">/{p.old}</span><Tag s={p.stato} />{p.stato === "reindirizzamento" ? <><span className="text-slate-500">→ /{r.slug}</span>{p.richiesta_liberazione && <span className="font-semibold text-amber-700">liberazione richiesta</span>}<button type="button" onClick={() => release(r.org_id, p.old)} className="inline-flex items-center gap-1 font-semibold text-red-600 underline" data-testid={`race-slug-release-${p.old}`}><Unlock className="h-3 w-3" />Libera</button></> : <span className="text-slate-500">liberato il {dt(p.liberato_at)}</span>}</li>)}</ul> : <span className="text-xs text-slate-400">—</span>}</td>
          <td className="px-4 py-2.5 text-xs text-slate-600">{dt(r.assegnato_at)}</td><td className="px-4 py-2.5 text-xs text-slate-600">{dt(r.updated_at)}</td>
          <td className="whitespace-nowrap px-4 py-2.5 text-right text-xs font-semibold"><button type="button" onClick={() => edit(r)} className="underline" data-testid={`race-slug-edit-${r.org_id}`}>Modifica</button>{r.url && <><button type="button" onClick={() => copy(r.url, "Collegamento copiato")} className="ml-3 underline" data-testid={`race-slug-copy-${r.org_id}`}>Copia</button><a href={`/${r.slug}?vista=pubblica`} target="_blank" rel="noreferrer" className="ml-3 underline" data-testid={`race-slug-open-${r.org_id}`}>Apri</a></>}</td></tr>)}
          {d.indirizzi.length === 0 && <tr><td colSpan={7} className="px-4 py-6 text-center text-slate-500">Nessun indirizzo assegnato.</td></tr>}</tbody></table></div>
    </div>);
}
