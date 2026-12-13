import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { Globe, ExternalLink, Copy, Star, Flag, Handshake, Pencil, ArrowLeft, CalendarDays, MapPin, Trash2 } from "lucide-react";
import api, { formatApiError } from "@/lib/api";
import { fileUrl } from "@/components/crm";
import { rp, wp, itDate, useStatus } from "@/lib/race";
import { Card, Btn } from "@/components/race/ui";
import { SitePanel, IdentityCard } from "@/components/race/Site";
import { SponsorPanel, SponsorCategories } from "@/components/race/Sponsors";

const fail = (e) => toast.error(formatApiError(e.response?.data?.detail), { duration: 8000 });
const H1 = ({ title, sub }) => <div className="mb-6"><h1 className="font-display text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">{title}</h1>{sub && <p className="mt-1 text-sm text-slate-500">{sub}</p>}</div>;
const SITO = { da_configurare: ["Da configurare", "bg-slate-100 text-slate-600"], bozza: ["Bozza", "bg-slate-100 text-slate-700"], pubblicato: ["Pubblicato", "bg-emerald-100 text-emerald-800"], sospeso: ["Sospeso", "bg-amber-100 text-amber-800"], archiviato: ["Archiviato", "bg-slate-200 text-slate-700"] };
const ISCR = { non_aperte: "Iscrizioni non ancora aperte", aperte: "Iscrizioni aperte", ultimi_posti: "Ultimi posti", sold_out: "Sold out", chiuse: "Iscrizioni chiuse" };
const OPS = { race_site_pubblica: "Sito evento pubblicato", race_site_sospendi: "Sito evento sospeso", race_site_riattiva: "Sito evento riattivato", race_site_archivia: "Sito evento archiviato", race_identity_updated: "Sito organizzatore aggiornato", race_slug_changed: "Indirizzo modificato", sponsor_link_created: "Sponsor associato", sponsor_link_removed: "Sponsor rimosso", sponsor_categories_updated: "Categorie sponsor aggiornate", web_site_deleted: "Sito evento eliminato" };

export function WebDashboard() {
  const [d, setD] = useState(null); const navigate = useNavigate();
  useEffect(() => { api.get("/web/dashboard").then(({ data }) => setD(data)).catch(fail); }, []);
  if (!d) return <div className="h-64 animate-pulse rounded-2xl bg-slate-100" />;
  const K = ({ label, value, testid }) => <div className="rounded-2xl border border-slate-200 bg-white p-4" data-testid={testid}><div className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</div><div className="mt-1 font-display text-2xl font-extrabold text-slate-900">{value}</div></div>;
  return (
    <div data-testid="web-dashboard">
      <H1 title="Event Web" sub="La presenza digitale della tua organizzazione: sito, siti degli eventi e sponsor." />
      <Card testid="web-address"><div className="flex flex-wrap items-center gap-3"><Globe className="h-6 w-6 text-[#0e7490]" /><div className="min-w-0 flex-1"><p className="truncate font-mono text-sm font-semibold text-slate-900" data-testid="web-address-url">{d.indirizzo || "Indirizzo non ancora scelto"}</p><p className="text-sm text-slate-500" data-testid="web-home-state">Sito dell'organizzatore: {d.home_attiva ? "pubblicato" : "non pubblicato"}</p></div>
        {d.slug && <a href={`/${d.slug}`} target="_blank" rel="noreferrer" className="inline-flex h-11 items-center gap-2 rounded-xl border border-slate-300 px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50" data-testid="web-open-public"><ExternalLink className="h-4 w-4" />Visualizza sito pubblico</a>}</div></Card>
      <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-5"><K testid="web-kpi-eventi" label="Eventi disponibili" value={d.eventi} /><K testid="web-kpi-pubblicati" label="Siti evento pubblicati" value={d.siti_pubblicati} /><K testid="web-kpi-bozza" label="Siti evento in bozza" value={d.siti_bozza} /><K testid="web-kpi-ist" label="Sponsor istituzionali pubblicati" value={d.sponsor_istituzionali} /><K testid="web-kpi-sp" label="Sponsor associati agli eventi" value={d.sponsor_eventi} /></div>
      <div className="mt-4 flex flex-wrap gap-2" data-testid="web-quick"><Btn onClick={() => navigate(wp("cms"))} data-testid="web-quick-builder"><Pencil className="h-4 w-4" />Apri il Website builder</Btn><Btn variant="ghost" onClick={() => navigate(wp("richieste"))} data-testid="web-quick-richieste">Richieste ricevute</Btn><Btn variant="ghost" onClick={() => navigate(wp("sponsor"))} data-testid="web-quick-sponsor"><Handshake className="h-4 w-4" />Gestisci sponsor</Btn></div>
      <div className="mt-6"><Card title="Ultime modifiche" testid="web-recent">{d.ultime_modifiche.length === 0 ? <p className="text-sm text-slate-500">Nessuna modifica recente.</p> : <ul className="divide-y divide-slate-100 text-sm">{d.ultime_modifiche.map((o, i) => <li key={i} className="flex justify-between gap-3 py-2"><span className="font-medium text-slate-900">{OPS[o.action] || o.action}{o.detail ? <span className="font-normal text-slate-500"> · {o.detail}</span> : null}</span><span className="shrink-0 text-xs text-slate-400">{new Date(o.created_at).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}</span></li>)}</ul>}</Card></div>
    </div>);
}

