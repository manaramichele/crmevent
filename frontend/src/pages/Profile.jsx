import { useAuth } from "@/context/AuthContext";
import { PageHeader, SectionCard } from "@/components/crm";
import { GoogleCalendarCard } from "@/components/GoogleCalendarCard";
import { isOrgAdmin } from "@/lib/perms";
import { useSearchParams, Navigate, Link } from "react-router-dom";

const Field = ({ label, value, id }) => (
  <div><div className="text-xs uppercase text-slate-400 font-medium">{label}</div><div className="text-slate-800 font-medium break-words" data-testid={id}>{value || "—"}</div></div>
);

export default function Profile() {
  const { user } = useAuth();
  const [params] = useSearchParams();
  const req = params.get("tab");
  const rest = new URLSearchParams(params); rest.delete("tab");
  const qs = rest.toString();
  // Collegamenti precedenti: restano validi e portano alla nuova sezione.
  if (req === "utenti" && (user?.org_role === "admin_org" || user?.role === "superadmin")) return <Navigate to="/organizzazione/utenti" replace />;
  if (req === "servizi" && isOrgAdmin(user)) return <Navigate to="/organizzazione/moduli" replace />;
  if (["abbonamento", "crediti", "servizi"].includes(req)) return <Navigate to={`/abbonamento?${req === "servizi" ? "tab=servizi&" : ""}${qs}`} replace />;
  if (["nda", "dpa", "sicurezza", "organizzazione"].includes(req)) return <Navigate to={`/account-sicurezza?tab=${req}`} replace />;

  return (
    <div className="animate-fade-up space-y-6 max-w-4xl" data-testid="profile-page">
      <PageHeader title="Il mio profilo" subtitle="Le tue informazioni personali e le tue preferenze" />
      <SectionCard title="Dati personali">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
          <Field label="Nome e cognome" value={user?.name} id="profile-name" />
          <Field label="Email" value={user?.email} id="profile-email" />
          <Field label="Telefono" value={user?.telefono || user?.cellulare} id="profile-phone" />
        </div>
      </SectionCard>
      <p className="text-sm text-slate-500">Password, dati dell'organizzazione e documenti contrattuali si trovano in{" "}
        <Link to="/account-sicurezza" className="font-semibold text-tiffany-fg underline" data-testid="profile-to-account">Account & Sicurezza</Link>.</p>
      <SectionCard title="Preferenze personali · Google Calendar">
        <GoogleCalendarCard />
      </SectionCard>
    </div>
  );
}
