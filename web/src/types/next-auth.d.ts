import { DefaultSession } from "next-auth";

declare module "next-auth" {
  interface Session {
    user: {
      id: string;
      role: "admin" | "artist";
      artistId: string | null;
    } & DefaultSession["user"];
  }

  interface User {
    role?: "admin" | "artist";
    artistId?: string | null;
  }
}

declare module "next-auth/jwt" {
  interface JWT {
    id?: string;
    role?: "admin" | "artist";
    artistId?: string | null;
  }
}
