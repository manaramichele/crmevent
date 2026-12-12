import { NavLink, useNavigate } from "react-router-dom";
import { LayoutDashboard, CalendarDays, Users, Settings, ArrowLeftRight, Sparkles, LogOut, Flag, Contact } from "lucide-react";
import { useAuth } from "@/context/AuthContext";

const NAV = [
  { to: "/race", label: "Dashboard", icon: LayoutDashboard, end: true, id: "dashboard" },
  { to: "/race/eventi", label: "Eventi", icon: CalendarDays, id: "eventi" },
  { to: "/race/iscritti", label: "Iscritti", icon: Users, id: "iscritti" },
  { to: "/race/partecipanti", label: "Partecipanti", icon: Contact, id: "partecipanti" },
  { to: "/race/impostazioni", label: "Impostazioni", icon: Settings, id: "impostazioni" },
];

export const RaceLogo = ({ light }) => (
  <span className="inline-flex items-center gap-2 whitespace-nowrap font-display text-base font-extrabold tracking-tight" data-testid="race-logo">
    <span className="grid h-8 w-8 place-items-center rounded-lg bg-[#ff5a3c] text-white"><Flag className="h-4 w-4" /></span>
    <span className={light ? "text-white" : "text-slate-900"}>CRMEvent <span className="text-[#ff5a3c]">Race</span></span>
    <span className="rounded-full bg-[#ff5a3c]/15 px-1.5 py-0.5 text-[9px] font-bold uppercase leading-none tracking-wide text-[#ff5a3c]" data-testid="race-beta">Beta</span>
  </span>
);

export function RaceLayout({ children, raceOnly }) {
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
    ? { label: "Scopri CRMEvent", icon: Sparkles, to: "/race/scopri", id: "race-discover" }
    : { label: "Vai a CRMEvent", icon: ArrowLeftRight, to: "/app", id: "race-to-crmevent" };
  return (
    <div className="min-h-screen bg-slate-50 lg:flex" data-testid="race-layout">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col bg-[#0b1220] p-4 lg:flex">
        <button onClick={() => navigate("/race")} className="mb-6 px-1 text-left"><RaceLogo light /></button>
        <nav className="flex-1 space-y-1" aria-label="Menu CRMEvent Race">{NAV.map((n) => link(n))}</nav>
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
          <RaceLogo />
          <button onClick={() => navigate(switcher.to)} data-testid={`${switcher.id}-mobile`} className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 px-3 text-xs font-semibold text-slate-700">
            <switcher.icon className="h-3.5 w-3.5" />{raceOnly ? "Scopri CRMEvent" : "CRMEvent"}
          </button>
        </header>
        <main className="mx-auto w-full max-w-6xl px-4 pb-28 pt-5 sm:px-6 lg:px-8 lg:pb-12 lg:pt-8">{children}</main>
        <nav className="fixed inset-x-0 bottom-0 z-30 flex border-t border-slate-200 bg-white pb-[env(safe-area-inset-bottom)] lg:hidden" aria-label="Menu CRMEvent Race">{NAV.map((n) => link(n, true))}</nav>
      </div>
    </div>
  );
}
