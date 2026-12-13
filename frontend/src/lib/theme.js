// Sistema grafico condiviso delle pagine pubbliche (sito organizzatore, sito evento, iscrizioni, conferma):
// stessa coppia di font di CRMEvent e colori dell'evento, con varianti e contrasto calcolati in automatico.
export const FONT = { fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, sans-serif" };
export const DISPLAY = { fontFamily: "'Plus Jakarta Sans', 'Inter', sans-serif" };

const rgb = (hex) => { const n = parseInt((/^#[0-9a-f]{6}$/i.test(hex || "") ? hex : "#000000").slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255]; };
const lum = (hex) => { const [r, g, b] = rgb(hex).map((v) => { const c = v / 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
export const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
export const textOn = (hex) => (contrast(hex, "#ffffff") >= 3.2 ? "#ffffff" : "#0b1220");
// mescola un colore verso il bianco (t > 0) o verso il nero (t < 0)
export const shade = (hex, t) => `#${rgb(hex).map((v) => Math.round(t < 0 ? v * (1 + t) : v + (255 - v) * t).toString(16).padStart(2, "0")).join("")}`;
const readable = (c, bg) => { let out = c; for (let i = 0; i < 8 && contrast(out, bg) < 4.5; i += 1) out = shade(out, lum(bg) > 0.4 ? -0.15 : 0.2); return out; };

// Variabili CSS del tema: --acc (primario), --acc-ink (testo sul primario), --acc-hover, --acc-soft, --acc-text (primario leggibile sullo sfondo), --acc2, --bg, --ink.
export function theme({ colore, colore2, sfondo, testo } = {}) {
  const acc = /^#[0-9a-f]{6}$/i.test(colore || "") ? colore : "#0ea5a4"; const bg = sfondo || "#ffffff"; const a2 = colore2 || "#0b1220";
  const ink = testo && contrast(testo, bg) >= 4.5 ? testo : textOn(bg) === "#ffffff" ? "#f8fafc" : "#0f172a";
  return { "--acc": acc, "--acc-ink": textOn(acc), "--acc-hover": shade(acc, lum(acc) > 0.5 ? -0.1 : -0.16), "--acc-soft": `${acc}1f`, "--acc-text": readable(acc, bg), "--acc2": a2, "--acc2-ink": textOn(a2), "--bg": bg, "--ink": ink };
}
