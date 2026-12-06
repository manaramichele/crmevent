import { useEffect, useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Smartphone, X } from "lucide-react";

let deferred = null; // richiesta di installazione offerta dal browser (Chrome/Edge)
if (typeof window !== "undefined") {
  window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); deferred = e; window.dispatchEvent(new Event("pwa-installable")); });
  window.addEventListener("appinstalled", () => { deferred = null; window.dispatchEvent(new Event("pwa-installed")); });
}

export const isStandalone = () => window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone === true;
const KEY = "pwa_hint_closed";
const closed = () => { try { return localStorage.getItem(KEY) === "1"; } catch { return false; } };
const ua = () => window.navigator.userAgent || "";
const isIOS = () => /iphone|ipad|ipod/i.test(ua()) || (window.navigator.platform === "MacIntel" && window.navigator.maxTouchPoints > 1);
const isAndroid = () => /android/i.test(ua());

const IOS = ["Apri CRMEvent con Safari.", "Premi il pulsante Condividi.", "Seleziona «Aggiungi alla schermata Home».", "Conferma premendo «Aggiungi»."];
const ANDROID = ["Apri CRMEvent con Chrome.", "Premi il menu con i tre puntini.", "Seleziona «Installa app» oppure «Aggiungi a schermata Home».", "Conferma l'operazione."];

const Steps = ({ title, steps, testid }) => (
  <div data-testid={testid}>
    <div className="text-sm font-semibold text-slate-800 mb-1.5">{title}</div>
    <ol className="space-y-1.5 text-sm text-slate-600">{steps.map((s, i) => <li key={i} className="flex gap-2"><span className="shrink-0 w-5 h-5 rounded-full bg-tiffany-light text-tiffany-fg text-xs font-bold flex items-center justify-center">{i + 1}</span>{s}</li>)}</ol>
  </div>
);

export default function InstallHint({ className = "" }) {
  const [hidden, setHidden] = useState(() => isStandalone() || closed());
  const [open, setOpen] = useState(false);
  useEffect(() => { const h = () => setHidden(true); window.addEventListener("pwa-installed", h); return () => window.removeEventListener("pwa-installed", h); }, []);
  if (hidden) return null;
  const close = () => { try { localStorage.setItem(KEY, "1"); } catch { /* noop */ } setHidden(true); };
  const start = async () => {
    if (!deferred) return setOpen(true);
    deferred.prompt();
    const res = await deferred.userChoice.catch(() => null);
    deferred = null;
    if (res && res.outcome === "accepted") setHidden(true);
    return undefined;
  };
  const ios = isIOS(), android = isAndroid();
  return (
    <div className={`no-print print:hidden flex items-center gap-2 text-sm ${className}`} data-testid="install-hint">
      <button type="button" onClick={start} className="inline-flex items-center gap-1.5 text-tiffany-active font-medium hover:underline text-left" data-testid="install-hint-open">
        <Smartphone className="w-4 h-4 shrink-0" />Aggiungi CRMEvent alla schermata Home</button>
      <button type="button" onClick={close} className="p-1 text-slate-400 hover:text-slate-600" aria-label="Non mostrare più" data-testid="install-hint-close"><X className="w-4 h-4" /></button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="w-[95vw] max-w-md" data-testid="install-hint-dialog">
          <DialogHeader>
            <DialogTitle className="font-display flex items-center gap-3 pr-8 text-left text-base sm:text-lg leading-snug"><img src="/favicon-192.png?v=6" alt="" className="w-11 h-11 rounded-xl shrink-0" data-testid="install-hint-icon" />Aggiungi CRMEvent alla schermata Home</DialogTitle>
            <DialogDescription className="text-left">Apri CRMEvent con un tocco, come una normale applicazione. Non serve scaricare nulla da App Store o Google Play.</DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            {(ios || !android) && <Steps title="iPhone e iPad (Safari)" steps={IOS} testid="install-steps-ios" />}
            {(android || !ios) && <Steps title="Android (Chrome)" steps={ANDROID} testid="install-steps-android" />}
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
