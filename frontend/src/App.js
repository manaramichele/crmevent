import { useArea, setArea } from "@/lib/area";
import "@/App.css";
import { useEffect } from "react";
import { BrowserRouter, Routes, Route, Navigate, useLocation, useParams } from "react-router-dom";
import { Toaster } from "sonner";
import { TableScrollProxy } from "@/components/TableScrollProxy";
import { useRaceStatus, rp, wp } from "@/lib/race";
import { WebDashboard, WebEventSite, WebSponsors, WebSettings } from "@/pages/web/EventWeb";
import { IdentitySetup } from "@/components/race/Site";
import { raceHost } from "@/lib/raceHost";
import PublicSite from "@/pages/race/PublicSite";
import PublicEntry from "@/components/cms/Site";
import { CmsSiteAdmin, CmsBuilder } from "@/pages/web/Cms";
import { WebBuilder, WebMedia, WebRequests } from "@/pages/web/Builder";
import NewsAdmin from "@/pages/web/News";
import { RaceLayout } from "@/components/race/RaceLayout";
import RaceHome from "@/pages/race/RaceHome";
import RaceEvent from "@/pages/race/RaceEvent";
import { RaceRegistrations, RaceSettings, RaceDiscover } from "@/pages/race/RaceMisc";
import { RaceContacts } from "@/components/race/Comms";
import PublicRace, { PublicOrder } from "@/pages/race/PublicRace";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import Layout from "@/components/Layout";
import VolunteerLayout from "@/components/VolunteerLayout";
import LandingPage from "@/pages/LandingPage";
import DemoPage from "@/pages/DemoPage";
import Partecipa from "@/pages/Partecipa";import Pricing from "@/pages/Pricing";
import Register from "@/pages/Register";
import CompleteOrg from "@/pages/CompleteOrg";
import CompleteProfile from "@/pages/CompleteProfile";
import Legal from "@/pages/Legal";
import PromoVideo from "@/pages/PromoVideo";
import Login from "@/pages/Login";
import AuthCallback from "@/pages/AuthCallback";
import ResetPassword from "@/pages/ResetPassword";
import Activate from "@/pages/Activate";
import Profile from "@/pages/Profile";
import Platform from "@/pages/Platform";
import OrgDetail from "@/pages/OrgDetail";
import PricingAdmin from "@/pages/PricingAdmin";
import PlatformMessages from "@/pages/PlatformMessages";
import PlatformNews from "@/pages/PlatformNews";
import Assistenza from "@/pages/Assistenza";
import PlatformVideoSupport from "@/pages/PlatformVideoSupport";
import SupportBanner from "@/components/SupportBanner";
import News from "@/pages/News";
import PipelineTemplates from "@/pages/PipelineTemplates";
import PipelineAttentionPage from "@/pages/PipelineAttentionPage";
import Invite from "@/pages/Invite";
import EventAccess from "@/pages/EventAccess";
import MyEvents from "@/pages/MyEvents";
import { trackPageView } from "@/lib/analytics";
import { brevoPage, brevoIdentify, brevoReset } from "@/lib/brevoTracker";
import { CHANGE_EVENT } from "@/lib/consent";
import CookieBanner from "@/components/Cookie/CookieBanner";
import PrivacyCookieAdmin from "@/pages/PrivacyCookieAdmin";
import PlatformContracts from "@/pages/PlatformContracts";
import AccountSecurity from "@/pages/AccountSecurity";
import SubscriptionPage from "@/pages/SubscriptionPage";
import CalendarioItalia from "@/pages/CalendarioItalia";
import PreferenzeVolontari from "@/pages/PreferenzeVolontari";
import PlannerDemoAdmin from "@/pages/PlannerDemoAdmin";
import HomePageAdmin from "@/pages/HomePageAdmin";
import PlatformReferenti from "@/pages/PlatformReferenti";
import Iscritti from "@/pages/Iscritti";
import Importazione from "@/pages/Importazione";
import Associazione from "@/pages/Associazione";
import AuditLog from "@/pages/AuditLog";
import Dashboard from "@/pages/Dashboard";
import Events from "@/pages/Events";
import Companies from "@/pages/Companies";
import Persons from "@/pages/Persons";
import Hospitality from "@/pages/Hospitality";
import Briefing from "@/pages/Briefing";
import EventPlanner from "@/pages/EventPlanner";
import SponsorsPartners from "@/pages/SponsorsPartners";
import Leads from "@/pages/Leads";
import SettingsPage from "@/pages/Settings";
import Support from "@/pages/Support";
import Social from "@/pages/Social";
import SocialCalendar from "@/pages/SocialCalendar";
import SocialSettings from "@/pages/SocialSettings";
import MarketingBrevo from "@/pages/MarketingBrevo";
import EventPipeline from "@/pages/EventPipeline";
import { canGantt } from "@/components/gantt/util";
import LeadFinder from "@/pages/LeadFinder";
import VolunteerDashboard from "@/pages/VolunteerDashboard";
import VolunteerEvent from "@/pages/VolunteerEvent";
import VolunteerBriefing from "@/pages/VolunteerBriefing";
import { can, isOrgAdmin, planBlocks } from "@/lib/perms";
import PlanUpgrade from "@/components/PlanUpgrade";
import PlatformDemo from "@/pages/PlatformDemo";
import PlatformDemoRequests from "@/pages/PlatformDemoRequests";
import QuickActions from "@/pages/QuickActions";
import Marketplace from "@/pages/Marketplace";
import MarketplaceAdmin from "@/pages/MarketplaceAdmin";
import AddonHub from "@/pages/AddonHub";
import ControlRoom from "@/pages/ControlRoom";
import EventMapStudio from "@/pages/EventMapStudio";
import Tickets from "@/pages/Tickets";
import PlatformTickets from "@/pages/PlatformTickets";
import PressReleases from "@/pages/PressReleases";
import PlatformPartners from "@/pages/PlatformPartners";
import { captureReferral } from "@/lib/referral";
import { captureAttribution } from "@/lib/attribution";
import SeoPage from "@/pages/SeoPage";
import OperatorMobile from "@/pages/OperatorMobile";
import OrgHub from "@/pages/OrgHub";
import PlatformIntegrations from "@/pages/PlatformIntegrations";

