import { redirect } from "next/navigation";

import { auth } from "@/auth";
import type { SessionActor } from "@/lib/tenant";

export async function requireActor(): Promise<SessionActor & { email: string; name: string | null }> {
  const session = await auth();
  if (!session?.user?.id || !session.user.email) {
    redirect("/logg-inn");
  }
  return {
    id: session.user.id,
    email: session.user.email,
    name: session.user.name ?? null,
    role: session.user.role,
    artistId: session.user.artistId,
  };
}

export async function requireAdmin() {
  const actor = await requireActor();
  if (actor.role !== "admin") {
    redirect("/verk");
  }
  return actor;
}
