import Link from "next/link";
import { notFound } from "next/navigation";

import { STATUS_LABELS, VISIBILITY_LABELS } from "@/lib/labels";
import { prisma } from "@/lib/prisma";
import { requireActor } from "@/lib/session";
import { canAccessArtist } from "@/lib/tenant";

export default async function ArtworkDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const actor = await requireActor();
  const { id } = await params;
  const artwork = await prisma.artwork.findUnique({
    where: { id },
    include: {
      artist: true,
      series: true,
      images: { orderBy: [{ isPrimary: "desc" }, { sortOrder: "asc" }] },
      tags: { include: { tag: true } },
      history: { orderBy: { createdAt: "desc" }, take: 20, include: { user: true } },
    },
  });

  if (!artwork || !canAccessArtist(actor, artwork.artistId)) {
    notFound();
  }

  const primary = artwork.images.find((image) => image.isPrimary) ?? artwork.images[0];

  return (
    <main className="mx-auto max-w-3xl">
      <p className="mb-3">
        <Link href="/verk" className="muted">
          ← Tilbake til verk
        </Link>
      </p>
      <h1 className="text-2xl font-semibold">{artwork.title}</h1>
      <p className="muted mt-1">
        {artwork.artist.name} · {STATUS_LABELS[artwork.status]} · {VISIBILITY_LABELS[artwork.visibility]}
      </p>

      {primary ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={`/api/bilder/${primary.id}`}
          alt={artwork.title}
          className="mt-5 w-full rounded-2xl border border-[var(--line)] object-contain"
        />
      ) : null}

      {artwork.images.length > 1 ? (
        <ul className="mt-3 grid grid-cols-3 gap-2 sm:grid-cols-4">
          {artwork.images.map((image) => (
            <li key={image.id}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={`/api/bilder/${image.id}`}
                alt=""
                className="h-24 w-full rounded-xl object-cover"
              />
            </li>
          ))}
        </ul>
      ) : null}

      <dl className="card mt-5 grid gap-3 sm:grid-cols-2">
        <div>
          <dt className="muted text-sm">Pris</dt>
          <dd>{artwork.price ? `${artwork.price.toString()} ${artwork.currency}` : "Ikke satt"}</dd>
        </div>
        <div>
          <dt className="muted text-sm">Kjøper</dt>
          <dd>{artwork.buyer || "—"}</dd>
        </div>
        <div>
          <dt className="muted text-sm">Dato solgt</dt>
          <dd>{artwork.soldAt ? artwork.soldAt.toISOString().slice(0, 10) : "—"}</dd>
        </div>
        <div>
          <dt className="muted text-sm">Opprettet</dt>
          <dd>{artwork.createdAt.toISOString().slice(0, 10)}</dd>
        </div>
        <div>
          <dt className="muted text-sm">Mål</dt>
          <dd>{artwork.dimensions || "—"}</dd>
        </div>
        <div>
          <dt className="muted text-sm">Teknikk</dt>
          <dd>{artwork.technique || "—"}</dd>
        </div>
        <div>
          <dt className="muted text-sm">År</dt>
          <dd>{artwork.year ?? "—"}</dd>
        </div>
        <div>
          <dt className="muted text-sm">Serie</dt>
          <dd>{artwork.series?.name || "—"}</dd>
        </div>
        <div className="sm:col-span-2">
          <dt className="muted text-sm">Stikkord</dt>
          <dd>{artwork.tags.map((row) => row.tag.name).join(", ") || "—"}</dd>
        </div>
        <div className="sm:col-span-2">
          <dt className="muted text-sm">Beskrivelse</dt>
          <dd>{artwork.description || "—"}</dd>
        </div>
        <div className="sm:col-span-2">
          <dt className="muted text-sm">Notater</dt>
          <dd>{artwork.notes || "—"}</dd>
        </div>
      </dl>

      <section className="mt-6">
        <h2 className="text-lg font-semibold">Historikk</h2>
        {artwork.history.length === 0 ? (
          <p className="muted mt-2">Ingen hendelser ennå.</p>
        ) : (
          <ul className="mt-3 flex flex-col gap-2">
            {artwork.history.map((event) => (
              <li key={event.id} className="card">
                <p className="font-medium">{event.action}</p>
                <p className="muted text-sm">
                  {event.createdAt.toISOString().slice(0, 16).replace("T", " ")} ·{" "}
                  {event.user?.name || event.user?.email || "ukjent"}
                </p>
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}
