import { useState, useRef, useEffect } from "react";
import { NavLink, useNavigate, useLocation } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import api from "@/lib/api";
import { useArea, setArea } from "@/lib/area";
import {
  LayoutDashboard, Headset, Lock, Zap, Store, Video, CalendarDays, Building2, Users, UserCog, RadioTower, Handshake, Contact,
  ListChecks, BellRing, Settings, ChevronLeft, Search, LogOut, Menu, X, CircleUserRound, Inbox, LifeBuoy, BedDouble, CreditCard, Sparkles, AlertTriangle, ShieldCheck, ScrollText, Megaphone, CalendarRange, SlidersHorizontal, BadgeEuro, Coins, MailCheck, LayoutTemplate, HelpCircle, Cookie, MessageSquareWarning, Map as MapIcon, Film, Boxes, ReceiptText, Home, Trophy,
  Flag, Globe,
} from "lucide-react";
import { useRaceStatus, rp, wp } from "@/lib/race";
import { can, isOrgAdmin, planBlocks } from "@/lib/perms";
import { StatusBadge } from "@/components/crm";
import SupportChat from "@/components/SupportChat";
import PlanLimitDialog from "@/components/PlanLimitDialog";
import { UsageNotice } from "@/components/UsageMeter";
import TrialButton from "@/components/TrialButton";
import SupportBanner from "@/components/SupportBanner";
import WelcomeDemo from "@/components/WelcomeDemo";
import { CalendarReturnHandler } from "@/components/GoogleCalendarCard";
import SupportButton from "@/components/SupportButton";
import { TutorialHint } from "@/components/Onboarding";
import AreaSwitch from "@/components/AreaSwitch";
import { NewsButton, useNewsState } from "@/components/NewsWidgets";


const MODULE_PATHS = ["/marketplace", "/control-room", "/event-planner", "/event-map", "/organizzazione"];
import { canGantt } from "@/components/gantt/util";
const isVolUser = (u) => u && (u.role === "staff" || u.role === "volunteer");

const ORG_NAV = [
  { to: "/app", label: "Dashboard", icon: LayoutDashboard, end: true, id: "dashboard", perm: "dashboard" },
  { to: "/azioni-rapide", label: "Azioni rapide", icon: Zap, id: "azioni-rapide", perm: "*" },
  { to: "/eventi", label: "Eventi", icon: CalendarDays, id: "eventi", perm: "eventi" },
  { to: "/staff-volontari", label: "Staff / Volontari", icon: UserCog, id: "staff-volontari", perm: "staff" },
  { to: "/sponsor", label: "Sponsor & Partner", icon: Handshake, id: "sponsor", perm: "sponsor" },
  { to: "/aziende", label: "Aziende", icon: Building2, id: "aziende", perm: "aziende" },
  { to: "/ospitalita", label: "Ospitalità & Pasti", icon: BedDouble, id: "ospitalita", perm: "ospitalita" },
  { to: "/marketplace", label: "Marketplace", icon: Store, id: "marketplace", perm: "*" },
];
// Moduli operativi: lucchetto se il modulo non è attivo per l'organizzazione (la pagina guida all'attivazione).
const PLANNER_NAV = [
  { to: "/event-planner", label: "Event Planner", icon: MapIcon, id: "event-planner", perm: "planner", module: "planner" },
  { to: "/event-map", label: "Event Map", icon: Film, id: "event-map", perm: "eventmap", module: "eventmap" },
];
const CR_NAV = [{ to: "/control-room", label: "Control Room", icon: RadioTower, id: "control-room", perm: "controlroom", module: "controlroom" }];
const ORGANIZATION_NAV = [
  { to: "/organizzazione/moduli", label: "Moduli e Attivazioni", icon: Boxes, id: "org-moduli", perm: "admin" },
];
// Gestione organizzazione: nel menu profilo in alto a destra (non nella sidebar).
const PROFILE_ORG_NAV = [
  { to: "/organizzazione/utenti", label: "Utenti e Permessi", icon: Users, id: "org-utenti", perm: "admin" },
  { to: "/impostazioni", label: "Impostazioni", icon: Settings, id: "impostazioni", perm: "admin" },
];
// Voce di supporto fissata in fondo alla sidebar: sempre visibile a tutti i membri, indipendente da piano e permessi.
const FOOTER_NAV = [{ to: "/segnalazioni", label: "Segnalazioni e richieste", icon: MessageSquareWarning, id: "segnalazioni", badge: "ticketsUnread" }];

