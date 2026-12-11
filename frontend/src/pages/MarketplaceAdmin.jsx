import { useCallback, useEffect, useState } from "react";
import api, { formatApiError } from "@/lib/api";
import { PageHeader, SectionCard } from "@/components/crm";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { IscrittiAdminPanel } from "@/components/iscritti/IscrittiAdminPanel";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { toast } from "sonner";
import { Plus, Bell, Download, Send, ShieldCheck, RefreshCw, CheckCircle2, XCircle } from "lucide-react";
import { MKT_ICONS, PRICE_TYPES, STATUS, ServiceIcon, priceLabel } from "@/lib/marketplace";
import { PressAdminPanel } from "@/components/press/PressAdminPanel";
import { YouTubeTutorial, youtubeId } from "@/components/marketplace/YouTubeTutorial";
import { MarketplaceInterests } from "@/components/MarketplaceInterests";

const err = (e) => toast.error(formatApiError(e.response?.data?.detail));
const EMPTY = { name: "", description: "", icon: "Package", image: null, category: "Altro", price: null, price_type: "one_time", usage_unit: "", usage_limits: "", terms: "", status: "coming_soon", visible: true, purchasable: false, tech_ready: false, billing_method: "stripe", scope: "org", sort: 100, video_url: "", video_title: "", stripe_price_id: "" };
const d = (s) => (s ? new Date(s).toLocaleDateString("it-IT") : "—");
const Sel = ({ value, onChange, opts, testid, className = "" }) => <select value={value} onChange={(e) => onChange(e.target.value)} data-testid={testid} className={`w-full h-10 rounded-md border border-slate-200 px-2 text-sm ${className}`}>{Object.entries(opts).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>;
const Chk = ({ label, value, onChange, testid }) => <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={!!value} onChange={(e) => onChange(e.target.checked)} data-testid={testid} />{label}</label>;

const LABELS = { name: "Nome", price: "Prezzo", price_type: "Tipo di prezzo", status: "Stato commerciale", scope: "Ambito", billing_method: "Addebito", sort: "Ordine", usage_unit: "Unità di consumo", video_url: "URL video YouTube", image: "Immagine", purchasable: "Acquisto abilitato", stripe_price_id: "Price ID Stripe" };
// Errori di validazione dell'API → { campo: messaggio } (400 {field,message} o 422 Pydantic).
const fieldErrors = (detail) => {
  if (detail?.field) return { [detail.field]: detail.message };
  if (Array.isArray(detail)) return Object.fromEntries(detail.map((x) => { const k = x.loc?.[x.loc.length - 1]; return [k, `${LABELS[k] || k}: valore non valido (${x.msg})`]; }));
  return null;
};
const FieldError = ({ errors, k }) => (errors[k] ? <span className="block text-red-600 mt-1" data-testid={`mkt-admin-error-${k}`}>{errors[k]}</span> : null);
const bad = (errors, k) => (errors[k] ? "border-red-500 ring-1 ring-red-500" : "");

const CYCLES = [["semester", "Semestrale", 6], ["yearly", "Annuale", 12]];

// Event Planner: prezzo mensile di riferimento, totali calcolati (×6 / ×12), modalità abilitate. Price Stripe creati/riusati per ciclo al primo acquisto.
function PlannerPricing({ f, set }) {
  const m = f.price === "" || f.price == null ? null : f.price_type === "yearly" ? Number(f.price) / 12 : Number(f.price);
  const on = f.billing_cycles?.length ? f.billing_cycles : ["semester", "yearly"];
  const toggle = (k) => set("billing_cycles")(on.includes(k) ? on.filter((x) => x !== k) : [...on, k]);
  return (
    <div className="sm:col-span-2 rounded-lg bg-slate-50 p-3 space-y-2" data-testid="mkt-admin-planner-pricing">
      <label className="block">Prezzo mensile € (abbonamento per organizzazione)<Input type="number" step="0.01" min={0} value={m ?? ""} onChange={(e) => { set("price_type")("monthly"); set("price")(e.target.value); }} data-testid="mkt-admin-price" /></label>
      <div className="flex flex-wrap gap-4">{CYCLES.map(([k, l, n]) => (
        <label key={k} className="flex items-center gap-2"><input type="checkbox" checked={on.includes(k)} onChange={() => toggle(k)} data-testid={`mkt-admin-cycle-${k}`} />{l}: <b>{m == null ? "—" : `${(m * n).toLocaleString("it-IT", { minimumFractionDigits: 2 })} €`}</b> ogni {n} mesi</label>))}</div>
      <p className="text-xs text-slate-500">Stesso prezzo mensile per entrambe le modalità, senza sconti. I prezzi Stripe ricorrenti (6 mesi e 12 mesi) vengono riusati se identici o creati al primo acquisto; gli abbonamenti già attivi non cambiano.</p>
    </div>
  );
}

function StripeBox({ f, set, svc, mode, errors }) {
  const [busy, setBusy] = useState(false);
  const [info, setInfo] = useState(svc?.stripe || null);
  const sync = async () => {
    setBusy(true);
    try { const { data } = await api.post(`/platform/marketplace/services/${svc.id}/stripe-sync`); setInfo(data); set("stripe_price_id")(data.price_id); toast.success("Prodotto e prezzo Stripe aggiornati"); }
    catch (e) { err(e); }
    setBusy(false);
  };
  return (
    <div className="sm:col-span-2 rounded-lg border border-slate-200 p-3 space-y-2" data-testid="mkt-admin-stripe">
      <div className="font-semibold text-slate-700">Stripe ({mode === "live" ? "LIVE" : "TEST"})</div>
      <label className="block">Price ID Stripe (opzionale: se vuoto viene creato in automatico al primo acquisto)<Input value={f.stripe_price_id || ""} onChange={(e) => set("stripe_price_id")(e.target.value.trim())} placeholder="price_..." disabled={f.billing_method === "plan_addon" || f.price_type === "per_event"} className={bad(errors, "stripe_price_id")} data-testid="mkt-admin-stripe-price" /><FieldError errors={errors} k="stripe_price_id" /></label>
      {info?.price_id && <div className="text-slate-500" data-testid="mkt-admin-stripe-info">Prodotto {info.product_id} · Prezzo {info.price_id} · {(info.amount_cents / 100).toFixed(2)} € {info.interval ? `/ ${info.interval === "month" ? "mese" : "anno"}` : "una tantum"} · {info.source === "manual" ? "inserito manualmente" : "creato da CRMEvent"}</div>}
      {svc?.id && <Button type="button" size="sm" variant="outline" disabled={busy} onClick={sync} data-testid="mkt-admin-stripe-sync"><RefreshCw className="w-3.5 h-3.5 mr-1" />{busy ? "Sincronizzazione..." : "Crea/aggiorna su Stripe"}</Button>}
      <p className="text-slate-400">Salva prima il prezzo. Se cambi prezzo o modalità, CRMEvent crea un nuovo prezzo Stripe: gli abbonamenti già attivi mantengono il prezzo originale.</p>
    </div>
  );
}

function VideoBox({ f, set, errors }) {
  const id = youtubeId(f.video_url);
  return (
    <div className="sm:col-span-2 rounded-lg border border-slate-200 p-3 space-y-2" data-testid="mkt-admin-video">
      <div className="font-semibold text-slate-700">Video tutorial YouTube (opzionale)</div>
      <label className="block">URL video YouTube<Input value={f.video_url || ""} onChange={(e) => set("video_url")(e.target.value)} placeholder="https://www.youtube.com/watch?v=... · youtu.be/... · /shorts/..." className={bad(errors, "video_url")} data-testid="mkt-admin-video-url" /><FieldError errors={errors} k="video_url" /></label>
      <label className="block">Titolo video<Input value={f.video_title || ""} onChange={(e) => set("video_title")(e.target.value)} data-testid="mkt-admin-video-title" /></label>
      {f.video_url && !id && <p className="text-red-600" data-testid="mkt-admin-video-invalid">Link YouTube non riconosciuto</p>}
      {id && <div className="max-w-sm"><YouTubeTutorial id={id} title={f.video_title} heading="Anteprima" testid="mkt-admin-video-preview" /></div>}
      {f.video_url && <button type="button" className="text-red-600" onClick={() => { set("video_url")(""); set("video_title")(""); }} data-testid="mkt-admin-video-remove">Rimuovi video</button>}
    </div>
  );
}

function Editor({ svc, cats, mode, onClose, onSaved }) {
  const [f, setF] = useState({ ...EMPTY, ...svc, stripe_price_id: svc?.stripe?.price_id || "", video_url: svc?.video_url || "", video_title: svc?.video_title || "" });
  const [errors, setErrors] = useState({});
  const set = (k) => (v) => { setF((s) => ({ ...s, [k]: v })); setErrors((e) => ({ ...e, [k]: undefined })); };
  const fixed = f.price_type === "per_event" ? "Per evento (gestito dalla Control Room)" : f.billing_method === "plan_addon" ? "Annuale, rinnovo con il piano" : null;
  const img = (e) => { const file = e.target.files?.[0]; if (!file) return; if (file.size > 300000) { toast.error("Immagine max 300 KB"); return; } const r = new FileReader(); r.onload = () => set("image")(r.result); r.readAsDataURL(file); };
  const save = async () => {
    const body = { ...f, price: f.price === "" || f.price == null ? null : Number(f.price), sort: Number(f.sort) || 100 };
    ["id", "key", "created_at", "updated_at", "active_count", "interest_count", "purchasable_now", "brevo_attribute", "stripe", "stripe_prices", "video_id"].forEach((k) => delete body[k]);
    if (!body.name.trim()) { setErrors({ name: "Il nome del servizio è obbligatorio" }); return; }
    if (body.price != null && (Number.isNaN(body.price) || body.price < 0)) { setErrors({ price: "Inserisci un prezzo valido, uguale o maggiore di 0" }); return; }
    setErrors({});
    try { if (svc?.id) await api.put(`/platform/marketplace/services/${svc.id}`, body); else await api.post("/platform/marketplace/services", body); toast.success("Servizio salvato"); onSaved(); }
    catch (e) {
      const fe = fieldErrors(e.response?.data?.detail);
      if (!fe) return err(e);
      setErrors(fe);
      toast.error(`Controlla il campo evidenziato: ${Object.entries(fe).map(([k, m]) => `${LABELS[k] || k} – ${m}`).join("; ")}`);
    }
  };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl w-[calc(100vw-1.5rem)] max-h-[90dvh] overflow-y-auto" data-testid="mkt-admin-editor">
        <DialogTitle>{svc?.id ? "Modifica servizio" : "Nuovo servizio"}</DialogTitle>
        <div className="grid sm:grid-cols-2 gap-3 text-xs">
          <label className="sm:col-span-2">Nome<Input value={f.name} onChange={(e) => set("name")(e.target.value)} className={bad(errors, "name")} data-testid="mkt-admin-name" /><FieldError errors={errors} k="name" /></label>
          <label className="sm:col-span-2">Descrizione<Textarea rows={3} value={f.description} onChange={(e) => set("description")(e.target.value)} data-testid="mkt-admin-desc" /></label>
          <label>Categoria<Sel value={f.category} onChange={set("category")} opts={Object.fromEntries(cats.map((c) => [c, c]))} testid="mkt-admin-category" /></label>
          <label>Icona<Sel value={f.icon} onChange={set("icon")} opts={Object.fromEntries(Object.keys(MKT_ICONS).map((k) => [k, k]))} testid="mkt-admin-icon" /></label>
          <label>Immagine (opzionale, max 300 KB)<input type="file" accept="image/*" onChange={img} className="block text-xs mt-1" data-testid="mkt-admin-image" /><FieldError errors={errors} k="image" />{f.image && <button type="button" className="text-red-600 mt-1" onClick={() => set("image")(null)}>Rimuovi immagine</button>}</label>
          <label>Ambito<Sel value={f.scope} onChange={set("scope")} opts={{ org: "Organizzazione", event: "Singolo evento" }} className={bad(errors, "scope")} testid="mkt-admin-scope" /><FieldError errors={errors} k="scope" /></label>
          {f.key === "event-planner" ? <PlannerPricing f={f} set={set} /> : <>
          <label>Prezzo €<Input type="number" step="0.01" min={0} value={f.price ?? ""} disabled={f.price_type === "per_event"} onChange={(e) => set("price")(e.target.value)} className={bad(errors, "price")} data-testid="mkt-admin-price" /><FieldError errors={errors} k="price" /></label>
          <label>Tipo di prezzo{fixed ? <Input value={fixed} disabled data-testid="mkt-admin-price-type-fixed" /> : <Sel value={f.price_type} onChange={set("price_type")} opts={PRICE_TYPES} className={bad(errors, "price_type")} testid="mkt-admin-price-type" />}<FieldError errors={errors} k="price_type" /></label></>}
          {f.price_type === "usage" && <label>Unità di consumo<Input value={f.usage_unit || ""} onChange={(e) => set("usage_unit")(e.target.value)} placeholder="es. messaggio" className={bad(errors, "usage_unit")} data-testid="mkt-admin-usage-unit" /><FieldError errors={errors} k="usage_unit" /></label>}
          <label>Addebito{f.billing_method === "plan_addon" ? <Input value="Stripe · nell'abbonamento del piano annuale" disabled data-testid="mkt-admin-billing-fixed" /> : <Sel value={f.billing_method} onChange={set("billing_method")} opts={{ stripe: "Stripe" }} className={bad(errors, "billing_method")} testid="mkt-admin-billing" />}<FieldError errors={errors} k="billing_method" /></label>
          <label className="sm:col-span-2">Limiti di utilizzo<Input value={f.usage_limits || ""} onChange={(e) => set("usage_limits")(e.target.value)} data-testid="mkt-admin-limits" /></label>
          <label className="sm:col-span-2">Condizioni e durata<Input value={f.terms || ""} onChange={(e) => set("terms")(e.target.value)} data-testid="mkt-admin-terms" /></label>
          <label>Stato commerciale<Sel value={f.status} onChange={set("status")} opts={{ coming_soon: "Prossimamente", available: "Disponibile", suspended: "Sospeso" }} className={bad(errors, "status")} testid="mkt-admin-status" /><FieldError errors={errors} k="status" /></label>
          <label>Ordine<Input type="number" min={0} step={1} value={f.sort} onChange={(e) => set("sort")(e.target.value)} className={bad(errors, "sort")} data-testid="mkt-admin-sort" /><FieldError errors={errors} k="sort" /></label>
          {f.key !== "event-planner" && <StripeBox f={f} set={set} svc={svc} mode={mode} errors={errors} />}
          <VideoBox f={f} set={set} errors={errors} />
        </div>
        <div className="flex flex-wrap gap-4 rounded-lg bg-slate-50 p-3">
          <Chk label="Pubblicato (visibile)" value={f.visible} onChange={set("visible")} testid="mkt-admin-visible" />
          <Chk label="Modulo tecnicamente pronto" value={f.tech_ready} onChange={(v) => setF((s) => ({ ...s, tech_ready: v, purchasable: v ? s.purchasable : false }))} testid="mkt-admin-tech" />
          <Chk label="Acquisto abilitato" value={f.purchasable} onChange={set("purchasable")} testid="mkt-admin-purchasable" />
          <FieldError errors={errors} k="purchasable" />
        </div>
        <p className="text-xs text-slate-500">Un servizio è acquistabile solo se pubblicato, "Disponibile", tecnicamente pronto, con acquisto abilitato e prezzo configurato (0 € = attivazione gratuita senza Stripe). I servizi a consumo non sono acquistabili finché il sistema di addebito non è approvato.</p>
        <Button onClick={save} className="bg-[#0ABAB5] hover:bg-[#09A8A3] text-slate-900 font-semibold" data-testid="mkt-admin-save">Salva</Button>
      </DialogContent>
    </Dialog>
  );
}

