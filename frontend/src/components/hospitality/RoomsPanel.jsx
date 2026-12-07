import { useEffect, useState } from "react";
import api, { formatApiError } from "@/lib/api";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { StatusBadge } from "@/components/crm";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from "@/components/ui/dialog";
import { AlertTriangle, BedDouble, FileDown, FileSpreadsheet, RefreshCw, X } from "lucide-react";

const TIPO = { singola: "Singola", doppia: "Doppia", tripla: "Tripla", multipla: "Multipla" };
const err = (e) => toast.error(formatApiError(e.response?.data?.detail));
const itDate = (d) => (d ? d.slice(0, 10).split("-").reverse().join("/") : "");
export const nottiLabel = (n) => (n == null ? "" : n === 1 ? "1 notte" : `${n} notti`);
const sel = "h-9 rounded-md border border-slate-200 bg-white px-2 text-sm";
export const roomLabel = (r) => r.numero_camera ? `${r.struttura_nome} · Camera ${r.numero_camera}${r.tipo_camera ? ` – ${TIPO[r.tipo_camera] || r.tipo_camera}` : ""}` : `${r.struttura_nome} · ${r.etichetta} (senza numero)`;

function Unassigned({ list, rooms, onChanged }) {
  const assign = async (x, v) => {
    if (!v) return;
    try {
      if (v === "new") await api.post("/hospitality/rooms/new", { lodging_id: x.lodging_id });
      else await api.post("/hospitality/rooms/move", { lodging_id: x.lodging_id, target_lodging_id: rooms.find((r) => r.key === v).host_lodging_id });
      toast.success("Camera assegnata: date conservate"); onChanged();
    } catch (e) { err(e); }
  };
  return (
    <div className="rounded-xl border border-amber-200 bg-amber-50 p-4" data-testid="rooms-unassigned">
      <div className="flex items-center gap-1.5 font-semibold text-amber-900"><AlertTriangle className="w-4 h-4" />{list.length} pernottamenti senza camera identificata</div>
      <p className="mt-1 text-xs text-amber-800">Non sono conteggiati tra le camere: non è possibile sapere se queste persone condividono una camera. Indica per ciascuna la camera; nessun dato viene modificato automaticamente.</p>
      <div className="mt-2 divide-y divide-amber-100">{list.map((x) => (
        <div key={x.lodging_id} className="flex flex-wrap items-center gap-2 py-2 text-sm" data-testid={`room-unassigned-${x.lodging_id}`}>
          <span className="font-medium text-slate-800">{x.persona || "—"}</span>
          <span className="flex-1 min-w-[10rem] text-xs text-slate-600">{[x.struttura_nome, TIPO[x.tipo_camera], x.check_in && `${itDate(x.check_in)} – ${itDate(x.check_out) || "?"}`].filter(Boolean).join(" · ")}</span>
          <select className={`${sel} max-w-[240px]`} value="" onChange={(e) => assign(x, e.target.value)} aria-label="Assegna camera" data-testid={`room-unassigned-assign-${x.lodging_id}`}>
            <option value="">Assegna camera…</option><option value="new">Nuova camera distinta</option>
            {rooms.map((r) => <option key={r.key} value={r.key}>{roomLabel(r)}</option>)}</select>
        </div>))}</div>
    </div>
  );
}

