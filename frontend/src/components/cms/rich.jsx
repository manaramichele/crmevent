// Testo formattato delle news: sintassi semplice (grassetto, corsivo, titoli, elenchi, collegamenti) resa come elementi sicuri, mai come HTML.
import { useRef, useState } from "react";
import { Bold, Italic, Heading2, List, Link2, Eye, Pencil } from "lucide-react";

const inline = (s, kp) => { const out = [], re = /\*\*(.+?)\*\*|\*(.+?)\*|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g; let last = 0, m, i = 0;
  while ((m = re.exec(s))) { if (m.index > last) out.push(s.slice(last, m.index)); const k = `${kp}-${i++}`;
    out.push(m[1] ? <strong key={k}>{m[1]}</strong> : m[2] ? <em key={k}>{m[2]}</em> : <a key={k} href={m[4]} target="_blank" rel="noreferrer" className="font-semibold underline">{m[3]}</a>); last = re.lastIndex; }
  if (last < s.length) out.push(s.slice(last)); return out; };

export function RichText({ text, className = "" }) {
  const blocks = []; let par = [], list = [];
  const flush = () => { if (par.length) { blocks.push(["p", par.join("\n")]); par = []; } if (list.length) { blocks.push(["ul", list]); list = []; } };
  String(text || "").split("\n").forEach((l) => { const t = l.trim();
    if (!t) flush(); else if (/^#{1,3}\s/.test(t)) { flush(); blocks.push(["h", t.replace(/^#{1,3}\s/, "")]); } else if (/^[-•]\s/.test(t)) { if (par.length) flush(); list.push(t.slice(2)); } else { if (list.length) flush(); par.push(t); } });
  flush();
  return <div className={`space-y-4 leading-relaxed ${className}`} data-testid="rich-text">{blocks.map(([k, v], i) => k === "h" ? <h3 key={i} className="pt-2 text-xl font-bold">{inline(v, i)}</h3> : k === "ul" ? <ul key={i} className="list-disc space-y-1 pl-6">{v.map((x, j) => <li key={j}>{inline(x, `${i}-${j}`)}</li>)}</ul> : <p key={i} className="whitespace-pre-line">{inline(v, i)}</p>)}</div>;
}

export function RichEditor({ value, onChange, testid = "rich-editor" }) {
  const ta = useRef(), [pv, setPv] = useState(false);
  const wrap = (a, b = a, ph = "testo") => { const el = ta.current, s = el.selectionStart, e = el.selectionEnd, sel = value.slice(s, e) || ph; onChange(value.slice(0, s) + a + sel + b + value.slice(e)); setTimeout(() => { el.focus(); el.setSelectionRange(s + a.length, s + a.length + sel.length); }, 0); };
  const line = (p) => { const el = ta.current, s = value.lastIndexOf("\n", el.selectionStart - 1) + 1; onChange(value.slice(0, s) + p + value.slice(s)); setTimeout(() => el.focus(), 0); };
  const link = () => { const u = window.prompt("Indirizzo del collegamento (https://…)"); if (u && /^https?:\/\//.test(u)) wrap("[", `](${u})`, "testo del collegamento"); };
  const B = ({ icon: Ic, label, onClick }) => <button type="button" title={label} aria-label={label} onClick={onClick} disabled={pv} className="grid h-8 w-8 place-items-center rounded-md text-slate-600 hover:bg-slate-200 disabled:opacity-40"><Ic className="h-4 w-4" /></button>;
  return <div className="overflow-hidden rounded-lg border border-slate-300 bg-white" data-testid={testid}>
    <div className="flex items-center gap-0.5 border-b border-slate-200 bg-slate-50 px-2 py-1"><B icon={Bold} label="Grassetto" onClick={() => wrap("**")} /><B icon={Italic} label="Corsivo" onClick={() => wrap("*")} /><B icon={Heading2} label="Titolo di paragrafo" onClick={() => line("## ")} /><B icon={List} label="Elenco puntato" onClick={() => line("- ")} /><B icon={Link2} label="Collegamento" onClick={link} />
      <button type="button" onClick={() => setPv(!pv)} className="ml-auto inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-semibold text-slate-600 hover:bg-slate-200" data-testid={`${testid}-preview`}>{pv ? <Pencil className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}{pv ? "Modifica" : "Anteprima"}</button></div>
    {pv ? <div className="min-h-[14rem] p-4 text-[15px] text-slate-800"><RichText text={value} /></div> : <textarea ref={ta} rows={10} className="block w-full resize-y p-3 text-[15px] text-slate-900 outline-none" value={value} onChange={(e) => onChange(e.target.value)} placeholder="Scrivi il testo della notizia…" data-testid={`${testid}-input`} />}</div>;
}
