import { ArtworkStatus, ArtworkVisibility, Prisma } from "@prisma/client";

import { requireAccessibleArtwork } from "./artwork-access";
import { parseTagList } from "./artwork-input";
import { diffFields, type HistoryChanges } from "./history";
import { buildImageKeys, extensionFromMime, processArtworkImage } from "./images";
import { prisma } from "./prisma";
import { dateOnlyString, resolveSoldFields } from "./sold";
import { getStorage } from "./storage";
import type { SessionActor } from "./tenant";

export type ArtworkSnapshot = {
  title: string;
  description: string | null;
  price: string | null;
  currency: string;
  status: ArtworkStatus;
  visibility: ArtworkVisibility;
  soldAt: string | null;
  buyer: string | null;
  notes: string | null;
  dimensions: string | null;
  technique: string | null;
  year: number | null;
  series: string | null;
  tags: string[];
};

export function snapshotArtwork(artwork: {
  title: string;
  description: string | null;
  price: Prisma.Decimal | null;
  currency: string;
  status: ArtworkStatus;
  visibility: ArtworkVisibility;
  soldAt: Date | null;
  buyer: string | null;
  notes: string | null;
  dimensions: string | null;
  technique: string | null;
  year: number | null;
  series?: { name: string } | null;
  tags?: { tag: { name: string } }[];
}): ArtworkSnapshot {
  return {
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
    series: artwork.series?.name ?? null,
    tags: (artwork.tags ?? []).map((row) => row.tag.name),
  };
}

export async function writeHistory(options: {
  artistId: string;
  artworkId: string;
  userId: string;
  action: string;
  changes: HistoryChanges | Record<string, unknown>;
}) {
  await prisma.artworkHistory.create({
    data: {
      artistId: options.artistId,
      artworkId: options.artworkId,
      userId: options.userId,
      action: options.action,
      changes: options.changes as Prisma.InputJsonValue,
    },
  });
}

async function syncTags(artistId: string, artworkId: string, tagNames: string[]) {
  const existing = await prisma.artworkTag.findMany({
    where: { artworkId },
    include: { tag: true },
  });
  const wanted = new Set(tagNames.map((name) => name.toLocaleLowerCase("nb-NO")));
  for (const row of existing) {
    if (!wanted.has(row.tag.name.toLocaleLowerCase("nb-NO"))) {
      await prisma.artworkTag.delete({
        where: { artworkId_tagId: { artworkId, tagId: row.tagId } },
      });
    }
  }
  for (const name of tagNames) {
    const tag = await prisma.tag.upsert({
      where: { artistId_name: { artistId, name } },
      update: {},
      create: { artistId, name },
    });
    await prisma.artworkTag.upsert({
      where: { artworkId_tagId: { artworkId, tagId: tag.id } },
      update: {},
      create: { artistId, artworkId, tagId: tag.id },
    });
  }
}

async function resolveSeriesId(artistId: string, seriesName: string | null): Promise<string | null> {
  if (!seriesName) return null;
  const series = await prisma.series.upsert({
    where: { artistId_name: { artistId, name: seriesName } },
    update: {},
    create: { artistId, name: seriesName },
  });
  return series.id;
}

export async function updateArtworkRecord(
  actor: SessionActor,
  artworkId: string,
  input: {
    title: string;
    description: string | null;
    price: number | null;
    currency: string;
    status: ArtworkStatus;
    visibility: ArtworkVisibility;
    soldAt: string | null;
    buyer: string | null;
    notes: string | null;
    dimensions: string | null;
    technique: string | null;
    year: number | null;
    seriesName: string | null;
    tags: string | null;
  },
) {
  const artwork = await requireAccessibleArtwork(actor, artworkId);
  const before = snapshotArtwork(artwork);
  const sold = resolveSoldFields({
    nextStatus: input.status,
    soldAt: input.soldAt,
    buyer: input.buyer,
    previousSoldAt: artwork.soldAt,
    previousBuyer: artwork.buyer,
  });
  const seriesId = await resolveSeriesId(artwork.artistId, input.seriesName);
  const tagNames = parseTagList(input.tags);

  const updated = await prisma.artwork.update({
    where: { id: artwork.id },
    data: {
      title: input.title,
      description: input.description,
      price: input.price === null ? null : new Prisma.Decimal(input.price),
      currency: input.currency || "NOK",
      status: input.status,
      visibility: input.visibility,
      soldAt: sold.soldAt,
      buyer: sold.buyer,
      notes: input.notes,
      dimensions: input.dimensions,
      technique: input.technique,
      year: input.year,
      seriesId,
    },
    include: { series: true, tags: { include: { tag: true } } },
  });
  await syncTags(artwork.artistId, artwork.id, tagNames);
  const afterArtwork = await requireAccessibleArtwork(actor, artwork.id);
  const after = snapshotArtwork(afterArtwork);
  const changes = diffFields(before, after);
  if (Object.keys(changes).length) {
    await writeHistory({
      artistId: artwork.artistId,
      artworkId: artwork.id,
      userId: actor.id,
      action: "oppdatert",
      changes,
    });
  }
  return updated;
}