export function WebEventSite() {
  const { id } = useParams(); const navigate = useNavigate(); const st = useStatus();
  const [ev, setEv] = useState(null); const [tab, setTab] = useState(new URLSearchParams(window.location.search).get("scheda") === "sponsor" ? "sponsor" : "sito");
  useEffect(() => { setEv(null); api.get(`/web/events/${id}`).then(({ data }) => setEv(data)).catch((e) => { fail(e); navigate(wp("cms"), { replace: true }); }); }, [id]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!ev) return <div className="h-64 animate-pulse rounded-2xl bg-slate-100" />;
  const del = async () => { if (!window.confirm("Eliminare il sito di questo evento?\n\nVengono eliminati contenuti, grafica e pubblicazione del sito.\nRestano: l'evento, le iscrizioni, gli ordini e gli sponsor in Event Race.")) return; try { await api.delete(`/web/events/${id}/site`); toast.success("Sito eliminato: l'evento resta in Event Race"); navigate(wp("cms")); } catch (e) { fail(e); } };
  return (
    <div data-testid="web-event-site">
      <button onClick={() => navigate(wp("cms"))} className="mb-3 inline-flex items-center gap-1.5 text-sm font-semibold text-slate-500 hover:text-slate-900" data-testid="web-back"><ArrowLeft className="h-4 w-4" />Tutti i siti</button>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3"><h1 className="font-display text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl" data-testid="web-event-title">{ev.evento.nome}</h1>
        <span className="flex flex-wrap gap-2">{st?.can_manage && <Btn variant="ghost" onClick={() => navigate(rp(`eventi/${id}`))} data-testid="web-to-race"><Flag className="h-4 w-4" />Gestisci iscrizioni</Btn>}<Btn variant="ghost" onClick={del} data-testid="web-site-delete"><Trash2 className="h-4 w-4" />Elimina sito</Btn></span></div>
      <div className="mb-4 inline-flex gap-1 rounded-xl bg-slate-100 p-1" role="tablist">{[["sito", "Sito web"], ["sponsor", "Sponsor & Partner"]].map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={`rounded-lg px-3 py-1.5 text-sm font-semibold ${tab === k ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-800"}`} data-testid={`web-tab-${k}`}>{l}</button>)}</div>
      {tab === "sito" ? <SitePanel race={ev} /> : <SponsorPanel eventId={ev.event_id} />}
    </div>);
}

export function WebSponsors() {
  const [rows, setRows] = useState([]);
  useEffect(() => { api.get("/web/events").then(({ data }) => setRows(data)).catch(() => {}); }, []);
  return (
    <div className="space-y-6" data-testid="web-sponsors">
      <H1 title="Sponsor & Partner" sub="Un'unica anagrafica di aziende: qui gestisci gli sponsor istituzionali; quelli dei singoli eventi si gestiscono nell'evento." />
      <SponsorPanel />
      <Card title="Sponsor dei singoli eventi" testid="web-sponsors-events">{rows.length === 0 ? <p className="text-sm text-slate-500">Nessun evento.</p> : <ul className="divide-y divide-slate-100 text-sm">{rows.map((e) => <li key={e.id} className="flex items-center justify-between gap-3 py-2.5"><span className="font-semibold text-slate-900">{e.nome}<span className="ml-2 font-normal text-slate-500">{e.sponsor} sponsor</span></span><Link to={wp(`eventi/${e.id}?scheda=sponsor`)} className="font-semibold underline" data-testid={`web-sponsors-event-${e.id}`}>Gestisci</Link></li>)}</ul>}</Card>
    </div>);
}

export function WebSettings() {
  return <div className="space-y-6" data-testid="web-settings"><H1 title="Impostazioni" sub="Indirizzo pubblico, dati dell'organizzazione, pubblicazione del sito e categorie di sponsorizzazione." /><IdentityCard /><SponsorCategories /></div>;
}
