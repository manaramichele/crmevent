import OrgMessagesBanner from "@/components/OrgMessagesBanner";
import TodoPanel from "@/components/TodoPanel";
import MyTasks from "@/components/gantt/MyTasks";
import NotesPanel from "@/components/NotesPanel";
import SubscriptionExpiryBanner from "@/components/SubscriptionExpiryBanner";
import { NewsBanner } from "@/components/NewsWidgets";
import { ContractNotice } from "@/components/contracts/ContractTab";

export default function Dashboard() {
  return (
    <div className="animate-fade-up space-y-5" data-testid="dashboard">
      <div>
        <h1 className="text-2xl md:text-3xl font-bold tracking-tight text-slate-900 font-display">Dashboard</h1>
        <p className="text-sm text-slate-500 mt-1">Panoramica delle sezioni a cui hai accesso</p>
      </div>
      <SubscriptionExpiryBanner />
      <ContractNotice />
      <NewsBanner />
      <OrgMessagesBanner />
      <MyTasks />
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5" data-testid="dashboard-columns">
        <TodoPanel />
        <NotesPanel />
      </div>
    </div>
  );
}