const navFor = (u, items, access, superPlan = false) => items.flatMap((n) => {
  const off = n.module && access && access[n.module] === false;
  const m = off ? { ...n, locked: true, lockTitle: "Modulo non attivo: aprilo per attivarlo" } : n;
  if (n.perm === "*") return [m];
  if (n.perm === "gantt") return canGantt(u) ? [m] : [];
  // Super Admin: lucchetto sulle sezioni non incluse nel piano dell'org selezionata (resta comunque apribile).
  if (n.perm !== "admin" && (superPlan ? planBlocks({ ...u, role: "viewer" }, n.perm) : planBlocks(u, n.perm))) return [{ ...m, locked: true, lockTitle: "Non incluso nel piano dell'organizzazione" }];
  return (n.perm === "admin" ? isOrgAdmin(u) : can(u, n.perm, "view")) ? [m] : [];
});
const orgGroups = (u, access, iscrittiOn, isSuper = false, asdOn = false, superPlan = false, race = null) => [
  { items: withIscritti(navFor(u, ORG_NAV, access, superPlan), iscrittiOn, asdOn) },
  { title: "Event Planner & Event Map", id: "planner", items: navFor(u, PLANNER_NAV, access, superPlan) },
  { title: "Event Web & Event Race", id: "race", items: [
    ...(race?.web?.visible && race.is_admin ? [{ to: race.web.can_manage ? wp("", race) : "/marketplace", label: "Event Web", icon: Globe, id: "web", perm: "*", end: true, locked: !race.web.can_manage, lockTitle: "Modulo non attivo: contatta l'assistenza CRMEvent per attivarlo", activeIf: (l) => l.pathname === "/event-web" || (!!race.slug && l.pathname.startsWith(`/${race.slug}/gestione/web`)) }] : []),
    ...(race?.visible && race.is_admin ? [{ to: race.can_manage ? rp("", race) : "/marketplace", label: "Event Race", icon: Flag, id: "race", perm: "*", end: true, locked: !race.can_manage, lockTitle: "Modulo non attivo: contatta l'assistenza CRMEvent per attivarlo", activeIf: (l) => l.pathname.startsWith("/race") || (!!race.slug && l.pathname.startsWith(`/${race.slug}/gestione/race`)) }] : []),
  ] },
  // Control Room compare solo se il Super Admin l'ha reso visibile per l'organizzazione attiva.
  { title: "Control Room", id: "controlroom", items: access?.controlroom_visible ? navFor(u, CR_NAV, access, superPlan) : [] },
  { title: "Organizzazione", id: "organizzazione", items: navFor(u, isSuper ? ORGANIZATION_NAV.filter((n) => n.id !== "org-moduli") : ORGANIZATION_NAV, access, superPlan) },
].filter((g) => g.items.length);

// Moduli Marketplace attivi: voce di menu dopo "Aziende".
const ISCRITTI_NAV = { to: "/iscritti", label: "Elenco Iscritti", icon: Contact, id: "iscritti", perm: "*" };
const ASD_NAV = { to: "/associazione", label: "Gestione Società", icon: Trophy, id: "associazione", perm: "*" };
const withIscritti = (items, on, asdOn) => {
  const extra = [on && ISCRITTI_NAV, asdOn && ASD_NAV].filter(Boolean);
  if (!extra.length) return items;
  const i = items.findIndex((n) => n.id === "aziende");
  return i < 0 ? [...items, ...extra] : [...items.slice(0, i + 1), ...extra, ...items.slice(i + 1)];
};

// Extra platform-administration group, only for Super Admin.
const PLATFORM_NAV = [
  { to: "/piattaforma", label: "Dashboard", icon: ShieldCheck, id: "piattaforma", end: true, activeIf: (l) => l.pathname === "/piattaforma" || l.pathname.startsWith("/piattaforma/org/") },
  { to: "/piattaforma/assistenza-video", label: "Prenotazioni assistenza", icon: Headset, id: "assistenza-video", badge: "assistenza" },
  { to: "/piattaforma/demo", label: "Prenotazioni demo", icon: CalendarDays, id: "piattaforma-demo", badge: "demo" },
  { to: "/piattaforma/richieste-demo", label: "Richieste demo", icon: Inbox, id: "piattaforma-richieste-demo" },
  { to: "/piattaforma/marketplace", label: "Marketplace", icon: Store, id: "piattaforma-marketplace" },
  { to: "/piattaforma/modelli-pipeline", label: "Modelli Cronoprogramma", icon: LayoutTemplate, id: "modelli-pipeline" },
  { to: "/piattaforma/messaggi", label: "Messaggi", icon: BellRing, id: "messaggi" },
  { to: "/piattaforma/novita", label: "Novità", icon: Sparkles, id: "piattaforma-novita" },
  { to: "/piattaforma/partner", label: "Partner", icon: Handshake, id: "piattaforma-partner" },
  { to: "/piattaforma/segnalazioni", label: "Segnalazioni e richieste", icon: MessageSquareWarning, id: "piattaforma-segnalazioni", badge: "tickets" },
  { to: "/piattaforma/privacy-cookie", label: "Privacy e Cookie", icon: Cookie, id: "piattaforma-privacy-cookie" },
  { to: "/piattaforma/documenti-contrattuali", label: "Documenti contrattuali", icon: ScrollText, id: "piattaforma-contratti" },
  { to: "/piattaforma/calendario-eventi-italia", label: "Calendario Eventi Italia", icon: CalendarDays, id: "piattaforma-calendario-italia" },
  { to: "/piattaforma/preferenze-volontari", label: "Recupero preferenze volontari", icon: CalendarDays, id: "piattaforma-preferenze" },
  { to: "/piattaforma/integrazione-referenti", label: "Integrazione referenti", icon: Building2, id: "piattaforma-referenti" },
  { to: "/supporto", label: "Supporto", icon: LifeBuoy, id: "supporto" },
  { to: "/audit", label: "Audit Log", icon: ScrollText, id: "audit" },
];

const PLATFORM_PATHS = ["/piattaforma", "/supporto", "/audit"];

const MARKETING_NAV = [
  { to: "/marketing/organizzatori", label: "Lead organizzatori", icon: Building2, id: "organizzatori" },
  { to: "/marketing/brevo", label: "Marketing", icon: MailCheck, id: "marketing-brevo" },
  { to: "/marketing/home-page", label: "Home Page", icon: Home, id: "marketing-home-page" },
  { to: "/marketing/social", label: "Social", icon: Megaphone, id: "social" },
  { to: "/marketing/calendario", label: "Calendario editoriale", icon: CalendarRange, id: "social-calendario" },
  { to: "/marketing/impostazioni", label: "Impostazioni Social", icon: SlidersHorizontal, id: "social-impostazioni" },
  { to: "/marketing/admin", label: "Fatturazione e integrazioni", icon: ReceiptText, id: "marketing-admin" },
];

