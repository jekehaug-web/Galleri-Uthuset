export function normalizeEmail(value: string | null | undefined): string {
  return (value ?? "").trim().toLowerCase();
}

export function parseAllowedEmails(raw: string | null | undefined): string[] {
  if (!raw) return [];
  const seen = new Set<string>();
  const out: string[] = [];
  for (const part of raw.split(/[,;\s]+/)) {
    const email = normalizeEmail(part);
    if (!email || seen.has(email)) continue;
    seen.add(email);
    out.push(email);
  }
  return out;
}

export function isEmailOnEnvAllowList(
  email: string | null | undefined,
  rawAllowList: string | null | undefined = process.env.ALLOWED_EMAILS,
): boolean {
  const normalized = normalizeEmail(email);
  if (!normalized) return false;
  return parseAllowedEmails(rawAllowList).includes(normalized);
}

export function isEmailAllowed(options: {
  email: string | null | undefined;
  envAllowList?: string | null;
  knownUserEmails?: Iterable<string>;
}): boolean {
  const normalized = normalizeEmail(options.email);
  if (!normalized) return false;
  if (isEmailOnEnvAllowList(normalized, options.envAllowList ?? process.env.ALLOWED_EMAILS)) {
    return true;
  }
  if (!options.knownUserEmails) return false;
  for (const known of options.knownUserEmails) {
    if (normalizeEmail(known) === normalized) return true;
  }
  return false;
}
