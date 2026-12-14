import { NavLink, useNavigate } from "react-router-dom";
import { LayoutDashboard, CalendarDays, Settings, ArrowLeftRight, Sparkles, LogOut, Flag, ExternalLink, Globe, Handshake, PanelsTopLeft, Images, Inbox, Newspaper } from "lucide-react";
import { rp, wp } from "@/lib/race";
import { useAuth } from "@/context/AuthContext";

const nav = (st) => [
  { to: rp("", st), label: "Dashboard", icon: LayoutDashboard, end: true, id: "dashboard" },
  { to: rp("eventi", st), label: "Eventi", icon: CalendarDays, id: "eventi" },
  { to: rp("news", st), label: "News", icon: Newspaper, id: "news" },
  { to: rp("libreria", st), label: "Libreria multimediale", icon: Images, id: "libreria" },
  { to: rp("impostazioni", st), label: "Impostazioni", icon: Settings, id: "impostazioni" },
];

const webNav = (st) => [
  { to: wp("", st), label: "Dashboard", icon: LayoutDashboard, end: true, id: "web-dashboard" },
  { to: wp("cms", st), label: "Website builder", icon: PanelsTopLeft, id: "web-cms" },
  { to: wp("libreria", st), label: "Libreria multimediale", icon: Images, id: "web-libreria" },
  { to: wp("news", st), label: "News", icon: Newspaper, id: "web-news" },
  { to: wp("richieste", st), label: "Richieste ricevute", icon: Inbox, id: "web-richieste" },
  { to: wp("sponsor", st), label: "Sponsor & Partner", icon: Handshake, id: "web-sponsor" },
  { to: wp("impostazioni", st), label: "Impostazioni", icon: Settings, id: "web-impostazioni" },
];

export const WebLogo = ({ light }) => (
  <span className="inline-flex items-center gap-2 whitespace-nowrap font-display text-base font-extrabold tracking-tight" data-testid="web-logo">
    <span className="grid h-8 w-8 place-items-center rounded-lg bg-[#0e7490] text-white"><Globe className="h-4 w-4" /></span>
    <span className={light ? "text-white" : "text-slate-900"}>Event <span className="text-[#22b8cf]">Web</span></span>
  </span>
);

export const RaceLogo = ({ light }) => (
  <span className="inline-flex items-center gap-2 whitespace-nowrap font-display text-base font-extrabold tracking-tight" data-testid="race-logo">
    <span className="grid h-8 w-8 place-items-center rounded-lg bg-[#ff5a3c] text-white"><Flag className="h-4 w-4" /></span>
    <span className={light ? "text-white" : "text-slate-900"}>Event <span className="text-[#ff5a3c]">Race</span></span>
  </span>
);

