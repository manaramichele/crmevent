import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { formatApiError } from "@/lib/api";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { PageHeader, StatusBadge } from "@/components/crm";
import { Eye, Save, Send, Plus } from "lucide-react";
import { STATUS_COLOR, fmtDt, openPdf } from "@/components/contracts/pdf";

const err = (e) => toast.error(formatApiError(e.response?.data?.detail));
const card = "bg-white border border-slate-200 rounded-xl shadow-sm p-5";
const TPL = { draft: ["Bozza", "orange"], published: ["Pubblicata", "green"], superseded: ["Superata", "gray"] };
const TABS = [["nda", "Accordo di riservatezza (NDA)"], ["dpa", "DPA (art. 28 GDPR)"], ["fornitore", "Dati del Fornitore"], ["incidenti", "Registro incidenti"]];

function DocAdmin({ doc, settings, saveSettings }) {
  const [d, setD] = useState(null);
  const [f, setF] = useState(null);
  const [acc, setAcc] = useState(null);
  const [reacc, setReacc] = useState(true);
  const load = useCallback(async () => {
    const { data } = await api.get(`/platform/contracts/${doc}/templates`);
    setD(data);
    const dr = data.templates.find((t) => t.status === "draft");
    setF(dr ? { version: dr.version, title: dr.title, body: dr.body, note: dr.note || "" } : null);
    api.get(`/platform/contracts/${doc}/acceptances`).then((r) => setAcc(r.data));
  }, [doc]);
  useEffect(() => { load().catch(err); }, [load]);
  if (!d) return <p className="text-sm text-slate-400">Caricamento...</p>;
  const draft = d.templates.find((t) => t.status === "draft");
  const pub = d.templates.find((t) => t.status === "published");
  const enabled = settings[`${doc}_enabled`];
  const newDraft = () => { const [a, b = 0] = (pub?.version || "0.0").split(".").map(Number); setF({ version: pub ? `${a}.${b + 1}` : "1.0", title: pub?.title || d.default_title, body: pub?.body || "", note: "" }); };
  const save = async () => { try { await api.put(`/platform/contracts/${doc}/draft`, f); toast.success("Bozza salvata"); load(); } catch (e) { err(e); } };
  const publish = async () => {
    if (!window.confirm(`Pubblicare la versione ${draft.version}? La versione precedente resta nello storico e non viene modificata.`)) return;
    try { await api.post(`/platform/contracts/${doc}/publish`, { confirm: true, requires_reacceptance: reacc }); toast.success("Versione pubblicata"); load(); } catch (e) { err(e); }
  };
  return (
    <div className="space-y-4" data-testid={`contracts-admin-${doc}`}>
      <div className={`${card} flex flex-col sm:flex-row sm:items-center gap-3`}>
        <div className="flex-1"><div className="font-semibold text-slate-900">Funzionalità {enabled ? "attiva" : "disattivata"}</div>
          <p className="text-sm text-slate-500">{enabled ? "Gli organizzatori vedono la linguetta, le richieste di accettazione e la checkbox al checkout (solo se esiste una versione pubblicata)." : "Linguetta, richieste di accettazione e checkbox al checkout sono nascoste. Documenti e accettazioni già registrati restano conservati."}</p></div>
        <Button variant={enabled ? "outline" : "default"} onClick={() => window.confirm(enabled ? "Disattivare la funzionalità per tutti gli organizzatori?" : "Attivare la funzionalità per gli organizzatori?") && saveSettings({ ...settings, [`${doc}_enabled`]: !enabled })} data-testid={`contracts-toggle-${doc}`}>{enabled ? "Disattiva" : "Attiva"}</Button>
      </div>

      <div className={card}>
        <h3 className="font-semibold text-slate-900 mb-3">Versioni del modello</h3>
        {!d.templates.length && <p className="text-sm text-slate-500" data-testid="contracts-no-template">Nessun testo caricato. Crea una bozza e incolla il testo del documento.</p>}
        <div className="divide-y divide-slate-100">
          {d.templates.map((t) => (
            <div key={t.id} className="flex flex-wrap items-center gap-2 py-2 text-sm" data-testid={`contracts-version-${t.version}`}>
              <span className="font-medium">Versione {t.version}</span><StatusBadge color={TPL[t.status][1]}>{TPL[t.status][0]}</StatusBadge>
              <span className="flex-1 text-xs text-slate-500">{t.published_at ? `pubblicata il ${fmtDt(t.published_at)}` : `aggiornata il ${fmtDt(t.updated_at)}`}{t.status !== "draft" && t.requires_reacceptance ? " · richiede accettazione" : ""}</span>
              <Button size="sm" variant="outline" onClick={() => openPdf(`/platform/contracts/${doc}/templates/${t.id}/preview.pdf`)} data-testid={`contracts-preview-${t.version}`}><Eye className="w-3.5 h-3.5 mr-1" />Anteprima PDF</Button>
            </div>
          ))}
        </div>
        {!f && <Button className="mt-3" variant="outline" onClick={newDraft} data-testid="contracts-new-draft"><Plus className="w-4 h-4 mr-1.5" />Nuova versione in bozza</Button>}
      </div>

      {f && (
        <div className={`${card} space-y-3`} data-testid="contracts-editor">
          <h3 className="font-semibold text-slate-900">Bozza in modifica</h3>
          <div className="grid sm:grid-cols-[120px_1fr] gap-3">
            <div className="space-y-1.5"><Label>Versione</Label><Input value={f.version} onChange={(e) => setF({ ...f, version: e.target.value })} data-testid="contracts-draft-version" /></div>
            <div className="space-y-1.5"><Label>Titolo</Label><Input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} data-testid="contracts-draft-title" /></div>
          </div>
          <div className="space-y-1.5"><Label>Testo</Label>
            <Textarea rows={22} value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} className="font-mono text-xs" data-testid="contracts-draft-body" />
            <p className="text-xs text-slate-500">Formato: «# » titolo, «## » sottotitolo, «- » voce di elenco, «Articolo N – …» intestazione di articolo. I campi tra parentesi quadre (es. [ORGANIZZATORE_RAGIONE_SOCIALE]) sono compilati automaticamente.</p></div>
          <div className="space-y-1.5"><Label>Nota interna</Label><Input value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} data-testid="contracts-draft-note" /></div>
          <div className="flex flex-wrap items-center gap-2">
            <Button onClick={save} className="bg-slate-900 hover:bg-slate-800 text-white" data-testid="contracts-draft-save"><Save className="w-4 h-4 mr-1.5" />Salva bozza</Button>
            {draft && <>
              {pub && <label className="flex items-center gap-2 text-sm text-slate-700"><input type="checkbox" checked={reacc} onChange={(e) => setReacc(e.target.checked)} className="accent-[#0ABAB5]" data-testid="contracts-require-reacceptance" />Richiedi una nuova accettazione alle organizzazioni</label>}
              <Button onClick={publish} className="bg-tiffany hover:bg-tiffany-hover text-slate-900 font-semibold" data-testid="contracts-publish"><Send className="w-4 h-4 mr-1.5" />Pubblica versione {draft.version}</Button>
            </>}
          </div>
        </div>
      )}

      {acc && pub && (
        <div className={card} data-testid="contracts-acceptances">
          <h3 className="font-semibold text-slate-900 mb-1">Accettazioni · versione {pub.version}</h3>
          <p className="text-sm text-slate-500 mb-3">Accettati {acc.counts.accettato || 0} · Da accettare {acc.counts.da_accettare || 0} · Bozza {acc.counts.bozza || 0} · Archiviati {acc.counts.archiviato || 0}</p>
          <div className="overflow-x-auto table-scroll"><table className="w-full text-sm"><thead><tr className="text-left text-xs uppercase text-slate-400"><th className="py-2 pr-3">Organizzazione</th><th className="pr-3">Stato</th><th className="pr-3">Identificativo</th><th className="pr-3">Accettazione</th><th>Utente</th></tr></thead>
            <tbody>{acc.rows.map((x) => (
              <tr key={x.org_id} className="border-t border-slate-100" data-testid={`contracts-acc-${x.org_id}`}>
                <td className="py-2 pr-3"><Link to={`/piattaforma/org/${x.org_id}`} className="font-medium text-slate-800 hover:underline">{x.org_name}</Link></td>
                <td className="pr-3"><StatusBadge color={STATUS_COLOR[x.status]}>{x.status_label}</StatusBadge></td>
                <td className="pr-3 whitespace-nowrap">{x.number || "—"}</td><td className="pr-3 whitespace-nowrap">{fmtDt(x.accepted_at)}</td><td>{x.user_name || "—"}</td>
              </tr>))}</tbody></table></div>
        </div>
      )}
    </div>
  );
}

