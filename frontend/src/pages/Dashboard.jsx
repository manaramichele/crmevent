import { useEffect, useState, useCallback, useRef } from "react";
import { useSearchParams, useNavigate } from "react-router-dom";
import api from "@/lib/api";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import { Settings2, RefreshCw, GripVertical, EyeOff, Plus, ArrowUp, ArrowDown, Minus, ChevronDown } from "lucide-react";
import SubscriptionExpiryBanner from "@/components/SubscriptionExpiryBanner";
import { NewsBanner } from "@/components/NewsWidgets";
import { ContractNotice } from "@/components/contracts/ContractTab";
import OrgMessagesBanner from "@/components/OrgMessagesBanner";
import CronoWidget from "@/components/dashboard/CronoWidget";
import { Summary, Readiness, Donut, StaffW, Deadlines } from "@/components/dashboard/widgets";

// Registro dei widget: per aggiungerne uno basta una riga qui e il calcolo in backend/dashboard.py.
const TITLES = { summary: "Riepilogo generale", readiness: "Stato preparazione eventi", donut: "Stato delle attività", crono: "Cronoprogramma", staff: "Staff e volontari", deadlines: "Scadenze e follow-up" };
const time = (d) => new Date(d).toLocaleTimeString("it-IT", { hour: "2-digit", minute: "2-digit" });