captureReferral();
captureAttribution();

const isVol = (u) => u && (u.role === "staff" || u.role === "volunteer");
const isEventUser = (u) => u && u.role === "event_user";
const isSuper = (u) => u && u.role === "superadmin";

const PERSONAL_PATH = /^\/(app|evento\/[^/]+(\/briefing)?)\/?$/;

const RACE_ONLY_OK = /^\/(race|event-web|profilo|account-sicurezza|abbonamento|segnalazioni|novita|assistenza)(\/|$)/;

function Protected({ children, module = null }) {
  const { user, loading, actingOrgId } = useAuth();
  const { pathname, search } = useLocation();
  const race = useRaceStatus(user || null, actingOrgId, pathname);
  const { personal } = useArea(user || null);
  const personalMode = personal && PERSONAL_PATH.test(pathname);
  useEffect(() => { if (personal && !PERSONAL_PATH.test(pathname)) setArea(false); }, [personal, pathname]);
  if (loading || user === null) return <div className="min-h-screen flex items-center justify-center text-slate-400">Caricamento...</div>;
  if (!user) {
    const p = window.location.pathname + window.location.search;
    return <Navigate to={p.startsWith("/evento/") ? `/accesso?next=${encodeURIComponent(p)}` : "/login"} replace />;
  }
  if (isEventUser(user)) return <Navigate to="/miei-eventi" replace />;
  if (!isSuper(user) && user.needs_org) return <Navigate to="/completa-organizzazione" replace />;
  if (!isSuper(user) && !user.needs_org && user.needs_phone) return <Navigate to="/completa-profilo" replace />;
  const legacyWeb = pathname === "/event-web";
  const legacy = legacyWeb || pathname === "/race" || pathname.startsWith("/race/");
  const area = module || (legacyWeb ? "web" : legacy ? "race" : null);
  const raceOnly = !!race?.race_only && !isSuper(user);
  if (area && race === null) return <div className="min-h-screen flex items-center justify-center text-slate-400">Caricamento...</div>;
  // Modulo non attivo per l'organizzazione attiva: nessun accesso nemmeno con l'indirizzo diretto.
  if (area && !(area === "web" ? race.web?.can_manage : race.can_manage)) return <Navigate to={area === "web" && race.can_manage ? rp("", race) : area === "race" && race.web?.can_manage ? wp("", race) : "/app"} replace />;
  // Vecchi indirizzi /race/...: portano allo spazio dell'organizzazione; senza indirizzo scelto si apre la procedura guidata.
  if (legacy && race.slug) return <Navigate to={(legacyWeb ? wp("", race) : rp(pathname.slice(6), race)) + search} replace />;
  if (raceOnly && !area && !RACE_ONLY_OK.test(pathname)) return <Navigate to={rp("", race)} replace />;
  if (legacy) return <RaceLayout raceOnly={raceOnly} status={race} module={area} setup><IdentitySetup module={area} /></RaceLayout>;
  if (area || raceOnly) return <RaceLayout raceOnly={raceOnly} status={race} module={area || "race"}>{children}</RaceLayout>;
  if (personalMode && !isVol(user) && !user.support) return <VolunteerLayout management>{children}</VolunteerLayout>;
  if (isVol(user)) return <VolunteerLayout>{user.support && <div className="sticky top-0 z-40 -mx-4 -mt-4 mb-3 sm:mx-0 sm:mt-0"><SupportBanner /></div>}{children}</VolunteerLayout>;
  return <Layout>{children}</Layout>;
}

