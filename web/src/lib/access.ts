import { prisma } from "./prisma";
import { isEmailAllowed, normalizeEmail } from "./allowlist";

export async function emailHasAccess(email: string | null | undefined): Promise<boolean> {
  const normalized = normalizeEmail(email);
  if (!normalized) return false;
  const existing = await prisma.user.findUnique({
    where: { email: normalized },
    select: { email: true },
  });
  return isEmailAllowed({
    email: normalized,
    envAllowList: process.env.ALLOWED_EMAILS,
    knownUserEmails: existing ? [existing.email] : [],
  });
}

export async function ensureUserForLogin(options: {
  email: string;
  name?: string | null;
  image?: string | null;
}) {
  const email = normalizeEmail(options.email);
  const existing = await prisma.user.findUnique({ where: { email } });
  if (existing) {
    if (options.name || options.image) {
      return prisma.user.update({
        where: { id: existing.id },
        data: {
          name: existing.name ?? options.name ?? undefined,
          image: options.image ?? existing.image,
        },
      });
    }
    return existing;
  }

  const seedAdmin = normalizeEmail(process.env.SEED_ADMIN_EMAIL);
  const seedArtist = normalizeEmail(process.env.SEED_ARTIST_EMAIL);
  const isAdmin = Boolean(seedAdmin) && email === seedAdmin;

  let artistId: string | null = null;
  if (!isAdmin) {
    const artistEmail = email === seedArtist ? seedArtist : email;
    const artistName =
      email === seedArtist
        ? process.env.SEED_ARTIST_NAME?.trim() || options.name || email
        : options.name?.trim() || email;
    const artist = await prisma.artist.upsert({
      where: { email: artistEmail },
      update: {},
      create: { email: artistEmail, name: artistName },
    });
    artistId = artist.id;
  } else if (seedArtist) {
    const artist = await prisma.artist.findUnique({ where: { email: seedArtist } });
    artistId = artist?.id ?? null;
  }

  return prisma.user.create({
    data: {
      email,
      name: options.name ?? null,
      image: options.image ?? null,
      role: isAdmin ? "admin" : "artist",
      artistId,
    },
  });
}
