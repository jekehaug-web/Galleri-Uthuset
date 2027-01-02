"use server";

import { ArtworkStatus, ArtworkVisibility, Prisma } from "@prisma/client";
import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { artworkFieldsSchema, parseTagList, requireAtLeastOneImage } from "@/lib/artwork-input";
import {
  addArtworkImages,
  changeArtworkStatus,
  changeArtworkVisibility,
  removeArtworkImage,
  reorderArtworkImages,
  replaceArtworkImage,
  setPrimaryArtworkImage,
  softDeleteArtwork,
  updateArtworkRecord,
  writeHistory,
} from "@/lib/artwork-mutations";
import { buildImageKeys, extensionFromMime, isAllowedImageMime, processArtworkImage } from "@/lib/images";
import { prisma } from "@/lib/prisma";
import { requireActor } from "@/lib/session";
import { resolveSoldFields } from "@/lib/sold";
import { getStorage } from "@/lib/storage";
import { resolveWriteArtistId } from "@/lib/tenant";

const MAX_FILE_BYTES = 20 * 1024 * 1024;
const MAX_FILES = 12;

function asFiles(formData: FormData, key = "images"): File[] {
  return formData
    .getAll(key)
    .filter((value): value is File => value instanceof File && value.size > 0);
}

function textField(formData: FormData, name: string): string {
  const value = formData.get(name);
  return typeof value === "string" ? value : "";
}

function parseArtworkFields(formData: FormData) {
  return artworkFieldsSchema.parse({
    title: textField(formData, "title"),
    description: textField(formData, "description"),
    price: textField(formData, "price"),
    currency: textField(formData, "currency") || "NOK",
    status: textField(formData, "status") || "tilgjengelig",
    visibility: textField(formData, "visibility") || "privat",
    soldAt: textField(formData, "soldAt"),
    buyer: textField(formData, "buyer"),
    notes: textField(formData, "notes"),
    dimensions: textField(formData, "dimensions"),
    technique: textField(formData, "technique"),
    year: textField(formData, "year"),
    artistId: textField(formData, "artistId"),
    seriesName: textField(formData, "seriesName"),
    tags: textField(formData, "tags"),
  });
}

function validateFiles(files: File[]): string | null {
  if (files.length > MAX_FILES) {
    return `Du kan laste opp maks ${MAX_FILES} bilder om gangen.`;
  }
  for (const file of files) {
    if (file.size > MAX_FILE_BYTES) {
      return `Filen «${file.name}» er større enn 20 MB.`;
    }
    if (file.type && !isAllowedImageMime(file.type) && !file.type.startsWith("image/")) {
      return `Filen «${file.name}» er ikke et bilde.`;
    }
  }
  return null;
}

function revalidateArtwork(artworkId: string) {
  revalidatePath("/verk");
  revalidatePath(`/verk/${artworkId}`);
  revalidatePath(`/verk/${artworkId}/rediger`);
  revalidatePath("/serier");
}

