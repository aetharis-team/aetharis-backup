import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import SiteSelector from "./SiteSelector";
import type { LaunchSite } from "../types";

const mockSites: LaunchSite[] = [
  { name: "Kourou (CSG)", lat: 5.236, lon: -52.775, country: "French Guiana", operator: "ESA/Arianespace", description: "Europe's Spaceport" },
  { name: "Cape Canaveral", lat: 28.396, lon: -80.605, country: "USA", operator: "NASA/SpaceX/ULA", description: "Historic US launch site" },
];

describe("SiteSelector", () => {
  it("renders select with sites", () => {
    render(<SiteSelector sites={mockSites} value="" onChange={vi.fn()} />);
    expect(screen.getByLabelText("Launch Site")).toBeInTheDocument();
    expect(screen.getByText("Kourou (CSG)")).toBeInTheDocument();
    expect(screen.getByText("Cape Canaveral")).toBeInTheDocument();
  });

  it("shows details of selected site", () => {
    render(<SiteSelector sites={mockSites} value="Kourou (CSG)" onChange={vi.fn()} />);
    expect(screen.getByText("French Guiana")).toBeInTheDocument();
    expect(screen.getByText(/ESA\/Arianespace/)).toBeInTheDocument();
    expect(screen.getByText(/5\.236/)).toBeInTheDocument();
    expect(screen.getByText(/Europe's Spaceport/)).toBeInTheDocument();
  });

  it("calls onChange when selection changes", async () => {
    const handleChange = vi.fn();
    const user = userEvent.setup();
    render(<SiteSelector sites={mockSites} value="" onChange={handleChange} />);
    await user.selectOptions(screen.getByLabelText("Launch Site"), "Cape Canaveral");
    expect(handleChange).toHaveBeenCalledWith("Cape Canaveral");
  });
});