const FF = [["nominativo", "Nominativo o ragione sociale"], ["partita_iva", "Partita IVA"], ["codice_fiscale", "Codice fiscale"], ["indirizzo", "Indirizzo"], ["cap", "CAP"], ["comune", "Comune"], ["provincia", "Provincia"], ["nazione", "Nazione"], ["email", "Email"], ["pec", "PEC (facoltativa)"]];

function Fornitore() {
  const [f, setF] = useState(null);
  useEffect(() => { api.get("/platform/contracts/fornitore").then(({ data }) => setF(data)).catch(err); }, []);
  if (!f) return <p className="text-sm text-slate-400">Caricamento...</p>;
  const save = async () => { try { const { data } = await api.put("/platform/contracts/fornitore", f); setF(data); toast.success("Dati del Fornitore salvati"); } catch (e) { err(e); } };
  return (
    <div className={`${card} max-w-3xl space-y-4`} data-testid="fornitore-form">
      <p className="text-sm text-slate-600">Anagrafica centralizzata del proprietario di CRMEvent, usata nei documenti contrattuali. I documenti già accettati non vengono modificati. Le pagine legali pubblicate non vengono aggiornate automaticamente.</p>
      <div className="flex items-center gap-2"><StatusBadge color={f.ready ? "green" : "orange"} data-testid="fornitore-state">{f.ready ? "Completi e verificati" : "Da completare o verificare"}</StatusBadge>
        {f.missing.length > 0 && <span className="text-xs text-amber-700">Mancano: {f.missing.join(", ")}</span>}</div>
      <div className="grid sm:grid-cols-2 gap-4">
        {FF.map(([k, l]) => <div key={k} className="space-y-1.5"><Label>{l}</Label><Input value={f[k] || ""} onChange={(e) => setF({ ...f, [k]: e.target.value })} data-testid={`fornitore-${k}`} /></div>)}
      </div>
      <label className="flex items-start gap-2 text-sm text-slate-800"><input type="checkbox" checked={!!f.verified} onChange={(e) => setF({ ...f, verified: e.target.checked })} className="mt-0.5 accent-[#0ABAB5]" data-testid="fornitore-verified" />
        <span>Ho verificato questi dati: possono essere usati nei documenti definitivi. Finché non sono verificati nessun documento definitivo può essere generato.</span></label>
      <Button onClick={save} className="bg-slate-900 hover:bg-slate-800 text-white" data-testid="fornitore-save"><Save className="w-4 h-4 mr-1.5" />Salva</Button>
    </div>
  );
}