function AdminOnly({ children }) {
  const { user } = useAuth();
  // Super Admin can operate inside a selected org (scoped server-side).
  if (isVol(user)) return <Navigate to="/app" replace />;
  return children;
}

function EventUserOnly({ children }) {
  const { user, loading } = useAuth();
  if (loading || user === null) return <div className="min-h-screen flex items-center justify-center text-slate-400">Caricamento...</div>;
  if (!user) return <div className="min-h-screen flex items-center justify-center p-6 text-center text-slate-600" data-testid="my-events-logged-out">Sessione scaduta: riapri il link personale ricevuto via email per vedere i tuoi eventi.</div>;
  if (!isEventUser(user)) return <Navigate to="/app" replace />;
  return children;
}

function SuperAdminOnly({ children }) {
  const { user } = useAuth();
  if (!isSuper(user)) return <Navigate to="/app" replace />;
  return children;
}

function NoAccess() {
  return (
    <div className="max-w-lg mx-auto text-center py-24" data-testid="no-access">
      <div className="font-display text-2xl font-bold text-slate-900">Accesso non consentito</div>
      <p className="text-slate-500 mt-2">Non hai i permessi per questa sezione. Chiedi all'Organizzatore di abilitarla.</p>
    </div>
  );
}

// Guardia UI per sezione (il backend applica comunque i permessi).
function AccountRedirect() {
  const { search } = useLocation();
  return <Navigate to={`/abbonamento${search}`} replace />;
}

function Perm({ s, children }) {
  const { user } = useAuth();
  if (isVol(user)) return <Navigate to="/app" replace />;
  if (s !== "admin" && planBlocks(user, s)) return <PlanUpgrade />;
  if (s === "admin" ? !isOrgAdmin(user) : !can(user, s, "view")) return <NoAccess />;
  return children;
}

function GanttOnly({ children }) {
  const { user } = useAuth();
  if (isVol(user)) return <Navigate to="/app" replace />;
  return canGantt(user) ? children : <NoAccess />;
}

// Vecchi collegamenti (mail e notifiche già inviate): aprono la Dashboard sull'evento e sull'attività.
function CronoRedirect() {
  const { id } = useParams();
  const a = new URLSearchParams(window.location.search).get("attivita");
  return <Navigate to={`/app?evento=${id}${a ? `&attivita=${a}` : ""}`} replace />;
}

function HomeRoute() {
  const { user } = useAuth();
  const { personal } = useArea(user);
  return isVol(user) || (personal && !user.support) ? <VolunteerDashboard /> : can(user, "dashboard") ? <Dashboard /> : <NoAccess />;
}