const csvCell = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
const NSTATUS = { inviato: "Avvisato", errore: "Errore invio", brevo_non_configurato: "Brevo non configurato" };
const BSTATUS = { sincronizzato: "Sincronizzato", errore: "Errore" };

function BrevoTools() {
  const [busy, setBusy] = useState("");
  const [rep, setRep] = useState(null);
  const run = async (kind) => {
    setBusy(kind);
    try {
      const { data } = await api.post(`/platform/marketplace/brevo/${kind}`);
      if (kind === "verify") setRep(data);
      else toast[data.failed ? "warning" : "success"](`Contatti sincronizzati: ${data.synced}${data.failed ? ` · non riusciti: ${data.failed}` : ""}`);
    } catch (e) { err(e); }
    setBusy("");
  };
  return (
    <>
      <Button variant="outline" disabled={!!busy} onClick={() => run("verify")} data-testid="mkt-admin-brevo-verify"><ShieldCheck className="w-4 h-4 mr-1" />{busy === "verify" ? "Verifica..." : "Verifica attributi Brevo"}</Button>
      <Button variant="outline" disabled={!!busy} onClick={() => run("resync")} data-testid="mkt-admin-brevo-resync"><RefreshCw className="w-4 h-4 mr-1" />{busy === "resync" ? "Sincronizzazione..." : "Risincronizza"}</Button>
      {rep && (
        <Dialog open onOpenChange={(o) => !o && setRep(null)}>
          <DialogContent className="max-w-2xl w-[calc(100vw-1.5rem)] max-h-[90dvh] overflow-y-auto" data-testid="mkt-admin-brevo-report">
            <DialogTitle>Attributi Brevo del Marketplace</DialogTitle>
            <p className={`text-sm font-medium ${rep.all_ok ? "text-emerald-700" : "text-red-600"}`} data-testid="mkt-admin-brevo-allok">{rep.all_ok ? "Tutti gli attributi esistono su Brevo e sono filtrabili nei segmenti." : "Alcuni attributi mancano o hanno un tipo diverso."}</p>
            <p className="text-xs text-slate-500">In Brevo: Contatti → Segmenti → Crea segmento → filtro sull'attributo del servizio → "è vero".</p>
            <div className="divide-y divide-slate-100 rounded-xl border border-slate-200">
              {rep.attributes.map((a) => (
                <div key={a.attribute} className="flex items-center gap-3 px-3 py-2 text-sm" data-testid={`mkt-admin-brevo-attr-${a.attribute}`}>
                  {a.ok ? <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" /> : <XCircle className="w-4 h-4 text-red-500 shrink-0" />}
                  <div className="flex-1 min-w-0"><div className="font-mono text-xs">{a.attribute}</div><div className="text-xs text-slate-500">{a.service}</div></div>
                  <span className="text-xs text-slate-500">{a.exists ? a.type : "mancante"}</span>
                </div>
              ))}
            </div>
          </DialogContent>
        </Dialog>
      )}
    </>
  );
}

function Interests({ svc, onClose }) {
  const [rows, setRows] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => api.get(`/platform/marketplace/services/${svc.id}/interests`).then(({ data }) => setRows(data)).catch(err), [svc.id]);
  useEffect(() => { load(); }, [load]);
  const csv = () => {
    const lines = [["Organizzazione", "Richiesto da", "Email", "Data richiesta", "Stato avviso", "ID organizzazione", "Brevo"], ...rows.map((r) => [r.org_name, r.name, r.email, d(r.created_at), r.notified_at ? `Avvisato ${d(r.notified_at)}` : NSTATUS[r.notify_status] || "In attesa", r.org_id, BSTATUS[r.brevo_status] || "In attesa"])];
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["\ufeff" + lines.map((l) => l.map(csvCell).join(";")).join("\n")], { type: "text/csv;charset=utf-8" }));
    a.download = `interessati-${svc.key}.csv`; a.click();
  };
  const notify = async () => {
    setBusy(true);
    try { const { data } = await api.post(`/platform/marketplace/services/${svc.id}/interests/notify`); toast[data.failed ? "warning" : "success"](`Avvisi inviati: ${data.sent}${data.failed ? ` · non inviati: ${data.failed}` : ""}`); load(); }
    catch (e) { err(e); }
    setBusy(false);
  };
  const pending = (rows || []).filter((r) => !r.notified_at).length;
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-3xl w-[calc(100vw-1.5rem)] max-h-[90dvh] overflow-y-auto" data-testid="mkt-admin-interests">
        <DialogTitle>Interessati · {svc.name}</DialogTitle>
        <p className="text-xs text-slate-500">Quando il servizio passa a "Disponibile" gli interessati ricevono in automatico un'email tramite Brevo.</p>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" disabled={!rows?.length} onClick={csv} data-testid="mkt-admin-interests-csv"><Download className="w-4 h-4 mr-1" />Esporta CSV</Button>
          {svc.status === "available" && <Button size="sm" disabled={busy || !pending} onClick={notify} className="bg-[#0ABAB5] hover:bg-[#09A8A3] text-slate-900" data-testid="mkt-admin-interests-notify"><Send className="w-4 h-4 mr-1" />Invia avvisi in attesa ({pending})</Button>}
        </div>
        {!rows ? <p className="text-sm text-slate-400">Caricamento...</p> : !rows.length ? <p className="text-sm text-slate-500" data-testid="mkt-admin-interests-empty">Nessun interessato per ora.</p> : (
          <div className="overflow-x-auto rounded-xl border border-slate-200 table-scroll"><table className="w-full min-w-[620px] text-sm" data-testid="mkt-admin-interests-table">
            <thead className="bg-slate-50 text-xs text-slate-500"><tr>{["Organizzazione", "Richiesto da", "Email", "Data", "Avviso", "Brevo"].map((h) => <th key={h} className="px-3 py-2 text-left">{h}</th>)}</tr></thead>
            <tbody>{rows.map((r) => <tr key={r.id} className="border-t border-slate-100"><td className="px-3 py-2">{r.org_name}</td><td className="px-3 py-2">{r.name}</td><td className="px-3 py-2">{r.email}</td><td className="px-3 py-2">{d(r.created_at)}</td><td className="px-3 py-2">{r.notified_at ? `Avvisato ${d(r.notified_at)}` : NSTATUS[r.notify_status] || "In attesa"}</td><td className="px-3 py-2" title={r.brevo_error || ""}>{BSTATUS[r.brevo_status] || "In attesa"}</td></tr>)}</tbody>
          </table></div>
        )}
      </DialogContent>
    </Dialog>
  );
}

