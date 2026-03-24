import { describe, expect, it } from "vitest";
import { SOURCE_ID_KEYS, findSourceId } from "./sourceUtils";

describe("SOURCE_ID_KEYS", () => {
  it("contains the expected column names", () => {
    expect(SOURCE_ID_KEYS).toEqual(["source_id", "SOURCE_ID", "DESIGNATION", "designation"]);
  });
});

describe("findSourceId", () => {
  it("returns source_id when present", () => {
    expect(findSourceId({ source_id: "HD 1234", ra: 10.5 })).toBe("HD 1234");
  });

  it("returns SOURCE_ID when present", () => {
    expect(findSourceId({ SOURCE_ID: "TYC 6789" })).toBe("TYC 6789");
  });

  it("returns DESIGNATION when present", () => {
    expect(findSourceId({ DESIGNATION: "Vega" })).toBe("Vega");
  });

  it("returns designation (lowercase) when present", () => {
    expect(findSourceId({ designation: "Sirius" })).toBe("Sirius");
  });

  it("prefers source_id over other keys", () => {
    expect(findSourceId({ source_id: "A", DESIGNATION: "B" })).toBe("A");
  });

  it("returns null when no known key is present", () => {
    expect(findSourceId({ ra: 10.5, dec: -20.3 })).toBeNull();
  });

  it("returns null for an empty row", () => {
    expect(findSourceId({})).toBeNull();
  });

  it("converts numeric values to strings", () => {
    expect(findSourceId({ source_id: 42 })).toBe("42");
  });

  it("skips null values and tries next key", () => {
    expect(findSourceId({ source_id: null, DESIGNATION: "Betelgeuse" })).toBe("Betelgeuse");
  });
});
