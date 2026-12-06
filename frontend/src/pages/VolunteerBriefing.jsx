import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import api from "@/lib/api";
import { Button } from "@/components/ui/button";
import GeneralBriefingView from "@/components/briefing/GeneralBriefingView";
import { ArrowLeft, FileDown } from "lucide-react";
import { toast } from "sonner";

export default function VolunteerBriefing({ back, backLabel = "Il mio evento" }) {
  const { id } = useParams();
  const nav = useNavigate();
  const [d, setD] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get(`/me/events/${id}/general-briefing`).then(({ data }) => setD(data)).catch(() => { toast.error("Briefing non disponibile"); nav(back || "/app"); }); }, [id]); // eslint-disable-line react-hooks/exhaustive-deps
  const pdf = async () => {
    setBusy(true);
    try {
      const { data } = await api.get(`/me/events/${id}/general-briefing/pdf`, { responseType: "blob" });
      const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([data], { type: "application/pdf" })); a.download = d.filename; a.click();
    } catch { toast.error("Generazione del PDF non riuscita"); } finally { setBusy(false); }
  };
  if (!d) return <div className="text-slate-400 text-center py-10">Caricamento...</div>;
  return (
    <div className="space-y-3 pb-8" data-testid="vol-general-briefing">
      <div className="flex items-center justify-between gap-2">
        <button onClick={() => nav(back || `/evento/${id}`)} className="flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800" data-testid="vol-briefing-back"><ArrowLeft className="w-4 h-4" />{backLabel}</button>
        <Button size="sm" variant="outline" disabled={busy} onClick={pdf} data-testid="vol-briefing-pdf"><FileDown className="w-4 h-4 mr-1.5" />{busy ? "Genero…" : "Scarica PDF"}</Button>
      </div>
      <GeneralBriefingView d={d} />
    </div>
  );
}
