import { useEffect, useMemo, useRef, useState } from "react";
import api, { formatApiError } from "@/lib/api";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Command, CommandEmpty, CommandInput, CommandItem, CommandList } from "@/components/ui/command";
import { ChevronsUpDown, Plus, Trash2 } from "lucide-react";
import TeamSelect from "@/components/TeamSelect";
import { useTeams } from "@/lib/teamsStore";
import AddressAutocomplete from "@/components/AddressAutocomplete";
import { calcAge } from "@/components/crm";
import SettingSelect from "@/components/SettingSelect";
import { ADD_OPTION } from "@/lib/optionLists";
import InlineAddOption from "@/components/InlineAddOption";
import { AsdPersonSection } from "@/components/asd/AsdPeople";
import PersonAvailability from "@/components/PersonAvailability";
import { sortIt } from "@/lib/sortOptions";

export const PROVENIENZA = { manuale: "Inserimento manuale", link_disponibilita: "Link disponibilità", associazione: "Gestione Società", non_determinata: "Non determinata" };
const CATS = [["staff", "Staff"], ["volontario", "Volontario"]];
const STATI = [["da_contattare", "Da contattare"], ["disponibilita_richiesta", "Disponibilità richiesta"], ["disponibile", "Disponibile"], ["da_riconfermare", "Da riconfermare"], ["confermato", "Confermato"], ["non_disponibile", "Non disponibile"], ["rinunciato", "Rinunciato"]];
const ADDR = ["indirizzo", "cap", "citta", "provincia", "regione", "nazione"];
const dm = (d) => (d ? `${d.slice(8, 10)}/${d.slice(5, 7)}` : "");
const WD = ["Dom", "Lun", "Mar", "Mer", "Gio", "Ven", "Sab"];
const dwm = (d) => (d ? `${WD[new Date(`${d.slice(0, 10)}T12:00:00`).getDay()]} ${dm(d)}` : "");
const daysText = (days) => (days || []).map((d) => (d.fasce?.length
  ? `${dwm(d.date)}: ${d.fasce.map((f) => (f.id === "mattina" ? "Mattina" : "Pomeriggio")).join(" e ")}${d.fasce.some((f) => f.start) ? ` (${d.fasce.map((f) => `${f.start || "?"}–${f.end || "?"}`).join(", ")})` : ""}`
  : `${dm(d.date)}${d.dalle || d.alle ? ` ${d.dalle || "?"}–${d.alle || "?"}` : ""}`)).join(", ");
const sel = "h-10 w-full rounded-md border border-slate-200 bg-white px-2 text-sm";
const blankRow = (categoria) => ({ key: Math.random().toString(36).slice(2), evento_id: "", categoria, team_id: "", ruolo: "", preferenza: "" });

function EventPicker({ value, events, onChange, testid }) {
  const [open, setOpen] = useState(false);
  const cur = events.find((e) => e.id === value);
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button type="button" className={`${sel} flex items-center justify-between text-left`} data-testid={testid}>
          <span className={`truncate ${cur ? "text-slate-900" : "text-slate-400"}`}>{cur?.nome || "Seleziona evento…"}</span><ChevronsUpDown className="h-4 w-4 shrink-0 text-slate-400" />
        </button>
      </PopoverTrigger>
      <PopoverContent className="w-[--radix-popover-trigger-width] min-w-[240px] p-0 z-[200]" align="start">
        <Command>
          <CommandInput placeholder="Cerca evento…" data-testid={`${testid}-search`} />
          <CommandList><CommandEmpty>Nessun evento</CommandEmpty>
            {sortIt(events, (e) => e.nome).map((e) => <CommandItem key={e.id} value={`${e.nome} ${e.id}`} onSelect={() => { onChange(e.id); setOpen(false); }} data-testid={`${testid}-opt-${e.id}`}>{e.nome}</CommandItem>)}
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  );
}

function Section({ title, children, testid }) {
  return <section className="space-y-3" data-testid={testid}><h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 border-b border-slate-100 pb-1.5">{title}</h3>{children}</section>;
}

const blankOrario = { data: "", dalle: "", alle: "" };
const mins = (s) => { const m = /^(\d{1,2}):(\d{2})$/.exec(s || ""); return m ? Number(m[1]) * 60 + Number(m[2]) : null; };
export const orariOverlap = (a = [], b = []) => a.some((x) => b.some((y) => x.data && x.data === y.data && mins(x.dalle) != null && mins(y.dalle) != null && mins(x.dalle) < mins(y.alle) && mins(y.dalle) < mins(x.alle)));