function OccupantRow({ o, room, rooms, onChanged }) {
  const [ci, setCi] = useState(o.check_in || "");
  const [co, setCo] = useState(o.check_out || "");
  useEffect(() => { setCi(o.check_in || ""); setCo(o.check_out || ""); }, [o.check_in, o.check_out]);
  const ext = o.esterno ? o.cognome : undefined;
  const id = `${o.lodging_id}${ext ? `-${ext}` : ""}`;
  const save = async (a, b) => {
    if (a && b && b <= a) return toast.error("La data di partenza deve essere successiva alla data di arrivo");
    try { await api.put("/hospitality/rooms/dates", { lodging_id: o.lodging_id, ext_name: ext, check_in: a || null, check_out: b || null }); onChanged(); } catch (e) { err(e); }
  };
  const move = async (key) => {
    const t = rooms.find((r) => r.key === key);
    if (!t) return;
    try { await api.post("/hospitality/rooms/move", { lodging_id: o.lodging_id, target_lodging_id: t.host_lodging_id }); toast.success(`Spostato in ${roomLabel(t)}: date conservate`); onChanged(); } catch (e) { err(e); }
  };
  const remove = async () => {
    if (!window.confirm(`Rimuovere ${o.cognome} ${o.nome} dalla camera? L'anagrafica e le altre assegnazioni restano invariate.`)) return;
    try { await api.post("/hospitality/rooms/unlink", { lodging_id: o.lodging_id, ext_name: ext }); toast.success("Occupante rimosso dalla camera"); onChanged(); } catch (e) { err(e); }
  };
  return (
    <div className="grid grid-cols-2 md:grid-cols-[minmax(0,1.4fr)_150px_150px_70px_minmax(0,1fr)] items-center gap-2 border-t border-slate-100 py-2 text-sm" data-testid={`room-occ-${id}`}>
      <div className="col-span-2 md:col-span-1 font-medium text-slate-800 break-words">{`${o.cognome} ${o.nome}`.trim()}{o.esterno && <span className="ml-1 text-xs font-normal text-slate-400">(esterno)</span>}
        {o.date_mancanti && <span className="ml-2"><StatusBadge color="orange" data-testid={`room-occ-missing-${id}`}>Date da completare</StatusBadge></span>}</div>
      <label className="text-xs text-slate-500">Arrivo<Input type="date" value={ci} onChange={(e) => { setCi(e.target.value); save(e.target.value, co); }} className="h-9" data-testid={`room-occ-in-${id}`} /></label>
      <label className="text-xs text-slate-500">Partenza<Input type="date" value={co} min={ci || undefined} onChange={(e) => { setCo(e.target.value); save(ci, e.target.value); }} className="h-9" data-testid={`room-occ-out-${id}`} /></label>
      <div className="text-slate-700" data-testid={`room-occ-nights-${id}`}>{nottiLabel(o.notti) || "—"}</div>
      <div className="flex items-center gap-1.5 justify-end">
        {!o.esterno && rooms.length > 1 && <select className={`${sel} max-w-[150px]`} value="" onChange={(e) => move(e.target.value)} aria-label="Sposta in un'altra camera" data-testid={`room-occ-move-${id}`}>
          <option value="">Sposta in…</option>{rooms.filter((r) => r.key !== room.key).map((r) => <option key={r.key} value={r.key}>{roomLabel(r)}</option>)}</select>}
        <Button variant="ghost" size="icon" className="h-8 w-8 text-slate-400 hover:text-red-500" onClick={remove} title="Rimuovi dalla camera" data-testid={`room-occ-remove-${id}`}><X className="w-4 h-4" /></Button>
      </div>
    </div>
  );
}

function Capacity({ room, onChanged }) {
  const [v, setV] = useState(room.posti_letto || "");
  useEffect(() => setV(room.posti_letto || ""), [room.posti_letto]);
  const save = async () => {
    const n = v === "" ? null : Number(v);
    if (n === (room.posti_letto || null)) return;
    try { await api.put("/hospitality/rooms/capacity", { lodging_id: room.host_lodging_id, posti_letto: n }); onChanged(); } catch (e) { err(e); }
  };
  return <label className="flex items-center gap-1.5 text-xs text-slate-500">Posti letto
    <Input type="number" min="1" max="100" value={v} onChange={(e) => setV(e.target.value)} onBlur={save} onKeyDown={(e) => e.key === "Enter" && e.target.blur()} className="h-8 w-20" data-testid="room-capacity-input" /></label>;
}

export function RoomsPanel({ rooms = [], unassigned = [], persons = [], onChanged, eventId }) {
  const download = async (format) => {
    try {
      const { data } = await api.get(`/events/${eventId}/hospitality/export`, { params: { format }, responseType: "blob" });
      const a = document.createElement("a"); a.href = URL.createObjectURL(data); a.download = `ospitalita.${format}`; a.click(); URL.revokeObjectURL(a.href);
    } catch { toast.error("Esportazione non riuscita"); }
  };
  const add = async (room, pid) => {
    if (!pid) return;
    try { await api.post("/hospitality/rooms/add", { host_lodging_id: room.host_lodging_id, persona_id: pid }); toast.success("Occupante aggiunto: assegnazione creata nella sua scheda"); onChanged(); } catch (e) { err(e); }
  };
  if (!rooms.length && !unassigned.length) return <div className="bg-white border border-slate-200 rounded-xl p-8 text-center text-slate-500" data-testid="rooms-empty">Nessuna camera. Assegna un pernottamento con struttura e numero camera per gestire qui gli occupanti.</div>;
  return (
    <div className="space-y-4" data-testid="rooms-panel">
      <div className="flex flex-wrap justify-end gap-2">
        <Button variant="outline" size="sm" onClick={() => download("xlsx")} data-testid="hosp-export-xlsx"><FileSpreadsheet className="w-4 h-4 mr-1.5" />Esporta Excel</Button>
        <Button variant="outline" size="sm" onClick={() => download("pdf")} data-testid="hosp-export-pdf"><FileDown className="w-4 h-4 mr-1.5" />Stampa PDF</Button>
      </div>
      {unassigned.length > 0 && <Unassigned list={unassigned} rooms={rooms} onChanged={onChanged} />}
      {rooms.map((r) => {
        const inRoom = new Set(r.occupanti.map((o) => o.persona_id));
        return (
          <div key={r.key} className="bg-white border border-slate-200 rounded-xl shadow-sm p-4" data-testid={`room-${r.key}`}>
            <div className="flex flex-wrap items-center gap-2 mb-1">
              <BedDouble className="w-4 h-4 text-tiffany-active" /><span className="font-semibold text-slate-900" data-testid="room-title">{roomLabel(r)}</span>
              <StatusBadge color="gray">{r.occupanti.length} occupanti{r.capienza ? ` · ${r.capienza} posti letto` : ""}</StatusBadge>
              {r.tipo_camera === "multipla" && <Capacity room={r} onChanged={onChanged} />}
              {r.tipo_camera === "multipla" && !r.capienza && <StatusBadge color="orange" data-testid="room-capacity-missing">Posti letto da indicare</StatusBadge>}
              {r.notti_oltre_capienza.length > 0 && <StatusBadge color="red" data-testid="room-overbooked">Capienza superata</StatusBadge>}
              {r.date_mancanti && <StatusBadge color="orange" data-testid="room-incomplete">Date da completare</StatusBadge>}
            </div>
            {r.notti_oltre_capienza.length > 0 && <p className="flex items-start gap-1.5 text-xs text-red-600" data-testid="room-overbooked-detail"><AlertTriangle className="w-3.5 h-3.5 mt-0.5 shrink-0" />Più di {r.capienza} persone presenti nelle notti del {r.notti_oltre_capienza.map(itDate).join(", ")}.</p>}
            {r.date_mancanti && <p className="text-xs text-amber-700">Mancano le date di uno o più occupanti: la disponibilità della camera non può ancora essere verificata completamente.</p>}
            {r.tipo_discordante && <p className="text-xs text-amber-700">Gli occupanti riportano tipologie di camera diverse: verifica la tipologia.</p>}
            <div className="mt-2">{r.occupanti.map((o) => <OccupantRow key={`${o.lodging_id}-${o.persona_id || o.cognome}`} o={o} room={r} rooms={rooms} onChanged={onChanged} />)}</div>
            <select className={`${sel} mt-2 w-full sm:w-72`} value="" onChange={(e) => add(r, e.target.value)} data-testid="room-add-occupant">
              <option value="">+ Aggiungi occupante…</option>
              {persons.filter((p) => !inRoom.has(p.persona_id)).map((p) => <option key={p.persona_id} value={p.persona_id}>{`${p.cognome || ""} ${p.nome || ""}`.trim()}</option>)}
            </select>
          </div>
        );
      })}
    </div>
  );
}