export function RaceLayout({ children, raceOnly, status, setup, module = "race" }) {
  const web = module === "web";
  const NAV = setup ? [] : web ? webNav(status) : nav(status);
  const Logo = web ? WebLogo : RaceLogo;
  const home = web ? wp("", status) : rp("", status);
  const other = !setup && (web ? status?.can_manage && { to: rp("", status), label: "Vai a Event Race", icon: Flag, id: "to-race" } : status?.web?.can_manage && { to: wp("", status), label: "Vai a Event Web", icon: Globe, id: "to-web" });
  const pub = !setup && status?.slug ? `/${status.slug}` : null;
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const link = (n, mobile) => (
    <NavLink key={n.to} to={n.to} end={n.end} data-testid={`race-nav-${n.id}${mobile ? "-mobile" : ""}`}
      className={({ isActive }) => mobile
        ? `flex flex-1 flex-col items-center gap-0.5 py-2 text-[11px] font-semibold ${isActive ? "text-[#ff5a3c]" : "text-slate-500"}`
        : `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-semibold transition-colors ${isActive ? "bg-white/10 text-white" : "text-slate-300 hover:bg-white/5 hover:text-white"}`}>
      <n.icon className="h-5 w-5 shrink-0" /><span>{n.label}</span>
    </NavLink>
  );
  const switcher = raceOnly
    ? { label: "Scopri CRMEvent", icon: Sparkles, to: rp("scopri", status), id: "race-discover" }
    : { label: "Vai a CRMEvent", icon: ArrowLeftRight, to: "/app", id: "race-to-crmevent" };
  return (
    <div className="min-h-screen bg-slate-50 lg:flex" data-testid="race-layout">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col bg-[#0b1220] p-4 lg:flex">
        <button onClick={() => navigate(home)} className="mb-6 px-1 text-left"><Logo light /></button>
        <nav className="flex-1 space-y-1" aria-label={web ? "Menu Event Web" : "Menu Event Race"}>{NAV.map((n) => link(n))}</nav>
        {other && <button onClick={() => navigate(other.to)} data-testid={`module-${other.id}`} className="mb-2 flex items-center gap-3 rounded-lg border border-white/15 px-3 py-2.5 text-sm font-semibold text-slate-200 transition-colors hover:bg-white/10"><other.icon className="h-4 w-4" />{other.label}</button>}
        {pub && <a href={pub} target="_blank" rel="noreferrer" data-testid="race-view-public" title="Apri il sito come lo vede un visitatore"
          className="mb-2 flex items-center gap-3 rounded-lg bg-[#ff5a3c] px-3 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#e94e31]"><ExternalLink className="h-4 w-4" />Visualizza sito pubblico</a>}
        <button onClick={() => navigate(switcher.to)} data-testid={switcher.id}
          className="mb-2 flex items-center gap-3 rounded-lg border border-white/15 px-3 py-2.5 text-sm font-semibold text-slate-200 transition-colors hover:bg-white/10">
          <switcher.icon className="h-4 w-4" />{switcher.label}
        </button>
        <div className="flex items-center justify-between gap-2 border-t border-white/10 px-1 pt-3 text-xs text-slate-400">
          <span className="truncate" title={user?.email}>{user?.name || user?.email}</span>
          <button onClick={logout} title="Esci" aria-label="Esci" className="rounded p-1.5 hover:bg-white/10 hover:text-white" data-testid="race-logout"><LogOut className="h-4 w-4" /></button>
        </div>
      </aside>
      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-slate-200 bg-white px-4 lg:hidden">
          <Logo />
          {other && <button onClick={() => navigate(other.to)} data-testid={`module-${other.id}-mobile`} aria-label={other.label} className="ml-auto mr-2 inline-flex h-9 items-center rounded-lg border border-slate-300 px-2.5 text-slate-700"><other.icon className="h-4 w-4" /></button>}
          {pub && <a href={pub} target="_blank" rel="noreferrer" data-testid="race-view-public-mobile" aria-label="Visualizza sito pubblico" className={`${other ? "" : "ml-auto "}mr-2 inline-flex h-9 items-center gap-1.5 rounded-lg bg-[#ff5a3c] px-3 text-xs font-semibold text-white`}><ExternalLink className="h-3.5 w-3.5" />Sito</a>}
          <button onClick={() => navigate(switcher.to)} data-testid={`${switcher.id}-mobile`} className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 px-3 text-xs font-semibold text-slate-700">
            <switcher.icon className="h-3.5 w-3.5" />{raceOnly ? "Scopri CRMEvent" : "CRMEvent"}
          </button>
        </header>
        <main className="mx-auto w-full max-w-6xl px-4 pb-28 pt-5 sm:px-6 lg:px-8 lg:pb-12 lg:pt-8">{children}</main>
        <nav className="fixed inset-x-0 bottom-0 z-30 flex border-t border-slate-200 bg-white pb-[env(safe-area-inset-bottom)] lg:hidden" aria-label="Menu Event Race">{NAV.map((n) => link(n, true))}</nav>
      </div>
    </div>
  );
}
