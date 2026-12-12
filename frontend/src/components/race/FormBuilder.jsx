import { useState } from "react";
import { GripVertical, ArrowUp, ArrowDown, Plus, Trash2, Lock, Eye } from "lucide-react";
import { rid } from "@/lib/race";
import { Card, Btn, Field, inputCls } from "@/components/race/ui";

const TYPES = [["testo", "Testo"], ["numero", "Numero"], ["data", "Data"], ["tendina", "Menu a tendina"], ["scelta_singola", "Scelta singola"], ["scelta_multipla", "Scelta multipla"], ["checkbox", "Casella da spuntare"]];
const HAS_OPTS = ["tendina", "scelta_singola", "scelta_multipla"];
export const fieldVisible = (c, values) => !c.cond || String(values?.[c.cond.key] ?? "") === c.cond.value;

// Campo del modulo pubblico (usato anche nell'anteprima)
export function RaceField({ c, value, onChange, required, error, idp = "f", accent }) {
  const id = `${idp}-${c.key}`;
  const cls = `${inputCls} ${error ? "border-red-400" : ""}`;
  const lab = <span className="mb-1.5 block text-sm font-semibold text-slate-700">{c.label}{required ? <span className="text-red-500"> *</span> : <span className="font-normal text-slate-400"> (facoltativo)</span>}</span>;
  let ctl;
  if (c.type === "checkbox") {
    return (
      <div><label htmlFor={id} className="flex cursor-pointer items-start gap-3 rounded-lg border border-slate-200 p-3"><input id={id} type="checkbox" checked={!!value} onChange={(e) => onChange(e.target.checked)} className="mt-0.5 h-5 w-5" style={{ accentColor: accent }} data-testid={`${idp}-${c.key}`} />
        <span className="text-sm text-slate-800">{c.label}{required && <span className="text-red-500"> *</span>}</span></label>{error && <p className="mt-1 text-xs font-medium text-red-600" role="alert">{error}</p>}</div>
    );
  }
  if (c.type === "tendina") ctl = <select id={id} className={cls} value={value || ""} onChange={(e) => onChange(e.target.value)} data-testid={`${idp}-${c.key}`}><option value="">Scegli…</option>{(c.options || []).map((o) => <option key={o}>{o}</option>)}</select>;
  else if (c.type === "scelta_singola" || c.type === "scelta_multipla") {
    const multi = c.type === "scelta_multipla";
    const arr = multi ? (Array.isArray(value) ? value : []) : [];
    ctl = <div className="flex flex-wrap gap-2" role={multi ? "group" : "radiogroup"} data-testid={`${idp}-${c.key}`}>{(c.options || []).map((o) => {
      const on = multi ? arr.includes(o) : value === o;
      return <button key={o} type="button" role={multi ? "checkbox" : "radio"} aria-checked={on} onClick={() => onChange(multi ? (on ? arr.filter((x) => x !== o) : [...arr, o]) : o)}
        className={`min-h-[44px] rounded-lg border px-4 text-sm font-semibold transition-colors ${on ? "text-white" : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"}`} style={on ? { background: accent || "#0f172a", borderColor: accent || "#0f172a" } : undefined}>{o}</button>;
    })}</div>;
  } else {
    const type = c.type === "data" ? "date" : c.type === "numero" ? "number" : c.key === "email" ? "email" : c.key === "cellulare" ? "tel" : "text";
    const ac = { nome: "given-name", cognome: "family-name", email: "email", cellulare: "tel", data_nascita: "bday" }[c.key];
    ctl = <input id={id} type={type} autoComplete={ac} className={cls} value={value || ""} onChange={(e) => onChange(e.target.value)} data-testid={`${idp}-${c.key}`} />;
  }
  return <div><label htmlFor={id}>{lab}</label>{ctl}{error && <p className="mt-1 text-xs font-medium text-red-600" role="alert">{error}</p>}</div>;
}