const EMPTY = { titolo: "", descrizione: "", data_rilevazione: new Date().toISOString().slice(0, 10), gravita: "media", stato: "aperto", org_ids: [], azioni: "", comunicazioni: "" };
const sel = "h-10 w-full rounded-md border border-slate-200 bg-white px-3 text-sm";

function Incidents() {
  const [rows, setRows] = useState(null);
  const [orgs, setOrgs] = useState([]);
  const [f, setF] = useState(null);
  const load = () => api.get("/platform/security-incidents").then(({ data }) => setRows(data)).catch(err);
  useEffect(() => { load(); api.get("/platform/organizations").then(({ data }) => setOrgs(data.organizations || data || [])).catch(() => {}); }, []);
  const save = async () => {
    try { if (f.id) await api.put(`/platform/security-incidents/${f.id}`, f); else await api.post("/platform/security-incidents", f); toast.success("Registro aggiornato"); setF(null); load(); } catch (e) { err(e); }
  };
  if (!rows) return <p className="text-sm text-slate-400">Caricamento...</p>;
  const name = (id) => orgs.find((o) => o.id === id)?.nome || id;
  return (
    <div className="space-y-4 max-w-4xl" data-testid="incidents">
      <div className={card}>
        <p className="text-sm text-slate-600 mb-3">Registro interno riservato degli incidenti di sicurezza e delle violazioni della riservatezza. Le comunicazioni agli organizzatori restano manuali: nessuna notifica viene inviata automaticamente.</p>
        {!f && <Button onClick={() => setF({ ...EMPTY })} variant="outline" data-testid="incident-new"><Plus className="w-4 h-4 mr-1.5" />Registra incidente</Button>}
        {f && (
          <div className="space-y-3" data-testid="incident-form">
            <div className="grid sm:grid-cols-2 gap-3">
              <div className="space-y-1.5 sm:col-span-2"><Label>Titolo</Label><Input value={f.titolo} onChange={(e) => setF({ ...f, titolo: e.target.value })} data-testid="incident-titolo" /></div>
              <div className="space-y-1.5"><Label>Data di rilevazione</Label><Input type="date" value={f.data_rilevazione.slice(0, 10)} onChange={(e) => setF({ ...f, data_rilevazione: e.target.value })} data-testid="incident-data" /></div>
              <div className="space-y-1.5"><Label>Gravità</Label><select className={sel} value={f.gravita} onChange={(e) => setF({ ...f, gravita: e.target.value })} data-testid="incident-gravita">{["bassa", "media", "alta", "critica"].map((x) => <option key={x}>{x}</option>)}</select></div>
              <div className="space-y-1.5"><Label>Stato</Label><select className={sel} value={f.stato} onChange={(e) => setF({ ...f, stato: e.target.value })} data-testid="incident-stato"><option value="aperto">Aperto</option><option value="in_verifica">In verifica</option><option value="chiuso">Chiuso</option></select></div>
              <div className="space-y-1.5"><Label>Organizzazioni coinvolte</Label><select multiple className={`${sel} h-24`} value={f.org_ids} onChange={(e) => setF({ ...f, org_ids: [...e.target.selectedOptions].map((o) => o.value) })} data-testid="incident-orgs">{orgs.map((o) => <option key={o.id} value={o.id}>{o.nome}</option>)}</select></div>
            </div>
            {[["descrizione", "Descrizione"], ["azioni", "Azioni intraprese"], ["comunicazioni", "Comunicazioni effettuate"]].map(([k, l]) => <div key={k} className="space-y-1.5"><Label>{l}</Label><Textarea rows={3} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} data-testid={`incident-${k}`} /></div>)}
            <div className="flex gap-2"><Button onClick={save} className="bg-slate-900 hover:bg-slate-800 text-white" data-testid="incident-save">Salva</Button><Button variant="outline" onClick={() => setF(null)}>Annulla</Button></div>
          </div>
        )}
      </div>
      {rows.map((x) => (
        <button key={x.id} type="button" onClick={() => setF({ ...EMPTY, ...x })} className={`${card} block w-full text-left hover:border-slate-300`} data-testid={`incident-${x.id}`}>
          <div className="flex flex-wrap items-center gap-2"><span className="font-semibold text-slate-900">{x.titolo}</span>
            <StatusBadge color={x.stato === "chiuso" ? "green" : "orange"}>{x.stato.replace("_", " ")}</StatusBadge><StatusBadge color={["alta", "critica"].includes(x.gravita) ? "red" : "gray"}>{x.gravita}</StatusBadge></div>
          <div className="mt-1 text-xs text-slate-500">{x.data_rilevazione.slice(0, 10)} · {x.org_ids.length ? x.org_ids.map(name).join(", ") : "nessuna organizzazione indicata"}</div>
        </button>
      ))}
      {!rows.length && <p className="text-sm text-slate-500" data-testid="incidents-empty">Nessun incidente registrato.</p>}
    </div>
  );
}

