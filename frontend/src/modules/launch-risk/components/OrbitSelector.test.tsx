import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import OrbitSelector from "./OrbitSelector";
import type { TargetOrbit } from "../types";

const mockOrbits: TargetOrbit[] = [
  { name: "LEO (400km)", alt_min: 350, alt_max: 450, typical_inc: 51.6, description: "Low Earth Orbit - ISS altitude", use_cases: ["ISS resupply", "Crewed missions"] },
  { name: "SSO (600km)", alt_min: 550, alt_max: 650, typical_inc: 97.8, description: "Sun-Synchronous Orbit", use_cases: ["Earth observation"] },
];

describe("OrbitSelector", () => {
  it("renders select with orbits", () => {
    render(<OrbitSelector orbits={mockOrbits} value="" onChange={vi.fn()} />);
    expect(screen.getByLabelText("Target Orbit")).toBeInTheDocument();
    expect(screen.getByText("LEO (400km)")).toBeInTheDocument();
    expect(screen.getByText("SSO (600km)")).toBeInTheDocument();
  });

  it("shows details of selected orbit", () => {
    render(<OrbitSelector orbits={mockOrbits} value="LEO (400km)" onChange={vi.fn()} />);
    expect(screen.getByText("350-450 km")).toBeInTheDocument();
    expect(screen.getByText(/51\.6/)).toBeInTheDocument();
    expect(screen.getByText("ISS resupply")).toBeInTheDocument();
    expect(screen.getByText("Crewed missions")).toBeInTheDocument();
    expect(screen.getByText(/Low Earth Orbit/)).toBeInTheDocument();
  });

  it("calls onChange when selection changes", async () => {
    const handleChange = vi.fn();
    const user = userEvent.setup();
    render(<OrbitSelector orbits={mockOrbits} value="" onChange={handleChange} />);
    await user.selectOptions(screen.getByLabelText("Target Orbit"), "SSO (600km)");
    expect(handleChange).toHaveBeenCalledWith("SSO (600km)");
  });
});
