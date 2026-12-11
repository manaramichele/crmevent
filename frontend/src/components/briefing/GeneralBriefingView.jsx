import { useEffect, useState } from "react";
import QRCode from "qrcode";
import { fileUrl } from "@/components/crm";
import { RouteCard } from "@/components/routes/RouteCard";
import { BedDouble, CalendarDays, Info, ListChecks, Map as MapIcon, MapPin, Navigation, Phone, Smartphone, Users, Utensils } from "lucide-react";

const Sec = ({ id, icon: Icon, title, children }) => (
  <section className="pt-6" data-testid={`gb-section-${id}`}>
    <h2 className="flex items-center gap-2.5 border-b border-slate-200 pb-2 mb-3 font-display text-lg font-bold text-slate-900">
      <span className="flex h-7 w-7 items-center justify-center rounded-full bg-tiffany text-slate-900"><Icon className="w-4 h-4" /></span>{title}</h2>
    {children}
  </section>
);
const Text = ({ children }) => (children ? <p className="text-sm text-slate-700 whitespace-pre-wrap mb-2">{children}</p> : null);
const Tel = ({ t }) => (t ? <a href={`tel:${String(t).replace(/\s/g, "")}`} className="inline-flex items-center gap-1 text-slate-800 font-medium"><Phone className="w-3.5 h-3.5" />{t}</a> : null);

