"use server";

import { revalidatePath } from "next/cache";
import { z } from "zod";

import { hashPassword } from "@/lib/password";
import { prisma } from "@/lib/prisma";
import { requireAdmin } from "@/lib/session";
import { normalizeEmail } from "@/lib/allowlist";

const addUserSchema = z.object({
  email: z.string().trim().email("Ugyldig e-postadresse."),
  name: z.string().trim().min(1, "Navn er påkrevd."),
  role: z.enum(["admin", "artist"]),
  artistName: z.string().trim().optional(),
  password: z.string().optional(),
});

export async function addAllowedUser(formData: FormData) {
  await requireAdmin();
  const parsed = addUserSchema.safeParse({
    email: formData.get("email"),
    name: formData.get("name"),
    role: formData.get("role"),
    artistName: formData.get("artistName") || undefined,
    password: formData.get("password") || undefined,
  });
  if (!parsed.success) {
    return { error: parsed.error.issues[0]?.message ?? "Ugyldige felt." };
  }

  const email = normalizeEmail(parsed.data.email);
  const existing = await prisma.user.findUnique({ where: { email } });
  if (existing) {
    return { error: "Denne e-posten er allerede lagt inn." };
  }

  let artistId: string | null = null;
  if (parsed.data.role === "artist") {
    const artistName = parsed.data.artistName?.trim() || parsed.data.name;
    const artist = await prisma.artist.upsert({
      where: { email },
      update: { name: artistName },
      create: { email, name: artistName },
    });
    artistId = artist.id;
  }

  const password = parsed.data.password?.trim();
  await prisma.user.create({
    data: {
      email,
      name: parsed.data.name,
      role: parsed.data.role,
      artistId,
      passwordHash: password ? await hashPassword(password) : null,
    },
  });

  revalidatePath("/admin/brukere");
  return { ok: true };
}

export async function setUserRole(formData: FormData) {
  const admin = await requireAdmin();
  const userId = String(formData.get("userId") ?? "");
  const role = String(formData.get("role") ?? "");
  if (!userId || (role !== "admin" && role !== "artist")) {
    return { error: "Ugyldig rolle." };
  }
  if (userId === admin.id && role !== "admin") {
    return { error: "Du kan ikke fjerne din egen administratorrolle." };
  }

  const user = await prisma.user.findUnique({ where: { id: userId } });
  if (!user) return { error: "Fant ikke brukeren." };

  let artistId = user.artistId;
  if (role === "artist" && !artistId) {
    const artist = await prisma.artist.upsert({
      where: { email: user.email },
      update: {},
      create: { email: user.email, name: user.name || user.email },
    });
    artistId = artist.id;
  }

  await prisma.user.update({
    where: { id: userId },
    data: { role, artistId },
  });

  revalidatePath("/admin/brukere");
  return { ok: true };
}
