import { Check, Loader2, AlertTriangle } from "lucide-react";

export const inputCls = "h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-[15px] text-slate-900 placeholder:text-slate-400 focus:border-[var(--acc,#ff5a3c)] focus:outline-none focus:ring-2 focus:ring-[color-mix(in_srgb,var(--acc,#ff5a3c)_25%,transparent)]";

export const selCls = inputCls.replace("w-full ", "");

export function Field({ label, hint, children, className = "" }) {
  return (
    <label className={`block ${className}`}>
      <span className="mb-1.5 block text-sm font-semibold text-slate-700">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
    </label>
  );
}

export function Card({ title, subtitle, action, children, className = "", testid }) {
  return (
    <section className={`rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 ${className}`} data-testid={testid}>
      {(title || action) && (
        <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
          <div>{title && <h2 className="font-display text-lg font-bold text-slate-900">{title}</h2>}{subtitle && <p className="mt-0.5 text-sm text-slate-500">{subtitle}</p>}</div>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

export function Btn({ variant = "primary", className = "", children, ...p }) {
  const v = { primary: "bg-[#ff5a3c] text-white hover:bg-[#e94a2d] shadow-sm", dark: "bg-slate-900 text-white hover:bg-slate-800", ghost: "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50", danger: "border border-red-200 bg-white text-red-600 hover:bg-red-50" }[variant];
  return <button type="button" {...p} className={`inline-flex h-11 items-center justify-center gap-2 rounded-lg px-4 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#ff5a3c]/50 ${v} ${className}`}>{children}</button>;
}

export function Toggle({ checked, onChange, label, hint, testid }) {
  return (
    <label className="flex cursor-pointer items-start gap-3">
      <button type="button" role="switch" aria-checked={!!checked} onClick={() => onChange(!checked)} data-testid={testid}
        className={`relative mt-0.5 h-6 w-11 shrink-0 rounded-full transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[#ff5a3c]/50 ${checked ? "bg-[#ff5a3c]" : "bg-slate-300"}`}>
        <span className={`absolute left-0 top-0.5 h-5 w-5 rounded-full bg-white shadow transition-transform ${checked ? "translate-x-[22px]" : "translate-x-0.5"}`} />
      </button>
      <span><span className="block text-sm font-semibold text-slate-800">{label}</span>{hint && <span className="block text-xs text-slate-500">{hint}</span>}</span>
    </label>
  );
}

const PILL = { bozza: ["Bozza", "bg-slate-100 text-slate-700"], pubblicato: ["Iscrizioni aperte", "bg-emerald-100 text-emerald-800"], chiuso: ["Iscrizioni chiuse", "bg-amber-100 text-amber-800"], annullato: ["Annullato", "bg-red-100 text-red-700"], archiviato: ["Archiviato", "bg-slate-200 text-slate-700"],
  confermata: ["Confermata", "bg-emerald-100 text-emerald-800"], in_attesa: ["In attesa di pagamento", "bg-amber-100 text-amber-800"], annullata: ["Annullata", "bg-red-100 text-red-700"],
  pagato: ["Pagato", "bg-emerald-100 text-emerald-800"], non_dovuto: ["Gratuita", "bg-slate-100 text-slate-700"] };
export function Pill({ value, testid }) {
  const [l, c] = PILL[value] || [value, "bg-slate-100 text-slate-700"];
  return <span className={`inline-flex items-center whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ${c}`} data-testid={testid}>{l}</span>;
}

export function Meter({ used, max, testid }) {
  const pct = max ? Math.min(100, Math.round((used * 100) / max)) : 0;
  const tone = pct >= 100 ? "bg-red-500" : pct >= 80 ? "bg-amber-500" : "bg-emerald-500";
  return (
    <div data-testid={testid}>
      <div className="flex items-baseline justify-between text-sm"><span className="font-semibold text-slate-900">{used}{max ? ` di ${max}` : ""} iscritti</span>
        <span className="text-slate-500">{max ? (used >= max ? "Posti esauriti" : `${max - used} posti liberi`) : "Senza limite di posti"}</span></div>
      {max ? <div className="mt-2 h-2.5 overflow-hidden rounded-full bg-slate-100" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}><div className={`h-full rounded-full ${tone}`} style={{ width: `${pct}%` }} /></div> : null}
    </div>
  );
}

export function SaveState({ saving, error, savedAt }) {
  if (error) return <span className="inline-flex items-center gap-1.5 rounded-full bg-red-50 px-3 py-1.5 text-xs font-semibold text-red-700" role="alert" data-testid="race-save-error"><AlertTriangle className="h-3.5 w-3.5" />Non salvato: {error}</span>;
  if (saving) return <span className="inline-flex items-center gap-1.5 text-xs text-slate-500" data-testid="race-saving"><Loader2 className="h-3.5 w-3.5 animate-spin" />Salvataggio…</span>;
  if (savedAt) return <span className="inline-flex items-center gap-1.5 text-xs text-emerald-700" data-testid="race-saved"><Check className="h-3.5 w-3.5" />Modifiche salvate</span>;
  return null;
}

export const DemoTag = () => <span className="rounded bg-violet-100 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-violet-700" data-testid="race-demo-tag">Demo</span>;
