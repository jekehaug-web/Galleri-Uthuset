"use server";

import { ArtworkStatus, ArtworkVisibility, Prisma } from "@prisma/client";
import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { artworkFieldsSchema, parseTagList, requireAtLeastOneImage } from "@/lib/artwork-input";
import { buildImageKeys, extensionFromMime, isAllowedImageMime, processArtworkImage } from "@/lib/images";
import { prisma } from "@/lib/prisma";
import { requireActor } from "@/lib/session";
import { getStorage } from "@/lib/storage";
import { resolveWriteArtistId } from "@/lib/tenant";

const MAX_FILE_BYTES = 20 * 1024 * 1024;
const MAX_FILES = 12;

function asFiles(formData: FormData): File[] {
  return formData
    .getAll("images")
    .filter((value): value is File => value instanceof File && value.size > 0);
}

export async function createArtwork(formData: FormData) {
  const actor = await requireActor();
  const files = asFiles(formData);
  try {
    requireAtLeastOneImage(files.length);
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Minst ett bilde er påkrevd." };
  }
  if (files.length > MAX_FILES) {
    return { error: `Du kan laste opp maks ${MAX_FILES} bilder om gangen.` };
  }

  let fields;
  try {
    const text = (name: string) => {
      const value = formData.get(name);
      return typeof value === "string" ? value : "";
    };
    fields = artworkFieldsSchema.parse({
      title: text("title"),
      description: text("description"),
      price: text("price"),
      currency: text("currency") || "NOK",
      status: text("status") || "tilgjengelig",
      visibility: text("visibility") || "privat",
      soldAt: text("soldAt"),
      buyer: text("buyer"),
      notes: text("notes"),
      dimensions: text("dimensions"),
      technique: text("technique"),
      year: text("year"),
      artistId: text("artistId"),
      seriesName: text("seriesName"),
      tags: text("tags"),
    });
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Kunne ikke lese skjemafeltene.";
    return { error: message };
  }

  let artistId: string;
  try {
    artistId = resolveWriteArtistId(actor, fields.artistId);
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Mangler kunstner." };
  }

  const artist = await prisma.artist.findUnique({ where: { id: artistId } });
  if (!artist) {
    return { error: "Fant ikke kunstneren." };
  }

  for (const file of files) {
    if (file.size > MAX_FILE_BYTES) {
      return { error: `Filen «${file.name}» er større enn 20 MB.` };
    }
    if (file.type && !isAllowedImageMime(file.type) && !file.type.startsWith("image/")) {
      return { error: `Filen «${file.name}» er ikke et bilde.` };
    }
  }

  const primaryIndexRaw = Number(formData.get("primaryIndex") ?? 0);
  const primaryIndex =
    Number.isInteger(primaryIndexRaw) && primaryIndexRaw >= 0 && primaryIndexRaw < files.length
      ? primaryIndexRaw
      : 0;

  let seriesId: string | null = null;
  if (fields.seriesName) {
    const series = await prisma.series.upsert({
      where: { artistId_name: { artistId, name: fields.seriesName } },
      update: {},
      create: { artistId, name: fields.seriesName },
    });
    seriesId = series.id;
  }

  const soldAt = fields.soldAt ? new Date(fields.soldAt) : null;
  if (soldAt && Number.isNaN(soldAt.getTime())) {
    return { error: "Ugyldig salgsdato." };
  }

  const artwork = await prisma.artwork.create({
    data: {
      artistId,
      title: fields.title,
      description: fields.description ?? null,
      price: fields.price === null || fields.price === undefined ? null : new Prisma.Decimal(fields.price),
      currency: fields.currency || "NOK",
      status: fields.status as ArtworkStatus,
      visibility: (fields.visibility as ArtworkVisibility) ?? "privat",
      soldAt,
      buyer: fields.buyer ?? null,
      notes: fields.notes ?? null,
      dimensions: fields.dimensions ?? null,
      technique: fields.technique ?? null,
      year: fields.year ?? null,
      seriesId,
    },
  });

  const storage = getStorage();
  const tagNames = parseTagList(fields.tags ?? null);

  try {
    for (const [index, file] of files.entries()) {
      const buffer = Buffer.from(await file.arrayBuffer());
      const processed = await processArtworkImage(buffer, file.type);
      const keys = buildImageKeys({
        artistId,
        artworkId: artwork.id,
        originalExtension: extensionFromMime(file.type, file.name),
      });
      await storage.put(keys.originalKey, processed.original, processed.originalMimeType);
      await storage.put(keys.displayKey, processed.display, processed.displayMimeType);
      await prisma.artworkImage.create({
        data: {
          artistId,
          artworkId: artwork.id,
          storageKey: keys.displayKey,
          originalStorageKey: keys.originalKey,
          width: processed.width,
          height: processed.height,
          isPrimary: index === primaryIndex,
          sortOrder: index,
          mimeType: processed.displayMimeType,
        },
      });
    }

    for (const name of tagNames) {
      const tag = await prisma.tag.upsert({
        where: { artistId_name: { artistId, name } },
        update: {},
        create: { artistId, name },
      });
      await prisma.artworkTag.create({
        data: { artistId, artworkId: artwork.id, tagId: tag.id },
      });
    }

    await prisma.artworkHistory.create({
      data: {
        artistId,
        artworkId: artwork.id,
        userId: actor.id,
        action: "opprettet",
        changes: {
          title: artwork.title,
          status: artwork.status,
          visibility: artwork.visibility,
          imageCount: files.length,
        },
      },
    });
  } catch (error) {
    await prisma.artwork.delete({ where: { id: artwork.id } }).catch(() => undefined);
    const message = error instanceof Error ? error.message : "Kunne ikke lagre bildene.";
    return { error: message };
  }

  revalidatePath("/verk");
  redirect(`/verk/${artwork.id}`);
}
