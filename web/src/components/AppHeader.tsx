import Link from "next/link";

import { logout } from "@/app/actions/auth";
import { ROLE_LABELS } from "@/lib/labels";

type HeaderUser = {
  name: string | null;
  email: string;
  role: "admin" | "artist";
};

export function AppHeader({ user }: { user: HeaderUser }) {
  return (
    <header className="border-b border-[var(--line)] bg-white">
      <div className="page-wrap flex flex-col gap-3 py-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <Link href="/verk" className="text-lg font-semibold tracking-tight no-underline">
            Galleri Uthuset
          </Link>
          <p className="muted text-sm">
            {user.name || user.email} · {ROLE_LABELS[user.role]}
          </p>
        </div>
        <nav className="flex flex-wrap gap-2">
          <Link href="/verk" className="btn btn-secondary">
            Verk
          </Link>
          <Link href="/verk/ny" className="btn btn-primary">
            Nytt verk
          </Link>
          <Link href="/serier" className="btn btn-secondary">
            Serier
          </Link>
          {user.role === "admin" ? (
            <Link href="/admin/brukere" className="btn btn-secondary">
              Brukere
            </Link>
          ) : null}
          <form action={logout}>
            <button type="submit" className="btn btn-secondary">
              Logg ut
            </button>
          </form>
        </nav>
      </div>
    </header>
  );
}