export function FormBuilder({ race, patch }) {
  const adv = race.mode === "avanzata";
  const campi = race.modulo || [];
  const [drag, setDrag] = useState(null);
  const [edit, setEdit] = useState(null);
  const [preview, setPreview] = useState({});
  const save = (list) => patch("modulo", list);
  const set = (i, k, v) => save(campi.map((c, j) => (j === i ? { ...c, [k]: v } : c)));
  const move = (from, to) => { if (to < 0 || to >= campi.length || from === to) return; const l = [...campi]; const [x] = l.splice(from, 1); l.splice(to, 0, x); save(l); };
  const add = () => { const c = { key: `c_${rid()}`, label: "Nuova domanda", type: "testo", std: false, enabled: true, required: false, options: [] }; save([...campi, c]); setEdit(c.key); };
  const shown = campi.filter((c) => c.enabled);
  return (
    <div className="grid gap-5 lg:grid-cols-5">
      <Card title="Domande del modulo" subtitle="Attiva solo ciò che ti serve davvero: meno domande, più iscrizioni. Trascina per cambiare l'ordine." className="lg:col-span-3" testid="race-form"
        action={<Btn variant="ghost" onClick={add} data-testid="race-form-add"><Plus className="h-4 w-4" />Aggiungi domanda</Btn>}>
        <ul className="space-y-2">
          {campi.map((c, i) => {
            const locked = c.key === "nome" || c.key === "cognome";
            return (
              <li key={c.key} draggable onDragStart={() => setDrag(i)} onDragOver={(e) => e.preventDefault()} onDrop={() => { move(drag, i); setDrag(null); }}
                className={`rounded-xl border bg-white ${drag === i ? "opacity-50" : ""} ${c.enabled ? "border-slate-200" : "border-dashed border-slate-200 bg-slate-50"}`} data-testid={`race-form-field-${c.key}`}>
                <div className="flex items-center gap-2 p-2.5">
                  <GripVertical className="hidden h-4 w-4 shrink-0 cursor-grab text-slate-300 sm:block" aria-hidden="true" />
                  <div className="flex shrink-0 flex-col">
                    <button type="button" onClick={() => move(i, i - 1)} disabled={i === 0} aria-label={`Sposta su ${c.label}`} className="rounded p-0.5 text-slate-400 hover:bg-slate-100 disabled:opacity-30"><ArrowUp className="h-3.5 w-3.5" /></button>
                    <button type="button" onClick={() => move(i, i + 1)} disabled={i === campi.length - 1} aria-label={`Sposta giù ${c.label}`} className="rounded p-0.5 text-slate-400 hover:bg-slate-100 disabled:opacity-30"><ArrowDown className="h-3.5 w-3.5" /></button>
                  </div>
                  <button type="button" className="min-w-0 flex-1 text-left" onClick={() => !c.std && setEdit(edit === c.key ? null : c.key)}>
                    <span className={`block truncate text-sm font-semibold ${c.enabled ? "text-slate-900" : "text-slate-400"}`}>{c.label}</span>
                    <span className="block text-xs text-slate-500">{c.std ? "Campo standard" : `${TYPES.find((t) => t[0] === c.type)?.[1]} · tocca per modificare`}{c.cond ? " · condizionale" : ""}</span>
                  </button>
                  {locked ? <span className="inline-flex items-center gap-1 text-xs text-slate-400"><Lock className="h-3.5 w-3.5" />Sempre richiesto</span> : <>
                    <label className="flex cursor-pointer items-center gap-1.5 text-xs font-semibold text-slate-600"><input type="checkbox" checked={!!c.required} disabled={!c.enabled} onChange={(e) => set(i, "required", e.target.checked)} className="h-4 w-4 accent-[#ff5a3c]" data-testid={`race-form-req-${c.key}`} />Obbligatorio</label>
                    <label className="flex cursor-pointer items-center gap-1.5 text-xs font-semibold text-slate-600"><input type="checkbox" checked={!!c.enabled} onChange={(e) => set(i, "enabled", e.target.checked)} className="h-4 w-4 accent-[#ff5a3c]" data-testid={`race-form-on-${c.key}`} />Mostra</label>
                    {!c.std && <button type="button" onClick={() => save(campi.filter((_, j) => j !== i))} aria-label={`Elimina ${c.label}`} className="rounded p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600" data-testid={`race-form-del-${c.key}`}><Trash2 className="h-4 w-4" /></button>}
                  </>}
                </div>
                {edit === c.key && !c.std && (
                  <div className="grid gap-3 border-t border-slate-100 p-3 sm:grid-cols-2" data-testid={`race-form-edit-${c.key}`}>
                    <Field label="Domanda"><input className={inputCls} value={c.label} onChange={(e) => set(i, "label", e.target.value)} data-testid="race-form-edit-label" /></Field>
                    <Field label="Tipo di risposta"><select className={inputCls} value={c.type} onChange={(e) => set(i, "type", e.target.value)} data-testid="race-form-edit-type">{TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></Field>
                    {HAS_OPTS.includes(c.type) && <Field label="Opzioni" hint="Una per riga (almeno due)" className="sm:col-span-2"><textarea rows={3} className={`${inputCls} h-auto py-2`} value={(c.options || []).join("\n")} onChange={(e) => set(i, "options", e.target.value.split("\n"))} data-testid="race-form-edit-options" /></Field>}
                    {adv && (() => { const prev = campi.slice(0, i).filter((p) => ["tendina", "scelta_singola"].includes(p.type) && (p.options || []).length); return prev.length ? (
                      <div className="sm:col-span-2 grid gap-3 sm:grid-cols-2">
                        <Field label="Mostra solo se la risposta a…"><select className={inputCls} value={c.cond?.key || ""} onChange={(e) => set(i, "cond", e.target.value ? { key: e.target.value, value: prev.find((p) => p.key === e.target.value).options[0] } : null)} data-testid="race-form-edit-cond"><option value="">Mostra sempre</option>{prev.map((p) => <option key={p.key} value={p.key}>{p.label}</option>)}</select></Field>
                        {c.cond && <Field label="…è"><select className={inputCls} value={c.cond.value} onChange={(e) => set(i, "cond", { ...c.cond, value: e.target.value })}>{(prev.find((p) => p.key === c.cond.key)?.options || []).map((o) => <option key={o}>{o}</option>)}</select></Field>}
                      </div>) : null; })()}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      </Card>
      <Card title={<span className="inline-flex items-center gap-2"><Eye className="h-4 w-4 text-slate-400" />Anteprima</span>} subtitle="Così lo vedrà chi si iscrive." className="lg:col-span-2 lg:sticky lg:top-4 lg:self-start" testid="race-form-preview">
        <div className="space-y-3">{shown.filter((c) => fieldVisible(c, preview)).map((c) => <RaceField key={c.key} c={c} idp="prev" value={preview[c.key]} required={c.required} onChange={(v) => setPreview((p) => ({ ...p, [c.key]: v }))} accent={race.colore} />)}</div>
      </Card>
    </div>
  );
}
