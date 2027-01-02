import { prisma } from "./prisma";
import { canAccessArtist, type SessionActor } from "./tenant";

export async function getAccessibleArtwork(actor: SessionActor, artworkId: string) {
  const artwork = await prisma.artwork.findUnique({
    where: { id: artworkId },
    include: {
      images: { orderBy: [{ sortOrder: "asc" }, { createdAt: "asc" }] },
      tags: { include: { tag: true } },
      series: true,
    },
  });
  if (!artwork || artwork.deletedAt || !canAccessArtist(actor, artwork.artistId)) {
    return null;
  }
  return artwork;
}

export async function requireAccessibleArtwork(actor: SessionActor, artworkId: string) {
  const artwork = await getAccessibleArtwork(actor, artworkId);
  if (!artwork) {
    throw new Error("Fant ikke verket, eller du har ikke tilgang.");
  }
  return artwork;
}
