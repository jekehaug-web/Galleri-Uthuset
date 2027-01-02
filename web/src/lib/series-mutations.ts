import { prisma } from "./prisma";
import { canAccessArtist, resolveWriteArtistId, type SessionActor } from "./tenant";

export async function createSeries(actor: SessionActor, name: string, requestedArtistId?: string | null) {
  const trimmed = name.trim();
  if (!trimmed) throw new Error("Serienavn er påkrevd.");
  const artistId = resolveWriteArtistId(actor, requestedArtistId ?? actor.artistId);
  return prisma.series.upsert({
    where: { artistId_name: { artistId, name: trimmed } },
    update: {},
    create: { artistId, name: trimmed },
  });
}

export async function renameSeries(actor: SessionActor, seriesId: string, name: string) {
  const trimmed = name.trim();
  if (!trimmed) throw new Error("Serienavn er påkrevd.");
  const series = await prisma.series.findUnique({ where: { id: seriesId } });
  if (!series || !canAccessArtist(actor, series.artistId)) {
    throw new Error("Fant ikke serien, eller du har ikke tilgang.");
  }
  return prisma.series.update({
    where: { id: series.id },
    data: { name: trimmed },
  });
}

export async function deleteSeries(actor: SessionActor, seriesId: string) {
  const series = await prisma.series.findUnique({ where: { id: seriesId } });
  if (!series || !canAccessArtist(actor, series.artistId)) {
    throw new Error("Fant ikke serien, eller du har ikke tilgang.");
  }
  await prisma.artwork.updateMany({
    where: { seriesId: series.id },
    data: { seriesId: null },
  });
  await prisma.series.delete({ where: { id: series.id } });
}

export async function assignArtworkSeries(
  actor: SessionActor,
  artworkId: string,
  seriesId: string | null,
) {
  const artwork = await prisma.artwork.findUnique({ where: { id: artworkId } });
  if (!artwork || artwork.deletedAt || !canAccessArtist(actor, artwork.artistId)) {
    throw new Error("Fant ikke verket, eller du har ikke tilgang.");
  }
  if (seriesId) {
    const series = await prisma.series.findUnique({ where: { id: seriesId } });
    if (!series || series.artistId !== artwork.artistId) {
      throw new Error("Serien hører ikke til samme kunstner.");
    }
  }
  await prisma.artwork.update({
    where: { id: artwork.id },
    data: { seriesId },
  });
}
