import api, { formatApiError } from "@/lib/api";
import { toast } from "sonner";

// Specchio lato UI: l'autorità resta il server (/api/gantt).
export const canGantt = (u) => !!u && (u.role === "superadmin" || ["admin_org", "user"].includes(u.org_role) || !!u.permissions?.admin || !!u.permissions?.gantt?.access);
export const PRIO = { normale: "Normale", importante: "Importante", critica: "Critica" };
export const GANTT_FLAGS = [["create", "Creazione delle attività"], ["edit", "Modifica delle attività"], ["assign", "Assegnazione delle attività"], ["status", "Aggiornamento degli stati"],
  ["comms", "Gestione delle comunicazioni"], ["deadlines", "Gestione delle scadenze"], ["phases", "Gestione delle fasi"], ["export", "Esportazione dei dati"]];
export const itDate = (d) => (d ? d.slice(0, 10).split("-").reverse().join("/") : "");
export const itDateTime = (d) => (d ? new Date(d).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "");
export const err = (e) => toast.error(formatApiError(e.response?.data?.detail) || "Operazione non riuscita");
export const inp = "h-10 w-full px-3 rounded-lg border border-slate-200 text-sm bg-white";
export const lbl = "text-xs font-semibold uppercase tracking-wide text-slate-500";
export const stateOf = (states, key) => states.find((s) => s.key === key) || { label: key, color: "#94a3b8" };

export function StateChip({ states, value, late }) {
  const s = stateOf(states, value);
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-semibold" style={{ background: `${s.color}22`, color: "#0f172a" }} data-testid="gantt-state-chip">
      <span className="w-2 h-2 rounded-full" style={{ background: s.color }} />{s.label}{late && <span className="text-red-600">· in ritardo</span>}
    </span>
  );
}

export async function uploadFiles(files) {
  const out = [];
  for (const f of files) {
    const fd = new FormData(); fd.append("file", f);
    const { data } = await api.post("/upload", fd);
    out.push({ url: data.url, filename: data.filename });
  }
  return out;
}

export const download = async (url, params, name) => {
  try {
    const { data } = await api.get(url, { params, responseType: "blob" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(data); a.download = name; a.click(); URL.revokeObjectURL(a.href);
  } catch (e) { toast.error("Esportazione non riuscita"); }
};
