// Supporto (Super Admin): linguette AI — dashboard, conversazioni Event AI, configurazione, organizzazioni, consumi, errori.
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import api, { formatApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from "@/components/ui/dialog";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from "recharts";

const fail = (e) => toast.error(formatApiError(e.response?.data?.detail) || "Operazione non riuscita");
const useGet = (url, deps = []) => { const [d, setD] = useState(null); const load = useCallback(() => api.get(url).then(({ data }) => setD(data)).catch(fail), [url]); useEffect(() => { load(); }, [load, ...deps]); return [d, load]; }; // eslint-disable-line react-hooks/exhaustive-deps
const n = (v) => new Intl.NumberFormat("it-IT").format(v || 0), eur = (v) => new Intl.NumberFormat("it-IT", { style: "currency", currency: "EUR", maximumFractionDigits: 4 }).format(v || 0);
const when = (s) => (s ? new Date(s).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "");
const Box = ({ children, className = "" }) => <div className={`rounded-xl border border-slate-200 bg-white p-4 shadow-sm ${className}`}>{children}</div>;
const Th = ({ children }) => <th className="px-3 py-2 text-left text-xs font-semibold uppercase text-slate-500">{children}</th>, Td = ({ children, className = "" }) => <td className={`px-3 py-2 text-sm text-slate-700 ${className}`}>{children}</td>;
const Table = ({ head, children, testid }) => <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm"><table className="w-full" data-testid={testid}><thead className="bg-slate-50"><tr>{head.map((h) => <Th key={h}>{h}</Th>)}</tr></thead><tbody className="divide-y divide-slate-100">{children}</tbody></table></div>;
const Chan = ({ c }) => <span className={`rounded-full px-2 py-0.5 text-xs font-bold ${c === "pubblico" ? "bg-orange-50 text-orange-800" : "bg-cyan-50 text-cyan-800"}`}>{c === "pubblico" ? "Event AI (pubblico)" : "CRMEvent (interno)"}</span>;
const Note = () => <p className="mt-3 text-xs text-slate-500">Token e costi sono stime (circa 4 caratteri per token): il servizio AI non restituisce i consumi esatti. Il costo si calcola con i prezzi impostati in «Configurazione AI».</p>;

export function AiDashboard() {
  const [d] = useGet("/support/ai/overview");
  if (!d) return <div className="h-32 animate-pulse rounded-xl bg-slate-100" />;
  const K = ({ l, v, testid }) => <Box><div className="text-xs font-medium uppercase text-slate-500">{l}</div><div className="mt-1 font-display text-2xl font-bold text-slate-900" data-testid={testid}>{v}</div></Box>;
  return <div data-testid="ai-dashboard"><div className="grid gap-4 md:grid-cols-2">{["interno", "pubblico"].map((c) => { const x = d.canali[c]; return <Box key={c}><div className="mb-3 flex items-center justify-between"><Chan c={c} /><span className="text-xs text-slate-500">{d.config[c].provider} · {d.config[c].model}</span></div>
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">{[["Richieste nel mese", n(x.richieste)], ["Token stimati", n(x.tok_in + x.tok_out)], ["Costo stimato", eur(x.costo)], ["Errori", n(x.errori)]].map(([l, v]) => <div key={l}><div className="text-[11px] uppercase text-slate-500">{l}</div><div className="font-display text-xl font-bold text-slate-900" data-testid={`ai-kpi-${c}-${l.split(" ")[0].toLowerCase()}`}>{v}</div></div>)}</div></Box>; })}</div>
    <div className="mt-4 grid gap-4 sm:grid-cols-4"><K l="Conversazioni CRMEvent" v={n(d.conversazioni_interne)} /><K l="Conversazioni Event AI" v={n(d.conversazioni_pubbliche)} /><K l="Event AI senza risposta" v={n(d.senza_risposta)} /><K l="Organizzazioni con Event AI" v={n(d.organizzazioni_attive)} /></div>
    <Box className="mt-4"><h3 className="mb-3 text-sm font-semibold text-slate-700">Richieste degli ultimi 30 giorni</h3><div className="h-64"><ResponsiveContainer><BarChart data={d.serie}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="giorno" tickFormatter={(v) => v.slice(5)} fontSize={11} /><YAxis allowDecimals={false} fontSize={11} /><Tooltip /><Legend /><Bar dataKey="interno" name="CRMEvent (interno)" stackId="a" fill="#0891b2" /><Bar dataKey="pubblico" name="Event AI (pubblico)" stackId="a" fill="#f97316" /></BarChart></ResponsiveContainer></div></Box><Note /></div>;
}

export function AiPublicConvs() {
  const [only, setOnly] = useState(false), [list, setList] = useState(null), [det, setDet] = useState(null);
  useEffect(() => { api.get("/support/ai/public-conversations", { params: { solo_senza_risposta: only } }).then(({ data }) => setList(data)).catch(fail); }, [only]);
  const open = (c) => api.get(`/support/ai/public-conversations/${c.id}`).then(({ data }) => setDet(data)).catch(fail);
  return <div data-testid="ai-public-convs"><div className="mb-3 flex flex-wrap items-center justify-between gap-3"><p className="text-sm text-slate-600">Domande dei visitatori ai siti Event Web ed Event Race. Anonime, cancellate automaticamente dopo 90 giorni.</p><label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={only} onChange={(e) => setOnly(e.target.checked)} data-testid="ai-public-only-unanswered" />Solo con domande senza risposta</label></div>
    <Table head={["Data", "Organizzazione", "Sito", "Prima domanda", "Senza risposta", ""]} testid="ai-public-table">{(list || []).map((c) => <tr key={c.id} data-testid={`ai-public-row-${c.id}`}><Td>{when(c.updated_at)}</Td><Td>{c.org_nome}</Td><Td>{c.sito}</Td><Td className="max-w-md truncate">{c.prima_domanda}</Td><Td>{c.senza_risposta || 0}</Td><Td><Button size="sm" variant="outline" onClick={() => open(c)} data-testid={`ai-public-open-${c.id}`}>Apri</Button></Td></tr>)}{list && !list.length && <tr><Td className="py-6 text-center text-slate-500">Nessuna conversazione.</Td></tr>}</Table>
    <Dialog open={!!det} onOpenChange={(o) => !o && setDet(null)}><DialogContent className="max-h-[85vh] max-w-2xl overflow-y-auto" data-testid="ai-public-detail"><DialogHeader><DialogTitle>Conversazione Event AI</DialogTitle><DialogDescription>{det?.org_nome} · {det?.sito} · {when(det?.created_at)}</DialogDescription></DialogHeader>
      <div className="space-y-2">{(det?.messaggi || []).map((m, i) => <div key={i} className={`rounded-xl px-3 py-2 text-sm ${m.role === "utente" ? "ml-10 bg-slate-900 text-white" : `mr-10 ${m.answered === false ? "bg-amber-50 text-amber-900" : "bg-slate-100 text-slate-800"}`}`}><div className="mb-0.5 text-[10px] font-bold uppercase opacity-60">{m.role === "utente" ? "Visitatore" : m.answered === false ? "Assistente · senza risposta" : "Assistente"}</div>{m.content}</div>)}</div></DialogContent></Dialog></div>;
}

export function AiConfig() {
  const [v, setV] = useState(null); useEffect(() => { api.get("/support/ai/config").then(({ data }) => setV(data)).catch(fail); }, []);
  if (!v) return null;
  const set = (k, x) => setV({ ...v, [k]: x }), F = ({ l, children, hint }) => <label className="block text-sm font-medium text-slate-700">{l}<div className="mt-1">{children}</div>{hint && <span className="mt-1 block text-xs font-normal text-slate-500">{hint}</span>}</label>;
  const save = () => api.put("/support/ai/config", { ...v, tetto_mensile: Number(v.tetto_mensile), tetto_demo: Number(v.tetto_demo), prezzo_in: Number(v.prezzo_in), prezzo_out: Number(v.prezzo_out) }).then(({ data }) => { setV(data); toast.success("Configurazione AI salvata"); }).catch(fail);
  const ch = (c, t) => <Box><div className="mb-3"><Chan c={c} /></div><p className="mb-3 text-xs text-slate-500">{t}</p><div className="grid gap-3 sm:grid-cols-2"><F l="Provider"><select className="h-10 w-full rounded-md border border-slate-300 px-2 text-sm" value={v[c].provider} onChange={(e) => set(c, { ...v[c], provider: e.target.value })} data-testid={`ai-cfg-${c}-provider`}>{["openai", "anthropic", "gemini"].map((p) => <option key={p}>{p}</option>)}</select></F><F l="Modello"><Input value={v[c].model} onChange={(e) => set(c, { ...v[c], model: e.target.value })} data-testid={`ai-cfg-${c}-model`} /></F></div></Box>;
  return <div className="space-y-4" data-testid="ai-config"><div className="grid gap-4 md:grid-cols-2">{ch("interno", "Assistente CRMEvent per gli organizzatori: knowledge base e dati della propria organizzazione.")}{ch("pubblico", "Event AI per i visitatori dei siti: solo contenuti pubblicati, mai dati riservati.")}</div>
    <Box><div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"><F l="Tetto mensile Event AI (risposte per organizzazione)"><Input type="number" min="0" value={v.tetto_mensile} onChange={(e) => set("tetto_mensile", e.target.value)} data-testid="ai-cfg-tetto" /></F><F l="Tetto mensile per la Demo"><Input type="number" min="0" value={v.tetto_demo} onChange={(e) => set("tetto_demo", e.target.value)} data-testid="ai-cfg-tetto-demo" /></F>
      <F l="Prezzo per milione di token in ingresso (€)" hint="Serve solo a stimare i costi."><Input type="number" min="0" step="0.01" value={v.prezzo_in} onChange={(e) => set("prezzo_in", e.target.value)} data-testid="ai-cfg-prezzo-in" /></F><F l="Prezzo per milione di token in uscita (€)"><Input type="number" min="0" step="0.01" value={v.prezzo_out} onChange={(e) => set("prezzo_out", e.target.value)} data-testid="ai-cfg-prezzo-out" /></F></div>
      <label className="mt-4 flex items-center gap-2 text-sm font-medium text-slate-700"><input type="checkbox" checked={v.pubblico_attivo} onChange={(e) => set("pubblico_attivo", e.target.checked)} data-testid="ai-cfg-pubblico-attivo" />Event AI attivo sulla piattaforma (spegnendolo si ferma per tutte le organizzazioni; l'assistente interno non cambia)</label>
      <p className="mt-3 text-xs text-slate-500">La chiave del servizio AI è unica, resta sul server e non è visibile né modificabile da qui.</p><Button className="mt-4" onClick={save} data-testid="ai-cfg-save">Salva configurazione</Button></Box></div>;
}

export function AiOrgs() {
  const [list, load] = useGet("/support/ai/orgs"), [ed, setEd] = useState(null), [q, setQ] = useState("");
  const save = () => api.put(`/support/ai/orgs/${ed.id}`, { attivo: ed.abilitato, tetto_mensile: ed.tetto_custom === "" ? null : Number(ed.tetto_custom), benvenuto: ed.benvenuto, note: ed.note }).then(() => { toast.success("Organizzazione aggiornata"); setEd(null); load(); }).catch(fail);
  return <div data-testid="ai-orgs"><div className="mb-3 flex flex-wrap items-center justify-between gap-3"><p className="text-sm text-slate-600">Event AI si attiva per singola organizzazione, con un tetto mensile di risposte.</p><Input className="max-w-xs" placeholder="Cerca organizzazione" value={q} onChange={(e) => setQ(e.target.value)} data-testid="ai-orgs-search" /></div>
    <Table head={["Organizzazione", "Event AI", "Risposte pubbliche nel mese", "Tetto", "Richieste interne nel mese", ""]} testid="ai-orgs-table">{(list || []).filter((o) => (o.nome || "").toLowerCase().includes(q.toLowerCase())).map((o) => <tr key={o.id} data-testid={`ai-org-row-${o.id}`}><Td><span className="font-medium text-slate-900">{o.nome}</span>{o.demo && <span className="ml-2 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-800">Demo</span>}</Td>
      <Td><span className={`rounded-full px-2 py-0.5 text-xs font-bold ${o.abilitato ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"}`} data-testid={`ai-org-state-${o.id}`}>{o.abilitato ? "Attivo" : "Non attivo"}</span></Td><Td>{n(o.usate)}</Td><Td>{n(o.tetto)}</Td><Td>{n(o.interne)}</Td><Td><Button size="sm" variant="outline" onClick={() => setEd({ ...o, tetto_custom: "" })} data-testid={`ai-org-edit-${o.id}`}>Gestisci</Button></Td></tr>)}</Table>
    <Dialog open={!!ed} onOpenChange={(o) => !o && setEd(null)}><DialogContent className="max-w-xl" data-testid="ai-org-dialog"><DialogHeader><DialogTitle>Event AI · {ed?.nome}</DialogTitle><DialogDescription>Assistente pubblico per i visitatori dei siti di questa organizzazione.</DialogDescription></DialogHeader>
      {ed && <div className="space-y-3"><label className="flex items-center gap-2 text-sm font-medium"><input type="checkbox" checked={ed.abilitato} onChange={(e) => setEd({ ...ed, abilitato: e.target.checked })} data-testid="ai-org-active" />Event AI attivo</label>
        <label className="block text-sm font-medium">Tetto mensile di risposte (vuoto = attuale: {n(ed.tetto)})<Input className="mt-1" type="number" min="0" value={ed.tetto_custom} onChange={(e) => setEd({ ...ed, tetto_custom: e.target.value })} data-testid="ai-org-cap" /></label>
        <label className="block text-sm font-medium">Messaggio di benvenuto (facoltativo)<Input className="mt-1" maxLength={300} value={ed.benvenuto} onChange={(e) => setEd({ ...ed, benvenuto: e.target.value })} data-testid="ai-org-welcome" /></label>
        <label className="block text-sm font-medium">Risposte aggiuntive per l'assistente (informazioni pubbliche non presenti sul sito)<Textarea className="mt-1" rows={5} maxLength={6000} value={ed.note} onChange={(e) => setEd({ ...ed, note: e.target.value })} data-testid="ai-org-notes" /></label></div>}
      <DialogFooter><Button variant="outline" onClick={() => setEd(null)}>Annulla</Button><Button onClick={save} data-testid="ai-org-save">Salva</Button></DialogFooter></DialogContent></Dialog></div>;
}

export function AiUsage() {
  const [mese, setMese] = useState(new Date().toISOString().slice(0, 7)), [d, setD] = useState(null);
  useEffect(() => { api.get("/support/ai/usage", { params: { mese } }).then(({ data }) => setD(data)).catch(fail); }, [mese]);
  const tot = (c) => (d?.righe || []).filter((r) => r.canale === c).reduce((a, r) => ({ richieste: a.richieste + r.richieste, costo: a.costo + r.costo }), { richieste: 0, costo: 0 });
  return <div data-testid="ai-usage"><div className="mb-3 flex flex-wrap items-center gap-4"><Input type="month" className="w-44" value={mese} onChange={(e) => setMese(e.target.value)} data-testid="ai-usage-month" />{["interno", "pubblico"].map((c) => <span key={c} className="text-sm text-slate-600" data-testid={`ai-usage-total-${c}`}><Chan c={c} /> {n(tot(c).richieste)} richieste · {eur(tot(c).costo)}</span>)}</div>
    <Table head={["Organizzazione", "Assistente", "Modello", "Richieste", "Token ingresso", "Token uscita", "Costo stimato", "Errori"]} testid="ai-usage-table">{(d?.righe || []).map((r, i) => <tr key={i}><Td>{r.org}</Td><Td><Chan c={r.canale} /></Td><Td>{r.model}</Td><Td>{n(r.richieste)}</Td><Td>{n(r.tok_in)}</Td><Td>{n(r.tok_out)}</Td><Td>{eur(r.costo)}</Td><Td>{n(r.errori)}</Td></tr>)}{d && !d.righe.length && <tr><Td className="py-6 text-center text-slate-500">Nessun consumo in questo mese.</Td></tr>}</Table><Note /></div>;
}

export function AiErrors() {
  const [list] = useGet("/support/ai/errors");
  return <div data-testid="ai-errors"><Table head={["Data", "Assistente", "Modello", "Durata", "Errore"]} testid="ai-errors-table">{(list || []).map((e) => <tr key={e.id}><Td>{when(e.created_at)}</Td><Td><Chan c={e.canale} /></Td><Td>{e.model}</Td><Td>{n(e.ms)} ms</Td><Td className="max-w-xl break-words text-red-700">{e.errore}</Td></tr>)}{list && !list.length && <tr><Td className="py-6 text-center text-slate-500">Nessun errore registrato.</Td></tr>}</Table></div>;
}
