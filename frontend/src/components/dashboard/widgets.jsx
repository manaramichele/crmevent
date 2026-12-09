import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from "recharts";
import { CalendarDays, Users, HeartHandshake, ListChecks, Circle, Loader, CheckCircle2, AlertTriangle, BellRing, ClipboardList, Flag } from "lucide-react";
import { API } from "@/lib/api";
import { itDate, stateOf } from "@/components/gantt/util";

const C = { completate: "#22c55e", in_corso: "#3b82f6", da_iniziare: "#94a3b8", in_ritardo: "#ef4444", scadenza: "#f59e0b" };
const CL = { completate: "Completate", in_corso: "In corso", da_iniziare: "Da iniziare", in_ritardo: "In ritardo" };
export const Empty = ({ text, action, onAction, testid }) => <div className="flex flex-col items-center justify-center gap-2 py-8 text-center text-sm text-slate-400" data-testid={testid}>{text}{action && <button type="button" onClick={onAction} className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50">{action}</button>}</div>;

export function Summary({ d, go }) {
  const nav = useNavigate();
  const cards = [["eventi", "Eventi attivi", CalendarDays, "#0abab5", () => nav("/eventi")], ["staff", "Staff", Users, "#6366f1", () => go.staff("staff")], ["volontari", "Volontari", HeartHandshake, "#ec4899", () => go.staff("volunteer")],
    ["attivita", "Attività totali", ListChecks, "#0f172a", () => go.crono(null)], ["da_iniziare", "Da iniziare", Circle, C.da_iniziare, () => go.crono({ key: "cls:da_iniziare", label: "Attività da iniziare" })],
    ["in_corso", "In corso", Loader, C.in_corso, () => go.crono({ key: "cls:in_corso", label: "Attività in corso" })], ["completate", "Completate", CheckCircle2, C.completate, () => go.crono({ key: "cls:completate", label: "Attività completate" })],
    ["in_ritardo", "In ritardo", AlertTriangle, C.in_ritardo, () => go.crono({ key: "late", label: "Attività in ritardo" })], ["followup", "Follow-up in scadenza", BellRing, C.scadenza, () => go.deadlines()]].filter(([k]) => d[k] !== null && d[k] !== undefined);
  return (
    <div className="grid grid-cols-3 sm:grid-cols-5 xl:grid-cols-9 gap-2" data-testid="w-summary">
      {cards.map(([k, l, Icon, color, run]) => (
        <button key={k} type="button" onClick={run} className="rounded-xl border border-slate-200 bg-white p-3 text-left shadow-sm transition-transform hover:-translate-y-0.5 hover:border-slate-300" data-testid={`sum-${k}`}>
          <div className="flex items-center justify-between"><span className="flex h-7 w-7 items-center justify-center rounded-lg" style={{ background: `${color}1a`, color }}><Icon className="w-4 h-4" /></span>{k === "in_ritardo" && d[k] > 0 && <span className="h-2 w-2 rounded-full bg-red-500 animate-pulse" />}</div>
          <div className="mt-1.5 text-2xl font-bold text-slate-900">{d[k]}</div><div className="truncate text-[11px] text-slate-500">{l}</div></button>))}
    </div>
  );
}

export function Readiness({ d, go }) {
  const nav = useNavigate();
  if (!d.length) return <Empty text="Non hai ancora creato eventi" action="Vai agli eventi" onAction={() => nav("/eventi")} testid="w-readiness-empty" />;
  return (
    <div className="divide-y divide-slate-100" data-testid="w-readiness">
      {d.map((e) => (
        <div key={e.id} className="flex items-center gap-3 py-2.5" data-testid={`ready-${e.id}`}>
          <button type="button" onClick={() => nav("/eventi", { state: { open: e.id } })} className="flex min-w-0 flex-1 items-center gap-3 text-left" data-testid={`ready-open-${e.id}`}>
            {e.logo ? <img src={`${API}/public/event-logo/${e.id}`} alt="" className="h-10 w-10 shrink-0 rounded-lg border border-slate-100 bg-white object-contain p-0.5" /> : <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-400"><Flag className="w-4 h-4" /></span>}
            <span className="min-w-0"><span className="block truncate text-sm font-semibold text-slate-900">{e.nome}</span><span className="block text-xs text-slate-500">{itDate(e.data) || "Data da definire"}{e.giorni !== null ? ` · ${e.giorni === 0 ? "oggi" : `tra ${e.giorni} giorni`}` : e.concluso ? " · concluso" : ""}</span></span></button>
          <div className="w-[46%] shrink-0">
            {e.totale === null ? null : e.totale === 0 ? <div className="text-xs text-slate-400" data-testid={`ready-none-${e.id}`}>Nessuna attività pianificata</div> : <>
              <button type="button" onClick={() => go.event(e.id, null)} className="block w-full" title="Apri le attività dell'evento" data-testid={`ready-bar-${e.id}`}>
                <div className="flex justify-between text-xs"><span className="font-semibold text-slate-800">{e.percent}%</span><span className="text-slate-500">{e.completate} di {e.totale} completate</span></div>
                <div className="mt-1 h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-emerald-500 transition-all duration-500" style={{ width: `${e.percent}%` }} /></div></button>
              {e.in_ritardo > 0 && <button type="button" onClick={() => go.event(e.id, { key: "late", label: "Attività in ritardo" })} className="mt-1 text-xs font-semibold text-red-600 hover:underline" data-testid={`ready-late-${e.id}`}>{e.in_ritardo} in ritardo</button>}</>}
          </div>
        </div>))}
    </div>
  );
}

export function Donut({ d, go }) {
  if (!d.totale) return <Empty text="Non ci sono attività per gli eventi selezionati" testid="w-donut-empty" />;
  const open = (k) => go.crono(k === "in_ritardo" ? { key: "late", label: "Attività in ritardo" } : { key: `cls:${k}`, label: `Attività ${CL[k].toLowerCase()}` });
  return (
    <div className="flex flex-wrap items-center gap-4" data-testid="w-donut">
      <div className="relative h-44 w-44 shrink-0">
        <ResponsiveContainer><PieChart><Pie data={d.categorie.filter((c) => c.n)} dataKey="n" nameKey="key" innerRadius={52} outerRadius={78} paddingAngle={2} onClick={(x) => open(x.key)} className="cursor-pointer">
          {d.categorie.filter((c) => c.n).map((c) => <Cell key={c.key} fill={C[c.key]} stroke="none" />)}</Pie><Tooltip formatter={(v, n) => [`${v} attività (${Math.round((v / d.totale) * 100)}%)`, CL[n]]} /></PieChart></ResponsiveContainer>
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center"><span className="text-2xl font-bold text-slate-900" data-testid="donut-total">{d.totale}</span><span className="text-[11px] text-slate-500">attività</span></div>
      </div>
      <div className="min-w-[10rem] flex-1 space-y-1">{d.categorie.map((c) => (
        <button key={c.key} type="button" onClick={() => open(c.key)} className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-sm hover:bg-slate-50" data-testid={`donut-${c.key}`}>
          <span className="h-2.5 w-2.5 rounded-full" style={{ background: C[c.key] }} /><span className="flex-1 text-slate-700">{CL[c.key]}</span><b className="text-slate-900">{c.n}</b><span className="w-10 text-right text-xs text-slate-500">{c.percent}%</span></button>))}</div>
    </div>
  );
}

export function StaffW({ d, go }) {
  const vg = d.volontari_gruppi || 0;
  const tot = d.staff + d.volontari + vg;
  if (!tot && !d.adesioni) return <Empty text="Non hai ancora assegnato Staff o Volontari" action="Vai a Staff / Volontari" onAction={() => go.staff("staff")} testid="w-staff-empty" />;
  const stat = (k, l, v, run, red) => <button type="button" onClick={run} className="rounded-lg bg-slate-50 px-2.5 py-2 text-left hover:bg-slate-100" data-testid={`staff-${k}`}><div className={`text-lg font-bold ${red && v ? "text-amber-600" : "text-slate-900"}`}>{v}</div><div className="text-[11px] text-slate-500">{l}</div></button>;
  const pie = [{ key: "Staff", n: d.staff, c: "#6366f1" }, { key: "Volontari individuali", n: d.volontari, c: "#ec4899" }, { key: "Volontari dei gruppi", n: vg, c: "#f59e0b" }].filter((x) => x.n);
  return (
    <div className="space-y-3" data-testid="w-staff">
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative h-28 w-28 shrink-0"><ResponsiveContainer><PieChart><Pie data={pie} dataKey="n" nameKey="key" innerRadius={34} outerRadius={50} paddingAngle={2}>{pie.map((x) => <Cell key={x.key} fill={x.c} stroke="none" />)}</Pie><Tooltip /></PieChart></ResponsiveContainer>
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center text-lg font-bold text-slate-900">{tot}</div></div>
        <div className="grid flex-1 grid-cols-3 gap-1.5">{stat("staff", "Staff", d.staff, () => go.staff("staff"))}{stat("volontari", vg ? "Volontari individuali" : "Volontari", d.volontari, () => go.staff("volunteer"))}{stat("adesioni", "Adesioni ricevute", d.adesioni, () => go.staff("staff"))}
          {stat("assegnate", "Assegnate", d.assegnate, () => go.staff("staff"))}{stat("da_assegnare", "Da assegnare", d.da_assegnare, () => go.staff("staff"), true)}{stat("da_coprire", "Postazioni da coprire", d.da_coprire, () => go.staff("staff"), true)}</div>
      </div>
      {d.gruppi > 0 && <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-4" data-testid="staff-groups">{stat("vol_gruppi", "Volontari dei gruppi", vg, () => go.staff("volunteer"))}{stat("tot_vol", "Totale volontari", d.totale_volontari, () => go.staff("volunteer"))}
        {stat("tot_persone", "Totale persone", d.totale_persone, () => go.staff("staff"))}{stat("gruppi_attesa", "Disponibili non confermati", d.gruppi_in_attesa, () => go.staff("volunteer"), true)}</div>}
      <div className="max-h-56 space-y-2 overflow-y-auto pr-1">{d.postazioni.map((p) => { const col = p.percent === null ? "#94a3b8" : p.percent >= 100 ? "#22c55e" : p.percent >= 50 ? "#f59e0b" : "#ef4444"; return (
        <button key={p.id} type="button" onClick={() => go.staff("staff", p.evento_id)} className="block w-full text-left" data-testid={`staff-team-${p.id}`}>
          <div className="flex justify-between gap-2 text-xs"><span className="truncate font-medium text-slate-700">{p.nome}<span className="ml-1 font-normal text-slate-400">{p.evento}</span></span>
            <span className="shrink-0 text-slate-500">{p.necessarie ? `${p.assegnate} di ${p.necessarie} · ${p.mancanti ? `mancano ${p.mancanti}` : p.esubero ? `${p.esubero} in esubero` : "copertura completa"} · ${p.percent}%` : `${p.assegnate} assegnate`}{p.gruppi ? ` · ${p.gruppi} dai gruppi` : ""}</span></div>
          {p.necessarie && <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full transition-all duration-500" style={{ width: `${Math.min(100, p.percent)}%`, background: col }} /></div>}</button>); })}
        {d.postazioni.length === 0 && <div className="text-xs text-slate-400">Nessun Team configurato per gli eventi selezionati.</div>}</div>
    </div>
  );
}

const GR = [["ritardo", "In ritardo", "#ef4444"], ["oggi", "Oggi", "#f59e0b"], ["domani", "Domani", "#f59e0b"], ["sette", "Prossimi 7 giorni", "#0abab5"], ["trenta", "Prossimi 30 giorni", "#94a3b8"]];
export function Deadlines({ d, states, mine, setMine, go }) {
  const [all, setAll] = useState(false);
  const [only, setOnly] = useState(null);
  const nav = useNavigate();
  const items = d.filter((x) => (!mine || x.mine) && (!only || x.gruppo === only));
  const open = (x) => (x.tipo === "attivita" ? go.task(x) : nav("/aziende"));
  return (
    <div className="space-y-2" data-testid="w-deadlines">
      <div className="flex flex-wrap items-center gap-1.5">
        <div className="flex rounded-lg border border-slate-200 p-0.5 text-xs font-semibold">{[[false, "Tutte le scadenze"], [true, "Solo le mie"]].map(([v, l]) => <button key={l} type="button" onClick={() => setMine(v)} className={`rounded-md px-2.5 py-1 ${mine === v ? "bg-slate-900 text-white" : "text-slate-600"}`} data-testid={`dl-mine-${v}`}>{l}</button>)}</div>
        {GR.map(([k, l, c]) => { const n = d.filter((x) => (!mine || x.mine) && x.gruppo === k).length; return <button key={k} type="button" onClick={() => { setOnly(only === k ? null : k); setAll(true); }} className={`rounded-full border px-2 py-0.5 text-xs ${only === k ? "border-slate-900 bg-slate-900 text-white" : "border-slate-200 text-slate-600"}`} data-testid={`dl-group-${k}`}><span className="mr-1 inline-block h-1.5 w-1.5 rounded-full" style={{ background: c }} />{l} {n}</button>; })}
      </div>
      {items.length === 0 ? <Empty text="Non ci sono scadenze imminenti" testid="w-deadlines-empty" /> : <div className="divide-y divide-slate-100">
        {items.slice(0, all ? 200 : 6).map((x) => { const g = GR.find((y) => y[0] === x.gruppo); return (
          <button key={x.tipo + x.id} type="button" onClick={() => open(x)} className="flex w-full items-center gap-2.5 py-2 text-left hover:bg-slate-50" data-testid={`dl-item-${x.id}`}>
            <span className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${x.tipo === "attivita" ? "bg-tiffany/10 text-tiffany-active" : "bg-violet-100 text-violet-600"}`}>{x.tipo === "attivita" ? <ClipboardList className="w-4 h-4" /> : <BellRing className="w-4 h-4" />}</span>
            <span className="min-w-0 flex-1"><span className="block truncate text-sm font-medium text-slate-800">{x.titolo}</span><span className="block truncate text-xs text-slate-500">{[x.tipo === "attivita" ? "Attività" : "Follow-up", x.evento, x.assignee, x.priorita && x.priorita !== "normale" && `priorità ${x.priorita}`, x.tipo === "attivita" ? stateOf(states, x.stato).label : "Aperto"].filter(Boolean).join(" · ")}</span></span>
            <span className="shrink-0 text-xs font-semibold" style={{ color: g[2] }}>{itDate(x.scadenza)}</span></button>); })}</div>}
      {items.length > 6 && <button type="button" onClick={() => setAll(!all)} className="text-xs font-semibold text-tiffany-active hover:underline" data-testid="dl-all">{all ? "Mostra meno" : `Visualizza tutti (${items.length})`}</button>}
    </div>
  );
}
