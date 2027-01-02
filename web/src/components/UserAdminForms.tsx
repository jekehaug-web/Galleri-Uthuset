"use client";

import { useState } from "react";

import { addAllowedUser, setUserRole } from "@/app/actions/users";
import { ROLE_LABELS } from "@/lib/labels";

type UserRow = {
  id: string;
  email: string;
  name: string | null;
  role: "admin" | "artist";
  artistName: string | null;
};

export function UserAdminForms({ users, currentUserId }: { users: UserRow[]; currentUserId: string }) {
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  return (
    <div className="flex flex-col gap-6">
      <form
        className="card grid gap-3"
        action={async (formData) => {
          setError(null);
          setMessage(null);
          const result = await addAllowedUser(formData);
          if (result?.error) setError(result.error);
          else setMessage("Brukeren er lagt til.");
        }}
      >
        <h2 className="text-lg font-semibold">Legg til bruker</h2>
        <label className="field">
          <span>Navn</span>
          <input name="name" required />
        </label>
        <label className="field">
          <span>E-post</span>
          <input name="email" type="email" required />
        </label>
        <label className="field">
          <span>Rolle</span>
          <select name="role" defaultValue="artist">
            <option value="artist">Kunstner</option>
            <option value="admin">Administrator</option>
          </select>
        </label>
        <label className="field">
          <span>Kunstnernavn (hvis kunstner)</span>
          <input name="artistName" />
        </label>
        <label className="field">
          <span>Passord (valgfritt, for innlogging uten Google)</span>
          <input name="password" type="password" minLength={8} />
        </label>
        <button type="submit" className="btn btn-primary">
          Legg til
        </button>
      </form>

      {error ? <p className="error">{error}</p> : null}
      {message ? <p>{message}</p> : null}

      <ul className="flex flex-col gap-3">
        {users.map((user) => (
          <li key={user.id} className="card flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="font-medium">{user.name || user.email}</p>
              <p className="muted text-sm">
                {user.email} · {ROLE_LABELS[user.role]}
                {user.artistName ? ` · ${user.artistName}` : ""}
              </p>
            </div>
            <form
              className="flex gap-2"
              action={async (formData) => {
                setError(null);
                setMessage(null);
                const result = await setUserRole(formData);
                if (result?.error) setError(result.error);
                else setMessage("Rollen er oppdatert.");
              }}
            >
              <input type="hidden" name="userId" value={user.id} />
              <select name="role" defaultValue={user.role} disabled={user.id === currentUserId}>
                <option value="artist">Kunstner</option>
                <option value="admin">Administrator</option>
              </select>
              <button type="submit" className="btn btn-secondary" disabled={user.id === currentUserId}>
                Lagre rolle
              </button>
            </form>
          </li>
        ))}
      </ul>
    </div>
  );
}
