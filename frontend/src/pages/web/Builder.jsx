// Event Web — Website builder: sito dell'organizzazione e siti degli eventi in un'unica schermata, più libreria e richieste.
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { ExternalLink, Copy, Star, Flag, Handshake, Pencil, CalendarDays, MapPin, Settings, LayoutList, X } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { fileUrl } from "@/components/crm";
import { rp, wp, itDate, useStatus } from "@/lib/race";
import { Card, Btn, inputCls } from "@/components/race/ui";
import { Media } from "@/pages/web/CmsParts";

const fail = (e) => toast.error(formatApiError(e.response?.data?.detail) || "Operazione non riuscita", { duration: 8000 });
const H1 = ({ title, sub }) => <div className="mb-6"><h1 className="font-display text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">{title}</h1>{sub && <p className="mt-1 text-sm text-slate-500">{sub}</p>}</div>;
const SITO = { da_configurare: ["Da configurare", "bg-slate-100 text-slate-600"], bozza: ["Non pubblicato", "bg-slate-100 text-slate-700"], pubblicato: ["Pubblicato", "bg-emerald-100 text-emerald-800"], sospeso: ["Sospeso", "bg-amber-100 text-amber-800"], archiviato: ["Archiviato", "bg-slate-200 text-slate-700"] };
const ISCR = { non_aperte: "Iscrizioni non ancora aperte", aperte: "Iscrizioni aperte", ultimi_posti: "Ultimi posti", sold_out: "Sold out", chiuse: "Iscrizioni chiuse" };
const path = (u) => (u || "").replace(/^https?:\/\/[^/]+/, "");
const linkCls = "inline-flex h-11 items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50";

