import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Monitor, Tablet, Smartphone, X, ExternalLink, Eye, Building2, Globe, ClipboardList } from "lucide-react";
import api from "@/lib/api";
import { useStatus } from "@/lib/race";

const DEVICES = [["desktop", "Desktop", Monitor, "100%"], ["tablet", "Tablet", Tablet, "820px"], ["smartphone", "Smartphone", Smartphone, "390px"]];

// Anteprima a tutto schermo: mostra le stesse pagine pubbliche (anche in bozza) dentro una cornice, senza permettere iscrizioni.
export function PreviewModal({ url, title, onClose }) {
  const [dev, setDev] = useState("desktop"); const w = DEVICES.find((d) => d[0] === dev)[3];
  return createPortal(
    <div className="fixed inset-0 z-[60] flex flex-col bg-slate-900" role="dialog" aria-modal="true" aria-label={title} data-testid="preview-modal">
      <div className="flex flex-wrap items-center gap-3 px-4 py-2.5 text-white"><span className="mr-auto truncate text-sm font-semibold">{title}</span>
        <div className="inline-flex gap-1 rounded-xl bg-white/10 p-1" role="tablist" aria-label="Dispositivo">{DEVICES.map(([k, l, I]) => <button key={k} type="button" role="tab" aria-selected={dev === k} onClick={() => setDev(k)} className={`inline-flex h-9 items-center gap-1.5 rounded-lg px-3 text-sm font-semibold ${dev === k ? "bg-white text-slate-900" : "text-white/80 hover:text-white"}`} data-testid={`preview-device-${k}`}><I className="h-4 w-4" /><span className="hidden sm:inline">{l}</span></button>)}</div>
        <a href={url} target="_blank" rel="noreferrer" className="inline-flex h-9 items-center gap-1.5 rounded-lg px-3 text-sm font-semibold text-white/80 hover:text-white" data-testid="preview-open-tab"><ExternalLink className="h-4 w-4" /><span className="hidden sm:inline">Apri in una scheda</span></a>
        <button type="button" onClick={onClose} aria-label="Chiudi anteprima" className="grid h-9 w-9 place-items-center rounded-lg hover:bg-white/10" data-testid="preview-close"><X className="h-5 w-5" /></button></div>
      <div className="flex min-h-0 flex-1 justify-center overflow-auto bg-slate-800 p-0 sm:p-4"><iframe title={title} src={url} className="h-full max-w-full rounded-none bg-white shadow-2xl transition-[width] duration-300 sm:rounded-xl" style={{ width: w }} data-testid="preview-frame" /></div>
    </div>, document.body);
}

// Tre anteprime distinte: sito organizzatore, sito evento, pagina iscrizioni. Disponibili anche con l'evento in bozza.
export function PreviewButtons({ links, token, beforeOpen, className = "" }) {
  const st = useStatus(); const [open, setOpen] = useState(null); const [orgTok, setOrgTok] = useState(null);
  useEffect(() => { if (st?.web?.can_manage) api.get("/race/identity").then(({ data }) => setOrgTok(data.preview_token)).catch(() => {}); }, [st?.web?.can_manage]);
  if (!links?.path_evento) return <p className="text-sm text-slate-500" data-testid="preview-need-slug">Per vedere le anteprime scegli prima l'indirizzo della tua organizzazione.</p>;
  const items = [st?.web?.can_manage && orgTok && ["org", "Anteprima sito organizzatore", Building2, `${links.path_org}?anteprima=${orgTok}`], ["evento", "Anteprima sito evento", Globe, `${links.path_evento}?anteprima=${token}`], ["iscrizioni", "Anteprima pagina iscrizioni", ClipboardList, `${links.path_iscrizioni}?anteprima=${token}`]].filter(Boolean);
  const show = async (it) => { if (beforeOpen && !(await beforeOpen())) return; setOpen(it); };
  return (
    <div className={`flex flex-wrap gap-2 ${className}`} data-testid="preview-buttons">
      {items.map((it) => { const I = it[2]; return <button key={it[0]} type="button" onClick={() => show(it)} className="inline-flex h-11 items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50" data-testid={`preview-${it[0]}`}><Eye className="h-4 w-4" /><I className="h-4 w-4 text-slate-400" />{it[1]}</button>; })}
      {open && <PreviewModal url={open[3]} title={open[1]} onClose={() => setOpen(null)} />}
    </div>);
}