function Catalog() {
  const [data, setData] = useState(null);
  const [edit, setEdit] = useState(null);
  const [intr, setIntr] = useState(null);
  const load = useCallback(() => api.get("/platform/marketplace/services").then(({ data }) => setData(data)).catch(err), []);
  useEffect(() => { load(); }, [load]);
  if (!data) return <p className="text-sm text-slate-400">Caricamento...</p>;
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2">
        <Button onClick={() => setEdit({})} className="bg-[#0ABAB5] hover:bg-[#09A8A3] text-slate-900 font-semibold" data-testid="mkt-admin-new"><Plus className="w-4 h-4 mr-1" />Nuovo servizio</Button>
        <BrevoTools />
      </div>
      <div className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
        {data.services.map((s) => (
          <div key={s.id} className="flex flex-col sm:flex-row sm:items-center gap-3 p-3" data-testid={`mkt-admin-row-${s.key}`}>
            <ServiceIcon s={s} className="w-10 h-10" />
            <div className="flex-1 min-w-0"><div className="font-semibold">{s.name} <span className="text-xs text-slate-400">· {s.category}</span></div>
              <div className="text-xs text-slate-500">{STATUS[s.status]} · {s.visible ? "pubblicato" : "nascosto"} · {s.tech_ready ? "pronto" : "non pronto"} · {s.purchasable_now ? "acquistabile" : "non acquistabile"} · {priceLabel(s)} · {PRICE_TYPES[s.price_type]} · attivi {s.active_count}{s.brevo_attribute ? ` · Brevo ${s.brevo_attribute}` : ""}</div></div>
            <Button size="sm" variant="outline" onClick={() => setIntr(s)} data-testid={`mkt-admin-interests-${s.key}`}><Bell className="w-3.5 h-3.5 mr-1" />Organizzazioni interessate {s.interest_count || 0}</Button>
            <Button size="sm" variant="outline" onClick={() => setEdit(s)} data-testid={`mkt-admin-edit-${s.key}`}>Modifica</Button>
          </div>
        ))}
      </div>
      {intr && <Interests svc={intr} onClose={() => { setIntr(null); load(); }} />}
      {edit && <Editor svc={edit} cats={data.categories} mode={data.stripe_mode} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); load(); }} />}
    </div>
  );
}

