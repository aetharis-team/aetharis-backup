import { describe, it, expect } from "vitest";
import { testI18n } from "@/test/test-utils";

describe("i18n configuration", () => {
  it("initializes with English as default", () => {
    expect(testI18n.language).toBe("en");
  });

  it("has common namespace loaded", () => {
    expect(testI18n.t("nav.admin")).toBe("Admin");
  });

  it("has auth namespace loaded", () => {
    expect(testI18n.t("login.title", { ns: "auth" })).toBe("Welcome back");
  });

  it("falls back to key when translation missing", () => {
    expect(testI18n.t("nonexistent.key")).toBe("nonexistent.key");
  });
});