export async function changeArtworkStatus(
  actor: SessionActor,
  artworkId: string,
  input: { status: ArtworkStatus; soldAt?: string | null; buyer?: string | null },
) {
  const artwork = await requireAccessibleArtwork(actor, artworkId);
  const before = snapshotArtwork(artwork);
  const sold = resolveSoldFields({
    nextStatus: input.status,
    soldAt: input.soldAt,
    buyer: input.buyer,
    previousSoldAt: artwork.soldAt,
    previousBuyer: artwork.buyer,
  });
  await prisma.artwork.update({
    where: { id: artwork.id },
    data: {
      status: input.status,
      soldAt: sold.soldAt,
      buyer: sold.buyer,
    },
  });
  const after = snapshotArtwork(await requireAccessibleArtwork(actor, artwork.id));
  const changes = diffFields(before, after);
  if (Object.keys(changes).length) {
    await writeHistory({
      artistId: artwork.artistId,
      artworkId: artwork.id,
      userId: actor.id,
      action: "status_endret",
      changes,
    });
  }
}

export async function changeArtworkVisibility(
  actor: SessionActor,
  artworkId: string,
  visibility: ArtworkVisibility,
) {
  const artwork = await requireAccessibleArtwork(actor, artworkId);
  if (artwork.visibility === visibility) return;
  await prisma.artwork.update({
    where: { id: artwork.id },
    data: { visibility },
  });
  await writeHistory({
    artistId: artwork.artistId,
    artworkId: artwork.id,
    userId: actor.id,
    action: "synlighet_endret",
    changes: { visibility: { from: artwork.visibility, to: visibility } },
  });
}

export async function softDeleteArtwork(actor: SessionActor, artworkId: string) {
  const artwork = await requireAccessibleArtwork(actor, artworkId);
  const deletedAt = new Date();
  await prisma.artwork.update({
    where: { id: artwork.id },
    data: { deletedAt },
  });
  await writeHistory({
    artistId: artwork.artistId,
    artworkId: artwork.id,
    userId: actor.id,
    action: "slettet",
    changes: { deletedAt: { from: null, to: deletedAt.toISOString() } },
  });
}

async function storeImageFile(options: {
  artistId: string;
  artworkId: string;
  file: File;
}) {
  const buffer = Buffer.from(await options.file.arrayBuffer());
  const processed = await processArtworkImage(buffer, options.file.type);
  const keys = buildImageKeys({
    artistId: options.artistId,
    artworkId: options.artworkId,
    originalExtension: extensionFromMime(options.file.type, options.file.name),
  });
  const storage = getStorage();
  await storage.put(keys.originalKey, processed.original, processed.originalMimeType);
  await storage.put(keys.displayKey, processed.display, processed.displayMimeType);
  return { processed, keys };
}

export async function addArtworkImages(actor: SessionActor, artworkId: string, files: File[]) {
  const artwork = await requireAccessibleArtwork(actor, artworkId);
  if (!files.length) throw new Error("Velg minst ett bilde.");
  const startOrder = artwork.images.length;
  const createdIds: string[] = [];
  for (const [index, file] of files.entries()) {
    const stored = await storeImageFile({
      artistId: artwork.artistId,
      artworkId: artwork.id,
      file,
    });
    const image = await prisma.artworkImage.create({
      data: {
        artistId: artwork.artistId,
        artworkId: artwork.id,
        storageKey: stored.keys.displayKey,
        originalStorageKey: stored.keys.originalKey,
        width: stored.processed.width,
        height: stored.processed.height,
        isPrimary: artwork.images.length === 0 && index === 0,
        sortOrder: startOrder + index,
        mimeType: stored.processed.displayMimeType,
      },
    });
    createdIds.push(image.id);
  }
  await writeHistory({
    artistId: artwork.artistId,
    artworkId: artwork.id,
    userId: actor.id,
    action: "bilde_lagt_til",
    changes: {
      images: { from: artwork.images.length, to: artwork.images.length + createdIds.length },
    },
  });
}

