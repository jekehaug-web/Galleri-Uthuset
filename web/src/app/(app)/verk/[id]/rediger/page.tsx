import Link from "next/link";
import { notFound } from "next/navigation";

import { ArtworkEditForm } from "@/components/ArtworkEditForm";
import { ArtworkImageManager } from "@/components/ArtworkImageManager";
import { prisma } from "@/lib/prisma";
import { requireActor } from "@/lib/session";
import { dateOnlyString } from "@/lib/sold";
import { canAccessArtist } from "@/lib/tenant";

export default async function EditArtworkPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const actor = await requireActor();
  const { id } = await params;
  const artwork = await prisma.artwork.findUnique({
    where: { id },
    include: {
      series: true,
      images: { orderBy: [{ sortOrder: "asc" }, { createdAt: "asc" }] },
      tags: { include: { tag: true } },
    },
  });

  if (!artwork || artwork.deletedAt || !canAccessArtist(actor, artwork.artistId)) {
    notFound();
  }

  const series = await prisma.series.findMany({
    where: { artistId: artwork.artistId },
    orderBy: { name: "asc" },
    select: { id: true, name: true },
  });

  return (
    <main className="mx-auto flex max-w-3xl flex-col gap-6">
      <div>
        <p className="mb-3">
          <Link href={`/verk/${artwork.id}`} className="muted">
            ← Tilbake til verket
          </Link>
        </p>
        <h1 className="text-2xl font-semibold">Rediger verk</h1>
        <p className="muted mt-2">Endre opplysninger og bilder. Alle endringer lagres i historikken.</p>
      </div>

      <ArtworkEditForm
        series={series}
        artwork={{
          id: artwork.id,
          artistId: artwork.artistId,
          title: artwork.title,
          description: artwork.description,
          price: artwork.price ? artwork.price.toString() : null,
          currency: artwork.currency,
          status: artwork.status,
          visibility: artwork.visibility,
          soldAt: dateOnlyString(artwork.soldAt),
          buyer: artwork.buyer,
          notes: artwork.notes,
          dimensions: artwork.dimensions,
          technique: artwork.technique,
          year: artwork.year,
          seriesName: artwork.series?.name ?? null,
          tags: artwork.tags.map((row) => row.tag.name).join(", "),
        }}
      />

      <ArtworkImageManager
        artworkId={artwork.id}
        images={artwork.images.map((image) => ({
          id: image.id,
          isPrimary: image.isPrimary,
          version: image.storageKey,
        }))}
      />
    </main>
  );
}
