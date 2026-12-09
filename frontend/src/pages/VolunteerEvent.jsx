import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import api, { formatApiError } from "@/lib/api";
import { StatusBadge, fileUrl, formatDateRange } from "@/components/crm";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import RouteMapDialog from "@/components/RouteMapDialog";
import MyGroupCard from "@/components/groups/MyGroupCard";
import { RouteCard } from "@/components/routes/RouteCard";
import {
  ArrowLeft, Phone, CalendarDays, MapPin, Clock, Users, UserCog, Navigation, Map as MapIcon,
  CalendarPlus, BedDouble, UtensilsCrossed, ClipboardList, Route as RouteIcon, ExternalLink,
CalendarCheck, } from "lucide-react";

// Stato OPERATIVO (mai lo stato commerciale/iniziale: 'da_contattare' non va mai mostrato).
const OP_STATO = {
  disponibilita_richiesta: { label: "Disponibilità richiesta", color: "blue" },
  disponibile: { label: "Disponibile", color: "green" },
  da_riconfermare: { label: "Da riconfermare", color: "orange" },
  confermato: { label: "Confermato", color: "green" },
  non_disponibile: { label: "Non disponibile", color: "red" },
  rinunciato: { label: "Rinunciato", color: "red" },
};
const CAT_LABEL = { staff: "Staff", collaboratore: "Staff", volontario: "Volontario" };

// Link «Aggiungi a Google Calendar»: si apre nel calendario della persona, senza collegare alcun account.
const gcalUrl = (event, incarichi) => {
  if (!event.data_inizio) return null;
  const c = (d) => d.slice(0, 10).replace(/-/g, "");
  const next = (d) => { const x = new Date(`${d.slice(0, 10)}T12:00:00Z`); x.setUTCDate(x.getUTCDate() + 1); return x.toISOString(); };
  const turni = incarichi.flatMap((i) => (i.orari || []).filter((o) => o.data && o.dalle && o.alle).map((o) => ({ ...o, team: i.team || i.mansione })));
  const t = (h) => `${h.replace(":", "")}00`;
  const one = turni.length === 1 && turni[0].alle > turni[0].dalle ? turni[0] : null;
  const dates = one ? `${c(one.data)}T${t(one.dalle)}/${c(one.data)}T${t(one.alle)}` : `${c(event.data_inizio)}/${c(next(event.data_fine || event.data_inizio))}`;
  const details = turni.map((o) => `${o.data.slice(0, 10).split("-").reverse().join("/")} ${o.dalle}–${o.alle}${o.team ? ` · ${o.team}` : ""}`).join("\n");
  const q = new URLSearchParams({ action: "TEMPLATE", text: event.nome || "Evento", dates, ctz: "Europe/Rome" });
  if (details) q.set("details", `Turni assegnati:\n${details}`);
  const loc = [event.localita, event.indirizzo, event.citta].filter(Boolean).join(", ");
  if (loc) q.set("location", loc);
  return `https://calendar.google.com/calendar/render?${q.toString()}`;
};

const itDate = (s) => (s || "").slice(0, 10).split("-").reverse().join("/");

