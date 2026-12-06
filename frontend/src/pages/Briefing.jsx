import { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import api, { formatApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import GeneralBriefingView from "@/components/briefing/GeneralBriefingView";
import CopyAccessLink from "@/components/access/CopyAccessLink";
import InstallHint from "@/components/InstallHint";
import BriefingVisibility from "@/components/briefing/BriefingVisibility";
import { ArrowDown, ArrowLeft, ArrowUp, FileDown, Link2, Plus, Printer, Save, Trash2 } from "lucide-react";
import { toast } from "sonner";

const SECTIONS = [["info", "Informazioni generali"], ["programma", "Programma dell'evento"], ["organigramma", "Organigramma"], ["percorsi", "Percorsi e mappe"], ["ospitalita", "Ospitalità"],
  ["colazione", "Colazione"], ["pranzo", "Pranzo"], ["cena", "Cena"], ["operative", "Informazioni operative"], ["contatti", "Contatti utili"], ["area_personale", "Area personale CRMEvent"]];
const TEXTS = [["info_extra", "Informazioni generali aggiuntive"], ["programma_extra", "Note al programma"], ["ospitalita_note", "Ospitalità: indicazioni generali (check-in, check-out, note)"],
  ["colazione_note", "Colazione: indicazioni organizzative"], ["pranzo_note", "Pranzo: indicazioni organizzative"], ["cena_note", "Cena: indicazioni organizzative"]];
const ta = "w-full rounded-md border border-slate-200 px-3 py-2 text-sm";
const Box = ({ title, hint, children, testid }) => (
  <div className="bg-white rounded-xl border border-slate-200 p-4" data-testid={testid}><div className="font-semibold text-slate-900">{title}</div>{hint && <p className="text-xs text-slate-500 mb-2">{hint}</p>}<div className="mt-2 space-y-2">{children}</div></div>
);

function ItemList({ items, onChange, phone, testid, addLabel }) {
  const set = (i, k, v) => onChange(items.map((x, j) => (j === i ? { ...x, [k]: v } : x)));
  const move = (i, by) => { const a = [...items]; const [x] = a.splice(i, 1); a.splice(i + by, 0, x); onChange(a); };
  return (
    <div className="space-y-2" data-testid={testid}>
      {items.map((x, i) => (
        <div key={i} className="rounded-lg border border-slate-200 p-2 space-y-1.5" data-testid={`${testid}-item`}>
          <div className="flex items-center gap-1.5">
            <input type="checkbox" className="h-4 w-4 accent-teal-600" checked={x.on !== false} onChange={(e) => set(i, "on", e.target.checked)} title="Includi nel Briefing" data-testid={`${testid}-on`} />
            <Input value={x.titolo || ""} onChange={(e) => set(i, "titolo", e.target.value)} placeholder={phone ? "Nome o ruolo" : "Titolo (es. Parcheggi)"} className="h-8" data-testid={`${testid}-title`} />
            <Button variant="ghost" size="icon" className="h-8 w-8 shrink-0" disabled={i === 0} onClick={() => move(i, -1)} data-testid={`${testid}-up`}><ArrowUp className="w-4 h-4" /></Button>
            <Button variant="ghost" size="icon" className="h-8 w-8 shrink-0" disabled={i === items.length - 1} onClick={() => move(i, 1)} data-testid={`${testid}-down`}><ArrowDown className="w-4 h-4" /></Button>
            <Button variant="ghost" size="icon" className="h-8 w-8 shrink-0 text-red-500" onClick={() => onChange(items.filter((_, j) => j !== i))} data-testid={`${testid}-remove`}><Trash2 className="w-4 h-4" /></Button>
          </div>
          {phone ? <div className="grid grid-cols-2 gap-1.5"><Input value={x.testo || ""} onChange={(e) => set(i, "testo", e.target.value)} placeholder="Dettagli (facoltativo)" className="h-8" /><Input value={x.telefono || ""} onChange={(e) => set(i, "telefono", e.target.value)} placeholder="Telefono" className="h-8" data-testid={`${testid}-phone`} /></div>
            : <textarea value={x.testo || ""} onChange={(e) => set(i, "testo", e.target.value)} rows={2} placeholder="Testo" className={ta} data-testid={`${testid}-text`} />}
        </div>
      ))}
      <Button variant="outline" size="sm" onClick={() => onChange([...items, { titolo: "", testo: "", on: true }])} data-testid={`${testid}-add`}><Plus className="w-4 h-4 mr-1" />{addLabel}</Button>
    </div>
  );
}

export default function Briefing() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [g, setG] = useState(null);
  const [st, setSt] = useState(null);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const err = (e) => toast.error(formatApiError(e.response?.data?.detail));
  const load = useCallback(async (keep) => {
    try { const { data } = await api.get(`/events/${id}/general-briefing`); setG(data); if (!keep) { setSt(data.settings); setDirty(false); } } catch (e) { err(e); navigate("/eventi"); }
  }, [id, navigate]);
  useEffect(() => { load(); }, [load]);
  const upd = (k, v) => { setSt((s) => ({ ...s, [k]: v })); setDirty(true); };
  const save = async () => {
    try { await api.put(`/events/${id}/general-briefing/settings`, st); toast.success("Briefing aggiornato"); await load(); } catch (e) { err(e); }
  };
  const patch = async (url, body) => { try { await api.put(url, body); await load(true); } catch (e) { err(e); } };
  const pdf = async (print) => {
    setBusy(true);
    try {
      const { data } = await api.get(`/events/${id}/general-briefing/pdf`, { responseType: "blob" });
      const url = URL.createObjectURL(new Blob([data], { type: "application/pdf" }));
      if (print) { const w = window.open(url, "_blank"); if (w) w.addEventListener("load", () => w.print()); }
      else { const a = document.createElement("a"); a.href = url; a.download = g.data.filename; a.click(); }
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch { toast.error("Generazione del PDF non riuscita"); } finally { setBusy(false); }
  };
  const copyLink = async () => {
    try { await navigator.clipboard.writeText(`${window.location.origin}/evento/${id}/briefing`); toast.success("Collegamento al Briefing copiato"); } catch { toast.error("Copia non riuscita"); }
  };
  if (!g || !st) return <div className="p-10 text-center text-slate-400">Caricamento...</div>;
  const team = (t) => ({ nome: t.nome, evento_id: id, responsabile_id: t.responsabile_id || null, vice_ids: t.vice_ids || [], mostra_telefono: !!t.mostra_telefono });
  return (
    <div data-testid="briefing-page">
      <div className="flex flex-wrap items-center gap-2 mb-4">
        <Button variant="ghost" size="sm" onClick={() => navigate("/eventi")} data-testid="briefing-back"><ArrowLeft className="w-4 h-4 mr-1" />Eventi</Button>
        <div className="ml-auto flex flex-wrap items-center gap-2">
          <Button variant="outline" size="sm" onClick={copyLink} data-testid="briefing-copy-link"><Link2 className="w-4 h-4 mr-1.5" />Copia link Briefing</Button>
          <CopyAccessLink size="sm" />
          <Button variant="outline" size="sm" disabled={busy} onClick={() => pdf(true)} data-testid="briefing-print-btn"><Printer className="w-4 h-4 mr-1.5" />Stampa</Button>
          <Button size="sm" disabled={busy} className="bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" onClick={() => pdf(false)} data-testid="briefing-pdf-btn"><FileDown className="w-4 h-4 mr-1.5" />{busy ? "Genero il PDF…" : "Scarica PDF"}</Button>
        </div>
      </div>
      <InstallHint className="mb-3" />
      <div className="grid gap-5 xl:grid-cols-[400px_minmax(0,1fr)] items-start">
        <div className="space-y-3" data-testid="briefing-editor">
          <BriefingVisibility eventId={id} visibility={g.visibility} candidates={g.candidates} teams={g.teams} onChanged={() => load(true)} />
          <Box title="Sezioni da includere" hint="Le sezioni senza contenuti non vengono mostrate." testid="briefing-sections">
            <div className="grid grid-cols-2 gap-1.5">{SECTIONS.map(([k, l]) => <label key={k} className="flex items-center gap-2 text-sm text-slate-700 cursor-pointer"><input type="checkbox" className="h-4 w-4 accent-teal-600" checked={st.sections[k] !== false} onChange={(e) => upd("sections", { ...st.sections, [k]: e.target.checked })} data-testid={`briefing-section-toggle-${k}`} />{l}</label>)}</div>
          </Box>
          <Box title="Testi del Briefing" hint="Descrizione, date, orari e programma arrivano dall'anagrafica dell'evento." testid="briefing-texts">
            {TEXTS.map(([k, l]) => <div key={k}><div className="text-xs text-slate-500 mb-1">{l}</div><textarea value={st[k] || ""} onChange={(e) => upd(k, e.target.value)} rows={2} className={ta} data-testid={`briefing-text-${k}`} /></div>)}
          </Box>
          <Box title="Organigramma" hint="Team e Team Leader arrivano da Staff e Volontari. Qui scegli i vice e se mostrare il telefono del Team Leader." testid="briefing-teams">
            {g.teams.length === 0 && <p className="text-sm text-slate-400">Nessun Team in questo evento.</p>}
            {g.teams.map((t) => (
              <div key={t.id} className="rounded-lg border border-slate-200 p-2 text-sm" data-testid={`briefing-team-${t.id}`}>
                <div className="flex items-center justify-between gap-2"><span className="font-semibold text-slate-900">{t.nome}</span>
                  <label className="flex items-center gap-1.5 text-xs text-slate-600 cursor-pointer"><input type="checkbox" className="h-4 w-4 accent-teal-600" checked={!!t.mostra_telefono} onChange={(e) => patch(`/teams/${t.id}`, { ...team(t), mostra_telefono: e.target.checked })} data-testid="briefing-team-phone" />Mostra telefono</label></div>
                <div className="flex flex-wrap items-center gap-1.5 mt-1.5">
                  {(t.vice_ids || []).map((pid) => { const p = g.people.find((x) => x.id === pid); return <button key={pid} type="button" onClick={() => patch(`/teams/${t.id}`, { ...team(t), vice_ids: t.vice_ids.filter((x) => x !== pid) })} className="rounded-full bg-slate-100 px-2 py-0.5 text-xs" title="Rimuovi vice">{p ? `${p.nome} ${p.cognome || ""}` : "?"} ×</button>; })}
                  <select value="" onChange={(e) => e.target.value && patch(`/teams/${t.id}`, { ...team(t), vice_ids: [...(t.vice_ids || []), e.target.value] })} className="h-7 rounded-md border border-slate-200 bg-white px-1.5 text-xs" data-testid="briefing-team-vice-add">
                    <option value="">+ Vice responsabile</option>{g.people.filter((p) => p.id !== t.responsabile_id && !(t.vice_ids || []).includes(p.id)).map((p) => <option key={p.id} value={p.id}>{p.cognome} {p.nome}</option>)}</select>
                </div>
              </div>
            ))}
          </Box>
          <Box title="Percorsi da includere" hint="I percorsi riservati a un Team non entrano nel Briefing generale." testid="briefing-maps">
            {g.maps.length === 0 && <p className="text-sm text-slate-400">Nessun percorso configurato nell'evento.</p>}
            {g.maps.map((m) => <label key={m.id} className="flex items-center gap-2 text-sm text-slate-700 cursor-pointer"><input type="checkbox" className="h-4 w-4 accent-teal-600" disabled={m.visibilita === "team"} checked={m.nel_briefing !== false && m.visibilita !== "team"} onChange={(e) => patch(`/maps/${m.id}`, { nel_briefing: e.target.checked })} data-testid={`briefing-map-toggle-${m.id}`} />{m.nome}{m.visibilita === "team" && <span className="text-xs text-slate-400">(solo Team)</span>}</label>)}
          </Box>
          <Box title="Informazioni operative" hint="Parcheggi, ritiro abbigliamento, punti di ritrovo, accessi, sicurezza…" testid="briefing-operative-box"><ItemList items={st.operative} onChange={(v) => upd("operative", v)} testid="briefing-operative" addLabel="Aggiungi informazione" /></Box>
          <Box title="Contatti utili" hint="I contatti dell'evento (telefono, email) sono aggiunti automaticamente." testid="briefing-contatti-box"><ItemList items={st.contatti} onChange={(v) => upd("contatti", v)} phone testid="briefing-contatti" addLabel="Aggiungi contatto" /></Box>
          <div className="sticky bottom-3"><Button onClick={save} disabled={!dirty} className="w-full bg-slate-900 hover:bg-slate-800 text-white font-semibold shadow-lg" data-testid="briefing-save"><Save className="w-4 h-4 mr-1.5" />{dirty ? "Salva e aggiorna anteprima" : "Tutto salvato"}</Button></div>
        </div>
        <div><div className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-2">Anteprima online</div><GeneralBriefingView d={g.data} /></div>
      </div>
    </div>
  );
}
