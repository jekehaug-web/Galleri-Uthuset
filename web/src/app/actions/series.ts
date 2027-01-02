"use server";

import { revalidatePath } from "next/cache";

import { requireActor } from "@/lib/session";
import { assignArtworkSeries, createSeries, deleteSeries, renameSeries } from "@/lib/series-mutations";
import { writeHistory } from "@/lib/artwork-mutations";
import { prisma } from "@/lib/prisma";
import { canAccessArtist } from "@/lib/tenant";

function textField(formData: FormData, name: string): string {
  const value = formData.get(name);
  return typeof value === "string" ? value : "";
}

export async function createSeriesAction(formData: FormData) {
  const actor = await requireActor();
  try {
    await createSeries(actor, textField(formData, "name"), textField(formData, "artistId") || actor.artistId);
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Kunne ikke opprette serien." };
  }
  revalidatePath("/serier");
  revalidatePath("/verk");
  return { ok: true };
}

export async function renameSeriesAction(formData: FormData) {
  const actor = await requireActor();
  try {
    await renameSeries(actor, textField(formData, "seriesId"), textField(formData, "name"));
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Kunne ikke gi serien nytt navn." };
  }
  revalidatePath("/serier");
  revalidatePath("/verk");
  return { ok: true };
}

export async function deleteSeriesAction(formData: FormData) {
  const actor = await requireActor();
  if (textField(formData, "confirm") !== "slett") {
    return { error: "Sletting av serie må bekreftes." };
  }
  try {
    await deleteSeries(actor, textField(formData, "seriesId"));
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Kunne ikke slette serien." };
  }
  revalidatePath("/serier");
  revalidatePath("/verk");
  return { ok: true };
}

export async function assignArtworkSeriesAction(formData: FormData) {
  const actor = await requireActor();
  const artworkId = textField(formData, "artworkId");
  const seriesId = textField(formData, "seriesId") || null;
  const artwork = await prisma.artwork.findUnique({
    where: { id: artworkId },
    include: { series: true },
  });
  if (!artwork || artwork.deletedAt || !canAccessArtist(actor, artwork.artistId)) {
    return { error: "Fant ikke verket, eller du har ikke tilgang." };
  }
  try {
    await assignArtworkSeries(actor, artworkId, seriesId);
    const next = seriesId
      ? await prisma.series.findUnique({ where: { id: seriesId } })
      : null;
    await writeHistory({
      artistId: artwork.artistId,
      artworkId: artwork.id,
      userId: actor.id,
      action: "serie_endret",
      changes: { series: { from: artwork.series?.name ?? null, to: next?.name ?? null } },
    });
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Kunne ikke knytte serien." };
  }
  revalidatePath("/verk");
  revalidatePath(`/verk/${artworkId}`);
  revalidatePath("/serier");
  return { ok: true };
}
