import { useNavigate } from "react-router-dom";
import { setArea } from "@/lib/area";

// Selettore Gestionale / Area personale, sotto l'intestazione (smartphone e PWA).
export default function AreaSwitch({ personal, className = "" }) {
  const nav = useNavigate();
  const go = (p) => { if (p !== personal) { setArea(p); nav("/app"); } };
  const cls = (on) => `h-11 rounded-md text-sm font-semibold transition-colors ${on ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"}`;
  return (
    <div className={`bg-white border-b border-slate-200 px-3 py-2 ${className}`} data-testid="area-switch">
      <div className="grid grid-cols-2 gap-1 rounded-lg bg-slate-100 p-1 max-w-2xl mx-auto" role="tablist" aria-label="Modalità di visualizzazione">
        <button type="button" role="tab" aria-selected={!personal} onClick={() => go(false)} className={cls(!personal)} data-testid="area-switch-gestionale">Gestionale</button>
        <button type="button" role="tab" aria-selected={personal} onClick={() => go(true)} className={cls(personal)} data-testid="area-switch-personale">Area personale</button>
      </div>
    </div>
  );
}