export async function removeArtworkImage(actor: SessionActor, artworkId: string, imageId: string) {
  const artwork = await requireAccessibleArtwork(actor, artworkId);
  if (artwork.images.length <= 1) {
    throw new Error("Verket må ha minst ett bilde.");
  }
  const image = artwork.images.find((item) => item.id === imageId);
  if (!image) throw new Error("Fant ikke bildet.");
  await prisma.artworkImage.delete({ where: { id: image.id } });
  if (image.isPrimary) {
    const next = artwork.images.find((item) => item.id !== image.id);
    if (next) {
      await prisma.artworkImage.update({
        where: { id: next.id },
        data: { isPrimary: true },
      });
    }
  }
  await writeHistory({
    artistId: artwork.artistId,
    artworkId: artwork.id,
    userId: actor.id,
    action: "bilde_fjernet",
    changes: { images: { from: artwork.images.length, to: artwork.images.length - 1 } },
  });
}

export async function replaceArtworkImage(
  actor: SessionActor,
  artworkId: string,
  imageId: string,
  file: File,
) {
  const artwork = await requireAccessibleArtwork(actor, artworkId);
  const image = artwork.images.find((item) => item.id === imageId);
  if (!image) throw new Error("Fant ikke bildet.");
  const stored = await storeImageFile({
    artistId: artwork.artistId,
    artworkId: artwork.id,
    file,
  });
  await prisma.artworkImage.update({
    where: { id: image.id },
    data: {
      storageKey: stored.keys.displayKey,
      originalStorageKey: stored.keys.originalKey,
      width: stored.processed.width,
      height: stored.processed.height,
      mimeType: stored.processed.displayMimeType,
    },
  });
  await writeHistory({
    artistId: artwork.artistId,
    artworkId: artwork.id,
    userId: actor.id,
    action: "bilde_erstattet",
    changes: { images: { from: "forrige bilde", to: "nytt bilde, original bevart" } },
  });
}

export async function setPrimaryArtworkImage(actor: SessionActor, artworkId: string, imageId: string) {
  const artwork = await requireAccessibleArtwork(actor, artworkId);
  const image = artwork.images.find((item) => item.id === imageId);
  if (!image) throw new Error("Fant ikke bildet.");
  const hadPrimary = artwork.images.some((item) => item.isPrimary);
  await prisma.artworkImage.updateMany({
    where: { artworkId: artwork.id },
    data: { isPrimary: false },
  });
  await prisma.artworkImage.update({
    where: { id: image.id },
    data: { isPrimary: true },
  });
  await writeHistory({
    artistId: artwork.artistId,
    artworkId: artwork.id,
    userId: actor.id,
    action: "hovedbilde_satt",
    changes: { primaryImage: { from: hadPrimary ? "forrige hovedbilde" : null, to: "valgt bilde" } },
  });
}

export async function reorderArtworkImages(actor: SessionActor, artworkId: string, imageIds: string[]) {
  const artwork = await requireAccessibleArtwork(actor, artworkId);
  const currentIds = artwork.images.map((image) => image.id);
  if (imageIds.length !== currentIds.length || imageIds.some((id) => !currentIds.includes(id))) {
    throw new Error("Ugyldig bilderekkefølge.");
  }
  await prisma.$transaction(
    imageIds.map((id, index) =>
      prisma.artworkImage.update({
        where: { id },
        data: { sortOrder: index },
      }),
    ),
  );
  await writeHistory({
    artistId: artwork.artistId,
    artworkId: artwork.id,
    userId: actor.id,
    action: "bilder_sortert",
    changes: { imageOrder: { from: `${currentIds.length} bilder`, to: "ny rekkefølge" } },
  });
}
