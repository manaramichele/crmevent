import { useEffect, useState } from "react";
import api from "@/lib/api";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/crm";
import { Download, Eye } from "lucide-react";
import { STATUS_COLOR, fmtDt, downloadPdf, openPdf } from "@/components/contracts/pdf";

export default function ContractOrgSection({ orgId }) {
  const [docs, setDocs] = useState(null);
  useEffect(() => { api.get(`/platform/contracts/org/${orgId}`).then(({ data }) => setDocs(data.docs)).catch(() => setDocs([])); }, [orgId]);
  if (!docs) return <p className="text-sm text-slate-400">Caricamento...</p>;
  if (!docs.length) return <p className="text-sm text-slate-500" data-testid="org-contracts-empty">Nessun documento contrattuale pubblicato. Il modello è gestito in Piattaforma › Documenti contrattuali.</p>;
  return (
    <div className="space-y-4 max-w-3xl" data-testid="org-contracts">
      {docs.map((d) => (
        <div key={d.doc} className="bg-white border border-slate-200 rounded-xl p-5 space-y-3" data-testid={`org-contract-${d.doc}`}>
          <div className="flex flex-wrap items-center gap-2"><h3 className="font-semibold text-slate-900">{d.label}</h3>
            <StatusBadge color={STATUS_COLOR[d.status]} data-testid={`org-contract-status-${d.doc}`}>{d.status_label}</StatusBadge></div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
            <div><div className="text-xs uppercase text-slate-400">Identificativo</div><div className="font-medium">{d.current?.number || "—"}</div></div>
            <div><div className="text-xs uppercase text-slate-400">Versione</div><div className="font-medium">{d.current?.version || d.published_version}</div></div>
            <div><div className="text-xs uppercase text-slate-400">Accettazione</div><div className="font-medium">{fmtDt(d.current?.accepted_at)}</div></div>
            <div><div className="text-xs uppercase text-slate-400">Accettato da</div><div className="font-medium break-words">{d.current?.user_name || "—"}</div></div>
          </div>
          {d.missing.length > 0 && !d.current && <p className="text-xs text-amber-700">Dati dell'organizzazione mancanti: {d.missing.join(", ")}</p>}
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" onClick={() => openPdf(d.current ? `/platform/contracts/agreements/${d.current.id}/pdf?inline=true` : `/platform/contracts/org/${orgId}/${d.doc}/draft.pdf`)} data-testid={`org-contract-preview-${d.doc}`}><Eye className="w-4 h-4 mr-1.5" />Anteprima{d.current ? "" : " (bozza)"}</Button>
            <Button size="sm" disabled={!d.current} onClick={() => downloadPdf(`/platform/contracts/agreements/${d.current.id}/pdf`, d.current.filename)} className="bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" data-testid={`org-contract-download-${d.doc}`}><Download className="w-4 h-4 mr-1.5" />Scarica PDF</Button>
          </div>
          {d.history.length > 0 && <div className="pt-2 border-t border-slate-100"><div className="text-xs uppercase text-slate-400 mb-1">Storico</div>
            {d.history.map((a) => (
              <div key={a.id} className="flex flex-wrap items-center justify-between gap-2 py-1.5 text-sm" data-testid={`org-contract-history-${a.number}`}>
                <span>{a.number} · v{a.version} · {fmtDt(a.accepted_at)} · {a.user_name}</span>
                <Button size="sm" variant="ghost" onClick={() => downloadPdf(`/platform/contracts/agreements/${a.id}/pdf`, a.filename)}><Download className="w-3.5 h-3.5 mr-1" />PDF</Button>
              </div>))}</div>}
          <p className="text-xs text-slate-400">L'accettazione può essere registrata solo dall'Organizzatore: il Super Admin non può accettare per conto dell'organizzazione.</p>
        </div>
      ))}
    </div>
  );
}
