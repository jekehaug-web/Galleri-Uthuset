"use server";

import { AuthError } from "next-auth";

import { signIn, signOut } from "@/auth";

export async function loginWithGoogle() {
  await signIn("google", { redirectTo: "/verk" });
}

export async function loginWithPassword(formData: FormData) {
  const email = String(formData.get("email") ?? "");
  const password = String(formData.get("password") ?? "");
  try {
    await signIn("credentials", {
      email,
      password,
      redirectTo: "/verk",
    });
  } catch (error) {
    if (error instanceof AuthError) {
      return { error: "Feil e-post eller passord, eller kontoen har ikke tilgang." };
    }
    throw error;
  }
}

export async function logout() {
  await signOut({ redirectTo: "/logg-inn" });
}
