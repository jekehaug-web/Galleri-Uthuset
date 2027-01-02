import NextAuth from "next-auth";
import { NextResponse } from "next/server";

import { authConfig } from "@/auth.config";

const { auth } = NextAuth(authConfig);

export default auth((req) => {
  const { pathname } = req.nextUrl;
  if (pathname.startsWith("/_next") || pathname === "/favicon.ico") {
    return NextResponse.next();
  }

  const isLoggedIn = Boolean(req.auth?.user);
  if (pathname === "/logg-inn" && isLoggedIn) {
    return NextResponse.redirect(new URL("/verk", req.nextUrl.origin));
  }

  if (pathname.startsWith("/admin") && req.auth?.user?.role !== "admin") {
    if (!isLoggedIn) {
      const login = new URL("/logg-inn", req.nextUrl.origin);
      login.searchParams.set("fra", pathname);
      return NextResponse.redirect(login);
    }
    return NextResponse.redirect(new URL("/verk", req.nextUrl.origin));
  }

  return NextResponse.next();
});

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
