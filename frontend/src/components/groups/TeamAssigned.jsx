import { useEffect, useState } from "react";
import api from "@/lib/api";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";

// Conteggio condiviso con il backend (team_detail): nominativi + volontari senza nominativo dei gruppi.
// Ogni salvataggio della gestione collettiva aggiorna subito i conteggi nelle altre sezioni.
export function useGroupsTick() {
  const [t, setT] = useState(0);
  useEffect(() => { const h = () => setT((x) => x + 1); window.addEventListener("crm-groups", h); return () => window.removeEventListener("crm-groups", h); }, []);
  return t;
}

export function useTeamDetail(evFilter, dep) {
  const [d, setD] = useState({});
  const tick = useGroupsTick();
  useEffect(() => {
    let on = true;
    api.get("/staff/vol-groups/summary", { params: !evFilter || evFilter === "all" ? {} : { evento_id: evFilter } }).then(({ data }) => on && setD(data.team_detail || {})).catch(() => on && setD({}));
    return () => { on = false; };
  }, [evFilter, dep, tick]);
  return d;
}

export function CoverageBadge({ req, n, id, prefix = "team" }) {
  if (req == null) return null;
  const cls = "rounded-full px-2 py-0.5 text-xs font-semibold";
  if (n < req) return <span className={`${cls} bg-red-100 text-red-700`} data-testid={`${prefix}-missing-${id}`}>{req - n} mancanti</span>;
  if (n === req) return <span className={`${cls} bg-emerald-100 text-emerald-700`} data-testid={`${prefix}-complete-${id}`}>Copertura completa</span>;
  return <span className={`${cls} bg-emerald-100 text-emerald-700`} data-testid={`${prefix}-extra-${id}`}>{n - req} in esubero</span>;
}

const Row = ({ l, v, strong, testid }) => <div className={`flex justify-between gap-3 py-1.5 text-sm ${strong ? "border-t border-slate-200 font-bold text-slate-900" : "text-slate-700"}`}><span>{l}</span><span data-testid={testid}>{v}</span></div>;
const Names = ({ list }) => (list.length ? <p className="pb-1 text-xs text-slate-500">{list.join(", ")}</p> : null);

export function TeamAssignedDialog({ team, d, onClose }) {
  if (!team || !d) return null;
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90dvh] max-w-lg overflow-y-auto" data-testid="team-assigned-dialog">
        <DialogHeader><DialogTitle>{team.nome}</DialogTitle><DialogDescription>Dettaglio delle persone assegnate{d.richiesti != null ? ` · ${d.richiesti} volontari richiesti${d.percent != null ? ` · copertura ${d.percent}%` : ""}` : ""}</DialogDescription></DialogHeader>
        <div>
          <Row l="Staff nominativo" v={d.staff} testid="tad-staff" /><Names list={d.staff_nomi} />
          <Row l="Volontari nominativi" v={d.volontari_nominativi} testid="tad-vol-named" /><Names list={d.volontari_nomi} />
          <Row l="Volontari senza nominativo" v={d.senza_nominativo} testid="tad-vol-anon" />
          <Row l="Totale volontari" v={d.volontari} strong testid="tad-vol-total" />
          <Row l="Totale complessivo (Staff + Volontari)" v={d.totale} strong testid="tad-total" />
        </div>
        {d.gruppi.length > 0 && <div data-testid="tad-groups"><div className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Gruppi di provenienza</div>
          {d.gruppi.map((g) => (
            <div key={g.nome} className="mb-2 rounded-lg border border-slate-200 p-3 text-sm" data-testid={`tad-group-${g.nome}`}>
              <div className="flex justify-between gap-2 font-semibold text-slate-900"><span>{g.nome}</span><span>{g.assegnati} assegnati</span></div>
              <div className="text-slate-600">{g.nominativi} con nominativo · {g.senza_nominativo} senza nominativo</div>
              {g.capogruppo && <div className="text-slate-600">Capogruppo: {g.capogruppo}{g.capogruppo_nel_team ? " (assegnato a questo Team)" : ""}{g.capogruppo_incluso ? "" : " · persona aggiuntiva"}</div>}
              {g.eccedenza > 0 && <div className="mt-1 font-semibold text-amber-700" data-testid={`tad-excess-${g.nome}`}>I nominativi superano di {g.eccedenza} la quantità collettiva assegnata: tutte le persone restano conteggiate.</div>}
            </div>))}</div>}
      </DialogContent>
    </Dialog>
  );
}