const SOURCE = { stripe: "Stripe", free: "Gratuito", manual: "Manuale (Super Admin)", demo: "DEMO (0 €)" };

function GrantDialog({ onClose, onDone }) {
  const [orgs, setOrgs] = useState([]);
  const [svcs, setSvcs] = useState([]);
  const [f, setF] = useState({ org_id: "", service_id: "", event_id: "", note: "" });
  const [events, setEvents] = useState([]);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    api.get("/platform/marketplace/orgs").then(({ data }) => setOrgs(data)).catch(err);
    api.get("/platform/marketplace/services").then(({ data }) => setSvcs(data.services.filter((s) => s.scope === "org" || s.key === "control-room"))).catch(err);
  }, []);
  const isCR = svcs.find((s) => s.id === f.service_id)?.key === "control-room";
  useEffect(() => {
    setEvents([]);
    if (!isCR || !f.org_id) return;
    api.get(`/platform/addons/orgs/${f.org_id}`).then(({ data }) => setEvents(data.planner?.events || [])).catch(err);
  }, [isCR, f.org_id]);
  const save = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(`/platform/marketplace/services/${f.service_id}/grant`, { org_id: f.org_id, note: f.note, event_id: isCR ? f.event_id : null });
      toast.success(isCR ? `Control Room concessa gratuitamente su ${data.created} ${data.created === 1 ? "evento" : "eventi"}` : "Servizio attivato gratuitamente"); onDone();
    }
    catch (e) { err(e); setBusy(false); }
  };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-md w-[calc(100vw-1.5rem)]" data-testid="mkt-admin-grant">
        <DialogTitle>Attivazione gratuita</DialogTitle>
        <label className="text-xs">Organizzazione<Sel value={f.org_id} onChange={(v) => setF({ ...f, org_id: v })} opts={{ "": "Seleziona…", ...Object.fromEntries(orgs.map((o) => [o.id, o.nome])) }} testid="mkt-admin-grant-org" /></label>
        <label className="text-xs">Servizio<Sel value={f.service_id} onChange={(v) => setF({ ...f, service_id: v })} opts={{ "": "Seleziona…", ...Object.fromEntries(svcs.map((s) => [s.id, s.name])) }} testid="mkt-admin-grant-service" /></label>
        {isCR && <label className="text-xs">Evento<Sel value={f.event_id} onChange={(v) => setF({ ...f, event_id: v })} opts={{ "": f.org_id ? (events.length ? "Seleziona…" : "Nessun evento nell'organizzazione") : "Seleziona prima l'organizzazione", ...(events.length ? { all: "Tutti gli eventi attuali" } : {}), ...Object.fromEntries(events.map((e) => [e.id, e.nome])) }} testid="mkt-admin-grant-event" /></label>}
        <label className="text-xs">Nota (opzionale)<Input value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} data-testid="mkt-admin-grant-note" /></label>
        <p className="text-xs text-slate-500">Nessun addebito Stripe. Il servizio resta attivo finché non lo sospendi.</p>
        <Button disabled={busy || !f.org_id || !f.service_id || (isCR && !f.event_id)} onClick={save} className="bg-[#0ABAB5] hover:bg-[#09A8A3] text-slate-900 font-semibold" data-testid="mkt-admin-grant-save">Attiva gratuitamente</Button>
      </DialogContent>
    </Dialog>
  );
}

