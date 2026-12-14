// Testo formattato: editor visuale (grassetto, corsivo, sottolineato, elenchi, titoli, collegamenti, allineamento) e resa sicura.
// Il contenuto salvato passa sempre da un filtro che lascia solo i tag di formattazione ammessi: nessuno script, stile o attributo arbitrario.
import { useEffect, useRef, useState } from "react";
import { Bold, Italic, Underline, Heading2, Heading3, List, ListOrdered, Link2, AlignLeft, AlignCenter, AlignRight, RemoveFormatting, Pilcrow } from "lucide-react";

const TAGS = { P: "p", DIV: "p", BR: "br", B: "strong", STRONG: "strong", I: "em", EM: "em", U: "u", UL: "ul", OL: "ol", LI: "li", H1: "h2", H2: "h2", H3: "h3", H4: "h3", A: "a" };
const DROP = new Set(["SCRIPT", "STYLE", "IFRAME", "OBJECT", "EMBED", "NOSCRIPT", "TEMPLATE", "SVG", "MATH", "FORM", "INPUT", "BUTTON", "TEXTAREA", "SELECT", "LINK", "META", "HEAD", "TITLE"]);
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const HTML_RX = /<\/?(p|br|strong|b|em|i|u|ul|ol|li|h2|h3|a|div)\b[^>]*>/i;
export const isHtml = (s) => typeof s === "string" && HTML_RX.test(s);