function Place({ p }) {
  return (
    <div className="rounded-lg border border-slate-200 p-3 text-sm" data-testid="gb-place">
      <div className="font-semibold text-slate-900">{p.nome}</div>
      {(p.giorni || p.orari) && <div className="text-tiffany-fg font-semibold">{[p.giorni, p.orari && `ore ${p.orari}`].filter(Boolean).join(" · ")}</div>}
      {p.indirizzo && <div className="flex gap-1.5 text-slate-600 mt-0.5"><MapPin className="w-4 h-4 shrink-0 mt-0.5" />{p.indirizzo}</div>}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 mt-1.5">
        <Tel t={p.telefono} />
        {p.maps_url && <a href={p.maps_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-tiffany-fg font-semibold underline"><Navigation className="w-3.5 h-3.5" />Apri in Google Maps</a>}
      </div>
      {p.note && <div className="text-xs text-slate-500 mt-1.5 whitespace-pre-wrap">{p.note}</div>}
    </div>
  );
}

const Meal = ({ id, title, m }) => (m && (m.luoghi?.length || m.note) ? (
  <Sec id={id} icon={Utensils} title={title}><div className="space-y-2">{m.luoghi.map((p, i) => <Place key={i} p={p} />)}</div><div className="mt-2"><Text>{m.note}</Text></div></Sec>
) : null);

export default function GeneralBriefingView({ d }) {
  const [qr, setQr] = useState("");
  useEffect(() => { if (d?.access_url) QRCode.toDataURL(d.access_url, { margin: 1, width: 220 }).then(setQr).catch(() => setQr("")); }, [d?.access_url]);
  if (!d) return null;
  const ev = d.event, info = d.info || {}, pr = d.programma || {}, org = d.organigramma || [], osp = d.ospitalita || {};
  const hasVice = org.some((t) => t.vice.length), hasTel = org.some((t) => t.telefono);
  return (
    <article className="bg-white rounded-2xl border border-slate-200 p-5 sm:p-8" data-testid="general-briefing">
      <header className="flex items-center gap-4 border-b-2 border-tiffany pb-4">
        {ev.logo_url && <img src={fileUrl(ev.logo_url)} alt="" className="h-16 w-24 object-contain shrink-0" data-testid="gb-logo" />}
        <div className="min-w-0">
          <div className="text-[11px] font-bold tracking-wide text-tiffany-fg uppercase">Briefing generale</div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-slate-900 leading-tight" data-testid="gb-title">{ev.nome}{ev.edizione && <span className="text-slate-400 text-lg font-semibold"> · {ev.edizione}</span>}</h1>
          <div className="text-sm text-slate-700 mt-1">{[ev.date, ev.luogo].filter(Boolean).join(" · ")}</div>
          <div className="text-xs text-slate-500 mt-0.5" data-testid="gb-updated">{[ev.organizzazione && `Organizzazione: ${ev.organizzazione}`, `Aggiornato il ${d.updated_at}`].filter(Boolean).join(" · ")}</div>
        </div>
      </header>
      {Object.keys(info).length > 0 && <Sec id="info" icon={Info} title="Informazioni generali">
        {info.orari && <p className="text-sm text-slate-700 mb-2"><b>Orari principali:</b> {info.orari}</p>}
        <Text>{info.descrizione}</Text><Text>{info.note}</Text><Text>{info.extra}</Text></Sec>}
      {(pr.giorni?.length > 0 || pr.extra) && <Sec id="programma" icon={CalendarDays} title="Programma dell'evento">
        <div className="divide-y divide-slate-100">{(pr.giorni || []).map((g) => <div key={g.data} className="flex gap-4 py-2 text-sm"><div className="w-24 shrink-0 font-semibold text-slate-900">{g.data}</div><div className="text-slate-700 whitespace-pre-wrap">{g.testo}</div></div>)}</div>
        <div className="mt-2"><Text>{pr.extra}</Text></div></Sec>}
      {org.length > 0 && <Sec id="organigramma" icon={Users} title="Organigramma">
        <div className="overflow-x-auto table-scroll"><table className="w-full text-sm" data-testid="gb-org-table">
          <thead><tr className="bg-slate-50 text-left text-[11px] uppercase tracking-wide text-tiffany-fg"><th className="px-3 py-2">Team</th><th className="px-3 py-2">Team Leader</th>{hasVice && <th className="px-3 py-2">Vice responsabili</th>}{hasTel && <th className="px-3 py-2">Telefono referente</th>}</tr></thead>
          <tbody>{org.map((t) => <tr key={t.id} className="border-b border-slate-100"><td className="px-3 py-2 font-semibold text-slate-900">{t.team}</td><td className="px-3 py-2">{t.leader || <span className="text-slate-400">da definire</span>}</td>
            {hasVice && <td className="px-3 py-2">{t.vice.join(", ")}</td>}{hasTel && <td className="px-3 py-2 whitespace-nowrap"><Tel t={t.telefono} /></td>}</tr>)}</tbody>
        </table></div></Sec>}
      {d.percorsi?.length > 0 && <Sec id="percorsi" icon={MapIcon} title="Percorsi e mappe"><div className="grid gap-4 md:grid-cols-2">{d.percorsi.map((m) => <RouteCard key={m.id} m={m} eventId={ev.id} />)}</div></Sec>}
      {(osp.strutture?.length > 0 || osp.note) && <Sec id="ospitalita" icon={BedDouble} title="Ospitalità">
        <div className="grid gap-2 sm:grid-cols-2">{(osp.strutture || []).map((p, i) => <Place key={i} p={p} />)}</div><div className="mt-2"><Text>{osp.note}</Text></div></Sec>}
      <div className="grid gap-x-6 md:grid-cols-2 2xl:grid-cols-3"><Meal id="colazione" title="Colazione" m={d.colazione} /><Meal id="pranzo" title="Pranzo" m={d.pranzo} /><Meal id="cena" title="Cena" m={d.cena} /></div>
      {d.operative?.length > 0 && <Sec id="operative" icon={ListChecks} title="Informazioni operative">
        <div className="space-y-3">{d.operative.map((o, i) => <div key={i} className="text-sm"><div className="font-semibold text-slate-900">{o.titolo}</div><div className="text-slate-700 whitespace-pre-wrap">{o.testo}</div></div>)}</div></Sec>}
      {d.contatti?.length > 0 && <Sec id="contatti" icon={Phone} title="Contatti utili">
        <div className="divide-y divide-slate-100">{d.contatti.map((c, i) => <div key={i} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm"><div><span className="font-semibold text-slate-900">{c.titolo}</span>{c.testo && <span className="text-slate-600"> · {c.testo}</span>}</div><Tel t={c.telefono} /></div>)}</div></Sec>}
      {d.area_personale && <section className="mt-8 flex items-center gap-4 rounded-xl border-l-4 border-tiffany bg-slate-50 p-4" data-testid="gb-section-area-personale">
        <div className="min-w-0 flex-1 text-sm">
          <div className="flex items-center gap-2 font-display font-bold text-slate-900 text-base"><Smartphone className="w-4 h-4" />Area personale CRMEvent</div>
          <p className="text-slate-700 mt-1">{d.access_text}</p>
          <a href={d.access_url} className="font-semibold text-tiffany-fg underline break-all" data-testid="gb-access-url">{d.access_url}</a>
          <p className="text-xs text-slate-500 mt-1">{d.home_text}</p>
        </div>
        {qr && <img src={qr} alt="QR accesso" className="w-24 h-24 shrink-0" data-testid="gb-access-qr" />}
      </section>}
    </article>
  );
}
