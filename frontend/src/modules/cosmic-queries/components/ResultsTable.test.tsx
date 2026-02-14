import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ResultsTable from "./ResultsTable";

const mockData = [
  { ra: 83.63, dec: 22.01, mag: 5.2, name: "Star A" },
  { ra: 10.68, dec: 41.27, mag: 3.4, name: "Star B" },
  { ra: 200.0, dec: -30.0, mag: 7.8, name: "Star C" },
];

describe("ResultsTable", () => {
  it("renders column headers from data keys", () => {
    render(<ResultsTable data={mockData} />);
    expect(screen.getByText("ra")).toBeInTheDocument();
    expect(screen.getByText("dec")).toBeInTheDocument();
    expect(screen.getByText("mag")).toBeInTheDocument();
    expect(screen.getByText("name")).toBeInTheDocument();
  });

  it("shows empty state when no data", () => {
    render(<ResultsTable data={[]} />);
    expect(screen.getByText("No results")).toBeInTheDocument();
  });

  it("sorts ascending then descending on header click", async () => {
    const user = userEvent.setup();
    render(<ResultsTable data={mockData} />);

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
    render(<ResultsTable data={mockData} />);
    const cell = screen.getByText("Star A");
    expect(cell.className).toContain("font-data");
  });
});
