import { Users, Share2 } from "lucide-react";
import { toast } from "sonner";

const when = (x) => [x.giorno, x.fascia, x.dalle && x.alle ? `${x.dalle}–${x.alle}` : ""].filter(Boolean).join(" · ");

function shareText(g, eventName) {
  const L = [`${eventName} · Gruppo ${g.nome}`, `Volontari confermati: ${g.confermati}`];
  if (g.disponibilita.length) { L.push("", "Disponibilità del gruppo:"); g.disponibilita.forEach((x) => L.push(`- ${when(x)}: ${x.persone} volontari`)); }
  if (g.assegnazioni.length) {
    L.push("", "Assegnazioni:");
    g.assegnazioni.forEach((a) => L.push(`- ${[a.team, a.postazione].filter(Boolean).join(" · ")}: ${a.persone} persone · ${when(a)}${a.ritrovo ? ` · Ritrovo: ${a.ritrovo}` : ""}${a.luogo ? ` · Luogo: ${a.luogo}` : ""}${a.responsabile ? ` · Responsabile: ${a.responsabile}${a.responsabile_telefono ? ` ${a.responsabile_telefono}` : ""}` : ""}${a.note ? ` · ${a.note}` : ""}`));
  }
  if (g.istruzioni) L.push("", "Istruzioni:", g.istruzioni);
  return L.join("\n");
}

// Scheda del gruppo nell'area personale del capogruppo: solo quantità e informazioni operative.
export default function MyGroupCard({ g, eventName }) {
  const share = async () => {
    const text = shareText(g, eventName);
    try {
      if (navigator.share) await navigator.share({ title: `Gruppo ${g.nome}`, text });
      else { await navigator.clipboard.writeText(text); toast.success("Informazioni copiate: incollale nel messaggio per i tuoi volontari"); }
    } catch (e) { if (e?.name !== "AbortError") toast.error("Condivisione non riuscita"); }
  };
  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm" data-testid={`vol-group-${g.nome}`}>
      <div className="flex items-center gap-2 mb-3"><Users className="w-5 h-5 text-tiffany-active" /><h2 className="font-display font-bold text-slate-900 flex-1 min-w-0 truncate">Il mio gruppo · {g.nome}</h2></div>
      <div className="grid grid-cols-2 gap-2 mb-3">
        <div className="rounded-xl bg-tiffany/10 px-3 py-2"><div className="text-2xl font-bold text-slate-900" data-testid="vol-group-confermati">{g.confermati}</div><div className="text-xs text-slate-600">Volontari confermati</div></div>
        <div className="rounded-xl bg-slate-50 px-3 py-2"><div className="text-2xl font-bold text-slate-900">{g.assegnazioni.reduce((s, a) => s + a.persone, 0)}</div><div className="text-xs text-slate-600">Persone richieste nelle postazioni</div></div>
      </div>
      {g.disponibilita.length > 0 && <div className="mb-3" data-testid="vol-group-disp"><div className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1">Disponibilità del gruppo</div>
        {g.disponibilita.map((x, i) => <div key={i} className="flex justify-between gap-2 text-sm text-slate-700 py-0.5"><span>{when(x)}</span><b>{x.persone}</b></div>)}</div>}
      {g.assegnazioni.length > 0 && <div className="space-y-2 mb-3" data-testid="vol-group-asg"><div className="text-xs font-semibold uppercase tracking-wide text-slate-500">Assegnazioni ricevute</div>
        {g.assegnazioni.map((a, i) => (
          <div key={i} className="rounded-xl border border-slate-200 p-3" data-testid={`vol-group-asg-${i}`}>
            <div className="flex items-start justify-between gap-2"><div className="font-semibold text-slate-900">{[a.team, a.postazione].filter(Boolean).join(" · ") || "Postazione"}</div><span className="shrink-0 rounded-full bg-slate-900 px-2.5 py-0.5 text-xs font-bold text-white">{a.persone} persone</span></div>
            <div className="text-sm text-slate-700 mt-1">{when(a)}</div>
            {a.ritrovo && <div className="text-sm text-slate-600">Ritrovo: {a.ritrovo}</div>}
            {a.luogo && <div className="text-sm text-slate-600">Luogo: {a.luogo}</div>}
            {a.responsabile && <div className="text-sm text-slate-600">Responsabile: {a.responsabile}{a.responsabile_telefono && <> · <a className="font-semibold text-tiffany-active" href={`tel:${a.responsabile_telefono}`}>{a.responsabile_telefono}</a></>}</div>}
            {a.note && <div className="text-sm text-slate-600 whitespace-pre-line">{a.note}</div>}
          </div>))}</div>}
      {g.istruzioni && <div className="mb-3" data-testid="vol-group-istruzioni"><div className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1">Note operative</div><p className="text-sm text-slate-700 whitespace-pre-line">{g.istruzioni}</p></div>}
      <button type="button" onClick={share} className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-tiffany text-sm font-semibold text-slate-900 hover:bg-tiffany-hover" data-testid="vol-group-share"><Share2 className="w-4 h-4" />Condividi con i miei volontari</button>
    </div>
  );
}
