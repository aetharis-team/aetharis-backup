import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import ResultsTable from "./ResultsTable";

const mockData = [
  { ra: 83.63, dec: 22.01, mag: 5.2, name: "Star A" },
  { ra: 10.68, dec: 41.27, mag: 3.4, name: "Star B" },
  { ra: 200.0, dec: -30.0, mag: 7.8, name: "Star C" },
];

describe("ResultsTable", () => {
  it("renders column headers from data keys", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTable data={mockData} />
      </I18nextProvider>
    );
    expect(screen.getByText("ra")).toBeInTheDocument();
    expect(screen.getByText("dec")).toBeInTheDocument();
    expect(screen.getByText("mag")).toBeInTheDocument();
    expect(screen.getByText("name")).toBeInTheDocument();
  });

  it("shows empty state when no data", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTable data={[]} />
      </I18nextProvider>
    );
    expect(screen.getByText("No results")).toBeInTheDocument();
  });

  it("sorts ascending then descending on header click", async () => {
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTable data={mockData} />
      </I18nextProvider>
    );

    // Click mag header to sort ascending
    await user.click(screen.getByText("mag"));
    const cells = screen.getAllByText(/^\d+\.\d+$/);
    // After asc sort: 3.4, 5.2, 7.8 -- first mag cell should be 3.4
    const magCells = cells.filter((c) => ["3.4", "5.2", "7.8"].includes(c.textContent ?? ""));
    expect(magCells[0]).toHaveTextContent("3.4");

    // Click again for descending
    await user.click(screen.getByText("mag"));
    expect(screen.getByLabelText("sorted desc")).toBeInTheDocument();
  });

  it("uses font-data class on data cells", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTable data={mockData} />
      </I18nextProvider>
    );
    const cell = screen.getByText("Star A");
    expect(cell.className).toContain("font-data");
  });

  it("displays units in column headers when columnMeta is provided", () => {
    const columnMeta = {
      ra: { ucd: "pos.eq.ra;meta.main", unit: "deg", description: "Right ascension", dtype: "float" },
      dec: { ucd: "pos.eq.dec;meta.main", unit: "deg", description: "Declination", dtype: "float" },
      mag: { ucd: "phot.mag;em.opt", unit: "mag", description: "Magnitude", dtype: "float" },
    };
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTable data={mockData} columnMeta={columnMeta} />
      </I18nextProvider>
    );
    expect(screen.getAllByText("[deg]")).toHaveLength(2);
    expect(screen.getByText("[mag]")).toBeInTheDocument();
  });

  it("shows UCD in tooltip when columnMeta is provided", () => {
    const columnMeta = {
      ra: { ucd: "pos.eq.ra;meta.main", unit: "deg", description: "Right ascension", dtype: "float" },
    };
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTable data={mockData} columnMeta={columnMeta} />
      </I18nextProvider>
    );
    const raHeader = screen.getByText("ra").closest("th");
    expect(raHeader).toHaveAttribute("title", "UCD: pos.eq.ra;meta.main -- Right ascension");
  });

  it("renders without units when columnMeta is not provided", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <ResultsTable data={mockData} />
      </I18nextProvider>
    );
    expect(screen.queryByText("[deg]")).not.toBeInTheDocument();
  });
});
