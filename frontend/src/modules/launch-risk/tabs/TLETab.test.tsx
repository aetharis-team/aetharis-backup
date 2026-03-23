import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import TLETab from "./TLETab";

const mockCategories = {
  categories: {
    stations: "Space Stations",
    active: "Active Satellites",
    starlink: "Starlink Constellation",
  },
};

const mockTLEData = {
  category: "stations",
  count: 3,
  satellites: [
    {
      name: "ISS (ZARYA)",
      norad_id: 25544,
      intl_designator: "1998-067A",
      epoch: "2026-03-22T10:00:00Z",
      omm: {
        INCLINATION: 51.6442,
        MEAN_MOTION: 15.5,
        ECCENTRICITY: 0.000123,
      },
    },
    {
      name: "TIANGONG",
      norad_id: 48274,
      intl_designator: "2021-035A",
      epoch: "2026-03-21T08:00:00Z",
      omm: {
        INCLINATION: 41.47,
        MEAN_MOTION: 15.6,
        ECCENTRICITY: 0.000456,
      },
    },
    {
      name: "CSS (MENGTIAN)",
      norad_id: 54216,
      intl_designator: "2022-143A",
      epoch: "2026-03-20T06:00:00Z",
      omm: {
        INCLINATION: 41.48,
        MEAN_MOTION: 15.61,
        ECCENTRICITY: 0.000789,
      },
    },
  ],
};

let mockCategoriesLoading = false;
let mockTLELoading = false;
let mockTLEError = false;

vi.mock("../hooks", () => ({
  useTLECategories: () => ({
    data: mockCategoriesLoading ? undefined : mockCategories,
    isLoading: mockCategoriesLoading,
  }),
  useTLEData: (category: string | null) => ({
    data: category && !mockTLELoading && !mockTLEError ? mockTLEData : undefined,
    isLoading: mockTLELoading && category !== null,
    isError: mockTLEError && category !== null,
  }),
}));

function renderTab() {
  return render(
    <I18nextProvider i18n={testI18n}>
      <TLETab />
    </I18nextProvider>,
  );
}

describe("TLETab", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockCategoriesLoading = false;
    mockTLELoading = false;
    mockTLEError = false;
  });

  it("renders category dropdown with options", () => {
    renderTab();
    const select = screen.getByRole("combobox");
    expect(select).toBeInTheDocument();
    expect(screen.getByText("Space Stations")).toBeInTheDocument();
    expect(screen.getByText("Active Satellites")).toBeInTheDocument();
    expect(screen.getByText("Starlink Constellation")).toBeInTheDocument();
  });

  it("shows prompt when no category selected", () => {
    renderTab();
    expect(
      screen.getByText("Select a satellite category to browse TLE data."),
    ).toBeInTheDocument();
  });

  it("shows satellite table after selecting a category", async () => {
    const user = userEvent.setup();
    renderTab();
    const select = screen.getByRole("combobox");
    await user.selectOptions(select, "stations");
    expect(screen.getByText("ISS (ZARYA)")).toBeInTheDocument();
    expect(screen.getByText("25544")).toBeInTheDocument();
    expect(screen.getByText("TIANGONG")).toBeInTheDocument();
  });

  it("shows satellite count", async () => {
    const user = userEvent.setup();
    renderTab();
    await user.selectOptions(screen.getByRole("combobox"), "stations");
    expect(screen.getByText(/3 of 3 satellites/)).toBeInTheDocument();
  });

  it("filters satellites by search", async () => {
    const user = userEvent.setup();
    renderTab();
    await user.selectOptions(screen.getByRole("combobox"), "stations");
    const searchInput = screen.getByPlaceholderText("Search by name or NORAD ID...");
    await user.type(searchInput, "ISS");
    expect(screen.getByText("ISS (ZARYA)")).toBeInTheDocument();
    expect(screen.queryByText("TIANGONG")).not.toBeInTheDocument();
  });

  it("sorts by column when header clicked", async () => {
    const user = userEvent.setup();
    renderTab();
    await user.selectOptions(screen.getByRole("combobox"), "stations");
    const noradHeader = screen.getByText("NORAD ID");
    await user.click(noradHeader);
    const rows = screen.getAllByRole("row");
    // Header row + 3 data rows
    expect(rows).toHaveLength(4);
    // First data row after ascending sort by norad_id
    const firstDataRow = rows[1]!;
    expect(within(firstDataRow).getByText("25544")).toBeInTheDocument();
  });

  it("formats orbital data correctly", async () => {
    const user = userEvent.setup();
    renderTab();
    await user.selectOptions(screen.getByRole("combobox"), "stations");
    // ISS inclination: 51.6442 -> "51.64"
    expect(screen.getByText("51.64")).toBeInTheDocument();
    // ISS period: 1440/15.5 = 92.9 -> "92.9"
    expect(screen.getByText("92.9")).toBeInTheDocument();
    // ISS eccentricity: 0.000123
    expect(screen.getByText("0.000123")).toBeInTheDocument();
  });

  it("shows error alert when TLE data query fails", async () => {
    mockTLEError = true;
    const user = userEvent.setup();
    renderTab();
    await user.selectOptions(screen.getByRole("combobox"), "stations");
    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Failed to load satellite data. The source may be temporarily unavailable."
    );
  });
});
