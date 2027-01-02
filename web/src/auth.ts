import { PrismaAdapter } from "@auth/prisma-adapter";
import NextAuth from "next-auth";
import Credentials from "next-auth/providers/credentials";
import Google from "next-auth/providers/google";

import { authConfig } from "@/auth.config";
import { emailHasAccess, ensureUserForLogin } from "@/lib/access";
import { normalizeEmail } from "@/lib/allowlist";
import { verifyPassword } from "@/lib/password";
import { prisma } from "@/lib/prisma";

const googleConfigured = Boolean(
  process.env.AUTH_GOOGLE_ID?.trim() && process.env.AUTH_GOOGLE_SECRET?.trim(),
);

export const { handlers, auth, signIn, signOut } = NextAuth({
  ...authConfig,
  adapter: PrismaAdapter(prisma),
  session: { strategy: "jwt" },
  providers: [
    ...(googleConfigured
      ? [
          Google({
            clientId: process.env.AUTH_GOOGLE_ID,
            clientSecret: process.env.AUTH_GOOGLE_SECRET,
          }),
        ]
      : []),
    Credentials({
      name: "E-post og passord",
      credentials: {
        email: { label: "E-post", type: "email" },
        password: { label: "Passord", type: "password" },
      },
      async authorize(credentials) {
        const email = normalizeEmail(String(credentials?.email ?? ""));
        const password = String(credentials?.password ?? "");
        if (!email || !password) return null;
        if (!(await emailHasAccess(email))) return null;

        const user = await prisma.user.findUnique({ where: { email } });
        if (!user?.passwordHash) return null;
        const ok = await verifyPassword(password, user.passwordHash);
        if (!ok) return null;

        return {
          id: user.id,
          email: user.email,
          name: user.name,
          image: user.image,
          role: user.role,
          artistId: user.artistId,
        };
      },
    }),
  ],
  callbacks: {
    async signIn({ user, account }) {
      const email = normalizeEmail(user.email);
      if (!email) return false;
      if (!(await emailHasAccess(email))) return false;
      if (account?.provider === "google") {
        await ensureUserForLogin({
          email,
          name: user.name,
          image: user.image,
        });
      }
      return true;
    },
    async jwt({ token, user }) {
      const email = normalizeEmail(user?.email ?? token.email);
      if (email) {
        const dbUser = await prisma.user.findUnique({ where: { email } });
        if (dbUser) {
          token.id = dbUser.id;
          token.role = dbUser.role;
          token.artistId = dbUser.artistId;
          token.email = dbUser.email;
          token.name = dbUser.name;
        }
      }
      return token;
    },
    async session({ session, token }) {
      if (session.user) {
        session.user.id = String(token.id ?? "");
        session.user.role = token.role === "admin" ? "admin" : "artist";
        session.user.artistId = typeof token.artistId === "string" ? token.artistId : null;
      }
      return session;
    },
  },
});

export function isGoogleLoginEnabled(): boolean {
  return googleConfigured;
}