export default function PlatformContracts() {
  const [tab, setTab] = useState("nda");
  const [settings, setSettings] = useState(null);
  useEffect(() => { api.get("/platform/contracts/settings").then(({ data }) => setSettings(data)).catch(err); }, []);
  const saveSettings = async (s) => { try { const { data } = await api.put("/platform/contracts/settings", s); setSettings(data); toast.success("Impostazione salvata"); } catch (e) { err(e); } };
  return (
    <div className="animate-fade-up" data-testid="platform-contracts">
      <PageHeader title="Documenti contrattuali" subtitle="Modelli, versioni e accettazioni degli accordi con le organizzazioni" />
      <div role="tablist" className="grid grid-cols-2 sm:inline-flex max-w-full rounded-lg bg-slate-100 p-1 gap-1 mb-6">
        {TABS.map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)} data-testid={`contracts-tab-${k}`}
          className={`min-h-8 px-3.5 rounded-md text-sm font-medium transition-[background-color,color] ${tab === k ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-800"}`}>{l}</button>)}
      </div>
      {settings && (tab === "nda" || tab === "dpa") && <DocAdmin key={tab} doc={tab} settings={settings} saveSettings={saveSettings} />}
      {tab === "fornitore" && <Fornitore />}
      {tab === "incidenti" && <Incidents />}
    </div>
  );
}
