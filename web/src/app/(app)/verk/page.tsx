import Link from "next/link";

import { ArtworkFilters } from "@/components/ArtworkFilters";
import { ArtworkQuickActions } from "@/components/ArtworkQuickActions";
import { artworkListWhere } from "@/lib/artwork-query";
import { STATUS_LABELS } from "@/lib/labels";
import { prisma } from "@/lib/prisma";
import { requireActor } from "@/lib/session";
import { artistScopeWhere } from "@/lib/tenant";
import { dateOnlyString } from "@/lib/sold";

export default async function ArtworksPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const actor = await requireActor();
  const params = await searchParams;
  const filters = {
    q: typeof params.q === "string" ? params.q : "",
    status: typeof params.status === "string" ? params.status : "",
    visibility: typeof params.visibility === "string" ? params.visibility : "",
    seriesId: typeof params.seriesId === "string" ? params.seriesId : "",
    tag: typeof params.tag === "string" ? params.tag : "",
  };

  const [artworks, series, tags] = await Promise.all([
    prisma.artwork.findMany({
      where: artworkListWhere(actor, filters),
      orderBy: { createdAt: "desc" },
      include: {
        artist: { select: { name: true } },
        images: { orderBy: [{ isPrimary: "desc" }, { sortOrder: "asc" }], take: 1 },
      },
    }),
    prisma.series.findMany({
      where: artistScopeWhere(actor),
      orderBy: { name: "asc" },
      include: { artist: { select: { name: true } } },
    }),
    prisma.tag.findMany({
      where: artistScopeWhere(actor),
      orderBy: { name: "asc" },
    }),
  ]);

  const uniqueTags = [...new Map(tags.map((tag) => [tag.name.toLocaleLowerCase("nb-NO"), tag])).values()];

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

      <ArtworkFilters
        values={filters}
        series={series.map((item) => ({
          id: item.id,
          name: item.name,
          artistName: actor.role === "admin" ? item.artist.name : undefined,
        }))}
        tags={uniqueTags.map((tag) => ({ name: tag.name }))}
      />

      {artworks.length === 0 ? (
        <div className="card">
          <p>Ingen verk matcher utvalget.</p>
          <Link href="/verk/ny" className="btn btn-primary mt-4">
            Registrer verk
          </Link>
        </div>
      ) : (
        <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {artworks.map((artwork) => {
            const image = artwork.images[0];
            return (
              <li key={artwork.id} className="card overflow-hidden p-0">
                <Link href={`/verk/${artwork.id}`} className="block no-underline">
                  {image ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={`/api/bilder/${image.id}?v=${encodeURIComponent(image.storageKey)}`}
                      alt={artwork.title}
                      className="h-52 w-full object-cover"
                    />
                  ) : (
                    <div className="flex h-52 items-center justify-center bg-[#eceae3] text-sm muted">
                      Mangler bilde
                    </div>
                  )}
                  <div className="p-4 pb-2">
                    <h2 className="font-semibold">{artwork.title}</h2>
                    <p className="muted text-sm">
                      {artwork.artist.name} · {STATUS_LABELS[artwork.status]}
                      {artwork.price ? ` · ${artwork.price.toString()} ${artwork.currency}` : ""}
                    </p>
                  </div>
                </Link>
                <div className="px-4 pb-4">
                  <ArtworkQuickActions
                    artworkId={artwork.id}
                    status={artwork.status}
                    visibility={artwork.visibility}
                    soldAt={dateOnlyString(artwork.soldAt)}
                    buyer={artwork.buyer}
                  />
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </main>
  );
}
