import { prisma } from "@/lib/prisma";

export const dynamic = "force-dynamic";

export default async function HealthPage() {
  let database = "utilgjengelig";
  try {
    await prisma.$queryRaw`SELECT 1`;
    database = "ok";
  } catch {
    database = "utilgjengelig";
  }

  return (
    <main className="page-wrap py-10">
      <h1 className="text-2xl font-semibold">Helse</h1>
      <p className="muted mt-2">Enkel status for den nye Next.js-versjonen.</p>
      <dl className="card mt-6 grid gap-3">
        <div>
          <dt className="muted text-sm">App</dt>
          <dd>kjører</dd>
        </div>
        <div>
          <dt className="muted text-sm">Database</dt>
          <dd>{database}</dd>
        </div>
      </dl>
    </main>
  );
}
