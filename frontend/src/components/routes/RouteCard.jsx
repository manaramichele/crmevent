import { useEffect, useState } from "react";
import QRCode from "qrcode";
import { fileUrl, StatusBadge } from "@/components/crm";
import RouteMapDialog, { parseGpx } from "@/components/RouteMapDialog";
import { Download, ExternalLink, FileText, Maximize2, Navigation } from "lucide-react";

const W = 640, H = 400, PAD = 40;
const unit = ([lat, lon]) => {
  const r = (Math.max(-85, Math.min(85, lat)) * Math.PI) / 180;
  return [((lon + 180) / 360) * 256, ((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2) * 256];
};

// Anteprima leggera: poche immagini OpenStreetMap + tracciato disegnato sopra (nessuna mappa interattiva).
export function buildPreview(track, waypoints) {
  const all = [...track, ...waypoints.map((w) => w.latlng)].map(unit);
  if (!all.length) return null;
  const xs = all.map((p) => p[0]), ys = all.map((p) => p[1]);
  const [minX, maxX, minY, maxY] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  let z = 17;
  while (z > 1 && ((maxX - minX) * 2 ** z > W - 2 * PAD || (maxY - minY) * 2 ** z > H - 2 * PAD)) z -= 1;
  const k = 2 ** z, ox = ((minX + maxX) / 2) * k - W / 2, oy = ((minY + maxY) / 2) * k - H / 2;
  const px = (p) => { const [x, y] = unit(p); return [x * k - ox, y * k - oy]; };
  const tiles = [];
  for (let tx = Math.floor(ox / 256); tx <= Math.floor((ox + W) / 256); tx += 1) {
    for (let ty = Math.floor(oy / 256); ty <= Math.floor((oy + H) / 256); ty += 1) {
      if (ty >= 0 && ty < k) tiles.push({ url: `https://tile.openstreetmap.org/${z}/${((tx % k) + k) % k}/${ty}.png`, x: tx * 256 - ox, y: ty * 256 - oy });
    }
  }
  const step = Math.max(1, Math.ceil(track.length / 600));
  const line = track.filter((_, i) => i % step === 0 || i === track.length - 1).map((p) => px(p).map((v) => v.toFixed(1)).join(",")).join(" ");
  return { tiles, line, start: track.length ? px(track[0]) : null, end: track.length > 1 ? px(track[track.length - 1]) : null,
    wpts: waypoints.map((w) => ({ p: px(w.latlng), name: w.name })) };
}

const cache = new Map();
const loadGpx = (url) => {
  if (!cache.has(url)) {
    cache.set(url, fetch(fileUrl(url), { credentials: "include" }).then((r) => { if (!r.ok) throw new Error("gpx"); return r.text(); })
      .then((t) => { const g = parseGpx(t); return buildPreview(g.track, g.waypoints); }).catch(() => null));
  }
  return cache.get(url);
};

const Pin = ({ p, color, label, title }) => (
  <g><title>{title}</title><circle cx={p[0]} cy={p[1]} r="11" fill={color} stroke="#fff" strokeWidth="2.5" />
    <text x={p[0]} y={p[1] + 4} textAnchor="middle" fontSize="11" fontWeight="700" fill="#fff">{label}</text></g>
);

function RoutePreview({ gpxUrl, onOpen, name }) {
  const [pv, setPv] = useState(undefined);
  useEffect(() => { let on = true; loadGpx(gpxUrl).then((x) => on && setPv(x)); return () => { on = false; }; }, [gpxUrl]);
  if (pv === null) return null; // GPX non leggibile: nessuna mappa non corrispondente
  return (
    <button type="button" onClick={onOpen} className="relative block w-full bg-slate-100 print:pointer-events-none" aria-label={`Apri la mappa di ${name}`} data-testid="route-preview">
      <svg viewBox={`0 0 ${W} ${H}`} className="block w-full h-auto" role="img">
        {pv && pv.tiles.map((t) => <image key={t.url} href={t.url} x={t.x} y={t.y} width="256.5" height="256.5" />)}
        {pv && pv.line && <><polyline points={pv.line} fill="none" stroke="#fff" strokeWidth="8" strokeLinejoin="round" strokeLinecap="round" opacity="0.9" />
          <polyline points={pv.line} fill="none" stroke="#0d9488" strokeWidth="4.5" strokeLinejoin="round" strokeLinecap="round" /></>}
        {pv && pv.wpts.map((w, i) => <g key={i}><title>{w.name || "Punto"}</title><circle cx={w.p[0]} cy={w.p[1]} r="6" fill="#f59e0b" stroke="#fff" strokeWidth="2" /></g>)}
        {pv && pv.end && <Pin p={pv.end} color="#dc2626" label="A" title="Arrivo" />}
        {pv && pv.start && <Pin p={pv.start} color="#16a34a" label="P" title="Partenza" />}
      </svg>
      {pv === undefined && <span className="absolute inset-0 flex items-center justify-center text-sm text-slate-400">Caricamento anteprima…</span>}
      <span className="absolute bottom-1 right-1.5 rounded bg-white/80 px-1 text-[9px] text-slate-600">© OpenStreetMap</span>
      <span className="absolute top-2 right-2 rounded-md bg-white/90 p-1.5 text-slate-700 shadow-sm print:hidden"><Maximize2 className="w-4 h-4" /></span>
    </button>
  );
}

const btn = "inline-flex items-center justify-center gap-1.5 rounded-lg px-3.5 h-11 sm:h-9 text-sm font-semibold transition-colors";
const btnSoft = `${btn} border border-slate-300 bg-white text-slate-700 hover:bg-slate-50`;

export function RouteCard({ m, eventId, autoOpen = false, printQr = false }) {
  const [open, setOpen] = useState(autoOpen && !!m.gpx_url);
  const [qr, setQr] = useState("");
  const gmaps = m.google_maps_url || (m.url_esterno && m.url_esterno.includes("google.") ? m.url_esterno : "");
  const link = gmaps || (m.gpx_url && eventId ? `${window.location.origin}/evento/${eventId}?percorso=${m.id}` : "");
  useEffect(() => { if (printQr && link) QRCode.toDataURL(link, { margin: 1, width: 200 }).then(setQr).catch(() => setQr("")); }, [printQr, link]);
  return (
    <div className="border border-slate-200 rounded-xl overflow-hidden bg-white break-inside-avoid" data-testid={`route-card-${m.id}`}>
      {m.gpx_url ? <RoutePreview gpxUrl={m.gpx_url} name={m.nome} onOpen={() => setOpen(true)} />
        : m.immagine_url ? <img src={fileUrl(m.immagine_url)} alt={m.nome} className="w-full max-h-72 object-cover" /> : null}
      <div className="p-4">
        <div className="flex items-start justify-between gap-2">
          <div className="font-semibold text-slate-900" data-testid="route-card-name">{m.nome}</div>
          {m.distanza != null && m.distanza !== "" && <StatusBadge color="tiffany">{m.distanza} km</StatusBadge>}
        </div>
        {m.tipologia && <div className="mt-1"><StatusBadge color="gray">{m.tipologia}</StatusBadge></div>}
        {m.descrizione && <p className="text-sm text-slate-600 mt-1.5 whitespace-pre-wrap">{m.descrizione}</p>}
        {m.note && <p className="mt-2 rounded-md bg-amber-50 border border-amber-200 px-3 py-2 text-sm text-amber-900 whitespace-pre-wrap" data-testid="route-card-note">{m.note}</p>}
        <div className="flex flex-wrap gap-2 mt-3 print:hidden">
          {m.gpx_url && <button type="button" onClick={() => setOpen(true)} className={`${btn} bg-tiffany hover:bg-tiffany-hover text-slate-900`} data-testid="route-open-map"><Maximize2 className="w-4 h-4" />Apri mappa</button>}
          {gmaps && <a href={gmaps} target="_blank" rel="noreferrer" className={m.gpx_url ? btnSoft : `${btn} bg-tiffany hover:bg-tiffany-hover text-slate-900`} data-testid="route-open-gmaps"><Navigation className="w-4 h-4" />Apri in Google Maps</a>}
          {m.gpx_url && <a href={fileUrl(m.gpx_url)} download className={btnSoft} data-testid="route-download-gpx"><Download className="w-4 h-4" />Scarica GPX</a>}
          {m.pdf_url && <a href={fileUrl(m.pdf_url)} target="_blank" rel="noreferrer" className={btnSoft}><FileText className="w-4 h-4" />PDF</a>}
          {m.url_esterno && !m.url_esterno.includes("google.") && <a href={m.url_esterno} target="_blank" rel="noreferrer" className={btnSoft}><ExternalLink className="w-4 h-4" />Link</a>}
        </div>
        {printQr && link && (
          <div className="hidden print:flex items-center gap-3 mt-3" data-testid="route-print-link">
            {qr && <img src={qr} alt="QR mappa" className="w-24 h-24" />}
            <div className="text-xs text-slate-600 min-w-0"><div className="font-semibold">Apri la mappa dallo smartphone</div><a href={link} className="text-tiffany-fg underline break-all">{link}</a></div>
          </div>
        )}
      </div>
      {open && <RouteMapDialog open onOpenChange={setOpen} gpxUrl={m.gpx_url} title={m.nome} />}
    </div>
  );
}
