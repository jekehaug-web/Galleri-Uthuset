import Link from "next/link";

import { STATUS_LABELS } from "@/lib/labels";
import { prisma } from "@/lib/prisma";
import { requireActor } from "@/lib/session";
import { artistScopeWhere } from "@/lib/tenant";

export default async function ArtworksPage() {
  const actor = await requireActor();
  const artworks = await prisma.artwork.findMany({
    where: artistScopeWhere(actor),
    orderBy: { createdAt: "desc" },
    include: {
      artist: { select: { name: true } },
      images: { orderBy: [{ isPrimary: "desc" }, { sortOrder: "asc" }], take: 1 },
    },
  });

  return (
    <main>
      <div className="mb-5 flex items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Verk</h1>
          <p className="muted">
            {actor.role === "admin" ? "Alle kunstnere" : "Ditt arkiv"} · {artworks.length} verk
          </p>
        </div>
        <Link href="/verk/ny" className="btn btn-primary">
          Nytt verk
        </Link>
      </div>

      {artworks.length === 0 ? (
        <div className="card">
          <p>Ingen verk er registrert ennå.</p>
          <Link href="/verk/ny" className="btn btn-primary mt-4">
            Registrer første verk
          </Link>
        </div>
      ) : (
        <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {artworks.map((artwork) => {
            const image = artwork.images[0];
            return (
              <li key={artwork.id}>
                <Link href={`/verk/${artwork.id}`} className="card block overflow-hidden p-0 no-underline">
                  {image ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={`/api/bilder/${image.id}`}
                      alt={artwork.title}
                      className="h-52 w-full object-cover"
                    />
                  ) : (
                    <div className="flex h-52 items-center justify-center bg-[#eceae3] text-sm muted">
                      Mangler bilde
                    </div>
                  )}
                  <div className="p-4">
                    <h2 className="font-semibold">{artwork.title}</h2>
                    <p className="muted text-sm">
                      {artwork.artist.name} · {STATUS_LABELS[artwork.status]}
                      {artwork.price ? ` · ${artwork.price.toString()} ${artwork.currency}` : ""}
                    </p>
                  </div>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </main>
  );
}
