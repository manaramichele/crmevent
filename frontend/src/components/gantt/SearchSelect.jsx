import { useState, useRef, useEffect } from "react";
import { ChevronDown, Search } from "lucide-react";

// Menu a tendina con ricerca. options: [{ value, label, sub }]
export function SearchSelect({ value, onChange, options, placeholder = "Seleziona…", none, disabled, testid }) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const box = useRef(null);
  useEffect(() => { const h = (e) => box.current && !box.current.contains(e.target) && setOpen(false); document.addEventListener("mousedown", h); return () => document.removeEventListener("mousedown", h); }, []);
  const cur = options.find((o) => o.value === value);
  const list = options.filter((o) => `${o.label} ${o.sub || ""}`.toLowerCase().includes(q.toLowerCase()));
  const pick = (v) => { onChange(v); setOpen(false); setQ(""); };
  return (
    <div ref={box} className="relative" data-testid={testid}>
      <button type="button" disabled={disabled} onClick={() => setOpen(!open)} className="flex h-10 w-full items-center justify-between rounded-lg border border-slate-200 bg-white px-3 text-left text-sm disabled:bg-slate-50 disabled:text-slate-500" data-testid={`${testid}-button`}>
        <span className="truncate">{cur ? cur.label : (none || placeholder)}{cur?.sub && <span className="ml-1.5 text-xs text-slate-400">{cur.sub}</span>}</span><ChevronDown className="w-4 h-4 shrink-0 text-slate-400" /></button>
      {open && <div className="absolute z-50 mt-1 w-full rounded-lg border border-slate-200 bg-white shadow-lg">
        <div className="flex items-center gap-1.5 border-b border-slate-100 px-2"><Search className="w-4 h-4 text-slate-400" /><input autoFocus className="h-9 w-full text-sm outline-none" placeholder="Cerca…" value={q} onChange={(e) => setQ(e.target.value)} data-testid={`${testid}-search`} /></div>
        <div className="max-h-52 overflow-y-auto py-1">
          {none && <button type="button" onClick={() => pick("")} className="block w-full px-3 py-1.5 text-left text-sm hover:bg-slate-50" data-testid={`${testid}-none`}>{none}</button>}
          {list.map((o) => <button key={o.value} type="button" onClick={() => pick(o.value)} className={`block w-full px-3 py-1.5 text-left text-sm hover:bg-slate-50 ${o.value === value ? "bg-tiffany/10" : ""}`} data-testid={`${testid}-opt-${o.value}`}>{o.label}{o.sub && <span className="ml-1.5 text-xs text-slate-400">{o.sub}</span>}</button>)}
          {list.length === 0 && <div className="px-3 py-2 text-sm text-slate-400">Nessun risultato</div>}
        </div></div>}
    </div>
  );
}
