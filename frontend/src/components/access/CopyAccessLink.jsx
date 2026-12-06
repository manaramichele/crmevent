import { useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Copy, Link2 } from "lucide-react";
import { toast } from "sonner";

const KEY = "access_link_text";
const DEFAULT = "Ciao! Puoi consultare incarico, briefing, percorsi, ospitalità e pasti dei tuoi eventi nella tua area personale CRMEvent. Accedi con la tua email e password; se è la prima volta scegli «Primo accesso». Aggiungi CRMEvent alla schermata Home del telefono per aprirlo più velocemente.";
export const accessUrl = () => `${window.location.origin}/accesso`;

const copy = async (text, msg) => {
  try { await navigator.clipboard.writeText(text); toast.success(msg); } catch { toast.error("Copia non riuscita: seleziona e copia il testo manualmente"); }
};

export default function CopyAccessLink({ size = "default" }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState(() => { try { return localStorage.getItem(KEY) || DEFAULT; } catch { return DEFAULT; } });
  const change = (v) => { setText(v); try { localStorage.setItem(KEY, v); } catch { /* noop */ } };
  const url = accessUrl();
  return (
    <>
      <Button variant="outline" size={size} onClick={() => setOpen(true)} data-testid="copy-access-link-open"><Link2 className="w-4 h-4 mr-1.5" />Copia link di accesso</Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="w-[95vw] max-w-lg" data-testid="copy-access-link-dialog">
          <DialogHeader>
            <DialogTitle className="font-display">Copia link di accesso</DialogTitle>
            <DialogDescription>Il link è uguale per tutti e non contiene dati personali: puoi inviarlo con WhatsApp, email o altri canali. Da qui non parte nessun invio automatico.</DialogDescription>
          </DialogHeader>
          <div className="flex items-center gap-2">
            <code className="flex-1 min-w-0 truncate rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-sm" data-testid="copy-access-link-url">{url}</code>
            <Button variant="outline" onClick={() => copy(url, "Link copiato")} data-testid="copy-access-link-copy"><Copy className="w-4 h-4 mr-1.5" />Copia link</Button>
          </div>
          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-xs text-slate-500"><span>Testo da inviare (modificabile)</span>
              <button type="button" className="underline" onClick={() => change(DEFAULT)} data-testid="copy-access-link-reset">Ripristina testo standard</button></div>
            <textarea value={text} onChange={(e) => change(e.target.value)} rows={6} className="w-full rounded-md border border-slate-200 px-3 py-2 text-sm" data-testid="copy-access-link-text" />
          </div>
          <Button className="bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" onClick={() => copy(`${text.trim()}\n\n${url}`, "Testo e link copiati")} data-testid="copy-access-link-copy-all"><Copy className="w-4 h-4 mr-1.5" />Copia testo e link</Button>
        </DialogContent>
      </Dialog>
    </>
  );
}
