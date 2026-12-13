import { useCallback, useEffect, useRef, useState } from "react";
import api, { formatApiError } from "@/lib/api";

let cache = { key: null, data: null, at: 0 };
const NONE = { active: false, visible: false, race_only: false, can_manage: false, web: { active: false, visible: false, can_manage: false } };

// Stato del servizio CRMEvent Race per l'organizzazione attiva: { active, race_only, can_manage }.
// Mostra subito l'ultimo valore noto e lo ricontrolla a ogni cambio pagina se più vecchio di 20 secondi.
export function useRaceStatus(user, actingOrgId, pathname = "") {
  const key = user ? `${user.user_id || user.id}|${user.role === "superadmin" ? actingOrgId || "" : user.org_id || ""}` : null;
  const [, bump] = useState(0);
  useEffect(() => {
    if (!key) return;
    if (["staff", "volunteer", "event_user"].includes(user?.role)) { cache = { key, data: NONE, at: Date.now() }; bump((n) => n + 1); return; }
    if (cache.key === key && cache.data && Date.now() - cache.at < 20000) return;
    let on = true;
    api.get("/race/status").then(({ data }) => { cache = { key, data, at: Date.now() }; if (on) bump((n) => n + 1); })
      .catch(() => { if (cache.key !== key) cache = { key, data: NONE, at: Date.now() }; if (on) bump((n) => n + 1); });
    return () => { on = false; };
  }, [key, pathname]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const h = () => { cache = { ...cache, at: 0 }; if (cache.key === key && cache.data) cache = { ...cache, data: { ...cache.data, race_only: true } }; bump((n) => n + 1); };
    const r = () => bump((n) => n + 1);
    window.addEventListener("crmevent:race-only", h); window.addEventListener("crmevent:race-status", r);
    return () => { window.removeEventListener("crmevent:race-only", h); window.removeEventListener("crmevent:race-status", r); };
  }, [key]);
  return cache.key === key ? cache.data : null;
}
export const resetRaceStatus = () => { cache = { key: null, data: null, at: 0 }; };
export const patchRaceStatus = (p) => { if (cache.data) { cache = { ...cache, data: { ...cache.data, ...p } }; window.dispatchEvent(new Event("crmevent:race-status")); } };
// Indirizzi dello spazio Event Race dell'organizzazione attiva: /{slug} e /{slug}/gestione/...; senza slug resta /race (procedura guidata).
export const rp = (sub = "", st = cache.data) => (st?.slug ? `/${st.slug}/gestione/race${sub ? `/${sub}` : ""}` : (sub ? `/race/${sub}` : "/race"));
// Area gestionale Event Web: /{slug}/gestione/web/...; senza slug /event-web (procedura guidata).
export const wp = (sub = "", st = cache.data) => (st?.slug ? `/${st.slug}/gestione/web${sub ? `/${sub}` : ""}` : "/event-web");
// Ultimo stato noto dei moduli per l'organizzazione attiva (si aggiorna da solo).
export function useStatus() {
  const [, bump] = useState(0);
  useEffect(() => { const r = () => bump((n) => n + 1); window.addEventListener("crmevent:race-status", r); return () => window.removeEventListener("crmevent:race-status", r); }, []);
  return cache.data;
}

export const rid = () => Array.from(crypto.getRandomValues(new Uint8Array(6)), (b) => b.toString(16).padStart(2, "0")).join("");
export const eur = (n) => (Number(n) === 0 ? "Gratis" : new Intl.NumberFormat("it-IT", { style: "currency", currency: "EUR" }).format(Number(n || 0)));
export const itDate = (d) => (d ? `${d.slice(8, 10)}/${d.slice(5, 7)}/${d.slice(0, 4)}` : "");
export const longDate = (d) => { try { return new Date(`${d.slice(0, 10)}T12:00:00`).toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long", year: "numeric" }); } catch { return ""; } };

// Evento Race con salvataggio automatico: patch(campo, valore) aggiorna subito lo schermo e salva dopo una breve pausa.
export function useRaceEvent(id) {
  const [race, setRace] = useState(null);
  const [state, setState] = useState({ saving: false, error: null, savedAt: null });
  const dirty = useRef({});
  const timer = useRef(null);
  const load = useCallback(() => api.get(`/race/events/${id}`).then(({ data }) => setRace(data)).catch((e) => setState((s) => ({ ...s, error: formatApiError(e.response?.data?.detail) }))), [id]);
  useEffect(() => { setRace(null); load(); }, [load]);
  const flush = useCallback(async () => {
    clearTimeout(timer.current);
    const body = dirty.current;
    if (!Object.keys(body).length) return true;
    dirty.current = {};
    setState((s) => ({ ...s, saving: true }));
    try {
      const { data } = await api.put(`/race/events/${id}`, body);
      if (!Object.keys(dirty.current).length) setRace(data);
      setState({ saving: false, error: null, savedAt: Date.now() });
      return true;
    } catch (e) {
      setState({ saving: false, error: formatApiError(e.response?.data?.detail) || "Salvataggio non riuscito", savedAt: null });
      return false;
    }
  }, [id]);
  const patch = useCallback((key, value) => {
    setRace((r) => (key === "evento" ? { ...r, evento: { ...r.evento, ...value } } : { ...r, [key]: value }));
    dirty.current = key === "evento" ? { ...dirty.current, evento: { ...(dirty.current.evento || {}), ...value } } : { ...dirty.current, [key]: value };
    clearTimeout(timer.current);
    timer.current = setTimeout(flush, 700);
  }, [flush]);
  useEffect(() => () => { flush(); }, [flush]);
  return { race, setRace, patch, flush, reload: load, ...state };
}

// Pagina dell'ordine: /{organizzazione}/{evento}/iscrizioni/ordine/{codice} (gli indirizzi li genera il backend, qui si aggiunge solo il codice).
export const orderPath = (links, token, host) => (host || !links?.path_evento ? `/iscrizioni/ordine/${token}` : `${links.path_iscrizioni}/ordine/${token}`);
