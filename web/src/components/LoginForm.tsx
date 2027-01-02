"use client";

import { useState } from "react";

import { loginWithGoogle, loginWithPassword } from "@/app/actions/auth";

export function LoginForm({ googleEnabled }: { googleEnabled: boolean }) {
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  return (
    <div className="flex flex-col gap-4">
      {googleEnabled ? (
        <>
          <form action={loginWithGoogle}>
            <button type="submit" className="btn btn-secondary w-full">
              Logg inn med Google
            </button>
          </form>
          <p className="muted text-center text-sm">eller</p>
        </>
      ) : (
        <p className="muted text-sm">
          Google-innlogging vises når AUTH_GOOGLE_ID og AUTH_GOOGLE_SECRET er satt.
        </p>
      )}

      <form
        className="flex flex-col gap-3"
        action={async (formData) => {
          setPending(true);
          setError(null);
          const result = await loginWithPassword(formData);
          if (result?.error) setError(result.error);
          setPending(false);
        }}
      >
        <label className="field">
          <span>E-post</span>
          <input name="email" type="email" autoComplete="username" required />
        </label>
        <label className="field">
          <span>Passord</span>
          <input name="password" type="password" autoComplete="current-password" required />
        </label>
        {error ? <p className="error text-sm">{error}</p> : null}
        <button type="submit" className="btn btn-primary" disabled={pending}>
          {pending ? "Logger inn…" : "Logg inn"}
        </button>
      </form>
    </div>
  );
}
