import { useEffect } from "react";
import { Navigate, useSearchParams } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { PageHeader } from "@/components/crm";
import { isOrgAdmin } from "@/lib/perms";
import Account from "@/pages/Account";
import MySubscription from "@/components/MySubscription";
import MyServices from "@/components/MyServices";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";

export default function SubscriptionPage() {
  const { user } = useAuth();
  const isSuper = user?.role === "superadmin";
  const showSub = (isOrgAdmin(user) || !!user?.permissions?.subscription_manage) && !isSuper && !!user?.saas?.enabled;
  const showServices = !isSuper && !!user?.org_id && !isOrgAdmin(user) && !!user?.permissions?.marketplace_purchase;
  const [params, setParams] = useSearchParams();
  useEffect(() => {
    if (window.location.hash !== "#fatturazione") return undefined;
    const t = setTimeout(() => document.getElementById("fatturazione")?.scrollIntoView({ behavior: "smooth" }), 1200);
    return () => clearTimeout(t);
  }, []);
  if (!showSub && !showServices) return <Navigate to="/profilo" replace />;
  const tab = showServices && (params.get("tab") === "servizi" || !showSub) ? "servizi" : "abbonamento";
  return (
    <div className="animate-fade-up space-y-6 max-w-6xl" data-testid="subscription-page">
      <PageHeader title="Il mio abbonamento" subtitle="Piano, pagamenti, dati di fatturazione e fatture" />
      <Tabs value={tab} onValueChange={(v) => setParams({ tab: v }, { replace: true })}>
        {showSub && showServices && <TabsList className="mb-4" data-testid="profile-tabs">
          <TabsTrigger value="abbonamento" className="h-9" data-testid="profile-tab-abbonamento">Il mio abbonamento</TabsTrigger>
          <TabsTrigger value="servizi" className="h-9" data-testid="profile-tab-servizi">Servizi aggiuntivi</TabsTrigger>
        </TabsList>}
        {showSub && <TabsContent value="abbonamento" className="space-y-4"><MySubscription />{isOrgAdmin(user) && <div id="fatturazione" className="max-w-3xl scroll-mt-24"><Account embedded hideCredits /></div>}</TabsContent>}
        {showServices && <TabsContent value="servizi"><MyServices /></TabsContent>}
      </Tabs>
    </div>
  );
}
