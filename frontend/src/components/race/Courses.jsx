import { Rich } from "@/components/cms/rich";
import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { Download, ExternalLink, Clock, Mountain, MapPin, Timer, Footprints } from "lucide-react";
import api from "@/lib/api";
import { fileUrl } from "@/components/crm";
import { eur } from "@/lib/race";
import { DISPLAY } from "@/lib/theme";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
export const LINK_LABEL = { google_maps: "Google Maps", my_maps: "Google My Maps", openrunner: "OpenRunner", komoot: "Komoot", strava: "Strava", altro: "Apri il percorso" };
const num = (v) => new Intl.NumberFormat("it-IT", { maximumFractionDigits: 2 }).format(v);
// Solo i servizi che consentono l'inserimento nella pagina: gli altri si aprono con un pulsante.
const embedUrl = (l) => { const m = l.tipo === "my_maps" && l.url.match(/[?&]mid=([\w-]+)/); return m ? `https://www.google.com/maps/d/embed?mid=${m[1]}` : null; };

function Profile({ values, km, color }) {
  const W = 800, H = 160; const lo = Math.min(...values), hi = Math.max(...values), span = hi - lo || 1;
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * W},${H - 8 - ((v - lo) / span) * (H - 24)}`).join(" ");
  return (
    <figure className="mt-4" data-testid="course-profile"><svg viewBox={`0 0 ${W} ${H}`} className="h-32 w-full sm:h-40" preserveAspectRatio="none" role="img" aria-label="Profilo altimetrico"><polygon points={`0,${H} ${pts} ${W},${H}`} fill={color} fillOpacity="0.14" /><polyline points={pts} fill="none" stroke={color} strokeWidth="2.5" vectorEffect="non-scaling-stroke" /></svg>
      <figcaption className="mt-1 flex justify-between text-xs opacity-60"><span>0 km · {Math.round(values[0])} m</span><span>min {Math.round(lo)} m · max {Math.round(hi)} m</span><span>{num(km)} km</span></figcaption></figure>);
}

// Mappa interattiva OpenStreetMap con il tracciato GPX e, se il file contiene le quote, il profilo altimetrico.
export function RouteMap({ tid, color = "#0ea5a4", height = "h-72 sm:h-96" }) {
  const box = useRef(null); const [t, setT] = useState(null);
  useEffect(() => { let on = true; setT(null); api.get(`/public/race/track/${tid}`).then(({ data }) => on && setT(data)).catch(() => on && setT(false)); return () => { on = false; }; }, [tid]);
  useEffect(() => {
    if (!t?.punti?.length || !box.current) return undefined;
    const map = L.map(box.current, { scrollWheelZoom: false, attributionControl: true });
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 18, attribution: "© OpenStreetMap" }).addTo(map);
    const line = L.polyline(t.punti, { color, weight: 5, opacity: 0.9 }).addTo(map);
    L.circleMarker(t.punti[0], { radius: 7, color: "#fff", weight: 3, fillColor: "#16a34a", fillOpacity: 1 }).addTo(map).bindTooltip("Partenza");
    L.circleMarker(t.punti[t.punti.length - 1], { radius: 7, color: "#fff", weight: 3, fillColor: "#0f172a", fillOpacity: 1 }).addTo(map).bindTooltip("Arrivo");
    map.fitBounds(line.getBounds(), { padding: [24, 24] });
    return () => map.remove();
  }, [t, color]);
  if (t === false) return null;
  if (!t) return <div className={`${height} animate-pulse rounded-3xl bg-black/5`} />;
  return <div data-testid="course-map"><div ref={box} className={`${height} isolate z-0 w-full overflow-hidden rounded-3xl`} />{t.profilo && <Profile values={t.profilo} km={t.distanza_km} color={color} />}</div>;
}

// Presentazione pubblica dei percorsi: dati inseriti una sola volta in Event Race; i campi vuoti non compaiono.
export function Courses({ percorsi, quote = [], color, enroll, extra = {} }) {
  const [sel, setSel] = useState(percorsi[0]?.id); const p = percorsi.find((x) => x.id === sel) || percorsi[0];
  if (!p) return null;
  const e = extra[p.id] || {}; const g = p.gpx; const qs = quote.filter((q) => q.percorso_id === p.id); const min = qs.length ? Math.min(...qs.map((q) => q.prezzo)) : null;
  const up = p.dislivello_m || g?.dislivello_pos; const down = p.dislivello_neg_m || g?.dislivello_neg;
  const facts = [[Footprints, "Distanza", p.distanza_km ? `${num(p.distanza_km)} km` : null], [Mountain, "Dislivello", up ? `+${up} m${down ? ` / −${down} m` : ""}` : null], [Clock, "Partenza", e.orario || (p.partenza && /T\d\d:\d\d/.test(p.partenza) ? `ore ${p.partenza.slice(11, 16)}` : p.partenza)],
    [Timer, "Tempo massimo", p.tempo_max], [MapPin, "Da", p.luogo_partenza], [MapPin, "A", p.luogo_arrivo], [Mountain, "Altitudine", (p.alt_min_m ?? g?.alt_min) != null && (p.alt_max_m ?? g?.alt_max) != null ? `${p.alt_min_m ?? g.alt_min}–${p.alt_max_m ?? g.alt_max} m` : null], [Footprints, "Terreno", p.terreno]].filter((f) => f[2]);
  const links = p.link || []; const emb = links.map(embedUrl).find(Boolean);
  return (
    <div data-testid="site-courses">
      {percorsi.length > 1 && <div className="mb-8 flex flex-wrap gap-2" role="tablist" aria-label="Scegli il percorso">{percorsi.map((x) => <button key={x.id} type="button" role="tab" aria-selected={x.id === p.id} onClick={() => setSel(x.id)} data-testid={`site-course-tab-${x.nome}`}
        className="rounded-full px-5 py-2.5 text-sm font-bold transition-colors" style={x.id === p.id ? { background: "var(--acc)", color: "var(--acc-ink)" } : { background: "var(--acc-soft)", color: "var(--acc-text)" }}>{x.nome}{x.distanza_km ? ` · ${num(x.distanza_km)} km` : ""}</button>)}</div>}
      <article className="grid gap-10 lg:grid-cols-5" data-testid={`site-course-${p.nome}`}>
        <div className="lg:col-span-2">
          {p.immagine_url && <img src={fileUrl(p.immagine_url)} alt={p.nome} loading="lazy" className="mb-6 aspect-[4/3] w-full rounded-3xl object-cover" data-testid="course-image" />}
          <p className="text-xs font-bold uppercase tracking-[0.2em]" style={{ color: "var(--acc-text)" }}>{[p.tipologia, p.competitivo ? "Competitiva" : null].filter(Boolean).join(" · ") || "Percorso"}</p>
          <h3 className="mt-2 text-3xl font-extrabold tracking-tight sm:text-4xl" style={DISPLAY}>{p.nome}</h3>
          {(e.descrizione || p.descrizione) && <Rich as="p" text={e.descrizione || p.descrizione} className="mt-4 leading-relaxed opacity-80" />}
          {facts.length > 0 && <dl className="mt-6 grid grid-cols-2 gap-x-6 gap-y-5">{facts.map(([I, l, v]) => <div key={l}><dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider opacity-60"><I className="h-3.5 w-3.5" />{l}</dt><dd className="mt-0.5 text-lg font-bold" style={DISPLAY}>{v}</dd></div>)}</dl>}
          <div className="mt-8 flex flex-wrap items-center gap-3">{enroll}{min != null && <span className="text-sm opacity-70">da <b className="text-lg">{eur(min)}</b></span>}</div>
          <div className="mt-5 flex flex-wrap gap-2 text-sm font-semibold">
            {g && <a href={`${API}/public/race/track/${g.id}/gpx`} className="inline-flex h-10 items-center gap-2 rounded-full border border-current/20 px-4 hover:bg-black/5" style={{ borderColor: "color-mix(in srgb, currentColor 20%, transparent)" }} data-testid="course-gpx"><Download className="h-4 w-4" />Scarica GPX</a>}
            {links.map((l, i) => <a key={i} href={l.url} target="_blank" rel="noreferrer" className="inline-flex h-10 items-center gap-2 rounded-full px-4 hover:bg-black/5" style={{ border: "1px solid color-mix(in srgb, currentColor 20%, transparent)" }} data-testid={`course-link-${l.tipo}`}><ExternalLink className="h-4 w-4" />{l.titolo || (l.tipo === "altro" ? "Visualizza percorso" : `Apri su ${LINK_LABEL[l.tipo]}`)}</a>)}
          </div>
        </div>
        <div className="lg:col-span-3">
          {g ? <RouteMap tid={g.id} color={color} /> : emb ? <iframe title={`Mappa ${p.nome}`} src={emb} loading="lazy" className="h-72 w-full rounded-3xl border-0 sm:h-96" data-testid="course-embed" /> : null}
          {p.profilo_url && <img src={fileUrl(p.profilo_url)} alt={`Profilo altimetrico ${p.nome}`} loading="lazy" className="mt-4 w-full rounded-2xl" data-testid="course-profile-image" />}
        </div>
      </article>
    </div>);
}