export async function createArtwork(formData: FormData) {
  const actor = await requireActor();
  const files = asFiles(formData);
  try {
    requireAtLeastOneImage(files.length);
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Minst ett bilde er påkrevd." };
  }
  const fileError = validateFiles(files);
  if (fileError) return { error: fileError };

  let fields;
  try {
    fields = parseArtworkFields(formData);
  } catch (error) {
    const message = error instanceof Error ? error.message : "Kunne ikke lese skjemafeltene.";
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

  let sold;
  try {
    sold = resolveSoldFields({
      nextStatus: fields.status as ArtworkStatus,
      soldAt: fields.soldAt,
      buyer: fields.buyer ?? null,
    });
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Ugyldig salgsdato." };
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
      soldAt: sold.soldAt,
      buyer: sold.buyer,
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

    await writeHistory({
      artistId,
      artworkId: artwork.id,
      userId: actor.id,
      action: "opprettet",
      changes: {
        title: { from: null, to: artwork.title },
        status: { from: null, to: artwork.status },
        visibility: { from: null, to: artwork.visibility },
        images: { from: 0, to: files.length },
      },
    });
  } catch (error) {
    await prisma.artwork.delete({ where: { id: artwork.id } }).catch(() => undefined);
    const message = error instanceof Error ? error.message : "Kunne ikke lagre bildene.";
    return { error: message };
  }

  revalidateArtwork(artwork.id);
  redirect(`/verk/${artwork.id}`);
}

export async function updateArtwork(formData: FormData) {
  const actor = await requireActor();
  const artworkId = textField(formData, "artworkId");
  if (!artworkId) return { error: "Mangler verk." };

  let fields;
  try {
    fields = parseArtworkFields(formData);
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Kunne ikke lese skjemafeltene." };
  }

  try {
    await updateArtworkRecord(actor, artworkId, {
      title: fields.title,
      description: fields.description ?? null,
      price: fields.price ?? null,
      currency: fields.currency || "NOK",
      status: fields.status as ArtworkStatus,
      visibility: fields.visibility as ArtworkVisibility,
      soldAt: fields.soldAt ?? null,
      buyer: fields.buyer ?? null,
      notes: fields.notes ?? null,
      dimensions: fields.dimensions ?? null,
      technique: fields.technique ?? null,
      year: fields.year ?? null,
      seriesName: fields.seriesName ?? null,
      tags: fields.tags ?? null,
    });
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Kunne ikke lagre endringene." };
  }

  revalidateArtwork(artworkId);
  redirect(`/verk/${artworkId}`);
}

export async function updateArtworkStatusAction(formData: FormData) {
  const actor = await requireActor();
  const artworkId = textField(formData, "artworkId");
  const status = textField(formData, "status") as ArtworkStatus;
  try {
    await changeArtworkStatus(actor, artworkId, {
      status,
      soldAt: textField(formData, "soldAt") || null,
      buyer: textField(formData, "buyer") || null,
    });
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Kunne ikke endre status." };
  }
  revalidateArtwork(artworkId);
  return { ok: true };
}

export async function updateArtworkVisibilityAction(formData: FormData) {
  const actor = await requireActor();
  const artworkId = textField(formData, "artworkId");
  const visibility = textField(formData, "visibility") as ArtworkVisibility;
  try {
    await changeArtworkVisibility(actor, artworkId, visibility);
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Kunne ikke endre synlighet." };
  }
  revalidateArtwork(artworkId);
  return { ok: true };
}

export async function deleteArtworkAction(formData: FormData) {
  const actor = await requireActor();
  const artworkId = textField(formData, "artworkId");
  const confirmed = textField(formData, "confirm") === "slett";
  if (!confirmed) {
    return { error: "Sletting må bekreftes." };
  }
  try {
    await softDeleteArtwork(actor, artworkId);
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Kunne ikke slette verket." };
  }
  revalidatePath("/verk");
  redirect("/verk");
}

export async function addArtworkImagesAction(formData: FormData) {
  const actor = await requireActor();
  const artworkId = textField(formData, "artworkId");
  const files = asFiles(formData);
  const fileError = validateFiles(files);
  if (fileError) return { error: fileError };
  try {
    await addArtworkImages(actor, artworkId, files);
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Kunne ikke legge til bilder." };
  }
  revalidateArtwork(artworkId);
  return { ok: true };
}

export async function removeArtworkImageAction(formData: FormData) {
  const actor = await requireActor();
  const artworkId = textField(formData, "artworkId");
  const imageId = textField(formData, "imageId");
  try {
    await removeArtworkImage(actor, artworkId, imageId);
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Kunne ikke fjerne bildet." };
  }
  revalidateArtwork(artworkId);
  return { ok: true };
}

export async function replaceArtworkImageAction(formData: FormData) {
  const actor = await requireActor();
  const artworkId = textField(formData, "artworkId");
  const imageId = textField(formData, "imageId");
  const file = formData.get("image");
  if (!(file instanceof File) || file.size === 0) {
    return { error: "Velg et nytt bilde." };
  }
  const fileError = validateFiles([file]);
  if (fileError) return { error: fileError };
  try {
    await replaceArtworkImage(actor, artworkId, imageId, file);
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Kunne ikke erstatte bildet." };
  }
  revalidateArtwork(artworkId);
  return { ok: true };
}

export async function setPrimaryArtworkImageAction(formData: FormData) {
  const actor = await requireActor();
  const artworkId = textField(formData, "artworkId");
  const imageId = textField(formData, "imageId");
  try {
    await setPrimaryArtworkImage(actor, artworkId, imageId);
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Kunne ikke sette hovedbilde." };
  }
  revalidateArtwork(artworkId);
  return { ok: true };
}

export async function reorderArtworkImagesAction(formData: FormData) {
  const actor = await requireActor();
  const artworkId = textField(formData, "artworkId");
  const imageIds = textField(formData, "imageIds")
    .split(",")
    .map((id) => id.trim())
    .filter(Boolean);
  try {
    await reorderArtworkImages(actor, artworkId, imageIds);
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Kunne ikke endre rekkefølgen." };
  }
  revalidateArtwork(artworkId);
  return { ok: true };
}
