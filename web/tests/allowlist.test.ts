import { describe, expect, it } from "vitest";

import { isEmailAllowed, isEmailOnEnvAllowList, parseAllowedEmails } from "../src/lib/allowlist";

describe("allow-list", () => {
  it("parser kommaseparerte e-poster og ignorerer store bokstaver", () => {
    expect(parseAllowedEmails(" Ada@Example.com, bob@example.com ; ada@example.com ")).toEqual([
      "ada@example.com",
      "bob@example.com",
    ]);
  });

  it("godtar bare e-poster på miljølisten", () => {
    expect(isEmailOnEnvAllowList("ADA@example.com", "ada@example.com")).toBe(true);
    expect(isEmailOnEnvAllowList("annen@example.com", "ada@example.com")).toBe(false);
    expect(isEmailOnEnvAllowList("", "ada@example.com")).toBe(false);
  });

  it("godtar også brukere som administrator har lagt inn", () => {
    expect(
      isEmailAllowed({
        email: "ny@example.com",
        envAllowList: "ada@example.com",
        knownUserEmails: ["ny@example.com"],
      }),
    ).toBe(true);
    expect(
      isEmailAllowed({
        email: "ukjent@example.com",
        envAllowList: "ada@example.com",
        knownUserEmails: ["ny@example.com"],
      }),
    ).toBe(false);
  });
});
