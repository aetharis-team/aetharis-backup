import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import CatalogSelector from "./CatalogSelector";
import type { CatalogInfo } from "../types";

const mockCatalogs: Record<string, CatalogInfo> = {
  gaia: { name: "Gaia DR3", description: "ESA Gaia mission", bands: ["G"], wavelength: "optical", coverage: "all-sky" },
  "2mass": { name: "2MASS", description: "Two Micron All Sky Survey", bands: ["J", "H", "K"], wavelength: "infrared", coverage: "all-sky" },
  sdss: { name: "SDSS DR17", description: "Sloan Digital Sky Survey", bands: ["u", "g", "r", "i", "z"], wavelength: "optical", coverage: "partial" },
};

describe("CatalogSelector", () => {
  it("renders a checkbox for each catalog", () => {
    render(
      <CatalogSelector catalogs={mockCatalogs} selected={[]} onSelectionChange={vi.fn()} />,
    );
    expect(screen.getByText("Gaia DR3")).toBeInTheDocument();
    expect(screen.getByText("2MASS")).toBeInTheDocument();
    expect(screen.getByText("SDSS DR17")).toBeInTheDocument();
  });

  it("checks selected catalogs", () => {
    render(
      <CatalogSelector catalogs={mockCatalogs} selected={["gaia"]} onSelectionChange={vi.fn()} />,
    );
    const checkboxes = screen.getAllByRole("checkbox");
    const gaiaCheckbox = checkboxes.find(
      (cb) => cb.closest("label")?.textContent?.includes("Gaia"),
    );
    expect(gaiaCheckbox).toBeChecked();
  });

  it("calls onSelectionChange when toggling a catalog", async () => {
    const onSelectionChange = vi.fn();
    const user = userEvent.setup();
    render(
      <CatalogSelector catalogs={mockCatalogs} selected={["gaia"]} onSelectionChange={onSelectionChange} />,
    );
    const label = screen.getByText("2MASS");
    await user.click(label);
    expect(onSelectionChange).toHaveBeenCalledWith(["gaia", "2mass"]);
  });

  it("removes catalog from selection on uncheck", async () => {
    const onSelectionChange = vi.fn();
    const user = userEvent.setup();
    render(
      <CatalogSelector catalogs={mockCatalogs} selected={["gaia", "2mass"]} onSelectionChange={onSelectionChange} />,
    );
    const label = screen.getByText("Gaia DR3");
    await user.click(label);
    expect(onSelectionChange).toHaveBeenCalledWith(["2mass"]);
  });
});
