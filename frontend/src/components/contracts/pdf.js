import api, { formatApiError } from "@/lib/api";
import { toast } from "sonner";

export const STATUS_COLOR = { bozza: "gray", da_accettare: "orange", accettato: "green", archiviato: "blue" };
export const fmtDt = (iso) => (iso ? new Date(iso).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "—");

const fetchPdf = async (url) => {
  const { data } = await api.get(url, { responseType: "blob" });
  return URL.createObjectURL(new Blob([data], { type: "application/pdf" }));
};
const fail = async (e) => {
  let d = e.response?.data;
  if (d instanceof Blob) { try { d = JSON.parse(await d.text()); } catch { d = null; } }
  toast.error(formatApiError(d?.detail) || "Documento non disponibile");
};

export const downloadPdf = async (url, filename) => {
  try {
    const href = await fetchPdf(url);
    const a = document.createElement("a");
    a.href = href; a.download = filename || "documento.pdf";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(href), 10000);
  } catch (e) { fail(e); }
};

export const openPdf = async (url) => {
  try { window.open(await fetchPdf(url), "_blank", "noopener"); } catch (e) { fail(e); }
};

export const printPdf = async (url) => {
  try {
    const href = await fetchPdf(url);
    const f = document.createElement("iframe");
    f.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0";
    f.src = href;
    f.onload = () => { try { f.contentWindow.focus(); f.contentWindow.print(); } catch { window.open(href, "_blank", "noopener"); } };
    document.body.appendChild(f);
    setTimeout(() => { f.remove(); URL.revokeObjectURL(href); }, 120000);
  } catch (e) { fail(e); }
};