function OrgSwitcher({ orgs, actingOrgId, onChange }) {
  return (
    <div className="flex items-center gap-2 h-10 px-3 rounded-lg border border-amber-200 bg-amber-50" data-testid="org-switcher">
      <Building2 className="w-4 h-4 text-amber-600 shrink-0" />
      <span className="hidden md:block text-xs text-amber-700 font-medium whitespace-nowrap">Org attiva</span>
      <select
        data-testid="org-switcher-select"
        value={actingOrgId || ""}
        onChange={(e) => onChange(e.target.value)}
        className="bg-transparent text-sm font-semibold text-amber-900 outline-none max-w-[180px] cursor-pointer"
      >
        {orgs.length === 0 && <option value="">Nessuna organizzazione</option>}
        {orgs.map((o) => <option key={o.id} value={o.id}>{o.nome}</option>)}
      </select>
    </div>
  );
}

function trialInfo(s) {
  if (!s?.enabled) return null;
  if (s.mode === "trial" && !s.purchased) {
    const n = s.days_left;
    return { urgent: n <= 3, text: `Prova gratuita · ${n === 1 ? "Ti resta 1 giorno" : `Ti restano ${n} giorni`}`, short: `${n}g` };
  }
  if (s.mode === "suspended") return { expired: true, urgent: true, text: "Abbonamento sospeso – Contatta l'assistenza CRMEvent", short: "Sospeso" };
  if (s.mode === "expired" || s.mode === "canceled") return { expired: true, urgent: true, text: s.mode === "expired" ? "Prova terminata – Scegli il tuo piano" : "Abbonamento terminato – Scegli il tuo piano", short: "Prova terminata" };
  if (s.mode === "past_due") return { urgent: true, text: "Pagamento non riuscito – Aggiorna il metodo di pagamento", short: "Pagamento" };
  return null;
}

function TrialChip({ s, onCta, mobile }) {
  const t = trialInfo(s);
  if (!t) return null;
  const tone = t.expired ? "bg-red-50 text-red-800 ring-red-200" : t.urgent ? "bg-amber-50 text-amber-900 ring-amber-300" : "bg-[#0ABAB5]/10 text-slate-800 ring-[#0ABAB5]/40";
  const cta = <button type="button" onClick={onCta} data-testid={mobile ? "trial-cta-mobile" : "trial-cta"} className="shrink-0 h-8 px-3 rounded-lg bg-[#0ABAB5] text-slate-900 text-xs font-semibold transition-[background-color,transform] hover:bg-[#09A8A3] active:scale-[0.98]">Scopri i piani</button>;
  if (mobile) return (
    <div className={`md:hidden flex items-center gap-2 px-3 py-2 text-xs font-semibold ring-1 ring-inset ${tone}`} data-testid="trial-banner-mobile">
      {t.urgent && <AlertTriangle className="w-3.5 h-3.5 shrink-0" />}<span className="flex-1 min-w-0 truncate">{t.text}</span>{cta}
    </div>
  );
  return (
    <div className={`hidden md:flex items-center gap-2 h-10 pl-3 pr-1 rounded-lg ring-1 ${tone} min-w-0`} data-testid="trial-chip">
      {t.urgent && <AlertTriangle className="w-4 h-4 shrink-0" />}<span className="text-sm font-semibold truncate" data-testid="trial-chip-text"><span className="hidden xl:inline">{t.text}</span><span className="xl:hidden">{t.short}</span></span>{cta}
    </div>
  );
}

function TrialBanner() {
  // Modello a crediti: la piattaforma base è gratuita. Nessun banner di prova/abbonamento.
  return null;
}

function Logo({ collapsed }) {
  return collapsed ? (
    <img src="/icon-crmevent.png?v=5" alt="CRMEvent" className="w-10 h-10 rounded-lg mx-auto" />
  ) : (
    <img src="/logo-crmevent.png?v=5" alt="CRMEvent" className="h-10 w-auto" />
  );
}

