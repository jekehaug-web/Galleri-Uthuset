import { AppHeader } from "@/components/AppHeader";
import { requireActor } from "@/lib/session";

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const actor = await requireActor();
  return (
    <div className="min-h-screen">
      <AppHeader user={actor} />
      <div className="page-wrap py-6">{children}</div>
    </div>
  );
}
