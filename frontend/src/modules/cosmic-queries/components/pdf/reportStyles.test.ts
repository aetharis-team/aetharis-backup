import { describe, it, expect } from "vitest";
import { formatCellValue } from "./reportStyles";

describe("formatCellValue", () => {
  it("returns -- for null", () => {
    expect(formatCellValue(null)).toBe("--");
  });

  it("returns -- for undefined", () => {
    expect(formatCellValue(undefined)).toBe("--");
  });

  it("returns -- for empty string", () => {
    expect(formatCellValue("")).toBe("--");
  });

  it("formats integer numbers without decimals", () => {
    expect(formatCellValue(42)).toBe("42");
  });

  it("formats float numbers with 4 decimals", () => {
    expect(formatCellValue(3.14159)).toBe("3.1416");
  });

  it("converts strings as-is", () => {
    expect(formatCellValue("star1")).toBe("star1");
  });

  it("converts boolean to string", () => {
    expect(formatCellValue(true)).toBe("true");
  });
});