function OrariEditor({ value = [], onChange, testid }) {
  const set = (i, k, v) => onChange(value.map((o, j) => (j === i ? { ...o, [k]: v } : o)));
  return (
    <div className="space-y-1.5" data-testid={testid}>
      <div className="text-xs text-slate-500">Turni (facoltativi)</div>
      {value.map((o, i) => (
        <div key={i} className="flex flex-wrap items-center gap-1.5" data-testid={`${testid}-row`}>
          <Input type="date" value={o.data || ""} onChange={(e) => set(i, "data", e.target.value)} className="h-9 w-[150px] text-sm" data-testid={`${testid}-data`} />
          <Input type="time" value={o.dalle || ""} onChange={(e) => set(i, "dalle", e.target.value)} className="h-9 w-[110px] text-sm" data-testid={`${testid}-dalle`} />
          <span className="text-slate-400">–</span>
          <Input type="time" value={o.alle || ""} onChange={(e) => set(i, "alle", e.target.value)} className="h-9 w-[110px] text-sm" data-testid={`${testid}-alle`} />
          <Button type="button" variant="ghost" size="icon" className="h-8 w-8 text-slate-400 hover:text-red-500" onClick={() => onChange(value.filter((_, j) => j !== i))} data-testid={`${testid}-remove`}><Trash2 className="h-4 w-4" /></Button>
        </div>
      ))}
      <button type="button" className="text-xs font-semibold text-tiffany-active hover:underline" onClick={() => onChange([...value, { ...blankOrario }])} data-testid={`${testid}-add`}>+ Aggiungi turno</button>
    </div>
  );
}

