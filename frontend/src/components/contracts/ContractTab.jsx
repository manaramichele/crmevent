import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { formatApiError } from "@/lib/api";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/crm";
import { AlertTriangle, Download, Printer, ShieldCheck, FileText } from "lucide-react";
import { ContractPreview } from "@/components/contracts/ContractPreview";
import { STATUS_COLOR, fmtDt, downloadPdf, printPdf } from "@/components/contracts/pdf";

const INTRO = {
  nda: "CRMEvent tutela la riservatezza delle informazioni e dei dati delle organizzazioni che utilizzano la piattaforma. In questa sezione puoi consultare il tuo accordo di riservatezza reciproco e, dopo l'attivazione dell'abbonamento e la relativa accettazione, scaricare o stampare il documento definitivo.",
  dpa: "In questa sezione puoi consultare l'accordo sul trattamento dei dati personali (art. 28 GDPR) e, dopo la relativa accettazione, scaricare o stampare il documento definitivo.",
};
const MSG = {
  bozza: "Il documento è attualmente disponibile in versione BOZZA. Potrai scaricare e stampare l'accordo definitivo dopo l'attivazione dell'abbonamento e la relativa accettazione.",
  da_accettare: "Il tuo abbonamento è attivo: l'accordo è in attesa di accettazione da parte dell'Organizzatore. Fino all'accettazione il documento resta in BOZZA.",
  archiviato: "L'abbonamento non è attivo: l'accordo accettato resta archiviato e sempre consultabile. Gli obblighi di riservatezza non cessano con l'abbonamento.",
};

