// Event AI: assistente virtuale pubblico dei siti Event Web ed Event Race. Risponde solo con i contenuti pubblicati.
import { useEffect, useRef, useState } from "react";
import { MessageCircle, Send, X } from "lucide-react";
import api from "@/lib/api";

const sid = () => { try { let s = sessionStorage.getItem("eai_s"); if (!s) { s = (crypto.randomUUID?.() || `${Date.now()}-${Math.random()}`).replace(/[^a-z0-9]/gi, "").slice(0, 32).padEnd(12, "0"); sessionStorage.setItem("eai_s", s); } return s; } catch { return `anon${Date.now()}`; } };

export function AiChat({ org, evento, bottom = 20, color = "#0f172a", text = "#ffffff" }) {
  const [st, setSt] = useState(null), [open, setOpen] = useState(false), [msgs, setMsgs] = useState([]), [q, setQ] = useState(""), [busy, setBusy] = useState(false), cid = useRef(null), end = useRef();
  useEffect(() => { setSt(null); setMsgs([]); cid.current = null; if (org) api.get("/public/ai/status", { params: { org, evento: evento || undefined } }).then(({ data }) => setSt(data)).catch(() => {}); }, [org, evento]);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [msgs, busy, open]);
  useEffect(() => { document.documentElement.style.setProperty("--eai", st?.attivo ? "64px" : "0px"); return () => document.documentElement.style.setProperty("--eai", "0px"); }, [st]);
  if (!st?.attivo) return null;
  const send = async (e) => { e.preventDefault(); const t = q.trim(); if (t.length < 2 || busy) return; setQ(""); setMsgs((m) => [...m, { r: "u", t }]); setBusy(true);
    try { const { data } = await api.post("/public/ai/chat", { org, evento: evento || null, question: t, session_id: sid(), conversation_id: cid.current }); cid.current = data.conversation_id || cid.current; setMsgs((m) => [...m, { r: "a", t: data.answer }]); }
    catch (er) { setMsgs((m) => [...m, { r: "a", t: er.response?.status === 429 ? er.response.data.detail : "Non riesco a rispondere in questo momento. Riprova tra poco." }]); } finally { setBusy(false); } };
  return <>
    {!open && <button type="button" onClick={() => setOpen(true)} aria-label="Apri l'assistente virtuale" className="fixed right-4 z-40 flex h-12 items-center gap-2 rounded-full px-4 text-sm font-bold shadow-xl transition-transform hover:-translate-y-0.5 sm:right-6" style={{ bottom: `calc(${bottom}px + env(safe-area-inset-bottom, 0px))`, background: color, color: text }} data-testid="eai-open"><MessageCircle className="h-5 w-5" /><span className="hidden sm:inline">Hai una domanda?</span></button>}
    {open && <div className="fixed inset-x-0 bottom-0 z-[70] flex max-h-[85vh] flex-col overflow-hidden bg-white text-slate-900 shadow-2xl sm:inset-x-auto sm:bottom-6 sm:right-6 sm:h-[34rem] sm:w-[24rem] sm:rounded-2xl" role="dialog" aria-label="Assistente virtuale" data-testid="eai-panel">
      <div className="flex items-center justify-between px-4 py-3" style={{ background: color, color: text }}><div><div className="text-sm font-bold">Assistente virtuale</div><div className="text-[11px] opacity-80">Risposte automatiche sulle informazioni del sito</div></div><button type="button" onClick={() => setOpen(false)} aria-label="Chiudi l'assistente" className="grid h-9 w-9 place-items-center rounded-full hover:bg-white/15" data-testid="eai-close"><X className="h-5 w-5" /></button></div>
      <div className="flex-1 space-y-2 overflow-y-auto bg-slate-50 p-3" aria-live="polite" data-testid="eai-messages">
        <div className="mr-8 rounded-2xl rounded-bl-sm bg-white px-3 py-2 text-sm shadow-sm">{st.benvenuto}</div>
        {msgs.map((m, i) => <div key={i} className={`whitespace-pre-line rounded-2xl px-3 py-2 text-sm shadow-sm ${m.r === "u" ? "ml-8 rounded-br-sm bg-slate-900 text-white" : "mr-8 rounded-bl-sm bg-white"}`} data-testid={`eai-msg-${m.r}`}>{m.t}</div>)}
        {busy && <div className="mr-8 inline-block rounded-2xl bg-white px-3 py-2 text-sm text-slate-400 shadow-sm" data-testid="eai-typing">Sto scrivendo…</div>}<div ref={end} /></div>
      <form onSubmit={send} className="flex gap-2 border-t border-slate-200 p-3"><input className="h-11 min-w-0 flex-1 rounded-full border border-slate-300 px-4 text-sm outline-none focus:border-slate-900" maxLength={500} placeholder="Scrivi la tua domanda…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="La tua domanda" data-testid="eai-input" /><button type="submit" disabled={busy || q.trim().length < 2} aria-label="Invia" className="grid h-11 w-11 shrink-0 place-items-center rounded-full disabled:opacity-40" style={{ background: color, color: text }} data-testid="eai-send"><Send className="h-4 w-4" /></button></form>
      <p className="px-4 pb-3 text-[10px] leading-snug text-slate-400" data-testid="eai-privacy">{st.privacy}</p></div>}</>;
}