function AssignRow({ r, i, events, ruoli, availPref, onChange, onRemove }) {
  const [leaders, setLeaders] = useState({});
  useEffect(() => { if (r.evento_id) api.get("/team-leaders", { params: { evento_id: r.evento_id } }).then(({ data }) => setLeaders(data)).catch(() => setLeaders({})); }, [r.evento_id]);
  const Leader = ({ tid }) => (tid ? <div className="text-xs text-slate-500 sm:col-span-2" data-testid="mask-team-leader">Team Leader: <span className="font-medium text-slate-800">{leaders[tid] || "da assegnare"}</span></div> : null);
  const x = r.extra;
  const setX = (k, v) => onChange({ ...r, extra: { ...x, [k]: v } });
  const mansOpts = (cur) => sortIt([...new Set([...ruoli, ...(cur ? [cur] : [])])]);
  const set = (k, v) => onChange({ ...r, [k]: v, ...(k === "evento_id" ? { team_id: "" } : {}), ...(k === "ruolo" ? { mansione_auto: false } : {}) });
  const { teams } = useTeams();
  const setTeam = (v) => {
    const tn = (id) => (teams || []).find((t) => t.id === id)?.nome;
    const auto = r.mansione_auto || !r.ruolo || r.ruolo === tn(r.team_id);
    onChange({ ...r, team_id: v, ...(auto && v && tn(v) ? { ruolo: tn(v), mansione_auto: true } : {}) });
  };
  const [addM, setAddM] = useState(false);
  const prefOpts = sortIt([...new Set([...ruoli, ...(r.preferenza ? [r.preferenza] : [])])]);
  return (
    <div className="rounded-lg border border-slate-200 p-3 space-y-2" data-testid={`mask-assign-${i}`}>
      <div className="flex items-center gap-2">
        <div className="flex-1 min-w-0"><EventPicker value={r.evento_id} events={events} onChange={(v) => set("evento_id", v)} testid={`mask-assign-event-${i}`} /></div>
        <Button type="button" variant="ghost" size="icon" className="h-9 w-9 text-slate-400 hover:text-red-500" onClick={onRemove} title="Rimuovi associazione" data-testid={`mask-assign-remove-${i}`}><Trash2 className="h-4 w-4" /></Button>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
        <label className="text-xs text-slate-500">Ruolo<select className={`${sel} ${r.categoria === "da_classificare" ? "border-amber-300 bg-amber-50" : ""}`} value={r.categoria} onChange={(e) => set("categoria", e.target.value)} data-testid={`mask-assign-cat-${i}`}>{r.categoria === "da_classificare" && <option value="da_classificare">Da classificare</option>}{CATS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
        <label className="text-xs text-slate-500">Stato<select className={`${sel} ${(r.stato || "da_contattare") === "confermato" ? "border-emerald-300 bg-emerald-50" : ""}`} value={r.stato || "da_contattare"} onChange={(e) => set("stato", e.target.value)} data-testid={`mask-assign-stato-${i}`}>{STATI.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
          <span className="text-[11px] text-slate-400">In Copertura oraria contano Staff e Volontari esclusi i rinunciatari (filtro «Solo stato Confermato» disponibile)</span></label>
        <label className="text-xs text-slate-500">Preferenza
          <select className={sel} value={r.preferenza || ""} onChange={(e) => set("preferenza", e.target.value)} data-testid={`mask-assign-pref-${i}`}><option value="">{availPref ? `Dal link: ${availPref}` : "— Nessuna —"}</option>{prefOpts.map((x) => <option key={x} value={x}>{x}</option>)}</select></label>
        <div className="text-xs text-slate-500">Team<TeamSelect value={r.team_id || ""} eventoId={r.evento_id} onChange={setTeam} testid={`mask-assign-team-${i}`} /></div>
        <label className="text-xs text-slate-500">Mansione<select className={sel} value={r.ruolo || ""} onChange={(e) => { if (e.target.value === ADD_OPTION) setAddM(true); else set("ruolo", e.target.value); }} data-testid={`mask-assign-mansione-${i}`}><option value="">— Nessuna —</option>{sortIt([...new Set([...ruoli, ...(r.ruolo ? [r.ruolo] : [])])]).map((x) => <option key={x} value={x}>{x}</option>)}<option value={ADD_OPTION}>+ Aggiungi</option></select>{addM && <InlineAddOption listKey="ruoli_staff" small testid={`mask-assign-mansione-add-${i}`} onDone={(v) => { setAddM(false); if (v) set("ruolo", v); }} />}</label>
        <Leader tid={r.team_id} />
      </div>
      {x && <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Assegnazione principale</div>}
      <OrariEditor value={r.orari} onChange={(v) => onChange({ ...r, orari: v })} testid={`mask-orari-${i}`} />
      {x ? (
        <div className="rounded-lg border border-dashed border-tiffany/60 bg-tiffany-light/20 p-3 space-y-2" data-testid={`mask-extra-${i}`}>
          <div className="flex items-center justify-between"><span className="text-[11px] font-semibold uppercase tracking-wide text-tiffany-fg">Assegnazione secondaria</span>
            <button type="button" className="text-xs text-red-500 hover:underline" onClick={() => onChange({ ...r, extra: null })} data-testid={`mask-extra-remove-${i}`}>Rimuovi secondo incarico</button></div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            <div className="text-xs text-slate-500">Team<TeamSelect value={x.team_id || ""} eventoId={r.evento_id} onChange={(v) => setX("team_id", v)} testid={`mask-extra-team-${i}`} /></div>
            <label className="text-xs text-slate-500">Mansione<select className={sel} value={x.ruolo || ""} onChange={(e) => setX("ruolo", e.target.value)} data-testid={`mask-extra-mansione-${i}`}><option value="">— Nessuna —</option>{mansOpts(x.ruolo).map((m) => <option key={m} value={m}>{m}</option>)}</select></label>
            <Leader tid={x.team_id} />
          </div>
          <OrariEditor value={x.orari} onChange={(v) => setX("orari", v)} testid={`mask-extra-orari-${i}`} />
          {orariOverlap(r.orari, x.orari) && <p className="text-xs font-medium text-amber-700" data-testid={`mask-overlap-${i}`}>Attenzione: i turni dei due incarichi si sovrappongono.</p>}
        </div>
      ) : r.evento_id && r.categoria !== "da_classificare" && (
        <button type="button" className="text-sm font-semibold text-tiffany-active hover:underline" onClick={() => onChange({ ...r, extra: { team_id: "", ruolo: "", orari: [] } })} data-testid={`mask-extra-add-${i}`}>+ Aggiungi secondo incarico</button>
      )}
    </div>
  );
}

const pick = (o, keys) => Object.fromEntries(keys.map((k) => [k, o?.[k] ?? ""]));

export default function PersonMask({ person, defaultCategoria = "staff", fields, events, ruoli = [], onClose, onSaved }) {
  const names = fields.filter((f) => !f.virtual).map((f) => f.name);
  const [cfHint, setCfHint] = useState(null);
  const initial = useMemo(() => ({
    data: pick(person, names),
    rows: (person?.assegnazioni || []).filter((a) => !a.secondario && ["staff", "volontario", "collaboratore", "da_classificare"].includes(a.categoria))
      .map((a) => ({ key: a.id, id: a.id, evento_id: a.evento_id, categoria: a.categoria === "collaboratore" ? "staff" : a.categoria, team_id: a.team_id || "", ruolo: a.ruolo || "", mansione_auto: !!a.mansione_auto, preferenza: a.preferenza || "", stato: a.stato, orig: a.categoria, orari: a.orari || [], extra: (a.incarichi_extra || [])[0] || null, rest: (a.incarichi_extra || []).slice(1) })),
  }), [person]); // eslint-disable-line react-hooks/exhaustive-deps
  const [data, setData] = useState(initial.data);
  const [rows, setRows] = useState(initial.rows.length || person ? initial.rows : [blankRow(defaultCategoria)]);
  const created = useRef(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const avail = useRef({});
  const [availDirty, setAvailDirty] = useState(false);
  const onAvail = (eid, days, d) => { avail.current[eid] = { days, dirty: d }; setAvailDirty(Object.values(avail.current).some((x) => x.dirty)); };
  const availEvents = [...new Set([...rows.map((r) => r.evento_id), ...(person?.preferenze || []).map((p) => p.evento_id)].filter(Boolean))];
  useEffect(() => { setData(initial.data); setRows(initial.rows.length || person ? initial.rows : [blankRow(defaultCategoria)]); }, [initial]); // eslint-disable-line react-hooks/exhaustive-deps
  const dirty = availDirty || JSON.stringify({ data, rows: rows.filter((r) => r.evento_id || r.id) }) !== JSON.stringify(initial);
  const close = () => { if (!dirty || window.confirm("Ci sono modifiche non salvate. Vuoi chiudere senza salvare?")) onClose(); };
  const availPref = (eid) => [...new Set((person?.preferenze || []).filter((p) => p.evento_id === eid).map((p) => p.preferenza).filter(Boolean))].join(", ");
  const prov = person ? (person.provenienza_tipo || "non_determinata") : "manuale";
  const lookupCf = async (cf, birth) => {
    const v = (cf || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
    if (v.length !== 16) { setCfHint(null); return; }
    try {
      const { data: r } = await api.get("/anagrafica/cf-lookup", { params: { cf: v, data_nascita: birth || undefined } });
      if (!r.valid) return setCfHint({ bad: true, text: "Codice fiscale non valido: verifica i caratteri." });
      if (!r.found) return setCfHint({ bad: true, text: `Codice catastale ${r.codice} non riconosciuto: inserisci il luogo di nascita manualmente.` });
      const extra = r.estero ? " · Stato estero" : r.soppresso ? " · Comune soppresso" : r.nome_attuale ? ` · oggi ${r.nome_attuale}` : "";
      setCfHint({ text: `Codice catastale ${r.codice} → ${r.luogo}${extra}` });
      const cur = data.luogo_nascita;
      if (cur && cur !== r.luogo && !window.confirm(`Il luogo di nascita attuale è "${cur}". Dal codice fiscale risulta "${r.luogo}". Vuoi sostituirlo?`)) return;
      setData((d) => ({ ...d, luogo_nascita: r.luogo }));
    } catch (e) { setCfHint({ bad: true, text: formatApiError(e.response?.data?.detail) }); }
  };
  const fillAddress = (a) => setData((d) => ({ ...d, ...Object.fromEntries(ADDR.filter((k) => a[k]).map((k) => [k, a[k]])) }));
  const fieldInput = (f) => {
    const val = data[f.name] || "";
    const on = (v) => setData({ ...data, [f.name]: v });
    if (f.type === "textarea") return <Textarea value={val} onChange={(e) => on(e.target.value)} className="mt-1 text-sm text-slate-900" data-testid={`mask-field-${f.name}`} />;
    if (f.type === "select") return <select className={`${sel} mt-1`} value={val} onChange={(e) => on(e.target.value)} data-testid={`mask-field-${f.name}`}><option value="">—</option>{(f.options || []).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select>;
    if (f.type === "setting") return <div className="mt-1"><SettingSelect settingKey={f.settingKey} value={val} onChange={on} options={f.options || []} keepOrder placeholder={f.noneLabel || "—"} specials={val ? [{ value: "__none__", label: f.noneLabel || "— Nessuna —" }] : []} testid={`mask-field-${f.name}`} /></div>;
    if (f.type === "age") { const a = calcAge(data.data_nascita); return <div className="mt-1 h-10 flex items-center rounded-md border border-slate-100 bg-slate-50 px-3 text-sm text-slate-800" title="Calcolata automaticamente dalla data di nascita" data-testid="mask-field-eta">{a != null ? `${a} anni` : "—"}</div>; }
    if (f.name === "codice_fiscale") return (<>
      <Input value={val} maxLength={16} onChange={(e) => { const v = e.target.value.toUpperCase(); on(v); if (v.replace(/[^A-Z0-9]/g, "").length === 16) lookupCf(v, data.data_nascita); else setCfHint(null); }} className="mt-1 text-sm text-slate-900 font-mono uppercase" data-testid="mask-field-codice_fiscale" />
      {cfHint && <span className={`block mt-1 text-[11px] ${cfHint.bad ? "text-amber-700" : "text-emerald-700"}`} data-testid="mask-cf-hint">{cfHint.text}</span>}
    </>);
    return <Input type={f.type || "text"} value={val} onChange={(e) => on(e.target.value)} className="mt-1 text-sm text-slate-900" data-testid={`mask-field-${f.name}`} />;
  };

  const save = async () => {
    setErr("");
    if (!(data.nome || "").trim()) return setErr("Il nome è obbligatorio.");
    if (rows.some((r) => !r.evento_id)) return setErr("Seleziona l'evento in ogni associazione oppure rimuovi la riga vuota.");
    if (rows.some((r) => !r.id && r.categoria === "da_classificare")) return setErr("Scegli Staff o Volontario per i nuovi eventi.");
    const keys = rows.map((r) => `${r.evento_id}|${r.categoria}`);
    if (new Set(keys).size !== keys.length) return setErr("La stessa persona è associata due volte allo stesso evento con lo stesso ruolo: rimuovi il duplicato.");
    setBusy(true);
    try {
      const body = Object.fromEntries(Object.entries(data).map(([k, v]) => [k, v === "" ? null : v]));
      const pid = person?.id || created.current || (await api.post("/persons", body)).data.id;
      if (person) await api.put(`/persons/${person.id}`, body);
      else if (created.current) await api.put(`/persons/${pid}`, body);
      created.current = pid;
      const keep = new Set(rows.filter((r) => r.id).map((r) => r.id));
      for (const a of initial.rows) if (!keep.has(a.id)) await api.delete(`/staff/${a.id}`);
      for (const r of rows) {
        const payload = { persona_id: pid, evento_id: r.evento_id, categoria: r.id && r.orig === "collaboratore" && r.categoria === "staff" ? "collaboratore" : r.categoria, team_id: r.team_id || "", ruolo: r.ruolo || "", mansione_auto: !!r.mansione_auto, preferenza: r.preferenza || "",
          orari: (r.orari || []).filter((o) => o.data || o.dalle || o.alle), incarichi_extra: [...(r.extra && (r.extra.team_id || r.extra.ruolo) ? [{ ...r.extra, orari: (r.extra.orari || []).filter((o) => o.data || o.dalle || o.alle) }] : []), ...(r.rest || [])] };
        if (!r.id) { const { data: s } = await api.post("/staff", { ...payload, stato: r.stato || "da_contattare" }); setRows((cur) => cur.map((x) => (x.key === r.key ? { ...x, id: s.id } : x))); r.id = s.id; }
        else {
          const o = initial.rows.find((x) => x.id === r.id);
          if (JSON.stringify(o) !== JSON.stringify(r)) await api.put(`/staff/${r.id}`, { ...payload, stato: r.stato || "da_contattare" });
        }
      }
      for (const [eid, a] of Object.entries(avail.current)) {
        if (a.dirty && availEvents.includes(eid)) { await api.put(`/persons/${pid}/availability/${eid}`, { days: a.days }); a.dirty = false; }
      }
      for (const r of rows) {
        if (!r.id || !((r.orari || []).length || r.extra)) continue;
        const { data: w } = await api.get(`/staff/${r.id}/incarichi-check`).catch(() => ({ data: null }));
        [...(w?.sovrapposizioni || []).map((m) => `Turni sovrapposti – ${m}`), ...(w?.fuori_disponibilita || [])].forEach((m) => toast.warning(m, { duration: 9000 }));
      }
      toast.success(person ? "Anagrafica aggiornata" : "Persona creata");
      onSaved();
    } catch (e) { setErr(formatApiError(e.response?.data?.detail)); } finally { setBusy(false); }
  };

  return (
    <Dialog open onOpenChange={(o) => !o && close()}>
      <DialogContent className="w-[96vw] max-w-3xl max-h-[92dvh] p-0 flex flex-col gap-0" data-testid="person-mask" onOpenAutoFocus={(e) => e.preventDefault()} onInteractOutside={(e) => dirty && e.preventDefault()}>
        <DialogHeader className="px-5 pt-5 pb-3 border-b border-slate-100">
          <DialogTitle className="font-display" data-testid="person-mask-title">{person ? `Modifica — ${person.cognome || ""} ${person.nome || ""}` : defaultCategoria === "volontario" ? "Nuovo Volontario" : "Nuovo Staff"}</DialogTitle>
          <DialogDescription>Anagrafica, ruolo, preferenza, team, mansione ed eventi in un'unica maschera.</DialogDescription>
        </DialogHeader>
        <div className="flex-1 overflow-y-auto px-5 py-4 space-y-6">
          <Section title="A · Dati anagrafici" testid="mask-section-anagrafica">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {fields.map((f) => f.type === "address_search" ? <AddressAutocomplete key={f.name} onSelect={fillAddress} /> : (
                <label key={f.name} className={`text-xs text-slate-500 ${f.full ? "sm:col-span-2" : ""}`}>{f.label}{f.required ? " *" : ""}{fieldInput(f)}</label>))}
            </div>
          </Section>
          <Section title="B · Dati organizzativi" testid="mask-section-org">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
              <div><div className="text-xs text-slate-500">Provenienza registrazione</div><div className="mt-1 font-medium text-slate-800" data-testid="mask-provenienza">{PROVENIENZA[prov]}</div>
                {person?.provenienza?.at && <div className="text-xs text-slate-500">dal {new Date(person.provenienza.at).toLocaleDateString("it-IT")}{person.provenienza.evento_id && events.find((e) => e.id === person.provenienza.evento_id) ? ` · ${events.find((e) => e.id === person.provenienza.evento_id).nome}` : ""}</div>}
                <div className="text-[11px] text-slate-400">Dato di sistema, impostato automaticamente.</div></div>
              <div><div className="text-xs text-slate-500">Disponibilità e preferenze dai link</div>
                <div className="mt-1 space-y-1 text-slate-700" data-testid="mask-avail-prefs">{(person?.preferenze || []).length ? person.preferenze.map((p) => (
                  <div key={p.availability_id} className="text-xs"><b className="font-semibold">{p.evento_nome || "Evento"}</b>: {p.preferenza || "Preferenza non indicata"}{p.days?.length ? <span className="block text-slate-500" data-testid={`mask-avail-days-${p.evento_id}`}>Giorni: {daysText(p.days)}</span> : null}</div>)) : "—"}</div></div>
            </div>
            <p className="text-xs text-slate-500">Ruolo, preferenza, team e mansione si impostano per ciascun evento qui sotto: la stessa persona può avere valori diversi in eventi diversi.</p>
          </Section>
          <Section title="C · Eventi e assegnazioni" testid="mask-section-eventi">
            {rows.length === 0 && <p className="text-sm text-slate-400" data-testid="mask-no-events">Nessun evento associato.</p>}
            {rows.map((r, i) => <AssignRow key={r.key} r={r} i={i} events={events} ruoli={ruoli} availPref={availPref(r.evento_id)} onChange={(n) => setRows(rows.map((x) => (x.key === r.key ? n : x)))} onRemove={() => setRows(rows.filter((x) => x.key !== r.key))} />)}
            <Button type="button" variant="outline" onClick={() => setRows([...rows, blankRow(rows[rows.length - 1]?.categoria || defaultCategoria)])} data-testid="mask-add-event"><Plus className="h-4 w-4 mr-1.5" />Aggiungi evento</Button>
          </Section>
          <Section title="D · Disponibilità" testid="mask-section-disponibilita">
            <PersonAvailability eventIds={availEvents} events={events} prefs={person?.preferenze} onChange={onAvail} />
          </Section>
          {person?.id && <AsdPersonSection personId={person.id} />}
        </div>
        <div className="border-t border-slate-100 px-5 py-3 flex flex-col-reverse sm:flex-row sm:items-center gap-2 bg-white rounded-b-lg">
          {err && <p className="text-sm text-red-600 sm:flex-1" role="alert" data-testid="person-mask-error">{err}</p>}
          <div className="flex gap-2 sm:ml-auto">
            <Button variant="outline" onClick={close} className="flex-1 sm:flex-none" data-testid="person-mask-cancel">Annulla</Button>
            <Button onClick={save} disabled={busy} className="flex-1 sm:flex-none bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" data-testid="person-mask-save">{busy ? "Salvataggio…" : "Salva"}</Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