export default function ContractTab({ doc, billingHref, onChanged }) {
  const [d, setD] = useState(null);
  const [ok, setOk] = useState(false);
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => api.get(`/contracts/${doc}`).then(({ data }) => setD(data)).catch((e) => toast.error(formatApiError(e.response?.data?.detail))), [doc]);
  useEffect(() => { load(); }, [load]);
  if (!d) return <p className="text-sm text-slate-400">Caricamento...</p>;
  const cur = d.current;
  const pdfUrl = cur && `/contracts/agreements/${cur.id}/pdf`;
  const accept = async () => {
    setBusy(true);
    try { await api.post(`/contracts/${doc}/accept`, { declaration: true, version: d.published_version }); toast.success("Accordo accettato: il documento definitivo è disponibile"); setOk(false); await load(); onChanged?.(); }
    catch (e) { toast.error(formatApiError(e.response?.data?.detail)); } finally { setBusy(false); }
  };
  return (
    <div className="space-y-4 max-w-4xl" data-testid={`contract-tab-${doc}`}>
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-5 space-y-4">
        <div className="flex items-start gap-3">
          <ShieldCheck className="w-6 h-6 shrink-0 text-tiffany-active" />
          <div><h2 className="font-display text-xl font-bold text-slate-900" data-testid="contract-title">{d.label}</h2>
            <p className="mt-1 text-sm text-slate-600 leading-relaxed">{INTRO[doc]}</p></div>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
          <div><div className="text-xs uppercase text-slate-400 font-medium">Stato</div><StatusBadge color={STATUS_COLOR[d.status]} data-testid="contract-status">{d.status_label}</StatusBadge></div>
          <div><div className="text-xs uppercase text-slate-400 font-medium">Versione</div><div className="font-medium text-slate-800" data-testid="contract-version">{d.version}</div></div>
          <div><div className="text-xs uppercase text-slate-400 font-medium">Identificativo</div><div className="font-medium text-slate-800" data-testid="contract-number">{cur?.number || "—"}</div></div>
          <div><div className="text-xs uppercase text-slate-400 font-medium">Data di accettazione</div><div className="font-medium text-slate-800" data-testid="contract-accepted-at">{fmtDt(cur?.accepted_at)}</div></div>
        </div>
        {cur && <p className="text-xs text-slate-500" data-testid="contract-accepted-by">Accettato da {cur.user_name} ({cur.user_email}) · impronta SHA-256 {cur.sha256?.slice(0, 16)}…</p>}
        {MSG[d.status] && <p className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 text-sm text-slate-700" data-testid="contract-message">{MSG[d.status]}</p>}
        {d.missing.length > 0 && (
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900" data-testid="contract-missing">
            <div className="flex gap-2"><AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" /><span>Per generare il tuo accordo di riservatezza definitivo, completa i dati anagrafici e fiscali della tua organizzazione.</span></div>
            <p className="mt-1 pl-6 text-xs">Dati mancanti: {d.missing.join(", ")}</p>
            <Link to={billingHref} className="mt-2 ml-6 inline-flex h-9 items-center rounded-md bg-slate-900 px-4 font-semibold text-white hover:bg-slate-800" data-testid="contract-complete-data">Completa dati account</Link>
          </div>
        )}
        {d.status === "da_accettare" && !d.missing.length && !d.fornitore_ready && <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900" data-testid="contract-fornitore-pending">L'accettazione non è ancora disponibile: i dati del Fornitore sono in fase di verifica.</p>}
        {d.status === "da_accettare" && !d.is_representative && <p className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700" data-testid="contract-not-representative">Solo l'Organizzatore, in qualità di legale rappresentante o soggetto autorizzato, può accettare l'accordo.</p>}
        <div className="flex flex-wrap gap-2">
          <Button disabled={!cur} onClick={() => downloadPdf(pdfUrl, cur.filename)} className="bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" data-testid="contract-download"><Download className="w-4 h-4 mr-1.5" />Scarica PDF</Button>
          <Button disabled={!cur} variant="outline" onClick={() => printPdf(`${pdfUrl}?inline=true`)} data-testid="contract-print"><Printer className="w-4 h-4 mr-1.5" />Stampa</Button>
        </div>
      </div>

      <ContractPreview blocks={d.blocks} watermark={d.watermark} />

      {d.can_accept && (
        <div className="bg-white border border-tiffany/40 rounded-xl shadow-sm p-5 space-y-3" data-testid="contract-accept-box">
          <label className="flex items-start gap-2.5 text-sm text-slate-800">
            <input type="checkbox" checked={ok} onChange={(e) => setOk(e.target.checked)} className="mt-0.5 h-4 w-4 accent-[#0ABAB5]" data-testid="contract-accept-check" />
            <span>{d.checkbox_text}</span>
          </label>
          <p className="text-xs text-slate-500">Accettazione elettronica: vengono registrati la versione del documento, il tuo nominativo, il ruolo, la data e l'ora. Riceverai una conferma via email con il PDF.</p>
          <Button disabled={!ok || busy} onClick={accept} className="bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" data-testid="contract-accept-btn">{busy ? "Registrazione…" : "Accetta l'accordo"}</Button>
        </div>
      )}

      {d.history.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-5" data-testid="contract-history">
          <h3 className="font-semibold text-slate-800 mb-3">Storico degli accordi</h3>
          <div className="divide-y divide-slate-100">
            {d.history.map((a) => (
              <div key={a.id} className="flex flex-col sm:flex-row sm:items-center gap-2 py-2.5 text-sm" data-testid={`contract-history-${a.number}`}>
                <FileText className="hidden sm:block w-4 h-4 text-slate-400" />
                <div className="flex-1 min-w-0"><div className="font-medium text-slate-800">{a.number} · versione {a.version}</div>
                  <div className="text-xs text-slate-500">{fmtDt(a.accepted_at)} · {a.user_name}</div></div>
                <div className="flex gap-2">
                  <Button size="sm" variant="outline" onClick={() => downloadPdf(`/contracts/agreements/${a.id}/pdf`, a.filename)} data-testid={`contract-history-download-${a.number}`}><Download className="w-3.5 h-3.5 mr-1" />PDF</Button>
                  <Button size="sm" variant="outline" onClick={() => printPdf(`/contracts/agreements/${a.id}/pdf?inline=true`)} data-testid={`contract-history-print-${a.number}`}><Printer className="w-3.5 h-3.5 mr-1" />Stampa</Button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export function ContractNotice() {
  const [docs, setDocs] = useState([]);
  useEffect(() => { api.get("/contracts/me").then(({ data }) => setDocs((data.docs || []).filter((x) => x.status === "da_accettare" && x.is_representative))).catch(() => {}); }, []);
  return docs.map((x) => (
    <div key={x.doc} className="flex flex-col sm:flex-row sm:items-center gap-3 rounded-xl border border-tiffany/40 bg-tiffany-light/40 p-4 text-sm text-slate-800" data-testid={`contract-notice-${x.doc}`}>
      <ShieldCheck className="w-5 h-5 shrink-0 text-tiffany-active" /><span className="flex-1">Il documento «{x.label}» è in attesa della tua accettazione.</span>
      <Link to={`/account-sicurezza?tab=${x.doc}`} className="inline-flex h-9 items-center justify-center rounded-md bg-[#0ABAB5] px-4 font-semibold text-slate-900 hover:bg-[#09A8A3]" data-testid={`contract-notice-open-${x.doc}`}>Leggi e accetta</Link>
    </div>
  ));
}
