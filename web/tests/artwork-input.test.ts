import { describe, expect, it } from "vitest";

import { artworkFieldsSchema, parseTagList, requireAtLeastOneImage } from "../src/lib/artwork-input";

describe("artwork input", () => {
  it("krever tittel", () => {
    const result = artworkFieldsSchema.safeParse({ title: "  " });
    expect(result.success).toBe(false);
  });

  it("godtar tittel og standardverdier", () => {
    const result = artworkFieldsSchema.parse({ title: "Fjordlys" });
    expect(result.title).toBe("Fjordlys");
    expect(result.currency).toBe("NOK");
    expect(result.status).toBe("tilgjengelig");
    expect(result.visibility).toBe("privat");
  });

  it("krever minst ett bilde", () => {
    expect(() => requireAtLeastOneImage(0)).toThrow(/minst ett bilde/i);
    expect(() => requireAtLeastOneImage(1)).not.toThrow();
  });

  it("parser stikkord uten duplikater", () => {
    expect(parseTagList("kyst, Kyst; kveld")).toEqual(["kyst", "kveld"]);
  });
});