// /{org}/gestione/web e /{org}/gestione/race: aree gestionali protette dell'organizzazione attiva. /{org} è sempre il sito pubblico.
function RaceArea({ module = "race", children }) {
  const { user, loading, actingOrgId } = useAuth();
  const { org } = useParams();
  const { pathname, search } = useLocation();
  const st = useRaceStatus(user || null, actingOrgId, pathname);
  const wait = <div className="min-h-screen flex items-center justify-center text-slate-400">Caricamento...</div>;
  if (loading || user === null) return wait;
  if (!user) return <Navigate to="/login" replace />;
  if (st === null) return wait;
  if (module === "old") return <Navigate to={pathname.replace("/gestione/", "/gestione/race/") + search} replace />;
  if (module === "index") return <Navigate to={st.can_manage ? rp("", st) : st.web?.can_manage ? wp("", st) : "/app"} replace />;
  if (st.slug && st.slug !== org) return <Navigate to={module === "web" ? wp("", st) : rp("", st)} replace />;
  return <Protected module={module}>{children}</Protected>;
}

// La configurazione guidata non esiste più: i vecchi indirizzi aprono la gestione dell'evento.
function NoWizard() {
  const { pathname } = useLocation();
  return <Navigate to={pathname.replace(/\/guida$/, "")} replace />;
}