export function SyncBanner({ eventId, version, onDone }) {
  const [d, setD] = useState(null);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (eventId) api.get(`/events/${eventId}/hospitality/sync-preview`).then((r) => setD(r.data)).catch(() => setD(null)); }, [eventId, version]);
  if (!d || (!d.da_sincronizzare.length && !d.discordanti.length)) return null;
  const apply = async () => {
    setBusy(true);
    try { const { data } = await api.post(`/events/${eventId}/hospitality/sync-apply`, { confirm: true }); toast.success(`${data.sincronizzate} assegnazioni sincronizzate`); setOpen(false); onDone(); } catch (e) { err(e); } finally { setBusy(false); }
  };
  return (
    <>
      <div className="mb-4 flex flex-col sm:flex-row sm:items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900" data-testid="hosp-sync-banner">
        <RefreshCw className="w-5 h-5 shrink-0" />
        <span className="flex-1">{d.da_sincronizzare.length} occupanti di camera senza la corrispondente assegnazione nella propria scheda{d.discordanti.length ? ` · ${d.discordanti.length} situazioni discordanti da verificare` : ""}.</span>
        <Button variant="outline" onClick={() => setOpen(true)} data-testid="hosp-sync-open">Vedi riepilogo</Button>
      </div>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="w-[95vw] max-w-2xl max-h-[90vh] overflow-y-auto" data-testid="hosp-sync-dialog">
          <DialogHeader><DialogTitle className="font-display">Assegnazioni da sincronizzare</DialogTitle>
            <DialogDescription>Nessun dato esistente viene sovrascritto e nessuna data viene inventata: le date mancanti restano da completare.</DialogDescription></DialogHeader>
          {d.da_sincronizzare.length > 0 && <div className="rounded-lg border border-slate-200 divide-y text-sm" data-testid="hosp-sync-list">
            {d.da_sincronizzare.map((x) => <div key={x.key} className="px-3 py-2"><b className="font-semibold">{x.persona}</b> → {x.camera}
              <div className="text-xs text-slate-500">{x.azione}{x.check_in ? ` · ${itDate(x.check_in)} – ${itDate(x.check_out)}` : ""} · indicato nella scheda di {x.indicato_da}</div></div>)}</div>}
          {d.discordanti.length > 0 && <div data-testid="hosp-sync-conflicts"><div className="mb-1 text-xs font-semibold uppercase tracking-wider text-red-600">Discordanti: non vengono modificati</div>
            <div className="rounded-lg border border-red-200 bg-red-50 divide-y divide-red-100 text-sm">{d.discordanti.map((x, i) => <div key={i} className="px-3 py-2">{x.persona && <b className="font-semibold">{x.persona} → </b>}{x.camera}<div className="text-xs text-red-700">{x.motivo}</div></div>)}</div></div>}
          <DialogFooter className="gap-2"><Button variant="outline" onClick={() => setOpen(false)}>Chiudi</Button>
            <Button disabled={busy || !d.da_sincronizzare.length} onClick={apply} className="bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" data-testid="hosp-sync-apply">Sincronizza {d.da_sincronizzare.length} assegnazioni</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