function Purchases() {
  const [rows, setRows] = useState(null);
  const [grant, setGrant] = useState(false);
  const load = useCallback(() => api.get("/platform/marketplace/purchases").then(({ data }) => setRows(data)).catch(err), []);
  useEffect(() => { load(); }, [load]);
  const setStatus = async (p, status) => { try { await api.put(`/platform/marketplace/purchases/${p.id}/status`, { status }); load(); } catch (e) { err(e); } };
  if (!rows) return <p className="text-sm text-slate-400">Caricamento...</p>;
  return (
    <div className="space-y-3">
      <Button onClick={() => setGrant(true)} className="bg-[#0ABAB5] hover:bg-[#09A8A3] text-slate-900 font-semibold" data-testid="mkt-admin-grant-open"><Plus className="w-4 h-4 mr-1" />Attiva gratuitamente per un'organizzazione</Button>
      {grant && <GrantDialog onClose={() => setGrant(false)} onDone={() => { setGrant(false); load(); }} />}
      {!rows.length ? <p className="text-sm text-slate-500" data-testid="mkt-admin-purchases-empty">Nessun acquisto registrato.</p> : (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white table-scroll"><table className="w-full min-w-[900px] text-sm" data-testid="mkt-admin-purchases">
      <thead className="bg-slate-50 text-xs text-slate-500"><tr>{["Organizzazione", "Servizio", "Stato", "Origine", "Prezzo", "Data", "Rinnovo / scadenza", "Pagamenti", ""].map((h) => <th key={h} className="px-3 py-2 text-left">{h}</th>)}</tr></thead>
      <tbody>{rows.map((p) => <tr key={p.id} className="border-t border-slate-100" data-testid={`mkt-admin-purchase-${p.id}`}><td className="px-3 py-2">{p.org_name}</td><td className="px-3 py-2">{p.service_name}</td><td className="px-3 py-2">{STATUS[p.status] || p.status}{p.cancel_at_period_end ? " · disdetto" : ""}{p.duplicate_of_active ? " · DOPPIO (verificare rimborso)" : ""}</td><td className="px-3 py-2">{SOURCE[p.source || "stripe"]}{p.note ? ` · ${p.note}` : ""}</td><td className="px-3 py-2">{priceLabel(p)}</td><td className="px-3 py-2">{d(p.activated_at || p.created_at)}</td><td className="px-3 py-2">{d(p.current_period_end)}</td>
        <td className="px-3 py-2 text-xs">{p.last_payment_error ? <span className="text-red-600" title={p.last_payment_error}>Fallito {d(p.last_payment_failed_at)}</span> : p.last_payment_at ? `Ultimo ${d(p.last_payment_at)}` : "—"}</td>
        <td className="px-3 py-2">{p.status === "active" ? <Button size="sm" variant="outline" onClick={() => setStatus(p, "suspended")}>Sospendi</Button> : p.status === "suspended" ? <Button size="sm" variant="outline" onClick={() => setStatus(p, "active")}>Riattiva</Button> : null}</td></tr>)}</tbody>
    </table></div>)}
    </div>
  );
}