function Shell() {
  const location = useLocation();
  if (location.hash?.includes("session_id=")) return <AuthCallback />;
  return (
    <>
      <RouteTracker />
      <CookieBanner />
      <Routes>
        <Route path="/" element={raceHost() ? <PublicRace host={raceHost()} /> : <LandingPage />} />
        <Route path="/demo-crmevent" element={<DemoPage />} />
        <Route path="/video/:slug" element={<PromoVideo />} />
        <Route path="/partecipa/:code" element={<Partecipa />} />
        <Route path="/prezzi" element={<Pricing />} />
        <Route path="/funzionalita/:slug" element={<SeoPage />} />
        <Route path="/cr/op/:token" element={<OperatorMobile />} />
        <Route path="/organizzatori/:slug" element={<SeoPage />} />
        <Route path="/faq" element={<SeoPage />} />
        <Route path="/registrati" element={<Register />} />
        <Route path="/completa-organizzazione" element={<CompleteOrg />} />
        <Route path="/completa-profilo" element={<CompleteProfile />} />
        <Route path="/privacy" element={<Legal type="privacy" />} />
        <Route path="/privacy-policy" element={<Legal type="privacy" />} />
        <Route path="/cookie" element={<Legal type="cookie" />} />
        <Route path="/cookie-policy" element={<Legal type="cookie" />} />
        <Route path="/termini" element={<Legal type="termini" />} />
        <Route path="/login" element={<Login />} />
        <Route path="/accesso" element={<Login portal />} />
        <Route path="/reset-password" element={<ResetPassword />} />
        <Route path="/attiva" element={<Activate />} />
        <Route path="/invito" element={<Invite />} />
        <Route path="/accesso-evento/:token" element={<EventAccess />} />
        <Route path="/miei-eventi" element={<EventUserOnly><MyEvents /></EventUserOnly>} />
        <Route path="/miei-eventi/:id/briefing" element={<EventUserOnly><div className="min-h-screen bg-slate-50"><div className="max-w-3xl mx-auto p-4 sm:p-8"><VolunteerBriefing back="/miei-eventi" backLabel="I miei eventi" /></div></div></EventUserOnly>} />
        <Route path="/app" element={<Protected><HomeRoute /></Protected>} />
        <Route path="/profilo" element={<Protected><Profile /></Protected>} />
        <Route path="/account" element={<AccountRedirect />} />
        <Route path="/account-sicurezza" element={<Protected><AccountSecurity /></Protected>} />
        <Route path="/abbonamento" element={<Protected><SubscriptionPage /></Protected>} />
        <Route path="/permessi" element={<Navigate to="/profilo" replace />} />
        <Route path="/piattaforma" element={<Protected><SuperAdminOnly><Platform /></SuperAdminOnly></Protected>} />
        <Route path="/piattaforma/utenti" element={<Navigate to="/piattaforma?sezione=utenti" replace />} />
        <Route path="/piattaforma/assistenza-video" element={<Protected><SuperAdminOnly><PlatformVideoSupport /></SuperAdminOnly></Protected>} />
        <Route path="/azioni-rapide" element={<Protected><QuickActions /></Protected>} />
        <Route path="/marketplace" element={<Protected><Marketplace /></Protected>} />
        <Route path="/event-planner" element={<Protected><AddonHub key="ep" slug="event-planner" /></Protected>} />
        <Route path="/event-map" element={<Protected><AddonHub key="em" slug="event-map" /></Protected>} />
        <Route path="/control-room" element={<Protected><ControlRoom /></Protected>} />
        <Route path="/event-map/:id" element={<Protected><EventMapStudio /></Protected>} />
        <Route path="/piattaforma/moduli" element={<Navigate to="/piattaforma?sezione=moduli" replace />} />
        <Route path="/piattaforma/event-planner-map" element={<Navigate to="/piattaforma?sezione=moduli&tab=config" replace />} />
        <Route path="/piattaforma/marketplace" element={<Protected><SuperAdminOnly><MarketplaceAdmin /></SuperAdminOnly></Protected>} />
        <Route path="/piattaforma/documenti-contrattuali" element={<Protected><SuperAdminOnly><PlatformContracts /></SuperAdminOnly></Protected>} />
        <Route path="/piattaforma/privacy-cookie" element={<Protected><SuperAdminOnly><PrivacyCookieAdmin /></SuperAdminOnly></Protected>} />
        <Route path="/piattaforma/calendario-eventi-italia" element={<Protected><SuperAdminOnly><CalendarioItalia /></SuperAdminOnly></Protected>} />
        <Route path="/piattaforma/integrazione-referenti" element={<Protected><SuperAdminOnly><PlatformReferenti /></SuperAdminOnly></Protected>} />
        <Route path="/piattaforma/event-planner-demo" element={<Navigate to="/marketing/home-page?tab=sezioni" replace />} />
        <Route path="/marketing/home-page" element={<Protected><SuperAdminOnly><HomePageAdmin /></SuperAdminOnly></Protected>} />
        <Route path="/piattaforma/preferenze-volontari" element={<Protected><SuperAdminOnly><PreferenzeVolontari /></SuperAdminOnly></Protected>} />
        <Route path="/segnalazioni" element={<Protected><Tickets /></Protected>} />
        <Route path="/comunicati-stampa" element={<Protected><PressReleases /></Protected>} />
        <Route path="/iscritti" element={<Protected><Iscritti /></Protected>} />
        <Route path="/importazione" element={<Protected><Importazione /></Protected>} />
        <Route path="/associazione" element={<Protected><Associazione /></Protected>} />
        <Route path="/piattaforma/segnalazioni" element={<Protected><SuperAdminOnly><PlatformTickets /></SuperAdminOnly></Protected>} />
        <Route path="/assistenza" element={<Protected><Assistenza /></Protected>} />
        <Route path="/assistenza/prenotazioni" element={<Protected><Assistenza /></Protected>} />
        <Route path="/piattaforma/prezzi" element={<Protected><SuperAdminOnly><PricingAdmin /></SuperAdminOnly></Protected>} />
        <Route path="/piattaforma/demo" element={<Protected><SuperAdminOnly><PlatformDemo /></SuperAdminOnly></Protected>} />
        <Route path="/piattaforma/richieste-demo" element={<Protected><SuperAdminOnly><PlatformDemoRequests /></SuperAdminOnly></Protected>} />
        <Route path="/piattaforma/abbonamenti" element={<Navigate to="/piattaforma?sezione=abbonamenti" replace />} />
        <Route path="/piattaforma/modelli-pipeline" element={<Protected><SuperAdminOnly><PipelineTemplates /></SuperAdminOnly></Protected>} />
        <Route path="/piattaforma/messaggi" element={<Protected><SuperAdminOnly><PlatformMessages /></SuperAdminOnly></Protected>} />
        <Route path="/piattaforma/novita" element={<Protected><SuperAdminOnly><PlatformNews /></SuperAdminOnly></Protected>} />
        <Route path="/piattaforma/partner" element={<Protected><SuperAdminOnly><PlatformPartners /></SuperAdminOnly></Protected>} />
        <Route path="/novita" element={<Protected><News /></Protected>} />
        <Route path="/race" element={<Protected><RaceHome /></Protected>} />
        <Route path="/race/eventi" element={<Protected><RaceHome onlyEvents /></Protected>} />
        <Route path="/race/eventi/:id" element={<Protected><RaceEvent /></Protected>} />
        <Route path="/race/eventi/:id/guida" element={<NoWizard />} />
        <Route path="/race/iscritti" element={<Protected><RaceRegistrations /></Protected>} />
        <Route path="/race/partecipanti" element={<Protected><RaceContacts /></Protected>} />
        <Route path="/race/impostazioni" element={<Protected><RaceSettings /></Protected>} />
        <Route path="/race/scopri" element={<Protected><RaceDiscover /></Protected>} />
        <Route path="/piattaforma/race" element={<Navigate to="/piattaforma?sezione=moduli&tab=race" replace />} />
        <Route path="/iscrizioni/ordine/:token" element={<PublicOrder />} />
        <Route path="/iscrizioni/:slug" element={<PublicRace />} />
        <Route path="/piattaforma/org/:id" element={<Protected><SuperAdminOnly><OrgDetail /></SuperAdminOnly></Protected>} />
        <Route path="/audit" element={<Protected><SuperAdminOnly><AuditLog /></SuperAdminOnly></Protected>} />
        <Route path="/evento/:id" element={<Protected><VolunteerEvent /></Protected>} />
        <Route path="/evento/:id/briefing" element={<Protected><VolunteerBriefing /></Protected>} />
        <Route path="/eventi" element={<Protected><Perm s="eventi"><Events /></Perm></Protected>} />
        <Route path="/eventi/:id/briefing" element={<Protected><Perm s="briefing"><Briefing /></Perm></Protected>} />
        <Route path="/eventi/:id/planner" element={<Protected><Perm s="eventi"><EventPlanner /></Perm></Protected>} />
        <Route path="/gantt" element={<Navigate to="/app" replace />} />
        <Route path="/eventi/:id/gantt" element={<CronoRedirect />} />
        <Route path="/eventi/:id/pipeline" element={<CronoRedirect />} />
        <Route path="/eventi/:id/gantt/strumenti" element={<Protected><Perm s="pipeline"><EventPipeline /></Perm></Protected>} />
        <Route path="/pipeline/attenzione" element={<Protected><Perm s="pipeline"><PipelineAttentionPage /></Perm></Protected>} />
        <Route path="/aziende" element={<Protected><Perm s="aziende"><Companies /></Perm></Protected>} />
        <Route path="/persone" element={<Navigate to="/aziende" replace />} />
        <Route path="/staff-volontari" element={<Protected><Perm s="staff"><Persons mode="staff" /></Perm></Protected>} />
        <Route path="/ospitalita" element={<Protected><Perm s="ospitalita"><Hospitality /></Perm></Protected>} />
        <Route path="/sponsor" element={<Protected><Perm s="sponsor"><SponsorsPartners /></Perm></Protected>} />
        <Route path="/attivita" element={<Navigate to="/app" replace />} />
        <Route path="/followup" element={<Navigate to="/app" replace />} />
        <Route path="/lead" element={<Navigate to="/marketing/organizzatori?tab=leads" replace />} />
        <Route path="/supporto" element={<Protected><SuperAdminOnly><Support /></SuperAdminOnly></Protected>} />
        <Route path="/impostazioni" element={<Protected><Perm s="admin"><SettingsPage /></Perm></Protected>} />
        <Route path="/marketing/organizzatori" element={<Protected><AdminOnly><LeadFinder /></AdminOnly></Protected>} />
        <Route path="/marketing/social" element={<Protected><AdminOnly><Social /></AdminOnly></Protected>} />
        <Route path="/marketing/calendario" element={<Protected><AdminOnly><SocialCalendar /></AdminOnly></Protected>} />
        <Route path="/marketing/impostazioni" element={<Protected><AdminOnly><SocialSettings /></AdminOnly></Protected>} />
        <Route path="/marketing/brevo" element={<Protected><SuperAdminOnly><MarketingBrevo /></SuperAdminOnly></Protected>} />
        <Route path="/marketing/admin" element={<Protected><SuperAdminOnly><PlatformIntegrations /></SuperAdminOnly></Protected>} />
        <Route path="/organizzazione" element={<Navigate to="/organizzazione/moduli" replace />} />
        <Route path="/organizzazione/moduli" element={<Protected><Perm s="admin"><OrgHub key="moduli" section="moduli" /></Perm></Protected>} />
        <Route path="/organizzazione/utenti" element={<Protected><Perm s="admin"><OrgHub key="utenti" section="utenti" /></Perm></Protected>} />
        <Route path="/event-web" element={<Protected><span /></Protected>} />
        <Route path="/:org" element={<PublicEntry />} />
        <Route path="/:org/gestione" element={<RaceArea module="index" />} />
        <Route path="/:org/gestione/race" element={<RaceArea><RaceHome /></RaceArea>} />
        <Route path="/:org/gestione/race/eventi" element={<RaceArea><RaceHome onlyEvents /></RaceArea>} />
        <Route path="/:org/gestione/race/eventi/:id" element={<RaceArea><RaceEvent /></RaceArea>} />
        <Route path="/:org/gestione/race/eventi/:id/guida" element={<NoWizard />} />
        <Route path="/:org/gestione/race/iscritti" element={<RaceArea><RaceRegistrations /></RaceArea>} />
        <Route path="/:org/gestione/race/partecipanti" element={<RaceArea><RaceContacts /></RaceArea>} />
        <Route path="/:org/gestione/race/impostazioni" element={<RaceArea><RaceSettings /></RaceArea>} />
        <Route path="/:org/gestione/race/scopri" element={<RaceArea><RaceDiscover /></RaceArea>} />
        <Route path="/:org/gestione/race/news" element={<RaceArea><NewsAdmin /></RaceArea>} />
        <Route path="/:org/gestione/race/libreria" element={<RaceArea><WebMedia /></RaceArea>} />
        <Route path="/:org/gestione/web/news" element={<RaceArea module="web"><NewsAdmin /></RaceArea>} />
        <Route path="/:org/gestione/web" element={<RaceArea module="web"><WebDashboard /></RaceArea>} />
        <Route path="/:org/gestione/web/cms" element={<RaceArea module="web"><WebBuilder /></RaceArea>} />
        <Route path="/:org/gestione/web/cms/:sid" element={<RaceArea module="web"><CmsSiteAdmin /></RaceArea>} />
        <Route path="/:org/gestione/web/cms/:sid/pagine/:pid" element={<RaceArea module="web"><CmsBuilder /></RaceArea>} />
        <Route path="/:org/gestione/web/sito" element={<Navigate to="../impostazioni" relative="path" replace />} />
        <Route path="/:org/gestione/web/libreria" element={<RaceArea module="web"><WebMedia /></RaceArea>} />
        <Route path="/:org/gestione/web/richieste" element={<RaceArea module="web"><WebRequests /></RaceArea>} />
        <Route path="/:org/gestione/web/eventi" element={<Navigate to="../cms" relative="path" replace />} />
        <Route path="/:org/gestione/web/eventi/:id" element={<RaceArea module="web"><WebEventSite /></RaceArea>} />
        <Route path="/:org/gestione/web/sponsor" element={<RaceArea module="web"><WebSponsors /></RaceArea>} />
        <Route path="/:org/gestione/web/impostazioni" element={<RaceArea module="web"><WebSettings /></RaceArea>} />
        {["eventi", "eventi/:id", "eventi/:id/guida", "iscritti", "partecipanti", "impostazioni", "scopri"].map((p) => <Route key={p} path={`/:org/gestione/${p}`} element={<RaceArea module="old" />} />)}
        <Route path="/:org/:evento" element={<PublicEntry />} />
        <Route path="/:org/:evento/:pagina" element={<PublicEntry />} />
        <Route path="/:org/:evento/:pagina/:extra" element={<PublicEntry />} />
        <Route path="/:org/:evento/iscrizioni/ordine/:token" element={<PublicOrder />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  );
}

function RouteTracker() {
  const location = useLocation();
  const { user } = useAuth();
  useEffect(() => {
    trackPageView(location.pathname + location.search);
    brevoPage(location.pathname + location.search);
  }, [location.pathname, location.search]);
  useEffect(() => {
    if (user) { brevoIdentify(user); } else { brevoReset(); }
  }, [user]);
  useEffect(() => {
    const onChange = () => {
      brevoPage(window.location.pathname + window.location.search);
      if (user) { brevoIdentify(user); }
    };
    window.addEventListener(CHANGE_EVENT, onChange);
    return () => window.removeEventListener(CHANGE_EVENT, onChange);
  }, [user]);
  return null;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Toaster position="top-right" richColors />
        <TableScrollProxy />
        <Shell />
      </BrowserRouter>
    </AuthProvider>
  );
}