const Pill = ({ cls, children, testid }) => <span className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${cls}`} data-testid={testid}>{children}</span>;
const CmsPill = ({ cms, id }) => <Pill testid={`wb-cms-state-${id}`} cls={cms?.attivo ? "bg-cyan-100 text-cyan-800" : cms ? "bg-amber-100 text-amber-800" : "bg-slate-100 text-slate-600"}>{cms?.attivo ? "Nuovo editor: attivo" : cms ? "Nuovo editor: in preparazione" : "Editor precedente"}</Pill>;

function MigrateDialog({ x, onClose, onGo, onLegacy }) {
  const [busy, setBusy] = useState(false);
  return <div className="fixed inset-0 z-[70] grid place-items-center bg-black/50 p-4" role="dialog" aria-modal="true" aria-label="Passa al nuovo editor" data-testid="wb-migrate-dialog"><div className="w-full max-w-lg rounded-2xl bg-white p-6">
    <div className="flex items-start justify-between gap-3"><h2 className="font-display text-xl font-extrabold text-slate-900">Passa al nuovo editor visuale</h2><button type="button" onClick={onClose} aria-label="Chiudi" className="rounded p-1 text-slate-500 hover:bg-slate-100"><X className="h-5 w-5" /></button></div>
    <p className="mt-3 text-sm text-slate-600">«{x.nome}» usa ancora l'editor precedente. Possiamo portarlo nel nuovo Website builder recuperando in automatico testi, immagini, colori e sezioni già presenti.</p>
    <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-600"><li>Il sito attuale resta online e invariato finché non pubblichi quello nuovo.</li><li>Indirizzo pubblico, iscrizioni e sponsor non cambiano.</li><li>Puoi tornare al sito precedente in qualsiasi momento.</li></ul>
    <div className="mt-6 flex flex-wrap justify-end gap-2"><Btn variant="ghost" onClick={onLegacy} data-testid="wb-migrate-legacy">Continua con l'editor precedente</Btn><Btn disabled={busy} onClick={async () => { setBusy(true); await onGo(); setBusy(false); }} data-testid="wb-migrate-confirm">{busy ? "Preparazione…" : "Passa al nuovo editor"}</Btn></div></div></div>;
}

export function WebBuilder() {
  const [d, setD] = useState(null), [mig, setMig] = useState(null), navigate = useNavigate(), st = useStatus();
  const load = useCallback(() => api.get("/web/builder").then(({ data }) => setD(data)).catch(fail), []);
  useEffect(() => { load(); }, [load]);
  const editor = (cms) => navigate(wp(cms.home_page_id ? `cms/${cms.id}/pagine/${cms.home_page_id}` : `cms/${cms.id}`));
  const migrate = async (x) => { try { const { data: s } = await api.post("/web/cms/sites", { race_id: x.race_id }); const { data: full } = await api.get(`/web/cms/sites/${s.id}`); const home = full.pages.find((p) => p.home); toast.success("Contenuti recuperati nel nuovo editor"); navigate(wp(home ? `cms/${s.id}/pagine/${home.id}` : `cms/${s.id}`)); } catch (e) { fail(e); } };
  const edit = (x) => (x.cms ? editor(x.cms) : setMig(x));
  const manage = (x) => (x.cms ? navigate(wp(`cms/${x.cms.id}`)) : setMig(x));
  const state = async (e, azione, msg) => { try { await api.post(`/race/events/${e.id}/site/stato`, { azione }); toast.success(msg); load(); } catch (x) { fail(x); } };
  const star = async (e) => { try { await api.put(`/web/events/${e.id}/evidenza`, { sospeso: !e.evidenza }); load(); } catch (x) { fail(x); } };
  const copy = (u) => { navigator.clipboard?.writeText(u); toast.success("Link copiato"); };
  if (!d) return <div className="h-64 animate-pulse rounded-2xl bg-slate-100" />;
  const o = d.org, ox = { nome: o.nome, race_id: null, cms: o.cms };
  return (
    <div data-testid="web-builder">
      <H1 title="Website builder" sub="Il sito della tua organizzazione e i siti dei tuoi eventi, in un unico posto." />
      <h2 className="mb-3 text-sm font-bold uppercase tracking-wide text-slate-500">Sito dell'organizzazione</h2>
      <article className="mb-8 overflow-hidden rounded-2xl border border-slate-200 bg-white" data-testid="wb-org">
        <div className="flex flex-col gap-4 p-4 sm:flex-row"><div className="h-32 w-full shrink-0 overflow-hidden rounded-xl bg-slate-100 sm:h-28 sm:w-48">{o.cover_url && <img src={fileUrl(o.cover_url)} alt="" className="h-full w-full object-cover" />}</div>
          <div className="min-w-0 flex-1"><div className="flex items-center gap-3">{o.logo_url && <img src={fileUrl(o.logo_url)} alt="" className="h-9 w-9 rounded object-contain" />}<h3 className="truncate font-display text-xl font-bold text-slate-900" data-testid="wb-org-name">{o.nome}</h3></div>
            <p className="mt-2 truncate font-mono text-xs text-slate-500" data-testid="wb-org-url">{o.url ? o.url.replace(/^https?:\/\//, "") : "Indirizzo pubblico non ancora scelto"}</p>
            <p className="mt-2 flex flex-wrap items-center gap-2"><Pill testid="wb-org-state" cls={o.pubblicato ? SITO.pubblicato[1] : SITO.bozza[1]}>Sito: {o.pubblicato ? "Pubblicato" : "Non pubblicato"}</Pill><CmsPill cms={o.cms} id="org" /></p></div></div>
        <div className="flex flex-wrap gap-2 border-t border-slate-100 bg-slate-50/60 px-4 py-3">
          <Btn onClick={() => edit(ox)} data-testid="wb-org-edit"><Pencil className="h-4 w-4" />Modifica sito web</Btn>
          <Btn variant="ghost" onClick={() => manage(ox)} data-testid="wb-org-manage"><LayoutList className="h-4 w-4" />Pagine, menu e grafica</Btn>
          {o.slug && o.pubblicato && <><a href={`/${o.slug}`} target="_blank" rel="noreferrer" className={linkCls} data-testid="wb-org-open"><ExternalLink className="h-4 w-4" />Visualizza</a><Btn variant="ghost" onClick={() => copy(o.url)} aria-label="Copia link" data-testid="wb-org-copy"><Copy className="h-4 w-4" /></Btn></>}
          <Btn variant="ghost" onClick={() => navigate(wp("impostazioni"))} data-testid="wb-org-settings"><Settings className="h-4 w-4" />Indirizzo e pubblicazione</Btn>
        </div>
      </article>
      <h2 className="mb-3 text-sm font-bold uppercase tracking-wide text-slate-500">Siti degli eventi</h2>
      {d.eventi.length === 0 && <Card testid="web-events-empty"><p className="text-sm text-slate-500">Non ci sono ancora eventi.{st?.can_manage ? " Creane uno in Event Race: comparirà qui." : " Gli eventi si creano con Event Race."}</p></Card>}
      <div className="grid gap-4 lg:grid-cols-2" data-testid="web-events">{d.eventi.map((e) => { const [lab, cls] = SITO[e.sito_stato] || SITO.bozza, x = { nome: e.nome, race_id: e.id, cms: e.cms, legacy: `eventi/${e.id}` }; return (
        <article key={e.id} className="overflow-hidden rounded-2xl border border-slate-200 bg-white" data-testid={`web-event-${e.id}`}>
          <div className="flex gap-4 p-4"><div className="h-20 w-28 shrink-0 overflow-hidden rounded-xl bg-slate-100">{e.cover_url && <img src={fileUrl(e.cover_url)} alt="" className="h-full w-full object-cover" />}</div>
            <div className="min-w-0 flex-1"><div className="flex items-center gap-2">{e.logo_url && <img src={fileUrl(e.logo_url)} alt="" className="h-6 w-6 rounded object-contain" />}<h3 className="truncate font-display text-lg font-bold text-slate-900">{e.nome}</h3></div>
              <p className="mt-0.5 flex flex-wrap gap-x-3 text-xs text-slate-500">{e.data && <span className="inline-flex items-center gap-1"><CalendarDays className="h-3 w-3" />{itDate(e.data)}</span>}{e.citta && <span className="inline-flex items-center gap-1"><MapPin className="h-3 w-3" />{e.citta}</span>}<span>{ISCR[e.iscrizioni]}</span><span>{e.sponsor} sponsor</span></p>
              <p className="mt-2 flex flex-wrap items-center gap-2"><Pill cls={cls} testid={`web-event-state-${e.id}`}>Sito: {lab}{e.sospeso_admin ? " · sospeso dalla piattaforma" : ""}</Pill><CmsPill cms={e.cms} id={e.id} /></p>
              {e.url && <p className="mt-1.5 truncate font-mono text-xs text-slate-500">{e.url.replace(/^https?:\/\//, "")}</p>}</div></div>
          <div className="flex flex-wrap gap-2 border-t border-slate-100 bg-slate-50/60 px-4 py-3">
            <Btn onClick={() => edit(x)} data-testid={`web-event-edit-${e.id}`}><Pencil className="h-4 w-4" />Modifica sito web</Btn>
            {e.cms && <Btn variant="ghost" onClick={() => manage(x)} data-testid={`web-event-manage-${e.id}`}><LayoutList className="h-4 w-4" />Pagine e menu</Btn>}
            <Btn variant="ghost" onClick={() => navigate(wp(`eventi/${e.id}?scheda=sponsor`))} data-testid={`web-event-sponsor-${e.id}`}><Handshake className="h-4 w-4" />Sponsor</Btn>
            {e.sito_stato === "pubblicato" && <><a href={path(e.url)} target="_blank" rel="noreferrer" className={linkCls} data-testid={`web-event-open-${e.id}`}><ExternalLink className="h-4 w-4" />Apri</a>
              <Btn variant="ghost" onClick={() => copy(e.url)} aria-label="Copia link" data-testid={`web-event-copy-${e.id}`}><Copy className="h-4 w-4" /></Btn>
              <Btn variant="ghost" onClick={() => star(e)} title="Metti in evidenza nella homepage dell'organizzatore" data-testid={`web-event-star-${e.id}`}><Star className={`h-4 w-4 ${e.evidenza ? "fill-amber-400 text-amber-500" : ""}`} />{e.evidenza ? "In evidenza" : "Evidenzia"}</Btn>
              <Btn variant="ghost" onClick={() => window.confirm("Sospendere il sito? I contenuti restano salvati.") && state(e, "sospendi", "Sito sospeso")} data-testid={`web-event-suspend-${e.id}`}>Sospendi</Btn></>}
            {e.sito_stato === "bozza" && <Btn variant="ghost" onClick={() => state(e, "pubblica", "Sito pubblicato")} data-testid={`web-event-publish-${e.id}`}>Pubblica</Btn>}
            {e.sito_stato === "sospeso" && <Btn variant="ghost" onClick={() => state(e, "riattiva", "Sito di nuovo online")} data-testid={`web-event-resume-${e.id}`}>Riattiva</Btn>}
            {st?.can_manage && <Btn variant="ghost" onClick={() => navigate(rp(`eventi/${e.id}`))} data-testid={`web-event-race-${e.id}`}><Flag className="h-4 w-4" />Gestisci iscrizioni</Btn>}
          </div>
        </article>); })}</div>
      {mig && <MigrateDialog x={mig} onClose={() => setMig(null)} onGo={() => migrate(mig)} onLegacy={() => navigate(wp(mig.legacy || "impostazioni"))} />}
    </div>);
}

export function WebMedia() {
  return <div data-testid="web-media"><H1 title="Libreria multimediale" sub="Un'unica libreria per Event Web ed Event Race: immagini, documenti e video si caricano una volta e si riutilizzano ovunque." /><Card><Media /></Card></div>;
}

const TIPI = { informazioni: "Informazioni", sponsor: "Sponsor", expo: "Expo", volontario: "Volontario", staff: "Staff", collaborazione: "Collaborazione", newsletter: "Newsletter" };
export function WebRequests() {
  const [rows, setRows] = useState(null), [tipo, setTipo] = useState("");
  useEffect(() => { api.get("/web/cms/requests", { params: { tipo: tipo || undefined } }).then(({ data }) => setRows(data)).catch(fail); }, [tipo]);
  const set = async (q, stato) => { try { const { data } = await api.put(`/web/cms/requests/${q.id}`, { stato }); setRows(rows.map((x) => (x.id === q.id ? data : x))); } catch (e) { fail(e); } };
  return <div data-testid="web-requests"><H1 title="Richieste ricevute" sub="Le richieste inviate dai moduli dei tuoi siti: informazioni, sponsor, expo e collaborazioni." />
    <div className="mb-4"><select className={`${inputCls} !h-10 !w-56`} value={tipo} onChange={(e) => setTipo(e.target.value)} aria-label="Tipo di richiesta" data-testid="web-requests-filter"><option value="">Tutte le richieste</option>{Object.entries(TIPI).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></div>
    <Card>{!rows ? <div className="h-24 animate-pulse rounded-xl bg-slate-100" /> : rows.length === 0 ? <p className="text-sm text-slate-500" data-testid="web-requests-empty">Nessuna richiesta ricevuta.</p> : <ul className="divide-y divide-slate-100">{rows.map((q) => <li key={q.id} className="py-3 text-sm" data-testid={`web-request-${q.id}`}>
      <div className="flex flex-wrap items-center gap-2"><span className="rounded-full bg-slate-900 px-2 py-0.5 text-xs font-bold uppercase text-white">{TIPI[q.tipo] || q.tipo}</span><span className="font-semibold text-slate-900">{q.dati.nome || q.dati.email}</span><span className="text-xs text-slate-500">{q.sito} · {new Date(q.created_at).toLocaleString("it-IT")}</span>
        {q.crm?.azienda_id && <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-semibold text-emerald-800">{q.crm.trattativa_id ? "Azienda e trattativa nel CRM" : "Azienda nel CRM"}</span>}
        <select className={`${inputCls} ml-auto !h-9 !w-40`} value={q.stato} onChange={(e) => set(q, e.target.value)} aria-label="Stato" data-testid={`web-request-state-${q.id}`}><option value="nuova">Nuova</option><option value="in_lavorazione">In lavorazione</option><option value="chiusa">Chiusa</option></select></div>
      <div className="mt-1 text-slate-600">{Object.entries(q.dati).map(([k, v]) => <span key={k} className="mr-3"><b>{k}:</b> {v}</span>)}</div></li>)}</ul>}</Card></div>;
}
