import { PrismaClient } from "@prisma/client";
import bcrypt from "bcryptjs";

const prisma = new PrismaClient();

function required(name: string): string {
  const value = process.env[name]?.trim();
  if (!value) {
    throw new Error(`Mangler miljøvariabel ${name}.`);
  }
  return value;
}

function optional(name: string): string | null {
  const value = process.env[name]?.trim();
  return value ? value : null;
}

async function upsertArtist(email: string, name: string) {
  return prisma.artist.upsert({
    where: { email },
    update: { name },
    create: { email, name },
  });
}

async function upsertUser(options: {
  email: string;
  name: string;
  role: "admin" | "artist";
  artistId: string | null;
  password: string | null;
}) {
  const passwordHash = options.password ? await bcrypt.hash(options.password, 12) : undefined;
  return prisma.user.upsert({
    where: { email: options.email },
    update: {
      name: options.name,
      role: options.role,
      artistId: options.artistId,
      ...(passwordHash ? { passwordHash } : {}),
    },
    create: {
      email: options.email,
      name: options.name,
      role: options.role,
      artistId: options.artistId,
      passwordHash: passwordHash ?? null,
    },
  });
}

async function main() {
  const adminEmail = required("SEED_ADMIN_EMAIL").toLowerCase();
  const artistEmail = required("SEED_ARTIST_EMAIL").toLowerCase();
  const artistName = required("SEED_ARTIST_NAME");
  const adminPassword = optional("SEED_ADMIN_PASSWORD");
  const artistPassword = optional("SEED_ARTIST_PASSWORD");

  const artist = await upsertArtist(artistEmail, artistName);

  await upsertUser({
    email: adminEmail,
    name: "Administrator",
    role: "admin",
    artistId: artist.id,
    password: adminPassword,
  });

  if (artistEmail !== adminEmail) {
    await upsertUser({
      email: artistEmail,
      name: artistName,
      role: "artist",
      artistId: artist.id,
      password: artistPassword,
    });
  }

  console.log("Seed fullført: administrator og kunstner er klare.");
}

main()
  .catch((error) => {
    console.error(error);
    process.exit(1);
  })
  .finally(async () => {
    await prisma.$disconnect();
  });