export default function MarketplaceAdmin() {
  return (
    <div className="animate-fade-up space-y-4" data-testid="mkt-admin-page">
      <PageHeader title="Marketplace" subtitle="Catalogo dei servizi extra (non inclusi negli abbonamenti), pubblicazione, disponibilità tecnica e acquisti delle organizzazioni" />
      <Tabs defaultValue="catalog"><TabsList className="mb-4"><TabsTrigger value="catalog" data-testid="mkt-admin-tab-catalog">Catalogo</TabsTrigger><TabsTrigger value="purchases" data-testid="mkt-admin-tab-purchases">Acquisti</TabsTrigger><TabsTrigger value="interests" data-testid="mkt-admin-tab-interests">Interessi</TabsTrigger><TabsTrigger value="press" data-testid="mkt-admin-tab-press">Comunicati stampa</TabsTrigger><TabsTrigger value="iscritti" data-testid="mkt-admin-tab-iscritti">Elenco Iscritti</TabsTrigger></TabsList>
        <TabsContent value="catalog"><SectionCard title="Servizi"><Catalog /></SectionCard></TabsContent>
        <TabsContent value="purchases"><SectionCard title="Storico acquisti"><Purchases /></SectionCard></TabsContent>
        <TabsContent value="interests"><SectionCard title="Interessi Marketplace"><MarketplaceInterests /></SectionCard></TabsContent>
        <TabsContent value="press"><SectionCard title="Comunicati stampa · organizzazioni"><PressAdminPanel /></SectionCard></TabsContent>
        <TabsContent value="iscritti"><SectionCard title="Elenco Iscritti · organizzazioni"><IscrittiAdminPanel /></SectionCard></TabsContent>
      </Tabs>
    </div>
  );
}