const dayLabel = (d) => { try { return new Date(`${d}T12:00:00`).toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long" }); } catch { return d; } };
// Raggruppa gli incarichi per giornata (ordine cronologico); senza orari: gruppo finale «Orario da definire».
const incarichiByDay = (incs) => {
  const g = {};
  incs.forEach((inc) => {
    if (!inc.orari.length) (g.tbd = g.tbd || []).push({ inc, orari: [] });
    [...new Set(inc.orari.map((o) => o.data))].forEach((day) => (g[day] = g[day] || []).push({ inc, orari: inc.orari.filter((o) => o.data === day) }));
  });
  return Object.keys(g).sort((a, b) => (a === "tbd" ? 1 : b === "tbd" ? -1 : a.localeCompare(b)))
    .map((day) => ({ day, items: g[day].sort((x, y) => (x.orari[0]?.dalle || "99").localeCompare(y.orari[0]?.dalle || "99")) }));
};

function Row({ icon: Icon, label, value }) {
  if (!value) return null;
  return (
    <div className="flex items-start gap-2 text-sm">
      <Icon className="w-4 h-4 text-slate-400 mt-0.5 shrink-0" />
      <span className="text-slate-500 min-w-[92px]">{label}</span>
      <span className="text-slate-800 font-medium">{value}</span>
    </div>
  );
}

function Block({ title, children, icon: Icon, testid }) {
  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm" data-testid={testid}>
      <div className="flex items-center gap-2 mb-3"><Icon className="w-5 h-5 text-tiffany-active" /><h2 className="font-display font-bold text-slate-900">{title}</h2></div>
      {children}
    </div>
  );
}

export default function VolunteerEvent() {
  const { id } = useParams();
  const nav = useNavigate();
  const [d, setD] = useState(null);
  const [route, setRoute] = useState(null); // { gpxUrl, title }

  useEffect(() => {
    api.get(`/me/events/${id}`).then(({ data }) => setD(data)).catch(() => { toast.error("Evento non trovato"); nav("/app"); });
  }, [id, nav]);

  if (!d) return <div className="text-slate-400 text-center py-10">Caricamento...</div>;
  const { event, presence, team, team_leader, colleagues, maps, lodgings = [], meals = [], incarichi = [], disponibilita = [], gruppi = [] } = d;
  const multi = incarichi.length > 1;
  const giorni = event.giorni_descrizioni && Object.keys(event.giorni_descrizioni).length
    ? Object.entries(event.giorni_descrizioni).sort(([a], [b]) => a.localeCompare(b)) : [];


  const arrivo = [presence.data_arrivo, presence.ora_arrivo].filter(Boolean).join(" ");
  const partenza = [presence.data_partenza, presence.ora_partenza].filter(Boolean).join(" ");
  const eventAddr = [event.localita, event.indirizzo, event.citta].filter(Boolean).join(", ");

  return (
    <div className="space-y-4 animate-fade-up pb-8">
      <button onClick={() => nav("/app")} className="flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800" data-testid="vol-back"><ArrowLeft className="w-4 h-4" />Indietro</button>

      {/* EVENTO */}
      <div className="bg-slate-900 rounded-2xl p-6 text-white relative overflow-hidden" data-testid="vol-event-header">
        <div className="absolute -right-16 -top-16 w-52 h-52 rounded-full bg-tiffany/20 blur-2xl" />
        <div className="relative">
          <div className="text-[11px] font-semibold tracking-wide text-tiffany uppercase mb-2">Partecipazione</div>
          <div className="flex items-start gap-4">
            {event.logo_url && <img src={fileUrl(event.logo_url)} alt="" className="w-16 h-16 rounded-xl object-contain bg-white p-2 shrink-0" data-testid="vol-event-logo" />}
            <div className="min-w-0">
              <h1 className="font-display text-2xl font-bold leading-tight">{event.nome}</h1>
              <div className="flex items-center gap-1.5 text-slate-300 text-sm mt-2"><CalendarDays className="w-4 h-4" />{event.data_inizio}{event.data_fine && event.data_fine !== event.data_inizio ? ` → ${event.data_fine}` : ""}{event.ora_inizio ? ` · ${event.ora_inizio}` : ""}</div>
              {eventAddr && <div className="flex items-center gap-1.5 text-slate-300 text-sm mt-1"><MapPin className="w-4 h-4" />{eventAddr}</div>}
            </div>
          </div>
          {event.descrizione && <p className="text-slate-300 text-sm mt-3">{event.descrizione}</p>}
          <div className="flex flex-wrap gap-2 mt-4">
            {gcalUrl(event, incarichi) && <a href={gcalUrl(event, incarichi)} target="_blank" rel="noreferrer" data-testid="vol-sync-event" className="inline-flex items-center px-4 h-10 rounded-md bg-tiffany hover:bg-tiffany-hover text-slate-900 text-sm font-semibold"><CalendarPlus className="w-4 h-4 mr-1.5" />Aggiungi a Google Calendar</a>}
          </div>
        </div>
      </div>

      {/* IL MIO INCARICO */}
      <Block title={multi ? "Incarichi" : "Incarico"} icon={UserCog} testid="vol-incarico">
        <div className="space-y-2">
          <div className="flex items-center gap-2 flex-wrap">
            {presence.categoria && <StatusBadge color={presence.categoria === "volontario" ? "green" : "blue"}>{CAT_LABEL[presence.categoria] || presence.categoria}</StatusBadge>}
            {OP_STATO[presence.stato] && <StatusBadge color={OP_STATO[presence.stato].color} data-testid="vol-op-stato">{OP_STATO[presence.stato].label}</StatusBadge>}
          </div>
          {!multi && <>
          <Row icon={UserCog} label="Ruolo" value={incarichi[0] ? incarichi[0].mansione : presence.ruolo} />
          <Row icon={MapIcon} label="Area" value={presence.area} />
          <Row icon={Users} label="Team" value={team?.nome} />
          <Row icon={UserCog} label="Team Leader" value={team_leader ? `${team_leader.cognome || ""} ${team_leader.nome}`.trim() : null} />
          <Row icon={UserCog} label="Referente" value={presence.responsabile} />
          <Row icon={MapPin} label="Luogo" value={presence.luogo_operativo || team?.luogo_operativo} />
          <Row icon={Navigation} label="Ritrovo" value={presence.punto_ritrovo || team?.punto_ritrovo} />
          <Row icon={Clock} label="Arrivo" value={arrivo} />
          <Row icon={Clock} label="Partenza" value={partenza} />
            {(incarichi[0]?.orari || []).map((o, i) => <Row key={i} icon={Clock} label="Turno" value={`${dayLabel(o.data)} · ${o.dalle} – ${o.alle}`} />)}
            <Row icon={Phone} label="Tel. Team Leader" value={incarichi[0]?.team_leader_telefono} />
          </>}
          {multi && incarichiByDay(incarichi).map((g) => (
            <div key={g.day} className="space-y-2" data-testid="vol-incarichi-day">
              {g.day !== "tbd" && <div className="text-sm font-bold text-slate-900 capitalize pt-1">{dayLabel(g.day)}</div>}
              {g.items.map(({ inc, orari }) => (
                <div key={`${inc.n}-${g.day}`} className={`rounded-xl border p-3 ${inc.n === 1 ? "border-tiffany/60 bg-tiffany-light/30" : "border-violet-200 bg-violet-50/50"}`} data-testid={`vol-incarico-card-${inc.n}`}>
                  <div className="text-xs font-bold uppercase tracking-wide text-slate-500">{inc.titolo}{inc.team ? ` – ${inc.team}` : ""}</div>
                  {orari.length > 0 && <div className="text-lg font-bold text-slate-900 mt-0.5" data-testid="vol-incarico-orario">{orari.map((o) => `${o.dalle} – ${o.alle}`).join(" · ")}</div>}
                  <div className="mt-1">
                    <Row icon={UserCog} label="Mansione" value={inc.mansione} />
                    <Row icon={Users} label="Team Leader" value={inc.team_leader} />
                    {inc.team_leader_telefono && <a href={`tel:${inc.team_leader_telefono.replace(/\s/g, "")}`} className="flex items-center gap-2 py-1 text-sm font-semibold text-tiffany-fg"><Phone className="w-4 h-4" />{inc.team_leader_telefono}</a>}
                    <Row icon={MapPin} label="Luogo" value={inc.luogo} />
                    <Row icon={Navigation} label="Ritrovo" value={inc.ritrovo} />
                  </div>
                  {inc.note && <p className="text-sm text-slate-600 mt-1 whitespace-pre-wrap">{inc.note}</p>}
                </div>
              ))}
            </div>
          ))}
          {presence.note_operative && <p className="text-sm text-slate-600 bg-slate-50 rounded-lg p-3 mt-2 whitespace-pre-wrap">{presence.note_operative}</p>}
        </div>
      </Block>

      {gruppi.map((g) => <MyGroupCard key={g.nome} g={g} eventName={event.nome} />)}

      {disponibilita.length > 0 && (
        <Block title="Disponibilità" icon={CalendarCheck} testid="vol-disponibilita">
          <div className="space-y-3">
            {disponibilita.map((x) => (
              <div key={x.data} data-testid={`vol-disp-${x.data}`}>
                <div className="font-semibold text-slate-900">{x.giorno}</div>
                {x.righe.map((r, i) => <div key={i} className="text-sm text-slate-700">{[r.fascia, r.dalle && `${r.dalle} – ${r.alle}`].filter(Boolean).join(": ")}</div>)}
              </div>))}
          </div>
        </Block>
      )}

      {/* BRIEFING */}
      {(event.data_inizio || giorni.length > 0 || event.note) && (
        <Block title="Data evento" icon={ClipboardList} testid="vol-briefing">
          <div className="space-y-3">
            {event.data_inizio && <div className="font-semibold text-slate-900" data-testid="vol-event-dates">{itDate(event.data_inizio)}{event.data_fine && event.data_fine !== event.data_inizio ? ` – ${itDate(event.data_fine)}` : ""}</div>}
{d.briefing_visibile && <div data-testid="vol-briefing-generale"><div className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-1.5">Briefing generale</div><button type="button" onClick={() => nav(`/evento/${id}/briefing`)} className="inline-flex items-center gap-1.5 rounded-lg bg-tiffany hover:bg-tiffany-hover px-3.5 h-10 text-sm font-semibold text-slate-900" data-testid="vol-open-general-briefing"><ClipboardList className="w-4 h-4" />Apri il Briefing generale</button></div>}
            {giorni.map(([day, desc]) => (
              <div key={day} className="border-l-2 border-tiffany pl-3">
                <div className="text-xs font-semibold text-slate-700">{day}</div>
                <p className="text-sm text-slate-600 whitespace-pre-wrap">{desc}</p>
              </div>
            ))}
            {event.note && <p className="text-sm text-slate-600 bg-slate-50 rounded-lg p-3 whitespace-pre-wrap">{event.note}</p>}
          </div>
        </Block>
      )}

      {/* PERCORSI E MAPPE */}
      {maps.length > 0 && (
        <Block title="Percorsi e mappe" icon={MapIcon} testid="vol-mappe">
          <div className="space-y-3">
            {maps.map((m) => <RouteCard key={m.id} m={m} eventId={id} autoOpen={new URLSearchParams(window.location.search).get("percorso") === m.id} />)}
          </div>
        </Block>
      )}

      {/* LA MIA OSPITALITÀ */}
      {lodgings.length > 0 && (
        <Block title="Ospitalità" icon={BedDouble} testid="vol-ospitalita">
          <div className="space-y-3">
            {lodgings.map((l, i) => {
              const st = l.struttura || {};
              const addr = st.indirizzo || l.indirizzo;
              const fullAddr = [st.nome || l.struttura_nome, addr, st.citta].filter(Boolean).join(", ");
              return (
                <div key={l.id || i} className="border border-slate-200 rounded-xl p-3" data-testid={`vol-lodging-${l.id || i}`}>
                  <div className="font-semibold text-slate-800 text-sm">{st.nome || l.struttura_nome || "Struttura"}{l.tipo_struttura ? ` · ${l.tipo_struttura}` : ""}</div>
                  <div className="mt-1 space-y-1">
                    <Row icon={MapPin} label="Indirizzo" value={addr} />
                    <Row icon={BedDouble} label="Camera" value={[l.numero_camera, l.tipo_camera && `${l.tipo_camera.charAt(0).toUpperCase()}${l.tipo_camera.slice(1)}`].filter(Boolean).join(" · ")} />
                    <Row icon={Users} label="Altri occupanti" value={l.compagni_camera} />
                    <Row icon={CalendarDays} label="Arrivo" value={l.check_in && l.check_in.split("-").reverse().join("/")} />
                    <Row icon={CalendarDays} label="Partenza" value={l.check_out && l.check_out.split("-").reverse().join("/")} />
                    <Row icon={CalendarDays} label="Notti" value={l.notti != null ? (l.notti === 1 ? "1 notte" : `${l.notti} notti`) : null} />
                  </div>
                  <div>{l.date_mancanti && <p className="mt-1 text-xs text-amber-700" data-testid="vol-lodging-missing-dates">Date da completare</p>}
                  </div>
                  {l.note && <p className="text-sm text-slate-600 bg-slate-50 rounded-lg p-3 mt-2 whitespace-pre-wrap">{l.note}</p>}
                </div>
              );
            })}
          </div>
        </Block>
      )}

      {/* I MIEI PASTI */}
      {meals.length > 0 && (
        <Block title="I pasti" icon={UtensilsCrossed} testid="vol-pasti">
          <div className="space-y-3">
            {meals.map((m, i) => {
              const st = m.struttura || {};
              const luogo = st.nome || m.struttura_nome || m.luogo;
              const fullAddr = [luogo, st.indirizzo || m.indirizzo, st.citta].filter(Boolean).join(", ");
              return (
                <div key={m.id || i} className="border border-slate-200 rounded-xl p-3" data-testid={`vol-meal-${m.id || i}`}>
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <div className="font-semibold text-slate-800 text-sm capitalize">{[formatDateRange(m.data_inizio || m.data, m.data_fine), m.tipo_pasto].filter(Boolean).join(" · ")}</div>
                    {m.orario && <span className="text-xs text-slate-500">{m.orario}</span>}
                  </div>
                  <div className="mt-1 space-y-1">
                    <Row icon={MapPin} label="Luogo" value={luogo} />
                    <Row icon={UtensilsCrossed} label="Servizio" value={m.tipologia_servizio} />
                  </div>
                  {m.note && <p className="text-sm text-slate-600 bg-slate-50 rounded-lg p-3 mt-2 whitespace-pre-wrap">{m.note}</p>}
                </div>
              );
            })}
          </div>
        </Block>
      )}

      {/* IL MIO TEAM */}
      {colleagues.length > 0 && (
        <Block title="Il team" icon={Users} testid="vol-team">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {colleagues.map((c, i) => (
              <div key={i} className="flex items-center gap-3 border border-slate-200 rounded-xl p-3">
                {c.foto_url ? <img src={fileUrl(c.foto_url)} alt="" className="w-10 h-10 rounded-full object-cover" /> : <div className="w-10 h-10 rounded-full bg-tiffany-light flex items-center justify-center text-tiffany-fg font-bold">{(c.nome || "?")[0]}</div>}
                <div className="min-w-0">
                  <div className="text-sm font-medium text-slate-800 truncate">{c.cognome} {c.nome}</div>
                  <div className="text-xs text-slate-500">{c.ruolo}{c.is_leader ? " · Team Leader" : ""}</div>
                </div>
              </div>
            ))}
          </div>
        </Block>
      )}

      <RouteMapDialog open={!!route} onOpenChange={(o) => !o && setRoute(null)} gpxUrl={route?.gpxUrl} title={route?.title} />
    </div>
  );
}
