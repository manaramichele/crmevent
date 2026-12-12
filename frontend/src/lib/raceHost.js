// Sottodominio dedicato a un evento Race (es. demorace.crmevent.it): restituisce "demorace", altrimenti null.
const KEEP = ["www", "app", "api", "admin", "staging", "stage", "dev", "test", "demo", "beta", "preview"];
export function raceHost(hostname = window.location.hostname) {
  const m = /^([a-z0-9-]+)\.crmevent\.it$/.exec(hostname.toLowerCase());
  return m && !KEEP.includes(m[1]) ? m[1] : null;
}
export const isRacePublic = () => !!window.__crmRacePublic || !!raceHost() || window.location.pathname.startsWith("/iscrizioni/");
