"use client";

import { useEffect, useState } from "react";

export function TagInput({
  name = "tags",
  defaultValue = "",
  artistId,
}: {
  name?: string;
  defaultValue?: string;
  artistId?: string | null;
}) {
  const [value, setValue] = useState(defaultValue);
  const [suggestions, setSuggestions] = useState<string[]>([]);

  useEffect(() => {
    const current = value.split(/[,;]/).pop()?.trim() ?? "";
    if (current.length < 1) {
      setSuggestions([]);
      return;
    }
    const params = new URLSearchParams({ q: current });
    if (artistId) params.set("artistId", artistId);
    const handle = window.setTimeout(() => {
      fetch(`/api/tagger?${params.toString()}`)
        .then((response) => response.json())
        .then((data: { tags?: string[] }) => setSuggestions(data.tags ?? []))
        .catch(() => setSuggestions([]));
    }, 150);
    return () => window.clearTimeout(handle);
  }, [value, artistId]);

  function applySuggestion(tag: string) {
    const parts = value.split(/[,;]/).map((part) => part.trim()).filter(Boolean);
    if (parts.length && value.match(/[,;]\s*[^,;]*$/)) {
      parts[parts.length - 1] = tag;
    } else if (parts.length) {
      parts[parts.length - 1] = tag;
    } else {
      parts.push(tag);
    }
    setValue(`${parts.join(", ")}, `);
    setSuggestions([]);
  }

  return (
    <label className="field">
      <span>Stikkord</span>
      <input
        name={name}
        value={value}
        onChange={(event) => setValue(event.target.value)}
        placeholder="Skill med komma"
        autoComplete="off"
      />
      {suggestions.length ? (
        <ul className="flex flex-wrap gap-2">
          {suggestions.map((tag) => (
            <li key={tag}>
              <button type="button" className="btn btn-secondary" onClick={() => applySuggestion(tag)}>
                {tag}
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </label>
  );
}
