import { useEffect, useMemo, useState } from "react";
import api, { formatApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { StatusBadge } from "@/components/crm";
import { Eye, EyeOff, Search, Users } from "lucide-react";
import { toast } from "sonner";

const empty = { staff: false, volontari: false, team_ids: [], person_ids: [] };
const flip = (arr, id) => (arr.includes(id) ? arr.filter((x) => x !== id) : [...arr, id]);
const allowed = (a, p) => (a.staff && p.categorie.includes("staff")) || (a.volontari && p.categorie.includes("volontario")) || p.team_ids.some((t) => a.team_ids.includes(t)) || a.person_ids.includes(p.id);
const chk = "h-4 w-4 accent-teal-600";

export default function BriefingVisibility({ eventId, visibility, candidates = [], teams = [], onChanged }) {
  const [open, setOpen] = useState(false);
  const [a, setA] = useState({ ...empty, ...visibility.audience });
  const [q, setQ] = useState("");
  useEffect(() => { setA({ ...empty, ...visibility.audience }); }, [visibility.audience, open]);
  const put = async (body, msg) => {
    try { await api.put(`/events/${eventId}/general-briefing/visibility`, body); toast.success(msg); await onChanged(); return true; } catch (e) { toast.error(formatApiError(e.response?.data?.detail)); return false; }
  };
  const selected = useMemo(() => candidates.filter((p) => allowed(a, p)), [a, candidates]);
  const shown = useMemo(() => { const s = q.trim().toLowerCase(); return candidates.filter((p) => !s || `${p.cognome} ${p.nome} ${p.teams.join(" ")} ${p.mansioni.join(" ")}`.toLowerCase().includes(s)); }, [q, candidates]);
  const none = !a.staff && !a.volontari && !a.team_ids.length && !a.person_ids.length;
  const pub = visibility.published;
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4" data-testid="briefing-visibility">
      <div className="flex items-center justify-between gap-2">
        <div className="font-semibold text-slate-900">Visibilità e autorizzazioni</div>
        <StatusBadge color={pub ? "green" : "gray"} data-testid="briefing-visibility-status">{pub ? "Pubblicato" : "Non pubblicato"}</StatusBadge>
      </div>
      <p className="text-xs text-slate-500 mt-1" data-testid="briefing-visibility-summary">
        {pub ? `Visibile nell'area personale di ${visibility.count} ${visibility.count === 1 ? "persona autorizzata" : "persone autorizzate"}.` : "Nessun Utente può vedere il Briefing. Puoi modificarlo, vederne l'anteprima e scaricare il PDF."} La pubblicazione non invia email.
      </p>
      <div className="flex flex-wrap gap-2 mt-3">
        {!pub && <Button size="sm" className="bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" onClick={() => setOpen(true)} data-testid="briefing-publish"><Eye className="w-4 h-4 mr-1.5" />Pubblica Briefing</Button>}
        {pub && <Button size="sm" variant="outline" onClick={() => setOpen(true)} data-testid="briefing-edit-audience"><Users className="w-4 h-4 mr-1.5" />Modifica autorizzazioni</Button>}
        {pub && <Button size="sm" variant="outline" className="text-red-600" onClick={() => put({ published: false }, "Pubblicazione sospesa")} data-testid="briefing-suspend"><EyeOff className="w-4 h-4 mr-1.5" />Sospendi pubblicazione</Button>}
      </div>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="w-[95vw] max-w-2xl max-h-[90dvh] overflow-y-auto" data-testid="briefing-audience-dialog">
          <DialogHeader><DialogTitle className="font-display">Chi può vedere il Briefing generale</DialogTitle>
            <DialogDescription>Scegli gruppi, Team e singole persone: le scelte si sommano. Chi non è autorizzato non vede alcun riferimento al Briefing.</DialogDescription></DialogHeader>
          <div className="flex flex-wrap gap-x-5 gap-y-2 text-sm">
            <label className="flex items-center gap-2 cursor-pointer"><input type="checkbox" className={chk} checked={none} onChange={() => setA({ ...empty })} data-testid="aud-none" />Nessun Utente</label>
            <label className="flex items-center gap-2 cursor-pointer"><input type="checkbox" className={chk} checked={a.staff} onChange={(e) => setA({ ...a, staff: e.target.checked })} data-testid="aud-staff" />Tutto lo Staff</label>
            <label className="flex items-center gap-2 cursor-pointer"><input type="checkbox" className={chk} checked={a.volontari} onChange={(e) => setA({ ...a, volontari: e.target.checked })} data-testid="aud-volontari" />Tutti i Volontari</label>
          </div>
          {teams.length > 0 && <div><div className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-1.5">Team selezionati</div>
            <div className="flex flex-wrap gap-1.5">{teams.map((t) => <button key={t.id} type="button" onClick={() => setA({ ...a, team_ids: flip(a.team_ids, t.id) })} className={`rounded-full border px-3 py-1 text-xs font-medium ${a.team_ids.includes(t.id) ? "border-tiffany bg-tiffany-light text-tiffany-fg" : "border-slate-200 text-slate-600"}`} data-testid={`aud-team-${t.id}`}>{t.nome}</button>)}</div></div>}
          <div>
            <div className="flex items-center justify-between mb-1.5"><span className="text-xs font-semibold uppercase tracking-wide text-slate-400">Persone</span><span className="text-sm font-semibold text-slate-900" data-testid="aud-count">{selected.length} autorizzate</span></div>
            <div className="relative mb-2"><Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" /><Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Cerca per cognome, nome, Team o Mansione" className="pl-8 h-9" data-testid="aud-search" /></div>
            <div className="max-h-64 overflow-y-auto rounded-lg border border-slate-200 divide-y divide-slate-100">
              {shown.map((p) => { const ok = allowed(a, p), direct = a.person_ids.includes(p.id); return (
                <label key={p.id} className="flex items-center gap-2.5 px-3 py-2 text-sm cursor-pointer" data-testid={`aud-person-${p.id}`}>
                  <input type="checkbox" className={chk} checked={ok} disabled={ok && !direct} onChange={() => setA({ ...a, person_ids: flip(a.person_ids, p.id) })} />
                  <span className="min-w-0 flex-1"><span className="font-medium text-slate-900">{p.cognome} {p.nome}</span><span className="block text-xs text-slate-500 truncate">{[p.categorie.includes("volontario") ? "Volontario" : "Staff", p.teams.join(", "), p.mansioni.join(", ")].filter(Boolean).join(" · ")}</span></span>
                  {ok && !direct && <span className="text-[10px] text-slate-400">dal gruppo</span>}
                </label>); })}
              {shown.length === 0 && <div className="px-3 py-4 text-sm text-slate-400">Nessuna persona trovata.</div>}
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setOpen(false)}>Annulla</Button>
            <Button className="bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" onClick={async () => { if (await put(pub ? { audience: a } : { audience: a, published: true }, pub ? "Autorizzazioni aggiornate" : "Briefing pubblicato")) setOpen(false); }} data-testid="aud-save">{pub ? "Salva autorizzazioni" : `Pubblica per ${selected.length} ${selected.length === 1 ? "persona" : "persone"}`}</Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
