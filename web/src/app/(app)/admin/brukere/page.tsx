import { UserAdminForms } from "@/components/UserAdminForms";
import { prisma } from "@/lib/prisma";
import { requireAdmin } from "@/lib/session";

export default async function UsersAdminPage() {
  const admin = await requireAdmin();
  const users = await prisma.user.findMany({
    orderBy: { email: "asc" },
    include: { artist: { select: { name: true } } },
  });

  return (
    <main className="mx-auto max-w-2xl">
      <h1 className="text-2xl font-semibold">Brukere</h1>
      <p className="muted mt-2 mb-5">
        Legg til e-postadresser som skal få tilgang, og sett rolle som administrator eller kunstner.
      </p>
      <UserAdminForms
        currentUserId={admin.id}
        users={users.map((user) => ({
          id: user.id,
          email: user.email,
          name: user.name,
          role: user.role,
          artistName: user.artist?.name ?? null,
        }))}
      />
    </main>
  );
}
