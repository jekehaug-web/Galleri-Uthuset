import { SeriesManager } from "@/components/SeriesManager";
import { prisma } from "@/lib/prisma";
import { requireActor } from "@/lib/session";
import { artistScopeWhere } from "@/lib/tenant";

export default async function SeriesPage() {
  const actor = await requireActor();
  const [series, artists] = await Promise.all([
    prisma.series.findMany({
      where: artistScopeWhere(actor),
      orderBy: { name: "asc" },
      include: {
        artist: { select: { name: true } },
        _count: { select: { artworks: { where: { deletedAt: null } } } },
      },
    }),
    actor.role === "admin"
      ? prisma.artist.findMany({ orderBy: { name: "asc" }, select: { id: true, name: true } })
      : Promise.resolve([]),
  ]);

  return (
    <main className="mx-auto max-w-2xl">
      <h1 className="text-2xl font-semibold">Serier</h1>
      <p className="muted mt-2 mb-5">Opprett, gi nytt navn eller slett serier. Verk knyttes til serie når du redigerer dem.</p>
      <SeriesManager
        isAdmin={actor.role === "admin"}
        defaultArtistId={actor.artistId}
        artists={artists}
        series={series.map((item) => ({
          id: item.id,
          name: item.name,
          artistName: item.artist.name,
          artworkCount: item._count.artworks,
        }))}
      />
    </main>
  );
}
