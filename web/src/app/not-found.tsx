import Link from "next/link";

export default function NotFound() {
  return (
    <main className="page-wrap py-16">
      <h1 className="text-2xl font-semibold">Fant ikke siden</h1>
      <p className="muted mt-2">Siden finnes ikke, eller du har ikke tilgang til den.</p>
      <Link href="/verk" className="btn btn-primary mt-6">
        Til verk
      </Link>
    </main>
  );
}