export default function Dashboard() {
  const [sp, setSp] = useSearchParams();
  const nav = useNavigate();
  const urlEv = sp.get("evento");
  const [sel, setSel] = useState(urlEv ? [urlEv] : undefined); // undefined = preferenza salvata; [] = tutti gli eventi attivi
  const [closed, setClosed] = useState(false);
  const [d, setD] = useState(null);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [edit, setEdit] = useState(null);
  const [quick, setQuick] = useState(null);
  const [menu, setMenu] = useState(false);
  const [mine, setMine] = useState(false);
  const [tick, setTick] = useState(0);
  const [states, setStates] = useState([]);
  const cronoRef = useRef(null);
  const first = useRef(true);
  const dragId = useRef(null);
  const load = useCallback(async (s = sel, c = closed) => {
    setBusy(true);
    try {
      const { data } = await api.get("/home-dashboard", { params: { events: (s || []).join(","), include_closed: c } });
      if (first.current) {
        first.current = false; setMine(data.prefs.deadlines_mine);
        if (s === undefined) { const p = data.prefs.events; setClosed(data.prefs.include_closed); setSel(p || []); if (p?.length || data.prefs.include_closed) { setBusy(false); return load(p || [], data.prefs.include_closed); } }
      }
      setD(data); setFailed(false);
      if (data.allowed.includes("crono") && !states.length) api.get("/gantt/config").then((r) => setStates(r.data.states)).catch(() => {});
    } catch (e) { setFailed(true); }
    setBusy(false);
  }, [sel, closed]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { load(); }, [sel, closed]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const h = () => document.visibilityState === "visible" && load(); document.addEventListener("visibilitychange", h); return () => document.removeEventListener("visibilitychange", h); }, [load]);
  useEffect(() => { if (d && (urlEv || sp.get("attivita"))) setTimeout(() => cronoRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 300); }, [!!d]); // eslint-disable-line react-hooks/exhaustive-deps
  const savePrefs = (patch) => api.put("/home-dashboard/prefs", patch).then(({ data }) => setD((x) => x && { ...x, prefs: data })).catch(() => {});
  const pick = (ids, c = closed) => { setSel(ids); setClosed(c); setQuick(null); if (urlEv) setSp({}, { replace: true }); savePrefs({ events: ids.length ? ids : null, include_closed: c }); };
  if (failed && !d) return <div className="rounded-xl border border-red-200 bg-red-50 p-6 text-sm text-red-700" data-testid="dashboard-error">Non è stato possibile caricare la Dashboard. <button className="underline" onClick={() => load()}>Riprova</button></div>;
  if (!d) return <div className="space-y-4" data-testid="dashboard-skeleton">{[24, 56, 72].map((h) => <div key={h} className="animate-pulse rounded-2xl bg-slate-100" style={{ height: h * 4 }} />)}</div>;
  const layout = (edit || d.prefs.layout).filter((w) => d.allowed.includes(w.id));
  const forceCrono = !!urlEv && d.allowed.includes("crono");
  const visible = layout.filter((w) => !w.hidden || (forceCrono && w.id === "crono" && !edit));
  const upd = (id, patch) => setEdit(layout.map((w) => (w.id === id ? { ...w, ...patch } : w)));
  const move = (id, to) => { const a = [...layout]; const i = a.findIndex((w) => w.id === id); if (to < 0 || to >= a.length) return; const [x] = a.splice(i, 1); a.splice(to, 0, x); setEdit(a); };
  const toCrono = (q) => { setQuick(q); cronoRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }); };
  const go = {
    crono: toCrono, event: (id, q) => { pick([id]); setTimeout(() => toCrono(q), 400); },
    staff: (mode, ev) => nav(`/staff-volontari${ev || d.selected.length === 1 ? `?evento=${ev || d.selected[0]}` : ""}`),
    deadlines: () => document.querySelector('[data-testid="widget-deadlines"]')?.scrollIntoView({ behavior: "smooth" }),
    task: (x) => { setSp({ ...(urlEv ? { evento: urlEv } : {}), attivita: x.id }, { replace: true }); setTick((t) => t + 1); },
  };
  const w = d.widgets;
  const body = (id) => {
    if (w[id]?.error) return <div className="rounded-lg bg-red-50 p-3 text-sm text-red-700" data-testid={`widget-error-${id}`}>Dati non disponibili al momento. <button className="underline" onClick={() => load()}>Riprova</button></div>;
    if (id === "summary") return <Summary d={w.summary} go={go} />;
    if (id === "readiness") return <Readiness d={w.readiness} go={go} />;
    if (id === "donut") return <Donut d={w.donut} go={go} />;
    if (id === "staff") return <StaffW d={w.staff} go={go} />;
    if (id === "deadlines") return <Deadlines d={w.deadlines} states={states} mine={mine} setMine={(v) => { setMine(v); savePrefs({ deadlines_mine: v }); }} go={go} />;
    return <div ref={cronoRef} className="scroll-mt-4"><CronoWidget key={`${sp.get("attivita") || ""}${tick}`} eventIds={d.selected} events={d.events} prefs={d.prefs} savePrefs={savePrefs} quick={quick} setQuick={setQuick} openTask={sp.get("attivita")} onChanged={() => load()} /></div>;
  };
  const label = !sel?.length ? (closed ? "Tutti gli eventi" : "Tutti gli eventi attivi") : sel.length === 1 ? d.events.find((e) => e.id === sel[0])?.nome || "1 evento" : `${sel.length} eventi`;
  return (
    <div className="space-y-4 animate-fade-up" data-testid="dashboard-page">
      <SubscriptionExpiryBanner /><ContractNotice /><NewsBanner /><OrgMessagesBanner />
      <div className="flex flex-wrap items-end gap-2">
        <div className="mr-auto"><h1 className="text-2xl md:text-3xl font-bold tracking-tight text-slate-900 font-display">Dashboard</h1><p className="text-sm text-slate-500 mt-1">Tutte le attività dei tuoi eventi</p></div>
        <div className="relative">
          <Button variant="outline" onClick={() => setMenu(!menu)} className="max-w-[16rem]" data-testid="dash-event-filter"><span className="truncate">{label}</span><ChevronDown className="w-4 h-4 ml-1 shrink-0" /></Button>
          {menu && <div className="absolute right-0 z-40 mt-1 max-h-80 w-72 overflow-y-auto rounded-lg border border-slate-200 bg-white p-1 text-sm shadow-lg" data-testid="dash-event-menu">
            <button type="button" onClick={() => { pick([]); setMenu(false); }} className={`block w-full rounded px-3 py-2 text-left font-semibold hover:bg-slate-50 ${!sel?.length ? "text-tiffany-active" : ""}`} data-testid="dash-event-all">Tutti gli eventi attivi</button>
            {d.events.filter((e) => closed || !e.closed || sel?.includes(e.id)).map((e) => <label key={e.id} className="flex cursor-pointer items-center gap-2 rounded px-3 py-1.5 hover:bg-slate-50"><input type="checkbox" className="accent-tiffany" checked={!!sel?.includes(e.id)} onChange={() => pick(sel?.includes(e.id) ? sel.filter((x) => x !== e.id) : [...(sel || []), e.id])} data-testid={`dash-event-${e.id}`} /><span className="truncate">{e.nome}{e.closed && <span className="ml-1 text-xs text-slate-400">concluso</span>}</span></label>)}
            <label className="mt-1 flex cursor-pointer items-center gap-2 border-t border-slate-100 px-3 py-2 text-xs text-slate-600"><input type="checkbox" className="accent-tiffany" checked={closed} onChange={(e) => pick(sel || [], e.target.checked)} data-testid="dash-include-closed" />Mostra anche gli eventi conclusi o archiviati</label>
          </div>}
        </div>
        <Button variant="outline" onClick={() => load()} title="Aggiorna i dati" data-testid="dash-refresh"><RefreshCw className={`w-4 h-4 ${busy ? "animate-spin" : ""}`} /></Button>
        {!edit && <Button variant="outline" onClick={() => setEdit(d.prefs.layout)} data-testid="dash-customize"><Settings2 className="w-4 h-4 mr-1" />Personalizza dashboard</Button>}
        <span className="w-full text-right text-xs text-slate-400" data-testid="dash-updated">Ultimo aggiornamento alle {time(d.updated_at)}</span>
      </div>
      {edit && <div className="flex flex-wrap items-center gap-2 rounded-xl border border-tiffany bg-tiffany/5 p-3" data-testid="dash-edit-bar">
        <span className="text-sm font-semibold text-slate-800">Personalizzazione</span>
        {layout.filter((x) => x.hidden).map((x) => <button key={x.id} type="button" onClick={() => upd(x.id, { hidden: false })} className="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold" data-testid={`dash-add-${x.id}`}><Plus className="w-3 h-3" />{TITLES[x.id]}</button>)}
        <div className="ml-auto flex flex-wrap gap-2">
          <Button size="sm" variant="ghost" onClick={async () => { await savePrefs({ reset: true }); setEdit(null); toast.success("Configurazione predefinita ripristinata"); }} data-testid="dash-reset">Ripristina configurazione predefinita</Button>
          <Button size="sm" variant="outline" onClick={() => setEdit(null)} data-testid="dash-cancel">Annulla</Button>
          <Button size="sm" className="bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" onClick={async () => { await savePrefs({ layout: edit }); setEdit(null); toast.success("Configurazione salvata"); }} data-testid="dash-save">Salva configurazione</Button></div></div>}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4" data-testid="dash-grid">
        {visible.map((x) => { const i = layout.findIndex((y) => y.id === x.id); return (
          <section key={x.id} style={{ "--w": x.w }} className={`dash-w min-w-0 rounded-2xl border bg-white p-4 shadow-sm ${edit ? "border-dashed border-tiffany" : "border-slate-200"}`} data-testid={`widget-${x.id}`}
            onDragOver={(e) => edit && e.preventDefault()} onDrop={() => { if (edit && dragId.current) move(dragId.current, i); dragId.current = null; }}>
            <div className="mb-3 flex items-center gap-2">
              {edit && <span draggable onDragStart={() => { dragId.current = x.id; }} className="cursor-grab text-slate-400" title="Trascina per spostare" data-testid={`dash-drag-${x.id}`}><GripVertical className="w-4 h-4" /></span>}
              <h2 className="font-semibold text-slate-900">{TITLES[x.id]}</h2>
              {edit && <div className="ml-auto flex items-center gap-0.5 text-slate-600">
                <button type="button" onClick={() => move(x.id, i - 1)} className="p-1.5" title="Sposta sopra" data-testid={`dash-up-${x.id}`}><ArrowUp className="w-4 h-4" /></button><button type="button" onClick={() => move(x.id, i + 1)} className="p-1.5" title="Sposta sotto" data-testid={`dash-down-${x.id}`}><ArrowDown className="w-4 h-4" /></button>
                <span className="hidden lg:flex items-center"><button type="button" onClick={() => upd(x.id, { w: Math.max(4, x.w - 1) })} className="p-1.5" title="Riduci larghezza" data-testid={`dash-narrow-${x.id}`}><Minus className="w-4 h-4" /></button><span className="w-9 text-center text-xs">{x.w}/12</span><button type="button" onClick={() => upd(x.id, { w: Math.min(12, x.w + 1) })} className="p-1.5" title="Aumenta larghezza" data-testid={`dash-wide-${x.id}`}><Plus className="w-4 h-4" /></button></span>
                <button type="button" onClick={() => upd(x.id, { hidden: true })} className="p-1.5" title="Nascondi widget" data-testid={`dash-hide-${x.id}`}><EyeOff className="w-4 h-4" /></button></div>}
            </div>
            <div className={edit ? "pointer-events-none opacity-60" : ""}>{body(x.id)}</div>
          </section>); })}
      </div>
    </div>
  );
}