function walk(node) {
  let out = "";
  node.childNodes.forEach((n) => {
    if (n.nodeType === 3) { out += esc(n.nodeValue); return; }
    if (n.nodeType !== 1 || DROP.has(n.tagName.toUpperCase())) return;
    const tag = TAGS[n.tagName.toUpperCase()], inner = walk(n);
    if (!tag) { out += inner; return; }
    if (tag === "br") { out += "<br>"; return; }
    if (tag === "p" && /<(ul|ol|h2|h3|p)\b/.test(inner)) { out += inner; return; }  // niente blocchi dentro un paragrafo
    let attr = "";
    if (tag === "a") { const h = (n.getAttribute("href") || "").trim(); if (!/^(https?:\/\/|mailto:|tel:|\/(?!\/)|#)/i.test(h)) { out += inner; return; } attr = ` href="${esc(h)}"${/^https?:/i.test(h) ? ' target="_blank" rel="noopener noreferrer"' : ""}`; }
    if (["p", "h2", "h3", "li"].includes(tag)) { const al = (n.style?.textAlign || n.getAttribute("align") || "").toLowerCase(); if (["center", "right", "justify"].includes(al)) attr += ` style="text-align:${al}"`; }
    out += `<${tag}${attr}>${inner}</${tag}>`;
  });
  return out;
}
export const sanitize = (html) => { try { return walk(new DOMParser().parseFromString(`<body>${html || ""}</body>`, "text/html").body); } catch { return esc(String(html || "")); } };
// testo semplice per anteprime, descrizioni e ricerche
export const plain = (s) => { const t = String(s || ""); if (!isHtml(t)) return t; try { return (new DOMParser().parseFromString(t.replace(/<\/(p|li|h2|h3)>|<br\s*\/?>/gi, "$& "), "text/html").body.textContent || "").replace(/\s+/g, " ").trim(); } catch { return t.replace(/<[^>]+>/g, " "); } };

// testi inseriti prima dell'editor visuale: righe e paragrafi restano identici; con md anche la vecchia sintassi delle news (**grassetto**, - elenco, ## titolo, [testo](link))
const mdInline = (s) => esc(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\*(.+?)\*/g, "<em>$1</em>").replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2">$1</a>');
export const toHtml = (text, md) => { const t = String(text || ""); if (!t.trim()) return ""; if (isHtml(t)) return sanitize(t);
  const out = []; let par = [], list = []; const fl = () => { if (par.length) { out.push(`<p>${par.join("<br>")}</p>`); par = []; } if (list.length) { out.push(`<ul>${list.map((x) => `<li>${x}</li>`).join("")}</ul>`); list = []; } };
  t.split("\n").forEach((l) => { const s = l.trim(); if (!s) fl(); else if (md && /^#{1,3}\s/.test(s)) { fl(); out.push(`<h3>${mdInline(s.replace(/^#{1,3}\s/, ""))}</h3>`); } else if (md && /^[-•]\s/.test(s)) { if (par.length) fl(); list.push(mdInline(s.slice(2))); } else { if (list.length) fl(); par.push(md ? mdInline(s) : esc(l)); } });
  fl(); return out.join(""); };

// Resa: i testi formattati diventano elementi sicuri; quelli semplici restano com'erano (stesso elemento, stesse righe)
export function Rich({ text, as: Tag = "div", className = "", md = false, ...p }) {
  if (!text) return null;
  if (isHtml(text) || md) return <div className={`rt ${className.replace(/whitespace-pre-line/g, "")}`} dangerouslySetInnerHTML={{ __html: md && !isHtml(text) ? sanitize(toHtml(text, true)) : sanitize(text) }} {...p} />;
  return <Tag className={`whitespace-pre-line ${className}`} {...p}>{text}</Tag>;
}
export const RichText = ({ text, className = "" }) => <Rich text={text} md className={`leading-relaxed ${className}`} data-testid="rich-text" />;

const TOOLS = [[Bold, "Grassetto", "bold", null, "B"], [Italic, "Corsivo", "italic", null, "I"], [Underline, "Sottolineato", "underline", null, "U"], null, [Heading2, "Titolo", "formatBlock", "h2"], [Heading3, "Sottotitolo", "formatBlock", "h3"], [Pilcrow, "Testo normale", "formatBlock", "p"], null,
  [List, "Elenco puntato", "insertUnorderedList"], [ListOrdered, "Elenco numerato", "insertOrderedList"], null, [AlignLeft, "Allinea a sinistra", "justifyLeft"], [AlignCenter, "Allinea al centro", "justifyCenter"], [AlignRight, "Allinea a destra", "justifyRight"], null, [Link2, "Collegamento", "link"], [RemoveFormatting, "Rimuovi formattazione", "clear"]];

export function RichEditor({ value, onChange, testid = "rich-editor", md = false, rows = 6, compact = false }) {
  const el = useRef(), last = useRef(null), [, tick] = useState(0), mac = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
  useEffect(() => { if (el.current && value !== last.current) { el.current.innerHTML = toHtml(value, md); last.current = value; } }, [value, md]);
  const emit = () => { const h = el.current.textContent.trim() ? sanitize(el.current.innerHTML) : ""; last.current = h; onChange(h); tick((n) => n + 1); };
  const run = (cmd, arg) => { el.current.focus();
    if (cmd === "link") { const u = window.prompt("Indirizzo del collegamento (https://…, /pagina, mailto:…)", "https://"); if (!u) return; if (!/^(https?:\/\/|mailto:|tel:|\/)/i.test(u.trim())) return window.alert("Indirizzo non valido: deve iniziare con https://, /, mailto: o tel:"); document.execCommand("createLink", false, u.trim()); }
    else if (cmd === "clear") { document.execCommand("removeFormat"); document.execCommand("unlink"); document.execCommand("formatBlock", false, "p"); document.execCommand("justifyLeft"); }
    else document.execCommand(cmd, false, arg ? `<${arg}>` : null);
    emit(); };
  const on = (cmd, arg) => { try { return arg ? document.queryCommandValue("formatBlock").toLowerCase() === arg : document.queryCommandState(cmd); } catch { return false; } };
  const paste = (e) => { e.preventDefault(); document.execCommand("insertText", false, e.clipboardData.getData("text/plain")); };
  return <div className="overflow-hidden rounded-lg border border-slate-300 bg-white focus-within:border-slate-500" data-testid={testid}>
    <div className="flex flex-wrap items-center gap-0.5 border-b border-slate-200 bg-slate-50 px-1.5 py-1" role="toolbar" aria-label="Formattazione del testo">{TOOLS.map((t, i) => { if (!t) return <span key={i} className="mx-0.5 h-5 w-px bg-slate-300" />; const [Ic, label, cmd, arg, k] = t, act = document.activeElement === el.current && !["link", "clear"].includes(cmd) && on(cmd, arg);
      return <button key={label} type="button" title={k ? `${label} (${mac ? "⌘" : "Ctrl+"}${k})` : label} aria-label={label} aria-pressed={act} onMouseDown={(e) => { e.preventDefault(); run(cmd, arg); }} className={`grid place-items-center rounded-md ${compact ? "h-7 w-7" : "h-8 w-8"} ${act ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-200"}`} data-testid={`${testid}-${cmd}${arg ? `-${arg}` : ""}`}><Ic className="h-4 w-4" /></button>; })}</div>
    <div ref={el} contentEditable suppressContentEditableWarning role="textbox" aria-multiline="true" aria-label="Testo" className="rt block w-full overflow-y-auto p-3 text-[15px] font-normal leading-relaxed text-slate-900 outline-none" style={{ minHeight: `${rows * 1.6}rem`, maxHeight: "28rem" }} onFocus={() => { try { document.execCommand("defaultParagraphSeparator", false, "p"); } catch { /* non supportato */ } }} onInput={emit} onPaste={paste} onKeyUp={() => tick((n) => n + 1)} onMouseUp={() => tick((n) => n + 1)} data-testid={`${testid}-input`} /></div>;
}