export function GlobalSearch() {
  const [q, setQ] = useState("");
  const [res, setRes] = useState([]);
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  const nav = useNavigate();

  useEffect(() => {
    const h = (e) => { if (box.current && !box.current.contains(e.target)) setOpen(false); };
    document.addEventListener("mousedown", h);
    return () => document.removeEventListener("mousedown", h);
  }, []);

  useEffect(() => {
    if (q.length < 2) { setRes([]); return; }
    const t = setTimeout(async () => {
      try { const { data } = await api.get("/search", { params: { q } }); setRes(data.results); setOpen(true); } catch {}
    }, 250);
    return () => clearTimeout(t);
  }, [q]);

  const routeFor = { evento: "/eventi", azienda: "/aziende", persona: "/staff-volontari" };

  return (
    <div ref={box} className="relative w-full max-w-md">
      <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
      <input
        data-testid="global-search-input"
        value={q} onChange={(e) => setQ(e.target.value)} onFocus={() => q.length >= 2 && setOpen(true)}
        placeholder="Cerca..."
        className="w-full h-10 pl-9 pr-3 rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:border-tiffany focus:ring-2 focus:ring-tiffany/30 outline-none text-sm transition-all"
      />
      {open && res.length > 0 && (
        <div className="absolute right-0 mt-2 w-full sm:w-[22rem] max-w-[calc(100vw-1rem)] bg-white border border-slate-200 rounded-lg shadow-lg z-50 overflow-hidden">
          {res.map((r) => (
            <button key={`${r.tipo}-${r.id}`} data-testid={`search-result-${r.id}`}
              onClick={() => { nav(routeFor[r.tipo] || "/"); setOpen(false); setQ(""); }}
              className="w-full flex items-center gap-3 px-4 py-2.5 hover:bg-slate-50 text-left transition-colors">
              <StatusBadge color="tiffany">{r.tipo}</StatusBadge>
              <div className="min-w-0">
                <div className="text-sm font-medium text-slate-800 truncate">{r.label}</div>
                {r.sub && <div className="text-xs text-slate-400 truncate">{r.sub}</div>}
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function Notifications() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState({ count: 0, items: [] });
  const news = useNewsState();
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  useEffect(() => {
    const load = async () => { try { const { data } = await api.get(canGantt(user) ? "/gantt/notifications" : "/notifications"); setData(data); } catch {} };
    load();
    const iv = setInterval(load, 60000);
    const h = (e) => { if (box.current && !box.current.contains(e.target)) setOpen(false); };
    document.addEventListener("mousedown", h);
    return () => { document.removeEventListener("mousedown", h); clearInterval(iv); };
  }, [user?.org_role, user?.active_org_id]); // eslint-disable-line react-hooks/exhaustive-deps
  const openItem = async (it) => {
    setOpen(false);
    try { await api.post("/gantt/notifications/read", { id: it.id }); } catch {}
    setData((d) => ({ count: Math.max(0, d.count - (it.read ? 0 : 1)), items: d.items.map((x) => (x.id === it.id ? { ...x, read: true } : x)) }));
    navigate(`/app?evento=${it.event_id}&attivita=${it.task_id}`);
  };
  const readAll = async () => { try { await api.post("/gantt/notifications/read", {}); setData((d) => ({ count: 0, items: d.items.map((x) => ({ ...x, read: true })) })); } catch {} };
  return (
    <div ref={box} className="relative">
      <button data-testid="notifications-button" onClick={() => setOpen((o) => !o)}
        className="relative w-9 h-9 rounded-lg hover:bg-slate-100 flex items-center justify-center transition-colors">
        <BellRing className="w-5 h-5 text-slate-600" />
        {data.count + (news.count || 0) > 0 && (
          <span data-testid="notifications-count" className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 rounded-full bg-tiffany text-slate-900 text-[10px] font-bold flex items-center justify-center ring-2 ring-white">{Math.min(99, data.count + (news.count || 0))}</span>
        )}
      </button>
      {open && (
        <div className="absolute right-0 mt-2 w-80 max-sm:fixed max-sm:left-2 max-sm:right-2 max-sm:top-[4.75rem] max-sm:w-auto max-sm:max-h-[70dvh] max-sm:overflow-y-auto bg-white border border-slate-200 rounded-lg shadow-lg z-50 overflow-hidden" data-testid="notifications-panel">
          <div className="px-4 py-3 border-b border-slate-100 font-semibold text-sm text-slate-800 flex items-center justify-between">Notifiche{data.count > 0 && <button type="button" onClick={readAll} className="text-xs font-semibold text-tiffany-active hover:underline" data-testid="notifications-read-all">Segna tutte come lette</button>}</div>
          <button type="button" onClick={() => { setOpen(false); navigate("/novita"); }} data-testid="header-news-button" className="w-full flex items-center gap-2 px-4 py-3 border-b border-slate-100 text-left text-sm font-medium text-slate-800 hover:bg-slate-50">
            <Sparkles className="w-4 h-4 text-tiffany-active shrink-0" />Novità CRMEvent
            {news.count > 0 && <span data-testid="header-news-count" className="ml-auto min-w-[20px] h-5 px-1.5 rounded-full bg-red-500 text-white text-[11px] font-bold flex items-center justify-center">{news.count > 99 ? "99+" : news.count}</span>}
          </button>
          <div className="max-h-80 overflow-y-auto">
            {data.items.length === 0 ? (
              <div className="px-4 py-6 text-center text-sm text-slate-400">Nessuna notifica</div>
            ) : data.items.map((it) => it.task_id ? (
              <button key={it.id} type="button" onClick={() => openItem(it)} className={`block w-full text-left px-4 py-3 border-b border-slate-50 hover:bg-slate-50 ${it.read ? "opacity-60" : ""}`} data-testid={`notification-${it.id}`}>
                <div className="text-sm font-medium text-slate-800 flex items-start gap-2">{!it.read && <span className="mt-1.5 w-2 h-2 rounded-full bg-tiffany shrink-0" />}{it.title}</div>
                <div className="text-xs text-slate-500 line-clamp-2">{it.body}</div>
              </button>
            ) : (
              <div key={it.id} className="px-4 py-3 border-b border-slate-50 flex items-start gap-2">
                <StatusBadge color={it.tipo === "scaduto" ? "red" : "orange"}>{it.tipo === "scaduto" ? "Scaduto" : "Oggi"}</StatusBadge>
                <div className="text-sm text-slate-700">{it.titolo}<div className="text-xs text-slate-400">{it.scadenza}</div></div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default function Layout({ children }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const { user, logout, actingOrgId, setActingOrg } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const area = useArea(user);
  const [orgs, setOrgs] = useState([]);
  const [orgsLoaded, setOrgsLoaded] = useState(false);
  useEffect(() => {
    document.body.classList.add("app-shell");
    return () => document.body.classList.remove("app-shell");
  }, []);

  const isSuper = user?.role === "superadmin";
  // Contesto operativo: org dell'utente oppure org selezionata dal Super Admin nella tendina "Org attiva".
  const superOrg = isSuper && !!actingOrgId && localStorage.getItem("acting_org_id") === actingOrgId ? actingOrgId : null;
  const ctxOrg = isSuper ? superOrg : user?.org_id;
  const [iscrittiOn, setIscrittiOn] = useState(false);
  const [asdOn, setAsdOn] = useState(false);
  const [superSaas, setSuperSaas] = useState(null);
  // Se la pagina corrente non esiste nella nuova org, torna alla dashboard operativa.
  const leaveIf = (prefix, on) => { if (isSuper && !on && window.location.pathname.startsWith(prefix)) navigate("/app", { replace: true }); };
  useEffect(() => {
    if (!ctxOrg) { setIscrittiOn(false); return; }
    setIscrittiOn(false);
    api.get("/iscritti/status").then(({ data }) => { setIscrittiOn(!!data.active); leaveIf("/iscritti", !!data.active); }).catch(() => setIscrittiOn(false));
  }, [ctxOrg, location.pathname === "/marketplace"]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!ctxOrg || isVolUser(user)) { setAsdOn(false); return; }
    setAsdOn(false);
    api.get("/asd/status").then(({ data }) => { setAsdOn(!!data.active); leaveIf("/associazione", !!data.active); }).catch(() => setAsdOn(false));
  }, [ctxOrg, location.pathname === "/marketplace"]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!superOrg) { setSuperSaas(null); return; }
    setSuperSaas(null);
    api.get("/saas/me").then(({ data }) => setSuperSaas(data)).catch(() => setSuperSaas(null));
  }, [superOrg]);
  const [counts, setCounts] = useState({});
  const [rawAccess, setAccess] = useState(null);
  const accessOrg = isSuper ? actingOrgId : user?.org_id;
  const access = rawAccess?._org === accessOrg ? rawAccess : null;
  useEffect(() => {
    if (isVolUser(user) || (!isSuper && !user?.org_id)) { setAccess(null); return; }
    api.get("/org/modules/access").then(({ data }) => setAccess({ ...data, _org: accessOrg })).catch(() => setAccess(null));
  }, [isSuper, user?.org_id, actingOrgId, MODULE_PATHS.some((p) => location.pathname.startsWith(p)) ? location.pathname : ""]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!isSuper) return undefined;
    const load = () => api.get("/platform/booking-counts").then(({ data }) => setCounts((c) => ({ ...c, ...data }))).catch(() => {});
    const loadTickets = () => api.get("/platform/tickets/count").then(({ data }) => setCounts((c) => ({ ...c, tickets: data.pending }))).catch(() => {});
    load();
    loadTickets();
    const t = setInterval(load, 60000);
    const t2 = setInterval(loadTickets, 30000);
    window.addEventListener("bookings:changed", load);
    window.addEventListener("tickets:changed", loadTickets);
    return () => { clearInterval(t); clearInterval(t2); window.removeEventListener("bookings:changed", load); window.removeEventListener("tickets:changed", loadTickets); };
  }, [isSuper]);
  useEffect(() => {
    if (isSuper || !user) return undefined;
    const load = () => { if (document.visibilityState === "visible") api.get("/tickets/unread-count").then(({ data }) => setCounts((c) => ({ ...c, ticketsUnread: data.unread }))).catch(() => {}); };
    load();
    const t = setInterval(load, 30000);
    window.addEventListener("tickets:unread-changed", load);
    window.addEventListener("focus", load);
    return () => { clearInterval(t); window.removeEventListener("tickets:unread-changed", load); window.removeEventListener("focus", load); };
  }, [isSuper, user]);
  const multiOrg = !isSuper && (user?.organizations?.length || 0) > 1;
  const showSwitcher = isSuper || multiOrg;

  useEffect(() => {
    if (isSuper) {
      // Ripristina e valida l'org attiva PRIMA di montare i contenuti: id non valido → ultima usata da questo utente → prima disponibile.
      api.get("/platform/organizations").then(({ data }) => {
        setOrgs(data);
        const ids = new Set(data.map((o) => o.id));
        // Fonte unica: l'header X-Org-Id legge localStorage, quindi stato React e localStorage devono coincidere.
        const stored = localStorage.getItem("acting_org_id");
        const last = localStorage.getItem(`last_org:${user.user_id}`);
        const target = ids.has(stored) ? stored : ids.has(actingOrgId) ? actingOrgId : ids.has(last) ? last : data[0]?.id || "";
        if (target !== stored || target !== actingOrgId) setActingOrg(target, false, stored || "");
      }).catch(() => {}).finally(() => setOrgsLoaded(true));
    } else if (multiOrg) {
      api.get("/my/organizations").then(({ data }) => {
        setOrgs(data);
        const activeId = user?.active_org_id || user?.org_id;
        const stored = localStorage.getItem("acting_org_id");
        const target = data.some((o) => o.id === stored) ? stored : activeId;
        if (target && (target !== stored || target !== actingOrgId)) setActingOrg(target, false);
      }).catch(() => {});
    }
  }, [isSuper, multiOrg]); // eslint-disable-line react-hooks/exhaustive-deps

  const validActing = orgs.some((o) => o.id === actingOrgId) && localStorage.getItem("acting_org_id") === actingOrgId;
  useEffect(() => {
    if (isSuper && validActing) localStorage.setItem(`last_org:${user.user_id}`, actingOrgId);
  }, [isSuper, validActing, actingOrgId, user?.user_id]);

  // Lock the underlying page (touch + normal scroll) while the mobile drawer is open,
  // iOS/Safari-safe, and restore the exact scroll position on close.
  useEffect(() => {
    if (!mobileOpen) return;
    const scrollY = window.scrollY;
    const body = document.body;
    const prev = {
      position: body.style.position, top: body.style.top, left: body.style.left,
      right: body.style.right, width: body.style.width, overflow: body.style.overflow,
    };
    body.style.position = "fixed";
    body.style.top = `-${scrollY}px`;
    body.style.left = "0";
    body.style.right = "0";
    body.style.width = "100%";
    body.style.overflow = "hidden";
    return () => {
      body.style.position = prev.position;
      body.style.top = prev.top;
      body.style.left = prev.left;
      body.style.right = prev.right;
      body.style.width = prev.width;
      body.style.overflow = prev.overflow;
      window.scrollTo(0, scrollY);
    };
  }, [mobileOpen]);

  const race = useRaceStatus(user, actingOrgId, location.pathname);
  const navGroups = isSuper
    ? [...orgGroups(superSaas?.enabled ? { ...user, saas: { ...superSaas, enabled: true } } : user, access, iscrittiOn, true, asdOn, !!superSaas?.enabled, race), { title: "Dashboard piattaforma", id: "platform", items: PLATFORM_NAV }, { title: "Marketing & Admin", id: "marketing-admin", items: MARKETING_NAV }]
    : orgGroups(user, access, iscrittiOn, false, asdOn, false, race);

  const isPlatformRoute = PLATFORM_PATHS.some((p) => location.pathname.startsWith(p));
  const gateForOrg = isSuper && !isPlatformRoute && (!orgsLoaded || !validActing);
  const activeOrgName = orgs.find((o) => o.id === actingOrgId)?.nome || user?.org_name;

  const renderLink = (n, onClick) => (
    <NavLink key={n.to} to={n.to} end={n.end} onClick={onClick} data-testid={`sidebar-link-${n.id}`} title={n.locked ? (n.lockTitle || "Non incluso nel tuo piano") : undefined}
      className={({ isActive: a }) => { const isActive = n.activeIf ? n.activeIf(location) : a; return (
        `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all ${
          isActive ? "bg-tiffany-light text-tiffany-fg" : n.locked ? "text-slate-400 hover:bg-slate-50" : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
        }`); }}>
      {({ isActive: a }) => { const isActive = n.activeIf ? n.activeIf(location) : a; return (<>
        <n.icon className={`w-5 h-5 shrink-0 ${isActive ? "text-tiffany-active" : ""}`} />
        {!(collapsed && !onClick) && <span className="truncate flex-1">{n.label}</span>}
        {n.locked && !(collapsed && !onClick) && <Lock className="w-3.5 h-3.5 shrink-0" data-testid={`sidebar-lock-${n.id}`} />}
        {n.badge && counts[n.badge] > 0 && <span className={`min-w-[20px] h-5 px-1.5 rounded-full text-[11px] font-bold flex items-center justify-center shrink-0 ${n.badge === "ticketsUnread" ? "bg-red-500 text-white" : "bg-tiffany text-slate-900"}`} aria-label={n.badge === "ticketsUnread" ? `${counts[n.badge]} aggiornamenti da leggere` : n.badge === "tickets" ? `${counts[n.badge]} richieste non chiuse` : `${counts[n.badge]} prenotazioni future`} data-testid={`sidebar-badge-${n.id}`}>{counts[n.badge]}</span>}
      </>); }}
    </NavLink>
  );

  const sidebar = (
    <aside className={`${collapsed ? "w-20" : "w-64"} shrink-0 bg-white border-r border-slate-200 h-screen sticky top-0 hidden lg:flex flex-col transition-all duration-300`}>
      <div className="h-16 flex items-center justify-between px-4 border-b border-slate-100">
        <button onClick={() => navigate("/")} data-testid="sidebar-logo-home" title="Vai al sito CRMEvent" className="flex items-center">
          <Logo collapsed={collapsed} />
        </button>
      </div>
      <nav className="flex-1 py-4 px-3 space-y-1 overflow-y-auto">
        {navGroups.map((g, gi) => (
          <div key={gi} className={gi > 0 ? "pt-4 mt-3 border-t border-slate-100" : ""}>
            {g.title && !collapsed && (
              <div className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400" data-testid={`nav-group-${g.id}`}>{g.title}</div>
            )}
            <div className="space-y-1">{g.items.map((n) => renderLink(n))}</div>
          </div>
        ))}
      </nav>
      <div className="shrink-0 px-3 pt-2 border-t border-slate-100" data-testid="sidebar-footer-nav">{FOOTER_NAV.map((n) => renderLink(n))}</div>
      <button onClick={() => setCollapsed((c) => !c)} data-testid="sidebar-toggle"
        className="m-3 h-9 rounded-lg hover:bg-slate-100 flex items-center justify-center text-slate-500 transition-colors">
        <ChevronLeft className={`w-5 h-5 transition-transform ${collapsed ? "rotate-180" : ""}`} />
      </button>
    </aside>
  );

  return (
    <div className="flex min-h-screen bg-white">
      {sidebar}
      {/* mobile sidebar */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/40 backdrop-blur-sm" onClick={() => setMobileOpen(false)} data-testid="mobile-drawer-overlay" />
          <aside className="absolute left-0 top-0 h-[100dvh] max-h-[100dvh] w-64 bg-white shadow-xl flex flex-col" data-testid="mobile-drawer">
            <div className="h-14 flex items-center justify-between px-3 shrink-0 border-b border-slate-100"><button onClick={() => { setMobileOpen(false); navigate("/"); }} data-testid="mobile-logo-home" className="flex items-center"><Logo /></button><button onClick={() => setMobileOpen(false)} data-testid="mobile-menu-close"><X className="w-6 h-6" /></button></div>
            {showSwitcher && <div className="sm:hidden px-3 pt-3 [&_select]:max-w-[150px]" data-testid="mobile-org-switcher"><OrgSwitcher orgs={orgs} actingOrgId={actingOrgId || user?.active_org_id || user?.org_id} onChange={(id) => { setActingOrg(id, !isSuper, actingOrgId); setMobileOpen(false); }} /></div>}
            <nav className="flex-1 min-h-0 overflow-y-auto overscroll-contain [-webkit-overflow-scrolling:touch] px-3 py-3 space-y-1 pb-[calc(env(safe-area-inset-bottom)+24px)]" data-testid="mobile-drawer-nav">
              {navGroups.map((g, gi) => (
                <div key={gi} className={gi > 0 ? "pt-3 mt-2 border-t border-slate-100" : ""}>
                  {g.title && <div className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400" data-testid={`mobile-nav-group-${g.id}`}>{g.title}</div>}
                  <div className="space-y-1">{g.items.map((n) => renderLink(n, () => setMobileOpen(false)))}</div>
                </div>
              ))}
            </nav>
            <div className="shrink-0 px-3 pt-2 pb-[calc(env(safe-area-inset-bottom)+12px)] border-t border-slate-100 bg-white" data-testid="mobile-footer-nav">{FOOTER_NAV.map((n) => renderLink(n, () => setMobileOpen(false)))}</div>
          </aside>
        </div>
      )}
      <div className="flex-1 min-w-0 flex flex-col">
        <div className="sticky top-0 z-40">
        {user?.support && <SupportBanner />}
        <header className="min-h-[4.5rem] py-2.5 pt-[max(0.625rem,env(safe-area-inset-top))] relative bg-white/90 backdrop-blur-md border-b border-slate-200 flex items-center gap-1 sm:gap-1.5 px-2 sm:px-4 lg:px-6" data-testid="app-header">
          <button className="lg:hidden w-10 h-10 shrink-0 flex items-center justify-center rounded-lg hover:bg-slate-100" onClick={() => setMobileOpen(true)} data-testid="mobile-menu-button" aria-label="Menu"><span className="relative"><Menu className="w-5 h-5" />{counts.ticketsUnread > 0 && <span className="absolute -top-1 -right-1 w-2.5 h-2.5 rounded-full bg-red-500 ring-2 ring-white" data-testid="mobile-menu-unread-dot" />}</span></button>
          {showSwitcher && <div className="hidden sm:block"><OrgSwitcher orgs={orgs} actingOrgId={actingOrgId || user?.active_org_id || user?.org_id} onChange={(id) => setActingOrg(id, !isSuper, actingOrgId)} /></div>}
          {!isSuper && <TrialButton saas={user?.saas} />}
          <div className="flex-1 min-w-0" />
          {!isSuper && user?.saas?.mode === "past_due" && <TrialChip s={user?.saas} onCta={() => navigate("/profilo?tab=abbonamento")} />}
          {!isSuper && (user?.support || (user?.saas?.enabled && user.saas.trial_active)) ? (
            <button type="button" onClick={() => window.dispatchEvent(new Event("welcome-demo:open"))} data-testid="header-demo-button" aria-label="Prenota una demo"
              className="shrink-0 inline-flex items-center gap-1.5 h-10 w-10 sm:w-auto justify-center sm:px-3 rounded-lg bg-[#0ABAB5] text-black text-sm font-semibold shadow-sm transition-[background-color,box-shadow,transform] duration-150 hover:bg-[#09A8A3] hover:shadow active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0ABAB5]/50 focus-visible:ring-offset-1">
              <Video className="w-4 h-4" aria-hidden="true" /><span className="hidden sm:inline">Prenota una demo</span>
            </button>
          ) : (
          <SupportButton user={user} />)}
          <div className="shrink-0">{isVolUser(user) ? <NewsButton /> : <Notifications />}</div>
          {!isVolUser(user) && <button type="button" onClick={() => window.dispatchEvent(new Event("support-chat:open"))} data-testid="header-assistant-button" title="Assistente CRMEvent" aria-label="Apri assistente CRMEvent"
            className="w-9 h-9 shrink-0 flex items-center justify-center rounded-lg hover:bg-slate-100 text-slate-600 transition-colors"><HelpCircle className="w-5 h-5" /></button>}
          <div className="relative shrink-0">
            <button data-testid="profile-button" onClick={() => setMenuOpen((o) => !o)} aria-label="Profilo" aria-expanded={menuOpen} className="flex items-center gap-1.5 h-9 min-w-9 px-1.5 rounded-lg hover:bg-slate-100 transition-colors">
              {user?.picture ? <img src={user.picture} alt="" className="w-6 h-6 rounded-full object-cover" /> : <CircleUserRound className="w-5 h-5 text-slate-600" />}
              <span className="hidden md:block text-sm font-medium text-slate-700 max-w-[120px] truncate">{user?.name}</span>
            </button>
            {menuOpen && <div className="fixed inset-0 z-40" onClick={() => setMenuOpen(false)} data-testid="profile-menu-overlay" />}
            {menuOpen && (
              <div className="absolute right-0 mt-2 w-60 max-w-[calc(100vw-1rem)] bg-white border border-slate-200 rounded-lg shadow-lg z-50 overflow-hidden" data-testid="profile-menu">
                <div className="px-4 py-3 border-b border-slate-100">
                  <div className="text-sm font-semibold text-slate-800 truncate">{user?.name}</div>
                  <div className="text-xs text-slate-400 truncate">{user?.email}</div>
                </div>
                <div className="px-4 pt-2.5 pb-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">Profilo personale</div>
                <button onClick={() => { setMenuOpen(false); navigate("/profilo"); }} data-testid="profilo-link" className="w-full flex items-center gap-2 px-4 py-2.5 text-sm text-slate-600 hover:bg-slate-50 transition-colors">
                  <CircleUserRound className="w-4 h-4" />Il mio profilo
                </button>
                <button onClick={() => { setMenuOpen(false); navigate("/account-sicurezza"); }} data-testid="account-security-link" className="w-full flex items-center gap-2 px-4 py-2.5 text-sm text-slate-600 hover:bg-slate-50 transition-colors">
                  <ShieldCheck className="w-4 h-4" />Account & Sicurezza
                </button>
                {!isSuper && !!user?.saas?.enabled && (user?.org_role === "admin_org" || !!user?.permissions?.subscription_manage) && (
                  <button onClick={() => { setMenuOpen(false); navigate("/abbonamento"); }} data-testid="subscription-link" className="w-full flex items-center gap-2 px-4 py-2.5 text-sm text-slate-600 hover:bg-slate-50 transition-colors">
                    <ReceiptText className="w-4 h-4" />Il mio abbonamento
                  </button>
                )}
                {(isSuper ? validActing : true) && navFor(user, PROFILE_ORG_NAV, null).length > 0 && (<>
                  <div className="px-4 pt-2.5 pb-1 text-[10px] font-bold uppercase tracking-wider text-slate-400 border-t border-slate-100">Gestione organizzazione</div>
                  {navFor(user, PROFILE_ORG_NAV, null).map((n) => (
                    <button key={n.id} onClick={() => { setMenuOpen(false); navigate(n.to); }} data-testid={`profile-menu-${n.id}`} className="w-full flex items-center gap-2 px-4 py-2.5 text-sm text-slate-600 hover:bg-slate-50 transition-colors">
                      <n.icon className="w-4 h-4" />{n.label}
                    </button>))}
                </>)}
                {!isSuper && <button onClick={() => { setMenuOpen(false); window.dispatchEvent(new Event("tutorial:open-index")); }} data-testid="tutorial-menu-link" className="sm:hidden w-full flex items-center gap-2 px-4 py-3 text-sm text-slate-600 hover:bg-slate-50 transition-colors border-t border-slate-100">
                  <HelpCircle className="w-4 h-4" />Tutorial
                </button>}
                <button onClick={() => { setMenuOpen(false); window.dispatchEvent(new Event("open-cookie-preferences")); }} data-testid="cookie-prefs-menu-link" className="w-full flex items-center gap-2 px-4 py-3 text-sm text-slate-600 hover:bg-slate-50 transition-colors border-t border-slate-100">
                  <Cookie className="w-4 h-4" />Preferenze cookie
                </button>
                <button onClick={logout} data-testid="logout-button" className="w-full flex items-center gap-2 px-4 py-3 text-sm text-slate-600 hover:bg-slate-50 transition-colors border-t border-slate-100">
                  <LogOut className="w-4 h-4" />Esci
                </button>
              </div>
            )}
          </div>
        </header>
        {area.available && !user?.support && <AreaSwitch personal={false} className="lg:hidden" />}
        {!isSuper && user?.saas?.mode === "past_due" && <TrialChip mobile s={user?.saas} onCta={() => navigate("/profilo?tab=abbonamento")} />}
        {!isSuper && <UsageNotice s={user?.saas} usage={user?.saas_usage} orgId={user?.org_id} />}
        </div>
        {user?.role !== "superadmin" && <TrialBanner sub={user?.subscription} onCta={() => navigate("/profilo?tab=abbonamento")} />}
        {isSuper && validActing && !isPlatformRoute && (
          <div className="px-4 lg:px-8 py-2.5 flex items-center gap-2 text-sm bg-amber-100 text-amber-900 border-b border-amber-300" data-testid="super-acting-banner">
            <ShieldCheck className="w-4 h-4 shrink-0" />
            <span className="font-semibold">Stai operando come Super Admin in: {activeOrgName || "…"}</span>
          </div>
        )}
        {!isSuper && <TutorialHint />}
        <main className="flex-1 p-4 lg:p-8 bg-slate-50/40">
          {gateForOrg ? (
            <div className="text-center text-slate-500 py-24" data-testid="no-org-selected">
              {!orgsLoaded
                ? "Caricamento organizzazione…"
                : orgs.length === 0
                ? "Nessuna organizzazione presente sulla piattaforma."
                : "Seleziona un'organizzazione attiva dal menu in alto per continuare."}
            </div>
          ) : <div key={actingOrgId || "default"} className="contents">{children}</div>}
        </main>
      </div>
      {!isVolUser(user) && <SupportChat fab={false} />}
      <PlanLimitDialog />
      <WelcomeDemo />
      <CalendarReturnHandler />
    </div>
  );
}
