import { useState, useEffect, useCallback } from "react";
import { Link, useSearchParams } from "react-router-dom";
import api, { formatApiError } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader, SectionCard, PrimaryButton, StatusBadge } from "@/components/crm";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { toast } from "sonner";
import { isOrgAdmin } from "@/lib/perms";
import ContractTab from "@/components/contracts/ContractTab";

const Field = ({ label, value }) => (
  <div><div className="text-xs uppercase text-slate-400 font-medium">{label}</div><div className="text-slate-800 font-medium break-words">{value || "—"}</div></div>
);

function OrgData({ user, canBilling, canEdit }) {
  const [b, setB] = useState(null);
  useEffect(() => { if (canBilling) api.get("/account/billing").then(({ data }) => setB(data || {})).catch(() => setB({})); }, [canBilling]);
  const privato = b?.tipo === "privato";
  return (
    <SectionCard title="Dati dell'organizzazione">
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm" data-testid="org-data">
        <Field label="Organizzazione" value={user?.org_name} />
        {canBilling && b && <>
          <Field label={privato ? "Nome e cognome" : "Ragione sociale"} value={privato ? [b.nome, b.cognome].filter(Boolean).join(" ") : b.ragione_sociale} />
          <Field label="Indirizzo" value={b.indirizzo} />
          <Field label="CAP, comune e provincia" value={[b.cap, b.citta, b.provincia && `(${b.provincia})`].filter(Boolean).join(" ")} />
          <Field label="Nazione" value={b.paese} />
          <Field label="Codice fiscale" value={b.codice_fiscale} />
          <Field label="Partita IVA" value={b.partita_iva} />
          <Field label="Legale rappresentante o soggetto autorizzato" value={b.legale_rappresentante} />
          <Field label="Email" value={b.email_fatturazione} />
          <Field label="PEC" value={b.pec} />
        </>}
      </div>
      {canBilling && <p className="mt-4 text-sm text-slate-500">Questi dati sono gli stessi usati per la fatturazione.{" "}
        {canEdit ? <Link to="/abbonamento#fatturazione" className="font-semibold text-tiffany-fg underline" data-testid="org-data-edit">Modifica in «Il mio abbonamento»</Link> : "Possono essere modificati dall'Organizzatore."}</p>}
    </SectionCard>
  );
}

function Security({ user }) {
  const isPw = user?.auth_provider === "password";
  const [cur, setCur] = useState(""); const [np, setNp] = useState(""); const [np2, setNp2] = useState("");
  const changePw = async (e) => {
    e.preventDefault();
    if (np !== np2) return toast.error("Le password non coincidono");
    try { await api.post("/auth/change-password", { current_password: cur, new_password: np }); toast.success("Password aggiornata"); setCur(""); setNp(""); setNp2(""); }
    catch (err) { toast.error(formatApiError(err.response?.data?.detail)); }
  };
  return (
    <div className="space-y-6">
      <SectionCard title="Accesso">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
          <Field label="Email di accesso" value={user?.email} />
          <Field label="Modalità di accesso" value={isPw ? "Email / Password" : "Google"} />
        </div>
      </SectionCard>
      <SectionCard title="Cambia password">
        {isPw ? (
          <form onSubmit={changePw} className="grid grid-cols-1 sm:grid-cols-3 gap-4 items-end">
            <div className="space-y-1.5"><Label>Password attuale</Label><Input type="password" value={cur} onChange={(e) => setCur(e.target.value)} data-testid="cur-pw" required /></div>
            <div className="space-y-1.5"><Label>Nuova password</Label><Input type="password" value={np} onChange={(e) => setNp(e.target.value)} data-testid="new-pw" required /></div>
            <div className="space-y-1.5"><Label>Conferma</Label><Input type="password" value={np2} onChange={(e) => setNp2(e.target.value)} data-testid="new-pw2" required /></div>
            <div className="sm:col-span-3"><PrimaryButton type="submit" data-testid="change-pw-submit">Aggiorna password</PrimaryButton></div>
          </form>
        ) : (
          <div className="flex items-center gap-2 text-sm text-slate-600"><StatusBadge color="blue">Google</StatusBadge> Account collegato a Google — nessuna password locale.</div>
        )}
      </SectionCard>
    </div>
  );
}

export default function AccountSecurity() {
  const { user } = useAuth();
  const isSuper = user?.role === "superadmin";
  const hasOrg = !isSuper && !!user?.org_id;
  const canBilling = hasOrg && (isOrgAdmin(user) || !!user?.permissions?.subscription_manage);
  const canEdit = isOrgAdmin(user) && !!user?.saas?.enabled;
  const [contracts, setContracts] = useState([]);
  const loadContracts = useCallback(() => { if (hasOrg) api.get("/contracts/me").then(({ data }) => setContracts(data.docs || [])).catch(() => {}); }, [hasOrg]);
  useEffect(() => { loadContracts(); }, [loadContracts]);
  const [params, setParams] = useSearchParams();
  const tabs = [...(hasOrg ? ["organizzazione"] : []), "sicurezza", ...contracts.map((c) => c.doc)];
  const tab = tabs.includes(params.get("tab")) ? params.get("tab") : tabs[0];

  return (
    <div className="animate-fade-up space-y-6 max-w-6xl" data-testid="account-security-page">
      <PageHeader title="Account & Sicurezza" subtitle="Dati dell'organizzazione, sicurezza dell'accesso e documenti contrattuali" />
      <Tabs value={tab} onValueChange={(v) => setParams({ tab: v }, { replace: true })}>
        <TabsList className="mb-4 w-full sm:w-auto overflow-x-auto justify-start h-auto flex-nowrap" data-testid="account-tabs">
          {hasOrg && <TabsTrigger value="organizzazione" className="h-9" data-testid="account-tab-organizzazione">Dati dell'organizzazione</TabsTrigger>}
          <TabsTrigger value="sicurezza" className="h-9" data-testid="account-tab-sicurezza">Sicurezza</TabsTrigger>
          {contracts.map((c) => <TabsTrigger key={c.doc} value={c.doc} className="h-9" data-testid={`profile-tab-${c.doc}`}>{c.label}</TabsTrigger>)}
        </TabsList>
        {hasOrg && <TabsContent value="organizzazione"><div className="max-w-4xl"><OrgData user={user} canBilling={canBilling} canEdit={canEdit} /></div></TabsContent>}
        <TabsContent value="sicurezza"><div className="max-w-4xl"><Security user={user} /></div></TabsContent>
        {contracts.map((c) => <TabsContent key={c.doc} value={c.doc}><ContractTab doc={c.doc} billingHref="/abbonamento#fatturazione" onChanged={loadContracts} /></TabsContent>)}
      </Tabs>
    </div>
  );
}
