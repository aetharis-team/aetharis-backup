import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import CatalogSelector from "./CatalogSelector";
import type { CatalogInfoSchema } from "@/api/types";

const mockCatalogs: Record<string, CatalogInfoSchema> = {
  gaia: { name: "Gaia DR3", description: "ESA Gaia mission", bands: ["G"], wavelength: "optical", coverage: "all-sky" },
  "2mass": { name: "2MASS", description: "Two Micron All Sky Survey", bands: ["J", "H", "K"], wavelength: "infrared", coverage: "all-sky" },
  sdss: { name: "SDSS DR17", description: "Sloan Digital Sky Survey", bands: ["u", "g", "r", "i", "z"], wavelength: "optical", coverage: "partial" },
};

describe("CatalogSelector", () => {
  it("renders a checkbox for each catalog", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <CatalogSelector catalogs={mockCatalogs} selected={[]} onSelectionChange={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByText("Gaia DR3")).toBeInTheDocument();
    expect(screen.getByText("2MASS")).toBeInTheDocument();
    expect(screen.getByText("SDSS DR17")).toBeInTheDocument();
  });

  it("checks selected catalogs", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <CatalogSelector catalogs={mockCatalogs} selected={["gaia"]} onSelectionChange={vi.fn()} />
      </I18nextProvider>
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
      <I18nextProvider i18n={testI18n}>
        <CatalogSelector catalogs={mockCatalogs} selected={["gaia"]} onSelectionChange={onSelectionChange} />
      </I18nextProvider>
    );
    const label = screen.getByText("2MASS");
    await user.click(label);
    expect(onSelectionChange).toHaveBeenCalledWith(["gaia", "2mass"]);
  });

  it("removes catalog from selection on uncheck", async () => {
    const onSelectionChange = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <CatalogSelector catalogs={mockCatalogs} selected={["gaia", "2mass"]} onSelectionChange={onSelectionChange} />
      </I18nextProvider>
    );
    const label = screen.getByText("Gaia DR3");
    await user.click(label);
    expect(onSelectionChange).toHaveBeenCalledWith(["2mass"]);
  });
});
